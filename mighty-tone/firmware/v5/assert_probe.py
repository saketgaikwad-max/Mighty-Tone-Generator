"""Boot an image to 0x5b30, run amp_init, and report any stock ASSERT (0x6cb8) arguments."""
import sys,struct
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import *
import emulate_v5 as E
img=open(sys.argv[1],'rb').read();e=E.machine(img);rec=[]
def s(a):
  try:return bytes(e.u.mem_read(a,60)).split(b'\0')[0].decode(errors='replace')
  except Exception:return hex(a)
e.u.hook_add(UC_HOOK_CODE,lambda u,a,z,d:rec.append((s(u.reg_read(UC_ARM_REG_R0)),s(u.reg_read(UC_ARM_REG_R1)),u.reg_read(UC_ARM_REG_R2),hex(u.reg_read(UC_ARM_REG_LR)))),begin=0x6cb8,end=0x6cb8)
print(e.run(struct.unpack_from('<I',img,4)[0],0x5b30,timeout_s=120))
e.u.reg_write(UC_ARM_REG_SP,0x20035f00);print(e.run(0x5b30,0x5b34,timeout_s=60),hex(e.u.reg_read(UC_ARM_REG_PC)))
print('asserts',rec[:3])
