"""Earned cape colors and exact Rift trophies for the solo Outer Court."""
from typing import NamedTuple

from . import bosses, duel, gear, return_gear, returns


class Trophy(NamedTuple):
    index: int
    title: str
    source: str


CATEGORIES = ("Mythical weapons", "Chaos weapons", "Mythical armor", "Chaos armor", "Chaos relics")
DYES = ("Burgundy", "Teal", "Violet", "Gold", "Ivory", "Midnight blue")
COSTS = (0, 1, 2, 3, 4)
CODEX = 495  # Includes Forgotten Relics and Old Breakwater. Existing seals stay unlocked.


def _gallery():
    """Use active clear rewards, never the shared Codex group or retired lines."""
    pages = [[] for _ in CATEGORIES]
    variants = {}
    from . import rifts

    def armories():
        # Append new reward lines after all existing trophies, so a saved
        # category and position still point at the same piece on upgrade.
        for returning in (False, True):
            for depth, rarity in ((5, "Mythical"), (6, "Mythical"), (6, "Chaos")):
                profiles = ([p for d, p in return_gear.PROFILES if d == depth]
                            if returning else range(5))
                for profile in profiles:
                    if (depth,profile) in ((5,12),(5,13)) and returning:
                        continue
                    boss = (rifts.return_name(depth, profile) if returning
                            else bosses.RIFTS[(depth-4)*5+profile].name)
                    yield depth, profile, rarity, boss

        for rarity in gear.bonus_tiers(5,12):
            yield 5,12,rarity,rifts.return_name(5,12)

    for depth, profile, rarity, boss in armories():
        leader = returns.WINGS.get((depth,profile),profile)
        chance = dict(rifts.rates(depth,leader))[rarity]
        if (depth,leader) in returns.PARTIES:
            boss = returns.TITLES[rifts.index(depth,leader)]
            chance /= len(returns.members(depth,leader))
        pool = gear.bonus_gear(depth, profile, rarity)
        source = f"Depth {depth} / {boss}. {rifts.percent(chance)} on victory"
        source += f", one of {len(pool)} pieces." if len(pool) > 1 else "."
        for index in pool:
            if profile >= 5:
                armor = return_gear.is_armor(index)
                title = return_gear.title(index)
            else:
                line = (index - gear.BASE) % 2000 // 40
                armor = line >= 10
                if armor:
                    family, slot = divmod(line - 10, 5)
                    title = gear.FAMILIES[depth][family] + " " + gear.SLOTS[slot]
                else:
                    title = gear.APEX[4 + (index - gear.BASE) // 20000, line][0]
            category = 2 * int(armor) + int(rarity == "Chaos")
            pages[category].append(Trophy(index, title, source))
            # Each active grade-16 drop upgrades in place to grade 30.
            for item in range(index, index + 15):
                if item in variants:
                    raise ValueError(("Duplicate trophy line", item))
                variants[item] = index
    names = (*gear.RELIC_NAMES.values(), *("Eclipse " + slot for slot in gear.ACCESSORIES))
    for index, title in zip(gear.SUN_CHAOS, names):
        pages[4].append(Trophy(index, title, f"Depth 6 / Unsetting Sun. {rifts.percent(rifts.SUN_RELIC)} Chaos. Every {gear.SUN_INTERVAL} victories, missing pieces first."))
        variants[index] = index
    return pages, variants


GALLERY, VARIANTS = _gallery()
ALL = frozenset(VARIANTS.values())


def _owned(slots):
    return {VARIANTS[slot["item_index"]] for slot in slots
            if slot.get("item_count", 0) > 0 and slot.get("item_index") in VARIANTS}


def record_items(player, before=()):
    """Register actual inventory ownership, including a pre-update item being sold."""
    acquired = _owned(before) | _owned(player.get("inventory", ()))
    if acquired:
        player["honor_trophies"] = sorted(acquired | ALL.intersection(player.get("honor_trophies", ())))


def _claims(player):
    from WorldUtilities.item_handler_part3 import _collection_levels
    return sum(_collection_levels(player.get("collections")).values())


def open_page(p, s, now):
    record_items(p)
    s["page"] = "honor"
    if _claims(p) >= CODEX:
        s["codex_seal"] = True


def _owns(s, color):
    return color == 0 or (color == 5 and s.get("codex_seal")) or (
        0 < color < 5 and color in s.get("dyes", ()))


def tint(s):
    color = s.get("dye", 0)
    return color if type(color) is int and _owns(s, color) else 0


def _medals(s):
    wins = {n for n in range(11) if s.get("live_wins", {}).get(str(n), 0) > 0}
    rivals = len(wins.intersection(range(7)))
    routes = len(wins.intersection(range(8, 11)))
    classes = len(set(s.get("classes", ())).intersection(range(7)))
    return (
        ("First victory", int(bool(wins)), 1, 1),
        ("Different rivals", rivals, 3, 1),
        ("Arena circuit", rivals, 7, 2),
        ("The Last Oath", int(7 in wins), 1, 1),
        ("Expedition routes", routes, 3, 2),
        ("No-hit wins", s.get("flawless", 0), 1, 1),
        ("Counter wins", s.get("counters", 0), 1, 1),
        ("Weapon classes", classes, 7, 2),
    )


def balance(s):
    # Derive both earnings and spending. Reopening a page can never mint badges.
    earned = sum(pay for _, n, goal, pay in _medals(s) if n >= goal)
    spent = sum(COSTS[c] for c in set(s.get("dyes", ())) if c in range(1, 5))
    return earned + s.get("weekly_badges", 0) - spent


def _weekly(p, s, now):
    week = (now // 86400 + 3) // 7
    wins = set(s.get("week_wins", ())) if s.get("live_week") == week else set()
    done = len(wins.intersection(range(11)))
    if p.get("character_level", 1) < 120:
        return "Unlock at level 120", done, False
    if s.get("badge_week", -1) >= week:
        return "Claimed this week", done, False
    return ("Claim 1 badge", done, True) if done >= 3 else ("In progress", done, False)


def screen(p, s, now):
    page = s["page"]
    if page == "honor":
        return ("Hall of Honors", f"{balance(s)} badges   /   Cape   {DYES[tint(s)]}",
                "Earn badges in real-time challenges. Dyes change your cape in those fights.", 17,
                ["Trophy gallery", "Cape dyes", "Badge ledger", "Weekly oath", "Codex seal", "Back"])
    if page == "honor_gallery":
        seen = ALL.intersection(p.get("honor_trophies", ()))
        labels = [f"{label}   {sum(t.index in seen for t in group)}/{len(group)}"
                  for label, group in zip(CATEGORIES, GALLERY)]
        return ("Trophy gallery", f"{len(seen)} of {len(ALL)} found",
                "Every grade counts. Upgrading or selling a recorded piece keeps its mark.", 20,
                labels + ["Back"])
    if page == "honor_piece":
        group, pos = s["trophy_group"], s["trophy_pos"]
        entries = GALLERY[group]
        pos%=len(entries)
        item = entries[pos]
        status = "Missing"
        if item.index in _owned(p.get("inventory", ())):
            status = "Owned"
        elif item.index in p.get("honor_trophies", ()):
            status = "Found"
        return (item.title, f"{CATEGORIES[group]}   {pos+1}/{len(entries)}   /   {status}",
                item.source, 20, ["Previous", "Next", "Next missing", "Back"])
    if page == "honor_dyes":
        labels = []
        for i, price in enumerate(COSTS):
            suffix = "Worn" if tint(s) == i else "Equip" if _owns(s, i) else f"{price} badge" + ("s" if price != 1 else "")
            labels.append(f"{DYES[i]}   /   {suffix}")
        return ("Cape dyes", f"{balance(s)} badges   /   Wearing {DYES[tint(s)]}",
                "Select a dye to review its cost. Midnight blue is the Codex reward.", 17,
                labels + ["Back"])
    if page == "honor_buy":
        color = s["dye_choice"]
        price = COSTS[color]
        action = "Unlock and equip" if balance(s) >= price else "Earn more badges"
        return (DYES[color] + " cape", f"Cost   {price}   /   Badges   {balance(s)}",
                "Each dye is permanent. Switch between unlocked colors for free.", 17, [action, "Back"])
    if page == "honor_ledger":
        start = s["ledger"] * 4
        labels = [f"{title}   {min(n, goal)}/{goal}   +{pay}"
                  for title, n, goal, pay in _medals(s)[start:start+4]]
        return ("Badge ledger", f"{balance(s)} available   /   Page {s['ledger']+1} of 2",
                "Badges arrive automatically. Select a feat for details. Practice never counts.", 12,
                labels + ["Turn page", "Back"])
    if page == "honor_feat":
        i = s["feat"]
        title, n, goal, pay = _medals(s)[i]
        detail = ("Win a ranked real-time duel or finish a real-time expedition.",
                  "Defeat three different real-time Arena rivals.",
                  "Defeat all seven real-time Arena rivals to open the finale.",
                  "Win the Arena finale after beating all seven rivals.",
                  "Clear all three real-time expeditions.",
                  "Finish a real-time victory without being hit in any chamber.",
                  "Win after dodging on impact to counter an attack.",
                  "Win with each equipped weapon class. Change equipment in camp.")[i]
        if i == 7:
            missing = next((name for j, name in enumerate(duel.CLASSES) if j not in s.get("classes", ())), None)
            if missing:
                detail = f"Win with each equipped class. Try {missing} next."
        return (title, f"{min(n, goal)}/{goal}   /   +{pay}   /   " + ("Earned" if n >= goal else "In progress"),
                detail, 12, ["Back"])
    if page == "honor_week":
        action, done, _ = _weekly(p, s, now)
        return ("Weekly oath", f"Level 120   /   {min(done, 3)} of 3   /   +1 badge",
                "Beat 3 different real-time rivals or routes. Resets Monday at 00:00 UTC.", 12,
                [action, "Back"])
    if page == "honor_codex":
        claimed = _claims(p)
        action = "Equip midnight blue" if claimed >= CODEX or s.get("codex_seal") else "Seal locked"
        return ("The Last Chapter", f"Codex   {claimed}/{CODEX}   /   Midnight blue",
                "Claim every grade in the Collection Book to unlock the midnight blue cape.", 21,
                [action, "Back"])
    raise ValueError("Unknown honors page")


def play(p, s, a, now):
    page = s["page"]
    if type(a) is not int or not 0 <= a < len(screen(p, s, now)[4]):
        raise ValueError("Unknown honors action")
    if page == "honor":
        s["page"] = ("honor_gallery", "honor_dyes", "honor_ledger", "honor_week", "honor_codex", "front")[a]
        if a == 2:
            s["ledger"] = 0
    elif page == "honor_gallery":
        if a == 5:
            s["page"] = "honor"
        else:
            s.update(page="honor_piece", trophy_group=a, trophy_pos=0)
    elif page == "honor_piece":
        group = GALLERY[s["trophy_group"]]
        if a == 3:
            s["page"] = "honor_gallery"
        else:
            for distance in range(1, len(group)+1):
                pos = (s["trophy_pos"] + (-distance if a == 0 else distance)) % len(group)
                if a != 2 or group[pos].index not in p.get("honor_trophies", ()):
                    s["trophy_pos"] = pos
                    break
    elif page == "honor_dyes":
        if a == 5:
            s["page"] = "honor"
        elif _owns(s, a):
            s["dye"] = a
        else:
            s.update(page="honor_buy", dye_choice=a)
    elif page == "honor_buy":
        color = s.pop("dye_choice")
        s["page"] = "honor_dyes"
        if a == 0:
            if balance(s) >= COSTS[color]:
                s["dyes"] = sorted(set(s.get("dyes", ())) | {color})
                s["dye"] = color
            else:
                s.update(page="honor_ledger", ledger=0)
    elif page == "honor_ledger":
        if a < 4:
            s.update(page="honor_feat", feat=s["ledger"]*4+a)
        elif a == 4:
            s["ledger"] = 1-s["ledger"]
        else:
            s["page"] = "honor"
    elif page == "honor_feat":
        s["page"] = "honor_ledger"
    elif page == "honor_week":
        if a == 1:
            s["page"] = "honor"
        elif _weekly(p, s, now)[2]:
            s["badge_week"] = (now // 86400 + 3) // 7
            s["weekly_badges"] = s.get("weekly_badges", 0) + 1
    elif page == "honor_codex":
        if a == 1:
            s["page"] = "honor"
        elif _claims(p) >= CODEX or s.get("codex_seal"):
            s.update(codex_seal=True, dye=5, page="honor")
