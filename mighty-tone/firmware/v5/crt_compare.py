"""Emulate stock PP and Space C-runtime init; compare RAM tables referenced by the port."""
import emu,struct
R='/Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/'
PP=open(R+'plugpro-firmware-pure.bin','rb').read();SP=open(R+'space-firmware-pure.bin','rb').read()
rams={}
for name,b,entry in (('PP',PP,0x22641),('SP',SP,0x25c71)):
  e=emu.Emu(b);r=e.call(entry);print(name,'returned',r['returned'],hex(r['pc']),r['err'],r['events'][:2])
  rams[name]=e.read(0x20000000,0x40000);open(f'out/crt_{name}.bin','wb').write(rams[name])
pp,sp=rams['PP'],rams['SP']
print('PP codec@0x284',pp[0x284:0x299].hex(),'b8',hex(pp[0x2b8]),'c2',hex(pp[0x2c2]),'8e',hex(pp[0x28e]))
print('SP codec@0x274',sp[0x274:0x289].hex(),'a8',hex(sp[0x2a8]),'b2',hex(sp[0x2b2]),'7e',hex(sp[0x27e]))
print('SP codec@0x284',sp[0x284:0x299].hex())
for base,b,name in ((0x530,pp,'PP@530'),(0x520,sp,'SP@520'),(0x530,sp,'SP@530')):
  print(name,' '.join('/'.join('%x'%x for x in struct.unpack_from('<3I',b,base+i*12)) for i in range(11)))
