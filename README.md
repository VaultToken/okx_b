# OKX BTC / ETH Demo Bot — Starter

This project tests a connection to OKX Demo Trading. It reads BTC-USDT and ETH-USDT
tickers and BTC, ETH and USDT account balances. It has **no order-placement code**.

## Windows setup (PowerShell)

```powershell
cd path\to\okx_btc_eth_bot
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, use Command Prompt:
```bat
.venv\Scripts\activate.bat
```

## Credentials

Copy `.env.example` to `.env`, then enter your Demo Trading API key, Secret Key,
and exact passphrase. Never paste credentials into chat or screenshots. Keep
Withdraw disabled on the API key.

## Regional host

Default is `https://us.okx.com`. OKX docs specify `us.okx.com` for US and AU
users registered on `app.okx.com`. Use the host matching your account's region.

## Run

```powershell
python main.py
```

It prints BTC/ETH last, bid and ask prices, then reads demo balances. No orders
are submitted.

## Troubleshooting

- `50123`: confirm the key was created under Demo Trading, has Trade permission,
  and `OKX_DEMO=true`.
- Signature errors: verify key, secret, exact passphrase, system clock and regional host.
- Empty balances: check the Demo Trading account and selected currencies.
- Retain error codes when asking for help, but redact all credentials/signatures.

## Safety

- Demo mode is enforced by `main.py`.
- This starter has no order-placement function.
- Do not add live credentials or switch to live trading.
- Demo results do not predict live fills or profitability.

## Next stages

1. Verify connection and market data.
2. Download candles and calculate RSI/MACD/trend indicators.
3. Backtest on historical candles.
4. Build paper-trade simulation and logging.
5. Review live trading separately only after extensive testing.


## SQL Server lot database

The starter now includes `database.py`, which connects to SQL Server using
Windows Authentication by default, checks for these exact tables:

- `dbo.okx_active_lots`
- `dbo.okx_sold_lots`
- `dbo.okx_archive`

Set `DB_SERVER` and `DB_DATABASE` in `.env` to match your SQL Server instance
and the database where you ran the three table scripts. The defaults are
`DESKTOP\\SQLEXPRESS` and `liminal`; change the database name if you used
another database.

The connection test in `main.py` now checks the database and required tables
after the OKX demo API test. Install the new dependency with:

```powershell
pip install -r requirements.txt
```

`database.py` currently provides:
- SQL Server connection and schema verification
- insertion of an active lot from one confirmed buy fill
- duplicate buy-fill protection using the exchange trade ID
- listing active BTC lots
- per-lot break-even calculation including estimated sell fees

It intentionally does not place orders or process sell fills yet. Those operations
will be added only after we define and test atomic partial-sale handling.


## Stage: BTC lot calculations (dry-run first)

Run the calculation demonstration (no SQL writes and no exchange orders):

```powershell
python lot_tool.py demo
```

Run automated unit tests:

```powershell
python -m unittest -v test_lot_math
```

List active BTC lots from SQL Server:

```powershell
python lot_tool.py list
```

Calculate the minimum profitable price for a stored lot:

```powershell
python lot_tool.py break-even 1
python lot_tool.py break-even 1 --target 0.01
```

The break-even calculation includes the allocated buy fee and estimated sell fee.
The optional target `0.01` means 1% net profit on allocated acquisition cost.
The calculation rounds the minimum price upward to avoid rounding below break-even.

This stage intentionally does not submit orders and does not insert pretend buys.
A real lot will only be created later from an exchange-confirmed buy fill.


## BTC lot engine — dry-run and tests

Run a sample calculation without writing to SQL Server or placing orders:

```powershell
python lot_tool.py demo
```

Run automated calculation tests:

```powershell
python -m unittest -v test_lot_math
```

List real active lots from SQL Server:

```powershell
python lot_tool.py list
```

Calculate a stored lot's break-even (replace 1 with its LotID):

```powershell
python lot_tool.py break-even 1
python lot_tool.py break-even 1 --target 0.01
```

The optional target `0.01` means 1% net profit on allocated acquisition cost.
The break-even function includes the allocated buy fee and estimated sell fee,
and rounds the required sale price upward.

No fake purchases are inserted. A real active lot will only be created later
from a confirmed OKX buy fill. This stage contains no order-placement code.
