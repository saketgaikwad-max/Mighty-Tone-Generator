// NAMACP01: offline active-node dispatcher, independent of the DMA experiment.
#include "active_chain.hpp"
#include "fx_blocks.hpp"
#include "cut_eq.hpp"
#define BANK __attribute__((section(".banktext"),noinline))
#define LOW __attribute__((section(".driver_query"),noinline))
#define BANK_DSP __attribute__((section(".banktext")))
extern "C" void mpp_tail_resume(unsigned);
extern "C" void mpp_fx_graph_update(unsigned);
#ifdef MPP_USB_NAM_CONTROLS
extern "C" void mpp_nam_reset();
#endif
extern "C" void mpp_fx_graph_process(unsigned,float*,float*);

// ── Plan A: universal slot light DSP ─────────────────────────────────────────
// Definitions shared with stock_chain_firmware.cpp via active_chain.hpp.
// These zero-initialise in .bss (STATE region) — no SDRAM, no heap.
SlotAlgo   g_slot_algo[9]   = {}; // 9 B: all kStock on boot
LightState g_light_state[9] = {}; // 180 B: phase/params all zero

// Parabolic sine approximation: same wave shape as mpp::fx::Engine (fx_blocks.cpp).
// Input: phase in [0,1) → output ≈ sin(2π·phase) in [−1, 1].
// .text is full up to the pinned kernels at 0x204b8; any out-of-line copy goes to BANKCODE.
BANK_DSP static inline float light_sin(float ph) {
 float x=ph*2.0f-1.0f;
 float y=4.0f*x*(1.0f-(x<0.0f?-x:x));
 return y+0.225f*(y*(y<0.0f?-y:y)-y);
}

// ── Tremolo: amplitude modulation via LFO ────────────────────────────────────
// param0 = rate (Hz), param1 = depth [0,1]
BANK_DSP static void process_tremolo(LightState& s,const float* iL,const float* iR,
                             float* oL,float* oR){
 for(unsigned i=0;i<8;++i){
  s.phase+=s.param0*(1.0f/48000.0f);
  if(s.phase>=1.0f)s.phase-=1.0f;
  float mod=0.5f+0.5f*light_sin(s.phase); // [0,1]
  float gain=1.0f-s.param1+s.param1*mod;
  oL[i]=iL[i]*gain; oR[i]=iR[i]*gain;
 }
}

// ── Phaser: 2 first-order allpass stages, LFO-modulated coefficient ──────────
// param0 = rate (Hz); param1/state1 = stage 1/2 state.
// Stage per fx_blocks.cpp mode 5: y = s - a*x, s' = x + a*y, i.e.
// y[n] = -a*x[n] + x[n-1] + a*y[n-1]. a in [0.15, 0.85] keeps |a| < 1 (stable)
// and sweeps the single 50/50 dry/wet notch over ~1.2–9.7 kHz.
// Wet path runs on the L/R mono sum; dry stays per channel.
BANK_DSP static void process_phaser(LightState& s,const float* iL,const float* iR,
                            float* oL,float* oR){
 for(unsigned i=0;i<8;++i){
  s.phase+=s.param0*(1.0f/48000.0f);
  if(s.phase>=1.0f)s.phase-=1.0f;
  const float a=0.5f+0.35f*light_sin(s.phase);
  const float x=0.5f*(iL[i]+iR[i]);
  const float y1=s.param1-a*x;  s.param1=x+a*y1;
  const float y2=s.state1-a*y1; s.state1=y1+a*y2;
  oL[i]=0.5f*iL[i]+0.5f*y2;
  oR[i]=0.5f*iR[i]+0.5f*y2;
 }
}

// ── AutoWah: envelope follower into 1-pole LP cutoff ─────────────────────────
// param0 = sensitivity [0,1], also the dry/wet blend (0 = dry); state1 = LP state.
// Envelope and LP run on the L/R mono sum; dry stays per channel.
BANK_DSP static void process_autowah(LightState& s,const float* iL,const float* iR,
                             float* oL,float* oR){
 for(unsigned i=0;i<8;++i){
  const float x=0.5f*(iL[i]+iR[i]);
  s.phase=s.phase*0.999f+__builtin_fabsf(x)*0.001f; // slow envelope follower
  const float fc=200.0f+s.phase*s.param0*4000.0f;   // Hz
  const float w=fc*(3.14159f/48000.0f);
  const float g=w/(1.0f+w);
  s.state1+=g*(x-s.state1);                         // 1-pole LP
  const float wet=s.state1*s.param0;
  oL[i]=iL[i]*(1.0f-s.param0)+wet;
  oR[i]=iR[i]*(1.0f-s.param0)+wet;
 }
}

// ── Dispatcher (called from mpp_active_dispatch) ─────────────────────────────
BANK_DSP static void process_light(SlotAlgo algo,LightState& s,
                           const float* iL,const float* iR,
                           float* oL,float* oR){
 switch(algo){
  case SlotAlgo::kTremolo:process_tremolo(s,iL,iR,oL,oR);return;
  case SlotAlgo::kPhaser: process_phaser (s,iL,iR,oL,oR);return;
  case SlotAlgo::kAutoWah:process_autowah(s,iL,iR,oL,oR);return;
  default:for(unsigned i=0;i<8;++i){oL[i]=iL[i];oR[i]=iR[i];}return; // passthrough
 }
}

