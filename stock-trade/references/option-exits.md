# Option exits when also selling the shares

## Covered -> naked
If Greg sells the shares under a short call, the call becomes naked: no upside hedge, uncapped loss above the strike, margin locked. Buy the short call back BEFORE selling the shares.

## Remaining-premium math
- Banked = credit received − current mid.
- Max additional = current mid, only if it expires worthless.
- Per contract ×100. Present 'already banked X%' — at +70% only ~30% of the credit is left to chase, not 'full premium'.

## Naked short-call margin (standard CBOE formula; broker sets actual)
margin = max( 20% × underlying − OTM_amount + premium,  10% × underlying + premium )
Example: 100-share underlying at 97, strike 170 -> 20% rule negative, 10% rule ≈ $1.1k locked.

## Short call payoff at expiry (sign-convention pitfall)
P/L_at_expiry = premium_received − max(0, spot − strike), ×100 per contract.
Above the strike every $1 costs $100/contract. Do NOT add the residual value to the payoff — that flips a loss into a fake gain. Sanity check: a short call must LOSE as the stock rises above the strike.

## Verdict rules
- Do not hold a naked short call through a correction to harvest a small residual premium; close it with the shares.
- If he keeps part of the position (partial exit), keep the call covered against those shares — never naked.
