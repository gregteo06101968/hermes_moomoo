---
name: watchlist-scan
description: Use when reviewing the watchlist. Regime, tiers, playbook.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [trading, watchlist, market-regime, moomoo, analysis]
    related_skills: [long-call-entry, credit-spread-income]
---

# Watchlist scan & playbook

Greg's watchlist is his Moomoo 'US' group, 53 names excluding ETFs/indices (the weekly-trend 1w% column and tiering apply to all). This skill covers the periodic review: assess the market regime, pull live data for every name, rank setups into tiers, and output a plain-text playbook. Run this before deciding which trade skill to invoke.

## Step 1 — Market regime

Call `get_market_regime` first (it exists as a deferred moomoo tool, empty arguments; use `tool_search` if not listed). It returns SPY/QQQ/IWM trend, RSI, regime label and a playbook (bias, new_bullish_size, favour/avoid) but `vix` is null, so still web-search VIX and apply the VIX rules below. If a session's tool list lacks it, fall back to this manual step. Quotes carry `update_time`: if it is the prior session's close (weekend/pre-open), label the header "as of <date> close".

1. **VIX:** web search `VIX CBOE current level <month year>`. Do NOT use `get_quotes` for VIX — `"VIX"`, `"US.VIX"`, `"US..VIX"` and `".VIX"` return zeros or error out, even though `.VIX` sits in Greg's Moomoo group (OpenD answers "US stock indices are not supported"). Record the level and direction (rising/falling intraday). If the web result is only a prior close, say so and offer Greg the chance to confirm the number from his app.
2. **Index quotes:** `get_quotes` for `["SPY", "QQQ"]` — price, change%, 52-week range.
3. **Regime label:**
   - VIX < 18 AND SPY within 5% of 52w high: BULL
   - VIX 18-24 AND SPY within 10% of 52w high: NEUTRAL
   - VIX 24-30 OR SPY 10-20% below 52w high: CORRECTION
   - VIX > 30 OR SPY > 20% below 52w high: BEAR
   - **Borderline:** When SPY and QQQ diverge across a boundary (e.g. SPY -9.8% = NEUTRAL but QQQ -16% = CORRECTION), call it "NEUTRAL (borderline CORRECTION)" and note which direction the tension points. The label is context only; it does not resize trades.
4. If VIX > 30: stop. No new bullish positions. Hedges, trims, bear spreads, closing trades only.

## Step 2 — Batch quotes

Call `get_quotes` once with ALL watchlist symbols. Capture: last_price, change_pct, highest52weeks_price, lowest52weeks_price.

Watchlist = Greg's Moomoo 'US' group (source of truth; he asked for this). Snapshot as of 2026-12-13, 53 stocks: GOOGL, AMZN, NVDA, QBTS, MSFT, AVGO, ANT, META, SPCX, SMCI, INTC, MRVL, NBIS, TSLA, MU, QCOM, ORCL, MSTR, SNDK, AAPL, PLTR, HPE, IREN, OKLO, BE, DELL, MRAM, RDW, NOK, CORZ, RKLB, BMNR, SOFI, WMT, GSK, AMD, TSM, ARM, CRWV, NKE, ISRG, STX, OPEN, FUTU, WM, QUBT, SKHY, NOW, WOLF, CBRS, ASTS, AKAM, BRK.B. Benchmarks/ETFs in the group, excluded from tiering: SPY, QQQ, GLD, IBIT, VOO, .XSP, .VIX. SG group (Z74, D05, O39, U11, P9D, GSD) is separate, SGD. Re-read the group via OpenD (references/opend-watchlist.md) at the start of each scan and fix this line if it drifted. Batch get_quotes in chunks if the call is too large. Validate any newly added ticker with `get_quotes` first: an invalid symbol returns name "Unknown stock." with zero prices.

## Step 3 — Technicals (one symbol per call, issued in parallel)

