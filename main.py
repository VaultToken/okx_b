from decimal import Decimal
from okx_client import OKXClient, OKXAPIError
from settings import settings
from database import test_connection, verify_schema, DatabaseError

PAIRS = ["BTC-USDT"]

def fmt(value):
    try:
        return f"{Decimal(value):,.8f}".rstrip("0").rstrip(".")
    except Exception:
        return value

def main():
    print("=" * 58)
    print(" OKX BTC SPOT BOT — CONNECTION TEST")
    print(f" Environment: {'DEMO' if settings.demo else 'LIVE'}")
    print(f" API host:    {settings.base_url}")
    print("=" * 58)

    if not settings.demo:
        raise SystemExit("Safety stop: OKX_DEMO must be true. No live mode in this starter.")

    client = OKXClient(settings.api_key, settings.secret_key, settings.passphrase,
                       settings.base_url, settings.demo)

    print("\n[1/2] Market prices")
    for pair in PAIRS:
        data = client.get_ticker(pair)
        if data:
            t = data[0]
            print(f"{pair:10} last={fmt(t.get('last','')):>16} "
                  f"bid={fmt(t.get('bidPx','')):>16} ask={fmt(t.get('askPx','')):>16}")

    print("\n[2/2] Demo account balances")
    data = client.get_balance("BTC,USDT")
    details = data[0].get("details", []) if data else []
    if not details:
        print("No BTC / USDT balance rows returned.")
    for item in details:
        print(f"{item.get('ccy','?'):5} available={fmt(item.get('availBal') or '0'):>16} "
              f"equity={fmt(item.get('eq') or '0'):>16}")

    print("\nConnection test complete. No orders were placed.")
    print("\n[SQL Server] Testing database connection and required tables...")
    print(test_connection())
    verify_schema()
    print("Required OKX tables found.")

if __name__ == "__main__":
    try:
        main()
    except OKXAPIError as exc:
        raise SystemExit(f"OKX API error: {exc}")
    except KeyboardInterrupt:
        raise SystemExit("Stopped.")
