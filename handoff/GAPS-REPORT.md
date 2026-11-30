# GAPS-REPORT — PARTIAL (audit interrupted)

**Status: INCOMPLETE.** The Cursor monthly usage limit stopped the transcript-extraction agents. Only 1 of 27 finished (`handoff/.audit-work/findings/FWS1.md`, which covers one-fifth of chat 11's subagent transcripts). Sections (a), (b) and (c) below are therefore **NOT DONE**. `DECISIONS-LEDGER.md` was deliberately not written, because a ledger built from this little evidence would look complete when it isn't. Per your instruction, the block-chain questions are excluded.

Everything below comes from documents I read in full myself and is quoted from them.

## Scope findings (affect the audit itself)
- **Chat 21 (`b2ef8d11`) kept growing after the snapshot.** It had 112 lines in `~/Guitar-handoff/chats/21-…/raw.jsonl` and has 685 lines live. Nothing after line 112 is in the handoff package.
- **Six later transcripts are not in INDEX.md:**
  - `14394a36` (r24 "NON-NEGOTIABLE" firmware update), `4e0204bf` (Session 13 backup) and `a55f1f51` (pubspec fix) are subagents of chat 21.
  - `10858e37` (git push) and `c0f89eaa` (handoff-file writing) are subagents of the handoff chat `3e55b431`.
  - `82c03f9f` (Nov 29 onboarding test) is a standalone chat.
- **Duplicate transcripts.** Chat 23 (`14c46274`) is also a subagent transcript of the handoff chat. Chats 12–18, 19 and 20 also appear as subagents of chat 11.
- Readable text extracts of every transcript are in `handoff/.audit-work/`, ready for a re-run.

## (d) Factual errors / staleness in existing handoff files (verified)

| # | File | Says | Contradicted by |
|---|---|---|---|
| 1 | `handoff/PROJECT-KNOWLEDGE.md` §Current state | "Firmware: **r21 flashed on the amp**; **r22 built, NOT flashed**" | `FIRMWARE-HANDOFF-V3.md` header (Session 13, 2026-11-29): "r24-acoustic … `89255b04…` — **currently flashed**" |
| 2 | `handoff/PROJECT-KNOWLEDGE.md` | "Flutter app: code exists, **never built**" | V3 Session 13: "s1 BLE codec + transport ✅ Complete — 206 unit tests passing"; "iOS signing ✅ Complete" |
| 3 | `HANDOFF.md` §4 | "r22 built + verified, **ready to flash, not yet flashed**. r21 is on the hardware." | Same as #1 (HANDOFF.md is dated 2026-11-26, before the Sessions 10–13 updates) |
| 4 | `.cursor/skills/space-tones-context/SKILL.md` | "Current state (Session 8 …) Firmware r22 … r21 still on hardware"; NAM CC max bass/mid/treble 24 | V3 header (r24-acoustic flashed); SPACE-PLATFORM-REFERENCE §1.6.6: "**r24+:** all ≤100" |
| 5 | `mighty-tone/app/CLAUDE.md` | "running **SPCNAM01 firmware r9**"; "Flutter SDK is **not installed**"; ranges ≤24 | V3 Session 11: "Flutter SDK: Installed"; SPR r24+ ranges |
| 6 | `mighty-tone/app/STATUS.md` (2026-11-20) | r9, "ready to flash", tests MISSING | V3 Session 13 (206 tests, r24-acoustic flashed) |
| 7 | `SPACE-PLATFORM-REFERENCE.md` header | "Acoustic build (Session 12 — **NOT YET FLASHED**) … sha256 `c5f8fa6a…`" | V3 header: `c5f8fa6a…` "superseded"; `89255b04…` flashed |
| 8 | `handoff/RULES-COMPACT.md`, `PROJECT-KNOWLEDGE.md`, root `CLAUDE.md` | "App NAM CC limits: gain ≤ 96, bass/mid/treble ≤ 24 …" (also in `no-silent-regressions.mdc`) | SPR §1.7 note: on r24+ bass/mid/treble take 0–100 with 50 = flat; a stored 12 decodes to about −10 dB. Treat this as **CONFLICTING**: the rule file and the authoritative spec disagree, and you need to decide which wins. |
| 9 | `handoff/CLAUDE-ONBOARDING-PROMPT.md` Phase 2 | Two steps are both numbered "2." | Formatting only |

## Doc-vs-doc conflicts found while reading (your decision needed)
- **Flashed SHA has no build record.** V3 Session 12 records the acoustic build as `c5f8fa6a…`. Session 13 says the flashed file is `89255b04…` and calls it "confirmed correct file". No session records building `89255b04…`.
- **Hardware state disagrees inside V3.** Session 8 (11-23): "r21 firmware | Flashed". Session 9 (11-24): "r19/r20 | On device".
- **Free RAM.** SPR §6: "About 644 B free". V3 Session 8: "~396 B". SKILL.md: "~360 B free after r22".
- **SDRAM.** SPR §6: "boot test … suggests it is present" (confidence M). V3/SKILL: "**Confirmed**". NORTH-STAR: "~30% chance".
- **DaisySP.** V3 Session 8: "FX A/B engine … **Custom code** … DaisySP not in repo". Same file, "What Remains": "7 DaisySP effects already compiled in V5". NORTH-STAR Layer 2 assumes DaisySP.
- **NAM upload time over BLE.** NORTH-STAR: "~55 seconds over BLE". SPR §0.1: "Expect 5–15 s" (SPR says it wins).
- **Chip.** NORTH-STAR: "NXP RT1062-based designs". FIRMWARE-MOD-RESEARCH: "CONFIRMED … MIMXRT1176".
- **10-band EQ.** V3 Session 13: "baked and active in all 5 electric preset bytes". V3 Sessions 12/13 open items: "REA verify handler `0xe847` first".
- **STDEC-002** (`DECISIONS.md`, 2026-11-24) supersedes "FIRMWARE-HANDOFF-V3 Session 8 Decision 4" ("Phone-side DSP library = UI catalog of compiled effects, NOT downloadable effect files"). It replaces that with downloadable `.graph` descriptor files pushed "via NS op NC + NW … or a future NS graph-upload op". V3 still lists Decision 4 with no supersession note. V3 also defines NC/NW as carrying only `[slot, algo]` and `[slot, p0, p1]`, not graph data.

## Not done (needs a re-run once usage resets)
(a) decisions missing from the handoff files, (b) decisions that exist only in chats, (c) the full list of conflicts and open items from the chats, and the complete `DECISIONS-LEDGER.md`.
