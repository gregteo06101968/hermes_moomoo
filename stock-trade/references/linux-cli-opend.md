# Command-line OpenD on headless Linux, and SG orders

Install steps: `opend-install-linux.md`. Broker workflow and guards: `local-terminal.md`. This file holds what is specific to the headless/command-line setup and to Singapore (SG.*) holdings.

## Running command-line OpenD (headless host, no display)

- The GUI AppImage cannot run without a display (and needs libfuse2). Use `./OpenD` from `moomoo_OpenD_<ver>_Ubuntu18.04/moomoo_OpenD_<ver>_Ubuntu18.04/`; Greg starts it in his own terminal (or tmux) and types the login there.
- Login prompts need Greg. SDK calls before login finish fail with `SMS verification code required` and retry in a loop: stop probing and wait. Verification commands typed at the OpenD prompt: `req_phone_verify_code`, then `input_phone_verify_code -code=123456` (an unprefixed code gives "Unknown command"). `help` lists commands; `exit` quits OpenD and drops every client (open orders stay at the broker).
- Restart cost: new login (possibly SMS), and trade unlock is lost. `./OpenD -login_account=ID -login_by_remember=1` reuses a remembered session. Never put `login_pwd` in `OpenD.xml` or take passwords in chat.
- Start script: `~/hermes/start_opend.sh [start|status|stop]` runs OpenD inside a `screen` session named `opend` (tmux is not installed), reads the saved login account from `~/hermes/opend.env` (`OPEND_ACCOUNT=<email or id>`, mode 600, no password) and adds `-login_by_remember=1`. Greg answers the "remember password Y/N" prompt himself; the remembered login only applies when started with the account argument. Re-attach with `screen -r opend`; detach with Ctrl-A then D (Ctrl-C or `exit` stops OpenD). If OpenD silently disappears, `start_opend.sh status` first, then ask whether he typed `exit`.
- Readiness check (read-only): `OpenQuoteContext.get_global_state()` must show `qot_logined` and `trd_logined` true and `program_status_type` READY; then `get_acc_list()` lists the REAL and SIMULATE accounts.
- Unlock: see "Unlocking real trading" in `local-terminal.md` (done inside `broker.py` with getpass).

## SG (SGX) holdings

- Reads: positions/account for all markets come back through either market-filtered trade context; account currency is HKD, so quote SGD names in SGD.
- Quotes: SG quote rights are not available through the API (`No permission to get quotes for SG.*`, also for history). Use position `nominal_price` for the current price and web price-history pages for trend; say the source.
- Orders: `broker.py` routes SG codes through an SG-filtered trade context. SG sells and cancels work; SG buys are blocked (no quotes for risk sizing). There is no SG paper account (SIMULATE supports US only), so the first SG send is real.
- SGX board lot is 100: Moomoo rejects other quantities (`Board lot size for this product is 100 shares`). Stage multiples of 100 and say so when Greg gives an odd lot.
- `us()` must preserve `SG.` prefixes; an old broker process turns `SG.Z74` into `US.SG.Z74` and reports `sell > held`. Restart the broker after editing `broker.py`.
- Dividends are not exposed by the API and positions' P/L excludes them. Look up declared dividends (ex-date, pay date, rate) from SGX announcements by web search, multiply by shares held on the ex-date, and tell Greg to confirm the credit in the app's transaction history.
- Singtel is SG.Z74 (not Z77).

## Paper trading ("check papertrade" / "check SIM")

- When Greg says "check papertrade" or "check SIM", run `~/hermes/terminal/.venv/bin/python ~/hermes/terminal/sim_check.py` (read-only: SIM account, positions, orders) and report it in SGT.
- To test sending: confirm `inbox/` has no stale tickets, stage a SIM ticket with `propose.py`, Greg approves in `./broker.sh` (no `real`; prompt must read `[SIM]`). SIM needs no trade password. SG has no paper market, so `_all_orders()` queries only the US context in SIM.
- A ticket approved while the broker runs `real` goes to the live account, so reject leftover SIM tickets.
- SIM take-profit pattern: paper cannot send multi-leg orders, so close each leg as its own ticket; buy-to-close shorts that captured ~90% of the premium with the limit at the ask (mid-price limits rested unfilled), and send options tickets after the 22:30 SGT open since options do not trade pre-market. Leftover far-OTM shorts worth ~0 with a 0.00 bid: let them expire. When Greg asks for the "best decision" right after a SIM check, he means the paper account; ask or state which account if unclear.
- Greg removed broker.py's VIX buy gate (all modes). The per-trade risk cap and sell<=held rule remain. VIX still matters for the playbook (no new bulls above 30): say so in analysis instead of relying on the broker.
