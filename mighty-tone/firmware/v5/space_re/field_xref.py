#!/usr/bin/env python3
"""Field-offset cross-reference for pointer globals, PP V3.0.5 vs Space V3.0.4.

For a global G that holds a pointer (e.g. 0x2000687c -> live preset record),
every code site that PC-relatively loads &G is found. From that site a short
forward register-tracking pass marks:
  A = register holding &G
  P = register holding *(&G + disp)            (the pointed-to struct)
and records every load/store whose base register is P (offset = imm disp).

Matched PP<->Space sites (same mnemonic context, as verify_relocs.py) are
aligned instruction-by-instruction, so each PP access offset is paired with
the Space offset used by the corresponding instruction ("votes").
Usage: field_xref.py PP_G SP_G DISP [--sp-only]
"""
import sys
from collections import Counter, defaultdict
sys.path.insert(0, __file__.rsplit('/', 2)[0])
import verify_relocs as V
from capstone.arm import ARM_OP_MEM, ARM_OP_REG, ARM_OP_IMM

cs = V.cs
WIN = 40


def lin(b, key):
    return V.linear(b, key)


def ins_at(b, a, size):
    return next(cs.disasm(b[a:a + size], a, count=1), None)


def track(b, L, k, disp):
    """Forward pass from loader index k. Returns list of (index, mnemonic, offset, is_store, width)."""
    first = ins_at(b, *L[k][::2])
    if first is None or not first.operands:
        return []
    A = {first.operands[0].reg}
    P = set()
    out = []
    for j in range(k + 1, min(k + WIN, len(L))):
        a, mn, size = L[j]
        i = ins_at(b, a, size)
        if i is None:
            break
        if mn.startswith(('b', 'cb', 'pop', 'bx')) and mn not in ('bic', 'bics', 'bfi', 'bfc'):
            if mn in ('bl', 'blx') or mn.startswith(('pop', 'bx')) or mn in ('b', 'b.w'):
                # calls clobber r0-r3/r12; unconditional flow ends linear tracking
                if mn in ('bl', 'blx'):
                    A -= {66, 67, 68, 69, 78}  # r0-r3, r12 (capstone ARM reg ids)
                    P -= {66, 67, 68, 69, 78}
                    continue
                break
            continue
        ops = i.operands
        mems = [o for o in ops if o.type == ARM_OP_MEM]
        dst = ops[0].reg if ops and ops[0].type == ARM_OP_REG else None
        if mems:
            m = mems[0].mem
            if m.base in P and m.index == 0:
                out.append((j - k, mn, m.disp, mn.startswith('str'), mn))
            if m.base in A and mn.startswith('ldr') and m.disp == disp and m.index == 0 and dst is not None:
                A.discard(dst); P.add(dst)
                continue
        if dst is not None and not mn.startswith(('str', 'cmp', 'cmn', 'tst', 'teq', 'vstr', 'vcmp')):
            if mn in ('mov', 'movs') and len(ops) == 2 and ops[1].type == ARM_OP_REG:
                src = ops[1].reg
                if src in P:
                    P.add(dst); continue
                if src in A:
                    A.add(dst); continue
            A.discard(dst); P.discard(dst)
            if mn.startswith('ldrd') and len(ops) > 1 and ops[1].type == ARM_OP_REG:
                A.discard(ops[1].reg); P.discard(ops[1].reg)
    return out


def match_site(k):
    lin_pp = lin(V.PP, 'pp'); lin_sp = lin(V.SP, 'sp')
    sidx = {a: j for j, (a, _, _) in enumerate(lin_sp)}
    for ctx, pre in ((20, 8), (32, 12), (48, 20), (64, 28)):
        s = max(0, k - pre)
        sig = [x[1] for x in lin_pp[s:s + ctx]]
        c = V.best(sig, V.SP, 'sp', top=2)
        if c and c[0][0] >= ctx - 3 and not (len(c) > 1 and c[0][0] == c[1][0]):
            return sidx[c[0][1]] + (k - s)
    return None


def main():
    ppg, spg, disp = int(sys.argv[1], 16), int(sys.argv[2], 16), int(sys.argv[3], 16)
    lin_pp = lin(V.PP, 'pp'); lin_sp = lin(V.SP, 'sp')
    idx = {a: k for k, (a, _, _) in enumerate(lin_pp)}
    sidx = {a: j for j, (a, _, _) in enumerate(lin_sp)}
    votes = defaultdict(Counter)
    sp_matched = set()
    for L in V.loaders(V.PP, ppg, 'pp'):
        k = idx[L]
        j = match_site(k)
        if j is None or V.lit_of(V.SP, ins_at(V.SP, *lin_sp[j][::2])) != spg:
            continue
        sp_matched.add(lin_sp[j][0])
        a = {(o, mn): off for o, mn, off, st, w in track(V.PP, lin_pp, k, disp)}
        b = {(o, mn): off for o, mn, off, st, w in track(V.SP, lin_sp, j, disp)}
        for key, off in a.items():
            votes[(off, key[1])][b.get(key, 'unaligned')] += 1
    print(f'# PP {ppg:#x} -> SP {spg:#x}, deref disp {disp:#x}: matched-site field votes')
    for (off, mn), c in sorted(votes.items()):
        print(f'  PP +{off:#04x} {mn:7} -> ' + ', '.join(f'{k if isinstance(k, str) else hex(k)} x{n}' for k, n in c.most_common()))
    # Space-only census: every offset accessed through the pointer anywhere in Space code
    census = defaultdict(set)
    for L in V.loaders(V.SP, spg, 'sp'):
        for o, mn, off, st, w in track(V.SP, lin_sp, sidx[L], disp):
            census[off].add(f"{mn}@{lin_sp[sidx[L] + o][0]:#x}")
    print(f'# Space census: offsets accessed via *({spg:#x}+{disp:#x}) at {len(V.loaders(V.SP, spg, "sp"))} loader sites')
    for off in sorted(census):
        s = sorted(census[off])
        print(f'  +{off:#04x} ({off:3d}) n={len(s):3d} ' + ' '.join(s[:6]))


if __name__ == '__main__':
    main()
