---
name: range-income
description: Sell iron condors and range-edge credit spreads when the market or a stock is moving sideways, using live Moomoo data. Use when the regime is neutral/choppy, a stock is stuck in a range, IV is high but direction unclear, or Greg asks for an iron condor or a non-directional income trade.
version: 1.5.0
metadata:
  hermes:
    tags: [trading, options, iron-condor, range, premium, moomoo]
    related_skills: [credit-spread-income, bearish-hedge]
---

# Range-bound income (iron condors)

An iron condor is a bull put spread plus a bear call spread on the same expiry. It earns when price **stays inside a range** and loses when price breaks out hard either way. It works best when:

- the regime is **neutral**, or the stock has been range-bound for weeks
- IV is **elevated**: IV rank ≥ 30 and `iv_hv_ratio` > 1.1, so premium is rich
- there is **no earnings report or known catalyst** before expiry

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Underlyings | Index ETFs (SPY, QQQ, IWM, sector ETFs). Single stocks only when Greg names one; say it has more gap risk |
| DTE at entry | 40–60 (sweet spot 45–60) |
| Short strikes | delta 0.15–0.25 each side (0.16 ≈ 1-SD edge; prefer 0.15–0.20, treat 0.20–0.25 as more credit, lower POP), outside `support_60d` / `resistance_60d` where possible |
| Width | $5 (stocks < $300), $10 (SPY/QQQ and higher-priced stocks) |
| Min total credit | ≥ 30% of width |
| Max loss per condor position | 2% of account |
| Take profit | buy back at 50% of credit |
| Time exit | close at 21 DTE |
| Defend | if a short strike's delta reaches 0.35, or price touches a short strike: close the tested side, or close the whole condor |
| Stop | total cost to close ≥ 2× credit received |
| No entry | VIX ≥ 30 and rising, or SPY moving > 1.5%/day |

## Extra notes (from Options With Davis iron condor video; cites tastytrade studies, unverified)

- **Strike placement:** two ways to find the 1-SD edge: the expected move (spot ± EM) or ~16Δ shorts (15–25Δ works). Delta strikes follow skew (put side sits further out on SPY); expected-move strikes are equidistant. Either is fine. Prefer round strikes in $5 steps. 13Δ is too far out to collect enough credit. Rules table now allows 0.15–0.25; at 0.25 the 0.35 defend trigger is close, so expect earlier exits.
- **Reported hit rates (corrected in the advanced video):** theory says ~68% inside the 1-SD range. Tastytrade's actual occurrences were ~71% and ~85%, but Davis says the labels should be swapped: the 16Δ range is usually wider than the expected-move-formula range, so **16Δ shorts give the ~85% figure** and the formula strikes ~71%. Either way it beats theory because IV tends to overstate realized volatility. Supporting evidence only, not POP. Keep the rough POP and one-breakout-loss caveat.
- **Credit:** he targets 25–35% of width. Our ≥30% minimum is stricter; keep it.
- **Management:** closing at 21 DTE or at 50% profit beat holding to expiry (gamma rises under 21 DTE). He closes at ~21 DTE if outside the breakevens (cut the loss). If still inside the breakevens he sometimes holds until a breakeven is breached. **Our rule stays: close at 21 DTE.** Don't hold past it.
- **Adjustments:** he doesn't adjust, and cites research that rolling a tested side is no better than leaving the condor alone. Rolling the untested side adds only a small credit (e.g. $0.15 on $1.50), shrinks the profit zone and risks a whipsaw. Prefer closing the tested side or the whole condor; roll the untested side only deliberately.
- **Sizing:** he says 1–5% of capital per trade. Our 2% cap is within that and stays.
- **Backtest limits:** the studies cited are on SPY and large liquid names across 2005– (including 2008, with weaker results around 2018). A 2022 video; no live check was done. A condor is a neutral trade and does not suit the correction regime unless the range holds.

## Extra notes 2 (Options With Davis "Iron Condors the RIGHT Way"; cites tastytrade studies, unverified)

