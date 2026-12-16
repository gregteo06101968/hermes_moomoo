# LEAP scan without the MCP option tools (Linux CLI-OpenD host)

Use when `scan_long_calls` / `get_option_quotes` are absent. Run the script with `~/moomoo-opend/.venv/bin/python` (pandas present), `timeout N python -u x.py > file`, and read the file; always `q.close()` in `finally`.

## Recipe
1. Spot, 50d/200d, RSI, ATR, HV30 from `request_history_kline` (3 return values: `r,d,_=`; Wilder RSI) or the watchlist scan's row. IV/HV = chain IV / HV30.
2. `get_option_expiration_date('US.SYM')` -> keep expiries 150-420 days out (the skill's 90-400 DTE band, prefer 120-365).
3. Per expiry (one call each, rate-limited at 10 per 30 s): `get_option_chain(code, start=x, end=x, option_type=OptionType.CALL)`, keep strikes roughly 70-100% of spot, then `get_market_snapshot(list(codes))`.
4. Snapshot columns: `option_strike_price` (not `strike_price`; that name exists only in the chain frame), `option_delta`, `option_theta`, `option_implied_volatility`, `option_open_interest`, `bid_price`, `ask_price`. Compute spread% = (ask-bid)/mid and filter by the rules table (delta band for the regime, spread <= 5%, OI >= 50).
5. For each pick state: intrinsic vs extrinsic (% of premium), breakeven = strike + ask and its % move, theta x 100 per day, leverage = spot x delta / ask, TP/stop premiums (+60% / -40%), time-exit date (expiry minus 60 days). Quote times can be stale: note them, and put the BUY limit at or near the ask (a limit at mid on a spread 1-2 points wide did not fill within a minute and the next leg then blocked); only a sell/short leg should sit at mid.

## Bull call spread variant (when the plain LEAP is too big or IV is rich)
Same chain/snapshot calls, then loop long strikes (about spot-5% to spot) against short strikes at or just above resistance / the 52w high, same expiry. Per pair compute natural debit = long ask - short bid and mid debit; breakeven = long strike + mid debit; max gain = width - debit; check each leg's bid-ask and OI. Stage the long leg ticket first, the short leg after the long shows FILLED_ALL. broker.py lets the short leg through in SIM and REAL once the long call is HELD (same-or-later expiry, strike <=); before that the short is blocked as naked, and a blocked ticket just stays in the inbox. The broker caps the LONG leg's premium alone at `option_premium_pct` in `~/hermes/terminal/risk_rules.json` (3% of assets), not the net debit, so contract count is bounded by that (about 6 contracts of a $33 call on a 1.19M SIM account) and a ~30K REAL account cannot take the long leg of most $250+ verticals at all; size to the lower of that cap and the skill's regime-halved budget, and say which binds.

## Sizing against the right account
Premium cap = 3% of the account x regime multiplier (0.5 in a correction). On a ~30K REAL account that is about $450, so a 0.70-delta LEAP on a $250 stock (about $5-6K per contract) does not fit: say so and offer the stock position instead of loosening the cap. On the ~1.2M SIM account the same cap allows 2-3 contracts. State which account the sizing assumes and ask if he has not said. With 2+ contracts the half-off-at-+50% exit is available; with one it is all-or-nothing.
