#!/usr/bin/env python3
"""Independently verify PP V3.0.5 -> Space V3.0.4 address pairs from disassembly.

code: mnemonic similarity of the PP function vs the Space function, plus the
      best-scoring Space location for the PP signature over the whole code image.
ram:  every PP instruction that PC-relatively loads the PP literal is located;
      its 20-instruction mnemonic context is matched in Space and the literal
      loaded by the corresponding Space instruction is recorded (a "vote").
Usage: verify_relocs.py PP:SP [PP:SP ...]
"""
import struct, sys
from collections import Counter
from pathlib import Path
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from capstone.arm import ARM_OP_MEM, ARM_REG_PC

RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
PP = (RF / 'plugpro-firmware-pure.bin').read_bytes()
SP = (RF / 'space-firmware-pure.bin').read_bytes()
CODE_END = 0x2c000
cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); cs.detail = True
cs2 = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); cs2.skipdata = True

_lin = {}


def linear(b, key):
    if key not in _lin:
        _lin[key] = [(i.address, i.mnemonic, i.size) for i in cs2.disasm(b[0x400:CODE_END], 0x400)]
    return _lin[key]


def mnems(b, a, n):
    return [i.mnemonic for i in cs.disasm(b[a:a + 8 * n], a)][:n]


def lit_of(b, ins):
    for o in ins.operands:
        if o.type == ARM_OP_MEM and o.mem.base == ARM_REG_PC:
            t = ((ins.address + 4) & ~3) + o.mem.disp
            return struct.unpack_from('<I', b, t)[0]


def best(sig, b, key, top=3):
    lin = linear(b, key); m = [x[1] for x in lin]; n = len(sig); res = []
    for k in range(len(m) - n):
        if m[k] != sig[0]:
            continue
        s = sum(x == y for x, y in zip(m[k:k + n], sig))
        if s >= n - 4:
            res.append((s, lin[k][0]))
    return sorted(res, reverse=True)[:top]


def code_pair(pp, sp, n=32):
    a, b = mnems(PP, pp & ~1, n), mnems(SP, sp & ~1, n)
    sim = sum(x == y for x, y in zip(a, b))
    bs = best(a, SP, 'sp')
    top = bs[0][1] if bs else None
    unique = len([x for x in bs if x[0] == bs[0][0]]) == 1 if bs else False
    ok = sim >= n - 3 and top == (sp & ~1) and unique
    return ok, f'sim {sim}/{n}; best SP {[(s, hex(x)) for s, x in bs]}'


def loaders(b, lit_value, key):
    """All PC-relative loads in the code image whose literal equals lit_value."""
    out = []
    for addr, mn, size in linear(b, key):
        if not mn.startswith(('ldr', 'vldr')):
            continue
        ins = next(cs.disasm(b[addr:addr + size], addr, count=1), None)
        if ins and lit_of(b, ins) == lit_value:
            out.append(addr)
    return out


def bl_sites(b, target, key):
    out = []
    for addr, mn, size in linear(b, key):
        if mn in ('bl', 'b.w', 'b') and size == 4:
            ins = next(cs.disasm(b[addr:addr + 4], addr, count=1), None)
            if ins and ins.op_str.startswith('#') and int(ins.op_str[1:], 0) == target & ~1:
                out.append(addr)
    return out


def value_at(b, ins):
    if ins.mnemonic in ('bl', 'b.w', 'b') and ins.op_str.startswith('#'):
        return int(ins.op_str[1:], 0) | 1
    return lit_of(b, ins)


def site_votes(pp_value, sites):
    lin_pp = linear(PP, 'pp'); idx = {a: k for k, (a, _, _) in enumerate(lin_pp)}
    lin_sp = linear(SP, 'sp'); sidx_of = {a: j for j, (a, _, _) in enumerate(lin_sp)}
    votes = Counter(); where = []
    for L in sites:
        k = idx.get(L)
        if k is None:
            votes['unaligned-site'] += 1; continue
        got = None
        for ctx, pre in ((20, 8), (32, 12), (48, 20), (64, 28)):
            s = max(0, k - pre)
            sig = [x[1] for x in lin_pp[s:s + ctx]]; off = k - s
            cands = best(sig, SP, 'sp', top=2)
            if cands and cands[0][0] >= ctx - 3 and not (len(cands) > 1 and cands[0][0] == cands[1][0]):
                got = (cands[0][1], off); break
        if not got:
            votes['ambiguous'] += 1; continue
        a, _, size = lin_sp[sidx_of[got[0]] + got[1]]
        ins = next(cs.disasm(SP[a:a + size], a, count=1), None)
        v = value_at(SP, ins) if ins else None
        votes[hex(v) if v is not None else 'none'] += 1
        where.append(f'{L:#x}->{a:#x}')
    return votes, where


def pair(pp, sp):
    sites = loaders(PP, pp, 'pp')
    if pp < 0x20000000:
        sites += bl_sites(PP, pp, 'pp')
    votes, where = site_votes(pp, sites)
    good = votes.get(hex(sp), 0)
    bad = {k: c for k, c in votes.items() if k not in (hex(sp), 'ambiguous')}
    ok = good > 0 and not bad
    extra = ''
    if pp < 0x20000000:
        a, b = mnems(PP, pp & ~1, 16), mnems(SP, sp & ~1, 16)
        extra = f'; body mnem-sim {sum(x == y for x, y in zip(a, b))}/16'
    return ok, f'PP sites {len(sites)}; votes {dict(votes)}{extra}; {",".join(where[:3])}'


def main():
    for arg in sys.argv[1:]:
        p, s = [int(x, 16) for x in arg.split(':')]
        ok, why = pair(p, s)
        print(f"{'PASS' if ok else 'FAIL'} PP {p:#x} -> SP {s:#x}: {why}")


if __name__ == '__main__':
    main()
