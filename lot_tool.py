"""Read-only BTC lot inspection and calculation demo. No orders are placed."""
import argparse
from decimal import Decimal
from lot_math import calculate_break_even, validate_profitable_sale

def fmt(value):
    return f"{Decimal(str(value)):,.8f}".rstrip("0").rstrip(".")

def demo():
    qty = Decimal("0.0100000000")
    gross_cost = Decimal("900.00")
    buy_fee = Decimal("0.90")
    sell_fee = Decimal("0.001")
    be = calculate_break_even(qty, gross_cost, buy_fee, sell_fee)
    print("DRY-RUN EXAMPLE — no SQL writes and no exchange orders")
    print(f"Quantity:            {qty} BTC")
    print(f"Gross purchase cost: {gross_cost} USDT")
    print(f"Buy fee:             {buy_fee} USDT")
    print(f"Assumed sell fee:    {sell_fee * 100}%")
    print(f"Break-even:          {be} USDT/BTC")
    for price in (Decimal("89000"), Decimal("90200"), Decimal("91000")):
        try:
            result = validate_profitable_sale(qty, price, sell_fee, gross_cost, buy_fee)
            print(f"{price}: ALLOWED; net profit {fmt(result['net_profit_usdt'])} USDT")
        except ValueError as exc:
            print(f"{price}: BLOCKED — {exc}")

def main():
    parser = argparse.ArgumentParser(description="BTC lot inspection and calculations")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="Run examples without database writes")
    sub.add_parser("list", help="List active BTC lots")
    be = sub.add_parser("break-even", help="Calculate a stored lot's break-even")
    be.add_argument("lot_id", type=int)
    be.add_argument("--target", default="0", help="Net profit target, e.g. 0.01 for 1%")
    args = parser.parse_args()
    if args.command == "demo":
        demo()
    elif args.command == "list":
        from database import get_active_lots
        lots = get_active_lots()
        if not lots:
            print("No active BTC lots.")
        for lot in lots:
            print(f"Lot {lot['LotID']} | {lot['AcquisitionDateUTC']} | "
                  f"{lot['RemainingQuantity']} BTC remaining | "
                  f"{lot['RemainingCostUSDT']} USDT remaining gross cost")
    else:
        from database import get_lot_break_even
        print(f"Lot {args.lot_id} minimum sale price: "
              f"{get_lot_break_even(args.lot_id, Decimal(args.target))} USDT/BTC")

if __name__ == "__main__":
    main()
