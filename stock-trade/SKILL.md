---
name: stock-trade
description: Plan, size and manage ordinary US stock/ETF buys and sells using live Moomoo data — entry, stop-loss, targets, position size, and when to sell or trim. Use when Greg asks whether to buy or sell a stock, for an entry or exit plan, position sizing, or a review of his share holdings.
version: 1.1.0
metadata:
  hermes:
    tags: [trading, stocks, equities, position-sizing, moomoo]
    related_skills: [long-call-entry, credit-spread-income, bearish-hedge]
---

# Stock buy / sell

This skill covers plain share trades on US stocks and ETFs. It turns "should I buy X?" or "should I sell X?" into a concrete plan: entry, stop, targets and size, all based on risk.

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Risk per trade | 1% of account (entry − stop) × shares |
| Max single position | 15% of account (25% for broad ETFs like SPY/QQQ) |
| Initial stop | below the nearer of: 2 × ATR(14) under entry, or 60-day support |
| Max stop distance | 12% from entry; if wider, size down or skip |
| Targets | sell 1/3 at +2R, 1/3 at +3R, trail the rest |
| Trailing stop | close below 50-day SMA, or 3 × ATR from the high since entry |
| Don't chase | no new buys with RSI(14) > 75 or > 15% above the 50-day |
| VIX ≥ 30 | No new bullish positions (see Market regime). Closing, trimming and hedging are always allowed |
| Earnings | no new full-size buys within 5 trading days before earnings; half size at most |

R = the risk per share at entry (entry − initial stop).

## Market regime (check first)

Call `get_market_regime()` before anything else. Multiply buy size by `playbook.new_bullish_size`.

| Regime | Buying | Selling / holdings |
|---|---|---|
| bull | Normal rules | Normal |
| neutral | Pullback buys only, no breakouts. Size × 0.75 | Normal |
| correction | Only leaders (above their 200-day, RS > SPY) at support. Size × 0.5 | Tighten trailing stops to the 20-day SMA or 2 × ATR. Trim broken names first. |
| bear | **No new buys** (0.25 size only with an explicit long-term thesis) | Trim to the regime's hedge target. Hand off to `bearish-hedge`. |
| VIX ≥ 30 overlay | No new buys | Sells, trims and hedges allowed |

RS > SPY means the stock's 3-month return (`return_3m_pct`) is above SPY's.

## Hard rules

- **Never quote a price or indicator you did not fetch this session.** Use the tools. If one fails, say so.
- **Recommend only.** You cannot place orders. Greg executes.
- Every buy idea must state **entry, stop, size in shares, $ at risk, and targets.** A buy with no stop is not a plan.
- Never move a stop **down** on a long position. Stops only go up.
- If the setup doesn't qualify, say **"no trade"** or **"wait"** and name the level or condition that would change that.
- Use limit orders in the plan. Warn when the market is closed: pre- and post-market spreads are wider.

## Procedure: buy

1. **Pre-flight**
   - Call `get_market_state([symbol])`.
   - `get_market_regime()`. Apply the Market regime table above. If it says no new trades of this type, stop and point to the right skill.
   - Call `get_quotes([symbol])` for price, bid/ask, P/E, market cap and dividend yield.
   - **Earnings:** search the web for the next date. Apply the earnings rule above.
   - **News check:** run a quick web search for the last 7 days of news. Look for guidance cuts, an offering or dilution, legal issues or an acquisition.
2. **Technicals.** Call `get_technicals(symbol)`. Then classify the setup:
   - **Pullback in an uptrend** (preferred): the trend is "uptrend", price is within 3% of the 20-day or 50-day SMA, and RSI is 40–55. Entry is near the current price or at the moving average.
   - **Breakout**: price closes above `resistance_60d` and `volume_vs_20d_avg` is at least 1.5. Entry is just above the breakout level. A breakout on low volume is a "wait".
   - **Below the 200-day / downtrend**: not a buy unless Greg has a specific thesis, such as deep value or a turnaround. If he does, use half size and a tighter max stop.
   - **Extended** (RSI > 75 or more than 15% above the 50-day): "wait". Give the pullback level to watch, usually the 20-day SMA.
3. **Stop.** Use the higher of `entry − 2 × atr14` and just under `support_60d`, minus about $0.10–0.20 buffer. If the stop is more than 12% away, size down or skip.
4. **Size.**
   - Shares = floor((account × 1%) ÷ (entry − stop)).
   - Cap it so shares × entry ≤ 15% of the account.
   - Get the account size from `get_account_summary` (total_assets), or ask Greg.
   - Check `get_positions` for an existing holding. Adding to a position counts toward the same cap.
5. **Targets.** Target 1 = entry + 2R, target 2 = entry + 3R. Flag any target that sits beyond `high_52w`, or just under nearby resistance, because it may stall there.
6. **Options angle (one line).** If the plan is 100+ shares, mention that a covered call could add income (`credit-spread-income` / `scan_covered_calls`). If Greg wants leverage with defined risk instead, mention `long-call-entry`. Don't push either.

## Procedure: sell / review holdings

1. Call `get_positions()` and filter to stock positions. For each one, call `get_technicals`.
2. Give each holding a verdict:
   - **SELL (stop):** the last close is at or below the stop. If no stop was recorded, use `max(cost − 2 × ATR, 50-day SMA)` as a provisional stop.
   - **SELL / TRIM (thesis or trend broken):** the close is below the 200-day and the 50-day is below the 200-day. Or there's news that breaks the reason for owning it.
   - **TRIM (target or over-weight):** the gain has reached +2R or +3R, or the position is over 15% of the account. Say how many shares to trim.
   - **TRIM / TIGHTEN (overheated):** RSI is above 80, or the price is more than 25% above the 50-day. Raise the trailing stop rather than selling everything.
   - **HOLD:** the trend is intact. Say the stop level to watch.
3. **Earnings ahead:** flag positions reporting within 10 days, with their size and P/L. Greg decides whether to hold through.
4. **Tax and costs (Singapore resident):** there's no capital gains tax in Singapore, so don't let tax drive sell timing. US dividends have 30% withholding. Mention this only when comparing dividend stocks.

## Output format

```
SYMBOL $last | trend | RSI xx | ATR $x.xx (x.x%) | regime <regime> | VIX xx | earnings: <date>
50d $xxx (+x.x%)  200d $xxx (+x.x%)  52w $low–$high (x.x% from high)
Setup: pullback / breakout / extended / downtrend

PLAN: BUY | WAIT | NO TRADE
  entry   $xxx.xx limit   (or: wait for $xxx.xx)
  stop    $xxx.xx  (−x.x%, 1R = $x.xx/share)
  size    N shares = $x,xxx (x.x% of account), risk $xxx (1.0%)
  targets T1 $xxx.xx (+2R, sell 1/3) | T2 $xxx.xx (+3R, sell 1/3) | trail rest below 50d
  why     <one or two lines>
  risks   <earnings / news / resistance>
```

For holdings reviews, use one block per position: verdict, current P/L, stop level, and the action with a share count.

## Don'ts

- Don't average down on a stock below its 200-day unless Greg asks.
- Don't recommend more than 1% risk to "make it back" after a loss.
- Don't give price targets based on analyst ratings or "fair value" claims unless Greg asks. This skill is about risk-based levels.
- Don't treat a quiet pre-market or post-market move as confirmation of a breakout.
