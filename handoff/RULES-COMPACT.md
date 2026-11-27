# Firmware rules (paste at start of firmware chats)

## Doc precedence (higher wins)
1. `mighty-tone/docs/SPACE-PLATFORM-REFERENCE.md`
2. `mighty-tone/firmware/v5/src/target/link/*.cpp` (V5 behaviour)
3. `mighty-tone/docs/FIRMWARE-HANDOFF-V3.md`
4. `mighty-tone/docs/FIRMWARE-MOD-RESEARCH.md`
5. Direct REA (Ghidra) output

## Forbidden
- Never send CC 29, 30, 83, 90, 91, 92, or SysEx `F0 43 58 40`.
- Never send `0x75 30 slot`; save on V5 = NS op2 only.
- Never flash an unverified binary. After DFU: NAM CRC ≠ 0, listen mode = 0, ready = 1, then audible strum. Version string alone ≠ success.
- Never print/request secrets.

## REA lookups
If a claim about NUX/SPCNAM01 internals isn't in the docs above, say **"we need to check the RE"** — no "I think/probably".
- Claude Code: use the `rea` MCP server (load `mighty-tone/firmware/rea-spcnam01-stock-CORRECT.mcp.snapshot`).
- Claude Pro: cannot run REA. Mark the question as an open RE item for the user to run in Claude Code; do not answer from memory.

## North Star
Check every firmware decision against `mighty-tone/docs/NORTH-STAR-VISION.md`. Flag conflicts explicitly before implementing.
