"""Isolate: stock memset 0x56f0(r0=dst,r1=0x200,r2=0) under various Unicorn hook setups."""
from unicorn import *
from unicorn.arm_const import *
img=open('/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-firmware-pure.bin','rb').read()
def run(mode,write_hook,block_hook):
  u=Uc(UC_ARCH_ARM,mode);u.mem_map(0,0x40000);u.mem_write(0,img[:0x40000]);u.mem_map(0x20000000,0x400000)
  if write_hook:u.hook_add(UC_HOOK_MEM_WRITE,lambda *a:None)
  if block_hook:u.hook_add(UC_HOOK_BLOCK,lambda *a:None)
  u.reg_write(UC_ARM_REG_R0,0x20006678);u.reg_write(UC_ARM_REG_R1,0x200);u.reg_write(UC_ARM_REG_R2,0)
  u.reg_write(UC_ARM_REG_SP,0x20035f00);u.reg_write(UC_ARM_REG_LR,0x3fff1)
  try:u.emu_start(0x56f1,0x3fff0,timeout=5_000_000);return 'ok r0=%#x'%u.reg_read(UC_ARM_REG_R0)
  except UcError as e:return 'ERR %s r0=%#x'%(e,u.reg_read(UC_ARM_REG_R0))
for mode,mn in ((UC_MODE_THUMB|UC_MODE_MCLASS,'mclass'),(UC_MODE_THUMB,'thumb')):
  for w in (0,1):
    for b in (0,1):print(mn,'write_hook',w,'block_hook',b,run(mode,w,b))
