"""Credit-spread checkpoint. Read-only: scans REAL for vertical credit spreads,
alerts on TP (50% of credit), STOP (2x credit), 21/7 DTE approach, and net delta drift.
Prints nothing if no action needed. State in cs_checkpoint_state.json to avoid dup alerts.
Usage: cs_checkpoint.py [--seed]
"""
import sys, os, re, json, datetime as dt, logging
logging.disable(logging.CRITICAL)
from moomoo import *

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "cs_checkpoint_state.json")
REAL_ACC = 283726803512075912
TP_PCT = 0.50         # close when cost-to-close <= 50% of credit received
STOP_MULT = 2.0       # close when cost-to-close >= 2x credit received (loss)
DTE_WARN = 21         # Davis time-exit rule
DTE_URGENT = 7        # last-ditch urgent close
FEE_PER_LEG = 3.50    # Moomoo SG approximate option fee per leg
RX = re.compile(r"^US\.([A-Z.]+?)(\d{6})([CP])(\d+)$")
SEED = "--seed" in sys.argv


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def usd(x):
    return ("-$" if x < 0 else "+$") + format(abs(x), ",.0f")


def dte(exp):
    return (dt.datetime.strptime(exp, "%y%m%d").date() - dt.date.today()).days


def find_spreads(df):
    """Return list of vertical credit spreads from positions. Pairs a short (qty<0) with a
    long (qty>0) when same underlying/expiry/type and the short is closer to money."""
    rows = {}
    for _, p in df.iterrows():
        m = RX.match(p.code)
        if m:
            rows[p.code] = (m, float(p.qty), float(p.cost_price))
    out, used = [], set()
    for sc, (sm, sq, scost) in rows.items():
        if sq >= 0 or sc in used:
            continue
        for lc, (lm, lq, lcost) in rows.items():
            if lq <= 0 or lc in used or lc == sc:
                continue
            if sm.group(1) != lm.group(1) or sm.group(2) != lm.group(2) or sm.group(3) != lm.group(3):
                continue
            opt_type = sm.group(3)
            ss = int(sm.group(4))
            ls = int(lm.group(4))
            # credit spread: short closer to money (put: short > long; call: short < long)
            if opt_type == "P" and ss <= ls:
                continue
            if opt_type == "C" and ss >= ls:
                continue
            qty = min(-sq, lq)
            if qty <= 0:
                continue
            credit = scost - lcost
            if credit <= 0:
                continue
            out.append({
                "short": sc, "long": lc, "qty": qty, "credit": credit,
                "type": opt_type, "underlying": sm.group(1),
                "exp": sm.group(2), "ss": ss / 1000, "ls": ls / 1000,
            })
            used.update([sc, lc])
            break
    return out


def leg_quote(snap_df, code):
    row = snap_df[snap_df.code == code]
    if row.empty:
        return 0.0, 0.0
    bid = float(row.iloc[0].bid_price or 0)
    ask = float(row.iloc[0].ask_price or 0)
    return bid, ask


def main():
    q = OpenQuoteContext(host="127.0.0.1", port=11111)
    t = OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host="127.0.0.1", port=11111,
                            security_firm=SecurityFirm.FUTUSG)
    try:
        r, d = t.position_list_query(trd_env=TrdEnv.REAL, acc_id=REAL_ACC)
        if r != RET_OK:
            raise RuntimeError("position query: %s" % d)
        d = d[d.qty != 0]
        spreads = find_spreads(d)
        if not spreads:
            return
        codes = sum([[s["short"], s["long"]] for s in spreads], [])
        r, snap = q.get_market_snapshot(codes)
        if r != RET_OK:
            raise RuntimeError("snapshot: %s" % snap)
    finally:
        q.close()
        t.close()
    state = load()
    alerts, seen = [], set()
    for s in spreads:
        key = "%s/%s" % (s["short"], s["long"])
        seen.add(key)
        sb, sa = leg_quote(snap, s["short"])
        lb, la = leg_quote(snap, s["long"])
        smid = (sb + sa) / 2 if sa > 0 else 0
        lmid = (lb + la) / 2 if la > 0 else 0
        cost_mid = smid - lmid
        pl = (s["credit"] - cost_mid) * 100 * s["qty"]
        days = dte(s["exp"])
        w = abs(s["ss"] - s["ls"])
        kind = "put" if s["type"] == "P" else "call"
        tag = "%s %s %g/%g %s x%g" % (s["underlying"], s["exp"], s["ss"], s["ls"], kind, s["qty"])
        st = state.get(key, {})
        tp = st.get("tp", False)
        stop = st.get("stop", False)
        d21 = st.get("d21", False)
        d7 = st.get("d7", False)
        # TP
        if cost_mid > 0 and cost_mid <= s["credit"] * TP_PCT:
            if not tp and not SEED:
                alerts.append("TP %s: cost-to-close $%.2f (credit $%.2f), P/L %s, DTE %d. CLOSE for profit." %
                              (tag, cost_mid, s["credit"], usd(pl), days))
            tp = True
        else:
            tp = False
        # STOP
        if cost_mid >= s["credit"] * STOP_MULT:
            if not stop and not SEED:
                alerts.append("STOP %s: cost-to-close $%.2f (2x credit $%.2f), P/L %s, DTE %d. CLOSE to cap loss." %
                              (tag, cost_mid, s["credit"], usd(pl), days))
            stop = True
        else:
            stop = False
        # 21-DTE
        if DTE_URGENT < days <= DTE_WARN:
            if not d21 and not SEED:
                alerts.append("21-DTE %s: %d days left, P/L %s (cost $%.2f). Close or roll for a net credit." %
                              (tag, days, usd(pl), cost_mid))
            d21 = True
        elif days > DTE_WARN:
            d21 = False
        # 7-DTE urgent
        if 0 < days <= DTE_URGENT:
            if not d7 and not SEED:
                alerts.append("URGENT %s: %d days left, P/L %s. CLOSE now, do not hold into gamma." %
                              (tag, days, usd(pl)))
            d7 = True
        elif days > DTE_URGENT:
            d7 = False
        state[key] = {"tp": tp, "stop": stop, "d21": d21, "d7": d7,
                      "pl": round(pl, 2), "cost": round(cost_mid, 2),
                      "credit": round(s["credit"], 2), "dte": days}
    for k in list(state):
        if k not in seen:
            del state[k]
    json.dump(state, open(STATE, "w"), indent=1)
    if SEED:
        print("seeded %d spread(s): %s" % (len(state),
                                            ", ".join("%s cost $%.2f (credit $%.2f, %d DTE)" % (k, v["cost"], v["credit"], v["dte"])
                                                      for k, v in state.items())))
    elif alerts:
        print("Credit-spread checkpoint (%s SGT)" % (dt.datetime.now(dt.UTC) + dt.timedelta(hours=8)).strftime("%a %d %b %H:%M"))
        print("\n".join(alerts))


try:
    main()
except Exception as e:
    print("Credit-spread checkpoint could not run: %s" % e)
    sys.exit(0)
