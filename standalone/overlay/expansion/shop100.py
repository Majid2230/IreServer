"""Solo shop schedule, level packs and the World Boss material exchange."""

# Keep retired rows for saved order history, including the expired gem variants.
# Mixed packs, random draws and trades on the separate market stay intact.
RETIRED = frozenset({
    126302, 126600, 126601, 126602, 126603,              # direct Amber
    127502, 127511,                                      # rotating Bone, both prices
    127504, 127505, 127507, 127513, 127514, 127516,      # rotating Amber and S+ shards
    128315, 128316, 128317, 128318, 128321, 128322, 128323, 128324,
    128652, 128653, 128654, 128655, 128656,              # daily materials
    128662, 128663, 128664, 128665, 128666,
    127152,                                             # retired Amber-only guild pack
})
# ID, suffix, first level, virtual cents, gems, 1M gold sacks, Bone Shards.
PACKS = (
    (128052, 'V',     65, 5999,  3000,  4,  6000),
    (128062, 'VI',    80, 6999,  3500,  5,  7000),
    (128072, 'VII',  100, 7999,  4000,  6,  8000),
    (128082, 'VIII', 120, 8499,  5000,  7,  9000),
    (128092, 'IX',   130, 8999,  6000,  8, 10000),
    (128102, 'X',    140, 9499,  7500, 10, 12000),
    (128112, 'XI',   150, 9999, 12000, 15, 20000),
)
NEW_PACKS = frozenset(p[0] for p in PACKS)
WOUNDS = frozenset(range(98760, 98764))
BLOOD, TEAR, NEEDED = 98762, 98763, 5
LESSER, AMBER, GREATER, REFINED = 97200, 97201, 97202, 97203
MEM_II, MEM_III, MEM_IV, MEM_V = 97751, 97752, 97753, 97754

# Use the ordinary appraisal pools, not the Normal-only Guild Supply variants.
ACCESSORY = {'B':163210, 'A':163215, 'S':163220, 'S+':163225}
SKILL = {'B':163310, 'A':163315, 'S':163320, 'S+':163325,
         'Otherworldly':3220003, 'Heroic':3220006}
# Accessory grade/count, skill shard grade or rarity/count, materials.
LEVEL_REWARDS = {
    128012: ('B',   1, 'B',             2, {LESSER:20}),
    128022: ('A',   2, 'A',             3, {AMBER:30}),
    128032: ('A',   2, 'A',             3, {MEM_II:20, GREATER:20}),
    128042: ('A',   3, 'A',             5, {MEM_II:30, GREATER:30}),
    128052: ('S',   3, 'S',             5, {MEM_II:50, BLOOD:30}),
    128062: ('S',   4, 'S',             6, {MEM_II:100, TEAR:30}),
    128072: ('S+',  3, 'S+',            5, {MEM_III:50, REFINED:30}),
    128082: ('S+',  5, 'S+',            8, {MEM_III:100, REFINED:40}),
    128092: ('S+',  6, 'Otherworldly',  3, {MEM_IV:70, TEAR:50}),
    128102: ('S+',  8, 'Otherworldly',  5, {MEM_IV:100, TEAR:60}),
    128112: ('S+', 10, 'Heroic',        3, {MEM_IV:100, MEM_V:50, TEAR:100}),
}
LEVEL_PACKS = frozenset(LEVEL_REWARDS)


def double_wounds(items):
    """Apply to new World Boss rolls only. Never multiply a saved receipt."""
    for item in items:
        if item and item['item_index'] in WOUNDS:
            item['item_count'] = 2


