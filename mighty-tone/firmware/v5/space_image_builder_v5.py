#!/usr/bin/env python3
"""
SPCNAM01 Space firmware image builder, v5 (offline only; never touches a device).

Derived from ../space_image_builder.py with these corrections:
  * jump(): upstream ports/v3/image.py rule - when the hook site is halfword
    aligned (at % 4 == 2) emit a 00bf NOP first so LDR.W PC,[PC,#0] sits on a
    word boundary and its literal is the next word (10-byte patch). Every jump
    is re-decoded with capstone and the literal the CPU will load is computed
    with ARM's Align(PC+4,4) rule and compared to the Thumb target.
  * .retired_audio/.ARM.exidx go to model-16 init 0x1efe8..0x1f170, not the
    live model-25 init at 0x1e8fc.
  * The Space reclaimed-code audit (audit_reclaimed_space.py) runs on the
    stock payload and the candidate; it is not bypassed.
  * Flash bank ownership and C-runtime emulation checks are restored from
    upstream image.py (Space constants).
  * version_resp (0x1502c) jumps to BANKCODE mpp_probe_version (r23): the stock
    45-byte reply with only [4..11] replaced by SPCNAM01. cmd_dispatch id 4 handler A
    (flash word 0x24407, stock stub 0x14457) points at mpp_probe_query (r6).
  * Bank 0x30384000..0x303a0000 and globals 0x303a4000..0x303a6000 are 0xFF.
"""
import hashlib, json, struct, sys
from pathlib import Path
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_reclaimed_space as reclaimed  # noqa: E402

RF = Path.home() / 'Guitar/mighty-tone/research/firmware'
STOCK_SHA = '29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930'
FLASH = 0x30040000
BANK, BANK_END = 0x30384000, 0x303a0000
OWNED_END = 0x303ac000
# r22: 0x5800 B of copied code (r14: 0x5400, was 0x5000). Run span stays inside the retired stock
# amp-model arena 0x202e4000..0x2031b000; load span inside retired AMP storage < OWNED_END.
BANKCODE_LOW, BANKCODE_HIGH, BANK_LOAD = 0x2030f000, 0x20314800, 0x303a6000
AMP_ARENA_END = 0x2031b000
CODE_LOW, CODE_HIGH = 0x1f35c, 0x20730
RETIRED_AUDIO_LOW, RETIRED_AUDIO_HIGH = 0x1efe8, 0x1f170
DESC = 0x1da60
CRT_ENTRY = 0x25c71


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def encode_bl(source_addr, target_addr):
    target = target_addr & ~1
    delta = target - (source_addr + 4)
    require(target_addr & 1 and -(1 << 24) <= delta < (1 << 24) and delta % 2 == 0,
            f'BL range/Thumb: {source_addr:#x} -> {target_addr:#x}')
    s = (delta >> 24) & 1; i1 = (delta >> 23) & 1; i2 = (delta >> 22) & 1
    return struct.pack('<HH', 0xf000 | (s << 10) | ((delta >> 12) & 1023),
                       0xd000 | ((1 ^ (i1 ^ s)) << 13) | ((1 ^ (i2 ^ s)) << 11) | ((delta >> 1) & 2047))


def jump_bytes(at, target):
    """Upstream rule: NOP pad at halfword-aligned sites keeps the literal word aligned."""
    require(target & 1, f'Thumb entry required for jump at {at:#x}')
    pad = b'\x00\xbf' if at % 4 else b''
    return pad + bytes.fromhex('dff800f0') + struct.pack('<I', target)


def decode_jump(image, at):
    """Return (pc_value_loaded, literal_address) exactly as the CPU would execute the patch."""
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    pc = at
    ins = next(cs.disasm(image[pc:pc + 4], pc, count=1))
    if ins.mnemonic == 'nop':
        pc += 2
        ins = next(cs.disasm(image[pc:pc + 4], pc, count=1))
    require(ins.mnemonic == 'ldr.w' and ins.op_str in ('pc, [pc]', 'pc, [pc, #0]'), f'Jump decode at {at:#x}: {ins.mnemonic} {ins.op_str}')
    lit = ((pc + 4) & ~3) + 0
    return struct.unpack_from('<I', image, lit)[0], lit, pc