- **Underlying:** build the watchlist mostly from index ETFs. Their moves are more concentrated than single stocks, which gap on one headline and breach a wing. Mark the previous high and low on the chart. The price should sit inside them, with the short strikes outside, where support and resistance help.
- **DTE ~45 is the edge, not a preference.** Only around 45 DTE is the expected move larger than the realized move. At 7 DTE he cites an expected ~2.1% vs a realized ~2.2%, so the edge flips. Avoid 0–14 DTE condors under this skill. Our DTE range is now 40–60, aim near 45.
- **Strikes:** 16–20Δ shorts, about the expected move. Lower delta = wider zone, less premium. Higher delta = more premium, lower win rate. Don't go so low that credit is too thin.
- **Wings sized to the risk budget:** max loss = width − credit. Start at $5 on both sides, then widen one strike at a time until max loss approaches (never exceeds) the per-trade cap. Example: $5 wide for $1.25 = $375 max loss. $6 wide for $1.50 = $450. Keep both wings **even** until experienced. On a ~$11k account the 2% cap is ~$220, so even a $5-wide SPY condor (about $350–375) doesn't fit without a one-off override.
- **Order entry:** always a limit. Start a couple of cents above mid, wait ~30 seconds, then inch down toward mid until filled (price discovery). The natural price is usually the worst fill. The mid keeps moving.
- **Management by scenario (his answers):**
  - In profit, under 50%, 30 DTE: hold. No reason to roll a winner.
  - At 50% profit with time left: close or hold. His study ranked daily P&L: exit at 21 DTE > 50% profit > hold to expiry. **Our rule stays: close at 50%.** With 2+ contracts he closes one at 50% and the rest at 21 DTE; not applicable at 1 condor.
  - 21 DTE and in profit: close. Holding can work but a big move can turn the profit into a loss.
  - Tested but not breached (short strike not touched): hold. Don't roll the untested side early. Rolling narrows the profit zone and risks a whipsaw. Treat the untested side like an emergency fund.
  - Short strike breached, 30 DTE left: he rolls the untested spread down for a credit to cushion the loss. **Our rule (close the tested side or the whole condor at 0.35Δ or a touch) stays.** Rolling the untested side is optional and only after a breach.
  - 21 DTE and tested or breached: close, even for a loss.
  - Rolling the whole condor out for a credit is possible, but the new trade has a lower POP than the original because price starts near a short strike.
- **Holding past 21 DTE** adds early assignment risk on the short leg: a short put becomes 100 long shares, a short call becomes 100 short shares, and that can trigger a margin call.
- **Losses are unavoidable.** At ~65–70% win rate roughly a third of condors lose. Close at 21 DTE rather than hoping.

- **Focus on one structure, not three** (small-account video, unverified): with an account under ~$10k, master one of bull put spread, bear call spread or iron condor before adding another. He starts with the bull put. The condor is a second structure for later, not a parallel one. Greg's call on which to run; say it when more than one structure is open. Greg's refinement: the structure follows the trend. One structure means one family (credit spreads) with direction from the chart. The condor is for a ranging price only; in a clean downtrend (price < 50d < 200d) prefer a bear call on a bounce, and in an uptrend a bull put on a pullback.

## Extra notes 3 (Options With Davis "Math of Winning" and mindset videos; tastytrade studies, unverified)

- **Chain POP is theoretical.** At 45+ DTE the realized move is smaller than the expected move (SPY 16Δ study: expected $16.57 vs realized $10.81; same on QQQ and IWM), so the actual win rate runs higher. His 16Δ strangle: 68–69% theory vs 84% held to expiry, 77% in his live last 100. Under 45 DTE theory and practice are about equal. Treat `pop_approx_pct` as a floor at 45+ DTE, not proof of edge.
- **Expectancy, not win rate:** `win% × avg win − loss% × avg loss`. A condor's win rate only helps psychology. Track realized average win and loss (we exit at 21 DTE or 50%), not the chain's max numbers.
- **Losing streaks:** at a ~70% win rate, 4 losses in a row over 100 trades is ~55%, 5 ~21%, 6 ~7%. At 20Δ condors held to 21 DTE his study shows ~72% wins, so ~28% lose. Max losses will come. Our 2% cap means six full max losses = ~12% of the account (~$1,320).
- **Plan before entry:** write take-profit (50%), 21 DTE exit and the 0.35Δ or touch defend level before the order. After entry, execute the plan and don't second-guess. Cut at the planned level, never hold hoping.
- **Judge over 100+ trades,** not the last 10–20. Keep a trade log and compute expectancy at 100. Don't change rules on a short bad run.

