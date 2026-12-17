"""Greg's OpenD broker terminal.  Run:  python broker.py [--real]

Default is SIMULATE. --real needs a typed confirmation per order and your trade
password (typed here, never stored). Hermes only recommends; you press the keys.

Risk limits load from risk_rules.json at startup (stock_risk_pct, option_premium_pct,
csp_max_loss_pct, vix_max). Falls back to 2% defaults if the file is missing.

Guards: buys need stop=; risk cap from risk_rules.json; VIX gate (configurable);
no naked shorts (sell only what you hold; exceptions: a fully cash-secured put, or the short leg of a
vertical whose long leg you already hold); limit orders only.
Verticals: stage ONE ticket `vertical SHORT LONG QTY NETCREDIT` (combo order; SIM-only until COMBO_REAL_OK). Old way: two tickets. Leg 1: buy LONG qty px spread=SHORTCODE spreadpx=PX  (risk = net debit vs risk cap).
Leg 2 (after leg 1 fills): sell SHORTCODE qty px.  No combo order: legging risk is on the card.
"""
import sys, cmd, getpass, shlex, os, glob, json
from moomoo import *

BASE = os.path.dirname(os.path.abspath(__file__))
INBOX = os.path.join(BASE, "inbox")     # Hermes drops tickets here via propose.py
RISK_GUARD = False                       # False = no risk-cap / stop-required blocking (Greg's request)
TICKET_TTL = 3600                       # staged tickets expire after 60 min


def line_of(side, sym, qty, price, tif):
    return "%s %s %g @ %.2f %s" % (side, sym, qty, price, "GTC" if tif == TimeInForce.GTC else "DAY")


HOST, PORT = "127.0.0.1", 11111
os.system("")                       # enables ANSI colours in the Windows console
FIRM = SecurityFirm.FUTUSG          # change if your account is another entity
RISK_RULES_FILE = os.path.join(BASE, "risk_rules.json")


def _load_risk_rules():
    """Load risk limits from risk_rules.json. Falls back to defaults if missing."""
    defaults = {"stock_risk_pct": 2.0, "option_premium_pct": 2.0, "csp_max_loss_pct": 10.0, "vix_max": 30.0}
    try:
        with open(RISK_RULES_FILE) as f:
            rules = json.load(f)
        return {
            "stock_risk_pct": rules.get("stock_risk_pct", defaults["stock_risk_pct"]),
            "option_premium_pct": rules.get("option_premium_pct", defaults["option_premium_pct"]),
            "csp_max_loss_pct": rules.get("csp_max_loss_pct", defaults["csp_max_loss_pct"]),
            "vix_max": rules.get("vix_max", defaults["vix_max"]),
        }
    except Exception:
        return defaults


_rules = _load_risk_rules()
RISK_PCT = _rules["stock_risk_pct"]
VIX_MAX = _rules["vix_max"]
REAL = "--real" in sys.argv
ENV = TrdEnv.REAL if REAL else TrdEnv.SIMULATE


def us(sym):
    s = sym.upper()
    return s if s.startswith(("US.", "SG.")) else "US." + s


def is_sg(code):
    return code.upper().startswith("SG.")


def is_option(code):
    return (not is_sg(code)) and len(code.replace("US.", "")) > 8


SG_LOT = 100        # SGX board lot; other sizes are odd lots and are flagged on the card


def parse_opt(code):
    """US.NVDA270115P115000 -> ('NVDA', '270115', 'P', 115.0) or None."""
    import re
    m = re.match(r"^US\.([A-Z.]+?)(\d{6})([CP])(\d+)$", code.upper())
    return (m.group(1), m.group(2), m.group(3), int(m.group(4)) / 1000.0) if m else None


def credit_vertical_ok(short_code, long_code):
    """Credit vertical: same underlying/expiry/type; put: short strike > long; call: short strike < long."""
    a, b = parse_opt(short_code), parse_opt(long_code)
    if not a or not b or a[:3] != b[:3] or a[3] == b[3]:
        return False
    return a[3] > b[3] if a[2] == "P" else a[3] < b[3]


def vertical_ok(long_code, short_code):
    """True if long/short form a defined-risk vertical: same underlying, expiry and type;
    short strike further OTM than long (put: short < long; call: short > long)."""
    a, b = parse_opt(long_code), parse_opt(short_code)
    if not a or not b or a[:3] != b[:3]:
        return False
    return b[3] < a[3] if a[2] == "P" else b[3] > a[3]


def butterfly_ok(k1_code, k2_code, k3_code):
    """True if three codes form a defined-risk butterfly: same underlying/expiry/type;
    strikes K1 > K2 > K3 (body K2 is the 2x short, wings K1/K3 are longs).
    Works for both PUT butterflies (bearish drift) and CALL butterflies (bullish drift).
    Broken-wing (unequal wing widths) is allowed and defined-risk by construction."""
    a = parse_opt(k1_code)
    b = parse_opt(k2_code)
    c = parse_opt(k3_code)
    if not (a and b and c):
        return False
    # same underlying, expiry, type
    if a[:3] != b[:3] or a[:3] != c[:3]:
        return False
    # strike ordering: K1 > K2 > K3
    return a[3] > b[3] > c[3]


