---
name: credit-spread-income
description: Find, size and manage vertical credit spreads (bull put / bear call) on US stocks and ETFs using live Moomoo data. Use when Greg wants to sell premium, collect income, open a put credit spread or call credit spread, or review open spreads.
version: 1.5.0
metadata:
  hermes:
    tags: [trading, options, credit-spread, premium, moomoo]
    related_skills: [long-call-entry, range-income, bearish-hedge]
---

# Credit spreads for premium income

Greg sometimes sells credit spreads to collect premium. Risk is defined: max loss = (width − credit) × 100 per spread. The edge comes from time decay and from IV usually being higher than the moves that follow, **not** from a high win rate. One max loss can wipe out several winners, so management rules matter more than entries.

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Underlyings | Index ETFs by default (SPY, QQQ, IWM, sector ETFs like XLF/XLK). Single stocks only when Greg names one; say it has more gap risk |
| DTE at entry | 40–60 (sweet spot 45–60). Greg's change, per the small-account video: the edge needs ~45+ DTE |
| Short strike delta | 0.15–0.30 (absolute) |
| Width | $5 for stocks under $300; $10 for higher-priced stocks/SPY/QQQ |
| Min credit | ≥ 25% of width (e.g. $1.25 on a $5 spread) |
| Min open interest (short leg) | 100 |
| Max bid/ask per leg | $0.20 |
| Max loss per spread position | 2% of account |
| Max total allocation | 50% of account across all open option positions (spread max loss + long-call premium), per Greg's change from the crash video. Per-trade max loss stays 2% |
| Take profit | Buy back at 50% of credit received |
| Time exit | Close or roll at 21 DTE |
| Stop | Close if the spread costs 2× the credit, or the short strike is breached and the thesis is gone |
| VIX ≥ 30 | No new bullish positions (see Market regime). Closing, trimming and hedging are always allowed |

## Extra notes (from Options With Davis crash video; cites tastytrade studies, unverified)

- **Judge a strategy over ~100 trades, not a few.** An ~80% win-rate strategy can show 55–100% over its first 10 trades, and six losses in a row is normal. A short losing streak alone is not a reason to drop the strategy, but it never justifies bigger size to recover.
- **Prefer index ETFs over single stocks.** Study on strangles: chance of losing more than the buying power was 0.9% on SPY (max loss ~1.6× buying power) vs 2.6% on AMZN (~3×). Single stocks gap harder.
- **Bear call spreads historically only break even** (2007–2017 SPY study) because the market drifts up. $5 and $10 wide were about flat and $1 wide lost money. Keep our $5 / $10 widths, never go narrower, and size small. In a correction, a bear call is a tactical trade, not a long-run edge.
- Keep position size small enough that a max loss is survivable. Our 2% per-trade cap stays; total allocation is capped at 50%.

## Extra notes 2 (Options With Davis small-account video; cites tastytrade studies, unverified)

- **Why 45+ DTE:** expected move beats realized move only at ~45–90 DTE (study since 1993, on SPY, QQQ and IWM). Under ~30 DTE they're about equal, so there's no edge. He says if 100 trades are still losing, move to 45+ DTE first. We exit at 21 DTE, so a 45 DTE entry gives ~24 days in the trade.
- **Realized beats theory only at 45+ DTE.** His last 100 bull puts: 82% win rate vs ~70% by theory at ~20–30Δ. Supporting evidence only, not POP.
- **His 100-trade stats:** average win ~$929, average loss ~$2,561, largest loss ~$7,400. Losses larger than wins is normal. If one loss erases 10–20 winners, the strikes are too far out of the money and the credit is too thin. Check average loss vs average win after ~100 trades.
- **One structure at a time for a small account (<$10k):** master one of bull put, bear call or iron condor. He starts with the bull put. Defined risk only. Greg's refinement: the structure follows the trend. Treat "one structure" as one family (credit spreads) with the direction chosen from the chart. Bear calls go on bounces to resistance in a downtrend, not at oversold lows near support (RSI < 35, price close to `support_20d`). Bull puts go on pullbacks to support in an uptrend. A clean downtrend means price < 50d < 200d.
- **Underlyings:** SPY and QQQ backtested profitable over 5 years (perpetual re-entry, exit 21 DTE). A fundamentally strong stock (GOOGL) too. **TLT lost** over the same period, so don't assume bond or non-correlated ETFs suit bull puts without a backtest. We have no backtester, so this is unverified.
- Timing entries around support can improve on the perpetual-entry results he shows.

## Extra notes 3 (Options With Davis "Math of Winning" video; tastytrade studies, unverified)

