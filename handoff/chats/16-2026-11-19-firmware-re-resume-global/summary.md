# 16 — Firmware Re Resume Global

**Date:** 2026-11-19  
**Sub-project:** firmware  
**UUID:** 0a379de3-ca2e-47e4-9df0-aadc11a605f0

## Goal

Resume and complete the comprehensive global analysis of the NUX Mighty Space V3.0.4 firmware using REA decompilation. A previous attempt hit the usage limit.

IMPORTANT: REA's Ghidra backend FAILS inside the Cursor sandbox. You MUST use required_permissions: ["all"] for all Shell calls that invoke REA or Ghidra.

## REA setup
```bash
export JAVA_HOME=/Users/saket.gaikwad/tools/jdk-21.0.5+11/Contents/Home
export GHIDRA_INSTALL_DIR=/Users/saket.gaikwad/tools/ghidra_12.1.4_PUBLIC
REA=/Users/saket.

## Key Outcomes

Both background decompile batches (the SysEx handlers and the LED/UI helpers) finished successfully. I had already used their output in `firmware/rea-global-analysis.md`, so there is nothing more to do.

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*