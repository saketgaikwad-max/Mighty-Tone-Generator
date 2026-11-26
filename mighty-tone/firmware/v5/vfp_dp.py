"""Software fallback for Cortex-M7 double-precision VFP, which Unicorn 2.1.4 rejects.

step(u, pc) executes one instruction at pc if it is a supported DP op and returns
the next pc, else None. Supported: vmul/vadd/vsub/vdiv/vmla/vmls/vnmul/vneg/vabs/
vsqrt/vmov .f64, vcvt between f32/f64/s32/u32, vmov d<->r,r, vldr/vstr d, vcmp(e).f64.
A DP instruction inside an IT block is rejected (IT state would be lost).
"""
import math, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
from capstone.arm import ARM_OP_REG, ARM_OP_MEM, ARM_OP_IMM, ARM_OP_FP, ARM_REG_PC
from unicorn.arm_const import *

cs = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS); cs.detail = True
stats = {'executed': 0}


def _dreg(name):
    return getattr(__import__('unicorn.arm_const', fromlist=['x']), 'UC_ARM_REG_' + name.upper())


def rd_d(u, n):
    lo = u.reg_read(_dreg('s%d' % (2 * n))); hi = u.reg_read(_dreg('s%d' % (2 * n + 1)))
    return struct.unpack('<d', struct.pack('<II', lo, hi))[0]


def wr_d(u, n, v):
    lo, hi = struct.unpack('<II', struct.pack('<d', v))
    u.reg_write(_dreg('s%d' % (2 * n)), lo); u.reg_write(_dreg('s%d' % (2 * n + 1)), hi)


def rd_s(u, n):
    return struct.unpack('<f', struct.pack('<I', u.reg_read(_dreg('s%d' % n))))[0]


def wr_s(u, n, v):
    try:
        b = struct.pack('<f', v)
    except OverflowError:
        b = struct.pack('<f', math.copysign(math.inf, v))
    u.reg_write(_dreg('s%d' % n), struct.unpack('<I', b)[0])


def _name(i, op):
    return i.reg_name(op.reg)


def _addr(u, i, m):
    base = ((i.address + 4) & ~3) if m.base == ARM_REG_PC else u.reg_read(_dreg(i.reg_name(m.base)))
    return base + m.disp, base


def step(u, pc):
    i = next(cs.disasm(bytes(u.mem_read(pc, 4)), pc, count=1), None)
    if i is None:
        return None
    mn = i.mnemonic.split('.')[0]; ops = i.operands; names = [_name(i, o) if o.type == ARM_OP_REG else None for o in ops]
    sfx = i.mnemonic[len(mn):]
    if '.f64' not in sfx and not any(n and n.startswith('d') for n in names):
        return None
    xpsr = u.reg_read(UC_ARM_REG_XPSR)
    if (xpsr >> 10) & 0x3f or (xpsr >> 25) & 3:
        raise RuntimeError(f'DP instruction inside IT block at {pc:#x}')
    D = lambda k: int(names[k][1:])
    val = lambda k: rd_d(u, D(k)) if names[k].startswith('d') else rd_s(u, D(k))
    if mn in ('vmul', 'vadd', 'vsub', 'vdiv', 'vnmul') and sfx == '.f64':
        a, b = val(1), val(2)
        r = {'vmul': a * b, 'vadd': a + b, 'vsub': a - b, 'vnmul': -(a * b),
             'vdiv': (a / b if b else math.copysign(math.inf, a) if a else math.nan)}[mn]
        wr_d(u, D(0), r)
    elif mn in ('vmla', 'vmls', 'vfma', 'vfms') and sfx == '.f64':
        p = val(1) * val(2)
        wr_d(u, D(0), rd_d(u, D(0)) + (p if mn in ('vmla', 'vfma') else -p))
    elif mn in ('vneg', 'vabs', 'vsqrt') and sfx == '.f64':
        a = val(1)
        wr_d(u, D(0), {'vneg': -a, 'vabs': abs(a), 'vsqrt': math.sqrt(a) if a >= 0 else math.nan}[mn])
    elif mn == 'vcvt':
        if sfx == '.f64.f32':
            wr_d(u, D(0), rd_s(u, D(1)))
        elif sfx == '.f32.f64':
            wr_s(u, D(0), rd_d(u, D(1)))
        elif sfx in ('.f64.s32', '.f64.u32'):
            raw = u.reg_read(_dreg(names[1]))
            wr_d(u, D(0), struct.unpack('<i', struct.pack('<I', raw))[0] if 's32' in sfx else raw)
        elif sfx in ('.s32.f64', '.u32.f64'):
            a = val(1); a = 0 if math.isnan(a) else (1 << 33 if a > 0 else -(1 << 33)) if math.isinf(a) else int(a)
            lo, hi = (-(1 << 31), (1 << 31) - 1) if 's32' in sfx else (0, (1 << 32) - 1)
            u.reg_write(_dreg(names[0]), max(lo, min(hi, a)) & 0xffffffff)
        else:
            return None
    elif mn == 'vmov':
        if len(ops) == 3 and names[0].startswith('d'):          # vmov dN, rA, rB
            lo, hi = u.reg_read(_dreg(names[1])), u.reg_read(_dreg(names[2]))
            wr_d(u, D(0), struct.unpack('<d', struct.pack('<II', lo, hi))[0])
        elif len(ops) == 3 and names[2] and names[2].startswith('d'):  # vmov rA, rB, dN
            lo, hi = struct.unpack('<II', struct.pack('<d', rd_d(u, D(2))))
            u.reg_write(_dreg(names[0]), lo); u.reg_write(_dreg(names[1]), hi)
        elif len(ops) == 2 and ops[1].type == ARM_OP_REG:
            wr_d(u, D(0), rd_d(u, D(1)))
        elif len(ops) == 2 and ops[1].type in (ARM_OP_FP, ARM_OP_IMM):
            wr_d(u, D(0), float(ops[1].fp if ops[1].type == ARM_OP_FP else ops[1].imm))
        else:
            return None
    elif mn in ('vldr', 'vstr') and names[0].startswith('d'):
        a, _ = _addr(u, i, ops[1].mem)
        if mn == 'vldr':
            wr_d(u, D(0), struct.unpack('<d', bytes(u.mem_read(a, 8)))[0])
        else:
            u.mem_write(a, struct.pack('<d', rd_d(u, D(0))))
    elif mn in ('vcmp', 'vcmpe') and sfx == '.f64':
        a = val(0); b = val(1) if len(ops) > 1 and ops[1].type == ARM_OP_REG else 0.0
        n, z, c, v = (0, 0, 1, 1) if math.isnan(a) or math.isnan(b) else \
            ((0, 1, 1, 0) if a == b else (1, 0, 0, 0) if a < b else (0, 0, 1, 0))
        fpscr = u.reg_read(UC_ARM_REG_FPSCR) & 0x0fffffff
        u.reg_write(UC_ARM_REG_FPSCR, fpscr | (n << 31) | (z << 30) | (c << 29) | (v << 28))
    else:
        return None
    stats['executed'] += 1
    return pc + i.size
