---
name: long-call-entry
description: Find, size and manage long-dated call options (90+ DTE) on US stocks using live Moomoo data. Use when Greg asks for a call to buy, a LEAP or long-dated call idea, a bullish options entry, or a review of an open long call.
version: 1.3.0
metadata:
  hermes:
    tags: [trading, options, long-call, leaps, moomoo]
    related_skills: [credit-spread-income, stock-trade, bearish-hedge]
---

# Long-dated call entry & management

Greg's main bullish trade is buying calls **more than 90 days out**. These are partly stock replacement and partly directional bets. This skill turns a ticker idea into a specific contract with a size and an exit plan. It also manages open positions.

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Underlyings | Index ETFs by default (SPY, QQQ, XLF, XLK). Single stocks only when Greg names one; say it has more gap risk |
| DTE at entry | 90–400 (prefer 120–365) |
| Delta | 0.55–0.80 (0.70+ = stock replacement, 0.55–0.65 = more leverage) |
| Max bid/ask spread | 5% of mid |
| Min open interest | 50 |
| Max premium per position | 3% of account |
| Max total allocation | 50% of account across all open option positions (long-call premium + spread max loss), per Greg's change from the crash video. Per-position cap stays 3% |
| Take profit | +60% on premium, or close half at +50% |
| Stop / review | −40% on premium, or thesis broken |
| Time exit | Close or roll out when DTE < 60 |
| VIX ≥ 30 | No new bullish positions (see Market regime). Closing, trimming and hedging are always allowed |

## Small-account / cheap-underlying notes (from Options With Davis LEAPS video, unverified backtests)

- A 3% premium cap is ~$330 on Greg's ~$11k account. High-priced underlyings (SPY/QQQ 70Δ LEAP ~ $5k+) fail it. If 1 contract exceeds the cap, use a lower-priced index ETF (XLF, XLK), a bull call debit spread (`scan_debit_spreads(..., "BULL_CALL")`), or say "no trade". Never raise the cap to fit.
- 180 DTE is the practical minimum for a LEAP and costs far less than 800+ DTE at the same delta. Prefer 180–365.
- Delta below 0.70 is mostly extrinsic: in a sideways market it decays to zero. Treat 0.70 as the practical floor for stock replacement.
- Roll at DTE < 60 to the same delta. Each roll pays the bid/ask spread, so don't roll earlier or more often than needed.
- Keep cash in reserve to re-buy after a loss. A losing year forces a fresh premium outlay. The 50% total allocation cap stays.
- LEAPS magnify drawdown. The video's own backtests showed 40–53% drawdowns and a ~100% premium loss in 2022. XLF LEAPS lagged buy-and-hold (+28% on used capital vs +135%). The −40% stop stays in force. Never hold through a loss as the video does.
- Optional: wait for support or a technical entry before buying.

## Market regime (check first)

Call `get_market_regime()` before anything else and state the regime. It no longer multiplies the size from the rules table (the VIX ≥ 30 overlay still applies).