def bake(tt, cc, active):
    from scripts import local_offers
    products = {r['Index']: r for r in tt['PremiumShop']}
    rows = {int(r['Index']): r for r in cc['PremiumShop']}
    for i in RETIRED:
        assert rows[i]['Category'] != 'BlackMarket'
        rows[i]['Sell'] = '0'
        products[i]['Sell'] = 0
    starts = {r['Level']: r['Start_Exp'] for r in tt['Player']}
    items = {int(r['Index']): r for r in cc['Item']}
    assert NEW_PACKS.isdisjoint(int(r['Index']) for r in cc['Package'])
    for n, (idx, roman, first, cents, gems, sacks, bone) in enumerate(PACKS):
        assert idx not in products and str(idx) not in active
        end = starts[PACKS[n+1][2]] - 1 if n+1 < len(PACKS) else 900000000
        name = 'Level-up Package ' + roman
        values = dict(Index=idx, StartBuyExp=starts[first], EndBuyExp=end, Mileage=cents+1)
        # The client uses the same local payment path as package IV.
        tt['PremiumShop'].append(dict(products[128042], **values))
        row = dict(rows[128042], Name=name, BuyPrice=f'{cents//100}.{cents%100:02}',
                   **{k:str(v) for k,v in values.items()})
        cc['PremiumShop'].append(row)
        for kind, item, count in (('Gem',0,gems), ('Item',96532,sacks), ('Bone',0,bone)):
            cc['Package'].append(dict(Index=str(idx), Name=name, RewardType=kind,
                                      RewardAmount=str(count), ItemIndex=str(item), LevelUp='0'))
        label = dict(Keyword=str(idx), Name=name, Contents='', Tooltip='')
        cc['Localize_EN'].append(dict(label))
        label['Contents'] = local_offers.description(row, local_offers.level_note(idx))
        active[str(idx)] = label
        tt['Localize_EN'].append(label)

    # Preserve product IDs and all original currency and gold sack rows. Keep
    # the standalone scroll offers and unrelated packages untouched.
    ordinary = []
    base = {idx: [] for idx in LEVEL_PACKS}
    for line in cc['Package']:
        idx = int(line['Index'])
        if idx not in LEVEL_PACKS:
            ordinary.append(line)
        elif line['RewardType'] != 'Item' or items[int(line['ItemIndex'])]['Type'] != 'Exp':
            base[idx].append(line)
    cc['Package'] = ordinary
    tt['Package'] = [r for r in tt['Package'] if r['Index'] not in LEVEL_PACKS]
    for idx, (grade, accessories, tier, shards, materials) in LEVEL_REWARDS.items():
        lines = base[idx]
        if not lines or {r['RewardType'] for r in lines} != {'Gem','Bone','Item'}:
            raise ValueError(('Missing level package rewards', idx))
        for item, count in ((ACCESSORY[grade], accessories), (SKILL[tier], shards), *materials.items()):
            if items[item]['Type'] not in ('Box', 'Material') or count <= 0:
                raise ValueError(('Invalid level package item', idx, item))
            lines.append(dict(Index=str(idx), Name=lines[0]['Name'], RewardType='Item',
                              RewardAmount=str(count), ItemIndex=str(item), LevelUp='0'))
        cc['Package'].extend(lines)
        tt['Package'].extend(dict(Index=idx, RewardType=local_offers.REWARD_TYPES[r['RewardType']],
                                  ItemIndex=int(r['ItemIndex']), RewardAmount=int(r['RewardAmount']))
                             for r in lines)

    active['STEP']['Name'] = 'Weekly'
    active['MONTHLYLIMITEDPRODUCT']['Contents'] = 'WEEKLY'
    for idx, row in rows.items():
        if row['BuyType']=='Pay' or idx in RETIRED or int(row['Sell']) != 1:
            continue
        info = active.get(str(idx))
        period = row['SubCategory']
        if not info or period not in ('WeeklyLimited', 'MonthlyLimited', 'MonthlyStep'):
            continue
        prefix = 'Resets every 2 days.' if period=='WeeklyLimited' else 'Resets on Monday.'
        info['Contents'] = prefix + '\r\n' + info['Contents'].replace('monthly item', 'weekly item')

    recipe = 500000 + BLOOD
    assert not any(r['Index'] == recipe for r in tt['Recipe'])
    blood = next(r for r in tt['Item'] if r['Index'] == BLOOD)
    assert not blood['ComposeIndex'] and int(items[BLOOD]['ComposeIndex']) == 0
    blood.update(Compose=1, ComposeIndex=recipe)
    items[BLOOD].update(Compose='1', ComposeIndex=str(recipe))
    price = 4 * blood['SellPrice']
    # Compose consumes its target plus the listed extra ingredients.
    tt['Recipe'].append(dict(Index=recipe, Price=price, UnlockPrice=0, MakeNeedLevel=1,
                             Materials=[dict(Index=BLOOD, Value=NEEDED-1)],
                             ResultIndex=TEAR, ResultCount=1, ResultType=0))
    for idx in (BLOOD, TEAR):
        info = active[str(idx)]
        text = (f'World Boss carving. Combine {NEEDED} Blood of the Wound and {price:,} gold '
                'for 1 Tear of the Wound.\r\n' + info['Contents'].splitlines()[-1])
        info.update(Contents=text, Tooltip=info['Name']+'\r\n'+text)
