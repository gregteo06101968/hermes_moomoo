---
name: options-review
description: Review every open option position on Moomoo — group legs into strategies, check profit targets, stops, DTE, tested strikes, earnings and assignment risk, and price rolls. Use when Greg asks to review his options, check positions, what needs attention, what to roll or close, or for a daily/weekly options check.
version: 1.0.0
metadata:
  hermes:
    tags: [trading, options, review, management, rolls, moomoo]
    related_skills: [credit-spread-income, range-income, pmcc-income, long-call-entry, bearish-hedge]
---

# Options position review

Most options P/L is decided by **management**: taking profits on time, rolling before gamma risk, and cutting losers. This skill gives a one-shot check of every open option position, and a list of actions with prices.

## When to run

- On request ("review my options", "what needs attention?")
- As a scheduled job, 30 minutes after the US open on trading days, in Singapore time: `hermes cron create "0 23 * * 1-5"` from November to March, and `"0 22 * * 1-5"` during US daylight-saving time (March to November). Send the "needs action" list to Telegram.

## Hard rules

- **Recommend only.** Greg executes every close and roll.
- **Never quote prices you didn't fetch this session.** Rolls must come from `find_rolls`.
- **Roll for a net credit, or close.** Never roll for a debit to "save" a short premium trade.
- Present the **most urgent first**: ITM or assignment risk, then stops, then earnings, then time exits, then profit takes.

## Procedure

1. **Context:**
   - `get_market_regime()`: note the regime and VIX.
   - `get_market_state(["SPY"])`: if the market is closed, say that prices are stale and the actions are for the next session.
2. **Review:** `review_option_positions()`. This returns each strategy with legs, credit or debit, P/L $ and %, nearest DTE, net delta and theta, and `actions`.
3. **For each strategy that has actions, follow the matching skill's rules:**
   - Credit spreads → `credit-spread-income`
   - Iron condors → `range-income`
   - PMCC or diagonal → `pmcc-income`
   - Long calls or puts → `long-call-entry` / `bearish-hedge`
   - Covered calls or CSPs: treat like a single short leg. Same profit, DTE and tested rules as credit spreads.
4. **Price every roll or close it suggests:**
   - Single short leg: `find_rolls(short_code)`
   - Vertical spread: `find_rolls(short_code, long_code)`
   - Use `roll_credit_mid` and `roll_credit_natural`, and only propose rolls with `roll_credit_mid` ≥ 0. Where a roll exists, also show the cost to close (`current.cost_to_close_mid` / `cost_to_close_natural`) so Greg can compare.
5. **Check exposure for the whole book.** If account tools are enabled, run `get_portfolio_risk()`: total beta-weighted delta and net theta. Flag it if the book is heavily concentrated or the net delta is larger than Greg can accept losing on a 10% drop. The regime label is context only and does not gate.
6. **Earnings sweep:** any strategy flagged `EARNINGS ... before short expiry` should be closed or rolled past the date before the report, unless Greg chooses to hold.

## Output format

```
OPTIONS REVIEW  <date time SGT> | regime <regime> | VIX xx | market <open/closed>
Book: N strategies, M need action | beta-wtd delta xxx SPY sh | theta +$xx/day

ACTION NEEDED
1. <SYMBOL> <strategy> <expiry> | P/L $xxx (xx%) | DTE xx
   flags: <flags>
   -> <CLOSE at ~$x.xx debit | ROLL to <expiry> <strikes> for +$x.xx credit (natural +$x.xx)>
2. ...

HOLD
- <SYMBOL> <strategy> | P/L xx% | DTE xx | next check: <date or condition>
```

Keep each action to one line Greg can act on. For a roll, give both legs' codes.

## Don'ts

- Don't recommend closing a winner early just because it's green, unless a rule says so.
- Don't suggest new trades in this review. That's for the entry skills.
- Don't hide a naked short call or a PMCC RISK flag. Put it at the top.
