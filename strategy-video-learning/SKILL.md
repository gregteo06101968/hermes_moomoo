---
name: strategy-video-learning
description: Use when Greg sends a strategy video or says learn this.
version: 1.1.0
metadata:
  hermes:
    tags: [trading, youtube, skills, options]
    related_skills: [long-call-entry, credit-spread-income, range-income, bearish-hedge, stock-trade]
---

# Learning from strategy videos

Greg feeds options and trading videos to upgrade his skills. The output is a patched skill, not a summary. Videos give claims, not evidence: treat every rule as an unverified hypothesis.

## Procedure

1. **Read the whole transcript.** The attached context is head + tail only; the middle is omitted. The saved file holds the transcript as one very long line, so `read_file` truncates it. Slice it in Python instead (`open(path).read()`, find a phrase near the cut, print 12-15k chars at a time) until head and tail are joined. The fetch itself can stop near ~20k chars; if the end of the video is missing, say so and don't invent it.
2. **Load the skill(s) the video touches** with `skill_view` (long-call-entry, credit-spread-income, range-income, bearish-hedge, stock-trade). Skills hold Greg's rules table. Videos get compared against it.
3. **Build a comparison:** what the video says, what our skill says now, and a proposal per row: add / keep ours / conflict. Flag conflicts explicitly.
4. **Decide whether to apply or propose:**
   - Only a URL (no instruction): summarize + comparison table + proposed patch, then ask. Don't patch yet.
   - "learn this", "add to our skill", "apply the patch": patch immediately after reading the full transcript.
   - "change ours to video" or "raise the cap to X": the scope is ambiguous. Ask with one `clarify` call listing the specific rows (allocation cap, regime gating, per-trade cap, structures). If the question is cancelled, apply only the safe notes and say which rules were left alone. Apply a rule change only for rows Greg names or confirms.
   - **Mindset / psychology video** (no strategy rules) or "add this to my soul": the target is `SOUL.md` at `$HERMES_HOME` (`C:\Users\gregteo\AppData\Local\hermes\SOUL.md`), not a trading skill. Read it first, then append one short "Mindset" block of imperative bullets (risk first, losses and streaks expected, ~100-trade view, plan before entry and execute it, cut losers at the planned level, flag deviations, no predictions). Keep it brief because it is injected every turn, add no new limits, leave the hard limits untouched, and say it takes effect next session.
5. **Patch in place.** Bump the version. Put new material in a clearly labelled notes section marked unverified, and move a rule into the rules table only when Greg adopts it. Note the video's own caveats (bull-market backtests, tastytrade studies, small samples).
6. **When a later video corrects an earlier note, edit the earlier sentence** rather than appending a contradiction.
7. **Consistency pass after a rule change.** Search all trading skills (`search_files` on the old value, e.g. `10% of`, `Size ×`, `bear regime`) so no skill still carries the old rule. If a skill Greg didn't name still carries the old rule (stock-trade, bearish-hedge, options-review gate by regime), say so and ask. Don't change it silently.
8. **Verify:** `search_files` on `^version:|^## ` for the skill, and grep the old strings. Report what changed, what was left alone, and any fit problem on the ~$11k account.

## Hard limits no video overrides

- VIX ≥ 30: no new bullish positions. Hedges, trims, bear spreads and closing trades stay allowed.
- Defined risk only: no naked short legs (e.g. put ratio spreads), no stop moved further away.
- Never size up to recover a loss. Keep recommend-only: never place, modify or cancel orders.
- Video sizing is in different units (buying power, 50% total allocation, 1-5% per trade). Convert before comparing, and check what the rule means in dollars for Greg's account (2% ≈ $220).

## Style

Greg wants numbers first, short tables, one-line verdict. Always say what a rule change does in practice on his account (e.g. a per-trade cap is what blocks SPY/QQQ spreads, not the total-allocation cap).
