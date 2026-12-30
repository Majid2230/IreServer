"""English labels for the restored 2.5.1 solo offers, for the in-game shop.

PremiumShopPopup appends item/package rows and mileage itself. The exceptions
are currency, login extras and the reinforcement packs, whose level gates
exist only in the server's Package export.
"""
import csv
from decimal import Decimal
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "DB_Data"
REWARD_TYPES = {"Gold": 1, "Gem": 2, "Bone": 3, "Item": 4, "Package": 10}
# PremiumShopPopup skips its item list for subcategories 2-4. The remaining
# categories determine which reset or sequence the server applies.
SUBCATEGORIES = {
    "Default": 1, "WeaponUpgradePack": 3, "ArmorUpgradePack": 4,
    "MonthlyGem": 5, "MonthlyDungeon": 8, "MonthlyPremium": 9, "MonthlyGuild": 10,
    "DailyLimited": 11, "WeeklyLimited": 12, "MonthlyLimited": 13,
}
LOGIN_REWARDS = {
    125100: ("Daily Gems", "", ""),
    125101: ("Daily Expansion Keys", " and 2 Expansion Keys", ", 2 keys and 10 Lesser Amber"),
    125102: ("Daily Premium Pack", "", ", 600 Bone Shards and 100,000 gold"),
}
# PostBox formats these with the ordinal UTC login day, not the number claimed.
SHOP_STRINGS = {
    "PostMonthlyGemReward": ("Daily Gems", "Day {0} of 29"),
    "PostMonthlyDungeonReward": ("Daily Expansion Keys", "Day {0} of 29"),
    "PostMonthlyPremiumReward": ("Daily Premium Pack", "Day {0} of 29"),
    "MonthlyGem": ("Daily Gems", "Sign in for daily gems. {0} day(s) left."),
    "ALREADY_EXIST_MOTHLY_ITEM": ("Daily rewards", "Claim again when the 30 days end."),
    "BILLING_ERROR": ("Virtual shop", "+$40 daily. Unused credit carries over."),
    "PostGuildGemReward": ("Gem Bonus", "{0} sent gems."),
    "MILEAGE": ("Mileage", '[sprite "Icon_Mileage"] Mileage +{0}'),
    # 80801 has no expiration timer. String.Format ignores the unused time.
    "EXTINCTIONMILEAGE": ('[sprite "Icon_Mileage"] Mileage {0}', "Mileage carries over."),
}
TITLES = {
    125163: "3rd Anniversary Gems",
    125164: "Gem x12,500",
    127509: "Unknown A Skill Shard x2",
    128300: "Weapon Reinforcement",
    128301: "Weapon Reinforcement II",
    128302: "Early Weapon Pack II",
    128310: "Armour Reinforcement",
    128311: "Armour Reinforcement II",
    128312: "Early Armour Pack II",
    128315: "Peculiar Gauntlet Pack",
    128340: "Expansion/Rift Armour",
    126005: "Sunken Knight Blue Cloak",
    126006: "Sunken Knight Red Cloak",
    128650: "1mil Gold Sack x2",
    128655: "Broken Sword x3",
    128656: "Broken Helm x3",
    128700: "Shard Slot Materials",
}
NOTES = {
    125105: "Use one pass in Inventory to change your name.",
    128320: "Appraise the box for a Grade S Rift weapon.",
    128330: "Appraise the box for a Grade S Expansion weapon.",
    128340: "Appraise the boxes for 3 Grade S Rift or Expansion armour pieces.",
    128650: "Sell both sacks in Inventory for 2,000,000 gold.",
    128655: "Use these materials to transcend weapons.",
    128656: "Use these materials to transcend armour.",
    128657: "Sell the sack in Inventory for 500,000 gold.",
    128700: "Use gems and Refined Amber to open shard slots.",
}


