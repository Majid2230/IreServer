"""Additional Codex pages and links for Edition 58. Page IDs are save keys."""
from collections import defaultdict
from . import gear

# Grade is the internal item step, not the claim counter. The UI needs an
# exact icon at each threshold, even though a higher grade can satisfy it.
EQUIPMENT = (1, 5, 10, 15, 20, 25, 30)
JEWELS = (5, 10, 15, 20, 25, 30)
AWAKENED = (16, 20, 25, 30)
GEMS = {1:10, 5:10, 10:20, 15:30, 16:40, 20:40, 25:50, 30:60}
SLOTS = ("Head", "Upper", "Lower", "Gloves", "Boots")
DUNGEONS = (215000, 215010, 215020)
# Only the restored shop's active offers. The original Noble Cloak is
# disabled and Pride of the Scout has no acquisition path in solo play.
CLOAKS = {25001:126001, 25006:126002, 25007:126003, 25008:126004,
          25009:126005, 25010:126006, 25002:126007, 25012:126008}


def tracks():
    for idx, title, kind, physical in (
            (741000, "Morgan's hammers", "Hammer", "MorganHammer"),
            (741001, "Advocate's blades", "Tachi", "PhysicalTachi"),
            (741002, "Rector's shields", "OneHand", "PhysicalOneHand")):
        yield idx, title, 0, (physical, *[k + kind for k in ("Fire", "Wind", "Electronic", "Darkness")]), EQUIPMENT
    for idx, title, stem in (
            (741010, "Eruption", "FireExposion"), (741011, "Fume", "WindPoison"),
            (741012, "Surge", "ElectronicStun"), (741013, "Bane", "DarknessWeak")):
        yield idx, title, 0, tuple(stem + k for k in ("Gauntlet", "Blade", "Lance", "Dual")), EQUIPMENT
    yield 741014, "Shadow Soldier", 0, ("ShadowSoldierLance", "ShadowSoldierDual",
                                    "ShadowSoldierPoisonLance", "ShadowSoldierPoisonDual"), EQUIPMENT
    yield 741015, "Lyrius's swords", 0, ("LyriusBlade", "Shade'sBlade", "OldKing'sBlade"), EQUIPMENT
    yield 741016, "Dainn and Einher", 0, ("DainnAxe", "EinherBlade"), EQUIPMENT
    yield 741017, "Vidar's mace", 0, ("VidarHammer",), EQUIPMENT
    yield 741018, "Shadow weapons", 0, ("FireOnlyTachi", "MuninDual", "RectorOneHand"), EQUIPMENT
    yield 741019, "Awakened Breakwater", 0, ("AwakenedBreakwater",), AWAKENED
    for idx, title, stem in (
            (741100, "Sunken Knight", "LostKnightSet"),
            (741101, "Pale", "LyriusShadowSet"),
            (741102, "King's", "OldKingSet"),
            (741103, "Impaler's", "BloodDarknessResistSet"),
            (741104, "Klaus's", "SantaSet"),
            (741105, "Pilgrim's", "Animus")):
        yield idx, title+" armour", 1, tuple(stem+"_"+slot for slot in SLOTS), EQUIPMENT
    yield 741106, "Munin's Shadow Helm", 1, ("MuninShadowSet_Head",), EQUIPMENT
    yield 741107, "Helm of the Veteran", 1, ("ChampionSet_Head",), (25,)
    yield 741200, "Combat accessories", 2, ("AddForce", "DecSpecialAttackCoolTime", "AddShootableAttackPower"), JEWELS
    yield 741201, "Drowned Sailor's Cloak", 2, ("ForgottenCape",), (10,)
    yield 741202, "Sounder's Ring", 2, ("ForgottenRing",), (15,)
    yield 741203, "Feronia's jewels", 2, ("Classic_81000", "Classic_86000", "Classic_91000"), (30,)
    yield 741204, "Cloak of Feronia", 2, ("Classic_25004",), (30,)
    yield 741205, "Sunken Knight's cloaks", 2, ("Classic_25009", "Classic_25010"), (20,25,30)
    yield 741206, "Royal cloaks", 2, ("Classic_25002", "Classic_25006", "Classic_25007"), (20,25,30)
    yield 741207, "Blood and hide", 2, ("Classic_25001", "Classic_25008"), (20,25,30)
    yield 741208, "Deathly Cloak", 2, ("Classic_25012",), (25,30)
    # The starter cloak is unique. Require only its starting grade.
    yield 741209, "Warrior's Cloak", 2, ("Classic_25000",), (25,)


    from . import relic_gear
    for index,(title,category,groups) in enumerate(relic_gear.groups(),742000):
        yield index,title,category,groups,AWAKENED


