# 15 — Firmware R4 Output Volume

**Date:** 2026-11-18  
**Sub-project:** firmware  
**UUID:** fb8a24da-390b-47e6-8530-f8d0327e2b11

## Goal

URGENT: NUX Mighty Space r4 firmware has sound (guitar input fixed) but output is still extremely low even with master cranked to full. Preset volumes are inconsistent across the 7 NAM slots. NAM amps don't feel responsive or dynamic. Build r5.

## Project location
`/Users/saket.gaikwad/Guitar/mighty-tone/firmware/v5/`

## Stock firmware (TRUE stock, use this ONLY)
`/Users/saket.gaikwad/Guitar/mighty-tone/firmware/research/firmware/space-firmware-pure.bin`
Do NOT use `spcnam01-payload.bin` — it 

## Key Outcomes

That finished task was an earlier search for the NAM model tooling and libraries. I already used it to build the host model library behind the per-slot gain measurements, so nothing further is needed. r5 is still final at `v5/out/NGA30W_SPCNAM01_v5_seeded_r5.bin` (SHA-256 `13abfa9fefe9871c1b55e9500dfc0cd0cb9d3f4ea50406825abc597dfabe0e37`), and nothing has been flashed.

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*