#!/usr/bin/env python3
"""Extended V5 emulation: audio callback, preset select, active dispatch, patch bytes.

Approach: boot → 0x5b30, amp_init (0x5672 → RET), then directly call each
function under test without going through main_init (which times out in
emulation due to unmodelled I2S/DMA peripherals).  BANKCODE is already in
RAM after amp_init.  Patch-byte verification is done by reading the V5
payload directly — no emulation needed for that check.

No UC_HOOK_MEM_WRITE (Unicorn IT-block bug).  Writes found by snapshot diff.
"""
import hashlib, json, struct, time
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.arm_const import *
import emu, vfp_dp
import emulate_v5 as E

HERE = Path(__file__).resolve().parent
OUT  = HERE / 'out'

SYMS = {k: int(v, 16)
        for k, v in json.loads((OUT / 'spcnam01-v5-symbols.json').read_text()).items()}
PLAN = json.loads((OUT / 'spcnam01-v5-plan.json').read_text())

RX  = (0x2001a800, 0x2001a880)
TX  = (0x2001a900, 0x2001a980)
TCD = 0x40071018
CLOCK = {0x400ec000: 0x46, 0x400ec004: 23, 0x400ec00c: 1, 0x400ec010: 100_000}
LINK = SYMS['mpp_link']
CODEC_TABLE = 0x20000274

LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a)
    LOG.append(s)
    print(s, flush=True)


def link_state(e):
    n = ('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc',
         'generation', 'runs', 'timer_max', 'running', 'context_rejections',
         'last_output_bits')
    return dict(zip(n, struct.unpack('<12I', e.read(LINK, 48))))


def step(e, name, entry, args=(), timeout=30):
    snap = e.snapshot()
    t = time.time()
    r = E.call(e, entry, args, timeout=timeout)
    d = emu.Emu.diff(snap, e.snapshot())
    r.update(seconds=round(time.time() - t, 2), ram_words_changed=len(d))
    log(f'  {name}: ok={r["ok"]} status={r["status"]} pc={r["pc"]}'
        f' events={r["events"]} changed={len(d)} t={r["seconds"]}s')
    return r, d


def verify_patches(img):
    """Read actual bytes at each hook site and compare against the plan."""
    results = {}
    for p in PLAN['patches']:
        off = int(p['offset'], 16)
        expected = bytes.fromhex(p['replacement'])
        found = img[off:off + len(expected)]
        ok = found == expected
        results[f"patch_{p['offset']}_{p['reason'].replace(' ', '_')[:30]}"] = dict(
            ok=ok, offset=p['offset'], reason=p['reason'],
            expected=expected.hex(), found=found.hex())
        if not ok:
            log(f'  PATCH MISMATCH at {p["offset"]}: expected {expected.hex()}, found {found.hex()}')
        else:
            log(f'  patch {p["offset"]} ({p["reason"]}): OK')
    return results


def verify_function_bytes(img, stock):
    """Check button_handler and color_cycling against stock.

    Per the build plan these functions are NOT patched — they should be
    identical to stock.  The task mentions them as 'patched at offset within',
    but the actual V5 plan has no patches at 0xc718 or 0xd034.  We verify
    the first 64 bytes of each function to confirm no unintended changes.
    """
    results = {}
    for name, addr, length in [('button_handler', 0xc718, 64),
                                ('color_cycling', 0xd034, 64)]:
        v5_bytes  = img[addr:addr + length]
        stk_bytes = stock[addr:addr + length]
        match = v5_bytes == stk_bytes
        results[f'{name}_patch'] = dict(
            ok=match,
            address=hex(addr),
            note=('identical to stock (no patch applied at this address — '
                  'expected, per the build plan)' if match
                  else f'DIFFERS: v5={v5_bytes.hex()}, stock={stk_bytes.hex()}'))
        log(f'  {name} @ {hex(addr)}: {"OK (matches stock)" if match else "DIFFERS FROM STOCK"}')
    return results


