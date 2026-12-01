# HANDOFF — Guitar workspace (for a fresh Claude)

Written 2026-11-26 from a Cursor session. Purpose: let Claude Code or a claude.ai Project (possibly a different account/machine) pick up with full context. This file **points to** the authoritative docs; it does not duplicate them.

Owner: Saket. Hardware: **NUX Mighty Space NGA-30W** guitar amp (NXP i.MX RT1176, Cortex-M7 @ 1 GHz + M4, 2 MB SRAM, 16 MB SDRAM at `0x80000000`).

---

## 1. Hard rules (follow these, no exceptions)

1. **No guessing about firmware.** Every claim about NUX/SPCNAM01 firmware internals (addresses, structs, SysEx/CC handlers, preset bytes, audio chain) must cite one of the sources below. If it's not there, say "we need to check the RE" and query the REA MCP server. Never write "I think" or "probably" about firmware internals.
2. **Doc precedence** (higher wins):
   1. `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` — authoritative platform spec (CC map §1.6–1.7, N-family SysEx framing §1.6.4, preset layout §2)
   2. `mighty-tone/firmware/v5/src/target/link/*.cpp` — our actual source; wins over docs for V5 behaviour
   3. `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md` — living session log + current state table (top of file)
   4. `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md` — chip details, hooks, REA findings
   5. Direct REA output (Ghidra disassembly/decompile of the NUX binary)
   - Known stale spot: SPACE-PLATFORM-REFERENCE §2.1/§2.4 describes r6 for bytes 33–35/125–127; r9+ moved the NAM marker to `p[125..127]` (see `mighty-tone/app/CLAUDE.md` and `docs/EXECUTION-PLAN.md` §1.8).
3. **North Star check.** Evaluate every firmware decision against `mighty-tone/docs/NORTH-STAR-VISION.md` (one NAM amp core; upgrade everything around it; multiple simultaneous NAM instances are impossible on this hardware). If a change conflicts, flag it explicitly **before** implementing.
4. **Never-send list** (full list in `.cursor/skills/space-tones-context/SKILL.md` §2): CC 29, CC 30, CC 83, CC 90/91/92 (taken), and `0x75 30 slot` for saving on V5 (use NS op2). Out-of-range NAM tone values (CC 23–28) silently reset all six.
5. **Don't brick the amp.** Never flash, or tell the user to flash, an unverified binary. Each release has a SHA-256 and a verification report; keep the revert image path handy.
6. Any agent/sub-task touching firmware must read the three docs in rule 2 (items 1, 3, 4) before analysis or code changes.
7. Secrets: never print or ask for the GitHub token (macOS Keychain) or the user's Gemini key (stored only in the app on-device).

---

## 2. Sub-projects

| Sub-project | Where | What |
|---|---|---|
| **Space Tones** (Flutter app) | `mighty-tone/app/` | BLE MIDI controller for the amp running our SPCNAM01 firmware. Riverpod, go_router (5 tabs), `flutter_reactive_ble` (not flutter_blue_plus — licence), Hive, Boss-style dark theme. Agent guide: `mighty-tone/app/CLAUDE.md`. |
| **Mighty Tone Generator** (web PWA) | `mighty-tone/` root (`src/`, `tests/`, `knowledge/`, Vite) | React+Vite+TS+Konsta PWA, deployed to GitHub Pages. Generates NUX QR patches from prompts, IR prep tool, sessions. Most recent git commits are here. Guide: `mighty-tone/docs/HANDOFF.md`, `docs/STATUS.md`, `docs/DECISIONS.md`. |
| **NUX firmware RE / mod (SPCNAM01 V5)** | `mighty-tone/firmware/` | Custom firmware putting a NAM (A2-Lite) amp model into the Mighty Space, based on Santismo's mighty-nam (Plug Pro). Ghidra/REA snapshots, Unicorn emulators, probes, seeded preset banks, release binaries. |
| **Composition / music tooling** | `composition/`, `tools/`, root `*.py` | music21-based guitar arranging (section1 variations, raga/western/pro), motif/voicing/rhythm libraries, fretboard helper, "Neither Shore" song MIDI/WAV export and render scripts. |
| **GarageBand bridge** | external: `~/garageband-llm-bridge/` (MCP server) + root `GarageBand-*.txt/.md` | Drives GarageBand via macOS UI automation; tab/score → MIDI; imports the composed MIDI. |