| Regime | Long calls |
|---|---|
| bull | Normal. Full rules apply. |
| neutral | Normal. Full rules apply (Greg's change: no regime size cut). |
| correction | Normal. Full rules apply. Regime is reported but no longer gates delta or size (Greg's change, per the crash video: keep trading through crashes). Prefer a call debit spread (`scan_debit_spreads(..., "BULL_CALL")`) when IV/HV > 1.2. |
| bear | Normal rules apply, no regime block. Still review open calls: close or roll any with delta < 0.50 or DTE < 60. `bearish-hedge` is available for hedges. |
| VIX ≥ 30 overlay | No new long calls in any regime. |

## Hard rules

- **Never quote a price, IV, delta or theta you did not fetch this session.** If a tool fails, say so. Do not estimate.
- **Recommend only.** You cannot place orders. Greg executes.
- Every recommendation must state: **max loss (= premium paid), breakeven price, breakeven move %, and the exit plan.**
- If no contract passes the filters, say **"no trade"** and why. Do not loosen filters unless Greg asks.

## Procedure: new entry

1. **Pre-flight**
   - `get_market_state([symbol])`. Note whether the market is open. Off-hours quotes are stale and bid/ask may be wide.
   - `get_market_regime()`. Apply the Market regime table above. If it says no new trades of this type, stop and point to the right skill.
   - `get_quotes([symbol])` for the spot price, day change and 52-week range.
   - **Volatility and events:** call `get_option_context([symbol])`.
     - **IV rank < 30 ("cheap"):** a good time to buy options.
     - **IV rank 30–50:** normal.
     - **IV rank ≥ 50 ("rich"):** you're overpaying for time value. Use 0.75+ delta, or a call debit spread (`scan_debit_spreads(..., "BULL_CALL")`).
     - **Earnings within 14 days:** IV is pumped. `earnings_history.avg_iv_crush_pct` shows how much it usually falls after the report (often −30% to −50%). Wait until after the report, or use a higher delta. If a scan returns `earnings_checked: false`, the earnings lookup failed: check the date by web search before recommending anything.
2. **Trend check.** Call `get_technicals(symbol)` and report `trend`, `pct_vs_sma50`, `pct_vs_sma200` and RSI. Don't compute averages yourself. A long call against a falling 200-day needs Greg's explicit thesis.
3. **Scan.** Call `scan_long_calls([symbol], ...)` with the rules above.
   - Ranked by `annual_time_cost_pct`, which is the yearly cost of the extrinsic value as a % of the stock. This compares expiries fairly.
   - Also read `volatility.iv_hv_ratio` (with IV rank from step 1):
     - **< 1.0:** options are cheap relative to recent movement. Good time to buy.
     - **1.0–1.3:** normal.
     - **> 1.3:** expensive. Prefer higher delta (less extrinsic), or a call debit spread (buy one call, sell a higher strike, same expiry) to offset IV.
4. **Pick 1–3 candidates.** Prefer:
   - lowest `annual_time_cost_pct` at the delta Greg wants
   - `spread_pct` ≤ 3% where possible
   - an expiry at least 60 days beyond any known catalyst, such as earnings or a product event
5. **Size.** Contracts = floor((account × 3%) ÷ `cost_per_contract`). If account access is on, `get_account_summary` gives total assets. Otherwise ask Greg. If even 1 contract exceeds the cap, say so and offer a lower-delta strike or a debit spread.
6. **Present** using the output format below.

## Procedure: review open long calls

Start with `review_option_positions()`. It flags long calls at the profit target, the stop, under 60 DTE or deep ITM. Use `scan_long_calls` with the same delta to price a roll out.

1. `get_positions()`, then filter option legs that are long calls. Call `get_option_quotes` on them for live delta and theta.
2. For each position, report: P/L %, DTE, current delta, theta per day in $ (theta × 100 × qty), breakeven versus spot.
3. Flag actions:
   - **P/L ≥ take-profit:** suggest closing, or selling half.
   - **P/L ≤ stop:** suggest closing unless Greg restates the thesis.
   - **DTE < 60:** suggest rolling. Show the cost of selling this contract and buying the same delta 6–12 months further out, using `scan_long_calls` with a matching delta range.
   - **Delta > 0.90:** mostly intrinsic now. Suggest rolling up to a higher strike to take cash off the table.
   - **Earnings before expiry and DTE < 90:** flag the IV crush risk.

## Output format

```
SYMBOL $spot | trend: above/below 50d & 200d | IV rank xx (<label>) | IV/HV x.xx | regime <regime> | VIX xx | earnings: <date>

#1 BUY <code>  (<expiry>, <DTE>d, $<strike>C)
   ask $x.xx  (spread x.x%)  delta 0.xx  theta $x.xx/day
   cost/contract $xxxx   size: N contracts = $xxxx (x.x% of account)
   breakeven $xxx.xx at expiry (+x.x%)   extrinsic xx% of premium
   time cost x.x%/yr   leverage x.x
   exit: TP $x.xx (+60%) | stop $x.xx (−40%) | time exit by <date at 60 DTE>
#2 ...

Verdict: <one line: which one and why, or "no trade" + reason>
```

## Don'ts

- Don't buy calls under 90 DTE under this skill. That's a different trade.
- Don't recommend deep OTM lottery calls (delta < 0.35) unless asked.
- Don't average down on a losing long call without Greg asking.
- Don't present `pop` or probability numbers for long calls. Delta is not the probability of profit for a bought option.
