"""Brute-force: every halfword address whose decoded instruction PC-relatively loads a given literal."""
import struct,sys
from capstone import *
from capstone.arm import *
cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB);cs.detail=True
def loaders(b,lit,span=0x1000):
  r=[]
  for a in range(max(0,lit-span),lit,2):
    i=next(cs.disasm(b[a:a+4],a,count=1),None)
    if not i:continue
    for o in i.operands:
      if o.type==ARM_OP_MEM and o.mem.base==ARM_REG_PC and ((a+4)&~3)+o.mem.disp==lit:r.append(a)
  return r
if __name__=='__main__':
  b=open(sys.argv[1],'rb').read()
  for x in sys.argv[2:]:print(x,[hex(a) for a in loaders(b,int(x,16))])
