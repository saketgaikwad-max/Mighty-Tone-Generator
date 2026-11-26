#!/usr/bin/env python3
# Offline model of stock Space V3.0.4 global EQ (0x1692e -> 0x16004 slot 3) built from the
# REA/Ghidra decompilation of 0x15e74, 0x198bc and 0x19fca. Reads only stock bin + CRT RAM image.
import os, struct, math
H=os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.join(H,'..'))
crt=open('firmware/v5/out/crt_SP.bin','rb').read()
fw=open('research/firmware/space-firmware-pure.bin','rb').read()
def cf(a,n=1): o=a-0x20000000; return struct.unpack('<%df'%n,crt[o:o+4*n])
def cw(a,n=1): o=a-0x20000000; return struct.unpack('<%dI'%n,crt[o:o+4*n])
def ff(a,n=1): return struct.unpack('<%df'%n,fw[a:a+4*n])
db=lambda x: 20*math.log10(abs(x)) if x else float('-inf')
import cmath
FS=48000.0
def c19fca(fs,p):
    f2=p[0]*p[5]; f8=(1-p[0])*p[5]; f5=p[6]; f9=p[7]; f6=f9*f5; f1=p[4]; f3=f6*f8
    f11=f6*f2*p[3]*f1+f3*p[3]*f1; f12=f3*f2*f1; f4=f11+f3*p[2]*f1+f12; f7=f5*f8
    f13=f5*f2*f1+f7*f1; f14=f9*f2*f1; f10=f9*f8*f1; f8=f2+f8
    f9=f11+f12+f6*p[1]*f2*f1; c=fs*2.0; f1=c*c
    f3=(f13+f7*f2+f5*p[1]*f2+f14+f10)*c
    c1=(f13+f7*p[2]+f7*f2+f14+f10)*c
    f2=f9*f1; f6=f4*f1; f5=f3+f8+f2
    return [(c1+f8+f6)/f5,(f8*2-f4*2*f1)/f5,((f8-c1)+f6)/f5,(f8*2-f9*2*f1)/f5,((f8-f3)+f2)/f5]