def _rows(table):
    with (DATA / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def _products():
    return {int(r["Index"]): r for r in _rows("PremiumShop") if r["BuyType"] == "Pay"}


def _packages():
    packages = {}
    for r in _rows("Package"):
        packages.setdefault(int(r["Index"]), []).append(r)
    return packages


def _limit(row):
    category = row["SubCategory"]
    count = int(row["LimitBuyCount"])
    if category == "MonthlyGuild":  # each step is consumed until Monday
        return "Claim once a week."
    if category.endswith("Limited"):
        period = {"DailyLimited": "a day", "WeeklyLimited": "every 2 days", "MonthlyLimited": "a week"}[category]
        times = "once" if count == 1 else f"up to {count} times"
        return f"Claim {times} {period}."
    return "Claim once per character." if count else "Repeatable."


def _price(row):
    # Use the original catalog's USD amount. Solo Android represents a
    # restored offer as zero gems, so the patched Unity price is unusable.
    amount = Decimal(row["BuyPrice"])
    if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")):
        raise ValueError(f"Invalid virtual price for {row['Index']}")
    return f"Virtual ${amount:.2f}"


def _reinforcement(rows):
    # Both armour II packs actually end in a weapon shard (97017).
    rewards = {
        97007: "C Weapon Shards", 97012: "B Weapon Shards", 97017: "A Weapon Shards",
        97107: "C Armour Shards", 97112: "B Armour Shards", 97117: "A Armour Shards",
        164010: "Weapon Boxes (C-S)", 164020: "Armour Boxes (C-S)",
    }
    gems, *items = rows
    lines = [f"{int(gems['RewardAmount']):,} gems now. Check your Inbox at"]
    for item in items:
        lines.append(f"Lv{item['LevelUp']}  {item['RewardAmount']} {rewards[int(item['ItemIndex'])]}")
    return "\r\n".join(lines)


def level_note(index):
    # Package rows show the box name and count, but the grade is otherwise
    # conveyed by colour alone in the native purchase confirmation.
    from expansion.shop100 import LEVEL_REWARDS
    grade, _, tier, _, _ = LEVEL_REWARDS[index]
    return f"{grade} accessories · {tier} skill shards"


def description(row, note):
    limit = "Claim every 30 days." if int(row["Index"]) in LOGIN_REWARDS else _limit(row)
    return "\r\n".join(filter(None, (f"{_price(row)} · {limit}", note)))


def offer_labels():
    """Return {string product ID: (title, popup text)} for all former Pay rows."""
    from expansion.shop100 import LEVEL_PACKS
    names = {r["Keyword"]: r["Name"] for r in _rows("Localize_EN")}
    packages = _packages()
    items = {int(r["Index"]): r for r in _rows("Item")}
    labels = {}
    for index, row in _products().items():
        title = TITLES.get(index, names[str(index)])
        amount = int(row["RewardAmount"])
        note = NOTES.get(index, "")
        if index in LOGIN_REWARDS:
            title, first, daily = LOGIN_REWARDS[index]
            note = (f"Get {amount:,} gems{first} now.\r\n"
                    f"Sign in each of the next 29 days (UTC) for {row['DailyRewardAmount']} gems"
                    f"{daily} in your Inbox. Missed days expire.")
        elif row["RewardType"] in ("Gem", "Bone"):
            unit = "gems" if row["RewardType"] == "Gem" else "Bone Shards"
            note = f"Get {amount:,} {unit}."
        elif row["SubCategory"] in ("WeaponUpgradePack", "ArmorUpgradePack"):
            note = _reinforcement(packages[index])
        elif row["SubCategory"] == "MonthlyGuild":
            step = index - 127152
            title = f"Gem Reward {step}"
            direct, mail = (int(r["RewardAmount"]) for r in packages[index])
            note = f"Get {direct:,} gems now and {mail:,} in your Inbox."
            if step > 1:
                note += f" Claim Gem Reward {step-1} first."
        elif 126000 <= index <= 126008:
            cloak = items[int(row["RewardIndex"])]
            title = TITLES.get(index, names[cloak["Localize"]])
            slots = int(cloak["MinShardSlot"])
            note = f"Includes {slots} open skill shard slot{'s' if slots != 1 else ''}."
        elif index in LEVEL_PACKS:
            note = level_note(index)
        elif 128315 <= index <= 128318:
            note = "Appraise 3 S+ weapons. Each chest has a 10% chance of an Otherworldly weapon."
        elif 128000 <= index <= 128008:
            note = "Appraise the weapon in Inventory."
        labels[str(index)] = " ".join(title.split()), description(row, note)
    return labels


def update_descriptions(by_key):
    labels = {**offer_labels(), **SHOP_STRINGS}
    for key, (name, text) in labels.items():
        by_key[key].update(Name=name, Contents=text)
    return len(labels)


def audit_descriptions(by_key, shop, packages):
    """Verify the serialized text and the client rows used to add reward lines."""
    labels = offer_labels()
    if len(labels) != (99 if "128052" in labels else 92):
        raise ValueError("Unexpected local offer count")
    for key, (name, text) in {**labels, **SHOP_STRINGS}.items():
        row = by_key[key]
        if (row["Name"], row["Contents"]) != (name, text):
            raise ValueError(f"Incorrect local reward label {key}")
    expected = _packages()
    for index, product in _products().items():
        row = shop[index]
        fields = ("RewardIndex", "RewardAmount", "DailyRewardAmount", "Mileage",
                  "MustBuyIndex", "StartBuyExp", "EndBuyExp")
        limit = 1 if int(product["DailyRewardAmount"]) else int(product["LimitBuyCount"])
        if (row["SubCategory"] != SUBCATEGORIES[product["SubCategory"]]
                or row["RewardType"] != REWARD_TYPES[product["RewardType"]] or row["LimitBuyCount"] != limit
                or any(row[key] != int(product[key]) for key in fields)):
            raise ValueError(f"Incorrect local reward terms {index}")
        if product["RewardType"] == "Package":
            actual = [(r["RewardType"], r["ItemIndex"], r["RewardAmount"])
                      for r in packages if r["Index"] == index]
            wanted = [(REWARD_TYPES[r["RewardType"]], int(r["ItemIndex"]), int(r["RewardAmount"]))
                      for r in expected[index]]
            if actual != wanted:
                raise ValueError(f"Incorrect local package rewards {index}")
    return len(labels) + len(SHOP_STRINGS)
