#!/usr/bin/env python3
"""Extended emulation (offline only): residual gaps after boot -> 0x5b30.

Per image (stock reference, v2 control, v5):
  1. reset -> 0x5b30 (same machine/stubs as emulate_v5.py), logging every stock
     codec write 0x9e6d(device, reg, data, size) with the byte at *data;
  2. amp_init: call the stock entry 0x5672 with LR=RET. 0x5b30 is a tail call
     (`pop {r4,lr}; b.w 0x5672`), so the earlier 0x5b34 return point was never valid;
  3. ITCM 0xc718/0xd034 vs stock payload; banktext; codec table; mpp_link;
  4. fake I2S/DMA IRQ: call the IRQ word @0x25fe0 (stock 0xac4d / v5 mpp_link_irq),
     zero rx, sentinel tx, half selected via eDMA TCD word 0x40071018;
     v5 additionally with mpp_link.running forced to 1 (synthetic: no model loaded);
  5. preset_select 0x73d0 slot 0 and 1, then bank_service 0x568a x2;
  6. active dispatcher 0xda00: natural preset, zeroed 128-byte record, invalid pointer.
No write hooks (Unicorn IT-block defect); writes are found by snapshot diff.
"""
import json, struct, sys, time
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
import emu, vfp_dp
import emulate_v5 as E

HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
STOCK = E.IMAGES['stock'].read_bytes()
SYMS = {k: int(v, 16) for k, v in json.loads((OUT / 'spcnam01-v5-symbols.json').read_text()).items()}
LINK = SYMS['mpp_link']
CODEC_TABLE = 0x20000274
RX, TX = (0x2001a800, 0x2001a880), (0x2001a900, 0x2001a980)
TCD = 0x40071018
CLOCK = {0x400ec000: 0x46, 0x400ec004: 23, 0x400ec00c: 1, 0x400ec010: 100000}
ENTRY = {'amp_init_stub': 0x5672, 'v5_amp_init': SYMS['mpp_stock_amp_init'] & ~1,
         'audio_cb_stub': 0x11444, 'v5_probe_audio': SYMS['mpp_probe_audio'] & ~1,
         'preset_stub': 0x73d0, 'v5_preset_select': SYMS['mpp_stock_preset_select'] & ~1,
         'dispatch_stub': 0xda00, 'v5_active_dispatch': SYMS['mpp_active_dispatch'] & ~1,
         'bank_service_stub': 0x568a, 'v5_bank_service': SYMS['mpp_bank_service'] & ~1,
         'stock_irq': 0xac4c, 'v5_link_irq': SYMS['mpp_link_irq'] & ~1, 'stock_158ad': 0x158ac,
         'stock_chain_6f99': 0x6f98, 'amp_process_stub': 0x5460, 'v5_amp_process': SYMS['mpp_stock_amp_process'] & ~1,
         'stock_d909': 0xd908, 'codec_startup_site_a114': 0xa114, 'audio_start_a83c': 0xa83c}
LOG = []


def log(*a):
    s = ' '.join(str(x) for x in a); LOG.append(s); print(s, flush=True)


def link(e):
    n = ('magic', 'schema', 'ready', 'callbacks', 'faults', 'model_crc', 'generation', 'runs',
         'timer_max', 'running', 'context_rejections', 'last_output_bits')
    return dict(zip(n, struct.unpack('<12I', e.read(LINK, 48))))


def step(e, name, entry, args=(), timeout=30):
    snap = e.snapshot(); t = time.time()
    r = E.call(e, entry, args, timeout=timeout)
    d = emu.Emu.diff(snap, e.snapshot())
    r.update(seconds=round(time.time() - t, 1), ram_words_changed=len(d))
    log(f'  {name}: ok={r["ok"]} status={r["status"]} pc={r["pc"]} events={r["events"]} '
        f'changed={len(d)} t={r["seconds"]}s')
    return r, d