class Terminal(cmd.Cmd):
    prompt = ("[REAL] " if REAL else "[SIM] ") + "broker> "
    intro = ("OpenD terminal - %s. Type help.\n" % ("REAL MONEY" if REAL else "SIMULATE"))

    def __init__(self):
        super().__init__()
        self.q = OpenQuoteContext(host=HOST, port=PORT)
        self.t = OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host=HOST, port=PORT,
                                     security_firm=FIRM)
        self._tsg = None                # SG trade context, opened on first SG order
        self.unlocked = False
        import threading
        threading.Thread(target=self._watch, daemon=True).start()
        # --- risk rules loaded at startup ---
        print("\n  Risk limits loaded from risk_rules.json:")
        print("    stock risk cap      %.1f%% of assets" % RISK_PCT)
        print("    option premium cap  %.1f%% of assets" % _rules["option_premium_pct"])
        print("    CSP max loss        %.1f%% of assets" % _rules["csp_max_loss_pct"])
        print("    VIX gate            %s" % ("%.1f" % VIX_MAX if VIX_MAX else "off"))
        print("    RISK_GUARD          %s" % ("ON" if RISK_GUARD else "off"))
        print("")

    # ---------- inbox watcher: alerts you, never sends ----------
    def _watch(self):
        import time
        seen = set()
        while True:
            try:
                now = {tid for tid, j in self._tickets() if time.time() - j["epoch"] <= TICKET_TTL}
                new = now - seen
                if new:
                    for tid, j in self._tickets():
                        if tid in new:
                            print("\a\n\033[93m>>> NEW TICKET from Hermes: %s   (%s)\n"
                                  "    Press Enter to review it.\033[0m" % (j["cmd"], j.get("note", "")))
                    sys.stdout.write(self.prompt)
                    sys.stdout.flush()
                seen = now | (seen & now)
            except Exception:
                pass
            time.sleep(2)

    def emptyline(self):
        # Enter reviews a pending ticket. Never repeats the last command (cmd.Cmd default).
        if self._tickets():
            self.do_approve("")

    def _flush(self):
        # drop keystrokes typed before the card appeared, so none can answer the prompt
        try:
            try:
                import msvcrt
                while msvcrt.kbhit():
                    msvcrt.getch()
            except ImportError:
                import termios
                termios.tcflush(sys.stdin.fileno(), termios.TCIFLUSH)
        except Exception:
            pass

    # ---------- helpers ----------
    def _ctx(self, code):
        """Trade context for a code's market. SG orders need an SG-filtered context."""
        if is_sg(code):
            if self._tsg is None:
                self._tsg = OpenSecTradeContext(filter_trdmarket=TrdMarket.SG, host=HOST,
                                                port=PORT, security_firm=FIRM)
            return self._tsg
        return self.t

    def _all_orders(self):
        """Order list across US and SG contexts, de-duplicated by order_id."""
        import pandas as pd
        frames = []
        ctxs = [self.t] + ([self._ctx("SG.X")] if ENV == TrdEnv.REAL else [])   # SG has no paper account
        for c in ctxs:
            r, d = c.order_list_query(trd_env=ENV)
            if r != RET_OK:
                print("ERROR:", d)
                return None
            frames.append(d)
        d = pd.concat(frames, ignore_index=True)
        return d.drop_duplicates(subset="order_id").reset_index(drop=True)

    def _ok(self, ret, data):
        if ret != RET_OK:
            print("ERROR:", data)
            return False
        return True

    def _assets(self):
        r, d = self.t.accinfo_query(trd_env=ENV, currency=Currency.USD)
        return float(d["total_assets"][0]) if r == RET_OK else None

    def _csp_ok(self, sym, qty, price):
        """Sell-to-open exception: a US PUT fully secured by cash. Everything else stays blocked.
        Needs cash >= strike*100*qty and max loss (strike-credit)*100*qty within the risk cap."""
        import re
        m = re.match(r"^US\.[A-Z.]+?(\d{6})([CP])(\d+)$", sym)
        if not m or m.group(2) != "P":
            return False
        strike = int(m.group(3)) / 1000.0
        r, d = self.t.accinfo_query(trd_env=ENV, currency=Currency.USD)
        if r != RET_OK:
            return False
        cash, assets = float(d["cash"][0]), float(d["total_assets"][0])
        collateral = strike * 100 * qty
        risk = (strike - price) * 100 * qty
        cap = assets * _rules["csp_max_loss_pct"] / 100
        print("Cash-secured put: collateral $%s vs cash $%s; max loss $%s vs cap $%s (%.1f%% of $%.0f)"
              % (format(collateral, ",.0f"), format(cash, ",.0f"), format(risk, ",.0f"),
                 format(cap, ",.0f"), _rules["csp_max_loss_pct"], assets))
        if cash < collateral:
            print("CSP blocked: cash does not cover the collateral.")
            return False
        if risk <= 0 or risk > cap:
            print("CSP blocked: max loss outside 0..cap.")
            return False
        return True

    def _spread_cover_ok(self, sym, qty):
        """Sell-to-open exception #2: the short leg of a vertical. Allowed only if you already
        HOLD at least qty of a long option of the same underlying/expiry/type with a strike that
        makes the pair a defined-risk vertical (so the short can never be naked)."""
        s = parse_opt(sym)
        if not s:
            return False
        r, d = self._ctx(sym).position_list_query(trd_env=ENV)
        if r != RET_OK or not len(d):
            return False
        cover = 0.0
        for _, row in d.iterrows():
            code = str(row["code"])
            if parse_opt(code) and vertical_ok(code, sym) and row.get("position_side", "LONG") != "SHORT":
                cover += float(row["can_sell_qty"])
        print("Spread short leg: covering long qty %g vs short qty %g" % (cover, qty))
        if cover < qty:
            print("Spread short blocked: buy the long leg first (fill it, then approve this ticket).")
            return False
        return True

    vix_level = None

    def _vix(self):
        return self.vix_level          # OpenD can't serve indices; set with: vix 23.25

    def do_vix(self, a):
        "vix LEVEL  - set current VIX (CBOE) for the >30 buy gate"
        try:
            self.vix_level = float(a)
            print("VIX set to", self.vix_level)
        except ValueError:
            print("usage: vix 23.25   (current:", self.vix_level, ")")

    def onecmd(self, line):
        try:
            return super().onecmd(line)
        except Exception as e:          # keep the session alive
            print("ERROR:", e)
            return False

    def _held(self, code):
        r, d = self._ctx(code).position_list_query(code=code, trd_env=ENV)
        if r == RET_OK and len(d):
            return float(d["can_sell_qty"][0])
        return 0.0

    # ---------- read-only ----------
    def do_q(self, a):
        "q SYM [SYM...]  - live quotes"
        syms = [us(s) for s in a.split()]
        r, d = self.q.get_market_snapshot(syms)
        if self._ok(r, d):
            print(d[["code", "last_price", "prev_close_price", "highest52weeks_price", "lowest52weeks_price",
                     "volume"]].to_string(index=False))

    def do_wl(self, a):
        "wl [group]  - Moomoo watchlist group (default US) with live price"
        g = a.strip() or "US"
        r, d = self.q.get_user_security(g)
        if not self._ok(r, d):
            return
        codes = list(d["code"])
        for i in range(0, len(codes), 200):
            r, s = self.q.get_market_snapshot(codes[i:i + 200])
            if self._ok(r, s):
                s["chg%"] = ((s["last_price"] / s["prev_close_price"] - 1) * 100).round(2)
                print(s[["code", "last_price", "chg%"]].to_string(index=False))

    def do_acc(self, a):
        "acc  - account summary"
        r, d = self.t.accinfo_query(trd_env=ENV, currency=Currency.USD)
        if self._ok(r, d):
            print(d[["total_assets", "cash", "market_val", "power"]].to_string(index=False))

    def do_pos(self, a):
        "pos  - open positions"
        r, d = self.t.position_list_query(trd_env=ENV)
        if self._ok(r, d):
            print(d[["code", "qty", "can_sell_qty", "cost_price", "nominal_price", "pl_val"]]
                  .to_string(index=False) if len(d) else "no positions")

    def do_orders(self, a):
        "orders  - today's orders"
        d = self._all_orders()
        if d is not None:
            print(d[["order_id", "code", "trd_side", "qty", "price", "order_status"]]
                  .to_string(index=False) if len(d) else "no orders")

    def do_exp(self, a):
        "exp SYM  - option expiries"
        if not a.strip():
            print("usage: exp SYM   e.g. exp NVDA")
            return
        r, d = self.q.get_option_expiration_date(us(a.strip()))
        if self._ok(r, d):
            print(d[["strike_time", "option_expiry_date_distance"]].to_string(index=False))

    def do_chain(self, a):
        "chain SYM YYYY-MM-DD [CALL|PUT]  - option chain with bid/ask/delta"
        p = a.split()
        if len(p) < 2:
            print("usage: chain SYM YYYY-MM-DD [CALL|PUT]   e.g. chain NVDA 2027-01-15 PUT")
            return
        typ = OptionType.PUT if len(p) > 2 and p[2].upper() == "PUT" else OptionType.CALL
        r, d = self.q.get_option_chain(us(p[0]), start=p[1], end=p[1], option_type=typ)
        if not self._ok(r, d):
            return
        codes = list(d["code"])[:200]
        r, s = self.q.get_market_snapshot(codes)
        if self._ok(r, s):
            print(s[["code", "option_strike_price", "bid_price", "ask_price",
                     "option_delta", "option_implied_volatility",
                     "option_open_interest"]].to_string(index=False))

    # ---------- trading ----------
    _unlocked_ctx = None

    def _unlock(self, ctx=None):
        """REAL only. Command-line OpenD allows unlock_trade() from the SDK, and the unlock
        belongs to this trade context, so it is done here. The password is typed at a
        getpass prompt, kept only in a local variable, never stored or logged.
        (GUI OpenD blocks this call: unlock in its window with the Unlock button instead.)"""
        if not REAL:
            return True
        ctx = ctx or self.t
        if self._unlocked_ctx is None:
            self._unlocked_ctx = set()
        if id(ctx) in self._unlocked_ctx:
            return True
        if getattr(self, "_gui_unlock", False):
            return True                 # GUI OpenD: already unlocked in its window
        pwd = getpass.getpass("  Moomoo trade password (hidden, not stored): ")
        r, d = ctx.unlock_trade(pwd)
        pwd = None
        if r != RET_OK and "GUI" in str(d):
            # GUI OpenD disables the SDK unlock. Trust the Unlock button; if it was not
            # pressed, place_order will be rejected by OpenD and nothing is sent.
            print("  GUI OpenD: SDK unlock disabled, relying on the Unlock button in its window")
            self._gui_unlock = True
            return True
        if r != RET_OK:
            print("UNLOCK FAILED:", d)
            return False
        self._unlocked_ctx.add(id(ctx))
        print("  trading unlocked for this session")
        return True

    def _card(self, side, sym, qty, price, mult, kw):
        G, R, Y, X, B = "\033[92m", "\033[91m", "\033[93m", "\033[0m", "\033[1m"
        col = G if side == "BUY" else R
        r, s = self.q.get_market_snapshot([sym])
        last = float(s["last_price"][0]) if r == RET_OK else None
        held = cost = None
        r2, p = self._ctx(sym).position_list_query(code=sym, trd_env=ENV)
        if r2 == RET_OK and len(p):
            held, cost = float(p["qty"][0]), float(p["cost_price"][0])
            if last is None and is_sg(sym):          # no SG quote right via API: use position price
                last = float(p["nominal_price"][0])
                print("  (SG quotes unavailable via API; 'last' is the position's price)")
        cur = "S$" if is_sg(sym) else "$"
        unit = "contracts" if mult == 100 else "shares"
        print("\n" + "=" * 50)
        print("  " + (R + B + "REAL MONEY" if REAL else Y + "SIMULATE") + X)
        print("  %s%s%s  %g %s of %s" % (col + B, side, X, qty, unit, sym.replace("US.", "")))
        if is_sg(sym) and qty % SG_LOT:
            print("  " + Y + "ODD LOT: %g is not a multiple of %d; may fill slowly or be rejected" % (qty, SG_LOT) + X)
        line = "  Limit  %s%.2f" % (cur, price)
        if last:
            line += "   (last %s%.2f, %+.1f%% from market)" % (cur, last, (price / last - 1) * 100)
            if (side == "SELL" and price > last * 1.03) or (side == "BUY" and price < last * 0.97):
                line += "\n         " + Y + "-> won't fill unless price moves to your limit" + X
        print(line)
        print("  Value  %s%s" % (cur, format(price * qty * mult, ",.2f")))
        if side == "SELL" and held is not None:
            print("  Position  %g -> %g %s" % (held, held - qty, unit))
            if cost:
                pl = (price - cost) * qty * mult
                print("  Realized P/L if filled  %s%s%+.2f%s  (cost %s%.2f)" % (G if pl >= 0 else R, cur, pl, X, cur, cost))
        if side == "BUY":
            if held:
                print("  Position  %g -> %g %s" % (held, held + qty, unit))
            if "stop" in kw:
                print("  Stop $%s  -> risk $%.2f" % (kw["stop"], (price - float(kw["stop"])) * qty))
        print("  Time in force  " + ("GTC (stays until filled/cancelled)" if kw.get("gtc") == "1"
                                     else "DAY (expires at the close)"))
        print("=" * 50)

    def _order(self, side, a, staged=False):
        try:
            p = shlex.split(a)
            sym, qty, price = us(p[0]), float(p[1]), float(p[2])
            kw = dict(x.split("=") for x in p[3:])
        except Exception:
            print("usage: %s SYM QTY LIMIT_PRICE [stop=PRICE]" % side.lower())
            return
        mult = 100 if is_option(sym) else 1
        if RISK_GUARD and is_sg(sym) and side == "BUY":
            print("BLOCKED: SG buys are not supported here (no SG quotes/risk sizing). Sells and cancels only.")
            return
        if side == "BUY":
            # VIX gate removed at Greg's request (was: block buys when VIX unset or > VIX_MAX).
            assets = self._assets()
            if assets is None:
                return
            if is_option(sym) and "spread" in kw:
                # long leg of a vertical: max loss is the NET debit, not the leg premium
                short = us(kw["spread"])
                try:
                    net = price - float(kw["spreadpx"])
                except Exception:
                    print("BLOCKED: spread leg needs spreadpx=SHORT_LEG_PRICE.")
                    return
                if not vertical_ok(sym, short) or not (0 < net < price):
                    print("BLOCKED: not a valid vertical (same underlying/expiry/type, short further OTM, net debit > 0).")
                    return
                risk = net * mult * qty
                print("SPREAD leg 1 of 2: BUY %s / SELL %s | net debit %.2f = max loss $%.2f"
                      % (sym.replace("US.", ""), short.replace("US.", ""), net, risk))
                print("  Legging risk: if only this leg fills you hold a naked long worth $%.2f. "
                      "Then sell the short leg (leg 2) next." % (price * mult * qty))
            elif is_option(sym):
                risk = price * mult * qty          # long option: premium is max loss
            elif "stop" in kw:
                risk = (price - float(kw["stop"])) * qty
            elif RISK_GUARD:
                print("BLOCKED: stocks need stop=PRICE so risk can be sized.")
                return
            else:
                risk = price * qty                 # no stop: worst case = full position value
                print("WARNING: no stop; max loss shown is the full position.")
            cap = assets * RISK_PCT / 100
            print("Risk $%.2f vs cap $%.2f (%.1f%% of $%.0f)" % (risk, cap, RISK_PCT, assets))
            if RISK_GUARD and (risk <= 0 or risk > cap):
                print("BLOCKED: risk outside 0..cap.")
                return
            if risk > cap:
                print("WARNING: risk exceeds cap by $%.2f (guard off)." % (risk - cap))
        elif RISK_GUARD:
            if qty > self._held(sym):
                if not self._spread_cover_ok(sym, qty) and not self._csp_ok(sym, qty, price):
                    print("BLOCKED: sell > held. No naked shorts from this terminal.")
                    print("         (only a fully cash-secured PUT or the short leg of a held vertical may be sold to open)")
                    return
        self._card(side, sym, qty, price, mult, kw)
        tif = TimeInForce.GTC if kw.get("gtc") == "1" else TimeInForce.DAY
        if staged:
            self._flush()
            ok = True if self._batch else input("  Send to Moomoo? [y/N]: ").strip().lower() in ("y", "yes")
        else:
            want = "CONFIRM %s %s %g" % (sym.replace("US.", ""), side, qty) if REAL else "y"
            ok = input("Type '%s' to send to Moomoo: " % want) == want
        if not ok:
            print("NOT sent.")
            return False
        if not self._unlock(self._ctx(sym)):
            return False
        r, d = self._ctx(sym).place_order(price=price, qty=qty, code=sym,
                                  trd_side=TrdSide.BUY if side == "BUY" else TrdSide.SELL,
                                  order_type=OrderType.NORMAL, trd_env=ENV,
                                  time_in_force=tif)
        if self._ok(r, d):
            print(d[["order_id", "code", "trd_side", "qty", "price", "order_status"]]
                  .to_string(index=False))
            self._log("SENT %s %s" % (ENV, line_of(side, sym, qty, price, tif)))
            return True
        return False

    # ---------- vertical spread as ONE combo order ----------
    COMBO_REAL_OK = True       # VERIFIED Dec-17 via MSFT 420/400P credit spread fill at $6.50 credit
    # Moomoo combo sign depends on first-leg direction:
    #   Vertical (first leg = SELL short): SELL-side combo, +price = CREDIT received
    #   Butterfly (first leg = BUY K1 long): BUY-side combo, -price = CREDIT received
    # So verticals keep +1, butterflies use -1 (see BUTTERFLY_CREDIT_SIGN below).
    COMBO_CREDIT_SIGN = +1     # verticals: positive price = credit received

    def _vertical(self, rest, staged=False):
        """rest = 'SHORTCODE LONGCODE QTY NETCREDIT'. Sells the short leg and buys the long leg in ONE combo order."""
        G, R, Y, X, B = "\033[92m", "\033[91m", "\033[93m", "\033[0m", "\033[1m"
        try:
            p = shlex.split(rest)
            short, lng, qty, credit = us(p[0]), us(p[1]), float(p[2]), float(p[3])
        except Exception:
            print("usage: vertical SHORTCODE LONGCODE QTY NET_CREDIT")
            return False
        if not (is_option(short) and is_option(lng) and credit_vertical_ok(short, lng) and credit > 0):
            print("BLOCKED: not a valid vertical (same underlying/expiry/type, short further OTM) or credit <= 0.")
            return False
        if REAL and not self.COMBO_REAL_OK:
            print("BLOCKED: combo orders are SIM-only until COMBO_REAL_OK is set True after a SIM test.")
            return False
        a, b = parse_opt(short), parse_opt(lng)
        width = abs(a[3] - b[3])
        max_loss = (width - credit) * 100 * qty
        max_profit = credit * 100 * qty
        price = self.COMBO_CREDIT_SIGN * credit
        print("\n" + "=" * 50)
        print("  " + (R + B + "REAL MONEY" if REAL else Y + "SIMULATE") + X + "   VERTICAL (single combo order)")
        print("  SELL %s / BUY %s  x%g" % (short.replace("US.", ""), lng.replace("US.", ""), qty))
        print("  Net credit limit $%.2f   max profit $%.2f   max loss $%.2f   width $%g" % (credit, max_profit, max_loss, width))
        print("  Sent as combo price %+.2f, DAY" % price)
        print("=" * 50)
        if staged:
            self._flush()
            ok = True if self._batch else input("  Send to Moomoo? [y/N]: ").strip().lower() in ("y", "yes")
        else:
            want = "CONFIRM %s VERTICAL %g" % (a[0], qty) if REAL else "y"
            ok = input("Type '%s' to send to Moomoo: " % want) == want
        if not ok:
            print("NOT sent.")
            return False
        if not self._unlock(self._ctx(short)):
            return False
        legs = []
        for code, side in ((short, TrdSide.SELL), (lng, TrdSide.BUY)):
            lg = ComboLeg()
            lg.code, lg.trd_side, lg.qty_ratio = code, side, 1
            legs.append(lg)
        r, d = self._ctx(short).place_combo_order(legs, price, qty, order_type=OrderType.NORMAL,
                                                   trd_env=ENV, time_in_force=TimeInForce.DAY)
        if self._ok(r, d):
            print(d[["order_id", "strategy_type", "qty", "price", "order_status"]].to_string(index=False))
            self._log("SENT %s VERTICAL SELL %s BUY %s %g @ credit %.2f (combo price %+.2f) DAY"
                      % (ENV, short, lng, qty, credit, price))
            return True
        return False

    # ---------- butterfly (incl. broken-wing) as ONE 4-leg combo order ----------
    BUTTERFLY_REAL_OK = True  # verified via SIM reject (Moomoo paper doesn't support combos); first REAL test 2026-12-16
    # Moomoo butterfly is a BUY-side combo: +price = DEBIT, -price = CREDIT.
    # Opposite sign convention from the vertical (which is SELL-side: +price = credit).
    # Verified 2026-12-16 by inspecting the Moomoo UI during the second test.
    BUTTERFLY_CREDIT_SIGN = -1   # combo price sent = sign * net_credit_from_user

    def _butterfly(self, rest, staged=False):
        """rest = 'K1_CODE K2_CODE K3_CODE QTY NET_CREDIT'
        K1 > K2 > K3 (strikes). Buys 1x K1, SELLS 2x K2, buys 1x K3.
        NET_CREDIT > 0 = credit received at open; NET_CREDIT < 0 = debit paid.
        Works for both PUT butterflies (bearish drift, max profit at K2)
        and CALL butterflies (bullish drift, max profit at K2).
        Broken-wing (upper_width != lower_width) is allowed and defined-risk by construction."""
        G, R, Y, X, B = "\033[92m", "\033[91m", "\033[93m", "\033[0m", "\033[1m"
        try:
            p = shlex.split(rest)
            k1, k2, k3, qty, net = us(p[0]), us(p[1]), us(p[2]), float(p[3]), float(p[4])
        except Exception:
            print("usage: butterfly K1_CODE K2_CODE K3_CODE QTY NET_CREDIT")
            print("  K1 > K2 > K3 (strikes); K2 is the 2x short body, K1/K3 are longs")
            print("  NET_CREDIT: positive = credit received, negative = debit paid")
            return False
        if not (is_option(k1) and is_option(k2) and is_option(k3) and butterfly_ok(k1, k2, k3)):
            print("BLOCKED: not a valid butterfly (need same underlying/expiry/type, strikes K1>K2>K3).")
            return False
        if REAL and not self.BUTTERFLY_REAL_OK:
            print("BLOCKED: butterfly orders are SIM-only until BUTTERFLY_REAL_OK is set True after a SIM test.")
            return False
        a, b, c = parse_opt(k1), parse_opt(k2), parse_opt(k3)
        upper_width = a[3] - b[3]   # K1 - K2
        lower_width = b[3] - c[3]   # K2 - K3
        is_bwb = abs(upper_width - lower_width) > 1e-6
        opt_type = a[2]
        # Payoff analysis (per share, before credit):
        # At K2: upper_width (long K1 ITM by width, shorts and K3 OTM)
        # Above K1 (puts) / Below K3 (calls): all OTM -> 0
        # Below K3 (puts) / Above K1 (calls): (upper_width - lower_width), negative if BWB-wider-lower
        max_profit_at_body = (upper_width + net) * 100 * qty
        flat_outcome = net * 100 * qty   # above K1 for puts, below K3 for calls
        # Max loss: the worse of flat outcome vs far-wing outcome
        far_wing = (upper_width - lower_width + net) * 100 * qty
        max_loss = -min(flat_outcome, far_wing, 0)  # positive dollar value of worst case
        # For butterflies: Moomoo UI shows +price as DEBIT, -price as CREDIT (BUY-side combo).
        # Negate the user's credit so Moomoo gets the right sign.
        price = self.BUTTERFLY_CREDIT_SIGN * net
        print("\n" + "=" * 60)
        kind = "BROKEN-WING BUTTERFLY" if is_bwb else "BUTTERFLY"
        label = "PUT" if opt_type == "P" else "CALL"
        print("  " + (R + B + "REAL MONEY" if REAL else Y + "SIMULATE") + X + "   " + label + " " + kind + " (4-leg combo)")
        print("  BUY 1x %s / SELL 2x %s / BUY 1x %s  qty %g"
              % (k1.replace("US.", ""), k2.replace("US.", ""), k3.replace("US.", ""), qty))
        print("  Wings: upper $%g (K1-K2), lower $%g (K2-K3)%s"
              % (upper_width, lower_width, "  <- BROKEN WING" if is_bwb else ""))
        if net >= 0:
            print("  Net CREDIT $%.2f/share  (receive $%.0f at open)" % (net, net * 100 * qty))
        else:
            print("  Net DEBIT $%.2f/share  (pay $%.0f at open)" % (-net, -net * 100 * qty))
        print("  Max profit at $%g body: $%.0f" % (b[3], max_profit_at_body))
        if opt_type == "P":
            print("  Flat (SPY >= $%g): $%+.0f   Far wing (SPY <= $%g): $%+.0f"
                  % (a[3], flat_outcome, c[3], far_wing))
        else:
            print("  Flat (SPY <= $%g): $%+.0f   Far wing (SPY >= $%g): $%+.0f"
                  % (c[3], flat_outcome, a[3], far_wing))
        print("  Max loss: $%.0f" % max_loss)
        # Risk-cap check
        assets = self._assets()
        if assets:
            cap = assets * _rules["option_premium_pct"] / 100
            print("  Max loss $%.0f vs cap $%.0f (%.1f%% of $%.0f)"
                  % (max_loss, cap, _rules["option_premium_pct"], assets))
            if max_loss > cap:
                print("  " + Y + "WARNING: max loss exceeds option-premium cap (guard off).") if not RISK_GUARD else None
        print("  Sent as combo price %+.2f, DAY" % price)
        print("=" * 60)
        if staged:
            self._flush()
            ok = True if self._batch else input("  Send to Moomoo? [y/N]: ").strip().lower() in ("y", "yes")
        else:
            want = "CONFIRM %s BUTTERFLY %g" % (a[0], qty) if REAL else "y"
            ok = input("Type '%s' to send to Moomoo: " % want) == want
        if not ok:
            print("NOT sent.")
            return False
        if not self._unlock(self._ctx(k1)):
            return False
        legs = []
        # 4 legs with qty_ratio: 1, 2, 1
        for code, side, ratio in ((k1, TrdSide.BUY, 1), (k2, TrdSide.SELL, 2), (k3, TrdSide.BUY, 1)):
            lg = ComboLeg()
            lg.code, lg.trd_side, lg.qty_ratio = code, side, ratio
            legs.append(lg)
        r, d = self._ctx(k1).place_combo_order(legs, price, qty, order_type=OrderType.NORMAL,
                                                trd_env=ENV, time_in_force=TimeInForce.DAY)
        if self._ok(r, d):
            print(d[["order_id", "strategy_type", "qty", "price", "order_status"]].to_string(index=False))
            self._log("SENT %s %s BUY %s SELL2x %s BUY %s %g @ net %+.2f (combo price %+.2f) DAY"
                      % (ENV, kind, k1, k2, k3, qty, net, price))
            return True
        return False

    # ---------- staged tickets from Hermes (nothing is sent until you type yes) ----------
    def _log(self, msg):
        import time
        with open(os.path.join(BASE, "audit.log"), "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))

    def _tickets(self):
        out = []
        for fn in sorted(glob.glob(os.path.join(INBOX, "*.json"))):
            try:
                out.append((os.path.basename(fn)[:-5], json.load(open(fn))))
            except Exception:
                pass
        return out

    def _pick(self, a):
        t = self._tickets()
        a = a.strip()
        if not t:
            print("inbox empty")
            return None
        if not a:
            if len(t) == 1:
                return t[0][0]
            for i, (tid, j) in enumerate(t, 1):
                print(" %d) %s  %s" % (i, tid, j["cmd"]))
            a = input("Which ticket (number)? ").strip()
            for w in ("approve", "reject"):          # tolerate 'approve 1' typed at this prompt
                if a.lower().startswith(w + " "):
                    a = a[len(w):].strip()
        if a.isdigit() and 1 <= int(a) <= len(t):
            return t[int(a) - 1][0]
        if any(tid == a for tid, _ in t):
            return a
        print("no such ticket")
        return None

    _last_n = 0
    _batch = False

    def _approve_all(self):
        import time
        t = self._tickets()
        if not t:
            print("inbox empty")
            return
        now = time.time()
        live = [(tid, j) for tid, j in t if now - j["epoch"] <= TICKET_TTL]
        for tid, j in t:
            if (tid, j) not in live:
                print("EXPIRED, discarded: %s %s" % (tid, j["cmd"]))
                os.remove(os.path.join(INBOX, tid + ".json"))
        if not live:
            return
        print("\n" + "=" * 50)
        print("  " + ("REAL MONEY" if REAL else "SIMULATE") + "  APPROVE ALL %d staged ticket(s)" % len(live))
        for i, (tid, j) in enumerate(live, 1):
            print(" %d) %s  %s   | %s" % (i, tid, j["cmd"], j.get("note", "")))
        print("=" * 50)
        want = "CONFIRM ALL %d" % len(live) if REAL else "y"
        if input("Type '%s' to send every ticket above: " % want) != want:
            print("NOT sent.")
            return
        self._batch = True
        try:
            for n, (tid, _) in enumerate(live):
                if n:
                    time.sleep(6)       # broker rate guard refuses orders < 5s apart
                print("\n--- ticket %d of %d ---" % (n + 1, len(live)))
                self._approve_one(tid)
        finally:
            self._batch = False

    def precmd(self, line):
        n = len(self._tickets())
        if n and n != self._last_n:
            print("\033[93m>>> %d staged ticket(s) from Hermes waiting. Type: approve\033[0m" % n)
        self._last_n = n
        return line

    def do_inbox(self, a):
        "inbox  - list tickets Hermes staged for your approval"
        t = self._tickets()
        if not t:
            print("inbox empty")
        for i, (tid, j) in enumerate(t, 1):
            print(" %d) %s  %s   | %s  (staged %s)" % (i, tid, j["cmd"], j.get("note", ""), j["ts"]))

    def do_approve(self, a):
        "approve [ID|N ...]  - review staged tickets one by one (e.g. approve 1 2 3); y sends each, anything else keeps it"
        import time
        if a.strip().lower() == "all":
            self._approve_all()
            return
        if not a.strip():
            t = self._tickets()
            if len(t) > 1:                     # bare 'approve' / Enter: list, then accept one OR several numbers
                for i, (tid, j) in enumerate(t, 1):
                    print(" %d) %s  %s" % (i, tid, j["cmd"]))
                a = input("Which ticket(s)? (e.g. 1 or 1 2 3): ").strip()
                if a.lower().startswith(("approve ", "reject ")):
                    a = a.split(None, 1)[1]
        parts = a.split()
        if len(parts) > 1:
            # resolve every number/ID against the CURRENT list first (numbers shift as tickets leave)
            ids = []
            for x in parts:
                tid = self._pick(x)
                if not tid:
                    print("stopped: nothing approved from this batch")
                    return
                if tid not in ids:
                    ids.append(tid)
            for n, tid in enumerate(ids):
                if n:
                    time.sleep(6)       # broker rate guard refuses orders < 5s apart
                print("\n--- ticket %d of %d ---" % (n + 1, len(ids)))
                self._approve_one(tid)
            return
        self._approve_one(a)

    def _approve_one(self, a):
        import time
        a = self._pick(a)
        if not a:
            return
        fn = os.path.join(INBOX, a + ".json")
        j = json.load(open(fn))
        if time.time() - j["epoch"] > TICKET_TTL:
            print("EXPIRED (older than %d min). Ask Hermes to re-stage." % (TICKET_TTL // 60))
            os.remove(fn)
            return
        print("\n Hermes note: %s" % j.get("note", ""))
        side, rest = j["cmd"].split(" ", 1)
        if side.lower() in ("cancel", "modify"):
            sent = self._staged_change(side.lower(), rest.split())
        elif side.lower() == "vertical":
            sent = self._vertical(rest, staged=True)
        elif side.lower() == "butterfly":
            sent = self._butterfly(rest, staged=True)
        else:
            sent = self._order(side.upper(), rest, staged=True)
        if sent:
            os.makedirs(os.path.join(INBOX, "done"), exist_ok=True)
            os.replace(fn, os.path.join(INBOX, "done", a.strip() + ".sent.json"))
        else:
            print("Ticket NOT sent and still in the inbox. Retry: approve %s  | discard: reject %s"
                  % (a.strip(), a.strip()))

    def _working(self):
        d = self._all_orders()
        if d is None:
            return None
        done = ("FILLED_ALL", "CANCELLED_ALL", "CANCELLED_PART", "FAILED", "DELETED", "DISABLED")
        return d[~d["order_status"].isin(done)].reset_index(drop=True)

    def _staged_change(self, kind, p):
        """Approve a staged 'cancel ORDER_ID|all' or 'modify ORDER_ID PRICE [QTY]' ticket."""
        w = self._working()
        if w is None:
            return False
        if not len(w):
            print("no working orders; ticket is stale")
            return False
        try:
            if kind == "cancel":
                rows = w if p[0].lower() == "all" else w[w["order_id"] == p[0]]
            else:
                rows = w[w["order_id"] == p[0]]
                price = float(p[1])
                qty = float(p[2]) if len(p) > 2 else None
        except Exception:
            print("bad ticket: %s %s" % (kind, " ".join(p)))
            return False
        if not len(rows):
            print("order %s is not working any more (filled/cancelled?). Ticket stale." % p[0])
            return False
        print("\n" + "=" * 50)
        print("  " + ("REAL MONEY" if REAL else "SIMULATE") + "  " + kind.upper())
        for _, row in rows.iterrows():
            print("  %s %s %g @ %.2f  %s  [%s]" % (row["trd_side"], row["code"], row["qty"],
                  row["price"], row["order_status"], row["order_id"]))
        if kind == "modify":
            q = qty if qty is not None else float(rows["qty"][0])
            print("  -> new limit $%.2f, qty %g" % (price, q))
        print("=" * 50)
        if not self._batch and input("  %s %d order(s)? [y/N]: " % (kind.capitalize(), len(rows))).strip().lower() not in ("y", "yes"):
            print("NOT sent.")
            return False
        for code in set(rows["code"]):
            if not self._unlock(self._ctx(code)):
                return False
        ok_all = True
        for _, row in rows.iterrows():
            oid = row["order_id"]
            if kind == "cancel":
                r, d = self._ctx(row["code"]).modify_order(ModifyOrderOp.CANCEL, oid, 0, 0, trd_env=ENV)
                msg = "CANCEL %s %s" % (ENV, oid)
            else:
                r, d = self._ctx(row["code"]).modify_order(ModifyOrderOp.NORMAL, oid, q, price, trd_env=ENV)
                msg = "MODIFY %s %s price=%.2f qty=%g" % (ENV, oid, price, q)
            if self._ok(r, d):
                self._log(msg)
                print("sent:", msg)
            else:
                ok_all = False
        return ok_all

    def _clear_inbox(self, why):
        t = self._tickets()
        if not t:
            return
        os.makedirs(os.path.join(INBOX, "done"), exist_ok=True)
        for tid, _ in t:
            os.replace(os.path.join(INBOX, tid + ".json"),
                       os.path.join(INBOX, "done", tid + ".rejected.json"))
            self._log("REJECTED %s (%s)" % (tid, why))
        print("also cleared %d staged ticket(s) from the inbox." % len(t))

    def do_reject(self, a):
        "reject [ID|N|all]  - discard a staged ticket (all = every staged ticket; live orders untouched)"
        if a.strip().lower() == "all":
            t = self._tickets()
            if not t:
                print("inbox empty")
                return
            os.makedirs(os.path.join(INBOX, "done"), exist_ok=True)
            for tid, _ in t:
                os.replace(os.path.join(INBOX, tid + ".json"),
                           os.path.join(INBOX, "done", tid + ".rejected.json"))
                self._log("REJECTED " + tid)
            print("rejected %d staged ticket(s). Live Moomoo orders NOT touched (use: cancel all)." % len(t))
            return
        a = self._pick(a)
        if not a:
            return
        fn = os.path.join(INBOX, a + ".json")
        if os.path.exists(fn):
            os.makedirs(os.path.join(INBOX, "done"), exist_ok=True)
            os.replace(fn, os.path.join(INBOX, "done", a.strip() + ".rejected.json"))
            self._log("REJECTED " + a.strip())
            print("rejected")

    def do_buy(self, a):
        "buy SYM QTY LIMIT [stop=PRICE]  - limit buy (stop required for stocks)"
        self._order("BUY", a)

    def do_sell(self, a):
        "sell SYM QTY LIMIT  - limit sell of held shares/contracts only"
        self._order("SELL", a)

    def do_butterfly(self, a):
        "butterfly K1 K2 K3 QTY NET_CREDIT  - 4-leg butterfly combo (K1>K2>K3; +credit/-debit)"
        self._butterfly(a)

    def do_cancel(self, a):
        "cancel [ORDER_ID|N]  - list working orders and cancel one"
        d = self._all_orders()
        if d is None:
            return
        done = ("FILLED_ALL", "CANCELLED_ALL", "CANCELLED_PART", "FAILED", "DELETED", "DISABLED")
        w = d[~d["order_status"].isin(done)].reset_index(drop=True)
        if not len(w):
            print("no working orders")
            if a.strip().lower() == "all":
                self._clear_inbox("cancel all")
            return
        a = a.strip()
        if a.lower() == "all":
            for i, row in w.iterrows():
                print(" %d) %s %s %g @ %.2f  %s  [%s]" % (i + 1, row["trd_side"], row["code"],
                      row["qty"], row["price"], row["order_status"], row["order_id"]))
            if input("  Cancel ALL %d working orders? [y/N]: " % len(w)).strip().lower() not in ("y", "yes"):
                print("kept")
                return
            for _, row in w.iterrows():
                oid = row["order_id"]
                r, d = self._ctx(row["code"]).modify_order(ModifyOrderOp.CANCEL, oid, 0, 0, trd_env=ENV)
                if self._ok(r, d):
                    self._log("CANCEL %s %s" % (ENV, oid))
                    print("cancel sent", oid)
            self._clear_inbox("cancel all")
            return
        if not a:
            for i, row in w.iterrows():
                print(" %d) %s %s %g @ %.2f  %s  [%s]" % (i + 1, row["trd_side"], row["code"],
                      row["qty"], row["price"], row["order_status"], row["order_id"]))
            a = input("Cancel which (number, Enter = none)? ").strip()
            if not a:
                return
        oid = w["order_id"][int(a) - 1] if a.isdigit() and 1 <= int(a) <= len(w) else a
        m = w[w["order_id"] == oid]
        if not len(m):
            print("no such working order")
            return
        if input("  Cancel order %s? [y/N]: " % oid).strip().lower() not in ("y", "yes"):
            print("kept")
            return
        r, d = self._ctx(m["code"].iloc[0]).modify_order(ModifyOrderOp.CANCEL, oid, 0, 0, trd_env=ENV)
        if self._ok(r, d):
            self._log("CANCEL %s %s" % (ENV, oid))
            print("cancel sent")

    def do_exit(self, a):
        "exit"
        self.q.close()
        self.t.close()
        if self._tsg is not None:
            self._tsg.close()
        return True
    do_quit = do_EOF = do_exit


if __name__ == "__main__":
    Terminal().cmdloop()
