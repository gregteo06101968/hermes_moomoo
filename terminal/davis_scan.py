"""Davis 15-min daily routine scanner for credit spreads AND iron condors.
Reads watchlist from davis_watchlist.txt (one ticker per line, # comments ok).
For each ticker:
  - compute daily %D(10,3,3) stochastic from 30 bars
  - overbought (%D > 80) -> BEAR_CALL candidate
  - oversold (%D < 20) -> BULL_PUT candidate
  - middle (35-65) + price mid-range + range < 15% -> IRON_CONDOR candidate
  - fetch ~45 DTE chain; pick short strikes at target delta beyond S/R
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
# directional (bull put / bear call) delta band, 30-delta anchor (Davis)
DIR_DELTA_LOW = 0.20
DIR_DELTA_HIGH = 0.35
DIR_MIN_DELTA = 0.17
# iron condor delta band, 16-20 delta per side (Davis)
IC_DELTA_LOW = 0.14
IC_DELTA_HIGH = 0.22
IC_MIN_DELTA = 0.10
STOCH_OVERBOUGHT = 80
STOCH_OVERSOLD = 20
STOCH_IC_LOW = 35
STOCH_IC_HIGH = 65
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
    r = q.get_option_expiration_date(code)
    if r[0] != RET_OK or r[1].empty:
        return None
    df = r[1]
    df = df[(df.option_expiry_date_distance >= TARGET_DTE_MIN) & (df.option_expiry_date_distance <= TARGET_DTE_MAX)]
    if df.empty:
        return None
    df = df.assign(diff=(df.option_expiry_date_distance - dte_target).abs()).sort_values("diff")
    return df.iloc[0].strike_time


def pick_short_leg(q, code, exp_str, opt_type, spot, delta_low, delta_high, side):
    """side: 'PUT' = below spot, 'CALL' = above spot. Returns {strike, delta, bid, ask, mid} or None."""
    r = q.get_option_chain(code, start=exp_str, end=exp_str, option_type=opt_type)
    if r[0] != RET_OK or r[1].empty:
        return None
    chain = r[1]
    if side == "PUT":
        near = chain[chain.strike_price < spot].sort_values("strike_price", ascending=False)
    else:
        near = chain[chain.strike_price > spot].sort_values("strike_price")
    if near.empty:
        return None
    picks = near.head(20)
    r2 = q.get_market_snapshot(picks.code.tolist())
    if r2[0] != RET_OK or r2[1].empty:
        return None
    snap = r2[1]
    delta_col = "option_delta" if "option_delta" in snap.columns else "delta"
    snap["abs_delta"] = snap[delta_col].abs()
    band = snap[(snap.abs_delta >= delta_low) & (snap.abs_delta <= delta_high)]
    target = (delta_low + delta_high) / 2
    if band.empty:
        best_row = snap.iloc[(snap.abs_delta - target).abs().argsort().iloc[0]]
    else:
        band = band.sort_values("abs_delta", ascending=False)
        best_row = band.iloc[len(band) // 2]
    strike = float(best_row.option_strike_price)
    d = float(best_row.abs_delta)
    bid = float(best_row.get("bid_price", 0) or 0)
    ask = float(best_row.get("ask_price", 0) or 0)
    mid = (bid + ask) / 2 if ask > 0 else 0
    return {"strike": strike, "delta": d, "bid": bid, "ask": ask, "mid": mid}


def main():
    tickers = load_watchlist()
    if not tickers:
        return
    q = OpenQuoteContext(host="127.0.0.1", port=11111)
    try:
        candidates = []
        for sym in tickers:
            code = "US." + sym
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
            support = min(lows[-30:])
            resistance = max(highs[-30:])
            range_pct = (resistance - support) / spot if spot else 0
            direction = None
            if pctD > STOCH_OVERBOUGHT:
                direction = "BEAR_CALL"
            elif pctD < STOCH_OVERSOLD:
                direction = "BULL_PUT"
            elif STOCH_IC_LOW <= pctD <= STOCH_IC_HIGH:
                pos = (spot - support) / (resistance - support) if resistance > support else 0.5
                # iron condor requires price in middle of range AND range is tight (<15% of spot)
                if 0.25 <= pos <= 0.75 and range_pct < 0.15:
                    direction = "IRON_CONDOR"
                else:
                    continue
            else:
                continue
            exp_str = pick_expiry(q, code, dte_target=45)
            if exp_str is None:
                continue
            if direction == "BEAR_CALL" and spot >= resistance * 0.995:
                candidates.append({"sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                                   "note": "SKIP: at 30-day high, no overhead resistance (breakout risk)"})
                continue
            if direction in ("BULL_PUT", "BEAR_CALL"):
                side = "PUT" if direction == "BULL_PUT" else "CALL"
                opt_type = OptionType.PUT if direction == "BULL_PUT" else OptionType.CALL
                leg = pick_short_leg(q, code, exp_str, opt_type, spot, DIR_DELTA_LOW, DIR_DELTA_HIGH, side)
                if leg is None:
                    continue
                if leg["delta"] < DIR_MIN_DELTA:
                    candidates.append({"sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                                       "note": "WAIT: short delta %.2f too low, credit will be thin" % leg["delta"]})
                    continue
                if direction == "BULL_PUT" and leg["strike"] > support:
                    structural = "CAUTION: short strike $%.0f ABOVE 30d support $%.0f" % (leg["strike"], support)
                elif direction == "BEAR_CALL" and leg["strike"] < resistance:
                    structural = "CAUTION: short strike $%.0f BELOW 30d resistance $%.0f" % (leg["strike"], resistance)
                else:
                    structural = "OK: beyond %s $%.0f" % ("support" if direction == "BULL_PUT" else "resistance",
                                                           support if direction == "BULL_PUT" else resistance)
                candidates.append({
                    "sym": sym, "direction": direction, "pctD": pctD, "spot": spot, "exp": exp_str,
                    "short_strike": leg["strike"], "delta": leg["delta"], "mid": leg["mid"],
                    "structural": structural, "note": "delta %.2f" % leg["delta"],
                })
            else:  # IRON_CONDOR: pick both put and call
                put_leg = pick_short_leg(q, code, exp_str, OptionType.PUT, spot, IC_DELTA_LOW, IC_DELTA_HIGH, "PUT")
                call_leg = pick_short_leg(q, code, exp_str, OptionType.CALL, spot, IC_DELTA_LOW, IC_DELTA_HIGH, "CALL")
                if put_leg is None or call_leg is None:
                    continue
                # sanity: both deltas should be well below 0.35 (not deep ITM/ATM) and above IC_MIN
                if (put_leg["delta"] > 0.35 or call_leg["delta"] > 0.35 or
                        put_leg["delta"] < IC_MIN_DELTA or call_leg["delta"] < IC_MIN_DELTA):
                    candidates.append({"sym": sym, "direction": direction, "pctD": pctD, "spot": spot,
                                       "note": "WAIT: deltas out of band (P %.2f / C %.2f, want 0.10-0.35)" % (put_leg["delta"], call_leg["delta"])})
                    continue
                zone_lo = put_leg["strike"]
                zone_hi = call_leg["strike"]
                zone_pct = (zone_hi - zone_lo) / spot if spot else 0
                total_mid = put_leg["mid"] + call_leg["mid"]
                candidates.append({
                    "sym": sym, "direction": direction, "pctD": pctD, "spot": spot, "exp": exp_str,
                    "put_strike": put_leg["strike"], "put_delta": put_leg["delta"], "put_mid": put_leg["mid"],
                    "call_strike": call_leg["strike"], "call_delta": call_leg["delta"], "call_mid": call_leg["mid"],
                    "total_mid": total_mid, "zone_lo": zone_lo, "zone_hi": zone_hi, "zone_pct": zone_pct,
                    "support": support, "resistance": resistance, "range_pct": range_pct,
                })
    finally:
        q.close()
    if not candidates:
        return
    state = load_state()
    today = dt.date.today().isoformat()
    lines = []
    new_state = {}
    for c in candidates:
        key = "%s/%s" % (c["sym"], c["direction"])
        new_state[key] = today
        if state.get(key) == today:
            continue
        if c["direction"] == "IRON_CONDOR" and "put_strike" in c:
            lines.append("- %s IRON_CONDOR: %%D %.0f, spot $%.2f (30d range $%.0f-$%.0f, %.0f%%), %s" % (
                c["sym"], c["pctD"], c["spot"], c["support"], c["resistance"], c["range_pct"] * 100, c["exp"]))
            lines.append("    short P $%.0f@%.2f mid $%.2f / short C $%.0f@%.2f mid $%.2f | total credit $%.2f | zone $%.0f-$%.0f (%.0f%% wide)" % (
                c["put_strike"], c["put_delta"], c["put_mid"],
                c["call_strike"], c["call_delta"], c["call_mid"],
                c["total_mid"], c["zone_lo"], c["zone_hi"], c["zone_pct"] * 100))
        elif "exp" not in c or "note" in c and c.get("note", "").startswith("WAIT"):
            lines.append("- %s %s: %%D %.0f, spot $%.2f - %s" % (c["sym"], c["direction"], c["pctD"], c["spot"], c.get("note", "")))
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
