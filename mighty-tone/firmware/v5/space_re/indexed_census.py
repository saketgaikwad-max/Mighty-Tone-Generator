#!/usr/bin/env python3
"""Census of [preset + index + imm] accesses (indexed parameter blocks) for a pointer global.
Usage: indexed_census.py sp|pp GLOBAL"""
import sys
sys.path.insert(0, __file__.rsplit('/', 2)[0])
import verify_relocs as V
from capstone.arm import ARM_OP_MEM, ARM_OP_REG
from collections import defaultdict
which, g = sys.argv[1], int(sys.argv[2], 16)
B = V.SP if which == 'sp' else V.PP
L = V.linear(B, which); idx = {a: k for k, (a, _, _) in enumerate(L)}
cs = V.cs
res = defaultdict(set)
for site in V.loaders(B, g, which):
    k = idx[site]
    i0 = next(cs.disasm(B[site:site + L[k][2]], site, count=1))
    A = {i0.operands[0].reg}; P = set(); X = set()
    for j in range(k + 1, min(k + 40, len(L))):
        a, mn, sz = L[j]
        i = next(cs.disasm(B[a:a + sz], a, count=1), None)
        if i is None or mn in ('b', 'b.w', 'bx', 'pop', 'pop.w') or mn.startswith('pop'):
            break
        if mn in ('bl', 'blx'):
            for s in (A, P, X): s -= {66, 67, 68, 69, 78}
            continue
        ops = i.operands
        mems = [o for o in ops if o.type == ARM_OP_MEM]
        dst = ops[0].reg if ops and ops[0].type == ARM_OP_REG else None
        if mems:
            m = mems[0].mem
            if m.base in X and m.index == 0:
                res[m.disp].add(f'{mn}@{a:#x}')
            if m.base in P and m.index != 0:
                res[('reg', m.disp)].add(f'{mn}@{a:#x}')
            if m.base in A and mn.startswith('ldr') and m.disp == 0 and dst:
                A.discard(dst); P.add(dst); X.discard(dst); continue
        if mn.startswith('add') and dst is not None:
            regs = [o.reg for o in ops if o.type == ARM_OP_REG]
            srcs = regs[1:] if len(regs) == 3 else regs
            if any(r in P for r in srcs) and len(regs) >= 2:
                X.add(dst); P.discard(dst) if dst not in srcs[:0] else None; continue
        if dst is not None and not mn.startswith(('str', 'cmp', 'tst', 'vstr', 'cmn')):
            A.discard(dst); P.discard(dst); X.discard(dst)
for k in sorted(res, key=str):
    s = sorted(res[k]); print(f'  {k!s:>12} n={len(s):3d} ' + ' '.join(s[:8]))