`get_technicals` accepts a SINGLE `symbol` string, not an array. Never pass a list — it silently fails.

**Call each as its own `mcp__tool_call` invocation with one entry** (multiple entries for local mcp__moomoo__* tools are rejected and nothing executes). Issue all of them in the same turn so they run in parallel. Do not loop via `execute_code`; hermes_tools does not export `tool_call`.

**Newly listed names (< ~200 sessions, e.g. a fresh IPO):** `get_technicals` can error out or return null SMAs. Fall back to `get_price_history` (days=400 returns all available candles), judge structure from the range, support/resistance and volume, label the trend "insufficient history", and say the tier is a judgment call.

Capture for each: close, sma20, sma50, sma200, trend, rsi14, pct_from_52w_high, hv30_pct, return_1m_pct, volume_vs_20d_avg.

## Step 4 — Tier classification

First matching tier wins:

TIER 1 — Active setup (enter or alert now)
- Price > 50d AND price > 200d (confirmed uptrend), OR
- Price > 200d, RSI 40-60, within 3% of 50d reclaim

TIER 2 — Wait for confirmation (2-3 sessions)
- RSI < 40 at or near 52w low (oversold, potential reversal)
- Price just reclaimed 200d on volume (wait for follow-through close)
- Strong catalyst day (5%+) but still below 50d (wait for pullback hold)
- Price 1-2% below 50d, RSI 40-50 (testing reclaim)

TIER 3 — No trade
- Confirmed downtrend (price < 50d < 200d) with no oversold signal, OR
- More than 60% below 52w high with no base, OR
- RSI < 30 and below all SMAs (falling knife)

Note: -50% from high can still be Tier 2 if RSI is turning up from oversold at support.

## Step 5 — Output format

CLI: no markdown renders. Plain text, spaces, blank lines only.

Header:
```
MARKET REGIME: <BULL/NEUTRAL/CORRECTION/BEAR>
VIX ~xx.x  |  SPY $xxx (+x.xx%)  |  QQQ $xxx (+x.xx%)
```

Summary table (all names, sorted Tier 1 first):
```
SYMBOL   Price    1d%    RSI   vs50d   vs200d   From52wH   Trend
META     687.34  +5.85  62.5   +5.0%   +9.6%    -11.9%     UPTREND
...
```

Tiered playbook (skip empty tiers):
```
TIER 1 - ACTIVE SETUPS
  NAME $spot | Trend | RSI | trigger  (3 lines max per name)

TIER 2 - WAIT FOR CONFIRMATION
  NAME $spot | what to watch | alert level

TIER 3 - NO TRADE
  NAME, NAME (one-phrase reason)
```

Footer:
```
Priority actions: 3-5 numbered alerts
Verdict: one-line posture for the week
```

## Bear call overlay (when Greg asks about selling into a downtrend)

The Tier 1-3 system is bullish-biased. When the regime is CORRECTION or BEAR, or Greg explicitly asks about bearish setups, apply this additional filter pass over Tier 3 names to find bear call spread candidates.

**Include (confirmed bear call candidates):**
- Confirmed downtrend (price < 50d < 200d) OR below all 3 SMAs with resistance clearly overhead
- HV30 in the 40-80% range: enough IV to collect meaningful premium, not so high that the short leg is a lottery ticket
- RSI > 30: RSI < 30 at or near a 52w low = bounce knife, skip
- Price NOT within 3% of its 52w low (bounce trap)
- 1d change < +4%: a large positive day suggests potential reversal; don't initiate a bear call into upward momentum

**Exclude (regardless of downtrend):**
- Any name in confirmed UPTREND (price > 50d > 200d) — wrong direction by definition
- Names with HV > 100%: options too expensive to sell safely; premium can implode on a gap
- Names at or making 52w lows: gap-bounce risk erases the spread instantly
- Names up 5%+ on the day on above-average volume: potential trend reversal in progress

