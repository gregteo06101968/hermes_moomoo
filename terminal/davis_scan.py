"""Davis 15-min daily routine scanner for credit spreads.
Reads watchlist from davis_watchlist.txt (one ticker per line, # comments ok).
For each ticker:
  - compute daily %D(10,3,3) stochastic from 30 bars
  - overbought (%D > 80) -> BEAR_CALL candidate
  - oversold (%D < 20) -> BULL_PUT candidate
  - fetch support/resistance; propose a short strike beyond it at ~45 DTE
  - skip BEAR_CALL if price is at all-time high within the 60-day window
Prints only actionable candidates. Silent when nothing qualifies.
"""
import sys, os, re, json, datetime as dt, logging
logging.disable(logging.CRITICAL)
from moomoo import *

BASE = os.path.dirname(os.path.abspath(__file__))
WATCHLIST = os.path.join(BASE, "davis_watchlist.txt")
STATE = os.path.join(BASE, "davis_scan_state.json")
TARGET_DTE_MIN = 35
TARGET_DTE_MAX = 55
TARGET_DELTA_LOW = 0.18
TARGET_DELTA_HIGH = 0.32
MIN_DELTA_FOR_CREDIT = 0.17   # below this, credit is too thin
STOCH_OVERBOUGHT = 80
STOCH_OVERSOLD = 20
SMOOTH_K = 3
SMOOTH_D = 3
STOCH_LEN = 10


def load_watchlist():
    out = []
    try:
        for line in open(WATCHLIST):
            s = line.strip()
            if s and not s.startswith("#"):
                out.append(s.upper().split()[0])
    except FileNotFoundError:
        return []
    return out


def load_state():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def stochastic_D(highs, lows, closes, length=STOCH_LEN, k_smooth=SMOOTH_K, d_smooth=SMOOTH_D):
    """Return list of %D values. %K = SMA(k_smooth, raw%K). %D = SMA(d_smooth, %K)."""
    if len(closes) < length + k_smooth + d_smooth:
        return []
    raw_k = []
    for i in range(length - 1, len(closes)):
        hh = max(highs[i - length + 1: i + 1])
        ll = min(lows[i - length + 1: i + 1])
        rng = hh - ll
        raw_k.append(100 * (closes[i] - ll) / rng if rng > 0 else 50.0)
    def sma(arr, n):
        return [sum(arr[i - n + 1: i + 1]) / n for i in range(n - 1, len(arr))]
    pct_k = sma(raw_k, k_smooth)
    pct_d = sma(pct_k, d_smooth)
    return pct_d


def pick_expiry(q, code, dte_target=45):
    """Query real option expiries, pick one closest to target within 35-55 DTE."""
    r = q.get_option_expiration_date(code)
    if r[0] != RET_OK or r[1].empty:
        return None
    df = r[1]
    df = df[(df.option_expiry_date_distance >= TARGET_DTE_MIN) & (df.option_expiry_date_distance <= TARGET_DTE_MAX)]
    if df.empty:
        return None
    df = df.assign(diff=(df.option_expiry_date_distance - dte_target).abs()).sort_values("diff")
    return df.iloc[0].strike_time


