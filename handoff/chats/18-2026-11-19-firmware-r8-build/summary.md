# 18 — Firmware R8 Build

**Date:** 2026-11-19  
**Sub-project:** firmware  
**UUID:** 639310c2-9a88-4bac-9431-b87f087a0d78

## Goal

Build r8 of NUX Mighty Space SPCNAM01. This is a precision seeder-only task — no firmware code changes.

## Read these first
- `v5/VERIFICATION-V5.md` Section 14 — r7 findings and open issues
- `v5/out/verify-r7.log` — slot-0 full byte dump with field labels
- `v5/seed_v5_bank.py` — current seeder (r7 state)
- `mighty-tone/firmware/rea-gaps-report.md` — confirmed safe bytes for NAM marker
- `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` Section 2 — full preset byte map
- `mighty-tone/firmware/re

## Key Outcomes

That notification was for the slot 2–6 level runs on r7 and the pre-calibration r8 build. I had already used those results to set the r8 levels in my last update, so there's nothing new and no follow-up needed. The final r8 image (`NGA30W_SPCNAM01_v5_seeded_r8.bin`) and Section 15 of `VERIFICATION-V5.md` are unchanged.

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*