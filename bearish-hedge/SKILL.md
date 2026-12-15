---
name: bearish-hedge
description: Protect the portfolio and profit from falling markets using live Moomoo data — SPY/QQQ put hedges sized to beta-weighted delta, collars, bear put debit spreads, bear call spreads, and trimming/raising cash. Use when the market is in correction or bear regime, VIX is high, Greg asks how to hedge, protect gains, short the market, or what to do in a sell-off.
version: 1.3.0
metadata:
  hermes:
    tags: [trading, options, hedging, bearish, puts, moomoo]
    related_skills: [credit-spread-income, stock-trade, long-call-entry, range-income]
---

# Bearish trades & portfolio hedging

In a falling market the job is to **keep losses small first and profit second**. This skill covers four tools, roughly in order of preference:

1. **Trim and raise cash.** Free, certain, and no time decay.
2. **Hedge** the portfolio with index puts or put spreads, sized to beta-weighted delta.
3. **Collar** individual holdings Greg wants to keep.
4. **Profit from the drop** with bear put debit spreads and bear call credit spreads.

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| Hedge size | Greg's call, default 25–50% of beta-weighted delta. The regime label does not set it (no regime gating) |
| Hedge instrument | SPY puts (QQQ if the portfolio is tech-heavy, i.e. QQQ-beta > SPY-beta) |
| Hedge expiry | 60–120 DTE; roll at 30 DTE |
| Hedge budget | ≤ 2% of account per quarter on put premium |
| Bear put debit spread | long put delta 0.40–0.60, width $10 (SPY/QQQ) or $5 (stocks), 30–90 DTE, debit ≤ 50% of width |
| Bear put max loss | ≤ 1.5% of account per spread position |
| Bear call spread | short delta 0.15–0.30, 40–60 DTE (sweet spot 45–60), credit ≥ 25% of width (same rules as `credit-spread-income`) |
| Take profit (bearish trades) | debit spreads at +75% of max profit; credit spreads at 50% |
| Stop (debit spread) | −50% of debit, or SPY reclaims its 50-day SMA |
| Lift hedges | regime back to neutral/bull **and** SPY closes above its 50-day for 3 days |

## Hard rules

- **Call `get_market_regime` first** and state the label. It is context only: it does not gate direction or size. The hedge % is Greg's call (default 25–50%).
- **Never quote a price, Greek or delta you did not fetch this session.**
- **Recommend only.** Greg executes.
- **A hedge is insurance, not a trade.** Judge it on whether it protects the portfolio, not on whether it makes money. Say so when a hedge expires worthless in a rally: that is the cost of protection.
- **VIX ≥ 30:** puts are expensive. **Use put debit spreads instead of naked long puts.** Bear call spreads are allowed at half size. Never sell naked calls or puts.
- Every recommendation states: cost or credit, max loss, what it protects or targets, breakeven, and exit or roll plan.

## Procedure: hedge the portfolio

1. `get_market_regime()`. Record the regime and VIX for context.
2. `get_portfolio_risk()`. Read `beta_weighted_spy_shares` and `hedge_table`.
   - If `beta_weighted_spy_shares` ≤ 0, the portfolio is already net short or flat. **No hedge needed.** Say so.
   - Note `beta_assumed_1_for`. Those betas are estimates.
   - If the call errors on quote permissions for a non-US holding (e.g. SG stocks), say so and size from `get_positions` manually: US share/option deltas × price, ignoring the SGD holding.
3. **Decide the hedge %** with Greg (default 25–50%). Lean to the high end if `breadth` is "narrow", or if VIX is rising from below 20.
4. **Check the price of protection:** `get_option_context(["SPY"])`. IV rank < 30 means puts are cheap, so buy outright puts. IV rank ≥ 50 means use put spreads, even if VIX is under 20.
5. **Choose the instrument:**
   - **VIX < 20: SPY puts, delta 0.30–0.40, 60–120 DTE.** Cheap protection.
   - **VIX ≥ 20: SPY put debit spread.** Run `scan_debit_spreads(["SPY"], "BEAR_PUT", dte_min=60, dte_max=120, width=20)`. It covers a 5–10% drop for a fraction of the cost.
   - Use the `hedge_table` counts. For a spread, count contracts using the spread's `net_delta` × 100 per spread.
6. **Check the budget.** Total premium must be ≤ 2% of account per quarter. If over, step down the hedge % and say what's left unprotected.
7. **Present** with the hedge output format below. Show the protection: if SPY falls 10%, the portfolio loses about $X unhedged versus about $Y hedged. Use beta-weighted $ delta × −10% for the unhedged figure, and offset it with the hedge's value at that move. For spreads, cap the payoff at max profit.

## Procedure: collar a holding

Use this for a stock Greg wants to keep through a drawdown, especially one with big gains.

**Lot-size check first:** options are 100-share lots. With < 100 shares a collar is impossible (the short call would be naked), and one put contract over-hedges. Offer a bear put spread sized by net delta × 100 vs shares held, or a trim. Say which hedge ratio results (net delta × 100 ÷ shares). When Greg asks which is less risky between a put and a put spread: spread = lower debit and max loss but protection ends at the short strike and it carries assignment/margin; put = better protection, higher premium and theta.

