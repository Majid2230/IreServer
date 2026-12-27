"""The price schedule is common. Each Echo mode tracks its own purchases."""

AUTOPLAY_INTERVAL = 6 * 3600
REPLAY_DAY = 86400  # Same day boundary as attendance, on the saved Android clock.

RECHARGE_PRICES = (200, 500, 2000)


def echo_price(purchases):
    return RECHARGE_PRICES[min(max(0, purchases), len(RECHARGE_PRICES) - 1)]
