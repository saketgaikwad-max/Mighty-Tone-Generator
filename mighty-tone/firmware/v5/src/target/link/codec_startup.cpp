#include <stdint.h>

extern "C" {

// Linker-defined BANKCODE region boundaries
extern char __bank_start[];  // RAM destination 0x2030f000
extern char __bank_end[];    // RAM end 0x20313f20
extern char __bank_load[];   // Flash source 0x303a6000

// BANKCODE subsystem init functions (only valid after copy)
void mpp_bank_init();
void mpp_fx_init();
void mpp_cut_eq_init();
void mpp_tuner_init();

volatile uint32_t mpp_codec_startup_seen;
volatile uint32_t mpp_bank_boot_done;

#ifdef MPP_GLOBAL_BUFFER
__attribute__((section(".codec_startup")))
#endif
unsigned mpp_codec_startup_write(unsigned device,unsigned reg,uint8_t* data,unsigned size){
 // Boot-time BANKCODE loading: copy NAM runtime from flash to RAM on first call.
 // Without this, the audio IRQ calls into uninitialized RAM and HardFaults.
 if(!mpp_bank_boot_done){
  volatile uint32_t* dst=(volatile uint32_t*)__bank_start;
  const volatile uint32_t* src=(const volatile uint32_t*)__bank_load;
  const volatile uint32_t* end=(const volatile uint32_t*)__bank_end;
  while(dst<end) *dst++=*src++;
  __asm__ volatile("dsb sy":::"memory");
  *(volatile uint32_t*)0xE000EF50=0;
  __asm__ volatile("dsb sy\nisb sy":::"memory");
  void(*volatile call)(void);
  call=mpp_bank_init; call();
  call=mpp_fx_init; call();
  call=mpp_cut_eq_init; call();
  call=mpp_tuner_init; call();
  mpp_bank_boot_done=1;
 }
 if(device==0x20 && reg<21 && size==1 && (uintptr_t)data==0x20000274u+reg){
  if(reg==0){
   mpp_codec_startup_seen=0x434f4431;
   *(volatile uint8_t*)0x200002a8=0xff;
   *(volatile uint8_t*)0x200002b2=0xff;
  }
  if(reg==10 && mpp_codec_startup_seen==0x434f4431 && (*data==0 || *data==0x22))
   *data=0x22;
 }
 return ((unsigned(*)(unsigned,unsigned,uint8_t*,unsigned))0x9e6d)(device,reg,data,size);
}
__attribute__((section(".banktext"))) uint32_t mpp_codec_filter_page(){
 const uint32_t adc=*(volatile uint8_t*)0x200002a8,dac=*(volatile uint8_t*)0x200002b2;
 const uint32_t flags=(mpp_codec_startup_seen==0x434f4431?1:0)|
   (*(volatile uint8_t*)0x2000027e==0x22?2:0)|(adc==0x22?4:0)|(dac==0x0a?8:0);
 return 0xc1000000u|(flags<<16)|(adc<<8)|dac;
}
}
