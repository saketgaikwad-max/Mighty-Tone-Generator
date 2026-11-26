ENTRY(mpp_stock_amp_init)
EXTERN(mpp_probe_audio mpp_probe_version mpp_probe_query mpp_stock_amp_process mpp_stock_preset_select mpp_bank_service)
MEMORY {
 CODE (rx) : ORIGIN = 0x1f35c, LENGTH = 0x13d4
 AUDIO_BODY (rx) : ORIGIN = 0x1efe8, LENGTH = 0x188
 STATE (rw) : ORIGIN = 0x202e4020, LENGTH = 0x2afe0
 BANKCODE (rx) : ORIGIN = 0x2030f000, LENGTH = 0x5800
}
SECTIONS {
 .banktext : AT(0x303a6000) {
  __bank_start = .;
  *(.banktext*)
  *nam_controls.o(.text* .rodata*)
  *nam_controls_runtime.o(.text* .rodata*)
  *usb_audio.o(.text* .rodata*)
  *listening.o(.retired_audio*)
  *cut_eq.o(.text* .rodata*)
  *cut_eq_runtime.o(.text* .rodata*)
  *fx_blocks.o(.text* .rodata*)
  *fx_runtime.o(.text* .rodata*)
  *reply_transport.o(.text* .rodata*)
  *preset_bank.o(.text* .rodata*)
  *global_buffer.o(.text* .rodata*)
  *preset_runtime.o(.text* .rodata*)
  *effect_profiler.o(.text* .rodata*)
  *tuner.o(.text* .rodata*)
  *(.driver_capture*)
  . = ALIGN(4); __bank_end = .;
 } > BANKCODE
 __bank_load = LOADADDR(.banktext);
 .retired_audio : { *(.retired_audio*) *(.audio_itcm*) } > AUDIO_BODY
 .text : { *(.text*)
  . = 0x204b8; /* kernels at 0x204b8, exactly NAMLNK16/18 */
  *(.rodata*) *(.codec_startup) *(.driver_query*)
 } > CODE
 .ARM.exidx : { *(.ARM.exidx*) } > AUDIO_BODY
 .data : { *(.data*) } > STATE
 .bss (NOLOAD) : { *(.bss*) *(COMMON) *(.state_tail) } > STATE
 /DISCARD/ : { *(.comment*) *(.ARM.attributes*) }
}
ASSERT(SIZEOF(.data)==0,"No hidden initialized data")
ASSERT(SIZEOF(.bss)<=0x2afe0,"Preset state collides with copied code")
/* Load 0x303a6000..0x303ab800 < retired AMP storage end 0x303ac000; run 0x2030f000..
   0x20314800 < retired amp-model arena end 0x2031b000. */
ASSERT(SIZEOF(.banktext)<=0x5800,"Preset code exceeds audited retired resource")
