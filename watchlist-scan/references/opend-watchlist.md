# Reading the Moomoo watchlist via OpenD

The moomoo MCP tools cannot read watchlists. OpenD (moomoo_OpenD.exe) listens on 127.0.0.1:11111 and the Python SDK can.

- Venv: `uv venv mm --python 3.12; uv pip install --python mm/Scripts/python.exe moomoo-api` (system python 3.14 lacks the package).
- `OpenQuoteContext('127.0.0.1', 11111).get_user_security_group(group_type=UserSecurityGroupType.ALL)` lists groups; `get_user_security(name)` returns codes.
- Rate limit: 10 calls / 30 s. Fetch only needed groups (US, Watch2) and sleep 35 s after a burst.
- Greg's groups: US (60 codes, the main list), Watch2 (HPE), SG, Crypto (BTC, ETH). Favorites is empty.
- OpenD cannot serve VIX or any index (`get_market_snapshot('US..VIX')` returns "US stock indices are not supported"), so VIX stays a web search.
- Snapshot columns: `highest52weeks_price` / `lowest52weeks_price` (not `high52w_price`); `option_delta`, `option_implied_volatility`, `option_open_interest` for option codes.
- Moomoo US group also holds names outside the 36-name scan list (ETFs SPY, QQQ, VOO, GLD, IBIT; semis SMCI, SNDK, DELL, MRAM, TSM, STX, SKHY, QUBT; NOW, AKAM, BRK.B, NKE, ISRG, OPEN, FUTU, WM, CBRS). Add them to the scan only when Greg asks.
- Local trading terminal built on this SDK: see stock-trade `references/local-terminal.md`.
