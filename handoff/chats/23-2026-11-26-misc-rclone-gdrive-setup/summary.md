# 23 — Misc Rclone Gdrive Setup

**Date:** 2026-11-26  
**Sub-project:** misc  
**UUID:** 14c46274-02e4-42aa-ab62-52e7594193bd

## Goal

On macOS (user saket.gaikwad), install and configure rclone with a Google Drive remote named 'gdrive'. Do NOT upload anything yet.
1. Check `which rclone`; if missing, `brew install rclone` (request full_network permission if needed). If brew unavailable, use the official install script into ~/bin.
2. Create the remote non-interactively: `rclone config create gdrive drive scope=drive` — this opens the user's browser for Google OAuth; the user will approve it. Run it with a long block timeout (e.

## Key Outcomes

The last rclone session also ended (aborted). No new actions needed — everything is captured in the previous summary.

**Current state:**
- ✅ `rclone v1.76.0` installed at `/opt/homebrew/bin/rclone`
- ⏳ Google Drive remote **not yet configured** — OAuth was never completed

**When you're ready**, open a Terminal and run:
```bash
/opt/homebrew/bin/rclone config create gdrive drive scope=drive
```
Sign in via the browser that pops up → click **Allow** → paste the output of `rclone about gdrive:` back here and I'll finish the remaining steps (verify remote, create `gdrive:Guitar-handoff`, report storage).

## Open Threads

*(See raw.jsonl for full conversation; check subsequent chats for follow-ups)*