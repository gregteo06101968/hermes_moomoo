"""Long-call -40% checkpoint. Read-only: scans SIM and REAL for long calls / call spreads.
Prints a message ONLY when something needs attention (new crossing of -40% or +50%, or 60 days to expiry);
prints nothing otherwise. State in lc_checkpoint_state.json so a flagged position is not repeated.
Usage: lc_checkpoint.py [--seed]   (--seed records everything currently flagged as already acknowledged)
"""
import sys, os, re, json, datetime as dt, logging
logging.disable(logging.CRITICAL)
from moomoo import *

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "lc_checkpoint_state.json")
REAL_ACC = 283726803512075912
THRESH = -40.0
TP_THRESH = 50.0      # take-profit checkpoint: close half at +50% (skill rule), all by +60%
# fill-price overrides where the paper account's cost column is wrong (entry prices Greg actually got)
COST_OVERRIDE = {"SIM": {"US.AMZN270617C250000": 33.20, "US.AMZN270617C290000": 15.60}}
RX = re.compile(r"^US\.([A-Z.]+?)(\d{6})([CP])(\d+)$")
SEED = "--seed" in sys.argv


def load():
    try:
        return json.load(open(STATE))
    except Exception:
        return {}


def positions(t, env, acc=None):
    kw = dict(trd_env=env)
    if acc:
        kw["acc_id"] = acc
    r, d = t.position_list_query(**kw)
    if r != RET_OK:
        raise RuntimeError("%s position query: %s" % (env, d))
    return d[d.qty != 0]


def usd(x):
    return ("-$" if x < 0 else "+$") + format(abs(x), ",.0f")


def dte(exp):
    return (dt.datetime.strptime(exp, "%y%m%d").date() - dt.date.today()).days


def items(label, d):
    """Return [(key, desc, cost, value, qty, dte, expiry_str)] for long calls and call spreads."""
    ov = COST_OVERRIDE.get(label, {})
    rows = {}
    for _, p in d.iterrows():
        m = RX.match(p.code)
        if m and m.group(3) == "C":
            rows[p.code] = (m, float(p.qty), float(ov.get(p.code, p.cost_price)), float(p.nominal_price))
    out, used = [], set()
    for lc, (lm, lq, lcost, lval) in rows.items():
        if lq <= 0:
            continue
        for sc, (sm, sq, scost, sval) in rows.items():
            if sq < 0 and sm.group(1) == lm.group(1) and sm.group(2) == lm.group(2) \
                    and int(sm.group(4)) > int(lm.group(4)) and -sq >= lq and sc not in used:
                cost, val = lcost - scost, lval - sval
                out.append(("%s:%s|%s" % (label, lc, sc),
                            "%s %s %s/%s call spread x%g" % (lm.group(1), lm.group(2), int(lm.group(4)) / 1000, int(sm.group(4)) / 1000, lq),
                            cost, val, lq, dte(lm.group(2)), lm.group(2)))
                used.update([lc, sc])
                break
    for lc, (lm, lq, lcost, lval) in rows.items():
        if lq > 0 and lc not in used:
            out.append(("%s:%s" % (label, lc),
                        "%s %s $%g call x%g" % (lm.group(1), lm.group(2), int(lm.group(4)) / 1000, lq),
                        lcost, lval, lq, dte(lm.group(2)), lm.group(2)))
    return out


def main():
    t = OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host="127.0.0.1", port=11111, security_firm=SecurityFirm.FUTUSG)
    try:
        allitems = []
        for label, env, acc in (("SIM", TrdEnv.SIMULATE, None), ("REAL", TrdEnv.REAL, REAL_ACC)):
            allitems += items(label, positions(t, env, acc))
    finally:
        t.close()
    state = load()
    alerts, seen = [], set()
    for key, desc, cost, val, q, d, exp in allitems:
        seen.add(key)
        if cost <= 0:
            continue
        pl = (val - cost) / cost * 100
        st = state.get(key, {})
        flagged, d60 = st.get("flagged", False), st.get("dte60", False)
        tp = st.get("tp", False)
        if pl <= THRESH:
            if not flagged:
                if not SEED:
                    alerts.append("CHECKPOINT %s %s: value %.2f vs cost %.2f = %.0f%% (%s), %d days to expiry. "
                                  "Sell or hold with a thesis? Reply and I will review." % (key.split(":")[0], desc, val, cost, pl, usd((val - cost) * 100 * q), d))
                flagged = True
        else:
            flagged = False
        if pl >= TP_THRESH:
            if not tp:
                if not SEED:
                    half = " Close half (%g of %g contracts) and trail the rest, or all at +60%%." % (q // 2, q) if q >= 2 else " Single contract: all-or-nothing, decide on a trigger."
                    alerts.append("TAKE-PROFIT %s %s: value %.2f vs cost %.2f = +%.0f%% (%s), %d days to expiry.%s" % (key.split(":")[0], desc, val, cost, pl, usd((val - cost) * 100 * q), d, half))
                tp = True
        else:
            tp = False
        if d <= 60 and not d60:
            if not SEED and pl <= THRESH:
                alerts.append("REVIEW DATE %s %s: %d days to expiry, now %.0f%%. Time-exit rule applies: close or roll." % (key.split(":")[0], desc, d, pl))
            d60 = True
        elif d > 60:
            d60 = False
        state[key] = {"flagged": flagged, "tp": tp, "dte60": d60, "last_pl": round(pl, 1)}
    for k in list(state):
        if k not in seen:
            del state[k]            # position closed
    json.dump(state, open(STATE, "w"), indent=1)
    if SEED:
        print("seeded %d positions: %s" % (len(state), ", ".join("%s %.0f%%" % (k, v["last_pl"]) for k, v in state.items())))
    elif alerts:
        print("Long-call checkpoint (%s SGT)" % (dt.datetime.now(dt.UTC) + dt.timedelta(hours=8)).strftime("%a %d %b %H:%M"))
        print("\n".join(alerts))


try:
    main()
except Exception as e:
    print("Long-call checkpoint could not run: %s" % e)
    sys.exit(0)
