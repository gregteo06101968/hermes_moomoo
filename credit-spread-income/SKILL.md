---
name: credit-spread-income
description: Find, size and manage vertical credit spreads (bull put / bear call) on US stocks and ETFs using live Moomoo data. Use when Greg wants to sell premium, collect income, open a put credit spread or call credit spread, or review open spreads.
version: 1.1.0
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
| DTE at entry | 25–50 (sweet spot 30–45) |
| Short strike delta | 0.15–0.30 (absolute) |
| Width | $5 for stocks under $300; $10 for higher-priced stocks/SPY/QQQ |
| Min credit | ≥ 25% of width (e.g. $1.25 on a $5 spread) |
| Min open interest (short leg) | 100 |
| Max bid/ask per leg | $0.20 |
| Max loss per spread position | 2% of account |
| Max total spread risk | 10% of account |
| Take profit | Buy back at 50% of credit received |
| Time exit | Close or roll at 21 DTE |
| Stop | Close if the spread costs 2× the credit, or the short strike is breached and the thesis is gone |
| VIX ≥ 30 | No new bullish positions (see Market regime). Closing, trimming and hedging are always allowed |

## Market regime (check first)

Call `get_market_regime()` before anything else. The regime decides the **direction**.

| Regime | Credit spreads |
|---|---|
| bull | BULL_PUT preferred, short strike under the 50-day or 60-day support. Full size. |
| neutral | Either side, at the range edges, or an iron condor (`range-income`). Size × 0.75. |
| correction | **BEAR_CALL preferred**, short strike above the 50-day or 20-day resistance. BULL_PUT only on leaders above their 200-day, at half size. |
| bear | **BEAR_CALL only.** No bull puts. |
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
   - **Earnings:** web search the next earnings date. **If it falls before the expiry, skip that expiry,** or warn loudly if Greg insists.
   - **For BEAR_CALL:** web search the next ex-dividend date. If it falls before expiry and the short call could be ITM, flag early assignment risk.
2. **Scan.** Call `scan_credit_spreads([symbol], direction, width=..., ...)` with the rules above. Results are ranked by return on risk.
3. **Pick 1–3 candidates.** Return on risk and POP trade off against each other, so don't just take #1. Prefer:
   - `credit_pct_of_width` ≥ 25–33%
   - `cushion_pct` that clears recent volatility. As a rough check, the short strike should be at least 1 expected move away. Expected move ≈ spot × IV/100 × √(DTE/365).
   - short strike beyond obvious support (bull put) or resistance (bear call)
   - small gap between `natural_credit` and `mid_credit` (liquid)
4. **Size.** Spreads = floor((account × 2%) ÷ `max_loss`). Check total open spread risk with `get_positions` and keep it within 10% of the account.
5. **Present** using the output format below.

## Procedure: review open spreads

1. `get_positions()`. Pair the short and long legs that share an underlying, expiry and type. Call `get_option_quotes` on both legs.
2. Current cost to close = short.ask − long.bid (natural) or short.mid − long.mid. Profit % = (credit − cost to close) ÷ credit.
3. Flag actions:
   - **Profit ≥ 50%:** close it. Leftover premium isn't worth the gamma risk.
   - **DTE ≤ 21:** close, or roll out 30–45 days for a **net credit only**. Show the roll's net credit using `scan_credit_spreads` on a later DTE window at the same or a further-OTM short strike.
   - **Cost to close ≥ 2× credit:** stop out. Show the dollar loss.
   - **Short strike breached (ITM):** flag assignment risk, especially near expiry or before an ex-dividend date for calls. Recommend closing or rolling. Never let a short leg expire ITM.
   - **Earnings now before expiry:** if it wasn't known at entry, recommend closing before the report.

## Output format

```
SYMBOL $spot | trend: above/below 50d & 200d | regime <regime> | VIX xx | earnings: <date> | ex-div: <date>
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