def pages(tables, csvs):
    used = {x['Index'] for x in tables['Collection']}
    for idx, title, category, groups, thresholds in tracks():
        if idx in used or not 1 <= len(groups) <= 5:
            raise ValueError(("Invalid Codex track", idx))
        used.add(idx)
        name = title + " ({0})"
        gear._localize(tables, csvs, str(idx), name, "")
        for step, grade in enumerate(thresholds, 1):
            row = dict(Index=idx, Name=name, Category=category, Grade=step,
                       CollectItemGroup=list(groups), CollectItemGrade=grade, InfoGrade=grade,
                       GemAmount=GEMS[thresholds[0]] + 10*(step-1))
            tables['Collection'].append(row)
            if csvs['Collection'] is not tables['Collection']:
                csvs['Collection'].append(row.copy())


def _drop_links(tables):
    cards = {v['Index'] for v in tables['Crack']}
    links = defaultdict(set)
    # Read the final playable tables. Some old Rift previews still exist
    # without a summon card. GetCrackType dereferences that card directly.
    for quest in tables['Quest']:
        index, kind = quest['Index'], quest['QuestType']
        if kind == 9 and index//10*10 in DUNGEONS and 1 <= index%10 <= 3:
            key = f"{index//10*10}_0"
        elif kind == 0 and 20001 <= index <= 20062:
            key = f"{index}_{quest['QuestLevel']}"
        elif kind == 3 and index in cards:
            key = f"{index}_0"
        else:
            continue
        for item in quest['DropItems']:
            if item:
                links[item].add(key)
    return links


def _sources(tables, directory, links):
    """Use the same pools as the game. A retired row can still be owned."""
    from WorldUtilities.item_handler_boxes import pools
    from Shop_Handler.catalog import ShopCatalog
    from . import forgotten_rewards
    boxes, forge = pools(directory / 'SystemData_Item.csv')
    shop = ShopCatalog(str(directory / 'SystemData_PremiumShop.csv'))
    def prizes(tiers):
        return {idx for weight, ids in tiers if weight for idx in ids}
    packages = defaultdict(set)
    for part in tables['Package']:
        if part['RewardType'] == 4 and part['RewardAmount']:
            packages[part['Index']].add(part['ItemIndex'])
    sources = set(links)
    sources.add(25000)  # Starter cloak
    for tiers in boxes.values():
        sources.update(prizes(tiers))
    stores = defaultdict(set)
    for key, offer in shop.by_index.items():
        if not shop.is_active_and_sold(offer):
            continue
        if offer['reward_type'] == 'Item':
            stores[key].add(offer['reward_index'])
        elif offer['reward_type'] == 'Box':
            stores[key].update(prizes(forge.get(key, boxes.get(offer['box_drop_index'], ()))))
        elif offer['reward_type'] == 'Package':
            for idx in packages[key]:
                stores[key].add(idx)
                stores[key].update(prizes(boxes.get(idx, ())))
        sources.update(stores[key])
    world = {(v['Index'],v['BossGrade']) for v in tables['WorldBoss']}
    for quest in tables['Quest']:
        if (quest['Index'],quest['QuestLevel']) in world:
            sources.update(quest['DropItems'])
    for encounter in tables['WorldBoss']:
        sources.update(encounter['BonusDropItems'])
    for _, result in forgotten_rewards.ARMORY.values():
        sources.add(result)
    return sources, stores


