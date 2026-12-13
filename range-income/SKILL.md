---
name: range-income
description: Sell iron condors and range-edge credit spreads when the market or a stock is moving sideways, using live Moomoo data. Use when the regime is neutral/choppy, a stock is stuck in a range, IV is high but direction unclear, or Greg asks for an iron condor or a non-directional income trade.
version: 1.0.0
metadata:
  hermes:
    tags: [trading, options, iron-condor, range, premium, moomoo]
    related_skills: [credit-spread-income, bearish-hedge]
---

# Range-bound income (iron condors)

An iron condor is a bull put spread plus a bear call spread on the same expiry. It earns when price **stays inside a range** and loses when price breaks out hard either way. It works best when:

- the regime is **neutral**, or the stock has been range-bound for weeks
- IV is **elevated** compared with recent movement (`iv_hv_ratio` > 1.1), so premium is rich
- there is **no earnings report or known catalyst** before expiry

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Underlyings | liquid ETFs (SPY, QQQ, IWM) or large caps with tight option spreads |
| DTE at entry | 30–50 |
| Short strikes | delta 0.10–0.20 each side, outside `support_60d` / `resistance_60d` where possible |
| Width | $5 (stocks < $300), $10 (SPY/QQQ and higher-priced stocks) |
| Min total credit | ≥ 30% of width |
| Max loss per condor position | 2% of account |
| Take profit | buy back at 50% of credit |
| Time exit | close at 21 DTE |
| Defend | if a short strike's delta reaches 0.35, or price touches a short strike: close the tested side, or close the whole condor |
| Stop | total cost to close ≥ 2× credit received |
| No entry | regime = bear, VIX ≥ 30 and rising, or SPY moving > 1.5%/day |

## Hard rules

- **Call `get_market_regime` first.** Prefer condors when the regime is **neutral**. In bull or correction regimes, a one-sided credit spread in the trend's direction is usually better (`credit-spread-income`). **In a bear regime, don't open condors.**
- **Never quote a price, credit or delta you did not fetch this session.**
- **Recommend only.** Greg executes.
- Quote **mid and natural credit**. Enter with a limit at mid. Condors have four legs, so slippage adds up.
- Each recommendation must show: total credit, max profit, max loss, both breakevens, the profit zone in %, approx POP and the exit plan.

## Procedure: new condor

1. **Pre-flight**
   - `get_market_regime()`. Check the regime and VIX against the "No entry" row.
   - `get_market_state([symbol])`. Only price condors during market hours.
   - **Earnings:** web search. **Any earnings before expiry means skip that expiry.**
2. **Is it actually ranging?** Call `get_technicals(symbol)`. All of these should hold:
   - price between `support_60d` and `resistance_60d`
   - `abs(pct_vs_sma50)` < 4% and RSI between 40 and 60
   - 1-month return within ±5%

   If not, it's trending. Use a one-sided spread or skip.
3. **Volatility.** Run `scan_long_calls([symbol], include_hv=True, top=1)` only to read `volatility.iv_hv_ratio`.
   - > 1.1: good, premium is rich.
   - < 0.9: premium is thin. Skip, or widen the strikes.
4. **Scan.** `scan_iron_condors([symbol], ...)` with the rules above.
5. **Pick.** Prefer:
   - short strikes **outside** the 60-day support and resistance
   - `profit_zone_pct` wider than ±1 expected move, where expected move ≈ spot × IV/100 × √(DTE/365)
   - balanced short deltas (put and call within about 0.05 of each other)
   - a small mid-versus-natural credit gap
6. **Size.** Condors = floor((account × 2%) ÷ `max_loss`). Halve it if VIX is 20–30 and rising.
7. **Present** using the output format below.

## Procedure: manage open condors

1. `get_positions()`. Group the four legs by underlying and expiry. Then `get_option_quotes` on all legs.
2. Cost to close = sum of (short.mid − long.mid) for each side. Profit % = (credit − cost) ÷ credit.
3. Act on each:
   - **≥ 50% profit:** close.
   - **≤ 21 DTE:** close. Don't hold for the last few dollars; gamma risk spikes.
   - **Tested side** (short delta ≥ 0.35 or price at the short strike): close that side. Optionally roll the untested side closer for extra credit, keeping the same expiry and **never letting the strikes invert**. Or close the whole condor.
   - **Cost to close ≥ 2× credit:** close everything. Take the loss.
   - **The regime has flipped to bear or correction, or VIX has jumped above 30:** close or reduce. The range thesis is gone.

## Output format

```
SYMBOL $spot | regime <regime> | VIX xx | IV/HV x.xx | earnings: <date>
60d range: $<support> - $<resistance> | RSI xx | 1M x.x%
Expected move to expiry: ±$x.xx (x.x%)

#1 IRON CONDOR <expiry> (<DTE>d)  <putL>/<putS>P - <callS>/<callL>C  width $x
   short deltas: put -0.xx / call 0.xx
   credit: mid $x.xx | natural $x.xx  (xx% of width)
   max profit $xxx | max loss $xxx | return on risk xx% | POP ~xx%
   profit zone $xxx.xx - $xxx.xx  (-x.x% / +x.x%)
   size: N condors = $xxx max loss (x.x% of account)
   exit: TP at $x.xx (50%) | close by <date at 21 DTE> | defend at short delta 0.35
Verdict: <one line, or "no trade" + reason>
```

## Don'ts

- Don't sell condors through earnings, Fed decision days on index ETFs, or CPI week if the profit zone is narrow.
- Don't sell condors on trending stocks just because IV is high.
- Don't "fix" a losing condor by adding a second one or widening for a net debit.
- Don't treat POP as exact. It's 1 − |put delta| − |call delta|, a rough estimate. One breakout loss can equal two or three winners.