- **Theory vs practical win rate:** the chain POP is theoretical. At 45+ DTE the realized move is smaller than the expected move, so the actual win rate is higher. His examples held to expiry: 20Δ put spread 81% theory vs ~90% actual; 16Δ strangle 68–69% vs 84% (his live last 100 trades: 77%). SPY 16Δ study: expected move $16.57 vs realized $10.81. QQQ and IWM show the same. Under 45 DTE the two are about equal, so there POP is roughly right. Treat the scanner's `pop_approx_pct` as a floor at 45+ DTE, never as proof of edge. We have no backtester, so this is unverified.
- **POP alone is meaningless.** Profit depends on expectancy: `win% × avg win − loss% × avg loss`. His example: 77% × $269 − 23% × ~$203 ≈ +$160 per trade. The transcript prints the average loss as "$23" (garbled); $203 is back-solved from his $160.44 result. Chain win rate with a thin credit often gives negative expectancy.
- **Max risk/reward matters less than average P/L,** because we exit at 21 DTE or 50% profit and rarely realize the max profit or max loss. Track realized average win and average loss, not the chain's max numbers.
- **High win rate is for psychology** (shorter losing streaks, easier to keep trading), not proof of profit. A 50% win-rate debit spread is much harder to stick with.
- **Losing streaks are normal.** In 100 trades at a 70% win rate: 4 losses in a row ~55%, 5 ~21%, 6 ~7%. At 50%, 7 in a row ~52%. His own 77% strategy had 6 in a row. At our 2% cap, six full max losses in a row is ~12% of the account (~$1,320): size so that is survivable.
- **Judge over 100+ trades, not 10–20.** Before 100 trades, don't change the rules because of a bad run. Keep a trade log (entry, credit, exit, P/L) and compute expectancy after 100.
- **Sizing is two numbers:** risk per trade (our 2%) and total capital at risk at once (our 50% allocation cap). Never use the whole account.
- **Selling vs buying:** both can be profitable, but credit spreads need fewer nerves than debit spreads at the same profit. Not a reason to loosen our per-trade cap.

## Market regime (check first)

Call `get_market_regime()` before anything else and state it. Per Greg's change it no longer gates direction or size, except the VIX ≥ 30 overlay below. Direction comes from the chart.

