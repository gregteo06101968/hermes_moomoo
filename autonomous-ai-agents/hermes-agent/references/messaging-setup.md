# Wiring a messaging platform (Telegram et al.) end-to-end

Use when asked to "set up Telegram", route cron alerts to a phone, or connect an inbox.

## Telegram: connect
1. Check state first: `hermes gateway status`, `hermes send --list telegram`, and grep the platform lines in `$HERMES_HOME/.env`. Read tools refuse `.env` as a credential store — that is expected, not a bug.
2. Bot token comes from @BotFather (`/newbot`). It is a secret: prefer the interactive `hermes gateway setup` wizard, or append the line to `.env` (chmod 600). Never echo the token back in your reply.
3. A running gateway auto-detects a newly added platform token and connects on its own — watch the log for `✓ telegram connected`. A manual restart is usually NOT needed for the first connect.
4. Inbound auth: an unknown sender is rejected with `Unauthorized user: <id> on telegram`, and the bot DMs that person a pairing code. Authorize with `hermes pairing list` then `hermes pairing approve <platform> <request-id-or-code>`. This is the sanctioned path — do NOT hand-edit allowlists in `.env`.

## Verify delivery
- No-agent send: `hermes send --to telegram "test"` → prints `Sent to telegram home channel (chat_id: <id>)`.
- Cron route: set the job `deliver='telegram'`, then prove it with a throwaway job (`schedule='in 1m'`). Success shows `last_status: ok` and a log line `delivered to telegram:<id> via live adapter`. Delete the throwaway job after.

## Pitfalls
- **Never call the platform's `getUpdates` yourself while the gateway is polling.** It returns `409 Conflict: terminated by other getUpdates request` and steals updates from the gateway, so your own call then sees zero messages. Get chat ids from the gateway log (`Unauthorized user: <id>`) or `hermes pairing list`.
- **You cannot restart/stop the gateway from inside an agent session.** A SIGTERM guard blocks `hermes gateway restart`, `launchctl kickstart` on the gateway unit, and similar. If a restart is genuinely needed, ask the user to run it in a separate shell; otherwise rely on auto-reload on `.env` change.
- **Log and email timestamps are UTC.** Convert to the user's zone (e.g. SGT = UTC+8) before quoting a time back to them.
- A short utility command that sleeps to wait for a config poll gets yielded to the background when the user sends a message — that is normal; check it with `process_manage`, do not assume failure.

## Hosted connectors (Gmail etc.)
- Connect with `manage_connections action='connect' connectors=[{name:'gmail'}]`; it settles once and reports `state: connected`. Do not re-mint after a skip/timeout unless the user asks again.
- Gmail exposes `connectors__gmail__FETCH_EMAILS` with Gmail query operators (`from:`, `subject:`, `after:YYYY/MM/DD`). `after:`/`before:` are whole UTC days. `include_payload`+`verbose` are required for body text.
- Newsletter content (e.g. Simply Wall St) is context/color only — never a price, IV or level source; those come from the live market tools.
