import struct,sys
from capstone import *
from tdis import load
d=load('sp');md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
targets={int(x,0) for x in sys.argv[1:]}
# brute force: every halfword offset, decode one insn
for a in range(0,0x2c000,2):
  for i in md.disasm(d[a:a+4],a,1):
    if i.mnemonic.startswith('ldr') and '[pc' in i.op_str:
      off=int(i.op_str.split('#')[-1].rstrip(']'),0) if '#' in i.op_str else 0
      la=((a+4)&~3)+off
      if la in targets: print(hex(a),i.mnemonic,i.op_str,'-> pool',hex(la))
