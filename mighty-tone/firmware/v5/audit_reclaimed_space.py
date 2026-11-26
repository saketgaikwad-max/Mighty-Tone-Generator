#!/usr/bin/env python3
"""Bounded static audit of retired AMP code in exact stock Mighty Space V3.0.4.

Port of upstream research/audit_reclaimed_code.py (V3 constants) to Space:
  span 0x1efe8..0x20730 = AMP models 16 (init only, process at 0x1f170 stays
  stock), 12, 18, 9, 22, 13, 10. Previous function root 0x1edfc = model 17
  process. Descriptor table 0x1da60 (32-byte records, callbacks in fields 6/7).
Differences from upstream, each made explicit rather than bypassed:
  * The raw odd-word scan is limited to the ITCM code image (0..CODE_END).
    Space flash data beyond it contains thousands of coincidental odd words in
    this numeric range (REPORT section B); those bytes are never executed.
  * Within the code image, non-descriptor odd words must be in EXCEPTIONS, and
    each exception is re-proven here: not the target of any PC-relative load
    and located at a decoded instruction boundary (instruction bytes).
  * Model 16's process callback (0x1f171) is outside the reclaimed bytes.
audit_candidate() repeats the external-reference scans on the patched image.
"""
import hashlib, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_GRP_CALL, CS_GRP_JUMP
from capstone.arm import *

STOCK_SHA = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'
LOW, HIGH = 0x1efe8, 0x20730
PREV_ROOT = 0x1edfc
DESC = 0x1da60
CODE_END = 0x2c000
MODELS = {16: (0x1f171, 0x1efe9), 12: (0x1f4e5, 0x1f35d), 18: (0x1f85d, 0x1f6cd), 9: (0x1fba5, 0x1fa2d),
          22: (0x1ff11, 0x1fd79), 13: (0x20249, 0x200b9), 10: (0x20585, 0x203f5)}
# offset -> value; classified instruction-stream coincidences (see check below)
EXCEPTIONS = {0xee64: 0x1f10d, 0xeea8: 0x1f10d, 0xeee8: 0x1f88d, 0x10720: 0x1fd85, 0x153e4: 0x2000b,
              0x1806c: 0x1fef9, 0x18088: 0x1feeb, 0x18ec8: 0x1fa6f}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def _cs(skip=False):
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB); cs.detail = True; cs.skipdata = skip
    return cs


def _linear(b, lo, hi):
    return [i for i in _cs(True).disasm(b[lo:hi], lo) if i.id]


def _pc_lit(i):
    for o in i.operands:
        if o.type == ARM_OP_MEM and o.mem.base == ARM_REG_PC:
            return ((i.address + 4) & ~3) + o.mem.disp


def _recursive(b):
    cs = _cs()
    roots = sorted(v & ~1 for v in [p[1] for p in MODELS.values()] + [p[0] for k, p in MODELS.items() if k != 16])
    roots = sorted(set(roots))
    functions = []; previous_code = set(); previous_literals = set()
    for root, end in zip([PREV_ROOT] + roots, roots + [HIGH]):
        if root == 0x1f170:      # model 16 process: stock, not reclaimed; bounded by model 12 init
            continue
        seen = {}; todo = [root]; calls = []; literals = []
        while todo:
            pc = todo.pop()
            if pc in seen:
                continue
            need(root <= pc < end, 'Control flow crosses selected function boundary: ' + hex(pc))
            i = next(cs.disasm(b[pc:pc + 4], pc, count=1), None); need(i is not None, 'Invalid instruction ' + hex(pc))
            seen[pc] = i; ops = i.operands; imm = [o.imm for o in ops if o.type == ARM_OP_IMM]
            call = i.group(CS_GRP_CALL); jump = i.group(CS_GRP_JUMP)
            returns = (i.id == ARM_INS_BX and ops[0].reg == ARM_REG_LR) or (
                i.id in [ARM_INS_POP, ARM_INS_LDM] and any(o.type == ARM_OP_REG and o.reg == ARM_REG_PC for o in ops))
            a = _pc_lit(i)
            if a is not None:
                literals.append(a)
            if call:
                need(bool(imm), 'Indirect call in selected function needs review ' + hex(pc))
                calls.append(imm[-1]); need(not LOW <= imm[-1] < HIGH or root == PREV_ROOT and False or not LOW <= imm[-1] < HIGH,
                                            'Unexpected call into reclaimed span ' + hex(pc))
            if jump and not call and not returns:
                need(bool(imm), 'Indirect jump needs review ' + hex(pc))
                target = imm[-1]
                if root <= target < end:
                    todo.append(target)
                else:
                    need(i.id == ARM_INS_B and i.cc == ARM_CC_AL, 'Conditional branch escapes function ' + hex(pc))
                    calls.append(target); need(not LOW <= target < HIGH, 'Unexpected tail call into reclaimed span')
            if returns or (jump and not call and i.id not in [ARM_INS_CBZ, ARM_INS_CBNZ] and i.cc == ARM_CC_AL):
                continue
            todo.append(pc + i.size)
        if root == PREV_ROOT:
            previous_code = set(seen); previous_literals = set(literals)
        else:
            functions.append({'entry': hex(root), 'next_function': hex(end), 'reachable_instructions': len(seen),
                              'last_reachable_instruction': hex(max(seen)),
                              'direct_call_or_tail_targets': [hex(x) for x in sorted(set(calls))]})
    return functions, previous_code, previous_literals


