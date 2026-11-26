# CLAUDE.md — Guitar workspace

Start with **`HANDOFF.md`** (project map, status, MCP + env setup). Then `.cursor/skills/space-tones-context/SKILL.md`.

## Hard rules

1. **No guessing about firmware.** Every claim about NUX/SPCNAM01 internals must cite a source below or REA output. If it isn't documented, say "we need to check the RE" and use the REA MCP server. Never "I think"/"probably".
2. **Doc precedence:** `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md` (always wins) → `mighty-tone/firmware/v5/src/target/link/*.cpp` (wins for V5 behaviour) → `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md` → `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md` → direct REA output.
3. **North Star:** check firmware decisions against `mighty-tone/docs/NORTH-STAR-VISION.md`; flag conflicts before implementing.
4. **Never send** CC 29, 30, 83, 90/91/92, or `0x75 30 slot` (save on V5 = NS op2). Never flash unverified binaries.
5. Firmware sub-tasks must read SPACE-PLATFORM-REFERENCE, FIRMWARE-HANDOFF-V3 and FIRMWARE-MOD-RESEARCH first; use the strongest model for them.
6. App work: read `mighty-tone/app/CLAUDE.md` first. Never print/request secrets (GitHub token, Gemini key). Don't commit/push unless asked.
