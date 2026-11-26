# DESIGN-TOKENS — Space Tones AI Reference
# Source: lib/core/theme/boss_theme.dart + widget files
# Dense format: one entry per line.

## BossColors — Surface
surface=#3A3D42  surfaceLight=#454850  surfaceDark=#2E3035  surfaceDarker=#25272B  recess=#1A1C1F

## BossColors — Enclosure Gradient
enclosureTop=#565D66  enclosureBottom=#2E3035  enclosureBorder=#A2AAB3

## BossColors — LCD / Display
lcd=#292D30  lcdDim=#484E53  lcdLit=#FFFFFF
segBg=#373B40  segLit=#EEF2F5  segGhost=#6A747C

## BossColors — Track / Fader
track=#373B40  trackGroove=#111622

## BossColors — LED
led=#04FDBF (teal, on)  ledOff=#2C2D33 (off)  ledRed=#E74C3C

## BossColors — Chrome / Metal
chromeLight=#D8D8D8  chromeMid=#A0A0A0  chromeDark=#707070  faderHandle=#E8E8E8

## BossColors — Text
textPrimary=#FFFFFF  textSecondary=#9B9FA4  textDim=#5A5D62  label=#9A9DA2

## BossColors — Misc
glowBlue=#3388FF  bossBtn=#454850  bossBtnBorder=#666A73
outline=#5F656E  subtleBorder=#50535A

## BossColors — Bank (indexed + named)
bank[0]=bankGreen=#2ECC71  bank[1]=bankOrange=#E67E22  bank[2]=bankRed=#E74C3C
bank[3]=bankBlue=#3498DB   bank[4]=bankCyan=#1ABC9C    bank[5]=bankPink=#E91E8A
bank[6]=bankPurple=#9B59B6  bankYellow=#E5C779 (comp/cab warm)  bankTeal=#04FDBF

## BossColors — Block Colors (EffectSlotType.name → hex)
gate=#9AADC2  comp=#E5C779  fxa=#F4AC75  fxb=#F4AC75  drive=#F4AC75
nam=#7BDDF3   cab=#8AA6EE   eq=#A6D88A   mod=#C3A0EF  delay=#7CE4BD  reverb=#EEA5C9

## Scaffold BG (ThemeData.scaffoldBackgroundColor)
#242A2F

## LED States
on: BossColors.led=#04FDBF, shadow halo at .withOpacity(0.75) blurRadius 8
off: BossColors.ledOff=#2C2D33, inset shadow
default size: 9px (normal), 13px (isBig=true), override via size param
red variant: isRed=true → BossColors.ledRed
pulse: AnimationController repeat(reverse:true), opacity 1.0→0.45

## Typography
primary_font=Archivo  mono_font=ShareTechMono
labelSmall: 9px w600 letterSpacing:1.4 textPrimary UPPERCASE
bodyMedium: 12px textPrimary
titleMedium: 17px w500 letterSpacing:1.0 textPrimary
titleLarge: 19px w600 letterSpacing:2.4 textPrimary
mono_readout: ShareTechMono segLit 12-18px
kicker: 7-8px uppercase letterSpacing:1.6 textPrimary.withOpacity(0.9)
chain_label: 6.5px letterSpacing:0.5-0.8 (block name inside 64×72 card)

## Widget Constructor Signatures (11 widgets)

BossActionButton({required String label, Widget? icon, VoidCallback? onTap})
BossFader({required String label, required double value, double min=0.0, double max=100.0, ValueChanged<double>? onChanged, bool showHelp=false, VoidCallback? onHelpTap, String unit='', int tickCount=10, String Function(double)? formatValue})
BossFootswitch({required bool isOn, required VoidCallback onToggle, String? label, bool isSmall=false})
BossLcdPanel({required Widget child, EdgeInsets padding=EdgeInsets.all(10), double borderRadius=16.0})
BossLed({bool isOn=false, bool isBig=false, bool isRed=false, bool pulse=false, double? size})
BossModule({required Widget child, String? title, String? kicker, Widget? trailing, EdgeInsets padding=EdgeInsets.all(14), double borderRadius=22.0})
BossSevenSegment({required String text, double digitWidth=26.0, double digitHeight=46.0, double gap=8.0, EdgeInsets padding=EdgeInsets.symmetric(h:18,v:14)})
BossStompPad({bool isActive=false, VoidCallback? onTap, Widget? child, double height=118.0, double? width})
BossSwitcher({required List<String> options, required int selectedIndex, required ValueChanged<int> onChanged, String? label, String? hint, bool isBoxStyle=false})
ChainBlockCard.fromSlot({required ChainSlot slot, required bool isSelected, VoidCallback? onTap, VoidCallback? onLongPress, bool showDragHandle=false, bool isAmpCabActive=false})
ChainBlockCard.peqSlot({required ParametricEQ peq, bool isSelected=false, VoidCallback? onTap})
ChainBlockCard.empty({VoidCallback? onTap})
