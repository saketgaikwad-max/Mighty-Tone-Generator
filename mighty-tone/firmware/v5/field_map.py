"""Map PP field offsets reached through *(base+disp) to Space offsets via matched sites."""
import sys, verify_relocs as V
from capstone.arm import ARM_OP_MEM
from collections import Counter
cs=V.cs
lin_pp=V.linear(V.PP,'pp');idx={a:k for k,(a,_,_) in enumerate(lin_pp)}
lin_sp=V.linear(V.SP,'sp');sidx={a:j for j,(a,_,_) in enumerate(lin_sp)}
def ins(b,lin,j):a,_,s=lin[j];return next(cs.disasm(b[a:a+s],a,count=1))
def mem(i):
  m=[o for o in i.operands if o.type==ARM_OP_MEM];return m[0].mem if m else None
def chain(b,lin,k,want_disp):
  """From literal load at index k, follow ldr [base,#want_disp] then first access via result."""
  base=ins(b,lin,k).operands[0].reg
  for j in range(k+1,min(k+8,len(lin))):
    i=ins(b,lin,j);m=mem(i)
    if i.mnemonic.startswith('ldr') and m and m.base==base and m.disp==want_disp and i.operands[0].reg!=base:
      dst=i.operands[0].reg
      for jj in range(j+1,min(j+6,len(lin))):
        i2=ins(b,lin,jj);m2=mem(i2)
        if m2 and m2.base==dst:return jj,i2.mnemonic,m2.disp
      return None
    if i.operands and i.operands[0].type==1 and i.operands[0].reg==base and not i.mnemonic.startswith(('str','cmp','tst')):return None
  return None
pp_base,sp_base,disp=[int(x,16) for x in sys.argv[1:4]]
pairs=Counter()
for L in V.loaders(V.PP,pp_base,'pp'):
  k=idx[L];c=chain(V.PP,lin_pp,k,disp)
  if not c:continue
  got=None
  for ctx,pre in((20,8),(32,12),(48,20)):
    s=max(0,k-pre);sig=[x[1] for x in lin_pp[s:s+ctx]];cand=V.best(sig,V.SP,'sp',top=2)
    if cand and cand[0][0]>=ctx-3 and not(len(cand)>1 and cand[0][0]==cand[1][0]):got=sidx[cand[0][1]]+(k-s);break
  if got is None:continue
  if V.lit_of(V.SP,ins(V.SP,lin_sp,got))!=sp_base:pairs[('BASE-MISMATCH',c[2])]+=1;continue
  d=chain(V.SP,lin_sp,got,disp)
  pairs[(c[2],d[2] if d else None)]+=1
for (p,s),n in sorted(pairs.items(),key=lambda x:str(x)):print(f'PP +{p:#x} -> SP {s if s is None or isinstance(s,str) else hex(s)} x{n}' if not isinstance(p,str) else f'{p} {s} x{n}')
