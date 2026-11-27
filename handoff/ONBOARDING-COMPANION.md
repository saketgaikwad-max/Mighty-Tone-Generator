# Onboarding Companion — what to expect

This is your guide to `CLAUDE-ONBOARDING-PROMPT.md`. Paste that file into Claude (a Claude Pro Project or Claude Code). Claude then walks you through setup one step at a time. Most of the time you only reply `done`.

> **Two steps need your full attention:**
> 1. **Gemini API key (Phase 4).** Never paste it into the chat. Put it only in the app's Profile screen or in your own terminal.
> 2. **rclone Google Drive auth (Phase 4).** A browser window opens. Sign into the Google account that owns the `Guitar-handoff` folder.

---

## Phase 0: Context load
- **Claude:** reads the Project Knowledge files and prints one status line.
- **You:** nothing. Before pasting, make sure `PROJECT-KNOWLEDGE.md`, `RULES-COMPACT.md` and `chats/INDEX.md` are uploaded to the Project.
- **Done when:** you see "amp runs r21 · r22 built, NOT flashed · Flutter app never built".
- **Gotcha:** if the status line is wrong, the knowledge files weren't uploaded.

## Phase 1: Repo access
- **Claude:** gives you a `git clone` command, then asks you to paste the output of `ls ~/Guitar/handoff/`.
- **You:** run both and paste the listing.
- **Done when:** you see `PROJECT-KNOWLEDGE.md`, `RULES-COMPACT.md`, `chats`, and so on.
- **Gotcha:** if the clone asks for credentials, do the GitHub CLI step (Phase 2, step 2) first.

## Phase 2: Core tools
- **Claude:** walks you through nine installs, one at a time: Homebrew, gh, Python 3.13, Node, Flutter, Java 21, the ARM compiler, Ghidra, and rclone.
- **You:** run each command, say `done`, then run the version check Claude gives you.
- **Done when:** every version check prints a version.
- **Gotchas:**
  - Homebrew asks for your Mac password and prints a "Next steps" PATH command. Run it.
  - **ARM compiler:** the cask name may have changed. If `brew install --cask gcc-arm-embedded` fails, try `arm-none-eabi-gcc` via the homebrew-armnone tap, or download the Arm GNU Toolchain from developer.arm.com.
  - Ghidra must be **12.1.4** for the REA snapshots. If brew installs a different version, download 12.1.4 from GitHub releases. Remember where you put it.
  - `flutter doctor` warns about Xcode and Android. That's fine for now.

## Phase 3: Python and app dependencies
- **Claude:** has you create `~/Guitar/.venv`, install the Python packages, then run `flutter pub get` and `npm install`.
- **You:** run five commands.
- **Done when:** all five finish without red errors.
- **Gotcha:** **`keystone-engine` often fails to pip-install on Apple Silicon.** It has to be built manually: `brew install cmake`, then retry `pip install keystone-engine`. If it still fails, build it from source (github.com/keystone-engine/keystone, cmake build, then `pip install` from `bindings/python`). It's only needed by a few firmware patcher scripts, so you can skip it for now.

## Phase 4: API keys and secrets ⚠️
- **Claude:** tells you where to get each secret and where it goes. It never asks for the value.
- **You:**
  - **Gemini:** create a key at aistudio.google.com. Enter it in the web app's Profile screen. For Flutter dev runs, pass `--dart-define=GEMINI_API_KEY=...` in your own terminal.
  - **Drive:** run `rclone config create gdrive drive scope=drive`, finish the browser sign-in, and click Allow.
- **Done when:** `rclone lsd gdrive:Guitar-handoff` lists folders.
- **Gotcha:** the Flutter app has no in-app key field yet. Never commit the key or put it in a file inside the repo.

## Phase 5: MCP servers
- **Claude Code:** gives you `claude mcp add` commands for rea, musicxml-abc, garageband-bridge and figma. You fill in your Ghidra path and the garageband-llm-bridge repo location, then check with `/mcp`.
- **Claude Pro:** tells you MCP isn't available, so firmware RE and GarageBand automation are paused.
- **Gotcha:** the GarageBand bridge needs Accessibility and Screen Recording permission in System Settings → Privacy & Security.

## Phase 6: Rules and skills
- **Claude:** lists the three rule files (firmware-re-truth, agent-model-selection, no-silent-regressions) and the space-tones-context skill.
- **You:** for Cursor or Claude Code, open `~/Guitar` and the rules load automatically. For Claude Pro, confirm `RULES-COMPACT.md` is in Project Knowledge.

## Phase 7: Verification
- **Claude:** answers four quiz questions and asks you to confirm them.
- **Correct answers:** r21 on the amp, r22 built but not flashed, forbidden CCs 29/30/83/90/91/92, Flutter app never built on a device.
- **Gotcha:** if Claude gets any wrong, it re-reads the knowledge file. Don't move on until all four are right.

## Phase 8: Thread resume menu
- **Claude:** shows all 23 past threads and asks which one to resume.
- **You:** pick a number, or say "fresh". On Claude Pro, attach that thread's `summary.md` from `handoff/chats/<folder>/`.
- **Done when:** Claude lists the thread's open items and asks which to tackle first.

---

**Reminder:** never flash r22 until the static checks pass, `fw_check_usb.py` reports CRC ≠ 0, listen mode = 0 and ready = 1, and you've strummed and heard sound.