def link_items(tables, csvs, directory):
    """Run after promotion costs, keeping the original server roll groups."""
    items = {r['Index']:r for r in tables['Item']}
    server = {int(r['Index']):r for r in csvs['Item']}
    shops = {p['Index']:p for p in tables['PremiumShop']}
    links = _drop_links(tables)
    sources, stores = _sources(tables, directory, links)
    variants = set()
    for idx, item in items.items():
        row = server[idx]
        group = item['Group']
        if row['Group'] != group:
            raise ValueError(("Unsynchronized base group", idx))
        # Box appraisal and rerolls rely on the original, sometimes blank,
        # Group. Keep a separate override for the Codex on the server.
        row['CodexGroup'] = ''
        row['RecipeRoutes'] = ''
        category = item['Category']
        if category not in (0, 1, 2):
            continue
        if not group and category in (0, 1):
            base = items[int(item['Localize'])]
            if (not base['Group'] or item['Rarity'] != 'Legendary' or
                    base['Type'] != item['Type'] or base['Category'] != category):
                raise ValueError(("Ambiguous Legendary family", idx))
            group = base['Group']
        if not group and category == 2 and item['Grade'] > 0:
            group = 'Classic_' + item['Localize']
        if group != item['Group']:
            item['Group'] = row['CodexGroup'] = group
        variants.add((category, group, item['Grade']))
        if idx < gear.BASE:
            # The standalone six-cycle UI has all campaign difficulties.
            # Only add exact drop rows, never grant an ineligible rank.
            routes = sorted(links[idx])
            item['DropQuestIndex'] = routes
            row['DropQuestIndex'] = ','.join(routes) or '0_0'
            if idx in CLOAKS:
                offer = shops[CLOAKS[idx]]
                if not offer['Sell'] or offer['RewardIndex'] != idx:
                    raise ValueError(("Unavailable cloak", idx))
                item['ShopBuyIndex'] = [offer['Index']]
            # Several old offers ended in 2000. Others sold a different
            # rank. Only show an offer when this exact item is in its pool.
            offers = [key for key in item['ShopBuyIndex'] if idx in stores[key]]
            item['ShopBuyIndex'] = offers
            row['ShopBuyIndex'] = ','.join(map(str,offers)) or '0'
        elif set(item['DropQuestIndex']) != set(row['DropQuestIndex'].split(',')) - {'0_0'}:
            raise ValueError(("Conflicting expansion links", idx))
    # Follow actual reinforcement, promotion and same-grade ascension links
    # in either table order. Never borrow another family's upgrade path.
    recipes = {r['Index']:r['ResultIndex'] for r in tables['Recipe']}
    available = defaultdict(int)
    hidden = []
    families = {g for page in tables['Collection'] for g in page['CollectItemGroup']}
    pending = list(sources)
    while pending:
        item = items.get(pending.pop())
        if not item or item['Group'] not in families:
            continue
        for nxt in (item['UpgradeIndex'], recipes.get(item['ComposeIndex'])):
            if not nxt or nxt in sources:
                continue
            if (items[nxt]['Group']==item['Group'] and items[nxt]['Category']==item['Category']
                    and items[nxt]['Grade'] >= item['Grade']):
                sources.add(nxt)
                pending.append(nxt)
    for item in items.values():
        group, idx = item['Group'], item['Index']
        if group not in families or item['Category'] not in (0,1,2):
            continue
        if idx not in sources:
            hidden.append(idx)
            if idx >= gear.BASE and item['DropQuestIndex']:
                # Legacy pieces still need their original boss material when
                # upgrading. The farm link and the recipe have separate uses.
                server[idx]['RecipeRoutes'] = server[idx]['DropQuestIndex']
                item['DropQuestIndex'] = []
                server[idx]['DropQuestIndex'] = '0_0'
            continue
        available[group] = max(available[group], item['Grade'])
    for page in tables['Collection']:
        for group in page['CollectItemGroup']:
            if (page['Category'], group, page['InfoGrade']) not in variants:
                raise ValueError(("Missing Codex preview", page['Index'], group, page['InfoGrade']))
            if available[group] < page['InfoGrade']:
                raise ValueError(("Unreachable Codex goal", page['Index'], group, page['InfoGrade']))
    return sorted(hidden)
