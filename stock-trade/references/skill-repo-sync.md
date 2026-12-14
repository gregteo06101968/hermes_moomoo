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
