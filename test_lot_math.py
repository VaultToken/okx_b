import unittest
from decimal import Decimal as D
from lot_math import (
    calculate_break_even, allocate_remaining_buy_fee,
    allocate_cost_for_partial_sale, validate_profitable_sale
)

class LotMathTests(unittest.TestCase):
    def test_break_even_includes_buy_and_sell_fees(self):
        self.assertEqual(
            calculate_break_even(D("0.01"), D("900"), D("0.90"), D("0.001")),
            D("90180.18018019")
        )

    def test_one_percent_target_is_higher(self):
        zero = calculate_break_even(D("0.01"), D("900"), D("0.90"))
        one = calculate_break_even(D("0.01"), D("900"), D("0.90"), D("0.001"), D("0.01"))
        self.assertGreater(one, zero)

    def test_buy_fee_allocates_proportionally(self):
        self.assertEqual(
            allocate_remaining_buy_fee(D("1"), D("0.02"), D("0.01")), D("0.5")
        )

    def test_partial_sale_cost_allocation(self):
        self.assertEqual(
            allocate_cost_for_partial_sale(D("1000"), D("0.02"), D("0.005")), D("250")
        )

    def test_final_sale_gets_exact_remaining_cost(self):
        self.assertEqual(
            allocate_cost_for_partial_sale(D("749.99"), D("0.015"), D("0.015")),
            D("749.99")
        )

    def test_loss_sale_is_blocked(self):
        with self.assertRaisesRegex(ValueError, "Sale blocked"):
            validate_profitable_sale(D("0.01"), D("89000"), D("0.001"), D("900"), D("0.90"))

    def test_break_even_price_is_allowed(self):
        price = calculate_break_even(D("0.01"), D("900"), D("0.90"), D("0.001"))
        result = validate_profitable_sale(D("0.01"), price, D("0.001"), D("900"), D("0.90"))
        self.assertGreaterEqual(result["net_profit_usdt"], D("0"))

    def test_zero_quantity_rejected(self):
        with self.assertRaises(ValueError):
            calculate_break_even(D("0"), D("10"), D("0.01"))

    def test_fee_rate_one_rejected(self):
        with self.assertRaises(ValueError):
            calculate_break_even(D("1"), D("10"), D("0.01"), D("1"))

if __name__ == "__main__":
    unittest.main(verbosity=2)
