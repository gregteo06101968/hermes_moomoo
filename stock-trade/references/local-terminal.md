# Local OpenD trading terminal (Greg approves, Hermes never sends)

Files in `D:\hermes\terminal\`: `broker.py` (the terminal Greg runs), `propose.py` (how Hermes stages a ticket), `inbox\` (staged tickets, `done\` for sent/rejected), `audit.log`. Own venv `.venv` (moomoo-api); always launch with the venv python, because the system python lacks the package (ModuleNotFoundError: moomoo). It talks to OpenD on 127.0.0.1:11111.

```
cd D:\hermes\terminal
.venv\Scripts\python.exe broker.py          # SIMULATE (default)
.venv\Scripts\python.exe broker.py --real   # REAL account
```

`broker.bat` in the same folder launches it with the venv python and keeps the window open on errors; point Greg to it rather than the long command. The LOCAL copy starts REAL for any argument except `sim` (a bare double-click goes live), while the repo copy defaults to SIM and pre-checks Python and OpenD. When telling Greg how to start the demo, say `broker.bat sim` and have him confirm the prompt reads `[SIM]`; offer to replace the local file with the repo version (back up first).

Run it from `D:\hermes\terminal` (or with full paths); from any other folder PowerShell reports the `.venv` module cannot be loaded.

Commands: `q`, `wl [group]`, `acc`, `pos`, `orders`, `exp`, `chain`, `vix LEVEL`, `buy SYM QTY LIMIT [stop=] [gtc=1]`, `sell SYM QTY LIMIT [gtc=1]`, `cancel [ID|N|all]` (lists working orders; `all` lists them and asks one y/N, then cancels each and logs it), `inbox`, `approve [ID|N]`, `reject [ID|N|all]` (`reject all` discards every staged ticket to `done\<id>.rejected.json` and never touches live orders).

## When Greg says "trade" / "place it" / "try a trade"

Greg set this workflow: Hermes stages, Greg approves in the terminal, the terminal sends.

1. Check the setup is valid first (trigger hit, guards pass, market open or order type fits). If nothing qualifies, say so; offer a SIM rehearsal only as a terminal test, labelled not a recommendation.
2. Stage with `.venv\Scripts\python.exe propose.py sell NVDA 10 137 [gtc=1] --note "why"`. It only writes a JSON file; it never contacts Moomoo. Report the ticket id and the exact `approve` lines.
3. Never run `buy`, `sell`, `approve` or `cancel` yourself, in SIM or REAL. The `yes` keystroke is Greg's.
4. Tickets expire after 60 min (re-stage, do not edit). Check the clock first (`date`): if the market is closed and the open is more than ~45 min away (SGT), do not stage; give the plan with limits and stage when Greg says his terminal is up near the open, with fresh quotes. If he insists on staging early, state the exact expiry time. A ticket stays in the inbox if the send fails, and leaves only when sent or rejected. Staged tickets are DAY orders unless `gtc=1`; say the order dies at the close if the limit is far from the market, and offer GTC. When Greg omits quantity or time-in-force, stage a sensible default (same size as the last discussed trim; GTC if the limit is >3% from the market) and state both assumptions in the reply so he can have it re-staged.
5b. **The terminal has no stop orders.** `propose.py ... stop=P` is only a risk-sizing field on buys; every ticket is sent as a plain NORMAL limit order. A protective-stop sell staged as `sell SYM QTY <limit below market> stop=P` is therefore a marketable limit and exits the whole position at the current price the moment it is approved. Never stage a stop that way. For stock stops give Greg the level and set a Moomoo price alert (`references/alerts-and-reminders.md`); real stop-limit support means a `broker.py` change (`OrderType.STOP_LIMIT` with `aux_price`) shown as a diff and tested in SIM first. If tickets like this were staged by mistake, delete the unapproved inbox files (or move to `inbox\done\<id>.expired.json`) and say so.
5c. **The paper (SIM) account rejects GTC** (`Paper trading does not support GTC orders`); nothing is sent when that happens. In SIM stage DAY tickets only (omit `gtc=1`); GTC is a REAL-account option. Tickets carry no environment tag, so a `gtc=1` ticket approved in a SIM terminal just fails.
5d. **Changing a working order:** `propose.py modify ORDER_ID PRICE [QTY]` stages a price change that Greg approves like any ticket (audit shows `MODIFY`). Get the order_id from `order_list_query` first, and stage a modify when a resting limit sits above the bid on a sell (or below the ask on a buy) and Greg wants a fill; state the dollars given up.
5a. Staging a far-from-market GTC sell: warn that it can fill unattended on a spike, and that stops on the remaining shares are separate.
3a. Option closes stage the same way with the OCC-style code, e.g. `propose.py sell US.GOOGL270115C355000 2 0.27 --note "..."`. Quote it first with `get_option_quotes(option_codes=[...])` (one call, parameter is `option_codes`); set the limit at or just under mid, state bid/ask, proceeds and realized loss, and warn when the spread is wide (illiquid, may fill slowly). Stage one ticket per contract line.
3b. "Cancel all" is ambiguous: ask whether he means discard staged tickets (`reject all`) or cancel live broker orders (`cancel all`). Keep the two commands separate: remapping `cancel all` to discard tickets would leave live orders open while he believes everything is cleared. Offer `reject all` as the shortcut. For live orders stage `propose.py cancel all`, and warn that if closing tickets are approved and resting, a later cancel-all will pull them too; sequence the cancel first or skip it. No MCP tool lists open orders, so say you cannot see whether any exist (`can_sell_qty` == `qty` hints none tie up shares).
4a. A "cancel it in N minutes if not done" request can only withdraw the staged ticket (move its file from `inbox\` to `inbox\done\` on a timer); Hermes cannot cancel a placed broker order. Check `audit.log`/`inbox\done\` before arming a timer, because Greg often approves within seconds, which makes the timer a no-op; if the order is already live, say so and point to `cancel` in the terminal or the Moomoo app.
5. After he says "done", verify read-only: `audit.log` (a `SENT` line means it went), `inbox\done\`, and MCP `get_positions`. Do not assume; ask him to paste the terminal output when the audit log has no SENT line.

## Unlocking real trading

GUI OpenD disables `unlock_trade()` from scripts ("Please use the Unlock button in the top-right corner of the OpenD page"). Greg unlocks inside the OpenD window; the terminal never sees the trade password and no code path should ask for it. Never accept a password or passcode in chat.

Symptom: `approve` prints `UNLOCK FAILED: ... GUI version of OpenD has disabled the unlock interface` and the ticket stays in the inbox (nothing sent). Fix lives in `broker.py` `_unlock`: when `unlock_trade` fails with a message containing "GUI", set `self._gui_unlock = True` and return True, so the Unlock button in OpenD is the real gate (an unlocked-less `place_order` is rejected by OpenD, so nothing goes out). The first approval may still show the hidden password prompt before the failure is detected; Greg presses Enter and it does not reappear that session. Back up first (`broker.py.bak<n>-<tag>`), then tell Greg to relaunch, since the running terminal keeps the old code. If the patch is missing (repo copy re-installed over it), re-apply it. Never edit the unlock path in a way that stores or logs a password.

## Guards built in (keep when editing)

SIM by default; staged approval is a `y`/`N` prompt under a ticket card (Enter = no); direct `buy`/`sell` in REAL needs `CONFIRM <SYM> <SIDE> <QTY>`; buys require `stop=` (stocks) and risk <= 2% of assets (options: premium), which is a backstop only: size stock plans to stock-trade's 1% rule, spread plans to the spread skill's 2%; sells limited to held quantity (no naked shorts) with ONE exception, a fully cash-secured put (`_csp_ok`: US put contract, account cash >= strike x 100 x qty, max loss (strike - credit) x 100 x qty within the 2% cap; blocked sells then print `only a fully cash-secured PUT may be sold to open`); limit orders only. Consequence: it still cannot open a credit spread (short call or put leg beyond the exception) and a buy to close a short is a BUY, so it passes through the premium-risk cap; add a defined-risk combo path before promising a spread. In REAL a small account fails the CSP cash and cap checks by design.

**The terminal's VIX gate was removed at Greg's request** (in both the repo and local copies; the `vix` command is now a no-op, and older copies may carry a `VIX_GATE` flag set False). That only removes the terminal interlock: the VIX > 30 rule still binds what you recommend, so fetch VIX yourself before any bullish ticket and say if the level is a stale close.

When editing `broker.py`: `git fetch` the repo first, because another session (the Linux/CLI setup) also edits it and the two copies drift. Take the newer one as the base, port the other side's changes onto it, then install the result into `D:\hermes\terminal` (see `skill-repo-sync.md`). Copy it to `broker.py.bak-<n>-<date>` first, `py_compile` it with the venv python, and unit-test any guard function offline: extract its source, `exec` it with a fake `self` whose `accinfo_query` returns a one-row DataFrame, and assert allowed/blocked cases (SIM CSP allowed, small REAL account blocked, call and SG ticker blocked); no OpenD needed. Show Greg the diff and get his explicit OK before relaxing any guard. Tell him to relaunch; the running terminal keeps the old code. The merged repo version also supports SG sells and cancels (SG buys are blocked); that path has not been exercised from here, so confirm on a small ticket before promising an SG trim.

## Approval UX (keep when editing)

- A background watcher polls `inbox\` every 2 s and prints a beep plus `NEW TICKET` banner; Enter on an empty line opens the review. It alerts only; it must never auto-open a send prompt, because a stray keypress could answer it.
- `emptyline` is overridden: cmd.Cmd's default repeats the last command, which could re-run a `sell`.
- Stdin is flushed (msvcrt) before the `y/N` prompt so earlier keystrokes cannot approve a ticket unread.
- The card shows side colour, limit vs last price (+ warning when >3% from market), value, position before/after, realized P/L (sells) or stop risk (buys), and DAY/GTC.
- A `BLOCKED` result leaves the ticket in the inbox and, when the cause was the terminal's code (e.g. an old CSP guard), the fix is to relaunch the patched terminal and approve the SAME ticket: do not re-stage. Re-staging leaves the old one in the inbox, both show in the list, and approving both sells twice. If a re-stage is unavoidable, tell Greg to `reject` the old ID (or `reject all`) BEFORE approving the new one, and name the single ID to approve.
- A failed or declined approval leaves the ticket in the inbox (retry `approve`, or `reject`); it moves to `done\` only when sent or rejected.
- `approve` takes one ticket: an ID or a list number, no `all`. Typing `approve` bare lists them and prompts "Which ticket (number)?", so the answer there is a number, not another command. List numbers shift after each send; give Greg the IDs. When staging a spread close as two tickets, name the approval order (buy back the short leg first, then sell the long leg) and say the pair must go together.

## Verifying after Greg says "done"

- `audit.log` records only what this terminal sent or cancelled; a cancel made in the Moomoo app is not logged. Read `orders` through `broker.py --real` (piped `orders`/`exit`, read-only) for the true status: `WAITING_SUBMIT` while the market is closed, `CANCELLED_ALL` after a cancel.
- Order sent on a weekend: status stays `WAITING_SUBMIT` until the next open; it cannot fill before then.

## Gotchas

- VIX cannot come from OpenD (indices unsupported), hence the manual `vix` command.
- The SIMULATE account is a separate paper account with different assets and positions from the real one. Never read it as Greg's portfolio; use MCP `get_positions` / `get_account_summary` for the real account.
- **Reading the paper account ("check my papertrade"):** MCP `get_positions` is real-only. Run from `D:/hermes/terminal` with `.venv/Scripts/python.exe`: `OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host='127.0.0.1', port=11111, security_firm=SecurityFirm.FUTUSG)`, then `accinfo_query(trd_env=TrdEnv.SIMULATE, currency=Currency.USD)`, `position_list_query(trd_env=TrdEnv.SIMULATE)`, `order_list_query(trd_env=TrdEnv.SIMULATE)`; close the context. Read-only. Pair long/short option legs into spreads when summarising, flag any single stock over 25% of paper assets, and label every figure paper. Quote live option bid/ask with `get_option_quotes` before proposing cleanup; let worthless spreads expire instead of paying spread to close them.
- **Stale tickets:** `inbox\` is shared by SIM and REAL and tickets carry no environment tag, so an old ticket can be approved in the wrong terminal. Before staging, list `inbox\`; move expired or abandoned tickets to `inbox\done\<id>.expired.json` (never `.sent`, which means a real send). Clearing it is a file move Hermes may do; approving or rejecting stays Greg's.
- `onecmd` wraps every command in try/except so a bad command cannot kill the session; an unhandled KeyError leaves the OpenD contexts open and the shell hanging.
- When Greg asks Hermes to run `cancel`/`cancel all` itself with no approval, decline: cancelling is an order action Hermes never performs. Offer a faster command in broker.py that keeps his single y/N (that is how `cancel all` was added) and tell him to run it himself.
- A running terminal keeps the old code (symptom: a new argument like `cancel all` is treated as an order ID and errors "order ID does not exist"): after editing `broker.py`, tell Greg to `exit` and relaunch.
- `SecurityFirm` is set to FUTUSG (Moomoo SG); change `FIRM` at the top if `--real` cannot find the account. `pos` in REAL matching MCP `get_positions` confirms the right account.
- `get_market_snapshot` column names: `highest52weeks_price` / `lowest52weeks_price`.
