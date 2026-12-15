# Cash-secured puts (CSP) on a single name

Use when Greg asks "shall we CSP on X". This is a bullish, premium-selling trade, so the regime and VIX gates apply as for a buy.

## 1. Can the real account carry it?

- Collateral = strike x 100 per contract; max loss = (strike - credit) x 100 (stock to zero). Read `get_account_summary` first.
- Compare collateral to `cash` (not buying power) and max loss to the 2% risk cap. On a small account both fail (about $12k collateral against about $100 cash and a ~$220 cap). Say it sizes to zero, name what would unlock it (trim proceeds, cap), and do not stage a REAL ticket. A put credit spread usually still exceeds the cap on a small account; check before offering it.
- Offer the SIM account as a rehearsal, labelled paper, with its own cash and cap.

## 2. Setup

1. Regime + VIX first (web search for VIX). NEUTRAL: size x 0.75. CORRECTION: leaders above their 200-day only, half size. VIX > 30: no new put sales.
2. `get_quotes`, `get_technicals(symbol)` (trend, SMA20/50, RSI, ATR, `support_20d`, HV30). A new listing has no 200-day: say "insufficient history" and do not call it a confirmed uptrend.
3. Earnings and unlock dates by web search; `scan_cash_secured_puts` does not check them (`earnings_checked: false`). Label unconfirmed dates as estimates and confirm the expiry sits before them.
4. `scan_cash_secured_puts([symbol], dte_min=21, dte_max=60, delta_min=0.10, delta_max=0.30, max_spread=0.5)`. The default `max_spread` 0.15 returns nothing on high-priced or newly listed names; widen it and judge liquidity from open interest and bid/ask instead.

## 3. Choose the strike

- Prefer delta about 0.15-0.20 and a breakeven (strike - credit) below the nearest hard support: recent swing low, IPO price zone, prior range low. Do not pick the highest-yield strike by default; compare one strike closer and one further and say why.
- Limit near mid; state bid/ask. Check open interest (thousands is good; a few hundred means a wide, slow fill).

## 4. Present

Strike and expiry, credit, breakeven, % OTM, delta, collateral, max profit (credit x 100), max loss, return on collateral and annualized, exit plan (buy back at 50% of credit; close if the underlying closes below the named support; assignment only if Greg is happy owning at breakeven), event risk before expiry, and a one-line verdict. If the trend is unproven, give the confirmation level that would upgrade it.

## 5. Staging

- The local terminal only allows sell-to-open for a put under its CSP exception (see local-terminal.md). If it prints `BLOCKED: sell > held`, the running terminal has old code: relaunch it. Do not edit the guard without Greg's explicit OK.
- Stage near the open with fresh quotes (tickets expire in 60 min), one ticket per contract line, and name the approval step: `approve <ID>` (the terminal no longer needs `vix` set). The card prints a `Cash-secured put: collateral vs cash; max loss vs cap` line; if it is missing, the terminal is on old code. A SIM put is only a rehearsal: say the real account fails the cash and cap checks.
- Check the SIM account's own cash and 2% cap first; the exception reads whichever account the terminal is running (SIM or REAL).
