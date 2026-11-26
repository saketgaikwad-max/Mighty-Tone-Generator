"""Verify AMP descriptor identity (PP vs Space) and references into the AUDIO_BODY region."""
import struct, verify_relocs as V
PP,SP=V.PP,V.SP
d=lambda b,base,i:struct.unpack_from('<8I',b,base+32*i)
print('idx  PP(f1 size,f3 data,f6,f7)             SP(f1,f3,f6,f7)')
for i in (9,10,12,13,16,17,18,22,25):
  p,s=d(PP,0x1ab60,i),d(SP,0x1da60,i)
  print(f'{i:3}  {p[1]:#8x} {p[3]:#10x} {p[6]:#8x} {p[7]:#8x}  | {s[1]:#8x} {s[3]:#10x} {s[6]:#8x} {s[7]:#8x}')
# byte identity of model-16 init: PP 0x1c0e8..0x1c270 vs SP 0x1efe8..0x1f170 and SP model 25 0x1e8fc..0x1ea84
pi=PP[0x1c0e8:0x1c270];s16=SP[0x1efe8:0x1f170];s25=SP[0x1e8fc:0x1ea84]
print('len',len(pi),len(s16),len(s25),'SP16==SP25 bytes',sum(a==b for a,b in zip(s16,s25)),'PP16 vs SP16 same',sum(a==b for a,b in zip(pi,s16)))
LO,HI=0x1efe8,0x1f170
words=[(i,v) for i in range(0,len(SP)-3,4) for v in [struct.unpack_from('<I',SP,i)[0]] if LO<=v<HI+1]
print('aligned words in whole file pointing into span:',[(hex(i),hex(v)) for i,v in words])
lin=V.linear(SP,'sp');br=[];pcl=[]
for a,mn,s in lin:
  if (LO<=a<HI):continue
  if mn in('bl','b','b.w','cbz','cbnz','blx') or mn.startswith('b'):
    i=next(V.cs.disasm(SP[a:a+s],a,count=1),None)
    if i and i.op_str.startswith('#'):
      t=int(i.op_str.split('#')[-1],0)
      if LO<=t<HI:br.append((hex(a),mn,hex(t)))
  elif mn.startswith(('ldr','vldr','adr')):
    i=next(V.cs.disasm(SP[a:a+s],a,count=1),None)
    if i:
      for o in i.operands:
        if o.type==3 and o.mem.base==11+0 and False:pass
      try:
        from capstone.arm import ARM_OP_MEM,ARM_REG_PC
        for o in i.operands:
          if o.type==ARM_OP_MEM and o.mem.base==ARM_REG_PC:
            t=((a+4)&~3)+o.mem.disp
            if LO<=t<HI:pcl.append((hex(a),hex(t)))
      except Exception:pass
print('direct branches into span from outside:',br)
print('PC-relative loads into span from outside:',pcl)
