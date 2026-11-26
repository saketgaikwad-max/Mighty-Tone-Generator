# 13 — Firmware Reproducibility Audit

**Date:** 2026-11-13  
**Sub-project:** firmware  
**UUID:** ecb43765-954e-47d6-a139-faede5601b6f

## Goal

Task: verify the NUX Mighty Space firmware build is reproducible. Do NOT flash anything and do NOT modify existing files in the repo. Work in /tmp/space-repro/ and write a short report to /Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-audit/BUILD-REPRO.md (create the dir if needed). Be token-efficient; avoid dumping large outputs.

Context: ~/Guitar/mighty-tone/firmware/mighty-nam-space-generated/ is an address-translated copy of mighty-nam firmware source. The build is: python3

## Key Outcomes

The firmware reproducibility audit is complete. Here's what was found:

## SPCNAM01 Build Reproducibility — Results

**Tooling** (all resolved):
- `elftools` 0.32, `capstone` 5.0.7 — already present
- `unicorn` 2.1.4 — installed successfully
- Zig 0.13.0 — available via the `ziglang` pip package (also at `~/tools/zig-macos-aarch64-0.13.0/zig`)

**Build: ✅ Succeeds & is deterministic**
- ELF SHA-256: `5e4aba1c…da66ce` — identical across two independent runs
- Payload SHA-256: `779bc4b9…b6b18` — identical across two independent runs
- All 9 hook patches applied, all verifier checks passed

**V4 reproducibility: ❌ Does NOT match `spcnam01-payload-v2.bin` byte-for-byte**

113,127 bytes differ, b

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*