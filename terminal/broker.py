"""Greg's OpenD broker terminal.  Run:  python broker.py [--real]

Default is SIMULATE. --real needs a typed confirmation per order and your trade
password (typed here, never stored). Hermes only recommends; you press the keys.

Guards: buys need stop=; risk <= 2% of assets; VIX>30 blocks buys;
no naked shorts (sell only what you hold; one exception: a fully cash-secured put); limit orders only.
"""
import sys, cmd, getpass, shlex, os, glob, json
from moomoo import *

BASE = os.path.dirname(os.path.abspath(__file__))
INBOX = os.path.join(BASE, "inbox")     # Hermes drops tickets here via propose.py
TICKET_TTL = 3600                       # staged tickets expire after 60 min


def line_of(side, sym, qty, price, tif):
    return "%s %s %g @ %.2f %s" % (side, sym, qty, price, "GTC" if tif == TimeInForce.GTC else "DAY")


HOST, PORT = "127.0.0.1", 11111
os.system("")                       # enables ANSI colours in the Windows console
FIRM = SecurityFirm.FUTUSG          # change if your account is another entity
RISK_PCT = 2.0
VIX_MAX = 30.0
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
        cap = assets * RISK_PCT / 100
        print("Cash-secured put: collateral $%s vs cash $%s; max loss $%s vs cap $%s (%.1f%% of $%.0f)"
              % (format(collateral, ",.0f"), format(cash, ",.0f"), format(risk, ",.0f"),
                 format(cap, ",.0f"), RISK_PCT, assets))
        if cash < collateral:
            print("CSP blocked: cash does not cover the collateral.")
            return False
        if risk <= 0 or risk > cap:
            print("CSP blocked: max loss outside 0..cap.")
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
        pwd = getpass.getpass("  Moomoo trade password (hidden, not stored): ")
        r, d = ctx.unlock_trade(pwd)
        pwd = None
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
        if is_sg(sym) and side == "BUY":
            print("BLOCKED: SG buys are not supported here (no SG quotes/risk sizing). Sells and cancels only.")
            return
        if side == "BUY":
            # VIX gate removed at Greg's request (was: block buys when VIX unset or > VIX_MAX).
            assets = self._assets()
            if assets is None:
                return
            if is_option(sym):
                risk = price * mult * qty          # long option: premium is max loss
            elif "stop" in kw:
                risk = (price - float(kw["stop"])) * qty
            else:
                print("BLOCKED: stocks need stop=PRICE so risk can be sized.")
                return
            cap = assets * RISK_PCT / 100
            print("Risk $%.2f vs cap $%.2f (%.1f%% of $%.0f)" % (risk, cap, RISK_PCT, assets))
            if risk <= 0 or risk > cap:
                print("BLOCKED: risk outside 0..cap.")
                return
        else:
            if qty > self._held(sym):
                if not self._csp_ok(sym, qty, price):
                    print("BLOCKED: sell > held. No naked shorts from this terminal.")
                    print("         (only a fully cash-secured PUT may be sold to open)")
                    return
        self._card(side, sym, qty, price, mult, kw)
        tif = TimeInForce.GTC if kw.get("gtc") == "1" else TimeInForce.DAY
        if staged:
            self._flush()
            ok = input("  Send to Moomoo? [y/N]: ").strip().lower() in ("y", "yes")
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
        if input("  %s %d order(s)? [y/N]: " % (kind.capitalize(), len(rows))).strip().lower() not in ("y", "yes"):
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

    def do_cancel(self, a):
        "cancel [ORDER_ID|N]  - list working orders and cancel one"
        d = self._all_orders()
        if d is None:
            return
        done = ("FILLED_ALL", "CANCELLED_ALL", "CANCELLED_PART", "FAILED", "DELETED", "DISABLED")
        w = d[~d["order_status"].isin(done)].reset_index(drop=True)
        if not len(w):
            print("no working orders")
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
