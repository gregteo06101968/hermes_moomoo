# broker.py terminal gotchas (learned in use)

- Tickets expire 60 min after staging (TICKET_TTL). Stage near the US open (22:30 SGT winter) with Greg's terminal already up; tickets staged hours earlier lapse. Check `date` before staging.
- Approve one ticket at a time: `approve <ID>` (IDs are stable; list numbers renumber). There is no `approve all`; typing `approve` at the "Which ticket" prompt fails.
- The terminal's VIX gate is removed (Greg's request); no `vix` command is needed before buys or closing buys. The VIX > 30 no-new-bullish rule still applies to your recommendations: fetch VIX yourself and say if it is a stale close.
- Restart `broker.bat sim` after any `broker.py` change; a stale session produces the old BLOCKED message even though the file is fixed.
- Spread closes: buy back the short leg first so a failed fill never leaves a naked short.
- The terminal blocks any sell > held qty ("No naked shorts") except a fully cash-secured US put (cash >= strike x 100 x qty, max loss within the 2% cap). Short calls and spreads' short legs stay blocked. Changing any guard needs Greg's explicit OK, a diff shown first, and a backup.
- Staging a duplicate of an unsent ticket creates two identical IDs; approving both doubles the order. Reject the old one first, or just fix the cause and approve the original.
- SIM (`broker.bat sim`) is a separate account from the real one; get_positions/get_account_summary via MCP show REAL only. Read SIM through the SDK venv with `trd_env=TrdEnv.SIMULATE`, `SecurityFirm.FUTUSG`.
- Reading SIM state (positions, orders, order ids): write the script INSIDE `D:/hermes/terminal` (e.g. `simread.py`), run with `.venv/Scripts/python.exe simread.py`, delete it afterwards. A script under `$TMPDIR` fails ("can't open file D:\tmp\...") because native Python does not resolve the MSYS temp path. `order_list_query(trd_env=TrdEnv.SIMULATE)` gives order_id/status for cancel tickets; `accinfo_query` on SIM returns `unrealized_pl`/`realized_pl` as N/A (and has returned total_assets as N/A at times), so compute P/L from `position_list_query` (`pl_val`, `pl_ratio`) and sum cash + market_val if total_assets is missing; say so.
- Orders approved through the terminal are DAY orders: an unfilled limit lapses at the close, so don't call them GTC. Offer a re-stage rather than assuming it rests.
- Verify an approved ticket from `audit.log` (SENT/CANCEL lines with environment) and inbox/done/<id>.sent.json, then re-read orders through the SDK. A staged cancel needs the exact order_id; when two orders are identical, cancel the later one and keep the earlier.
- Stage near the open only when Greg's terminal is up; if he asks to stage hours early, do it but state the 60-minute expiry time in SGT and that he must approve before it.
- inbox/ is shared by SIM and REAL and tickets are untagged; move stale ones to inbox/done/<id>.expired.json.
- Local D:/hermes/terminal/broker.bat defaults to REAL for any arg other than `sim`; the repo version defaults to SIM. Never overwrite the repo copy with the local one.