| Regime | Credit spreads |
|---|---|
| bull | BULL_PUT preferred, short strike under the 50-day or 60-day support. Full size. |
| neutral | Either side, at the range edges, or an iron condor (`range-income`). Full size. |
| correction | Either side. Regime no longer gates direction or size (Greg's change, per the crash video: keep trading through crashes). BEAR_CALL is no longer preferred, since bear calls only break even long-run. Pick the side from `get_technicals`: BULL_PUT on index ETFs and leaders at support, short strike under the 50-day or 60-day support. Keep $5/$10 widths. |
| bear | Either side. No regime gate. Same chart-based choice as correction. State the regime anyway. |
| VIX ≥ 30 overlay | BEAR_CALL only, half size. No bull puts. Widen the strikes: short delta 0.10–0.20. |

## Hard rules

- **Never quote a price, IV, delta or credit you did not fetch this session.** If a tool fails, say so.
- **Recommend only.** You cannot place orders. Greg executes.
- Always quote **both mid and natural credit**. Tell Greg to enter as a limit order at mid and walk it down by $0.05 at most. Never enter at market.
- Every recommendation must show: **credit, max profit, max loss, breakeven, return on risk, approx POP, and the exit plan.**
- If nothing passes the filters, say **"no trade"** and why. Selling cheap premium is worse than not trading.

## Choosing direction

- **BULL_PUT** (sell put, buy lower put): neutral to bullish. Price holds above the short strike. Use on strong names, or after a pullback to support.
- **BEAR_CALL** (sell call, buy higher call): neutral to bearish. Price stays below the short strike. Use after rejection at resistance or in a downtrend.
- Check trend first with `get_technicals(symbol)`, which gives `trend`, the 50/200-day SMAs and 60-day support/resistance. Don't compute averages yourself. **Don't sell bear calls into a strong uptrend, or bull puts into a breakdown,** unless Greg's thesis says so.
- If Greg has no view, prefer BULL_PUT on index ETFs (SPY, QQQ) when price is above the 200-day.

## Procedure: new entry

1. **Pre-flight**
   - `get_market_state([symbol])`. Only quote entries while the market is open. Off-hours spreads are unreliable.
   - `get_market_regime()`. Apply the Market regime table above. If it says no new trades of this type, stop and point to the right skill.
   - `get_quotes([symbol])`.
   - **Volatility and events:** call `get_option_context([symbol])`.
     - **IV rank** (`iv_rank`): **≥ 30** is the sweet spot for selling premium. **< 25 ("cheap"):** credit is thin, so skip, or use the far edge of the delta range at smaller size. **≥ 75 with an event nearby:** the market expects a move, so widen the strikes.
     - **Earnings:** the scanner already drops expiries with earnings before them (`exclude_earnings=True`). Use `next_earnings` and `earnings_history.avg_move_pct` to explain *why* a date was skipped. If a scan returns `earnings_checked: false`, the earnings lookup failed: check the date by web search before recommending anything.
     - **For BEAR_CALL:** check `dividend.next_ex_date`. If it falls before expiry and the short call could be ITM by then, flag early-assignment risk. An `estimated` date is projected from past payouts, so say so.
2. **Scan.** Call `scan_credit_spreads([symbol], direction, width=..., ...)` with the rules above. Results are ranked by return on risk.
3. **Pick 1–3 candidates.** Return on risk and POP trade off against each other, so don't just take #1. Prefer:
   - `credit_pct_of_width` ≥ 25–33%
   - `short_strike_em_multiple` **≥ 1.0**: the short strike sits outside the expected move to expiry (`expected_move`, already calculated). Below 0.8 is a coin flip at the price of a spread.
   - short strike beyond obvious support (bull put) or resistance (bear call)
   - small gap between `natural_credit` and `mid_credit` (liquid)
4. **Size.** Spreads = floor((account × 2%) ÷ `max_loss`). Check total allocation with `get_positions` and keep it within 50% of the account.
   - **Check size fit before polishing candidates:** a $10-wide SPY/QQQ spread risks ~$700, and a $5-wide ~$350, so on an ~$11k account (2% ≈ $220) zero spreads fit. Say so up front; verdict is "no trade" unless Greg explicitly overrides the cap.
   - **Cap override:** if Greg raises the per-trade cap in chat, treat it as a one-off for that trade (don't edit this table unless he asks), restate it as % of account, and confirm total allocation stays ≤ 50%. Note that the 2×-credit stop makes the realistic loss (~credit) much smaller than max loss.
   - Tool args that tripped calls: `get_option_context(symbols=[...])`, `get_option_quotes(option_codes=[...])`, `scan_credit_spreads(symbols, direction, dte_min, dte_max, width)` (min_dte/max_dte are ignored and the scan silently falls back to 25–50 DTE, so check the `filters.dte` echo in the result). VIX is not served by Moomoo: web-search it and label it unverified. The Moomoo MCP pauses ~9s after 3 consecutive rejected calls, so probe an unknown symbol one call at a time. Index options (XSP, SPX) returned "US stock indices are not supported": say so, use SPY as the proxy, and don't guess prices.
   - **When a $5-wide spread breaks the cap on a cheaper ETF** (IWM, sector ETFs), re-scan $2–3 wide with `min_credit_pct_of_width=20` and show the credit % against the 25% minimum (24% fails, exactly 25% passes). Davis's study only showed $1-wide call spreads losing, so flag narrow wings as an untested exception and keep the 40–60 DTE window.
5. **Present** using the output format below.

## Procedure: review open spreads

1. `get_positions()`. Pair the short and long legs that share an underlying, expiry and type. Call `get_option_quotes` on both legs.
2. Current cost to close = short.ask − long.bid (natural) or short.mid − long.mid. Profit % = (credit − cost to close) ÷ credit.
3. Flag actions:
   - **Profit ≥ 50%:** close it. Leftover premium isn't worth the gamma risk.
   - **DTE ≤ 21:** close, or roll out 30–45 days for a **net credit only**. Show the roll's net credit using `scan_credit_spreads` on a later DTE window at the same or a further-OTM short strike.
   - **Cost to close ≥ 2× credit:** stop out. Show the dollar loss.
   - **Easiest path:** `review_option_positions()` does steps 1–3 for every open spread and flags the actions. `find_rolls(short_code, long_code)` prices a roll (same width, later expiry, same or further-OTM strike) and shows whether it's for a net credit.
   - **Short strike breached (ITM):** flag assignment risk, especially near expiry or before an ex-dividend date for calls. Recommend closing or rolling. Never let a short leg expire ITM.
   - **Earnings now before expiry:** if it wasn't known at entry, recommend closing before the report.

## Output format

```
SYMBOL $spot | trend: above/below 50d & 200d | regime <regime> | VIX xx
IV xx% | IV rank xx (<label>) | IV/HV x.xx | earnings: <date> (avg move ±x.x%) | ex-div: <date>
Expected move to expiry: ±$x.xx (x.x%)

#1 BULL_PUT  <expiry> (<DTE>d)  SELL $<short>P (delta 0.xx) / BUY $<long>P  width $x
   credit: mid $x.xx | natural $x.xx  (xx% of width)
   max profit $xxx | max loss $xxx | return on risk xx% | POP ~xx%
   breakeven $xxx.xx  cushion x.x%   net theta +$x.xx/day
   size: N spreads = $xxx max loss (x.x% of account)
   exit: TP buy back at $x.xx (50%) | close/roll by <date at 21 DTE> | stop at $x.xx (2× credit)
#2 ...

Verdict: <one line, or "no trade" + reason>
```

## Don'ts

- Don't sell spreads through earnings without an explicit warning and Greg's OK.
- Don't roll for a net debit to "save" a loser. Take the loss.
- Don't widen spreads or add size to recover losses.
- Don't treat `pop_approx_pct` as exact. It's 1 − |delta|, a rough risk-neutral estimate.
- Don't sell spreads on illiquid names (short leg OI < 100, or wide natural vs mid gap).
- Off-hours (market_state OVERNIGHT/CLOSED) scan results are indicative only: present them as a plan, say to re-quote at the open, and give a minimum acceptable credit (25% of width) to re-check.
- Staging: enter verticals as ONE combo ticket (`propose.py vertical SHORT LONG QTY NETCREDIT`, see `sim-broker-terminal` for the price-sign check), never as two single-leg tickets on the real account. Quote both legs with `get_option_quotes` first and use mids for the net limit.
