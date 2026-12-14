# Local OpenD trading terminal (Greg approves, Hermes never sends)

Location depends on the host: Windows `D:\hermes\terminal\`; Linux `~/hermes/terminal/` (installed from the `hermes_moomoo` repo's `terminal/` folder; `.venv` there is a symlink to `~/moomoo-opend/.venv`, which has `moomoo-api`). On Linux use `./broker.sh [sim|real]` (SIM default; it checks the SDK imports and that OpenD answers on 127.0.0.1:11111 before starting) and `.venv/bin/python propose.py ...`; read the Windows-style paths and `.bat`/`Scripts\python.exe` commands below as their Linux equivalents.

Files in the terminal folder: `broker.py` (the terminal Greg runs), `propose.py` (how Hermes stages a ticket), `inbox\` (staged tickets, `done\` for sent/rejected), `audit.log`. Own venv `.venv` (moomoo-api); always launch with the venv python, because the system python lacks the package (ModuleNotFoundError: moomoo). It talks to OpenD on 127.0.0.1:11111.

```
cd D:\hermes\terminal
.venv\Scripts\python.exe broker.py          # SIMULATE (default)
.venv\Scripts\python.exe broker.py --real   # REAL account
```

`broker.bat` in the same folder launches it with the venv python (REAL by default, `broker.bat sim` for SIM) and keeps the window open on errors; point Greg to it rather than the long command.

Run it from `D:\hermes\terminal` (or with full paths); from any other folder PowerShell reports the `.venv` module cannot be loaded.

Commands: `q`, `wl [group]`, `acc`, `pos`, `orders`, `exp`, `chain`, `vix LEVEL`, `buy SYM QTY LIMIT [stop=] [gtc=1]`, `sell SYM QTY LIMIT [gtc=1]`, `cancel [ID|N|all]` (lists working orders; `all` lists them and asks one y/N, then cancels each and logs it), `inbox`, `approve [ID|N]`, `reject [ID|N]`.

## When Greg says "trade" / "place it" / "try a trade"

Greg set this workflow: Hermes stages, Greg approves in the terminal, the terminal sends.

1. Check the setup is valid first (trigger hit, guards pass, market open or order type fits). If nothing qualifies, say so; offer a SIM rehearsal only as a terminal test, labelled not a recommendation.
2. Stage with `.venv\Scripts\python.exe propose.py sell NVDA 10 137 [gtc=1] --note "why"`. It only writes a JSON file; it never contacts Moomoo. Report the ticket id and the exact `approve` lines.
3. Never run `buy`, `sell`, `approve` or `cancel` yourself, in SIM or REAL, and never call `place_order`/`modify_order` from a script, even when Greg says "try send a real one": a direct SDK call skips the approval card and its guards (a rejected probe still counts as an attempted real order). If you need the error text, ask him to paste the lines above `Ticket NOT sent`, or stage a ticket. The `yes` keystroke is Greg's.
4. Tickets expire after 60 min (re-stage, do not edit); a ticket stays in the inbox if the send fails, and leaves only when sent or rejected. Staged tickets are DAY orders unless `gtc=1`; say the order dies at the close if the limit is far from the market, and offer GTC. When Greg omits quantity or time-in-force, stage a sensible default (same size as the last discussed trim; GTC if the limit is >3% from the market) and state both assumptions in the reply so he can have it re-staged.
5a. Staging a far-from-market GTC sell: warn that it can fill unattended on a spike, and that stops on the remaining shares are separate.
3a. Option closes stage the same way with the OCC-style code, e.g. `propose.py sell US.GOOGL270115C355000 2 0.27 --note "..."`. Quote it first with `get_option_quotes(option_codes=[...])` (one call, parameter is `option_codes`); set the limit at or just under mid, state bid/ask, proceeds and realized loss, and warn when the spread is wide (illiquid, may fill slowly). Stage one ticket per contract line.
3b. "Cancel all" is ambiguous: ask whether he means discard staged tickets or cancel live broker orders. For live orders stage `propose.py cancel all`, and warn that if closing tickets are approved and resting, a later cancel-all will pull them too; sequence the cancel first or skip it. No MCP tool lists open orders, so say you cannot see whether any exist (`can_sell_qty` == `qty` hints none tie up shares).
4a. A "cancel it in N minutes if not done" request can only withdraw the staged ticket (move its file from `inbox\` to `inbox\done\` on a timer); Hermes cannot cancel a placed broker order. Check `audit.log`/`inbox\done\` before arming a timer, because Greg often approves within seconds, which makes the timer a no-op; if the order is already live, say so and point to `cancel` in the terminal or the Moomoo app.
5. After he says "done", verify read-only: `audit.log` (a `SENT` line means it went), `inbox\done\`, and MCP `get_positions`. Do not assume; ask him to paste the terminal output when the audit log has no SENT line.

## Unlocking real trading

Two OpenD flavours, two unlock paths. GUI OpenD disables `unlock_trade()` from scripts ("Please use the Unlock button in the top-right corner of the OpenD page"): Greg clicks Unlock in its window. Command-line OpenD (headless Linux) has no Unlock button or unlock command; `broker.py` instead calls `ctx.unlock_trade(pwd)` itself, once per trade context (US and SG are separate), with the password from a `getpass` prompt that Greg types in his own terminal, held only in a local variable, never stored or logged. Symptom of a missing unlock: `Trade is not unlocked. Please unlock trade first.` Never accept a password or passcode in chat, and never script `unlock_trade` yourself.

## Guards built in (keep when editing)

SIM by default; staged approval is a `y`/`N` prompt under a ticket card (Enter = no); direct `buy`/`sell` in REAL needs `CONFIRM <SYM> <SIDE> <QTY>`; buys require `stop=` (stocks) and risk <= 2% of assets (options: premium), which is a backstop only: size stock plans to stock-trade's 1% rule, spread plans to the spread skill's 2%; sells limited to held quantity (no naked shorts); limit orders only. Greg removed the broker's VIX buy gate (all modes), so the broker no longer enforces VIX > 30; apply the playbook's no-new-bulls-above-30 rule in analysis yourself and state the VIX. A buy-to-close of a short option does pass (treated as a buy; risk = premium), but it still cannot open a credit spread (short leg blocked); add a defined-risk combo path before promising that.

## Approval UX (keep when editing)

- A background watcher polls `inbox\` every 2 s and prints a beep plus `NEW TICKET` banner; Enter on an empty line opens the review. It alerts only; it must never auto-open a send prompt, because a stray keypress could answer it.
- `emptyline` is overridden: cmd.Cmd's default repeats the last command, which could re-run a `sell`.
- Stdin is flushed (msvcrt on Windows, `termios.tcflush` on Linux — keep both branches; a bare msvcrt import silently skips the flush on Linux) before the `y/N` prompt so earlier keystrokes cannot approve a ticket unread.
- The card shows side colour, limit vs last price (+ warning when >3% from market), value, position before/after, realized P/L (sells) or stop risk (buys), and DAY/GTC.
- A failed or declined approval leaves the ticket in the inbox (retry `approve`, or `reject`); it moves to `done\` only when sent or rejected.

- `approve` takes several tickets (`approve 1 2 3` or full IDs): numbers resolve against the list as typed, one card and one `y` per ticket, 6 s pause between sends (the broker's 5 s rate guard refuses faster). `_pick` also tolerates `approve 3` typed at the "Which ticket (number)?" prompt. Tell Greg plainly: at that prompt type just the number, or type `approve <full ID>` at the main prompt.
- Before every approval confirm the prompt reads `[SIM]` or `[REAL]`; SIM take-profit/test tickets approved under `[REAL]` would open real positions.

## Verifying after Greg says "done"

- `audit.log` records only what this terminal sent or cancelled; a cancel made in the Moomoo app is not logged. Read `orders` through `broker.py --real` (piped `orders`/`exit`, read-only) for the true status: `WAITING_SUBMIT` while the market is closed, `CANCELLED_ALL` after a cancel.
- Order sent on a weekend: status stays `WAITING_SUBMIT` until the next open; it cannot fill before then.

## Gotchas

- VIX cannot come from OpenD (indices unsupported), hence the manual `vix` command.
- The SIMULATE account is a separate paper account with different assets and positions from the real one. Never read it as Greg's portfolio; use MCP `get_positions` / `get_account_summary` for the real account.
- `onecmd` wraps every command in try/except so a bad command cannot kill the session; an unhandled KeyError leaves the OpenD contexts open and the shell hanging.
- When Greg asks Hermes to run `cancel`/`cancel all` itself with no approval, decline: cancelling is an order action Hermes never performs. Offer a faster command in broker.py that keeps his single y/N (that is how `cancel all` was added) and tell him to run it himself.
- A running terminal keeps the old code (symptom: a new argument like `cancel all` is treated as an order ID and errors "order ID does not exist"): after editing `broker.py`, tell Greg to `exit` and relaunch.
- **SG orders:** see `linux-cli-opend.md` (SG sells/cancels only, board lots of 100, no SG quotes via the API).
- **Stale SIM tickets are dangerous:** a ticket does not record its environment, so a SIM test ticket left in `inbox/` could be approved under `./broker.sh real`. Check `audit.log`/`inbox/` and reject leftover test tickets before Greg switches to REAL.
- `SecurityFirm` is set to FUTUSG (Moomoo SG); change `FIRM` at the top if `--real` cannot find the account. `pos` in REAL matching MCP `get_positions` confirms the right account.
- `get_market_snapshot` column names: `highest52weeks_price` / `lowest52weeks_price`.
