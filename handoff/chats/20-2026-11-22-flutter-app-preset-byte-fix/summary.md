# 20 — Flutter App Preset Byte Fix

**Date:** 2026-11-22  
**Sub-project:** flutter-app  
**UUID:** 4241860d-decb-4a7f-bc31-766032847122

## Goal

Fix the preset byte layout in the Space Tones Flutter app. App at `/Users/saket.gaikwad/Guitar/mighty-tone/app/`.

## Context

`lib/core/models/preset.dart` currently has three critical bugs that make any preset save/load unreliable:
1. `_presetLength = 125` — must be **128** (NUX Mighty Space uses 128-byte preset records)
2. Master volume offset wrong — currently reads/writes `p[100]` (the name field!) instead of **`p[84]`** (CC 73)
3. NAM marker offset wrong — currently checks `p[33..34]` inst

## Key Outcomes

The fix is complete. Here's the quick rundown:

**What was already correct** (despite the prompt describing them as bugs):
- `_presetLength = 128` ✅
- `_masterVolumeOffset = 84` ✅
- `_namMarkerOffset = 125` ✅
- `toBytes()` preserves `rawBytes` ✅

**What was actually missing and is now fixed:**

1. **`Preset.empty()`** — now seeds a live 128-byte template with `p[33..34] = [50, 50]` (AMP P7/P8 stock), `p[84] = 70` (master volume default), and passes `masterVolume: 70` to the constructor.

2. **`fromBytes()`** — `presetName` is now `String?` (default null); when no override is supplied, the name is decoded directly from `p[100..115]`.

3. **`toBytes()`** — now patches `p[100..115]` with the pr

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*