---

## 3. Directory map (main items only)

```
Guitar/
├── HANDOFF.md, CLAUDE.md          ← you are here
├── README.md                      (one-liner)
├── composition/                   music21 scripts + .musicxml/.abc/.mid outputs, *_library.md
├── tools/                         fretboard.py, composer_profile.md, hamsadhwani_fretboard.md
├── ns_compose.py, ns_claude.py, render_neither_shore.py, export_neither_shore_*.py, midi_expression.py
├── neither-shore*.mid/.wav, ns2-*/ns3-*.mid   rendered song variants
├── GarageBand-import.txt, GarageBand-ns2-setup.md, GarageBand-variants.txt
├── fixtures/                      NUX QR / preset screenshots
├── .cursor/rules/*.mdc            firmware-re-truth (rule 1–3 above), agent-model-selection
├── .cursor/skills/space-tones-context/SKILL.md   project quick-start + never-do rules (READ IT)
├── .cursor/mcp.json               project MCP servers
└── mighty-tone/
    ├── app/                       Flutter "Space Tones" (CLAUDE.md, STATUS.md, lib/, test/)
    ├── src/ tests/ knowledge/ tools/ public/ design/ mockups/   web PWA
    ├── docs/                      all specs/plans (see §1 precedence; also AI-TONE-GENERATION.md,
    │                              DSP-EFFECTS-LIBRARY-SPEC.md, EXECUTION-PLAN.md, TONE3000-API.md)
    ├── research/                  reference material
    └── firmware/
        ├── NGA30W_SPCNAM01_v5_seeded_r22.bin (+ .sha256)   latest release
        ├── NGA30W_SPCNAM01_v5.bin                          r21 revert image
        ├── rea-*.snapshot, rea-*.md, space-re-*.json/.md   RE outputs
        ├── mighty-nam-space/                               upstream-derived source tree
        └── v5/
            ├── src/target/link/*.cpp    OUR firmware source (authoritative for V5)
            ├── src/tools/build_link_firmware.py, build_elf.sh
            ├── emulate_v5*.py, probe_*.py, verify_r*.py, seed_v5_bank_r*.py
            ├── VERIFICATION-V5.md
            └── out/                     build outputs per revision
```

---

## 4. Current status & open threads

Source of truth: top of `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md` and `.cursor/skills/space-tones-context/SKILL.md`. As of Session 8 (2026-11-23):

