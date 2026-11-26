"""Match a Plug Pro function to Space by mnemonic sequence; report literal-pool words used."""
import struct,sys
from capstone import *
from capstone.arm import *
pp=open('plugpro-firmware-pure.bin','rb').read();sp=open('space-firmware-pure.bin','rb').read()
cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB);cs.detail=True
def fn(b,a,n=40):
  out=[];lits=[]
  for i in cs.disasm(b[a:a+400],a):
    out.append(i.mnemonic)
    for o in i.operands:
      if o.type==ARM_OP_MEM and o.mem.base==ARM_REG_PC:
        t=((i.address+4)&~3)+o.mem.disp;lits.append(struct.unpack_from('<I',b,t)[0])
    if len(out)>=n:break
  return out,lits
def best(pa,lo=0x400,hi=0x2c000,n=24):
  sig,_=fn(pp,pa,n);res=[]
  cs2=Cs(CS_ARCH_ARM,CS_MODE_THUMB);cs2.skipdata=True
  ins=[(i.address,i.mnemonic) for i in cs2.disasm(sp[lo:hi],lo)]
  m=[x[1] for x in ins]
  for k in range(len(m)-n):
    if m[k]!=sig[0]:continue
    s=sum(a==b for a,b in zip(m[k:k+n],sig))
    if s>=n-3:res.append((s,ins[k][0]))
  return sorted(res,reverse=True)[:4]
if __name__=='__main__':
  for arg in sys.argv[1:]:
    p,s=[int(x,16) for x in arg.split(':')]
    a,la=fn(pp,p&~1);b,lb=fn(sp,s&~1)
    print('PP %x vs SP %x mnem-sim %d/40'%(p,s,sum(x==y for x,y in zip(a,b))),'best SP matches',[(c,hex(x)) for c,x in best(p&~1)])
    print('   PP lits',[hex(x) for x in la[:8]]);print('   SP lits',[hex(x) for x in lb[:8]])
