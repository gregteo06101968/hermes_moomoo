# Syncing trading skills to Greg's GitHub repo

Repo: gregteo06101968/hermes_moomoo, cloned at D:\hermes\hermes_moomoo. Live skills sit under `%LOCALAPPDATA%\hermes\skills\trading\<skill>` but the repo keeps each skill as a TOP-LEVEL folder (`<skill>/SKILL.md`, `<skill>/references/`), plus `terminal/` for the broker scripts.

## Check
- Use `C:/Program Files/Git/cmd/git.exe` (gh's bundled git is access-denied).
- `git fetch` then `git status -sb` for ahead/behind; `git log HEAD..origin/main --stat` to see what's incoming.
- Compare installed skills vs repo folders: a skill present locally but missing in the repo is not backed up.

## Commit
1. Fix the skill in place with skill_manage first (the installed copy is the source of truth).
2. `git pull --ff-only` before copying, so the commit sits on the remote tip.
3. `cp -r <installed skill dir> .` into the repo root, `git add <skill>`, commit with a one-line message.
4. Push only after Greg says yes; report the resulting hash and that status is level with origin.

When the installed skill changes later, re-copy over the repo folder; don't hand-edit both.

## Pitfalls
- **Diff before copying, in both directions.** `diff -r <installed> <repo-folder>` per skill and compare the frontmatter `version:`. The repo copy can be NEWER than the installed one (e.g. regime tables present only in the repo); copying installed over it silently regresses the skill. Copy only skills where the installed side is the newer one, and list the skipped stale ones for Greg.
- **Scripts are not skills.** Do not overwrite `terminal/` files from the live folder without diffing: the local `broker.bat` has a less safe default (REAL) than the repo version (SIM). Never push the weaker one. `broker.py` is edited from more than one place (this Windows session and a Linux/CLI session push to the same repo), so neither copy is automatically the newer one. `git fetch`, `git log HEAD..origin/main --stat`, and diff the repo `terminal/broker.py` against `D:\hermes\terminal\broker.py` BEFORE editing. Merge by taking the repo copy as the base (it carries the other session's features), porting your guard changes onto it (preserve CRLF line endings), `py_compile` and unit-test it, back up the live file, then copy the merged file into `D:\hermes\terminal`. `git pull --ff-only` only when the working tree is clean. Commit and push the merged file only on Greg's yes, then confirm level with origin.
- **The repo is PUBLIC.** Before `git add`, redact personal identifiers in copied text (Telegram chat ID -> `<chat_id>`), then grep the staged diff (`git diff --cached`) for chat IDs, emails, tokens, passwords and account balances. Positions and balances never belong in a skill.
- Commit with an inline identity if none is configured: `git -c user.name=... -c user.email=... commit -m ...`. Push only on Greg's yes, then `git fetch` and confirm `status -sb` shows no ahead/behind and report the hash.