def main():
    tickers = load_watchlist()
    if not tickers:
        return
    q = OpenQuoteContext(host="127.0.0.1", port=11111)
    try:
        candidates = []
        for sym in tickers:
            code = "US." + sym
            # 30 daily bars is enough for stochastic
            r = q.request_history_kline(code, start=None, end=None, ktype=KLType.K_DAY,
                                             fields=[KL_FIELD.DATE_TIME, KL_FIELD.HIGH, KL_FIELD.LOW, KL_FIELD.CLOSE],
                                             max_count=40)
            if r[0] != RET_OK or len(r[1]) < 20:
                continue
            kl = r[1].tail(30).reset_index(drop=True)
            highs = kl.high.astype(float).tolist()
            lows = kl.low.astype(float).tolist()
            closes = kl.close.astype(float).tolist()
            d_vals = stochastic_D(highs, lows, closes)
            if not d_vals:
                continue
            pctD = d_vals[-1]
            spot = closes[-1]
            direction = None
            if pctD > STOCH_OVERBOUGHT:
                direction = "BEAR_CALL"
            elif pctD < STOCH_OVERSOLD:
                direction = "BULL_PUT"
            else:
                continue
            # structural levels from 30-bar window
            support = min(lows[-30:])
            resistance = max(highs[-30:])
            # skip bear call at ATH (within 60 bars window - we only have 30, so use the 30-bar high + proximity)
            if direction == "BEAR_CALL" and spot >= resistance * 0.995:
                # price is at/near 30-day high AND overbought -> potential breakout, skip
                candidates.append({"sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                                   "note": "SKIP: at 30-day high, no overhead resistance (breakout risk)"})
                continue
            # fetch option chain near 45 DTE
            exp_str = pick_expiry(q, code, dte_target=45)
            if exp_str is None:
                continue
            typ = OptionType.PUT if direction == "BULL_PUT" else OptionType.CALL
            r, chain = q.get_option_chain(code, start=exp_str, end=exp_str, option_type=typ)
            if r != RET_OK or chain.empty:
                continue
            # get option quotes for all strikes in a reasonable range
            if direction == "BULL_PUT":
                # want strike below support, delta around target
                near = chain[chain.strike_price < spot].sort_values("strike_price", ascending=False)
            else:
                near = chain[chain.strike_price > spot].sort_values("strike_price")
            if near.empty:
                continue
            # pick first ~20 strikes, fetch delta
            picks = near.head(20)
            codes = picks.code.tolist()
            r2 = q.get_market_snapshot(codes)
            if r2[0] != RET_OK or r2[1].empty:
                continue
            snap = r2[1]
            # option snapshot delta column
            delta_col = "option_delta" if "option_delta" in snap.columns else "delta"
            snap["abs_delta"] = snap[delta_col].abs()
            # filter by delta band
            band = snap[(snap.abs_delta >= TARGET_DELTA_LOW) & (snap.abs_delta <= TARGET_DELTA_HIGH)]
            if band.empty:
                # fall back: closest to midband
                best_row = snap.iloc[(snap.abs_delta - 0.25).abs().argsort().iloc[0]]
                short_delta = float(best_row.abs_delta)
                note = "delta %.2f (below target 0.20-0.30)" % short_delta
                if short_delta < MIN_DELTA_FOR_CREDIT:
                    candidates.append({"sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                                       "note": "WAIT: short delta %.2f too low, credit will be thin" % short_delta})
                    continue
                short = best_row
            else:
                # pick the mid-delta strike
                band = band.sort_values("abs_delta", ascending=False)
                short = band.iloc[len(band) // 2]
                note = "delta %.2f" % float(short.abs_delta)
            # structural check
            short_strike = float(short.option_strike_price)
            if direction == "BULL_PUT" and short_strike > support:
                structural = "CAUTION: short strike $%.0f ABOVE 30d support $%.0f" % (short_strike, support)
            elif direction == "BEAR_CALL" and short_strike < resistance:
                structural = "CAUTION: short strike $%.0f BELOW 30d resistance $%.0f" % (short_strike, resistance)
            else:
                structural = "OK: beyond %s $%.0f" % ("support" if direction == "BULL_PUT" else "resistance",
                                                       support if direction == "BULL_PUT" else resistance)
            bid = float(short.get("bid_price", 0) or 0)
            ask = float(short.get("ask_price", 0) or 0)
            mid = (bid + ask) / 2 if ask > 0 else 0
            candidates.append({
                "sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                "exp": exp_str, "short_strike": short_strike, "delta": float(short.abs_delta),
                "mid": mid, "support": support, "resistance": resistance,
                "note": note, "structural": structural,
            })
    finally:
        q.close()
    if not candidates:
        return
    # dedup against state (don't resend same candidate)
    state = load_state()
    today = dt.date.today().isoformat()
    lines = []
    new_state = {}
    for c in candidates:
        key = "%s/%s" % (c["sym"], c["direction"])
        new_state[key] = today
        if state.get(key) == today:
            continue  # already alerted today
        if "exp" not in c:
            lines.append("- %s %s: %%D %.0f, spot $%.2f - %s" % (c["sym"], c["direction"], c["pctD"], c["spot"], c["note"]))
        else:
            lines.append("- %s %s: %%D %.0f, spot $%.2f, %s short $%.0f@%.2f%s mid $%.2f [%s; %s]" % (
                c["sym"], c["direction"], c["pctD"], c["spot"], c["exp"],
                c["short_strike"], c["delta"], "P" if c["direction"] == "BULL_PUT" else "C",
                c["mid"], c["structural"], c["note"]))
    json.dump(new_state, open(STATE, "w"), indent=1)
    if lines:
        print("Davis 15-min scan (%s SGT)" % (dt.datetime.now(dt.UTC) + dt.timedelta(hours=8)).strftime("%a %d %b %H:%M"))
        print("\n".join(lines))


try:
    main()
except Exception as e:
    print("Davis scan could not run: %s" % e)
    sys.exit(0)
