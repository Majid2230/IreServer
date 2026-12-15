"""Equipment from the three Depth I prelude fights and the guard's awakening.

The client and server share the same grade tracks. A hundred IDs per line
leaves every grade in the final two digits. Accessories have a single native
grade. Awakening is a separate transaction from reinforcement and promotion.
"""
from copy import deepcopy

from . import gear

BASE = 3_200_000
LIMIT = 3_210_000
FANG, CLOAK, HAMMER, RING, GUARD = 3_200_006, 3_200_110, 3_200_211, 3_200_315, 3_200_401
ARMOR = tuple(BASE + 501 + 100 * slot for slot in range(5))
BREAKWATER = 3_201_016
EARLY = ((FANG, CLOAK), (HAMMER, RING), (GUARD, *ARMOR))

_SLOTS = ("Head", "Upper", "Lower", "Gloves", "Boots")
GROUPS = ("ForgottenFang", "ForgottenCape", "ForgottenHammer", "ForgottenRing",
          "ForgottenGuard", *("OldBreakwater_" + s for s in _SLOTS), "AwakenedBreakwater")
NAMES = ("Lantern Fang", "Drowned Sailor's Cloak", "Hollow Hammer", "Sounder's Ring",
         "Harbor Guard", *("Old Breakwater " + s for s in
                           ("Helm", "Cuirass", "Cuisses", "Gloves", "Boots")), "Breakwater")
# RelicsEffects.Suit derives an armor family's ID by subtracting the slot
# number from the localization key. The five armor keys must be consecutive.
KEYS = tuple(str(BASE + (5000 + line - 5 if 5 <= line <= 9 else 100 * line))
             for line in range(len(NAMES)))
_GUARD = "A perfect guard restores 10% of maximum stamina."
_LORE = (
    "A lantern burns in the fuller. Wind strikes restore 2% of damage dealt as HP, up to 1% of maximum HP per hit.",
    "Its hem still drips salt water. Wind resistance +3%. Stamina recovery +5%.",
    "The bell inside the head rings on every third consecutive hit, dealing 30% more stagger.",
    "A brass sounding weight worn smooth by the tide. Deal 8% more damage to staggered enemies.",
    _GUARD + " Awaken this shield into Breakwater in Depth IV.",
    *("The harbor watch wore this against the weight of the sea. High physical defense, weak elemental resistance.",) * 5,
    "Harbor Guard awakened in Depth IV. " + _GUARD,
)


def _cape(item, items):
    # Native cloaks start at A. Give this C cloak the economy and open
    # slots of a C accessory, while keeping the Sunken Knight's blue cloth.
    budget = items[80002]
    for field in ("SellPrice", "MaxGemSocket", "MinShardSlot", "MaxShardSlot",
                  "DisassembleRewardAmount"):
        item[field] = budget[field]
    item.update(Grade=10, Step=5, LimitShardSlot=item["MaxShardSlot"])
    # AddWindResist is 30 basis points per point. AddRecoveryST is 100.
    gear._skill(item, [(12, 10), (2, 5)])


def _guard(item, items):
    # Rector provides the OW upgrade and slot costs, but its curse and
    # reduced attack don't belong on a physical shield. Use the Blades of
    # Echo curve, reserving a little of the converted OW budget for guard.
    grade = item["Grade"]
    physical = items[755000 + grade - 1]
    gear._skin(item, items[755030])
    gear._attack(item, gear._power(physical) * 1.15, gear._tc(physical) * 1.15, 0.)
    item["Ability"].update(AbnormalType=-1, TcAbnormalPower=0.)
    gear._raw(item)["AbnormalPower"] = 0.
    item["Lookup"].update(BonusAbnormalPower=0, BonusAttackPower=physical["Lookup"]["BonusAttackPower"])
    item.update(BonusReset=physical["BonusReset"], RandomSkillIndex=physical["RandomSkillIndex"])


def _armor(item, items, slot):
    # Start with the King's native OW growth and trade elemental defenses
    # for plate. Apply the same trade to plus progression at every grade.
    gear._skin(item, items[56500 + slot * 5000])
    raw = gear._raw(item)
    for field, factor in zip(gear._FIELDS, (1.18, 1.04, .72, .72, .72, .72)):
        raw[field] = type(raw[field])(gear._round(raw[field] * factor))
        tc = "Tc" + field
        item["Ability"][tc] = gear._fp(item["Ability"][tc] * factor)
    gear._skill(item, [((38, 5, 1, 25, 3)[slot], 4 + item["Grade"] // 5)])


def apply(tables, csvs):
    """Bake native Unity item, ability, recipe and English records and server mirrors."""
    items = {item["Index"]: item for item in tables["Item"]}
    rows = {int(row["Index"]): row for row in csvs["Item"]}
    if any(BASE <= i < LIMIT for i in items.keys() | rows.keys()):
        raise ValueError("Forgotten equipment range already in use")
    if set(KEYS).intersection(r["Keyword"] for r in tables["Localize_EN"]):
        raise ValueError("Forgotten equipment names already in use")
    emitted = set()
    # Each non-accessory is a contiguous native grade track. Avoid duplicate
    # localization keys such as the Blood Memory copies of Morgan's Hammer.
    sources = (35999, 25009, 50010, 80004, 755250,
               *(56400 + 5000 * slot for slot in range(5)), 1655015)
    starts = (FANG, CLOAK, HAMMER, RING, GUARD, *ARMOR, BREAKWATER)
    for line, (first, donor) in enumerate(zip(starts, sources)):
        card = next((175600 + k for k, pool in enumerate(EARLY) if first in pool), None)
        last = first if first in (CLOAK, RING) else first - first % 100 + 30
        for j in range(first, last + 1):
            source = donor + j - first
            item = deepcopy(items[source])
            item.update(Index=j, Group=GROUPS[line], Localize=KEYS[line],
                        DropQuestIndex=[f"{card}_0"] if card else [],
                        UpgradeIndex=0, Compose=0, ComposeIndex=0)
            if first == CLOAK:
                _cape(item, items)
            elif first == RING:
                # Remove the specimen's unrelated Strength Ring passive.
                gear._skill(item, [])
            elif first == GUARD:
                _guard(item, items)
            elif first in ARMOR:
                _armor(item, items, line - 5)
            elif first == BREAKWATER:
                gear._skin(item, items[1655279])
            grade = item["Grade"]
            if grade != j % 100:
                raise ValueError(("Unexpected Forgotten item grade", j, source, grade))
            if j < last:
                if grade % 5:
                    if item["UpgradeExp"] <= 0:
                        raise ValueError(("Missing Forgotten upgrade cost", j))
                    item["UpgradeIndex"] = j + 1
                else:
                    item["Compose"] = 2
                    gear._recipe(tables, item, j + 1, 97200, grade // 5, 4 * max(1, item["SellPrice"]))
            gear._emit(tables, csvs, rows[source], item, NAMES[line], _LORE[line], emitted)