def branch_targets_into(stock, lo, hi):
    """Stock direct branch sources (linear sweep, code image) whose target lies in (lo, hi)."""
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB); cs.skipdata = True; cs.detail = True
    from capstone.arm import ARM_OP_MEM, ARM_REG_PC
    lin = list(cs.disasm(stock[0x400:0x2c000], 0x400))
    pool = set()
    for i in lin:
        if i.id and i.mnemonic.startswith(('ldr', 'vldr')):
            for o in i.operands:
                if o.type == ARM_OP_MEM and o.mem.base == ARM_REG_PC:
                    pool.add(((i.address + 4) & ~3) + o.mem.disp)
    out = []
    for i in lin:
        if (i.address & ~3) in pool:
            continue  # literal-pool word decoded as an instruction; not executed
        if i.mnemonic.startswith(('b', 'cb')) and '#' in i.op_str:
            try:
                t = int(i.op_str.split('#')[-1], 0)
            except ValueError:
                continue
            if lo < t < hi and not lo <= i.address < hi:
                out.append((hex(i.address), i.mnemonic, hex(t)))
    return out


def crt_check(image, stock_ram=None):
    if '--defer-emu' in sys.argv:
        return 'DEFERRED_TO_emulate_v5.py', None
    from emu import Emu
    e = Emu(image)
    r = e.call(CRT_ENTRY)
    require(r['returned'], f'C runtime did not return: {r}')
    ram = e.read(0x20000000, 0x40000)
    bad = [i for i in range(0, len(ram) - 3, 4) if BANK <= struct.unpack_from('<I', ram, i)[0] < OWNED_END]
    require(not bad, 'Runtime pointer into cleared flash bank')
    if stock_ram is not None:
        require(ram == stock_ram, 'C runtime result differs from stock')
    return hashlib.sha256(ram).hexdigest(), ram