def _decode(b, root, end):
    """Recursive decode of one function; returns (reachable instruction addrs, literal addrs)."""
    cs = _cs(); seen = set(); todo = [root]; lits = set()
    while todo:
        pc = todo.pop()
        if pc in seen or not root <= pc < end:
            continue
        i = next(cs.disasm(b[pc:pc + 4], pc, count=1), None); need(i is not None, 'Invalid instruction ' + hex(pc))
        seen.add(pc); ops = i.operands
        a = _pc_lit(i)
        if a is not None:
            lits.add(a)
        jump = i.group(CS_GRP_JUMP); call = i.group(CS_GRP_CALL)
        returns = (i.id == ARM_INS_BX and ops[0].reg == ARM_REG_LR) or (
            i.id in [ARM_INS_POP, ARM_INS_LDM] and any(o.type == ARM_OP_REG and o.reg == ARM_REG_PC for o in ops))
        if jump and not call and not returns:
            imm = [o.imm for o in ops if o.type == ARM_OP_IMM]
            if imm and root <= imm[-1] < end:
                todo.append(imm[-1])
        if returns or (jump and not call and i.id not in [ARM_INS_CBZ, ARM_INS_CBNZ] and i.cc == ARM_CC_AL):
            continue
        todo.append(pc + i.size)
    return seen, lits


# Following function: model 14 process (descriptor 14 field 6 = 0x208b9), bounded by model 14 data end.
NEXT_ROOT, NEXT_END = 0x208b8, 0x20c00


def _external_scans(b, skip_ranges, previous_code, previous_literals, allowed_branch_sources=()):
    next_code, next_lits = _decode(b, NEXT_ROOT, NEXT_END)
    lin = _linear(b, 0x400, CODE_END)
    starts = {i.address for i in lin}
    branch_candidates = []; literal_reads = []; lit_targets = set()
    skip = lambda a: LOW <= a < HIGH or any(x <= a < y for x, y in skip_ranges)
    for i in lin:
        t = _pc_lit(i)
        if t is not None:
            lit_targets.add(t)
        if skip(i.address):
            continue
        if i.group(CS_GRP_CALL) or i.group(CS_GRP_JUMP):
            for o in i.operands:
                if o.type == ARM_OP_IMM and LOW <= o.imm < HIGH:
                    if i.address in allowed_branch_sources:
                        continue
                    prev = i.address not in previous_code and (i.address & ~3) in previous_literals
                    nxt = i.address not in next_code and (i.address & ~3) in next_lits
                    branch_candidates.append({'source': hex(i.address), 'target': hex(o.imm),
                                              'classification': ('preceding (model 17 process)' if prev else
                                                                 'following (model 14 process)') +
                                              ' function literal pool; not reachable instructions'})
                    need(prev or nxt, 'Unclassified incoming branch from ' + hex(i.address))
        if t is not None and LOW <= t < HIGH:
            literal_reads.append(hex(i.address))
    need(not literal_reads, 'External PC-relative data access into reclaimed span: ' + str(literal_reads))
    return branch_candidates, lit_targets, starts