## Hard rules

- **Call `get_market_regime` first.** Prefer condors when the regime is **neutral**. In bull or correction regimes, a one-sided credit spread in the trend's direction is usually better (`credit-spread-income`). Greg's change: a bear regime no longer blocks condors, but the ranging checks in step 2 still must pass.
- **Never quote a price, credit or delta you did not fetch this session.**
- **Recommend only.** Greg executes.
- Quote **mid and natural credit**. Enter with a limit at mid. Condors have four legs, so slippage adds up.
- Each recommendation must show: total credit, max profit, max loss, both breakevens, the profit zone in %, approx POP and the exit plan.

## Procedure: new condor

1. **Pre-flight**
   - `get_market_regime()`. Check the regime and VIX against the "No entry" row.
   - `get_market_state([symbol])`. Only price condors during market hours.
   - **Earnings:** `scan_iron_condors` already drops expiries with earnings before them. If a scan returns `earnings_checked: false`, the earnings lookup failed: check the date by web search before recommending anything.
2. **Is it actually ranging?** Call `get_technicals(symbol)`. All of these should hold:
   - price between `support_60d` and `resistance_60d`
   - `abs(pct_vs_sma50)` < 4% and RSI between 40 and 60
   - 1-month return within ±5%

   If not, it's trending. Use a one-sided spread or skip.

   **When the main index isn't ranging,** screen a basket before giving up: pull `get_technicals` for SPY, QQQ, IWM, DIA and sector ETFs (XLF, XLV, XLP, XLU, GLD, TLT, EEM) and apply the four tests to each. Report a table of pass/fail. A name can pass the range tests and still have no tradable chain: `scan_iron_condors` returned nothing for thin sector ETFs (XLP, XLV) even with open interest, leg spread and credit filters relaxed. Say "no tradable condor" for those instead of loosening further, and fall back to SPY/QQQ only if Greg accepts a trending underlying.
3. **Volatility.** `get_option_context([symbol])`:
   - **IV rank ≥ 30 and IV/HV > 1.1:** good. Premium is rich compared with how much the stock is actually moving.
   - **IV rank < 25 or IV/HV < 0.9:** premium is thin. Skip.
   - **Put/call OI ratio** far from normal (> 2 or < 0.4) shows crowded positioning. Expect a move and stand aside.
4. **Scan.** `scan_iron_condors([symbol], ...)` with the rules above.
5. **Pick.** Prefer:
   - short strikes **outside** the 60-day support and resistance
   - `zone_em_multiple` ≥ 1.0: both breakevens sit outside the expected move to expiry (already calculated)
   - balanced short deltas (put and call within about 0.05 of each other)
   - a small mid-versus-natural credit gap
6. **Size.** Condors = floor((account × 2%) ÷ `max_loss`). Halve it if VIX is 20–30 and rising.
7. **Present** using the output format below.

## Procedure: manage open condors

`review_option_positions()` finds your condors, works out P/L against the credit, and flags profit targets, 21 DTE, tested sides and stops. Use the steps below to act on its flags.

1. `get_positions()`. Group the four legs by underlying and expiry. Then `get_option_quotes` on all legs.
2. Cost to close = sum of (short.mid − long.mid) for each side. Profit % = (credit − cost) ÷ credit.
3. Act on each:
   - **≥ 50% profit:** close.
   - **≤ 21 DTE:** close. Don't hold for the last few dollars; gamma risk spikes.
   - **Tested side** (short delta ≥ 0.35 or price at the short strike): close that side. Optionally roll the untested side closer for extra credit, keeping the same expiry and **never letting the strikes invert**. Or close the whole condor.
   - **Cost to close ≥ 2× credit:** close everything. Take the loss.
   - **The regime flipped to correction or bear:** report it, but it no longer forces a close by itself (Greg's change). Close or reduce if the ranging checks fail (price breaks the 60-day support or resistance) or VIX has jumped above 30. The range thesis is gone then.

## Output format

```
SYMBOL $spot | regime <regime> | VIX xx | IV rank xx | IV/HV x.xx | earnings: <date>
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
