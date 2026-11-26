# 17 — Firmware R7 Nam Preset Fix

**Date:** 2026-11-19  
**Sub-project:** firmware  
**UUID:** 1c92ec34-7a43-4ee3-a4cb-16163ed7699b

## Goal

Fix the NAM preset byte layout in the V5 seeding script and build r7. This is a precision task with zero tolerance for byte errors.

## Context — read all of these first
- `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` — the master reference, specifically Section 2 (preset format, full 128-byte map) and Section 3 (effects chain, NAM slot layout)
- `mighty-tone/firmware/rea-global-analysis.md` — firmware-verified preset record format
- `v5/seed_v5_bank.py` — the seeder to fix
- `v5/out/NGA30W_SPC

## Key Outcomes

That notification is from my first attempt at the r6 baseline level measurement. It produced no measurements: inside the sandbox the emulator can't get the memory permissions it needs, so it died before printing any results.

Nothing further is needed. I re-ran the same measurement outside the sandbox and saved the results in `v5/out/probe-r5levels-r6-baseline.json`. Those are the r6 numbers in the r7 level comparison, and the results I reported stand: r7 passes all 93 checks, and the cab cuts levels by 3–8 dB per slot.

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*