def audit(b):
    need(hashlib.sha256(b).hexdigest() == STOCK_SHA, 'Exact V3.0.4 Space required for reclaimed-code audit')
    # Identity: descriptor callbacks must be exactly MODELS (catches the 16/25 twin mix-up).
    for model, (proc, init) in MODELS.items():
        d = struct.unpack_from('<8I', b, DESC + 32 * model)
        need((d[6], d[7]) == (proc, init), f'Descriptor identity mismatch for model {model}')
    need(struct.unpack_from('<8I', b, DESC + 32 * 25)[7] == 0x1e8fd, 'Model 25 twin moved')
    functions, prev_code, prev_lits = _recursive(b)
    branches, lit_targets, starts = _external_scans(b, [], prev_code, prev_lits)
    expected = {}
    for model, pair in MODELS.items():
        for field, value in zip([6, 7], pair):
            expected[DESC + model * 32 + field * 4] = value
    raw_refs = []; exceptions_seen = {}
    for off in range(0, CODE_END - 3, 4):
        if LOW <= off < HIGH:
            continue
        value = struct.unpack_from('<I', b, off)[0]
        if LOW <= value < HIGH and value & 1:
            if expected.get(off) == value:
                raw_refs.append({'offset': hex(off), 'value': hex(value)})
            else:
                need(off in EXCEPTIONS and EXCEPTIONS[off] in (None, value),
                     f'Unclassified aligned Thumb pointer into reclaimed span at {off:#x} = {value:#x}')
                need(off not in lit_targets, f'Exception {off:#x} is PC-relative loaded')
                need(off in starts or off - 2 in starts, f'Exception {off:#x} not in instruction stream')
                exceptions_seen[hex(off)] = hex(value)
    need(len(raw_refs) == 14, 'Expected fourteen AMP descriptor callbacks, got %d' % len(raw_refs))
    m16 = next(f for f in functions if f['entry'] == hex(0x1efe8))
    need(int(m16['last_reachable_instruction'], 16) < 0x1f170, 'Model 16 init reaches its process callback')
    return {'status': 'BOUNDED_RECLAIMED_AMP_CODE_AUDIT_PASS', 'stock_sha256': STOCK_SHA,
            'region': {'start': hex(LOW), 'end_exclusive': hex(HIGH),
                       'original_region_sha256': hashlib.sha256(b[LOW:HIGH]).hexdigest()},
            'retired_amp_model_ids': sorted(MODELS), 'functions': functions,
            'external_linear_branch_candidates': branches,
            'external_aligned_thumb_pointers': raw_refs,
            'classified_instruction_stream_words': exceptions_seen,
            'limits': ['Linear decoding and aligned-word scans are bounded heuristics',
                       'Raw-word scan limited to code image 0..0x2c000',
                       'No whole-program indirect-call / encoded-pointer proof']}


def audit_candidate(stock, cand, injected, hook_sources, hook_literals):
    """Re-scan the patched image. injected = [(lo,hi)] new code; hook_* = expected new refs."""
    need(len(stock) == len(cand), 'Extent changed')
    _, prev_code, prev_lits = _recursive(stock)
    branches, _, _ = _external_scans(cand, injected, prev_code, prev_lits, allowed_branch_sources=hook_sources)
    stock_refs = {off for off in range(0, CODE_END - 3, 4)
                  if LOW <= struct.unpack_from('<I', stock, off)[0] < HIGH}
    new = []
    for off in range(0, CODE_END - 3, 4):
        if LOW <= off < HIGH or any(x <= off < y for x, y in injected):
            continue
        v = struct.unpack_from('<I', cand, off)[0]
        if LOW <= v < HIGH and off not in stock_refs:
            need(off in hook_literals and hook_literals[off] == v, f'Unexpected new reference {off:#x} = {v:#x}')
            new.append((hex(off), hex(v)))
    need(sorted(int(o, 16) for o, _ in new) == sorted(hook_literals), 'Hook literal set mismatch')
    return {'status': 'CANDIDATE_EXTERNAL_REFERENCE_AUDIT_PASS', 'new_hook_literals': new,
            'stock_branch_candidates_still_classified': branches}