- **Firmware:** r22 built + verified, **ready to flash, not yet flashed**. r21 is on the hardware. r22 SHA-256 `e2c2e0182fac1986a897e9ec3b8b43637ee577b7946b145e0aee8af17e662e40`.
- **Plan A DSP overlays** (Tremolo/Phaser/AutoWah in reorderable slots, NS op `NC`/`NW`, SDRAM probe, `reply_transport.cpp` cache trim) — source written in `v5/src/target/link/` but **not compiled into r22**. Next: build, emulate, verify, then flash.
- **Space Tones app (updated 2026-12-01, chat 24):** builds and runs on the user's iPhone via Xcode; `flutter test` **269/269**, `flutter analyze` 0 errors. AMP screen overhauled to the agreed V1/V2 Boss mocks + `docs/DESIGN-SPEC-V1.md` feedback: collapsible top panel (state pill, rename, tuner, PATCH VOL `BossFader`, Save to Amp/Phone, 7 bank tiles with peak bars + MATCH LEVELS), vertical LED OUT/CPU meters (`boss_vertical_meter.dart`), 2×6 chain with green-active/blue-selected borders, long-press-to-arm swipe toggle, DRY bypass-all (Route A), and an effect editor with slider+value-box / picker / toggle controls. Protocol fixes: NAM tone CC wiring (CC23–28, CC27 never sent), `bypassSlot` keeps model bits, reorder sends `setSlotOrder`, r24 0–100 NAM ranges, WAH/SR order guard. **Still not wired to BLE end-to-end** (`setSlotEnabled` is local-only) and not hardware-tested. **Mock naming:** V1 = `mockups/index.html`, V2 = `mockups/index-v3.html` (`index.v1.html` is the older pre-Boss UI). **Pending:** user chose an empty-start chain (Option B), which needs a phone-side "added mask" (answer pending) + block picker; reorder gesture (Arrange mode recommended, deferred); PEQ = hybrid UI + hold-to-edit, firmware Path B (native coefficients at node 4) blocked on 7 RE lookups; interactive PEQ prototype at `mighty-tone/mockups/peq-mockup.html`. **Last chat:** #24 (2026-12-01). **Next sprint:** `s2-device-session` (BLE connect, NP handshake, real amp state sync), block picker (`s6-block-picker-ui`), starting chain (Option B + added mask). Full detail: `handoff/chats/24-2026-12-01-flutter-app-ui-overhaul-dec1/summary.md`. `app/STATUS.md` (2026-11-20) is stale.
- **Next phase:** flash r22 → install app on phone → hardware test ladder.
- **Web PWA:** live on GitHub Pages (repo `saketgaikwad-max/Mighty-Tone-Generator`); latest work: IR prep worker, slot picker + EQ compensation, downloadable processed IR WAV.
- **Composition:** section1 variations exist in multiple styles; Neither Shore v2/v3 MIDI (hearth/pocket/wire) rendered and documented for GarageBand import.
- **Git hygiene:** most of the workspace (Flutter app, composition, configs) is **untracked**. Don't commit/push unless asked.

---

## 5. MCP servers

| Server | Purpose | How it's launched here (adapt paths) |
|---|---|---|
| **rea** (`user-rea` in Cursor) | Ghidra-backed reverse engineering of the NUX binary — mandatory for rule 1 | `rea-agents mcp` (Node global, here `~/.nvm/versions/node/v24.15.0/bin/rea-agents`). Env: `JAVA_HOME` = JDK 21, `GHIDRA_INSTALL_DIR` = Ghidra 12.1.4. Configured in `~/.cursor/mcp.json`. Load snapshots `mighty-tone/firmware/rea-spcnam01-stock-CORRECT(.mcp).snapshot`. |
| **musicxml-abc** | MusicXML ↔ ABC conversion/validation | `uvx --python 3.13 musicxml-abc-mcp` (project `.cursor/mcp.json`) |
| **garageband-bridge** | GarageBand automation, tab/score→MIDI | `~/.music-tools-venv/bin/python ~/garageband-llm-bridge/garageband_mcp.py`. macOS only; needs Accessibility + Screen Recording permission for the terminal/Claude. |
| **figma** | Design ↔ code (Space Tones UI mockups) | Official Figma MCP (Cursor plugin). For Claude Code: `claude mcp add --transport http figma https://mcp.figma.com/mcp`, then authenticate. |

No secrets are stored in the MCP configs. Claude Code setup (project scope writes `.mcp.json`):

```bash
claude mcp add rea -s project -e JAVA_HOME=/path/to/jdk-21 -e GHIDRA_INSTALL_DIR=/path/to/ghidra_12.1.4_PUBLIC -- rea-agents mcp
claude mcp add musicxml-abc -s project -- uvx --python 3.13 musicxml-abc-mcp
claude mcp add garageband-bridge -s project -- ~/.music-tools-venv/bin/python ~/garageband-llm-bridge/garageband_mcp.py
claude mcp add --transport http figma https://mcp.figma.com/mcp
```

claude.ai Projects can't run local stdio MCP servers: upload this file, the SKILL.md, app/CLAUDE.md and the precedence docs as project knowledge, and treat firmware questions that need REA as "must check RE on the Mac".

