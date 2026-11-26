#include "listening.hpp"
// This section replaces only the retired stock audio callback's body. Its
// entry is already redirected, and the shared literal pools remain untouched.
#define AUDIO_BODY __attribute__((section(".retired_audio"),noinline))
// Stays in the ITCM retired-audio region instead of the copied bank code.
#define AUDIO_ITCM __attribute__((section(".audio_itcm"),noinline))
extern "C" {
#ifdef MPP_BLUETOOTH_AUDIO
extern float mpp_bluetooth_output[16];
// Stereo phone playback uses its normal PCM level and the physical headphone
// gain, with final sum headroom.
static int32_t media_mix(float guitar,float phone,float gain){
 float value=guitar*gain+phone*gain;
 if(!__builtin_isfinite(value))return 0;
 if(value>0x1.cp30f)value=0x1.cp30f;
 if(value<-0x1.cp30f)value=-0x1.cp30f;
 return (int32_t)value;
}
#endif
volatile uint32_t mpp_listen_enabled, mpp_listen_warm;
float mpp_headphone[16];
static volatile uint32_t ramp;
static uint8_t previous[99];
static float route_gain[2];
#ifdef MPP_OUTPUT_BUFFER
// Stock DSP and DMA stay at eight frames. These are additional output blocks,
// never a larger processing deadline. Zero is the NAMLNK08 minimum latency.
volatile uint32_t mpp_output_delay_blocks;
static int32_t output_delay[96];
static unsigned delay_write,delay_count;
AUDIO_BODY void mpp_buffer_set(unsigned samples){
 if(samples!=8&&samples!=16&&samples!=32)return;
 mpp_listen_reset();
 mpp_output_delay_blocks=samples/8-1;
}
AUDIO_BODY uint32_t mpp_buffer_page(){
 #ifdef MPP_GLOBAL_BUFFER
 extern unsigned mpp_global_error;
 return (48000u<<16)|((2u|(mpp_global_error<<4))<<8)|((mpp_output_delay_blocks+1)*8);
#else
 return (48000u<<16)|(1u<<8)|((mpp_output_delay_blocks+1)*8);
#endif
}
#endif

AUDIO_BODY void mpp_listen_reset(){
 mpp_listen_enabled=0;mpp_listen_warm=1200;ramp=0;
 route_gain[0]=route_gain[1]=0;
#ifdef MPP_OUTPUT_BUFFER
 delay_write=delay_count=0;
#endif
}
AUDIO_ITCM void mpp_listen_prepare(){
 const uint32_t addr=*(volatile uint32_t*)0x2000687c;
 if(addr<0x20000000||addr>0x2003ff80){mpp_listen_reset();return;}
 const volatile uint8_t* preset=(const volatile uint8_t*)(uintptr_t)addr;
 // Node heads (type, bypass), route and chain order: the bytes the active plan
 // is compiled from. Changes settle with NAM bypassed/read-only primed and the
 // output muted. Parameter bytes 11..87 are applied live, as stock does.
 // 1200 blocks = 200 ms at the stock 48 kHz, eight-frame block size.
 for(unsigned i=1;i<99;++i){
  if(i>10&&i<88)continue;
  uint8_t value=preset[i];
  if(value!=previous[i]){previous[i]=value;mpp_listen_warm=1200;}
 }
 if(mpp_listen_warm){--mpp_listen_warm;ramp=0;}
}
AUDIO_BODY uint32_t mpp_listen_page(){
 return mpp_listen_enabled|(mpp_listen_warm?2:0)|(ramp==1024?4:0);
}
// Stock callback 0x11778..0x1183c, after the preset level that 0x6f99 already
// applies: master table 0x248c0[min(byte 0x17,99)] times the route gain at
// 0x2000af38 (main, TX slots 0/1) or 0x2000af3c (headphone, slots 2/3, when
// byte 6 is 1), smoothed by 0x3f7fdf3b per sample. Byte 7 mutes main right.
// Non-finite or excessive gains are caught by the mpp_output_protect that follows.
AUDIO_BODY void mpp_output_volume(float* l,float* r){
 const uint8_t* s=*(const uint8_t* const*)0x20006884;
 float target[2]={0,0},mute=1;
 if((uintptr_t)s>=0x20000000&&(uintptr_t)s<=0x2003ff80){
  const unsigned headphone=s[6]==1;
  target[headphone]=((const float*)0x2000af38)[headphone]*
   ((const float*)0x248c0)[s[0x17]<99?s[0x17]:99]*0x1.0628p-11f;
  if(s[7])mute=0;
 }
 float g=route_gain[0],h=route_gain[1];
 for(unsigned i=0;i<8;++i){
  mpp_headphone[i]=l[i]*h;mpp_headphone[8+i]=r[i]*h;
  l[i]*=g;r[i]*=g*mute;
  g=target[0]+g*0x1.ffbe76p-1f;h=target[1]+h*0x1.ffbe76p-1f;
 }
 route_gain[0]=g;route_gain[1]=h;
}
AUDIO_BODY void mpp_listen_render(const float* l,const float* r,int32_t* tx){
 if(!mpp_listen_enabled||mpp_listen_warm){ramp=0;
#ifdef MPP_OUTPUT_BUFFER
  delay_write=delay_count=0;
#endif
  return;}
 for(unsigned i=0;i<8;++i){
  if(ramp<1024)++ramp;
  // 21.3 ms fade to the stock packer 0x11988 scale (x*2^31), AFTER output
  // protection, so the 0.875 ceiling stays below int32 full scale.
  float gain=(float)ramp*0x1p21f;
  int32_t v[4];
  for(unsigned k=0;k<4;++k){
   const float x=(k<2?(k?r:l):mpp_headphone+(k&1)*8)[i];
#ifdef MPP_BLUETOOTH_AUDIO
   v[k]=media_mix(x,mpp_bluetooth_output[(k&1)*8+i],gain);
#else
   v[k]=(int32_t)(x*gain);
#endif
  }
#ifdef MPP_OUTPUT_BUFFER
  if(mpp_output_delay_blocks){
   const unsigned at=delay_write*32+i*4;
   for(unsigned k=0;k<4;++k){
    int32_t old=delay_count>=mpp_output_delay_blocks?output_delay[at+k]:0;
    output_delay[at+k]=v[k];v[k]=old;
   }
  }
#endif
  // Stock packer 0x11988 slot order: main L, main R, headphone L, headphone R.
  for(unsigned k=0;k<4;++k)tx[4*i+k]=v[k];
 }
#ifdef MPP_OUTPUT_BUFFER
 if(mpp_output_delay_blocks){
  if(++delay_write==mpp_output_delay_blocks)delay_write=0;
  if(delay_count<mpp_output_delay_blocks)++delay_count;
 }
#endif
}
}
