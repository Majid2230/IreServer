"""Cumulative virtual USD wallet for the original Pay catalog."""
from decimal import Decimal
from expansion import shop_clock

DAILY_CENTS = 4_000
LEGACY_LIMIT_CENTS = 100_000
LIMIT_ERROR = 901
DAY = 86400


def price_cents(raw):
    """Use the original decimal catalog value, never a client-supplied cost."""
    cents = Decimal(raw) * 100
    if not cents.is_finite() or cents <= 0 or cents != cents.to_integral_value():
        raise ValueError("Invalid virtual shop price")
    return int(cents)


def dollars(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"


def _opening(player, saved):
    if saved is None:
        return DAILY_CENTS
    if (not isinstance(saved, dict) or type(saved.get("spent_cents")) is not int
            or not 0 <= saved["spent_cents"] <= LEGACY_LIMIT_CENTS):
        raise ValueError("Invalid virtual shop counter")
    if "reset_at" in saved:
        end = saved["reset_at"]
        if type(end) is not int or end <= 0:
            raise ValueError("Invalid allowance expiry")
    else:
        day = saved.get("day")
        if type(day) is not int:
            raise ValueError("Invalid allowance day")
        end = (day + 1) * DAY
    # Prior spending counts against day one only. Use the previous saved
    # login if Android has never synced. Changing the date before an upgrade
    # must not turn an active counter into an expired one.
    last = int(player.get("last_login") or 0)
    if shop_clock._clock and shop_clock._clock.net_tick:
        last = shop_clock._clock.net_tick // 1000
    return DAILY_CENTS if last >= end else max(0, DAILY_CENTS - saved["spent_cents"])


def balance(player):
    """Read without writing. Missed days accrue even with the app closed."""
    now = shop_clock.elapsed()
    saved = player.get("virtual_shop")
    if isinstance(saved, dict) and "balance_cents" in saved:
        funds, due = saved["balance_cents"], saved.get("next_credit")
        if type(funds) is not int or funds < 0 or type(due) is not int or due <= 0:
            raise ValueError("Invalid virtual shop wallet")
        days = max(0, 1 + (now - due) // DAY)
        funds += days * DAILY_CENTS
        due += days * DAY
    else:
        funds, due = _opening(player, saved), now + DAY
    return dict(remaining_cents=funds, daily_cents=DAILY_CENTS,
                next_credit=due, seconds_left=due-now)


def _store(player, funds, cost=0):
    player["virtual_shop"] = dict(balance_cents=funds["remaining_cents"]-cost,
                                  next_credit=funds["next_credit"])


def migrate(player):
    _store(player, balance(player))


def status(player):
    funds = balance(player)
    minutes = (funds["seconds_left"] + 59) // 60
    return dollars(funds["remaining_cents"]) + " banked / +$40 in %dh %02dm" % divmod(minutes, 60)


def credit(player, cents):
    """Bank a fixed virtual credit without moving the daily accrual boundary."""
    if type(cents) is not int or cents <= 0:
        raise ValueError("Invalid virtual shop credit")
    funds = balance(player)
    funds["remaining_cents"] += cents
    _store(player, funds)
    return funds["remaining_cents"]


def charge(player, cents):
    """Commit the debit and reward together inside the purchase packet."""
    if type(cents) is not int or cents <= 0:
        raise ValueError("Missing virtual shop price")
    funds = balance(player)
    if cents > funds["remaining_cents"]:
        return False
    _store(player, funds, cents)
    return True
