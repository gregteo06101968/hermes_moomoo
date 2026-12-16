"""Stage a ticket for Greg's approval. Does NOT contact Moomoo or send anything.
usage: propose.py buy|sell SYM QTY LIMIT [stop=P] [gtc=1] [--note "why"]
       propose.py cancel ORDER_ID|all [--note "why"]
       propose.py modify ORDER_ID PRICE [QTY] [--note "why"]
       propose.py vertical SHORT_CODE LONG_CODE QTY NET_CREDIT [--note "why"]
       propose.py butterfly K1_CODE K2_CODE K3_CODE QTY NET_CREDIT [--note "why"]
The ticket sits in inbox/ until Greg types `approve ID` and `yes` in broker.py.
"""
import sys, os, json, time, uuid

args = sys.argv[1:]
note = ""
if "--note" in args:
    i = args.index("--note")
    note = " ".join(args[i + 1:])
    args = args[:i]
if args and args[0] == "cancel" and len(args) == 2:
    pass                                   # cancel ORDER_ID | cancel all
elif args and args[0] == "modify" and len(args) in (3, 4):
    pass                                   # modify ORDER_ID PRICE [QTY]
elif args and args[0] == "vertical" and len(args) == 5:
    pass                                   # vertical SHORT LONG QTY NETCREDIT
elif args and args[0] == "butterfly" and len(args) == 6:
    pass                                   # butterfly K1 K2 K3 QTY NETCREDIT
elif len(args) < 4 or args[0] not in ("buy", "sell"):
    sys.exit(__doc__)
inbox = os.path.join(os.path.dirname(os.path.abspath(__file__)), "inbox")
os.makedirs(inbox, exist_ok=True)
tid = time.strftime("%H%M%S") + "-" + uuid.uuid4().hex[:3]
json.dump({"cmd": " ".join(args), "note": note, "ts": time.strftime("%Y-%m-%d %H:%M"),
           "epoch": time.time()}, open(os.path.join(inbox, tid + ".json"), "w"))
print("STAGED", tid, "->", " ".join(args))