def c198bc(fs,p):
    f43=p[3];f2=p[4];f3=p[0]*p[10];f1=p[2];f4=(1-p[0])*p[10];f5=p[7];f6=p[8];f7=p[1]*p[11]
    f10=f2*f43;f53=f10*f1;f11=f53*f4*f5*f6;f8=(1-p[1])*p[11];f12=f11*f7;f9=p[9]
    f61=f11*f8*f9+f12*f9+f12*f8;f13=f53*f3;f12=f13*f4*f6;f14=f12*f7;f11=p[5];f54=p[6]
    f19=f14*f8;f14=f14*f9;f15=f13*f5*f6;f62=f15*f8*f9;f15=f15*f7;f25=f15*f8;f15=f15*f9
    f16=f13*f54*f6;f20=f16*f7;f22=f12*f8*f9
    f16=(f61+f53*f4*f54*f5*f6*f7+f62+f15+f25+f16*f8*f9+f20*f9+f20*f8+f13*f54*f5*f6*f7+f22+f14+f19+f13*f4*f54*f6*f7)
    f12=f43*f1;f20=f12*f3;f13=f20*f5*f6;f23=f12*f4*f5*f6
    f23=f23*f8+f23*f7+f13*f8+f13*f7;f13=f10*f3*f6;f26=f13*f7;f17=f13*f8*f9;f18=f2*f1
    f30=f26*f8;f26=f26*f9;f35=f18*f3;f27=f35*f4;f38=f27*f7*f8;f45=f27*f7*f9;f39=f35*f6*f7
    f31=f35*f6*f8*f9;f48=f27*f8*f9;f55=f39*f8;f39=f39*f9;f32=f20*f4*f6;f40=f32*f7;f32=f32*f8
    f13=f10*f4*f6;f46=f13*f7;f49=f46*f8;f59=f13*f8*f9;f21=f20*f54*f6;f46=f46*f9
    f13=f18*f4*f6;f56=f13*f7;f50=f13*f8*f9;f63=f56*f8;f56=f56*f9;f35=f35*f54
    f13=f1*f4*f6;f60=f1*f3;f24=f13*f8+f13*f7+f60*f6*f8+f60*f6*f7;f57=f2*f3
    f36=f57*f8*f9;f33=f57*f7*f8;f28=f57*f7*f9;f29=f43*f3*f6;f41=f29*f8;f29=f29*f7
    f47=f43*f4*f6;f44=f47*f7;f47=f47*f8;f51=f60*f4*f7;f43=f60*f4*f8;f52=f2*f4
    f42=f52*f8*f9;f34=f52*f7*f8;f37=f52*f7*f9;f13=f53*f11*f4;f20=f12*f11*f4*f6
    f12=f13*f6;f58=f12*f7;f53=f53*f11*f3
    f13=(f61+f62+f15+f25+f22+f14+f19+f12*f8*f9+f58*f9+f58*f8+f13*f5*f6*f8+f53*f5*f6*f8+f53*f4*f6*f8)
    f15=f18*f11*f4;f14=f18*f11*f3;f12=f1*f11*f4
    f19=f4*f8+f4*f7+f3*f8+f3*f7;c=fs*2;f1=c*c;f5=f1*c
    f12=(f24+f43+f51+f12*f8+f12*f7+f47+f44+f41+f29+f42+f37+f34+f36+f28+f33+f2*f11*f4*f8+f2*f11*f3*f8)*c
    c1=(f24+f60*f54*f8+f60*f54*f7+f43+f51+f47+f44+f41+f29+f42+f37+f34+f52*f54*f7+f36+f28+f33+f57*f54*f7)*c
    f2=(f23+f32+f40+f20*f8+f20*f7+f50+f56+f63+f31+f39+f55+f48+f45+f38+f15*f8*f9+f15*f7*f9+f15*f7*f8+f15*f6*f8+f14*f6*f8+f14*f4*f8+f59+f46+f49+f17+f26+f30+f10*f11*f4*f6*f8+f10*f11*f3*f6*f8)*f1
    f1=(f23+f21*f8+f21*f7+f32+f40+f50+f56+f63+f18*f4*f54*f6*f7+f31+f39+f55+f35*f8*f9+f35*f7*f9+f35*f7*f8+f35*f6*f7+f48+f45+f38+f27*f54*f7+f59+f46+f49+f10*f4*f54*f6*f7+f17+f26+f30+f10*f3*f54*f6*f7)*f1
    f11=f13*f5;f4=f16*f5;f3=f12+f19+f2+f11;f15=f19*3;f6=f16*3*f5;f5=f13*3*f5
    return [(c1+f19+f1+f4)/f3,(((f15+c1)-f1)-f6)/f3,(((f15-c1)-f1)+f6)/f3,(((f19-c1)+f1)-f4)/f3,
            (((f15+f12)-f2)-f5)/f3,(((f15-f12)-f2)+f5)/f3,(((f19-f12)+f2)-f11)/f3]
T=cf(0x200061c4,101); L=ff(0x1618c,5)
def lvl(p): x=p*0.039999; i=int(x); return L[i]+(L[min(i+1,4)]-L[i])*(x-i)
base=0x200052d4
def H(g,f):
    blk3=list(cf(base+0xe4,12)); blk3[0]=T[g[1]]; blk3[1]=T[g[10]]
    z=cmath.exp(-2j*cmath.pi*f/FS)
    c=c198bc(FS,blk3)
    h=(c[0]+c[1]*z+c[2]*z**2+c[3]*z**3)/(1+c[4]*z+c[5]*z**2+c[6]*z**3)
    for b in range(8):
        p=list(cf(base+0x114+b*0x20,8)); p[0]=T[100-g[2+b]]
        k=c19fca(FS,p); h*= (k[0]+k[1]*z+k[2]*z*z)/(1+k[3]*z+k[4]*z*z)
    return abs(h)*lvl(g[0])*lvl(g[11])
fac=list(fw[0x25a30:0x25a30+12]); flat=[50]*12
freqs=[50,82,100,200,400,800,1000,2000,3000,5000,8000,12000]
for name,g in [('factory',fac),('all-50',flat)]:
    print(name,g); print('  ',' '.join(f'{f}:{db(H(g,f)):+.1f}' for f in freqs))
    import math
    band=[db(H(g,f)) for f in [100*1.12**k for k in range(int(math.log(50)/math.log(1.12)))]]
    print('   mean 100Hz-5kHz dB = %+.2f'%(sum(band)/len(band)))
# sanity: CRT default block p0
print('crt blk p0', cf(base+0x114,1), 'T[49]',T[49],'T[51]',T[51])
print('3862 clamp', cf(base+0xbc,2), 'levels state c4..e0', cf(base+0xc4,8))
