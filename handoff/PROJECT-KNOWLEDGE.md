# Space Tones — Project Knowledge (master)

## Summary
Space Tones is a controller ecosystem for the NUX Mighty Space amp (SPCNAM01): a web PWA (live) and a Flutter app (unbuilt) that talk BLE/USB MIDI to the amp, plus custom "V5" firmware built on reverse-engineered (REA/Ghidra) knowledge of the stock NUX binary — NAM captures, preset bank, extra DSP. Side tracks: composition tools (Neither Shore MIDI/ABC, music21) and a GarageBand automation bridge. Repo: `github.com/saketgaikwad-max/Mighty-Tone-Generator`.

## Directory map
- `mighty-tone/` — main product: web PWA (`src/`, npm), `app/` Flutter app, `firmware/` (V5 source, build/verify/emulate scripts, REA snapshots), `docs/` specs
- `composition/` — composition work; root `ns_*.py`, `export_neither_shore_*.py`, `*.mid` = Neither Shore songs
- `tools/` — shared utilities (firmware link builder etc.)
- `fixtures/` — test fixtures (QR/preset bytes)
- `handoff/` — this backup: startup files + `chats/` (23 summarized threads + `INDEX.md`)
- `HANDOFF.md` — full project map, MCP + env setup
- `CLAUDE.md` — hard rules (auto-loaded only in Claude Code)

## Current state
- Firmware: **r21 flashed on the amp**; **r22 built, NOT flashed** (must pass `fw_check` + audio verification first).
- Flutter app: code exists, **never built** (Flutter not installed on old Mac).
- Web app: **live**.
- Verification rule: a flash with the right version string but no audio = FAILED. After DFU: NAM model CRC ≠ 0, listen mode = 0, ready = 1, then strum and hear sound.

## Hard rules
- **No guessing firmware.** Every NUX/SPCNAM01 claim cites a doc or REA output. Otherwise say "we need to check the RE". Never "I think/probably".
- **Doc precedence:** SPACE-PLATFORM-REFERENCE → `firmware/v5/src/target/link/*.cpp` → FIRMWARE-HANDOFF-V3 → FIRMWARE-MOD-RESEARCH → direct REA output.
- **North Star:** check firmware decisions against NORTH-STAR-VISION; flag conflicts before implementing.
- **Never send** CC 29, 30, 83, 90, 91, 92, SysEx `F0 43 58 40`, or `0x75 30 slot` (save on V5 = NS op2 only).
- **Never flash unverified binaries.** CPU ticks < 150 (NP page 8); preset bank byte-identical unless intended.
- **Never print/request secrets** (GitHub token, Gemini key). Don't commit/push unless asked.
- App NAM CC limits: gain ≤ 96, bass/mid/treble ≤ 24, mix ≤ 100, out ≤ 96.

## Chat INDEX tags
`firmware` · `flutter-app` · `web-app` · `composition` · `garageband` (also `research`, `misc`).

## Key docs (`mighty-tone/docs/`)
- `SPACE-PLATFORM-REFERENCE.md` — authoritative platform spec; always wins
- `FIRMWARE-HANDOFF-V3.md` — firmware session history, binary composition, NUX vs ours
- `FIRMWARE-MOD-RESEARCH.md` — chip, hook system, REA findings
- `NORTH-STAR-VISION.md` — product direction; firmware decisions checked against it
- `ARCHITECTURE.md` — app/system architecture
- `DECISIONS.md` — decision log
- `STATUS.md` — status tracker
- `DSP-EFFECTS-LIBRARY-SPEC.md` — DSP catalog spec
- `TONE3000-API.md` — NAM capture source API
- `../app/CLAUDE.md` — Flutter app rules (read before app work)
- `../firmware/v5/VERIFICATION-V5.md` — flash verification procedure
- `.cursor/skills/space-tones-context/SKILL.md` — quick-start + never-do list
- `handoff/chats/INDEX.md` — index of past threads; each has `summary.md`
