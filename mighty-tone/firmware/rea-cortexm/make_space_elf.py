#!/usr/bin/env python3
"""Wrap the stock NUX Mighty Space V3.0.4 image in a Cortex-M7 (Thumb-2) ELF for REA/Ghidra.

REA's raw-binary lane maps `--architecture arm` to ARM:LE:32:v7 (ARM mode), refuses a
language override for raw imports, and forces an `entry` function at the load address.
The ELF lane has none of those limits. The image bytes are copied unchanged; file offset
N is virtual address N (the image is linked at ITCM 0x0, vector table at 0x0).

Symbols: `$t`/`$d` mapping symbols select Thumb/data, and every function from the
Ghidra Cortex-M export becomes a Thumb STT_FUNC (value | 1).

Usage: make_space_elf.py <space-firmware-pure.bin> <functions.tsv> <out.elf>
"""
import hashlib
import struct
import sys

STOCK_SHA256 = "29f0fa18c68ceadc75deff77b9203744869b7352dfec1dd3235cd96eabb9e930"

# (name, start, end, flags, type); end None = end of image
SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 1, 2, 4
SHT_PROGBITS, SHT_SYMTAB, SHT_STRTAB, SHT_NOBITS = 1, 2, 3, 8
IMAGE_SECTIONS = [
    (".itcm_text", 0x00000, 0x2A000, SHF_ALLOC | SHF_EXECINSTR),
    (".itcm_rodata", 0x2A000, 0x5A000, SHF_ALLOC),
    (".dsp_text", 0x5A000, 0xF0000, SHF_ALLOC | SHF_EXECINSTR),
    (".tables", 0xF0000, None, SHF_ALLOC),
]
NOBITS_SECTIONS = [
    (".dtcm", 0x20000000, 0x80000),
    (".periph", 0x40000000, 0x1000000),
]
MAPPING = [("$t", 0x00000), ("$d", 0x2A000), ("$t", 0x5A000), ("$d", 0xF0000)]

# Names established in firmware/space-re-audio-report.md (HIGH confidence).
KNOWN_NAMES = {
    0xAC4C: "audio_dma_irq",
    0x11444: "audio_callback",
    0x11938: "audio_deinterleave_tdm",
    0x118C8: "audio_dc_block_2ch",
    0x377E: "audio_scale_buffer",
    0x11B60: "audio_dual_adc_crossfade",
    0x6F98: "fx_chain_wrapper",
    0xDA00: "fx_chain_dispatcher",
    0xAA06: "sai1_fifo_irq",
    0xAAB6: "edma_audio_tcd_setup",
    0x9720: "gpt1_init",
    0x9762: "gpt1_start",
    0x9770: "gpt1_stop_read",
    0xA578: "knob_scanner",
    0x16718: "aux_gain_stage",
}

ENTRY = 0x25C49  # Reset_Handler | Thumb
EF_ARM_EABI_VER5, EF_ARM_ABI_FLOAT_HARD = 0x05000000, 0x00000400


def load_functions(path):
    funcs = {}
    with open(path) as f:
        next(f)
        for line in f:
            addr, size, _thumb, name = line.rstrip("\n").split("\t")
            funcs[int(addr, 16)] = (int(size), name)
    for addr, name in KNOWN_NAMES.items():
        if addr in funcs:
            funcs[addr] = (funcs[addr][0], name)
    return funcs