**Resistance targeting for the short strike:**
- Use `resistance_20d` as the near-term ceiling; `sma50` or `sma200` as the medium-term ceiling
- Short strike should sit at or just above the nearest resistance level
- When three SMAs are closely clustered (within 3% of each other), treat them as a single overhead wall

Output: append a "BEAR CALL CANDIDATES" section after the standard tiered playbook, showing only names that pass the filter with their resistance levels and HV30.

- **Never fetch VIX with get_quotes** — OpenD does not serve indices. Web search only, then stop: repeated failing quote calls make the moomoo MCP server pause all calls for ~30s. When Greg says VIX is on his watchlist, make at most ONE diagnostic attempt, then ask him to read the level from the app.
- **Cron schedules:** cron expressions are 24-hour (`0 22 * * *` = 10 PM) in the job's timezone, which may differ from the profile's. When Greg gives times ("10pm"), he means his local time (UTC+8): set the schedule AND clear a stray job timezone (`timezone=""`) so it follows local. Then state the resulting local time and the US-market equivalent (22:00 SGT = 09:00 ET winter, pre-open; 23:00 SGT = 10:00 ET). Confirm each job's `deliver` target — `origin` from a CLI chat is only a history note, not a live Telegram message.
- **Reading Greg's Moomoo watchlist:** the MCP tools can't; use OpenD via the Python SDK (`references/opend-watchlist.md`). Diff it against the list above when he asks to sync.
- **News overlay (Simply Wall St digest / any headline source):** read mail with himalaya (`envelope search "from:@simplywall.st date:7d.."`, then `message read <id>`). For each ticker show email-date price vs live price, then decide from the chart first. News never upgrades a tier: a governance/regulatory headline on a downtrend name is a reason to avoid longs, and a move already made since the email means the news is priced in. Scope is the whole watchlist, not just names mentioned. Any scheduled digest (cron, Telegram) must follow stock-trade's short-form message rules (verdict word first, ~8 lines, no markdown, every held name covered, unverified earnings dates omitted), so write those limits into the cron prompt rather than a looser line budget. Newsletter fair-value fields are often blank; say so rather than inventing valuation.
- **"What's my portfolio":** `get_positions` + `get_account_summary` in the same turn (real account); see stock-trade `references/portfolio-review.md`. Positions can mix currencies (SG names are SGD): derive the USD value from account `market_val` minus the USD legs and say it is implied, not fetched. Flag concentration (any holding >25%), zero cash, and near-worthless OTM calls.
- **Moomoo tool argument names (wrong names are rejected, nothing runs):** `get_quotes(symbols=[...])`, `get_technicals(symbol=str)`, `get_option_quotes(option_codes=[...])`, `get_option_context(symbols=[...])` (returns iv_rank, expected_move_30d, earnings history; `next_earnings` can be null, so say the date is unknown and web search it), `scan_credit_spreads(symbols, direction, dte_min, dte_max, width, ...)`.
- **Empty scanner output (count 0, no errors) when the US market is closed** usually means stale/zero-bid chains plus the 25%-of-width and leg-spread filters: report 'no candidates', don't invent one, and offer a re-scan at the open (22:30 SGT) with loosened filters.
- **`mcp__tool_call` takes exactly 1 entry for local (mcp__moomoo__*) tools.** Sending multiple entries is rejected outright — nothing executes. Technicals for N names = N separate tool_call invocations issued in the same turn (one entry each).
- **Weekly trend requests ("last week"):** get_technicals has no 1-week return. Call `get_price_history` (days=12, interval DAY) per symbol, same parallel pattern, and compute Friday close vs prior Friday close. Add a 1w% column to the table. Counts against the Moomoo historical quota.
- **Bearish-ask ranking:** when Greg asks "best to short / sell calls", run the bear call overlay over ALL watchlist names (fetch technicals for any not yet scanned), then check the next earnings date and ex-dividend date by web search for the top 2-3 before naming them. Check `get_account_summary` so contract size is judged against the real account.
- **Price alerts (Moomoo app reminders):** no MCP tool or broker.py command exists; Greg OK'd setting them directly via the OpenD SDK (alerts are not orders, no trade unlock). Run from D:/hermes/terminal with its .venv: `OpenQuoteContext.set_price_reminder(code='US.NVDA', op=SetPriceReminderOp.ADD, reminder_type=PriceReminderType.PRICE_DOWN|PRICE_UP, reminder_freq=PriceReminderFreq.ONCE, value=P, note='...')`, then verify with `get_price_reminder(code=...)`. ONCE fires a single time, so say it needs re-arming. List existing alerts first and touch only what Greg names; leave his enabled ones alone (he kept AMZN >264 as a recovery alert). `op=DEL, key=` worked for NVDA, but a stale disabled alert returned 'Invalid price reminder key' - tell Greg to swipe it away in the app.
- **Earnings/ex-div are not in any moomoo tool:** always web search them; scan_credit_spreads does not check them. For SG names search `<name> interim dividend <year> ex-dividend date`; the SGX corporate-announcement and company IR pages give ex/record/pay dates. If the ex-date has already passed, say selling forfeits nothing and note the dividend should already be credited (net P/L = unrealized + dividend received).
- **SG-listed names (Z74 etc.):** `get_quotes`/`get_technicals` error with "No permission to get quotes for SG..." when OpenD lacks SG quote rights (confirmed via `get_market_snapshot` in the SDK venv). `get_market_state` still works (SGX open/closed). Make ONE attempt, then take the last price from web search (TradingView/Growbeansprout, label it prior close if stamped earlier), ask Greg to read live bid/ask from the app, and do not stage a ticket on a stale price. Fix is enabling SG quote permission in Moomoo/OpenD.
- **Trim-to-cap sizing:** when a holding breaches the 25% concentration cap, size the trim as (position value - 0.25 x total assets) / price, using implied FX for SGD names; show shares, proceeds, realized P/L, and the full-close alternative. Prefer trimming the lowest-risk/most liquid holding to free cash while fixing the cap, but note the highest-volatility name (not the trimmed one) is usually the bigger risk. Use limit orders at/near the bid.
- **Quick asks ("how's the market", "news on X", "SG market and US futures"):** answer from a few calls, not a full scan. Market: regime block (VIX web + SPY/QQQ) plus SPY/QQQ `update_time`; if it is the prior close, say so and say the US session is not open (convert open/close to SGT), and rely on futures from web search. Name news: `get_quotes` + `get_technicals` + one news search + earnings-date search, then state the effect on his position (cost, P/L, exit level). Search snippets are not articles: say "snippets only", and call out a sensational or single-source headline (e.g. an unverified -40% claim) as unverified. Web futures and index levels often conflict between sources; use the figures that agree on direction and magnitude, and name any outlier you discarded. If the broker shows a changed cost basis after a dividend, the P/L already nets the dividend. Keep the event list to what touches Greg's holdings or the whole market (macro prints, Fed, names he owns); he asked to drop a watchlist-only name's earnings (ORCL) as irrelevant, so do not carry single-name catalysts for names he does not hold unless he asks. Options trade 09:30-16:00 ET only (22:30-05:00 SGT in winter; index options to 16:15 ET); quote tools return the prior close until then, so say so and offer a pre-open recheck instead of repeating the same stale numbers.
- **Don't knife-catch deep downtrends without a base.** RSI can stay oversold for weeks in a structural downtrend; Tier 3 until a base forms over multiple sessions.
- **A single catalyst day (+5-8%) does not upgrade a tier alone.** Check MA reclaim; if not reclaimed, Tier 2 (wait for pullback hold).
- **HV > 100% signals expensive options.** Flag when recommending a long call on that name; a debit spread may offset IV cost.
- **Volume confirms direction.** volume_vs_20d_avg < 0.8 on a breakout/reversal is suspect; prefer > 1.2x.
