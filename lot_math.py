"""Pure Decimal calculations for conservative BTC lot accounting."""
from decimal import Decimal, ROUND_CEILING

D = Decimal
PRICE_QUANTUM = D("0.00000001")

def dec(value, field="value"):
    try:
        result = D(str(value))
    except Exception as exc:
        raise ValueError(f"{field} must be a valid decimal") from exc
    if not result.is_finite():
        raise ValueError(f"{field} must be finite")
    return result

def calculate_break_even(quantity, buy_cost_usdt, buy_fee_usdt,
                         estimated_sell_fee_rate=D("0.001"),
                         target_net_profit_rate=D("0")):
    quantity = dec(quantity, "quantity")
    cost = dec(buy_cost_usdt, "buy_cost_usdt")
    buy_fee = dec(buy_fee_usdt, "buy_fee_usdt")
    sell_fee = dec(estimated_sell_fee_rate, "estimated_sell_fee_rate")
    target = dec(target_net_profit_rate, "target_net_profit_rate")
    if quantity <= 0:
        raise ValueError("quantity must be greater than zero")
    if cost < 0 or buy_fee < 0:
        raise ValueError("buy costs and fees cannot be negative")
    if not D("0") <= sell_fee < D("1"):
        raise ValueError("estimated sell fee rate must be >= 0 and < 1")
    if target < 0:
        raise ValueError("target net profit rate cannot be negative")
    required_net = (cost + buy_fee) * (D("1") + target)
    return (required_net / (D("1") - sell_fee) / quantity).quantize(
        PRICE_QUANTUM, rounding=ROUND_CEILING
    )

def allocate_remaining_buy_fee(original_buy_fee, original_quantity, remaining_quantity):
    fee = dec(original_buy_fee, "original_buy_fee")
    original = dec(original_quantity, "original_quantity")
    remaining = dec(remaining_quantity, "remaining_quantity")
    if fee < 0 or original <= 0 or remaining < 0 or remaining > original:
        raise ValueError("Invalid fee or lot quantities")
    return fee * remaining / original

def allocate_cost_for_partial_sale(remaining_gross_cost, remaining_quantity, quantity_sold):
    cost = dec(remaining_gross_cost, "remaining_gross_cost")
    remaining = dec(remaining_quantity, "remaining_quantity")
    sold = dec(quantity_sold, "quantity_sold")
    if cost < 0 or remaining <= 0 or sold <= 0 or sold > remaining:
        raise ValueError("Invalid cost or sale quantities")
    return cost if sold == remaining else cost * sold / remaining

def calculate_net_sale_profit(quantity, sale_price, sell_fee_rate,
                              allocated_buy_cost, allocated_buy_fee):
    quantity = dec(quantity, "quantity")
    price = dec(sale_price, "sale_price")
    fee_rate = dec(sell_fee_rate, "sell_fee_rate")
    cost = dec(allocated_buy_cost, "allocated_buy_cost")
    buy_fee = dec(allocated_buy_fee, "allocated_buy_fee")
    if quantity <= 0 or price < 0 or cost < 0 or buy_fee < 0:
        raise ValueError("Invalid sale inputs")
    if not D("0") <= fee_rate < D("1"):
        raise ValueError("sell fee rate must be >= 0 and < 1")
    gross = quantity * price
    sell_fee = gross * fee_rate
    net = gross - sell_fee
    return {
        "gross_proceeds_usdt": gross,
        "sell_fee_usdt": sell_fee,
        "net_proceeds_usdt": net,
        "allocated_buy_cost_usdt": cost,
        "allocated_buy_fee_usdt": buy_fee,
        "net_profit_usdt": net - cost - buy_fee,
    }

def validate_profitable_sale(quantity, sale_price, sell_fee_rate,
                             allocated_buy_cost, allocated_buy_fee,
                             minimum_net_profit_rate=D("0")):
    target = dec(minimum_net_profit_rate, "minimum_net_profit_rate")
    if target < 0:
        raise ValueError("minimum net profit rate cannot be negative")
    result = calculate_net_sale_profit(
        quantity, sale_price, sell_fee_rate, allocated_buy_cost, allocated_buy_fee
    )
    required = (result["allocated_buy_cost_usdt"] +
                result["allocated_buy_fee_usdt"]) * target
    if result["net_profit_usdt"] < required:
        raise ValueError(
            f"Sale blocked: net profit {result['net_profit_usdt']:.8f} USDT "
            f"is below required {required:.8f} USDT."
        )
    return result