def run_image(name, img):
    t0 = time.time(); log(f'== {name}')
    e = E.machine(img)
    hits = {k: 0 for k in ENTRY}
    for k, a in ENTRY.items():
        e.u.hook_add(UC_HOOK_CODE, lambda u, x, s, d, k=k: hits.__setitem__(k, hits[k] + 1), begin=a, end=a)
    codec = []

    def cw(u, a, s, d):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        try:
            v = bytes(u.mem_read(r[2], 1))[0] if r[3] == 1 else None
        except Exception:
            v = None
        codec.append(dict(dev=hex(r[0]), reg=r[1], data=hex(r[2]), size=r[3], value=None if v is None else hex(v)))
    e.u.hook_add(UC_HOOK_CODE, cw, begin=0x9e6c, end=0x9e6c)
    regs = {}
    def cw_val(u, a, s, d):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if r[3] == 1:
            regs[(r[0], r[1])] = bytes(u.mem_read(r[2], 1))[0]
    e.u.hook_add(UC_HOOK_CODE, cw_val, begin=0x9e6c, end=0x9e6c)
    readbacks = []

    # Codec I2C read 0x9f3e(device, reg, data, size): modelled as a register file
    # (returns the last value written). Generic poll escape cannot complete it.
    def cr(u, a, s, d):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        v = regs.get((r[0], r[1]), 0)
        u.mem_write(r[2], bytes([v]) * max(1, r[3]))
        readbacks.append((r[1], hex(v)))
        u.reg_write(UC_ARM_REG_R0, 0); u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    e.u.hook_add(UC_HOOK_CODE, cr, begin=0x9f3e, end=0x9f3e)
    e.readbacks = readbacks
    R = dict(steps={})
    st = e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=120)
    pc = e.u.reg_read(UC_ARM_REG_PC)
    R['boot_to_5b30'] = dict(ok=pc == 0x5b30 and st == 'stopped', status=st, pc=hex(pc), events=e.events[:2],
                             seconds=round(time.time() - t0, 1))
    log(f'  boot: {R["boot_to_5b30"]}')
    R['codec_writes_boot'] = codec[:]
    R['codec_table_after_boot'] = e.read(CODEC_TABLE, 0x40).hex()
    if not R['boot_to_5b30']['ok']:
        return R, e, hits
    main_sp, main_lr = e.u.reg_read(UC_ARM_REG_SP), e.u.reg_read(UC_ARM_REG_LR)
    R['main_return'] = dict(sp=hex(main_sp), lr=hex(main_lr))
    snap = e.snapshot(); t = time.time(); e.events.clear()
    e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    st = e.run(0x5672, emu.RET, timeout_s=120)
    pc = e.u.reg_read(UC_ARM_REG_PC); d = emu.Emu.diff(snap, e.snapshot())
    r = dict(ok=st == 'stopped' and pc == emu.RET and not e.events, status=st, pc=hex(pc), events=e.events[:2],
             seconds=round(time.time() - t, 1), ram_words_changed=len(d), sp_after=hex(e.u.reg_read(UC_ARM_REG_SP)))
    log(f'  amp_init (0x5672 on main stack, LR=RET): {r}')
    R['steps']['amp_init'] = r
    R['amp_init_writes_codec_table'] = [hex(a) for a in d if CODEC_TABLE <= a < CODEC_TABLE + 0x40]
    if r['ok']:
        # Resume main exactly where the tail call returns (LR at 0x5b30) through codec
        # startup (0xa0e8 -> 0xa114) and audio start (0xa83c) to the main-loop head.
        n0 = len(codec); snap = e.snapshot(); t = time.time(); e.events.clear()
        e.u.reg_write(UC_ARM_REG_SP, main_sp)
        st = e.run(main_lr & ~1, 0x5c9a, timeout_s=180)
        pc = e.u.reg_read(UC_ARM_REG_PC); d = emu.Emu.diff(snap, e.snapshot())
        r2 = dict(ok=st == 'stopped' and pc == 0x5c9a and not e.events, status=st, pc=hex(pc), events=e.events[:2],
                  seconds=round(time.time() - t, 1), ram_words_changed=len(d))
        log(f'  main init 0x5c66 -> loop head 0x5c9a: {r2}')
        R['steps']['main_init_to_loop'] = r2
        R['codec_writes_main_init'] = codec[n0:]
        R['main_init_writes_codec_table'] = [hex(a) for a in d if CODEC_TABLE <= a < CODEC_TABLE + 0x40]
        R['codec_table_after_main_init'] = e.read(CODEC_TABLE, 0x40).hex()
        if not r2['ok']:
            r = r2
    R['itcm'] = {hex(a): dict(now=e.read(a, 32).hex(), stock=STOCK[a:a + 32].hex(),
                              differs_from_stock=e.read(a, 32) != STOCK[a:a + 32]) for a in (0xc718, 0xd034)}
    R['codec_table_after_amp_init'] = e.read(CODEC_TABLE, 0x40).hex()
    R['bank_ram'] = e.read(0x2030f000, 0x4f10)
    if name != 'stock':
        R['link_after_amp_init'] = link(e)
    if not r['ok']:
        log('  amp_init/main init failed -> remaining steps skipped')
        R['skipped'] = 'amp_init or main-init failure'
        return R, e, hits
    for a, v in CLOCK.items():
        e.stub(a, v)
    R['gpt_24MHz_word_0x20014928'] = hex(e.word(0x20014928))
    irq = struct.unpack_from('<I', img, 0x25fe0)[0]
    R['irq_word'] = hex(irq)

    def audio(label, n=4):
        out = []
        for k in range(n):
            h = k & 1
            e.u.mem_write(RX[0], b'\0' * 0x100)
            e.u.mem_write(TX[0], b'\xa5' * 0x100)
            e.stub(TCD, 0x2001aaa0 if h == 0 else 0x2001ab00)
            cb0 = hits['audio_cb_stub']
            r, _ = step(e, f'{label} irq#{k} half{h}', irq)
            tx = e.read(TX[h], 0x80); other = e.read(TX[h ^ 1], 0x80)
            r.update(half=h, callback_entered=hits['audio_cb_stub'] > cb0,
                     tx_half_written=tx != b'\xa5' * 0x80, tx_half_all_zero=tx == b'\0' * 0x80,
                     other_half_untouched=other == b'\xa5' * 0x80)
            if name != 'stock':
                r['link'] = link(e)
            out.append(r)
            if not r['ok']:
                break
        return out
    R['steps']['audio_irq'] = audio('audio')
    if name == 'v5' and all(x['ok'] for x in R['steps']['audio_irq']):
        l = link(e)
        e.u.mem_write(LINK + 0x24, (1).to_bytes(4, 'little'))
        R['steps']['audio_irq_forced_running_gpt_unmodelled'] = audio('audio(forced running=1, GPT ticks=0)', 2)
        R['link_after_forced_gpt_unmodelled'] = link(e)
        # Stock GPT block-time counter (written by 0x9771) is not modelled; pin 50 ticks.
        gpt = {'on': True}

        def g(u, kind, addr, size, value, data):
            if gpt['on']:
                u.mem_write(0x2001492c, (50).to_bytes(4, 'little'))
        e.u.hook_add(emu.UC_HOOK_MEM_READ, g, begin=0x2001492c, end=0x2001492f)
        e.u.mem_write(LINK + 0x24, (1).to_bytes(4, 'little'))
        R['steps']['audio_irq_forced_running'] = audio('audio(forced running=1, GPT ticks=50)')
        gpt['on'] = False
        R['link_after_forced'] = link(e)
        R['link_before_forced'] = l
    R['steps']['preset_select'] = []
    for slot in (0, 1):
        r, d = step(e, f'preset_select slot {slot}', 0x73d0, (slot,))
        R['steps']['preset_select'].append(r)
    R['steps']['bank_service'] = [step(e, f'bank_service #{k}', 0x568a)[0] for k in range(2)]
    preset = e.word(0x2000687c); R['preset_ptr_0x2000687c'] = hex(preset)
    scratch = 0x20034800
    R['steps']['dispatch'] = []
    for label, ptr in (('natural', preset), ('natural', preset), ('zeroed record', scratch),
                       ('zeroed record', scratch), ('invalid ptr 0', 0)):
        e.u.mem_write(scratch, b'\0' * 128)
        e.stub(0x2000687c, ptr)
        r, _ = step(e, f'dispatch {label}', 0xda00)
        if name != 'stock':
            r['graph_stats'] = list(struct.unpack('<5I', e.read(SYMS['mpp_graph_stats'], 20)))
        r['case'] = label
        R['steps']['dispatch'].append(r)
    e.stub(0x2000687c, preset)
    R['steps']['audio_irq_after'] = audio('audio(after)', 2)
    R['seconds'] = round(time.time() - t0, 1)
    return R, e, hits


