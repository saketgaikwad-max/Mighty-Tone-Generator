# 09 — Misc Lclaude Continue

**Date:** 2026-11-09  
**Sub-project:** misc  
**UUID:** 3a13a2df-5a65-4200-92e5-46378f2b21bd

## Goal

/shell ~/bin/lclaude --continue

## Key Outcomes

There's no native built-in sync between Claude Code and Cursor — they're separate tools with separate session stores. But there are practical patterns to bridge them:

---

## 1. `CLAUDE.md` as shared context (best approach)

Claude Code **automatically reads** `CLAUDE.md` at the project root. Cursor reads it too if you add a rule pointing to it. Make it your persistent "project brain":

- At the end of a Claude Code session, ask it: *"Update CLAUDE.md with what we decided/built today."*
- In Cursor, your workspace rule (which you already have at `~/CLAUDE.md`) means Cursor's AI sees the same context automatically.

You can also put a `CLAUDE.md` at the **repo root** (`/Users/saket.gaikwad/G

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*