"""Read-only paper (SIMULATE) account check: summary, positions, orders. Sends nothing.
usage: ./.venv/bin/python sim_check.py
"""
from moomoo import *
import pandas as pd
pd.set_option("display.width", 250)
t = OpenSecTradeContext(filter_trdmarket=TrdMarket.US, host="127.0.0.1", port=11111,
                        security_firm=SecurityFirm.FUTUSG)
r, d = t.accinfo_query(trd_env=TrdEnv.SIMULATE)
print("== SIM ACCOUNT (paper) ==")
print(d[["total_assets", "cash", "market_val", "power"]].to_string(index=False) if r == RET_OK else d)
r, p = t.position_list_query(trd_env=TrdEnv.SIMULATE)
print("\n== SIM POSITIONS ==")
cols = ["code", "qty", "cost_price", "nominal_price", "market_val", "pl_val", "pl_ratio"]
print(p[cols].to_string(index=False) if r == RET_OK and len(p) else ("none" if r == RET_OK else p))
r, o = t.order_list_query(trd_env=TrdEnv.SIMULATE)
print("\n== SIM ORDERS (today) ==")
print(o[["order_id", "code", "trd_side", "qty", "price", "dealt_qty", "order_status"]].to_string(index=False)
      if r == RET_OK and len(o) else ("none" if r == RET_OK else o))
t.close()
