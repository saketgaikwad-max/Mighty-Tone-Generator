#!/usr/bin/env python3
"""List stock addresses referenced by a linked ELF (literal words + direct branches).

Joins each with the composed V1.5.6->Space relocation map and its confidence.
Usage: stock_refs.py <elf> [--json out.json]
"""
import json, struct, sys
from pathlib import Path
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
UP = Path.home() / 'Guitar/.research/mighty-nam/firmware/ports/v3/relocations.json'
OWN = [(0x1efe8, 0x1f170), (0x1e8fc, 0x1ea84), (0x1f35c, 0x20730),
       (0x2030f000, 0x20314800), (0x202e4020, 0x2030f000)]


def own(v):
    return any(a <= (v & ~1) < b for a, b in OWN)


def classify(v):
    if 0x400 <= v < 0x2c000:
        return 'code' if v & 1 else 'code-even'
    if 0x20000000 <= v < 0x20400000:
        return 'ram'
    if 0x30040000 <= v < 0x31000000:
        return 'flash'
    if 0x40000000 <= v < 0x60000000 or v >= 0xe0000000:
        return 'mmio'
    return None


def refs(elf_path):
    out = {}
    with open(elf_path, 'rb') as f:
        e = ELFFile(f)
        funcs = sorted((s['st_value'] & ~1, s['st_size'], s.name)
                       for s in e.get_section_by_name('.symtab').iter_symbols()
                       if s['st_info']['type'] == 'STT_FUNC' and s['st_size'])
        secs = [(s['sh_addr'], s.data(), s.name) for s in e.iter_sections()
                if s['sh_flags'] & 2 and s['sh_type'] != 'SHT_NOBITS' and s['sh_size']]
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)

    def owner(a):
        for fa, n, name in funcs:
            if fa <= a < fa + n:
                return name
        return '?'

    import re
    cs.detail = True
    from capstone.arm import ARM_OP_MEM, ARM_REG_PC, ARM_OP_IMM, ARM_OP_REG

    def word_at(a):
        for base, data, _ in secs:
            if base <= a <= base + len(data) - 4:
                return struct.unpack_from('<I', data, a - base)[0]

    def add(v, how, name):
        k = classify(v)
        if k and not own(v):
            out.setdefault(v, set()).add((how, name))

    for fa, n, name in funcs:
        for base, data, _ in secs:
            if not base <= fa < base + len(data):
                continue
            movw = {}
            for ins in cs.disasm(data[fa - base:fa - base + n], fa):
                m = ins.mnemonic
                if m in ('bl', 'b', 'b.w', 'blx') and ins.op_str.startswith('#'):
                    t = int(ins.op_str[1:], 0)
                    if not (base <= t < base + len(data)):
                        add(t | 1, 'branch', name)
                ops = ins.operands
                for o in ops:
                    if o.type == ARM_OP_MEM and o.mem.base == ARM_REG_PC:
                        w = word_at(((ins.address + 4) & ~3) + o.mem.disp)
                        if w is not None:
                            add(w, 'lit', name)
                if m.startswith('movw') and len(ops) == 2 and ops[1].type == ARM_OP_IMM:
                    old = movw.get(ops[0].reg)
                    if old is not None and old & 1 and old >= 0x400:
                        add(old, 'movw', name)
                    movw[ops[0].reg] = ops[1].imm
                elif m.startswith('movt') and len(ops) == 2 and ops[0].reg in movw:
                    add((ops[1].imm << 16) | movw.pop(ops[0].reg), 'movw/t', name)
            for v in movw.values():
                if v & 1 and v >= 0x400:
                    add(v, 'movw', name)
    return out


def main():
    elf = sys.argv[1]
    comp = json.loads((RF / 'space-relocations-composed.json').read_text())
    det = json.loads((RF / 'space-relocations-detail.json').read_text())['entries']
    up = json.loads(UP.read_text())
    rev = {}
    for k156, sp in comp.items():
        rev.setdefault(int(sp, 16), []).append(k156)
    rows = []
    for v, users in sorted(refs(elf).items()):
        ks = rev.get(v, [])
        pp = [up.get(k) for k in ks]
        conf = [det.get(p, {}).get('confidence') if p else None for p in pp]
        meth = [det.get(p, {}).get('method') if p else None for p in pp]
        rows.append(dict(space=hex(v), kind=classify(v), v156=ks, pp=pp, conf=conf, method=meth,
                         users=sorted({u for _, u in users})[:4]))
    for r in rows:
        print(f"{r['space']:>11} {r['kind']:5} 156={','.join(r['v156']) or '-':9} pp={','.join(p or '-' for p in r['pp']) or '-':10} "
              f"{','.join(str(c) for c in r['conf']) or 'UNMAPPED':9} {','.join(str(m) for m in r['method'])[:22]:22} {','.join(r['users'])[:60]}")
    if '--json' in sys.argv:
        Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    main()
