"""Three-day virtual USD allowance for the original Pay catalog only."""
from decimal import Decimal
import time


LIMIT_CENTS = 10_000
# Existing saves can include purchases made under the previous daily cap.
LEGACY_LIMIT_CENTS = 100_000
LIMIT_ERROR = 901  # BILLING_ERROR is localized in the offline edition.
DAY = 86400
PERIOD = 3 * DAY


def price_cents(raw):
    """Use the original decimal catalog value, never a client-supplied cost."""
    cents = Decimal(raw) * 100
    if not cents.is_finite() or cents <= 0 or cents != cents.to_integral_value():
        raise ValueError("Invalid virtual shop price")
    return int(cents)


def dollars(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"


def balance(player, now=None):
    """One fixed window per profile. Reading a counter never starts a period."""
    now = int(time.time()) if now is None else int(now)
    spent = end = 0
    if "virtual_shop" in player:
        saved = player["virtual_shop"]
        if (not isinstance(saved, dict) or type(saved.get("spent_cents")) is not int
                or not 0 <= saved["spent_cents"] <= LEGACY_LIMIT_CENTS):
            raise ValueError("Invalid virtual shop counter")
        if "reset_at" in saved:
            end = saved["reset_at"]
            if type(end) is not int or end <= 0:
                raise ValueError("Invalid allowance expiry")
        else:
            # Legacy counters cover just the last UTC day. Keep active spend,
            # anchoring that first period to the only time available.
            day = saved.get("day")
            if type(day) is not int:
                raise ValueError("Invalid allowance day")
            if day >= now // DAY and saved["spent_cents"]:
                end = day * DAY + PERIOD
        if now < end:
            spent = saved["spent_cents"]
        else:
            end = 0
    return dict(remaining_cents=max(0, LIMIT_CENTS - spent), limit_cents=LIMIT_CENTS,
                reset_at=end)


def migrate(player):
    saved = player.get("virtual_shop")
    if isinstance(saved, dict) and "reset_at" not in saved:
        funds = balance(player)
        if funds["reset_at"]:
            player["virtual_shop"] = dict(reset_at=funds["reset_at"], spent_cents=saved["spent_cents"])
        else:
            player.pop("virtual_shop")


def status(player):
    now = int(time.time())
    funds = balance(player, now)
    label = dollars(funds["remaining_cents"]) + " left"
    if not funds["reset_at"]:
        return label + " / 72h on first purchase"
    minutes = (funds["reset_at"] - now + 59) // 60
    return label + " / resets in %dh %02dm" % divmod(minutes, 60)


def charge(player, cents):
    """The surrounding packet also rolls this back if the grant fails."""
    if type(cents) is not int or cents <= 0:
        raise ValueError("Missing virtual shop price")
    now = int(time.time())
    funds = balance(player, now)
    if cents > funds["remaining_cents"]:
        return False
    player["virtual_shop"] = {
        "reset_at": funds["reset_at"] or now + PERIOD,
        "spent_cents": LIMIT_CENTS - funds["remaining_cents"] + cents,
    }
    return True