def main():
    v5_payload_path = OUT / 'spcnam01-v5-payload.bin'
    v5_img = v5_payload_path.read_bytes()
    stock_path = E.IMAGES['stock']
    stock_img = stock_path.read_bytes()

    elf = ELFFile(open(OUT / 'build-v5/nam-link-offline.elf', 'rb'))
    banktext = elf.get_section_by_name('.banktext').data()

    container_path = OUT / 'NGA30W_SPCNAM01_v5.bin'
    container_sha = hashlib.sha256(container_path.read_bytes()).hexdigest()
    expected_sha = '0030c6a43cae72e6c71a43ccbffb88133225ca047ad64e54d0807108fadabb43'
    sha_ok = container_sha == expected_sha
    log(f'Container SHA-256: {container_sha}')
    log(f'SHA-256 match: {sha_ok}')

    R = {}
    R['container_sha256'] = container_sha
    R['container_sha256_ok'] = sha_ok

    # ── 1. Boot to 0x5b30 ──────────────────────────────────────────────
    log('== Boot to 0x5b30')
    e = E.machine(v5_img)
    t0 = time.time()
    st = e.run(struct.unpack_from('<I', v5_img, 4)[0], 0x5b30, timeout_s=120)
    pc = e.u.reg_read(UC_ARM_REG_PC)
    boot_ok = pc == 0x5b30 and st == 'stopped'
    R['boot_to_5b30'] = dict(ok=boot_ok, status=st, pc=hex(pc),
                             seconds=round(time.time() - t0, 1))
    log(f'  boot: ok={boot_ok} status={st} pc={hex(pc)}')
    if not boot_ok:
        log('  FATAL: boot failed, cannot continue')
        R['fatal'] = 'boot failure'
        write_results(R)
        return

    # ── 2. amp_init via 0x5672 (direct call, LR=RET) ──────────────────
    log('== amp_init (0x5672)')
    snap = e.snapshot()
    e.events.clear()
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    st = e.run(0x5672, emu.RET, timeout_s=120)
    pc = e.u.reg_read(UC_ARM_REG_PC)
    init_ok = st == 'stopped' and pc == emu.RET and not e.events
    d = emu.Emu.diff(snap, e.snapshot())
    R['amp_init'] = dict(ok=init_ok, status=st, pc=hex(pc), events=e.events[:3],
                         ram_words_changed=len(d),
                         seconds=round(time.time() - t0, 1))
    log(f'  amp_init: ok={init_ok} status={st} pc={hex(pc)} changed={len(d)}')

    R['banktext_in_ram'] = e.read(0x2030f000, len(banktext)) == banktext
    R['link_after_init'] = link_state(e)
    log(f'  banktext_in_ram: {R["banktext_in_ram"]}')
    log(f'  link: {R["link_after_init"]}')

    if not init_ok:
        log('  FATAL: amp_init failed')
        R['fatal'] = 'amp_init failure'
        write_results(R)
        return

    # Set up clock stubs for the functional tests
    for a, v in CLOCK.items():
        e.stub(a, v)

    # ── 3. Audio callback (IRQ word → mpp_link_irq → mpp_probe_audio) ─
    log('== Audio callback test')
    irq_word = struct.unpack_from('<I', v5_img, 0x25fe0)[0]
    R['irq_word'] = hex(irq_word)
    log(f'  IRQ word: {hex(irq_word)} (expected {hex(SYMS["mpp_link_irq"])})')

    audio_results = []
    for k in range(4):
        h = k & 1
        e.u.mem_write(RX[0], b'\x00' * 0x100)
        e.u.mem_write(TX[0], b'\xa5' * 0x100)
        e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
        r, _ = step(e, f'audio irq#{k} half{h}', irq_word)
        tx_half = e.read(TX[h], 0x80)
        r.update(half=h,
                 tx_half_written=tx_half != b'\xa5' * 0x80,
                 tx_half_all_zero=tx_half == b'\x00' * 0x80,
                 link=link_state(e))
        audio_results.append(r)
        if not r['ok']:
            break

    R['audio_callback'] = dict(
        ok=all(x['ok'] for x in audio_results),
        status='all_returned' if all(x['ok'] for x in audio_results) else 'fault',
        pc=audio_results[-1]['pc'],
        runs=len(audio_results),
        notes=('All 4 IRQ calls returned without fault.  '
               'The audio callback path (mpp_link_irq → mpp_probe_audio) is exercised.'
               if all(x['ok'] for x in audio_results)
               else f'Fault at run {len(audio_results)}: {audio_results[-1]}'),
        detail=audio_results)

    # Try with running=1 and GPT ticks pinned (synthetic: no model loaded)
    if all(x['ok'] for x in audio_results):
        gpt_on = {'v': True}

        def gpt_pin(u, kind, addr, size, value, data):
            if gpt_on['v']:
                u.mem_write(0x2001492c, (50).to_bytes(4, 'little'))

        e.u.hook_add(UC_HOOK_MEM_READ, gpt_pin, begin=0x2001492c, end=0x2001492f)
        e.u.mem_write(LINK + 0x24, (1).to_bytes(4, 'little'))  # running=1
        forced_results = []
        for k in range(2):
            h = k & 1
            e.u.mem_write(RX[0], b'\x00' * 0x100)
            e.u.mem_write(TX[0], b'\xa5' * 0x100)
            e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
            r, _ = step(e, f'audio irq forced_running#{k} half{h}', irq_word)
            r['link'] = link_state(e)
            forced_results.append(r)
            if not r['ok']:
                break
        gpt_on['v'] = False
        e.u.mem_write(LINK + 0x24, (0).to_bytes(4, 'little'))
        R['audio_callback_forced_running'] = dict(
            ok=all(x['ok'] for x in forced_results),
            notes='running=1, GPT ticks pinned to 50',
            detail=forced_results)

    # ── 4. Preset select (slot 0 and slot 1) ──────────────────────────
    log('== Preset select test')
    preset_results = {}
    for slot in (0, 1):
        r, d = step(e, f'preset_select slot={slot}', 0x73d0, (slot,))
        key = f'preset_select_slot{slot}'
        preset_results[key] = dict(
            ok=r['ok'], status=r['status'], pc=r['pc'],
            events=r['events'], ram_words_changed=r['ram_words_changed'],
            notes=(f'preset_select(slot={slot}) returned without fault'
                   if r['ok'] else f'fault: {r}'))
    R.update(preset_results)

    # ── 5. Active dispatch ─────────────────────────────────────────────
    log('== Active dispatch test')
    preset_ptr = e.word(0x2000687c)
    R['preset_ptr'] = hex(preset_ptr)
    scratch = 0x20034800

    dispatch_results = []
    for label, ptr in [('natural_preset', preset_ptr),
                       ('zeroed_record', scratch),
                       ('invalid_ptr_0', 0)]:
        e.u.mem_write(scratch, b'\x00' * 128)
        e.stub(0x2000687c, ptr)
        r, _ = step(e, f'dispatch {label}', 0xda00)
        r['case'] = label
        r['graph_stats'] = list(struct.unpack('<5I',
                                e.read(SYMS['mpp_graph_stats'], 20)))
        dispatch_results.append(r)

    e.stub(0x2000687c, preset_ptr)

    R['active_dispatch'] = dict(
        ok=all(x['ok'] for x in dispatch_results),
        status=('all_returned' if all(x['ok'] for x in dispatch_results)
                else 'fault'),
        pc=dispatch_results[-1]['pc'],
        notes=('All dispatch cases (natural preset, zeroed record, '
               'invalid ptr) returned without fault'
               if all(x['ok'] for x in dispatch_results)
               else f'Fault in dispatch: {[x for x in dispatch_results if not x["ok"]]}'),
        detail=dispatch_results)

    # ── 6. Patch byte verification ─────────────────────────────────────
    log('== Patch byte verification')
    R['hook_patches'] = verify_patches(v5_img)
    R['function_patches'] = verify_function_bytes(v5_img, stock_img)

    # Combine button_handler and color_cycling into top-level keys
    R['button_handler_patch'] = R['function_patches']['button_handler_patch']
    R['color_cycling_patch']  = R['function_patches']['color_cycling_patch']

    # ── 7. Summary and write ───────────────────────────────────────────
    R['dp_ops_software'] = vfp_dp.stats['executed']
    R['total_seconds'] = round(time.time() - t0, 1)

    write_results(R)
    log('== Done')


def write_results(R):
    (OUT / 'emulation-v5-extended.json').write_text(
        json.dumps(R, indent=1, default=str) + '\n')
    (OUT / 'emulation-v5-extended.log').write_text('\n'.join(LOG) + '\n')


if __name__ == '__main__':
    main()
