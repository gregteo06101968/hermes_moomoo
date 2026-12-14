# Price alerts (Moomoo SDK) and follow-up reminders (cron)

Alerts and reminders are notifications, not orders: no trade unlock, no ticket, no approval. Set them directly when Greg asks ("set those alerts"); never volunteer new ones without listing them first.

## Price alerts via the OpenD SDK

The MCP tools and `propose.py`/`broker.py` have no alert feature; use the SDK in the broker venv (`D:\hermes\terminal\.venv\Scripts\python.exe`, script written to $TMPDIR with a native path; `cygpath -m "$TMPDIR"` in bash). `OpenQuoteContext('127.0.0.1', 11111)`.

- Add: `c.set_price_reminder(code='US.NVDA', op=SetPriceReminderOp.ADD, reminder_type=PriceReminderType.PRICE_DOWN|PRICE_UP, reminder_freq=PriceReminderFreq.ONCE, value=123.88, note='why')`. Returns `(RET_OK, key)`.
- List: `c.get_price_reminder(code='US.NVDA')` -> DataFrame (key, reminder_type, reminder_freq, value, enable, note). Read it back after every change; do not trust the return code alone.
- Delete: `op=SetPriceReminderOp.DEL, key=<int key from the list>`. If it answers "Invalid price reminder key", do not loop; tell Greg to remove it in the Moomoo app.
- Before adding, list the symbol's existing reminders. Greg already has some (including disabled ones); leave his untouched unless he says delete, and say what each existing one is when asked (note field is often blank).
- `ONCE` fires one time then goes quiet: say so, and offer to re-arm. Default sessions cover OPEN + US_PRE + US_AFTER.
- Pick levels from the technicals already fetched: stop = the thesis-break level (60d / 52w support), reclaim = 20d or 50d SMA. Give each alert a note naming its purpose. An alert is not a stop order; say it only notifies.
- Don't set alerts for a position that is about to be closed (a staged close ticket); offer candidate re-entry levels instead.

## Follow-up reminders ("remind me next week to close X")

One-shot cron job via `cronjob_manage create`: `schedule` an absolute ISO timestamp in Greg's local time (UTC+8), `deliver: telegram:<chat_id>`, `enabled_toolsets: []`, and a prompt that tells the job to send an exact plain-text message and nothing else (cron sessions have no chat context). Schedule it ~30 min before the US open (21:30 SGT winter, 20:30 SGT summer; verify DST with a date tool) on a weekday. Put the closing detail in the message (contract, last bid/ask, proceeds, and that the ticket may still be staged), and make it valid whether or not Greg has already acted. Use one job per position.