namespace {
mpp::graph::Plan plan;
uint8_t previous[24];
unsigned valid,previous_mask;
float audio[2][2][8];
uint32_t word(uintptr_t a){return *(volatile uint32_t*)a;}
}
extern "C" {
// count, rebuilds, last-block stock calls, last-block custom calls, invalid plans.
volatile uint32_t mpp_graph_stats[5];
LOW void mpp_driver_capture(unsigned,uint32_t){}
LOW void mpp_driver_control(unsigned){}
LOW uint32_t mpp_driver_page(unsigned page,uint32_t* value){
 if(page<118||page>123)return 1;
 *value=page==118?0xac010001:mpp_graph_stats[page-119];return 0;
}
LOW void mpp_graph_fades(float* l,float* r,const float* gain,unsigned count){
 for(unsigned n=0;n<count;++n)for(unsigned i=0;i<8;++i){l[i]*=gain[i];r[i]*=gain[i];}
}
BANK void mpp_active_dispatch(){
 const auto* p=(const uint8_t*)(uintptr_t)word(0x2000687c);
 auto* l=(float*)0x20010280;auto* r=(float*)0x200102a0;
 mpp_graph_stats[2]=mpp_graph_stats[3]=0;
 if((uintptr_t)p<0x20000000||(uintptr_t)p>0x2003ff80){
  for(unsigned i=0;i<8;++i)l[i]=r[i]=0;
  valid=0;plan.count=0;mpp_graph_stats[0]=0;++mpp_graph_stats[4];return;
 }
 uint8_t fx[32],key[24];mpp_fx_get(fx);
 for(unsigned i=0;i<9;++i){key[i]=p[i+1]&64;key[9+i]=p[90+i];}
 key[18]=fx[1];key[19]=fx[2];key[20]=fx[17];key[21]=fx[18];key[22]=p[89];key[23]=p[99];
 bool changed=!valid;
 for(unsigned i=0;i<24;++i)if(key[i]!=previous[i])changed=true;
 if(changed){
  if(!mpp::graph::compile(p,fx,plan)){
   plan.count=0;valid=0;++mpp_graph_stats[4];
  }else{
   unsigned mask=0;for(unsigned i=0;i<plan.count;++i)mask|=1u<<plan.nodes[i];
   for(unsigned id=7;id<=8;++id)if(valid&&(mask&(1u<<id))&&!(previous_mask&(1u<<id)))mpp_tail_resume(id);
   if((mask&(1u<<4))&&!(previous_mask&(1u<<4)))mpp_cut_eq_init();
   #ifdef MPP_USB_NAM_CONTROLS
   mpp_nam_reset();
   #endif
   mpp_fx_graph_update(mask);previous_mask=mask;
   for(unsigned i=0;i<24;++i)previous[i]=key[i];
   valid=1;++mpp_graph_stats[1];
  }
 }
 mpp_graph_stats[0]=plan.count;mpp_graph_stats[2]=mpp_graph_stats[3]=0;
 if(!valid){for(unsigned i=0;i<8;++i)l[i]=r[i]=0;return;}
 // Validate before the stock manager can index its stage descriptor table.
 // Keep that routing-state manager/loaders; replace its audio dispatcher.
 ((void(*)())0xd909)();
 const auto* input_l=(const float*)(uintptr_t)word(0x200005c0);
 const auto* input_r=(const float*)(uintptr_t)word(0x200005c4);
 for(unsigned i=0;i<8;++i){audio[0][0][i]=input_l[i];audio[0][1][i]=input_r[i];}
 // Retain exact stock transition gain placement, without the unused callback
 // copies. At unity (normal playback) none of these gain loops execute.
 const auto* gain=(const float*)0x200102c0;
 bool fading=false;for(unsigned i=0;i<8;++i)if(gain[i]!=1.f)fading=true;
 unsigned at=0,fades=0;
 for(unsigned n=0;n<plan.count;++n){
  const unsigned id=plan.nodes[n];
  if(fading){
   mpp_graph_fades(audio[at][0],audio[at][1],gain,plan.fade_steps[n]-fades);fades=plan.fade_steps[n];
  }
  if(id>=11){mpp_fx_graph_process(id-11,audio[at][0],audio[at][1]);++mpp_graph_stats[3];}
  else{
   // Plan A: intercept stock slots 1..9 when a light algo is assigned
   if(id>=1&&id<=9){
    const unsigned slot_idx=id-1; // node ids 1..9 → slot_idx 0..8
    if(g_slot_algo[slot_idx]!=SlotAlgo::kStock){
     process_light(g_slot_algo[slot_idx],g_light_state[slot_idx],
                   audio[at][0],audio[at][1],audio[at^1][0],audio[at^1][1]);
     at^=1;++mpp_graph_stats[2];
     continue; // skip stock callback for this slot
    }
   }
   auto callback=(void(*)(const float*,const float*,float*,float*))(uintptr_t)word(0x20000520+id*12);
   if(id==4)callback=mpp_cut_eq_process;
   callback(audio[at][0],audio[at][1],audio[at^1][0],audio[at^1][1]);
   at^=1;++mpp_graph_stats[2];
  }
 }
 if(fading)mpp_graph_fades(audio[at][0],audio[at][1],gain,22-fades);
 for(unsigned i=0;i<8;++i){l[i]=audio[at][0][i];r[i]=audio[at][1][i];}
}
}
