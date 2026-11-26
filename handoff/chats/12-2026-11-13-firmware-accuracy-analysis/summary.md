# 12 — Firmware Accuracy Analysis

**Date:** 2026-11-13  
**Sub-project:** firmware  
**UUID:** 664fcd1a-de18-4f48-8160-b4541e235bbb

## Goal

You are doing a CRITICAL, accuracy-first firmware analysis. Do NOT flash anything, do NOT modify existing files; write only new files under /Users/saket.gaikwad/Guitar/mighty-tone/research/firmware/space-audit/. Be token-efficient: use targeted python scripts, don't dump large outputs.

CONTEXT
We port mighty-nam (NAM amp-model firmware mod, upstream at ~/Guitar/.research/mighty-nam/firmware, proven working on NUX Mighty Plug Pro V3.0.5) to the NUX Mighty Space V3.0.4. Every Space build we flash

## Key Outcomes

The failing image has a clear, verified cause: two hooks on the boot path jump to garbage addresses, which crashes the amp at amp-init. That alone explains the red LED, no audio, no channel switching and the app not recognising it. I found two more verified bugs that would break it next, and wrote everything up in `mighty-tone/research/firmware/space-audit/REPORT.md` (plus a helper, `fn_match.py`). Nothing was flashed and no existing files were changed.

**Root causes (each checked against the bytes in `spcnam01-payload-v2.bin`):**

1. **Broken jumps at halfword-aligned hooks (high confidence, VERIFIED).** The builder's `jump()` writes `ldr.w pc,[pc,#0]` plus the target address with no paddi

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*