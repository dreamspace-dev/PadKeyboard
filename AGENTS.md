# PadKeyboard - agent rules
- Read docs/PRD.md, DESIGN.md and CATATAN.md before changing anything. DESIGN.md is the source of truth for UI.
- Stack: Python, CustomTkinter UI, vgamepad (ViGEmBus), keyboard, scrcpy/adb in vendor/. Logic lives in core/, views in ui/.
- UI: use tokens from theme.py only (no hardcoded colors or sizes). All user-facing text goes through i18n.py (English default, Indonesian optional, live switching without restart). No emoji, gradients, glow, or uniform card stacks. Animation rules are in DESIGN.md.
- Config: user config lives in %APPDATA%\PadKeyboard and is versioned (config_version) with migrations and tests. Tests must NEVER touch the real %APPDATA%; use temp directories.
- Do not modify the old scripts and .bat files outside the PadKeyboard folder.
- Run all tests (tests\*.py) under PowerShell WITHOUT 2>&1. Report raw output and exit codes.
- If something cannot run (sandbox, permissions), say so. Never claim to have run something you did not.
- Ask before downloading or installing anything other than the pip packages the project already uses. Ask before installing Inno Setup.
- Never hardcode the app version; read it from app_info.py.
- No personal data (usernames, paths, IP addresses) in committed files.
- At the end of each task, stop and report. Wait for confirmation before the next stage.

## Handoff
- HANDOFF.md is the living status document for the next agent (written in Indonesian). At the START of every task, add a short "In progress" entry (date and goal). At the END, update it: what changed (with commit hash), test results (counts and exit codes), what is still unverified, open issues, and next steps. Keep it concise; do not paste raw logs.
- Mark every claim as [TERBUKTI] (observed by actually running it) or [BELUM DIUJI]. Never mark something verified that was not run.
- Keep HANDOFF.md consistent with the code and the git log; it is git-ignored (internal), so never rely on commits to preserve it.
- Before ending a task, state in the final report that HANDOFF.md was updated.