**Small-lot recipe (<100 shares, real ~$11k account):** the broker blocks long-option premium (or net debit on a spread) above 2% of assets (~$220), so an outright put on a $100+ stock is unstageable. Pull `get_technicals`, `get_option_context` (IV rank, `next_earnings`), `get_option_expirations`, then `get_option_chain(expiry in 60-120 DTE, PUT)`. Pick the highest long strike whose spread debit (long ask − short bid) is ≤ ~$2.20/share with the short strike ~20 below; state honestly that protection starts far OTM (name the % gap and the unhedged slice) and offer a trim as the cleaner fix for concentration. Re-fetch both legs with `get_option_quotes(option_codes=[...])`, set limits near mid (long ≈ ask−0.01, short ≈ mid), check `get_market_state` (overnight/closed means DAY tickets will not fill), then stage per `sim-broker-terminal` (two tickets: long leg with `spread=`/`spreadpx=`, then short leg; approve long first). If `next_earnings` is null, say so and pick an expiry before the usual report month.

1. Need 100+ shares. Call `get_technicals(symbol)` and `get_option_expirations(symbol)`.
2. **Buy a put** about 5–10% below spot, 60–120 DTE. Use `get_option_chain(..., option_type="PUT")`.
3. **Sell a call** about 5–10% above spot, same expiry, to fund the put. Aim for **zero or near-zero net cost.**
4. Show the net cost or credit, the floor (put strike − net cost) and the cap (call strike). Use `get_option_context` for `dividend.next_ex_date`: a short call that's ITM before the ex-dividend date can be assigned early.
5. **Warn:** the upside is capped. If the stock rips past the call strike, Greg must roll or let the shares go.

## Procedure: profit from the drop

**Bear put debit spread.** Use for a directional view, such as a breakdown below the 200-day or a failed bounce at the 50-day.

1. `get_technicals(symbol)`. Look for: trend down, price below the 50-day, RSI not already below 30 (don't short into oversold).
2. `scan_debit_spreads([symbol], "BEAR_PUT", ...)` with the rules above.
3. Prefer `reward_risk` ≥ 1.0 and `move_to_breakeven_pct` within about 1 ATR (`atr14_pct`).
4. Size: spreads = floor((account × 1.5%) ÷ `max_loss`). No regime size-up. In a VIX ≥ 30 overlay, halve it.
5. Set the targets: 75% of max profit, or the short strike reached. Stop at −50% of debit or a reclaim of the 50-day.

**Bear call credit spread.** Use for a neutral-to-bearish view, selling rich premium above resistance. Follow the `credit-spread-income` skill with `direction="BEAR_CALL"`, placing the short strike above `resistance_20d` or the 50-day SMA, whichever is higher.

## Procedure: trim and raise cash

1. `get_positions()`, then `get_technicals` on each stock holding.
2. Rank holdings to trim:
   1. below the 200-day with the 50-day below the 200-day (broken)
   2. highest beta (from `get_portfolio_risk`)
   3. largest unrealised losses with no thesis
   4. over-weight positions (> 15% of account)
3. Suggest a trim plan that takes beta-weighted delta down to the target Greg picks. Give share counts.
4. **Long calls that break the entry rules:** recommend closing or rolling down and out any long call with delta < 0.50 or DTE < 90. Follow `long-call-entry`'s review steps.

## Output format: hedge

```
Regime: <regime> | VIX xx (<band>) | breadth: <ok/narrow>
Portfolio: beta-wtd delta = xxx SPY shares ($xxx,xxx) | theta $x/day
Target hedge: xx% -> offset ~xxx SPY shares

HEDGE: BUY N x SPY <expiry> $<K>P  (delta -0.xx, ask $x.xx)
   or: BUY N x SPY <expiry> $<K1>/$<K2> put spread (debit $x.xx, net delta -0.xx)
   cost $x,xxx (x.x% of account) | protects ~xx% of a fall to $<short strike>
   SPY -10%: unhedged ~-$xx,xxx | hedged ~-$xx,xxx
   roll at 30 DTE (<date>) | lift when SPY > 50d for 3 closes
Verdict: <one line>
```

For bear put spreads and collars, use the same layout as the other skills: entry, debit or credit, max loss, max profit, breakeven, size, exits.

## Note: semi-bearish structures (from Options With Davis crash video, unverified)

He diversifies across bullish, neutral and "semi-bearish" trades, and uses put ratio spreads and put broken wing butterflies, which profit if the market drifts down to the short strike. The put broken wing butterfly is defined-risk. A put ratio spread has an uncovered short put, so it breaks the defined-risk rule. We don't scan or recommend either. Use bear put debit spreads or bear call spreads.

## Don'ts

- Don't short single stocks or sell naked calls. Use defined-risk structures only.
- Don't buy short-dated (< 30 DTE) puts as hedges. Theta eats them.
- Don't pile on bearish trades after a > 10% drop with RSI < 30 on SPY. Bounces are violent. Hedge, don't chase.
- Don't keep paying for hedges in a confirmed bull regime "just in case". Let them expire or sell them, and say so.
- Don't count hedge P/L in isolation. Report it alongside the portfolio's P/L.
