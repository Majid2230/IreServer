"""Daily virtual USD allowance for the original Pay catalog only."""
from decimal import Decimal
import time
import os


LIMIT_CENTS = 10_000
# Existing saves can include purchases made under the previous daily cap.
LEGACY_LIMIT_CENTS = 100_000
LIMIT_ERROR = 901  # BILLING_ERROR is localized in the offline edition.
DAY = 86400


def price_cents(raw):
    """Use the original decimal catalog value, never a client-supplied cost."""
    cents = Decimal(raw) * 100
    if not cents.is_finite() or cents <= 0 or cents != cents.to_integral_value():
        raise ValueError("Invalid virtual shop price")
    return int(cents)


def dollars(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"


def balance(player):
    """Read the UTC shop day without writing to a save on display refresh."""
    if ((player.get("journey", {}).get("stock", os.environ.get("IRE_TEST_UNLIMITED") == "1") is True) and
            os.environ.get("IRE_SOLO") == "1" and os.environ.get("IRE_EDITION_SOLO") == "1"):
        # A test grant never consumes or erases the normal daily budget.
        return dict(unlimited=True, remaining_cents=None, limit_cents=None, reset_at=None)
    today = int(time.time()) // DAY
    spent = 0
    if "virtual_shop" in player:
        saved = player["virtual_shop"]
        if (not isinstance(saved, dict) or type(saved.get("day")) is not int or
                type(saved.get("spent_cents")) is not int or
                not 0 <= saved["spent_cents"] <= max(LIMIT_CENTS, LEGACY_LIMIT_CENTS)):
            raise ValueError("Invalid virtual shop counter")
        if saved["day"] >= today:
            # A backwards clock adjustment cannot refresh the daily allowance.
            today = saved["day"]
            spent = saved["spent_cents"]
    return dict(remaining_cents=max(0, LIMIT_CENTS - spent), limit_cents=LIMIT_CENTS,
                reset_at=(today + 1) * DAY)


def charge(player, cents):
    """Called under the same PlayerDB.packet lock as the inventory grant."""
    if type(cents) is not int or cents <= 0:
        raise ValueError("Missing virtual shop price")
    funds = balance(player)
    if funds.get("unlimited"):
        return True
    if cents > funds["remaining_cents"]:
        return False
    player["virtual_shop"] = {
        "day": funds["reset_at"] // DAY - 1,
        "spent_cents": LIMIT_CENTS - funds["remaining_cents"] + cents,
    }
    return True
