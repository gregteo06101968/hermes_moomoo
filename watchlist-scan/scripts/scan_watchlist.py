"""Scan Greg's Moomoo 'US' watchlist group via OpenD and print tiers + bear-call candidates.

Run with the broker venv (system python has no moomoo/pandas):
    ~/hermes/terminal/.venv/bin/python ~/.hermes/skills/watchlist-scan/scripts/scan_watchlist.py [GROUP]

Use when the MCP quote/technicals tools are not in the toolset. OpenD must be READY.
Costs one history-kline quota slot per NEW symbol per 30 days (check get_history_kl_quota first;
stdout shows used/remaining). Kline rate limit is ~60 calls / 30 s, so it sleeps every 25 calls.
Indices (US..XSP, US..VIX) are skipped: OpenD cannot serve them. VIX comes from a web search.
The tier logic mirrors SKILL.md Step 4; names it cannot place cleanly are flagged for judgment.
"""
import sys, time
import numpy as np, pandas as pd
from moomoo import *

GROUP = sys.argv[1] if len(sys.argv) > 1 else 'US'
BENCH = {'SPY', 'QQQ', 'IBIT', 'GLD', 'VOO'}

c = OpenQuoteContext('127.0.0.1', 11111)
r, d = c.get_user_security(GROUP)
assert r == RET_OK, d
codes = [x for x in d['code'] if not x.startswith('US..')]
r, q = c.get_history_kl_quota(get_detail=False)
print('group %s: %d codes | history quota (used, remaining): %s' % (GROUP, len(codes), q[:2] if r == RET_OK else q))

snap = pd.concat([c.get_market_snapshot(codes[i:i + 100])[1] for i in range(0, len(codes), 100)]).set_index('code')
rows = []
for n, code in enumerate(codes):
    if n and n % 25 == 0:
        time.sleep(31)
    r, k, _ = c.request_history_kline(code, start=(pd.Timestamp.today() - pd.Timedelta(days=420)).strftime('%Y-%m-%d'),
                                      end=pd.Timestamp.today().strftime('%Y-%m-%d'), ktype=KLType.K_DAY, max_count=None)
    if r != RET_OK:
        print('ERR', code, k)
        continue
    cl = k['close'].astype(float).reset_index(drop=True)
    s = snap.loc[code]
    px = float(s['last_price'])
    dl = cl.diff()
    up, dn = dl.clip(lower=0).rolling(14).mean(), (-dl.clip(upper=0)).rolling(14).mean()
    rsi = float(100 - 100 / (1 + up.iloc[-1] / dn.iloc[-1])) if len(cl) > 15 and dn.iloc[-1] > 0 else np.nan
    hv = float(np.log(cl).diff().tail(30).std() * np.sqrt(252) * 100) if len(cl) > 31 else np.nan
    sma = lambda w: float(cl.tail(w).mean()) if len(cl) >= w else np.nan
    hi, lo = float(s['highest52weeks_price']), float(s['lowest52weeks_price'])
    rows.append(dict(sym=code[3:], px=px, d1=(px / float(s['prev_close_price']) - 1) * 100,
                     w1=(cl.iloc[-1] / cl.iloc[-6] - 1) * 100 if len(cl) > 6 else np.nan, rsi=rsi,
                     s20=sma(20), s50=sma(50), s200=sma(200), hi=hi, lo=lo, hv=hv, n=len(cl),
                     res20=float(cl.tail(20).max()),
                     vol=float(k['volume'].iloc[-1] / k['volume'].tail(21).iloc[:-1].mean())))
c.close()

out = []
for r in rows:
    px = r['px']
    v50 = (px / r['s50'] - 1) * 100
    v200 = (px / r['s200'] - 1) * 100 if not np.isnan(r['s200']) else np.nan
    fh, fl = (px / r['hi'] - 1) * 100, (px / r['lo'] - 1) * 100
    if r['sym'] in BENCH:
        t = 'B'
    elif np.isnan(r['s200']) or r['n'] < 200:
        t = 'N'                      # too little history: judge from the range, say so
    else:
        t1 = (px > r['s50'] and px > r['s200']) or (px > r['s200'] and 40 <= r['rsi'] <= 60 and -3 <= v50 < 0)
        oversold_low = r['rsi'] < 40 and fl < 10
        if t1:
            t = '1'
        elif oversold_low or (r['d1'] >= 5 and px < r['s50']) or (-2 <= v50 < 0 and 40 <= r['rsi'] <= 50):
            t = '2'
        else:
            t = '3'
    ok = not np.isnan(r['s200'])
    bear = ok and (px < r['s50'] < r['s200'] or px < min(r['s20'], r['s50'], r['s200'])) \
        and 40 <= r['hv'] <= 80 and r['rsi'] > 30 and fl > 3 and r['d1'] < 4
    # judgment flags: the rules alone mis-tier these
    flag = ''
    if t == '3' and ok and px > r['s200'] and v50 > -3:
        flag = 'JUDGE: above 200d, near 50d (RSI %.0f) - Tier 2 watch?' % r['rsi']
    if t == '3' and ok and px > r['s50'] and px < r['s200']:
        flag = 'JUDGE: above 50d, below 200d - Tier 2 watch for 200d reclaim?'
    if t == '2' and r['rsi'] < 40 and fh < -60:
        flag = 'JUDGE: oversold at lows but >60% off high - watch only, no base'
    out.append(dict(sym=r['sym'], tier=t, px=px, d1=r['d1'], w1=r['w1'], rsi=r['rsi'], v50=v50, v200=v200, fh=fh,
                    hv=r['hv'], vol=r['vol'], bear=bear, res20=r['res20'], s50=r['s50'], s200=r['s200'], flag=flag))
o = pd.DataFrame(out)
o['k'] = o.tier.map({'1': 0, '2': 1, '3': 2, 'N': 3, 'B': 4})
o = o.sort_values(['k', 'v50'], ascending=[True, False])
pd.set_option('display.width', 250)
print(o[['sym', 'tier', 'px', 'd1', 'w1', 'rsi', 'v50', 'v200', 'fh', 'hv', 'vol', 'flag']].round(1).to_string(index=False))
print('\nBEAR CALL CANDIDATES (check earnings by web search before naming any; exclude names reporting soon):')
print(o[o.bear][['sym', 'px', 'hv', 'rsi', 'res20', 's50', 's200']].round(1).to_string(index=False))
print('\nregime inputs: SPY/QQQ rows above (fh = % from 52w high). VIX: web search only.')
