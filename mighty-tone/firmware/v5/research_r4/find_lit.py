import struct,sys
from tdis import load,dis
k=sys.argv[1];v=int(sys.argv[2],0);d=load(k)
for a in range(0,0x2c000,4):
  if struct.unpack_from('<I',d,a)[0]==v: print(k,'literal at',hex(a))
