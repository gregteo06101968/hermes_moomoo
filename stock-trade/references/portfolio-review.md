# Portfolio review ('check my portfolio')

Run this pass when Greg asks to check or review the whole account.

## Sequence
1. `get_market_regime()` FIRST — state the regime (bull/neutral/correction/bear) and VIX before anything else.
2. In parallel: `get_positions()`, `get_account_summary()`, `get_portfolio_risk()`.
3. `get_technicals(symbol)` for each US underlying held.
4. Web search each US name's next earnings date; flag anything within 10 days with size and P/L.
5. Group option legs by underlying before judging them.

## Regime caveats
- `get_market_regime()` returns `vix: null` — Moomoo has no VIX feed. Fetch VIX by web search ('VIX current level') and cite the latest close; say whether it is at/above 30 (the no-new-bulls gate). Never leave the regime line without a VIX number.
- The regime is SPY-led. If SPY and QQQ agree but IWM is 'bear', say so — breadth can differ from the index calls.

## Account read (numbers first)
- total_assets, cash, buying power, risk_status. Flag cash near 0 with margin in use — fully deployed in a correction is the headline risk.
- Compare `beta_weighted_dollar_delta` against total_assets: a book that is several multiples long in a correction is over-exposed; `playbook.hedge` says 25-50% of beta-weighted delta.

## SG positions
- `SG.*` codes (e.g. SG.Z74, SG.D05) come back unpriced by the USD risk tool: spot 0, beta null, dollar_delta 0, so beta-weighted delta EXCLUDES them. Report them separately in SGD and say the delta figure omits them; don't fold them in.
- A negative `cost_price` means cost already recovered — treat as a free/profit position, not a loss.

## Structure recognition
- Short call + long shares same underlying = covered call.
- Two legs same expiry, long put below short put = vertical credit spread; compute net credit and max loss (width − credit) and say whether it sits at max loss.
- Long call far OTM, tiny value, -80% or worse, no near path to strike = write-off candidate; salvage the residual.

## Output
- One block per position: verdict, P/L $ and %, stop/level, action.
- Then a short 'what I'd do, in order' list. End with a single-line verdict.

## Pending orders / "my order was cancelled"
- No moomoo MCP tool lists open orders or cancellations. `can_sell_qty` < `qty` on a position signals shares tied up in a pending order; flag it.
- Cron jobs here (daily snapshot, Simply Wall St digest) are read-only and never touch orders; confirm with cronjob_manage list before blaming them.
- To investigate a cancelled/missing order, read D:\hermes\terminal\audit.log and the inbox/ folder (staged tickets, rejected 'no' approvals), then ask Greg for ticker and time. Cancellations usually come from moomoo itself (expired day order, GTC cancelled) or a rejected ticket.
- If `get_market_regime` isn't in the toolset, build the regime from the watchlist-scan rules (VIX web search + SPY/QQQ quotes) and say so. Likewise if `get_portfolio_risk` is missing, skip beta-weighted delta and report concentration (% of total_assets per holding, SGD names implied from `market_val`) plus cash/margin/risk_status from `get_account_summary`.
- Earnings searches often return only estimates; label them "estimate", and say "unverified" when no date is found rather than guessing.

## Staging cancel/modify tickets
- propose.py supports: `cancel ORDER_ID|all` and `modify ORDER_ID PRICE [QTY]` (besides buy/sell). Get ORDER_ID from Greg or his `orders` output; I can't list orders. Greg approves with `approve ID` + y in broker.py; I never send.
- **Closing an option leg:** get live bid/ask with `get_option_quotes(option_codes=["US.GOOGL270115C355000"])`, then `propose.py sell <option code> QTY LIMIT --note "..."` with the limit at/near mid (inside bid-ask). State proceeds and realized loss from the same numbers (qty × 100 × limit; cost from `cost_price`). A closing trade adds no risk.
- **"Cancel all" is ambiguous:** it can mean discard staged tickets (nothing sent, just unapproved files in inbox/) or a `cancel all` ticket for live Moomoo orders. Ask which before staging. Warn that a live `cancel all` also pulls any just-approved resting orders (e.g. a staged closing sell), so sequence it deliberately.
- broker.py only loads new code on restart (use broker.bat; `broker.bat sim` for SIM).

## Impossible return targets ("get the account back to $X in N months")
- Compute the required % gain first (gap ÷ total assets) and the reward-to-risk it implies at the 1%/2% risk caps. If it needs concentrated or oversized bets, say plainly it can't be done inside the rules; don't build a levered play to chase it.
- Still deliver the useful part in the same reply: trims of broken/oversized names, the best-qualified setup with a wait level, and a realistic recovery horizon.
- Pre-open (US market closed): give trim plans with limits to be re-quoted at the open and stage tickets only when asked, noting the 60-minute expiry.

## Pitfalls
- Positions come back mixed-currency (USD and SGD in one list); keep SGD names separate.
- Don't net a spread's P/L into the underlying's P/L without labeling the structure.