def build_payload(stock_path, elf_path):
    stock = stock_path.read_bytes()
    require(hashlib.sha256(stock).hexdigest() == STOCK_SHA, 'Exact V3.0.4 Space payload required')

    audit = reclaimed.audit(stock)

    descriptors = [struct.unpack_from('<8I', stock, DESC + 32 * i) for i in range(30)]
    owners = [i for i, d in enumerate(descriptors) if d[1] and d[3] < OWNED_END and d[3] + d[1] > BANK]
    require(owners == [12] and descriptors[12][3] <= BANK and descriptors[12][3] + descriptors[12][1] >= OWNED_END,
            'Retired AMP storage ownership')
    refs = [i for i in range(0, len(stock) - 3, 4) if BANK <= struct.unpack_from('<I', stock, i)[0] < OWNED_END]
    require(refs == [], 'Unclassified stock storage reference')
    stock_crt_hash, stock_ram = crt_check(stock)

    out = bytearray(stock)
    regions, patches, spans = [], [], []
    with elf_path.open('rb') as f:
        e = ELFFile(f)
        require(e['e_machine'] == 'EM_ARM' and e['e_type'] == 'ET_EXEC', 'Expected linked ARM ELF')
        syms = list(e.get_section_by_name('.symtab').iter_symbols())
        symbols = {s.name: s['st_value'] for s in syms}
        sym = e.get_section_by_name('.symtab').get_symbol_by_name('mpp_probe_identity')[0]
        section = e.get_section(sym['st_shndx'])
        off = sym['st_value'] - section['sh_addr']
        identity = section.data()[off:off + 8].decode('ascii')
        require(identity == 'SPCNAM01', f'Unexpected identity {identity}')
        source, code_base = BANK_LOAD, BANKCODE_LOW
        require(BANKCODE_HIGH <= AMP_ARENA_END and BANK_LOAD + (BANKCODE_HIGH - BANKCODE_LOW) <= OWNED_END,
                'BANKCODE outside retired resources')
        unresolved = [s.name for s in syms if s.name and s['st_shndx'] == 'SHN_UNDEF']
        require(not unresolved, f'Unresolved ELF symbols: {unresolved}')
        for s in e.iter_sections():
            if not s['sh_flags'] & 2 or not s['sh_size']:
                continue
            start = s['sh_addr']; end = start + s['sh_size']; offset = start
            row = dict(name=s.name, start=hex(start), end_exclusive=hex(end), bytes=s['sh_size'])
            if s['sh_type'] == 'SHT_NOBITS':
                require(0x202e4020 <= start < end <= code_base, f'BSS bounds {s.name}')
            else:
                if s.name == '.banktext':
                    require(start == code_base and end <= BANKCODE_HIGH and symbols['__bank_load'] == source,
                            'Copied code bounds')
                    offset = source - FLASH; row['load_address'] = hex(source)
                else:
                    ok = (CODE_LOW <= start < end <= CODE_HIGH and s.name == '.text') or (
                        s.name in ('.retired_audio', '.ARM.exidx') and
                        RETIRED_AUDIO_LOW <= start < end <= RETIRED_AUDIO_HIGH)
                    require(ok, f'Section {s.name} outside allowed regions: {start:#x}-{end:#x}')
                out[offset:offset + s['sh_size']] = s.data()
                spans.append((offset, offset + s['sh_size']))
            regions.append(row)

    for a, b in [(BANK, BANK_END), (0x303a4000, 0x303a6000)]:
        out[a - FLASH:b - FLASH] = b'\xff' * (b - a)
        spans.append((a - FLASH, b - FLASH))

    def patch(at, expected_prefix, replacement, why):
        require(stock[at:at + len(expected_prefix)] == expected_prefix,
                f'Stock mismatch at {at:#x}: {stock[at:at+len(expected_prefix)].hex()}')
        out[at:at + len(replacement)] = replacement
        spans.append((at, at + len(replacement)))
        patches.append(dict(offset=hex(at), original=stock[at:at + len(replacement)].hex(),
                            replacement=replacement.hex(), reason=why))

    jumps = []
    # (site, stock function bytes that the padded patch may overwrite, function end, symbol)
    for at, old, fn_end, name, why in [
        (0x5460, '2de9fe438046964da87b', None, 'mpp_stock_amp_process', 'AMP process'),
        (0x5672, '80b501201849087000f0', 0x568a, 'mpp_stock_amp_init', 'AMP init (called from 0x5b30)'),
        (0x568a, '80b5fff79fffbde80140', 0x5698, 'mpp_bank_service', 'Retired AMP background service -> deferred preset recall'),
        (0x73d0, '072800db704738b5', None, 'mpp_stock_preset_select', 'Stock PRESET/program-change recall'),
        (0x11444, '2de9f84f05460e46', None, 'mpp_probe_audio', 'Audio callback'),
        (0xda00, '2de9fc47fff780ff', None, 'mpp_active_dispatch', 'Active-node dispatcher'),
        (0x1502c, '38b58cb014462d21', 0x150b2, 'mpp_probe_version', 'Version response (router 0x151ac b 0x1502c)'),
    ]:
        rep = jump_bytes(at, symbols[name])
        require(len(old) // 2 >= len(rep), f'Expected-bytes check shorter than patch at {at:#x}')
        if fn_end is not None:
            require(at + len(rep) <= fn_end, f'Patch at {at:#x} overruns function end {fn_end:#x}')
        into = branch_targets_into(stock, at, at + len(rep))
        require(not into, f'External branch into overwritten bytes at {at:#x}: {into}')
        patch(at, bytes.fromhex(old)[:len(rep)], rep, why)
        jumps.append((at, name))

    bl_reset = encode_bl(0xd2e8, symbols['mpp_track_dwt_reset'])
    patch(0xd2e8, bytes.fromhex('75603368'), bl_reset, 'Preserve and count the stock delay CYCCNT reset')
    require(struct.unpack_from('<I', stock, 0x25fe0)[0] == 0xac4d, 'Audio IRQ trampoline word')
    patch(0x25fe0, bytes.fromhex('4dac0000'), struct.pack('<I', symbols['mpp_link_irq']), 'IRQ wrapper')
    bl_codec = encode_bl(0xa114, symbols['mpp_codec_startup_write'])
    patch(0xa114, bytes.fromhex('fff7aafe'), bl_codec, 'Codec startup write (BANKCODE copy + ADC short delay)')
    # Packed flash command table 0x243f4 holds 9-byte {id, A, B} records; id 4 is the third, at 0x24406.
    # Boot (0xf222 -> 0x14e9a) copies it to the id-indexed RAM table 0x20017e68.
    require(BANKCODE_LOW <= symbols['mpp_probe_query'] - 1 < BANKCODE_HIGH, 'mpp_probe_query must be BANKCODE')
    patch(0x24407, struct.pack('<I', 0x14457), struct.pack('<I', symbols['mpp_probe_query']),
          "SysEx id 4 handler A: default stub -> mpp_probe_query ('N' protocol)")

    # ── Validation ─────────────────────────────────────────────────────────
    cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    jump_checks = []
    for at, name in jumps:
        loaded, lit, ldr_at = decode_jump(out, at)
        require(ldr_at % 4 == 0 and lit % 4 == 0, f'Literal not word aligned at {at:#x}')
        require(loaded == symbols[name] and loaded & 1, f'Jump at {at:#x} loads {loaded:#x}, wanted {symbols[name]:#x}')
        tgt = loaded & ~1
        require(CODE_LOW <= tgt < CODE_HIGH or BANKCODE_LOW <= tgt < BANKCODE_HIGH, f'Jump target outside new code {tgt:#x}')
        jump_checks.append(dict(site=hex(at), ldr_at=hex(ldr_at), literal_at=hex(lit), pc_loaded=hex(loaded)))
    for at, name in [(0xd2e8, 'mpp_track_dwt_reset'), (0xa114, 'mpp_codec_startup_write')]:
        i = next(cs.disasm(bytes(out[at:at + 4]), at, count=1))
        require(i.mnemonic == 'bl' and int(i.op_str[1:], 0) == symbols[name] & ~1, f'BL decode at {at:#x}')
    require(struct.unpack_from('<I', out, 0x25fe0)[0] & 1, 'IRQ word Thumb bit')
    require(BANKCODE_LOW <= symbols['mpp_probe_version'] - 1 < BANKCODE_HIGH, 'mpp_probe_version must be BANKCODE')
    require(out[0x15034:0x150b2] == stock[0x15034:0x150b2], 'version_resp: only the 8-byte jump may change')
    require(out[0x24406] == 4 and out[0x2440b:0x2440f] == stock[0x2440b:0x2440f] and
            struct.unpack_from('<I', out, 0x24407)[0] == symbols['mpp_probe_query'] and symbols['mpp_probe_query'] & 1,
            'cmd_dispatch id 4: only handler A may change, to Thumb mpp_probe_query')
    require(out[0x1e8fc:0x1ec74] == stock[0x1e8fc:0x1ec74], 'Model 25 code must be untouched')
    require(out[:0x400] == stock[:0x400] and len(out) == len(stock), 'Vector table or payload extent changed')
    require(all(b == 0xff for b in out[BANK - FLASH:BANK_END - FLASH]), 'Bank not blank')
    for i, (x, y) in enumerate(zip(stock, out)):
        if x != y:
            require(any(a <= i < b for a, b in spans), f'Unexpected change at offset {i:#x}')

    injected = [(RETIRED_AUDIO_LOW, RETIRED_AUDIO_HIGH), (CODE_LOW, CODE_HIGH)]
    hook_literals = {}
    for at, name in jumps:
        _, lit, _ = decode_jump(out, at)
        if reclaimed.LOW <= symbols[name] < reclaimed.HIGH:
            hook_literals[lit] = symbols[name]
    if reclaimed.LOW <= symbols['mpp_link_irq'] < reclaimed.HIGH:
        hook_literals[0x25fe0] = symbols['mpp_link_irq']
    cand_audit = reclaimed.audit_candidate(stock, bytes(out), injected,
                                           hook_sources={0xd2e8, 0xa114}, hook_literals=hook_literals)
    cand_crt_hash, _ = crt_check(bytes(out), stock_ram)

    changed = sum(a != b for a, b in zip(stock, out))
    plan = dict(identity=identity, mode='SPCNAM01_V5_PATCHED_PAYLOAD_OFFLINE', elf_regions=regions, patches=patches,
                jump_decode=jump_checks, stock_sha256=STOCK_SHA,
                elf_sha256=hashlib.sha256(elf_path.read_bytes()).hexdigest(),
                candidate_sha256=hashlib.sha256(out).hexdigest(), changed_byte_count=changed,
                retired_code_audit=audit, candidate_reference_audit=cand_audit,
                preset_ownership=dict(owners=owners, base=hex(BANK), end=hex(BANK_END)),
                c_runtime=dict(entry=hex(CRT_ENTRY), stock_dtcm_sha256=stock_crt_hash,
                               candidate_dtcm_sha256=cand_crt_hash,
                               identical=None if stock_ram is None else True),
                disabled_hooks=[],
                changed_spans=[(hex(a), hex(b)) for a, b in sorted(spans)],
                original_vector_table_preserved=True, device_access=False)
    return bytes(out), symbols, plan


def package_container(stock_container_path, patched_payload, output_path):
    sys.path.insert(0, str(RF))
    from space_patcher import NuxContainer
    container = NuxContainer(stock_container_path)
    container.write_payload(patched_payload)
    require(container.extract_payload() == patched_payload, 'Payload round-trip verification failed')
    container.save(output_path)
    back = NuxContainer(output_path)
    require(bytes(back.extract_payload()) == patched_payload, 'Saved container round-trip failed')
    return hashlib.sha256(output_path.read_bytes()).hexdigest()


def main():
    stock_payload = RF / 'space-firmware-pure.bin'
    stock_container = RF / 'mighty-space/Firmware_NUX_MightySpace_MacOS_V3.0.4/NGA30W_V3.0.4.bin'
    elf = HERE / 'out/build-v5/nam-link-offline.elf'
    out_dir = HERE / 'out'
    patched, symbols, plan = build_payload(stock_payload, elf)
    (out_dir / 'spcnam01-v5-payload.bin').write_bytes(patched)
    cont = out_dir / 'NGA30W_SPCNAM01_v5.bin'
    plan['container_sha256'] = package_container(stock_container, patched, cont)
    (out_dir / 'NGA30W_SPCNAM01_v5.bin.sha256').write_text(f"{plan['container_sha256']}  NGA30W_SPCNAM01_v5.bin\n")
    (out_dir / 'spcnam01-v5-plan.json').write_text(json.dumps(plan, indent=1) + '\n')
    (out_dir / 'spcnam01-v5-symbols.json').write_text(json.dumps(
        {k: hex(v) for k, v in sorted(symbols.items()) if k.startswith(('mpp_', '__bank'))}, indent=1) + '\n')
    print(json.dumps(dict(payload_sha256=plan['candidate_sha256'], container_sha256=plan['container_sha256'],
                          changed_bytes=plan['changed_byte_count'], jumps=plan['jump_decode'],
                          audit=plan['retired_code_audit']['status'],
                          candidate_audit=plan['candidate_reference_audit']['status'],
                          crt_identical=plan['c_runtime']['identical']), indent=1))


if __name__ == '__main__':
    main()
