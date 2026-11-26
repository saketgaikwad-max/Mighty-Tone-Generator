# 22 — Flutter App Stage0 Library

**Date:** 2026-11-24  
**Sub-project:** flutter-app  
**UUID:** a70bef01-bec3-4fac-b046-726b90bd455a

## Goal

You are completing two Stage 0 library feature tasks for the Space Tones Flutter app. Neither requires the app to compile first.

Read these for context before starting:
- mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md (sections on NAM upload, TONE3000 protocol)
- mighty-tone/docs/FIRMWARE-HANDOFF-V3.md (session context)
- mighty-tone/app/lib/core/protocol/tone3000_client.dart (existing client to build on)
- ~/.research/mighty-nam/app/packages/nam_link/lib/src/model.dart (A2-Lite reference to port

## Key Outcomes

Both Stage 0 tasks finished successfully. The background search confirmed the reference file exists at `/Users/saket.gaikwad/Guitar/.research/mighty-nam/app/packages/nam_link/lib/src/model.dart` — it was already read and used during implementation.

**What was delivered:**

**Task 1 — `a2lite_converter.dart` (new file)**
Strict port of the reference converter. `A2LiteConverter.convert(bytes)` returns `A2LiteOk(slotBytes)` or `A2LiteError("Not A2-Lite: weight count is 2048, expected 1871")`. All five checks enforced: arch=WaveNet, version=0.7.0, sample_rate=48000, topology match, weight count==1871 exactly.

**Task 2 — TONE3000 OAuth scaffold (6 files modified)**
- `kTone3000ClientId = 't3k_p

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*