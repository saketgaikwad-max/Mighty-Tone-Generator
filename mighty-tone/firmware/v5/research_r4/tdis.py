import struct,sys,hashlib
from capstone import *
RF='/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/'
IMG={'sp':RF+'space-firmware-pure.bin','pp':RF+'plugpro-firmware-pure.bin'}
md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
def load(k):return open(IMG[k],'rb').read()
def dis(d,a,n):
  for i in md.disasm(d[a:a+n],a):
    extra=''
    if i.mnemonic.startswith(('ldr','vldr')) and '[pc' in i.op_str:
      off=0
      if '#' in i.op_str: off=int(i.op_str.split('#')[-1].rstrip(']'),0)
      la=((i.address+4)&~3)+off
      extra='  ; =%#x'%struct.unpack_from('<I',d,la)[0]
    print('%06x: %-8s %s%s'%(i.address,i.mnemonic,i.op_str,extra))
if __name__=='__main__':
  d=load(sys.argv[1]);print(hashlib.sha256(d).hexdigest()[:8])
  dis(d,int(sys.argv[2],0),int(sys.argv[3],0))
