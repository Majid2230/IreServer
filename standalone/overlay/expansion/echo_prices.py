"""Gem costs within one free Echo charge cycle, shared by both uses."""

RECHARGE_PRICES = (200, 500, 2000)


def echo_price(purchases):
    return RECHARGE_PRICES[min(max(0, purchases), len(RECHARGE_PRICES) - 1)]
