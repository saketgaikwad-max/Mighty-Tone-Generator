# Startup checklist — new laptop, Claude Pro

## 1. Upload to Claude Project Knowledge
- `handoff/PROJECT-KNOWLEDGE.md` (required)
- `handoff/RULES-COMPACT.md`
- `handoff/chats/INDEX.md`
- Optional (bigger, only if doing deep work often): `mighty-tone/docs/NORTH-STAR-VISION.md`, `mighty-tone/app/CLAUDE.md`

Do NOT upload raw transcripts or the full firmware docs by default.

## 2. Environment setup
- `git clone https://github.com/saketgaikwad-max/Mighty-Tone-Generator.git ~/Guitar`
- **Python 3.13** + `uv`: `python3.13 -m venv ~/.music-tools-venv`, then `pip install music21 numpy unicorn capstone keystone-engine lief`
- **Node v24**: `cd mighty-tone && npm ci && npm run verify`
- **Flutter ≥ 3.16 (Dart ≥ 3.2)** — was NOT installed on the old Mac; first build ever: `cd mighty-tone/app && flutter pub get && flutter analyze && flutter test`
- **arm-none-eabi-gcc** (Arm GNU toolchain / `gcc-arm-embedded`) for firmware builds via `mighty-tone/firmware/v5/build_elf.sh`
- **rclone** (Drive backup at `gdrive:Guitar-handoff/`)
- For REA later: JDK 21, Ghidra 12.1.4, `npm i -g rea-agents`

## 3. MCP servers
REA (Ghidra RE), musicxml-abc, garageband-bridge run only in **Claude Code** (local stdio). **Claude Pro cannot run local tools**, read your disk, or flash/check the amp. On Pro, firmware questions needing RE become "check RE later in Claude Code".

## 4. First message (copy-paste)
```
I'm resuming the Space Tones project (NUX Mighty Space controller + V5 firmware RE + composition tools) from a backup on a new laptop. Confirm you have read PROJECT-KNOWLEDGE.md and RULES-COMPACT.md in project knowledge. As a sanity check, state: (1) the current firmware status (what's on the amp, what's built but unflashed), and (2) the full list of forbidden CCs/commands. Then wait for my next instruction.
```
Expected answer: r21 on amp, r22 built not flashed; CC 29/30/83/90/91/92, `F0 43 58 40`, no `0x75 30 slot` (save = NS op2).

## 5. Per-thread resume pattern
```
I am resuming thread [NN-topic]. Read handoff/chats/NN-topic/summary.md. State the open threads and ask me which to tackle first.
```
On Claude Pro, paste/attach that `summary.md` (it can't read the repo). Add RULES-COMPACT if the thread is `firmware`.

## 6. Upgrade path
1. Install Claude Code; run it in `~/Guitar` (auto-loads `CLAUDE.md`).
2. Register MCP servers (commands in `HANDOFF.md` §5): `rea`, `musicxml-abc`, `garageband-bridge`, `figma`.
3. Verify REA loads the snapshot, then resume firmware work: verify r22 statically, flash only after checks, run `fw_check_usb.py`, strum to confirm audio.
