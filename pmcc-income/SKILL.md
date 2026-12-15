---
name: pmcc-income
description: Open, manage and roll poor man's covered calls (PMCC — long deep-ITM LEAP call plus short near-term call) using live Moomoo data. Use when Greg asks about a PMCC, diagonal, selling calls against a LEAP, rolling a PMCC short call, or whether a PMCC is still healthy.
version: 1.0.0
metadata:
  hermes:
    tags: [trading, options, pmcc, diagonal, leaps, income, moomoo]
    related_skills: [long-call-entry, options-review, credit-spread-income]
---

# PMCC (poor man's covered call)

A PMCC replaces 100 shares with a **deep-ITM long-dated call (the LEAP)** and sells **short-dated OTM calls** against it each month. It's a bullish trade with capped upside and much less capital than shares. Greg runs these regularly (GOOGL, POET, TE and others).

It wins when the stock drifts up or sideways and the short calls decay. It loses when the stock drops hard (the LEAP loses value), or rips through the short strike (gains are capped, and the short gets assigned).

## Greg's rules (edit these, they override everything below)

| Rule | Value |
|---|---|
| LEAP | delta 0.75–0.90, 180–540 DTE, extrinsic ≤ 15% of its price |
| Short call | delta 0.20–0.35, 21–45 DTE, OTM and above resistance where possible |
| Golden rule | short strike ≥ LEAP strike + net debit (`assignment_buffer` ≥ 0) |
| Short call profit take | buy back at 50–70% decayed, then sell the next cycle |
| Short call time exit | roll at ≤ 21 DTE or 7–10 days before expiry |
| Tested short | delta ≥ 0.50 or ITM: roll up and out for a credit, or close the whole PMCC |
| LEAP roll | when the LEAP reaches ~120 DTE, roll it out 9–15 months |
| Max capital per PMCC | 10% of account (net debit × contracts) |
| Stop | close the whole PMCC if the LEAP has lost 40% and the stock is below its 200-day |
| Regime | bull or neutral only for new PMCCs; correction means sell shorts closer (delta 0.35) for more protection; bear means no new PMCCs |

## Hard rules

- **Call `get_market_regime` and `get_option_context` first.**
- **Never quote prices or Greeks you didn't fetch this session.**
- **Recommend only.** Greg executes.
- **Never sell a short call with `assignment_buffer` < 0.** If that call is assigned, the trade locks in a loss.
- **Avoid having earnings before the short call's expiry.** If you can't, sell further OTM (delta ≤ 0.20) or skip that cycle.
- **Ex-dividend:** a short call that's ITM before `dividend.next_ex_date` can be assigned early. Roll it before the ex-date, or accept the assignment.

## Procedure: new PMCC

1. **Pre-flight**
   - `get_market_regime()`. Bull or neutral only (see rules).
   - `get_technicals(symbol)`. Price should be above the 200-day. Note `resistance_60d`.
   - `get_option_context([symbol])`.
     - LEAPs are cheapest when IV rank is low (< 40).
     - Short calls pay best when IV rank is high.
     - Mid-range IV rank is fine. If IV rank is above 70, buying the LEAP is expensive. Consider waiting, or use a 0.85+ delta LEAP, which has less extrinsic value.
     - Note `next_earnings` and `dividend`.
2. **Scan.** Call `scan_pmcc([symbol], ...)` with the rules above. Results are pre-filtered so that `assignment_buffer` ≥ 0, and ranked by annualised short-call yield on the net debit.
3. **Pick 1–2 candidates.** Prefer:
   - `long_extrinsic_pct` ≤ 15%, because you pay less for time
   - `assignment_buffer` ≥ 1–2% of spot
   - short strike above `resistance_60d`
   - `earnings_before_expiry: false` for the short call
   - `short_yield_per_cycle_pct` of 2–5% per month. If it's much higher, the short is probably too close.
4. **Size.** PMCCs = floor((account × 10%) ÷ `cost_per_pmcc`).
5. **Present** using the output format below. Give the order as two legs, or as one diagonal order at a limit around `net_debit`.

## Procedure: manage an open PMCC (each cycle)

1. Call `review_option_positions()` and find the strategies labelled **"PMCC (call diagonal)"**. It flags:
   - the short call at ≤ 21 DTE, or 70%+ decayed
   - an ITM or tested short
   - earnings before the short call's expiry
   - the LEAP under 120 DTE
   - `PMCC RISK`, meaning the short strike is below the LEAP strike + net debit
2. **Short call decayed or ≤ 21 DTE:** buy it back, then choose the next short with `scan_pmcc` (same symbol, short-only settings), or run `find_rolls(short_code)` to roll in one order. **Roll only for a net credit.**
3. **Short call tested (delta ≥ 0.50) or ITM:**
   - Run `find_rolls(short_code, dte_min=30, dte_max=75)` and look for a roll **up and out for a credit** (`strike_change` > 0, `roll_credit_mid` ≥ 0).
   - If none exists, choose between closing the whole PMCC (take the capped gain) and letting it be assigned. If assigned, exercise or sell the LEAP. That's only safe when the buffer is ≥ 0.
   - Before an ex-dividend date with the short ITM, act before the ex-date.
4. **LEAP ≤ 120 DTE:** roll the LEAP out 9–15 months at a similar delta. Price it with `scan_long_calls([symbol], dte_min=270, dte_max=540, delta_min=0.75, delta_max=0.90)`. Show the net cost: new LEAP ask − old LEAP bid.
5. **Stock fell hard** (LEAP down 30% or more):
   - Don't sell shorts below the LEAP's breakeven just to collect premium. That breaks the golden rule.
   - Either sell a smaller short further out, skip a cycle, or close the PMCC if it hits the stop rule.

## Output format

```
SYMBOL $spot | regime <regime> | trend | IV rank xx | earnings <date> | ex-div <date>

NEW PMCC #1
  BUY  <long_code>  (<long_expiry>, <long_dte>d, $<K>C, delta 0.xx)  mid $xx.xx, extrinsic xx%
  SELL <short_code> (<expiry>, <dte>d, $<K>C, delta 0.xx)  mid $x.xx
  net debit $xx.xx ($x,xxx per PMCC) | net delta 0.xx | theta +$x.xx/day
  short yield x.x%/cycle (~xx%/yr) | assignment buffer $x.xx | upside to short x.x%
  size: N = $x,xxx (x.x% of account)
  plan: buy back short at 50-70% | roll at 21 DTE | roll LEAP at 120 DTE
Verdict: <one line>
```

For managing positions, use one block per PMCC: the flags, then the action (buy back, roll, or close) with prices from `find_rolls`.

## Don'ts

- Don't sell the short call at a strike below LEAP strike + net debit.
- Don't use LEAPs under 0.70 delta or under 180 DTE. That's a long-call spread with extra risk, not a PMCC.
- Don't roll the short call down for a credit after a drop if it breaks the golden rule.
- Don't hold the short call through earnings without Greg's OK.
