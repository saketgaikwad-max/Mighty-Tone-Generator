#!/usr/bin/env python3
"""Minimal Unicorn harness for Mighty Space / Plug Pro payloads (offline only).

Memory model: ITCM 0..0x40000 = payload[:0x40000]; XIP flash alias at
0x30040000 = whole payload; RAM 0x20000000..0x20400000 (DTCM + OCRAM, prefilled
0xA5 so uninitialised reads are visible); peripherals 0x40000000..0x60000000
and 0xE0000000.. as RAM with optional value stubs. Faults are reported, never
hidden.
"""
from unicorn import (Uc, UcError, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS,
                     UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ, UC_HOOK_CODE,
                     UC_HOOK_MEM_UNMAPPED, UC_HOOK_INTR)
from unicorn.arm_const import *

FLASH = 0x30040000
RET = 0x0003fff0          # magic return address inside ITCM (zero-filled, never stock code)
RAM, RAM_END = 0x20000000, 0x20400000


class Emu:
    def __init__(self, payload, ram_fill=0xA5, ram_image=None):
        self.p = payload
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        from unicorn import arm_const as _ac
        u.ctl_set_cpu_model(_ac.UC_CPU_ARM_CORTEX_M7)   # FPv5-D16 (double precision)
        u.mem_map(0, 0x40000); u.mem_write(0, payload[:0x40000])
        u.mem_write(RET & ~0xf, b'\x00' * 16)
        size = (len(payload) + 0xfff) & ~0xfff
        u.mem_map(FLASH, size); u.mem_write(FLASH, payload)
        u.mem_map(RAM, RAM_END - RAM)
        u.mem_write(RAM, ram_image if ram_image else bytes([ram_fill]) * (RAM_END - RAM))
        u.mem_map(0x40000000, 0x20000000)
        u.mem_map(0xe0000000, 0x00100000)
        u.mem_map(0x80000000, 0x04000000)   # SEMC external SDRAM window
        self.writes = []          # (pc, addr, size)
        self.track_writes = False
        self.trace = []
        self.trace_on = False
        self.events = []
        self.stub_reads = {}      # addr -> value
        # No UC_HOOK_MEM_WRITE: in Unicorn 2.1.4 any write hook breaks Thumb IT blocks
        # (stock memset 0x56f0 overruns; see it_bug_test.py). Writes are found by
        # snapshot diff instead (snapshot()/diff()).
        u.hook_add(UC_HOOK_MEM_UNMAPPED, self._unmapped)
        u.hook_add(UC_HOOK_INTR, self._intr)

    def _w(self, u, kind, addr, size, value, data):
        if self.track_writes:
            self.writes.append((u.reg_read(UC_ARM_REG_PC), addr, size))

    def _unmapped(self, u, kind, addr, size, value, data):
        self.events.append(('unmapped', hex(u.reg_read(UC_ARM_REG_PC)), hex(addr), kind))
        return False

    def _intr(self, u, intno, data):
        self.events.append(('exception', intno, hex(u.reg_read(UC_ARM_REG_PC))))
        u.emu_stop()

    def tick(self, addrs=(0xe0001004,), step=4096):
        """Free-running counters: each read of addr returns a larger value (DWT CYCCNT etc.)."""
        state = {a: 0 for a in addrs}

        def h(u, kind, addr, size, value, data):
            if addr in state:
                state[addr] = (state[addr] + step) & 0xffffffff
                u.mem_write(addr, state[addr].to_bytes(4, 'little'))
        for a in addrs:
            self.u.hook_add(UC_HOOK_MEM_READ, h, begin=a, end=a + 3)

    def short_memtest(self, words=64):
        """Space boot SDRAM test 0x5956 fills/verifies 16M words; run the same code on `words`."""
        from unicorn.arm_const import UC_ARM_REG_R4

        def fill(u, a, s, d):
            if u.reg_read(UC_ARM_REG_R4) == 0x1000000:   # first iteration only
                u.reg_write(UC_ARM_REG_R4, words)

        def verify(u, a, s, d):
            if u.reg_read(UC_ARM_REG_R4) == words - 1:
                u.reg_write(UC_ARM_REG_R4, 0xffffff)
        self.u.hook_add(UC_HOOK_CODE, fill, begin=0x5974, end=0x5974)   # after mov r4,#0x1000000 / bl
        self.u.hook_add(UC_HOOK_CODE, verify, begin=0x59a4, end=0x59a4)

    def pin(self, values):
        """MMIO words that always read back a fixed value (re-written before each read)."""
        self.pins = dict(values)

        def h(u, kind, addr, size, value, data):
            a = addr & ~3
            if a in self.pins:
                v = self.pins[a]
                if callable(v):
                    v = v()
                u.mem_write(a, v.to_bytes(4, 'little'))
        for a in self.pins:
            self.u.hook_add(UC_HOOK_MEM_READ, h, begin=a, end=a + 3)

    def auto_poll(self, limit=2000):
        """Poll escape for MMIO 0x40000000..0x60000000: after `limit` reads of an unchanged
        word, invert it (0 -> 0xffffffff, else -> 0). Logged in self.poll_flips."""
        seen = {}; self.poll_flips = []

        def h(u, kind, addr, size, value, data):
            a = addr & ~3
            if a in getattr(self, 'pins', {}):
                return
            cur = bytes(u.mem_read(a, 4))
            last, n = seen.get(a, (None, 0))
            n = n + 1 if cur == last else 1
            if n >= limit:
                new = b'\xff' * 4 if cur == b'\0' * 4 else b'\0' * 4
                u.mem_write(a, new); n = 0; cur = new
                self.poll_flips.append((hex(u.reg_read(UC_ARM_REG_PC)), hex(a), new.hex()))
            seen[a] = (cur, n)
        self.u.hook_add(UC_HOOK_MEM_READ, h, begin=0x40000000, end=0x5fffffff)

    def stub(self, addr, value):
        self.u.mem_write(addr, value.to_bytes(4, 'little'))

    def call(self, entry, args=(), sp=0x20035f00, max_ins=20_000_000, lr=RET | 1):
        u = self.u
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_SP, sp)
        u.reg_write(UC_ARM_REG_LR, lr)
        err = None
        try:
            u.emu_start(entry | 1, RET, count=max_ins)
        except UcError as e:
            err = str(e)
        pc = u.reg_read(UC_ARM_REG_PC)
        return dict(returned=(pc == RET and err is None and not self.events),
                    pc=pc, err=err, events=list(self.events), r0=u.reg_read(UC_ARM_REG_R0))

    def run(self, begin, until, timeout_s=60, count=0):
        """emu_start with the double-precision VFP fallback (vfp_dp.step) on invalid-insn stops."""
        import time, vfp_dp
        from unicorn import UC_ERR_INSN_INVALID
        u = self.u; pc = begin | 1; t_end = time.time() + timeout_s
        while True:
            left = t_end - time.time()
            if left <= 0:
                return 'timeout'
            try:
                u.emu_start(pc, until, timeout=int(left * 1e6), count=count)
            except UcError as e:
                if e.errno == UC_ERR_INSN_INVALID:
                    cur = u.reg_read(UC_ARM_REG_PC)
                    nxt = vfp_dp.step(u, cur)
                    if nxt is not None:
                        pc = nxt | 1
                        continue
                return f'error {e} at {u.reg_read(UC_ARM_REG_PC):#x}'
            cur = u.reg_read(UC_ARM_REG_PC)
            if cur == until or self.events:
                return 'stopped'
            return 'timeout'

    def snapshot(self):
        return self.read(RAM, RAM_END - RAM)

    @staticmethod
    def diff(before, after, base=RAM):
        """Word addresses whose contents changed between two snapshots."""
        import numpy as np
        a = np.frombuffer(before, dtype='<u4'); b = np.frombuffer(after, dtype='<u4')
        return [base + 4 * int(i) for i in np.nonzero(a != b)[0]]

    def read(self, a, n):
        return bytes(self.u.mem_read(a, n))

    def word(self, a):
        return int.from_bytes(self.read(a, 4), 'little')