`.claude/settings.local.json` only allows reading `~/.claude/projects/-Users-saket-gaikwad/memory/**`, `python3 -m http.server 8765`, and `open *` — recreate if wanted.

---

## 6. Environment setup (inferred)

- **Python 3.13 venv** (existing one: `~/.music-tools-venv`):
  ```bash
  python3.13 -m venv ~/.music-tools-venv && source ~/.music-tools-venv/bin/activate
  pip install music21 numpy                    # composition / Neither Shore scripts
  pip install unicorn capstone keystone-engine lief   # firmware emulators/probes/patchers
  pip install -e ~/garageband-llm-bridge       # GarageBand MCP (clone the repo first)
  ```
  `uv`/`uvx` needed for musicxml-abc.
- **Flutter app:** install Flutter SDK (not installed on this Mac as of last check), then `cd mighty-tone/app && flutter pub get && flutter analyze && flutter test`. Android/iOS toolchains for device install.
- **Web PWA:** Node (v24 used); `cd mighty-tone && npm ci && npm run verify` (typecheck+lint+vitest); `npm run dev`; `npm run build`.
- **Firmware toolchain:** `arm-none-eabi-gcc`/`ld` (gcc-arm-embedded; not on PATH currently). Build: `mighty-tone/firmware/v5/build_elf.sh <v5/src> <build-dir>` (calls `tools/build_link_firmware.py` with the feature flags, prints ELF SHA-256), then the `space_image_builder_v5.py` / `seed_v5_bank_r*.py` / `verify_r*.py` / `emulate_v5*.py` flow — see `FIRMWARE-HANDOFF-V3.md` and `firmware/BUILD-STATUS.md` for the exact per-revision sequence.
- **REA:** JDK 21 + Ghidra 12.1.4 + `rea-agents` (npm global).

---

## 7. Cursor-specific items that won't carry over

| Cursor thing | What it did | Claude equivalent |
|---|---|---|
| `.cursor/rules/firmware-re-truth.mdc` (always applied) | No-guessing + precedence + North Star | Restated in `CLAUDE.md` and §1 here (auto-loaded by Claude Code). |
| `.cursor/rules/agent-model-selection.mdc` | Subagents via Cursor `Task`: Opus for firmware/protocol/architecture, Sonnet for UI/docs/catalog data; firmware agents must get the 3 docs | Claude Code `Task`/subagents (or `.claude/agents/*.md`): use the strongest model for firmware, protocol, state, and anything that could brick the amp; a cheaper model for UI tweaks and docs. Always pass the three firmware docs in the prompt. |
| `.cursor/skills/space-tones-context/SKILL.md` | Session quick-start + never-do rules | Read it directly, or copy to `.claude/skills/space-tones-context/SKILL.md`. |
| Cursor agent transcripts (`~/.cursor/projects/.../agent-transcripts/*.jsonl`) | Past chat history; agent IDs cited in FIRMWARE-HANDOFF-V3 (e.g. `446c9db3`) | Not portable. Their conclusions are captured in FIRMWARE-HANDOFF-V3 / SKILL.md. Use Claude Code memory (`~/.claude/projects/.../memory`) going forward. |
| Cursor MCP names (`user-rea`, `project-0-Guitar-*`) | Tool namespaces | Names are whatever you register via `claude mcp add` (§5). |
| Cursor sandbox `required_permissions: all` for Keychain git ops | — | Claude Code: approve the git push command when prompted. |

---

## 8. First steps for a new session

1. Read `.cursor/skills/space-tones-context/SKILL.md`, then the top of `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`.
2. Firmware/protocol work: read the three precedence docs; open REA with the stock snapshot.
3. App work: read `mighty-tone/app/CLAUDE.md` + `STATUS.md`; reconcile with current code.
4. Web PWA work: read `mighty-tone/docs/HANDOFF.md` (small slices, tests over review — user has limited token budget).
5. At session end, update `FIRMWARE-HANDOFF-V3.md` (firmware) or the relevant STATUS file.