def main():
    elf = ELFFile(open(OUT / 'build-v5/nam-link-offline.elf', 'rb'))
    banktext = elf.get_section_by_name('.banktext').data()
    which = sys.argv[1:] or ['stock', 'v2', 'v5']
    res = {}
    for n in which:
        R, e, hits = run_image(n, E.IMAGES[n].read_bytes())
        R['entry_hits'] = {k: v for k, v in hits.items() if v}
        R['poll_escapes'] = len(e.poll_flips)
        if 'bank_ram' in R:
            R['banktext_in_ram'] = R.pop('bank_ram')[:len(banktext)] == banktext
        res[n] = R
    res['dp_ops_software'] = vfp_dp.stats['executed']
    if 'stock' in res and 'v5' in res:
        s, v = res['stock'], res['v5']
        tb = lambda x: bytes.fromhex(x)
        a, b = tb(s['codec_table_after_main_init']), tb(v['codec_table_after_main_init'])
        cs = s['codec_writes_boot'] + s['codec_writes_main_init']
        cv = v['codec_writes_boot'] + v['codec_writes_main_init']
        res['codec_compare'] = dict(
            table_bytes_differing_after_main_init=[dict(addr=hex(CODEC_TABLE + i), stock=hex(a[i]), v5=hex(b[i]))
                                                   for i in range(len(a)) if a[i] != b[i]],
            reg10_writes_stock=[w for w in cs if w['reg'] == 10],
            reg10_writes_v5=[w for w in cv if w['reg'] == 10],
            writes_differing=[(i, x, y) for i, (x, y) in enumerate(zip(cs, cv)) if x != y],
            write_count=(len(cs), len(cv)),
            main_init_table_words_written=dict(stock=s['main_init_writes_codec_table'], v5=v['main_init_writes_codec_table']))
    (OUT / 'emulation-v5-extended.json').write_text(json.dumps(res, indent=1, default=str) + '\n')
    (OUT / 'emulation-v5-extended.log').write_text('\n'.join(LOG) + '\n')
    log(json.dumps(res.get('codec_compare'), indent=1))


if __name__ == '__main__':
    main()