def main():
    bin_path, tsv_path, out_path = sys.argv[1:4]
    image = open(bin_path, "rb").read()
    digest = hashlib.sha256(image).hexdigest()
    if digest != STOCK_SHA256:
        sys.exit(f"refusing: {bin_path} sha256 {digest} is not stock Space V3.0.4")
    funcs = load_functions(tsv_path)
    n = len(image)

    sections = [(nm, s, (e if e is not None else n), fl) for nm, s, e, fl in IMAGE_SECTIONS]

    def shndx(addr):
        for i, (_, s, e, _) in enumerate(sections):
            if s <= addr < e:
                return 1 + i
        raise ValueError(hex(addr))

    strtab = bytearray(b"\0")

    def add_str(table, s):
        off = len(table)
        table += s.encode() + b"\0"
        return off

    syms = [struct.pack("<IIIBBH", 0, 0, 0, 0, 0, 0)]
    for name, addr in MAPPING:
        syms.append(struct.pack("<IIIBBH", add_str(strtab, name), addr, 0, 0x00, 0, shndx(addr)))
    first_global = len(syms)
    for addr in sorted(funcs):
        size, name = funcs[addr]
        syms.append(struct.pack("<IIIBBH", add_str(strtab, name), addr | 1, size, 0x12, 0, shndx(addr)))
    symtab = b"".join(syms)

    shstr = bytearray(b"\0")
    names = [add_str(shstr, s[0]) for s in sections]
    nobits_names = [add_str(shstr, s[0]) for s in NOBITS_SECTIONS]
    n_symtab, n_strtab, n_shstr = add_str(shstr, ".symtab"), add_str(shstr, ".strtab"), add_str(shstr, ".shstrtab")

    phnum = 1 + len(NOBITS_SECTIONS)
    image_off = 0x1000
    symtab_off = image_off + n
    strtab_off = symtab_off + len(symtab)
    shstr_off = strtab_off + len(strtab)
    shoff = (shstr_off + len(shstr) + 3) & ~3
    shnum = 1 + len(sections) + len(NOBITS_SECTIONS) + 3

    ehdr = struct.pack(
        "<16sHHIIIIIHHHHHH",
        b"\x7fELF\x01\x01\x01" + b"\0" * 9, 2, 40, 1, ENTRY, 52, shoff,
        EF_ARM_EABI_VER5 | EF_ARM_ABI_FLOAT_HARD, 52, 32, phnum, 40, shnum, shnum - 1,
    )
    PT_LOAD, PF_X, PF_W, PF_R = 1, 1, 2, 4
    phdrs = struct.pack("<IIIIIIII", PT_LOAD, image_off, 0, 0, n, n, PF_R | PF_X, 0x1000)
    for _, vaddr, size in NOBITS_SECTIONS:
        phdrs += struct.pack("<IIIIIIII", PT_LOAD, image_off, vaddr, vaddr, 0, size, PF_R | PF_W, 0x1000)

    shdrs = [struct.pack("<10I", *([0] * 10))]
    for (nm, s, e, fl), name_off in zip(sections, names):
        shdrs.append(struct.pack("<10I", name_off, SHT_PROGBITS, fl, s, image_off + s, e - s, 0, 0, 4, 0))
    for (nm, vaddr, size), name_off in zip(NOBITS_SECTIONS, nobits_names):
        shdrs.append(struct.pack("<10I", name_off, SHT_NOBITS, SHF_ALLOC | SHF_WRITE, vaddr, image_off, size, 0, 0, 4, 0))
    strtab_index = len(shdrs) + 1
    shdrs.append(struct.pack("<10I", n_symtab, SHT_SYMTAB, 0, 0, symtab_off, len(symtab), strtab_index, first_global, 4, 16))
    shdrs.append(struct.pack("<10I", n_strtab, SHT_STRTAB, 0, 0, strtab_off, len(strtab), 0, 0, 1, 0))
    shdrs.append(struct.pack("<10I", n_shstr, SHT_STRTAB, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0))

    out = bytearray(ehdr + phdrs)
    out += b"\0" * (image_off - len(out))
    out += image + symtab + strtab + shstr
    out += b"\0" * (shoff - len(out))
    out += b"".join(shdrs)
    with open(out_path, "wb") as f:
        f.write(out)
    print(f"wrote {out_path}: {len(funcs)} Thumb functions, image sha256 {digest[:8]} at offset {image_off:#x}")


if __name__ == "__main__":
    main()
