#!/usr/bin/env python3
"""Run probe_audio_gate.py with RAM (0x20000000..0x203fffff) pre-filled with a
non-zero byte before reset, to model uninitialised power-on SRAM on hardware.

Usage: python3 probe_ram_fill.py <fill-hex> <payload.bin> [probe_audio_gate args]
  fill-hex: e.g. a5, ff (0xffffffff words are NaN floats), or 'rand' (seeded random).
"""
import random, sys
import emu
import emulate_v5 as E

fill = sys.argv.pop(1)
_init = emu.Emu.__init__


def init(self, payload, ram_fill=0xA5, ram_image=None):
    if fill == 'rand':
        img = random.Random(1).randbytes(emu.RAM_END - emu.RAM)
        _init(self, payload, ram_fill=0, ram_image=img)
    else:
        _init(self, payload, ram_fill=int(fill, 16))


emu.Emu.__init__ = init
import probe_audio_gate
probe_audio_gate.main()
