"""Run from the reset vector until PC == 0x5b30 (amp_init caller); report progress/stalls."""
import sys,struct,collections,emu
from unicorn import UC_HOOK_BLOCK
from unicorn.arm_const import *
import itertools
_t=itertools.count()
PINS={0x40c84270:lambda:(20<<8)|(0xffffc0ff if next(_t)&1 else 0)}
img=open(sys.argv[1],'rb').read()
e=emu.Emu(img,ram_fill=0);e.tick();e.pin(PINS);e.auto_poll();e.short_memtest()
blocks=collections.deque(maxlen=4000);cnt=collections.Counter()
e.u.hook_add(UC_HOOK_BLOCK,lambda u,a,s,d:((blocks.append(a) if not blocks or blocks[-1]!=a else None),cnt.update([a])))
calls=[]
from unicorn import UC_HOOK_CODE
e.u.hook_add(UC_HOOK_CODE,lambda u,a,z,d:calls.append((hex(a),hex(u.reg_read(UC_ARM_REG_LR)),hex(u.reg_read(UC_ARM_REG_R0)),hex(u.reg_read(UC_ARM_REG_R1)),hex(u.reg_read(UC_ARM_REG_R2)))),begin=0x56c0,end=0x56f2)
e.u.reg_write(UC_ARM_REG_SP,struct.unpack_from('<I',img,0)[0])
print('run',e.run(struct.unpack_from('<I',img,4)[0],0x5b30,timeout_s=int(sys.argv[2])))
import vfp_dp;print('dp ops',vfp_dp.stats)
pc=e.u.reg_read(UC_ARM_REG_PC);print('pc %#x reached_5b30=%s events=%s'%(pc,pc==0x5b30,e.events[:3]))
print('hot blocks',[(hex(a),n) for a,n in cnt.most_common(6)])
print('flips',len(e.poll_flips),e.poll_flips[:8])
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_LR
print('r0 %#x r1 %#x lr %#x'%(e.u.reg_read(UC_ARM_REG_R0),e.u.reg_read(UC_ARM_REG_R1),e.u.reg_read(UC_ARM_REG_LR)))
print('last blocks',[hex(a) for a in list(blocks)[-12:]])
print('memset calls',len(calls),calls[-3:])
from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_SP
r4=e.u.reg_read(UC_ARM_REG_R4);spv=e.u.reg_read(UC_ARM_REG_SP)
pass #print('r4 %#x [r4] %#x r0 %#x [sp] %#x'%(r4,e.word(r4),e.u.reg_read(UC_ARM_REG_R0),e.word(spv)))
