#!/usr/bin/env python3
"""Emulate the V5 NG / NV write path (mpp_nam_query) on an r9 image and dump the
marker bytes of all four preset copies before and after.

Expected on r9: NG writes p[27..32] and p[0x7D..0x7E] = 78/1 (mode kept at 2 if
already 2); NV writes p[0x7F] = level and p[0x7D..0x7E] = 78/2. p[33..35] untouched.

Usage: probe_r9_ng.py [payload]
"""
import json, struct, sys
from pathlib import Path

PAYLOAD = sys.argv[1] if len(sys.argv) > 1 else 'out/spcnam01-v5-payload-seeded_r9.bin'
sys.argv = ['x', PAYLOAD]
import probe_audio_gate as P, emulate_v5 as E, emu  # noqa: E402
from unicorn import UC_HOOK_CODE  # noqa: E402
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_R1  # noqa: E402

HERE = Path(__file__).resolve().parent
COPIES = ('live *0x2000687c', 0x200068b4, 0x20006934, 0x20015d98)


def main():
    img = (HERE / PAYLOAD).read_bytes()
    syms = {k: int(v, 16) for k, v in json.loads((HERE / 'out/spcnam01-v5-symbols.json').read_text()).items()}
    e = E.machine(img); P.serve_flash_reads(e, img)
    e.run(struct.unpack_from('<I', img, 4)[0], 0x5b30, timeout_s=180)
    e.u.reg_write(UC_ARM_REG_SP, 0x20035f00); e.u.reg_write(UC_ARM_REG_LR, emu.RET | 1)
    e.run(0x5672, emu.RET, timeout_s=120)
    for a, v in P.CLOCK.items():
        e.stub(a, v)
    assert E.call(e, syms['mpp_bank_service'], timeout=300)['ok']
    w = lambda a: struct.unpack('<I', bytes(e.read(a, 4)))[0]
    replies = []
    e.u.hook_add(UC_HOOK_CODE, lambda u, a, s, d: replies.append(
        bytes(u.mem_read(u.reg_read(UC_ARM_REG_R0), u.reg_read(UC_ARM_REG_R1))).hex()),
        begin=syms['mpp_reply_send'] & ~1, end=syms['mpp_reply_send'] & ~1)
    assert E.call(e, syms['mpp_bank_page'])['ok']
    active = e.u.reg_read(UC_ARM_REG_R0) & 255
    crc = w(syms['mpp_link'] + 20)

    def dump(tag):
        rows = []
        for c in COPIES:
            addr = w(0x2000687c) if isinstance(c, str) else c
            b = bytes(e.read(addr, 128))
            rows.append(dict(copy=c if isinstance(c, str) else hex(c), p27_32=list(b[27:33]),
                             p33_35=list(b[33:36]), p7d_7f=list(b[125:128])))
            print(f'  {tag:6s} {rows[-1]["copy"]:18s} p[27..32]={rows[-1]["p27_32"]} '
                  f'p[33..35]={rows[-1]["p33_35"]} p[0x7D..0x7F]={rows[-1]["p7d_7f"]}')
        return rows

    def send(kind, body):
        msg = bytes([0xf0, 0x43, 0x58, 0x70, 4, 2, ord('N'), ord(kind), 1, 1, active, 1, 0, 0]
                    + [(crc >> (7 * i)) & 127 for i in range(5)] + body + [0xf7])
        e.u.mem_write(0x20030000, msg)
        r = E.call(e, syms['mpp_nam_query'], (0x20030000, len(msg) - 1, 0), timeout=60)
        return r['ok']

    print(f'active slot {active}, model crc {crc:#010x}')
    R = dict(before=dump('before'))
    R['ng_ok'] = send('G', [60, 14, 10, 16, 90, 52])
    R['after_ng'] = dump('NG')
    R['nv_ok'] = send('V', [40])
    R['after_nv'] = dump('NV')
    R['replies'] = replies
    print('replies', replies)
    ok = all(r['p7d_7f'][:2] == [78, 1] and r['p27_32'] == [60, 14, 10, 16, 90, 52] and r['p33_35'] == [50, 50, 7]
             for r in R['after_ng'])
    ok &= all(r['p7d_7f'] == [78, 2, 40] and r['p27_32'] == [60, 14, 10, 16, 90, 52] and r['p33_35'] == [50, 50, 7]
              for r in R['after_nv'])
    R['pass'] = bool(ok)
    print('NG/NV marker path:', 'PASS' if ok else 'FAIL')
    (HERE / 'out/r9-work/ng-nv.json').write_text(json.dumps(R, indent=1) + '\n')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
