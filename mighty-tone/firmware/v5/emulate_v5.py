#!/usr/bin/env python3
"""Unicorn emulation from the reset vector: stock vs v2 (flashed, failing) vs v5. Offline only.

Per image: boot reset -> 0x5b30 (stock amp-init caller); execute the real call
0x5b30 (bl 0x5672) until its return point 0x5b34; then bounded calls:
amp_process 0x5460 x3, preset_select 0x73d0(0), audio callback 0x11444 x4,
active dispatcher 0xda00 x3, IRQ word @0x25fe0 x3. RAM writes are found by
snapshot diff (Unicorn write hooks corrupt IT blocks; see it_bug_test.py).
Stubs are identical for all images (see VERIFICATION-V5.md section 6).
"""
import hashlib, itertools, json, struct
from pathlib import Path
from elftools.elf.elffile import ELFFile
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
import emu, vfp_dp

HERE = Path(__file__).resolve().parent
RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
IMAGES = {'stock': RF / 'space-firmware-pure.bin',
          'v2': HERE.parent / 'spcnam01-payload-v2.bin',
          'v5': HERE / 'out/spcnam01-v5-payload.bin'}
STATE = (0x202e4020, 0x2030f000); BANKCODE = (0x2030f000, 0x20314800); STACK = (0x20030000, 0x20036000)
SCRATCH = 0x20034000
ASSERT = 0x6cb8
AI_ACCESS = 0xd590
AI_SEED = {0x00: 0x29, 0x30: 0x0fffffff}
WATCH = (0x5672, 0x568a, 0xa114, 0xd2e8, 0x5460, 0x11444, 0x73d0, 0xda00, ASSERT)


def machine(img):
    e = emu.Emu(img, ram_fill=0)
    t = itertools.count()
    e.tick(); e.pin({0x40c84270: lambda: (20 << 8) | (0xffffc0ff if next(t) & 1 else 0)})
    e.auto_poll(); e.short_memtest()
    # SDK assert(freq) fires because emulated CCM/ANADIG PLL fields read 0; make ASSERT return (all images).
    e.u.mem_write(ASSERT, b'\x70\x47')
    # ANATOP analog-interface access 0xd590(itf, write, reg, data): model as a register file.
    e.ai = {}

    def ai(u, a, s, d):
        r = [u.reg_read(x) for x in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)]
        if r[1]:
            e.ai[(r[0], r[2])] = r[3]
        u.reg_write(UC_ARM_REG_R0, e.ai.get((r[0], r[2]), AI_SEED.get(r[2], 0)) if not r[1] else 0)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    e.u.hook_add(UC_HOOK_CODE, ai, begin=AI_ACCESS, end=AI_ACCESS)
    e.hits = {a: 0 for a in WATCH}
    for a in WATCH:
        e.u.hook_add(UC_HOOK_CODE, lambda u, addr, s, d: e.hits.__setitem__(addr, e.hits[addr] + 1), begin=a, end=a)
    return e


def call(e, entry, args=(), timeout=20):
    u = e.u
    for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
        u.reg_write(r, v)
    u.reg_write(UC_ARM_REG_SP, 0x20035f00); u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.events.clear()
    st = e.run(entry, emu.RET, timeout_s=timeout)
    pc = u.reg_read(UC_ARM_REG_PC)
    return dict(ok=(st == 'stopped' and pc == emu.RET and not e.events), status=st, pc=hex(pc), events=e.events[:2])


def run_image(name, path):
    img = path.read_bytes()
    e = machine(img)
    out = {}
    st = e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=120)
    pc = e.u.reg_read(UC_ARM_REG_PC)
    out['boot_to_5b30'] = dict(ok=(pc == 0x5b30 and st == 'stopped'), status=st, pc=hex(pc), events=e.events[:2],
                               hook_site_hits_during_boot={hex(k): v for k, v in e.hits.items() if v})
    writes = set(); steps = []
    snap = e.snapshot()
    e.events.clear()
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00)
    st = e.run(0x5b30, 0x5b34, timeout_s=900)
    pc = e.u.reg_read(UC_ARM_REG_PC)
    r = dict(ok=(pc == 0x5b34 and st == 'stopped' and not e.events), status=st, pc=hex(pc), events=e.events[:2])
    new = e.snapshot(); writes |= set(emu.Emu.diff(snap, new)); snap = new
    steps.append(('amp_init_via_0x5b30', r))
    out['banktext'] = e.read(0x2030f000, 0x5000)
    if r['ok']:
        e.stub(0x400ec000, e.word(0x400ec000) or 0x46)
        f = [SCRATCH + 0x20 * k for k in range(4)]
        plan = [('amp_process', 0x5460, f)] * 3 + [('preset_select', 0x73d0, (0,))] + \
               [('audio_cb', 0x11444, (0x2001a800, 0x2001a900))] * 3 + [('audio_cb', 0x11444, (0x2001a880, 0x2001a980))] + \
               [('dispatch', 0xda00, ())] * 3 + [('irq', struct.unpack_from('<I', img, 0x25fe0)[0], ())] * 3
        for k, (label, entry, args) in enumerate(plan):
            r = call(e, entry, args)
            new = e.snapshot(); writes |= set(emu.Emu.diff(snap, new)); snap = new
            steps.append((f'{label}#{k}', r))
            if not r['ok']:
                break
    out['steps'] = steps
    out['writes'] = writes
    out['hits_total'] = {hex(k): v for k, v in e.hits.items() if v}
    return out, e


def ranges(addrs, gap=0x40):
    rs = []; s = p = None
    for a in sorted(addrs):
        if s is None:
            s = p = a
        elif a - p > gap:
            rs.append((s, p + 4)); s = p = a
        else:
            p = a
    if s is not None:
        rs.append((s, p + 4))
    return rs


def main():
    elf = ELFFile(open(HERE / 'out/build-v5/nam-link-offline.elf', 'rb'))
    banktext = elf.get_section_by_name('.banktext').data()
    syms = json.loads((HERE / 'out/spcnam01-v5-symbols.json').read_text())
    res = {}; machines = {}
    for n, p in IMAGES.items():
        res[n], machines[n] = run_image(n, p)
    summary = {}
    for n, r in res.items():
        summary[n] = dict(boot=r['boot_to_5b30'], hits_total=r['hits_total'],
                          steps={k: ('ok' if v['ok'] else v) for k, v in r['steps']})
    st, v5 = res['stock'], res['v5']
    inside = lambda a, rg: rg[0] <= a < rg[1]
    extra = {a for a in v5['writes'] - st['writes']
             if not (inside(a, STATE) or inside(a, BANKCODE) or inside(a, STACK))}
    m5 = machines['v5']
    summary['checks'] = dict(
        same_return_points_stock_v5=[k for k, _ in st['steps']] == [k for k, _ in v5['steps']] and
        all(a['ok'] == b['ok'] for (_, a), (_, b) in zip(st['steps'], v5['steps'])),
        v5_banktext_copied=v5['banktext'][:len(banktext)] == banktext,
        v5_bank_boot_done=m5.word(int(syms['mpp_bank_boot_done'], 16)) if 'mpp_bank_boot_done' in syms else None,
        v5_writes_not_in_STATE_BANKCODE_stack_or_stock_set=[(hex(a), hex(b)) for a, b in ranges(extra)],
        dp_ops_software=vfp_dp.stats['executed'],
        poll_escapes={n: len(m.poll_flips) for n, m in machines.items()},
    )
    (HERE / 'out/emulation-v5.json').write_text(json.dumps(summary, indent=1) + '\n')
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
