# Decision-audit extraction instructions (shared by all extraction agents)

Project: /Users/saket.gaikwad/Guitar — "Space Tones": a modded NUX Mighty Space guitar amp (custom firmware SPCNAM01 "V5" with NAM neural amp captures), a Flutter control app (`mighty-tone/app`), an earlier web app, plus side work (song composition, GarageBand automation, Cursor/Claude workflow, backups).

The project handoff lost decisions because per-chat summaries only looked at the first user message and the last assistant turn. Your job is to extract, from YOUR assigned files only, EVERY:
decision, directive, rule, constraint, rejected option, reversal/supersession, and "discussed but left open" item.

## The no-invention rule (absolute)
- Record only what is EXPLICITLY in the text. Never infer, generalise, or "fill in" a decision.
- Every row needs an EXACT quote copied verbatim from the file (trim with "…" if long; max ~40 words). If you cannot quote it, do not record it.
- Pure facts/RE findings (e.g. "address 0x2000F0 holds X") are NOT decisions unless the text turns them into a rule/constraint ("never write X", "we will use X").
- Assistant proposals are NOT user decisions. Use the Basis column honestly (see below).

## Input format
Files are text extracts of Cursor chat transcripts. Each turn is marked `[L<n> USER]`, `[L<n> ASSISTANT]`, `[L<n> ASSISTANT TOOL <name>]` (tool calls such as Task prompts to subagents, AskQuestion, CreatePlan, Write/StrReplace of .md files), `[L<n> tool <name>: …]` (one-line stubs), `[L<n> ASSISTANT FINAL_SUMMARY]`. `L<n>` is the line number in the original JSONL — use it in your Source column, e.g. `chat-11 L432`.
- Tool RESULTS are not in the transcripts. AskQuestion ANSWERS are not recorded; the user's choice is only visible if the assistant's next turn explicitly acknowledges it (e.g. "Good. **AI MVL-20 it is.**"). In that case Basis = `USER-ANSWER(ack)` and quote the acknowledgement, plus name the question id.
- `<timestamp>` lines give dates — include the date for each user directive where available.
- Read EVERY user and assistant turn in your assigned range. Read the files in chunks (Read tool with offset/limit) until you reach the end — do not stop early, do not sample. User turns matter most; but assistant turns that state "we decided / going forward / rule / never / always / locked / rejected / superseded / open question / TBD / pending your call" also matter.

## Output — write ONE markdown file at the path given in your task
Start with a header listing: files covered, line ranges covered, anything you could NOT read (and why). Then a single table:

| LID | Sub-project | Type | Decision (one line) | Status | Basis | Source | Date | Exact quote |
|---|---|---|---|---|---|---|---|---|

- LID: your agent prefix + number (e.g. `C11a-001`).
- Sub-project: one of `firmware` / `flutter-app` / `web-app` / `composition` / `garageband` / `workflow` (workflow = AI-agent process, rules for agents, backups, tooling, handoff, Cursor/Claude config).
- Type: DECISION / DIRECTIVE / RULE / CONSTRAINT / REJECTED / REVERSAL / OPEN.
- Status: `DECIDED`, `SUPERSEDED-by-<LID or source>`, `OPEN`, or `CONFLICTING` (when two statements in your files disagree and neither is explicitly withdrawn — quote both, in two rows that reference each other).
- Basis: `USER-STATED` (user said it), `USER-APPROVED` (assistant proposed, user explicitly agreed — quote the agreement), `USER-ANSWER(ack)`, `ASSISTANT-ONLY` (assistant stated/implemented it; no explicit user approval found), `SUBAGENT-PROMPT` (directive in a Task prompt the parent agent wrote), `DOC` (for doc extraction).
- When something later in your files reverses an earlier item, mark the earlier one `SUPERSEDED-by-<new LID>` and the new one Type REVERSAL referencing the old LID.
- Record any formal IDs you see verbatim (e.g. `STDEC-002`, `D-07`, `ADR-…`, firmware build tags like `r24`), in the Decision column.
- Escape `|` inside cells as `\|`. Keep quotes on one line.

After the table add three short sections:
1. `## Open items` — bullet list of LIDs that are OPEN and what is needed to close them.
2. `## Cross-file references` — anything that refers to decisions made in OTHER chats/docs (e.g. "as decided earlier", "per STDEC-002") with the quote, so the coordinator can link them.
3. `## Doc writes` — any time the chat wrote/edited a .md doc to record a decision (path + LID), and any decision that you saw was NOT written to a doc in your files (best-effort; say "unknown" if unsure).

Do not modify any project files. Do not commit. Do not spawn subagents. Write only your findings file. Your final reply to the coordinator: the findings file path, row counts per Status, the 5 most important decisions/reversals/open items you found (one line each with LID), and anything you could not read.
