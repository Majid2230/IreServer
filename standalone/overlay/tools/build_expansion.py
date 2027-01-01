"""Build the private edition from the supplied catalog and local revision 8."""
import argparse, csv, hashlib, json, shutil, struct, sys
from copy import copy
from collections import Counter
from pathlib import Path
import UnityPy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from expansion import bosses, gear, rifts, world, world_rules, vanilla_bosses, progression
from scripts import local_offers
PATCH=ROOT/'patch/Android/251'
FILES={
    'gamedata.10birds':('MonsterAction','MonsterAffect'),
    'defaultdata.10birds':('Quest','Item','Monster','Player','Achievement','PlayerSkill'),
    'collectionbooks.10birds':('Collection',),
    'premiumshop.10birds':('PremiumShop',),
    'crack.10birds':('Crack',),
    'inventorydata.10birds':('Recipe','Transcendence','BonusPassiveUpgrade','PresetSlot'),
    'worldboss.10birds':('WorldBoss',),
    'localize.en':('Localize_EN',),
    'localize.fallback':('Localize_EN',)
}

def csvread(path):
    with path.open(encoding='utf-8-sig', newline='') as f:return list(csv.DictReader(f))
def emit(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def package(name):
    path=PATCH/'8'/name
    if not path.exists():path=ROOT/'Bundles/Android/251/251'/name
    return UnityPy.load(str(path))

def objects(env,keys):
    rows={obj.peek_name().removeprefix('SystemData_'):obj for obj in env.objects if obj.type.name=='MonoBehaviour'}
    return {key:rows[key] for key in keys}

def script_slots(env):
    # In the supplied Unity v15 files each behaviour has a script PPtr in
    # its payload and an independent index into the file's MonoScript table.
    for obj in env.objects:
        if obj.type.name!='MonoBehaviour':continue
        f=obj.assets_file
        if f.header.version!=15 or f.header.endian!='<':
            raise ValueError(('unexpected Unity serialization format',obj.path_id))
        ref=struct.unpack_from('<iq',obj.get_raw_data(),16)
        slot,=(i for i,s in enumerate(f.script_types)
               if (s.local_serialized_file_index,s.local_identifier_in_file)==ref)
        yield obj,slot

def restore_game_scripts(env):
    # UnityPy shares one SerializedType for the identically shaped player
    # and monster tables. Give each writer its own script index.
    for obj,slot in script_slots(env):
        obj.serialized_type=copy(obj.serialized_type)
        obj.serialized_type.script_type_index=slot

def verify_script_slots(env,name):
    # Re-reading SerializedType would repeat the aliasing. Read the actual
    # index in each v15 object header, after path, offset, size, type and class.
    for obj,slot in script_slots(env):
        f=obj.assets_file
        meta=f.reader.bytes[:f.header.data_offset]
        prefix=struct.pack('<qIIiH',obj.path_id,obj.byte_start-f.header.data_offset,
                           obj.byte_size,obj.type_id,114)
        if meta.count(prefix)!=1:
            raise ValueError((name,obj.path_id,'ambiguous object header'))
        actual,=struct.unpack_from('<h',meta,meta.index(prefix)+len(prefix))
        if actual!=slot:
            raise ValueError((name,obj.peek_name(),'script index',actual,'expected',slot))

def restore_rescue_objective(tables, csvs):
    # In Clash of Fates the first opponent must live. Crossing half HP
    # summons the key enemy. Its defeat kills allies of the same tribe via
    # GameMgr.KeyMotherDie. Keep the Gauntlet's original Lyrius untouched.
    cat = world.Catalog(tables, csvs)
    index = 20050
    base = world_rules.campaign_id(index, 2)
    protected = world_rules.campaign_id(index, 4)
    q = cat.q[index, 6]
    original = cat.mob[base]
    if original["Name"] != "Lyrius" or q["Monsters"][2] != base or q["Boss"] != q["Monsters"][3]:
        raise ValueError("Unexpected Clash of Fates roles")
    cat.actor(base, protected, original["Level"], original["MaxHP"])
    # Use the same faction as Aker, the original rescue target.
    aker = cat.q[index, 1]["Monsters"][2]
    if cat.mob[aker]["Name"] != "Aker" or cat.mob[aker]["Tribe"] == cat.mob[q["Boss"]]["Tribe"]:
        raise ValueError("Invalid rescue factions")
    cat.mob[protected]["Tribe"] = cat.mob[aker]["Tribe"]
    cat.raw[protected]["Tribe"] = cat.raw[aker]["Tribe"]
    q["Monsters"][2] = protected
    cat.qcsv[index, 6]["Monsters"] = ",".join(map(str, q["Monsters"]))
    labels = {r["Keyword"]: r for r in tables["Localize_EN"]}
    for cycle in range(1, 6):
        labels[f"20050_{cycle}"]["Name"] = "Halve Aker's HP, then defeat Dainn. Keep Aker alive."
    cat.label("20050_6", "Halve Lyrius's HP, then defeat Fire of the Crown.",
              "Keep Lyrius alive until Fire of the Crown falls.")


def restore_campaign_npcs(tables):
    # NPCSpawner.Init reads the serialized scene ID directly. The supplied
    # older roster contains Morgan as #1 only. Preserve that roster for
    # unrelated consumers and add first-cycle versions for the three scenes.
    roster = tables['NPC']
    template, = (row for row in roster if row['Index'] == 1)
    slots = ('Weapon', 'Head', 'Upper', 'Lower', 'Gloves', 'Boots',
             'Ring', 'Necklace', 'Bracelet')
    types = (0, 100, 101, 102, 103, 104, 201, 200, 202)
    items = {row['Index']: row for row in tables['Item']}
    labels = {row['Keyword']: row['Name'] for row in tables['Localize_EN']}
    skills = {row['Type'] for row in tables['PlayerSkill']}
    levels = {row['Level'] for row in tables['Player']}
    if template['Buff'] != 201 or template['Buff'] not in skills:
        raise ValueError('Missing Morgan companion buff')
    for npc, level in ((130201, 2), (130203, 6)):
        if any(row['Index'] == npc for row in roster):
            raise ValueError(('Review existing campaign NPC', npc))
        if labels.get(str(npc)) != 'Morgan' or level not in levels:
            raise ValueError(('Missing campaign NPC name or player level', npc))
        # The first meeting is in 20005. Quests 20012 and 20015 share the
        # second ally. Match the earliest recommended level for each version.
        # Use the original normal gauntlets and Monster set at that level.
        # GetNPCItems returns all nine slots and Init reads every item's
        # fields. Supply basic accessories even though the old row has zeros.
        gear = [base + level - 1 for base in (30000, 55100, 60100, 65100, 70100, 75100)]
        gear.extend((80000, 85000, 90000))
        ally = dict(template, Index=npc, Level=level)
        for field, kind, item in zip(slots, types, gear):
            source = template[field]
            if items[item]['Type'] != kind or (source and items[item]['Group'] != items[source]['Group']):
                raise ValueError(('Campaign NPC gear mismatch', npc, field, item))
            ally[field] = item
        roster.append(ally)

def verify(tables,csvs):
    for table,fields in (('Player',['Level']),('Quest',['Index','QuestLevel']),('Monster',['Index']),('Crack',['Index']),('Item',['Index']),('WorldBoss',['Index','BossGrade']),('Localize_EN',['Keyword']),('Recipe',['Index']),('Achievement',['Index','Grade']),('Collection',['Index','Grade']),('PremiumShop',['Index'])):
        def keys(records):return Counter(tuple(str(row[f])for f in fields) for row in records)
        rows=keys(tables[table])
        if max(rows.values())!=1: raise ValueError((table,'duplicate',rows.most_common(3)))
        if table in csvs:
            c=keys(csvs[table])
            assert c==rows,(table,(rows-c).most_common(3),(c-rows).most_common(3))
    items={x['Index']:x for x in tables['Item']}
    mobs={x['Index']:x for x in tables['Monster']}
    quests={(x['Index'],x['QuestLevel']):x for x in tables['Quest']}
    labels={x['Keyword'] for x in tables['Localize_EN']}
    recipes={x['Index']:x for x in tables['Recipe']}
    for k,item in items.items():
        if k<3000000:continue
        assert item['Localize'] in labels,(k,'text')
        assert item['Lookup']['Index']==k,(k,'lookup')
        for field,ids in [('ComposeIndex',recipes),('UpgradeIndex',items)]:
            if item[field]:assert item[field] in ids,(k,field,item[field])
    for row in tables['Crack']:
        card=row['Index']
        assert row['OfferingIndex'] in items and (row['QuestIndex'],row['QuestLevel']) in quests,card
        assert str(card) in labels,card
        if card in rifts.ALL_CARDS:
            d,p=rifts.ALL_CARDS[card]
            for q in gear.bonus_tiers(d,p):
                ids=gear.bonus_gear(d,p,q)
                assert ids and all(items[x]['Rarity']==q for x in ids)
    for (idx,lvl),q in quests.items():
        if not (175300<=idx<176000 or idx in world_rules.SCENES or lvl==6 and 20001<=idx<=20063):continue
        assert all(k in items for k in q['DropItems'] if k),(idx,q['DropItems'])
        assert not q['Boss'] or q['Boss'] in mobs,(idx,q['Boss'])
        if idx==rifts.returns.MOT:
            assert q['Scene']==rifts.returns.MOT_ROOM and world_rules.scene_id(idx)==750000
        else:
            assert q['Scene'] in {r['Scene']for r in quests.values() if r['Index']==world_rules.scene_id(idx)},(idx,q['Scene'])
        if lvl>1:assert (idx,lvl-1) in quests,(idx,lvl)
    for w in tables['WorldBoss']:
        assert (w['Index'],w['BossGrade']) in quests
        assert all(i in items for i in w['BonusDropItems'] if i)
    print('checked',{k:len(v)for k,v in tables.items()},flush=True)

def bake(out,revision):
    if out==ROOT or ROOT in out.parents or out in ROOT.parents:raise ValueError('Build into a separate staging directory')
    if out.exists() and not (out/'.solo-build').exists():raise ValueError('Use a new staging directory')
    out.mkdir(exist_ok=True,parents=True)
    (out/'.solo-build').touch()
    assert 9<=revision<1000
    files=dict(FILES)
    if revision>=81:files['expedition.10birds']=('Expedition',)
    if revision>=50:files['gamedata.10birds'] += ('NPC',)
    if revision>=46:
        files.update({'despair.10birds':('Despair','DespairRank'),'package.10birds':('Package',)})
    tt={}
    for name,keys in files.items():
        if name=='localize.fallback':continue
        for key,obj in objects(package(name),keys).items():tt[key]=obj.read_typetree()['data']
    cc={key:csvread(ROOT/'DB_Data'/f'SystemData_{key}.csv') for key in tt if key not in ('NPC','Despair','DespairRank','Recipe','Collection','Transcendence','BonusPassiveUpgrade','PresetSlot')}
    cc['Collection']=json.loads((ROOT/'DB_Data/SystemData_Collection.json').read_text())
    base={k:len(v)for k,v in tt.items()}
    if revision >= 24:progression.extend(tt,cc,revision=revision)
    bosses.apply(tt,cc)
    gear.apply(tt,cc)
    if revision >= 29:
        from expansion import plus_levels, return_gear
        return_gear.apply(tt,cc)
        if revision>=45:
            from expansion import forgotten
            forgotten.apply(tt,cc)
        if revision>=73:
            from expansion import relic_gear
            relic_gear.apply(tt,cc)
        plus_levels.apply(tt,cc)
    rifts.apply(tt,cc)
    world.apply(tt,cc)
    vanilla_bosses.apply(tt,cc,managed=True)
    if revision>=25:
        from expansion import books
        books.apply(tt,cc)
        if revision >= 30:
            from expansion import workshop
            workshop.apply(tt,cc)
            if revision>=31:workshop.complete(tt,cc)
        for row in tt['Localize_EN']:
            if row['Keyword']=='ARENA':
                row.update(Name='Challenges', Contents='Choose a solo challenge.')
            if row['Keyword']=='DESPAIRRESET':
                row['Contents']='Refill your Bridge tickets and restart this league at floor 1? Your weekly score is safe.'
    if revision >= 33:
        from expansion import rift_forge
        rift_forge.apply(tt,cc)
        if revision >= 34:
            rift_forge.power_caps(tt,cc)
    if revision >= 41:
        from expansion import relics
        relics.extend_presets(tt['PresetSlot'])
        relics.mend_ladders(tt['Item'])
    if revision >= 46:
        from expansion import bridge_rewards
        bridge_rewards.apply(tt,cc)
    if revision>=47:
        from expansion import arsenal
        arsenal.apply(tt,cc,out)
    if revision>=48:
        from expansion import terminology, balance48
        balance48.apply(tt,cc,out)
        terminology.apply(tt,cc)
    if revision >= 52:
        restore_rescue_objective(tt, cc)
    if revision >= 53:
        # Retain the two original QA product IDs and their package records for
        # old saves. Both the client and shop handler honor the Sell flag.
        for catalog, disabled in ((tt, 0), (cc, "0")):
            products = {int(row["Index"]): row for row in catalog["PremiumShop"]}
            for index in (125000, 125001):
                products[index]["Sell"] = disabled
    if revision >= 58:
        from expansion import collection_gaps
        collection_gaps.pages(tt, cc)
    if revision >= 61:
        from expansion import combat_bindings
        combat_bindings.apply(tt, cc)
    # Sort within each quest index as Find(index,level) uses array offsets.
    for t in tt,cc:
        for key,step in [('WorldBoss','BossGrade'),('Quest','QuestLevel')]:
            t[key].sort(key=lambda r:(int(r['Index']),int(r[step])))
    if revision>=46:
        from scripts.local_tables import despair
        floors = despair(tt['Quest'])
        # The unmodified client finds league N at array offset N-1 per floor.
        assert [(v['QuestIndex'],v['QuestLevel']) for v in floors] == [
            (270000+f,l) for f in range(1,51) for l in range(1,6)]
        assert floors == tt['Despair'], 'Bridge preview differs from restored quest data'
    if revision >= 62:
        from expansion import black_market, honing
        honing.bake(tt,cc)
        black_market.bake(tt,cc)
    if revision >= 72:
        from expansion import salvage
        salvage.bake(tt,cc)
    if revision >= 74:
        from expansion import field_parcel
        field_parcel.bake(tt,cc)
    if revision >= 65:
        rifts.reward_tables(tt, cc)
    # Ship the actual text displayed by this release, including the offline
    # store and mileage strings from the base server's local patch.
    # Keep the pre-localization offers solely for transformation and stale-text tests.
    active={r['Keyword']:r for r in tt['Localize_EN']}
    if revision >= 66:
        rifts.klaus_labels(active)
    if revision >= 67:
        from expansion import last_cycle
        last_cycle.apply(tt,cc, balance_rifts=revision >= 71)
        if revision >= 75:
            from expansion import rift_pressure
            rift_pressure.apply(tt, cc)
        if revision >= 76:
            from expansion import balance76, festival
            balance76.apply(tt,cc)
            festival.bake(tt,cc)
        active.update((r["Keyword"],r) for r in tt["Localize_EN"])
    if revision >= 86:
        from expansion import balance86
        balance86.apply(tt, cc)
    if revision >= 87:
        from expansion import balance87
        balance87.apply(tt, cc)
    if revision >= 88:
        active['COMMUNITY']['Name'] = 'Events'
        for slot, rank in enumerate(('C', 'B', 'A', 'S')):
            label = active[str(98850 + 5 * slot)]
            label['Contents'] = label['Tooltip'] = (
                f'Appraise for one Normal {rank}-rank item. 40% weapon, 60% armour.')
    if revision >= 81:
        from expansion import bridge_guide
        bridge_guide.bake(tt, cc)
        if revision >= 99:
            from expansion import boss_guide
            boss_guide.bake(tt, cc)
        from expansion.echo_prices import AUTOPLAY_INTERVAL, echo_price
        echo_row, = (r for r in tt['Expedition'] if r['Index'] == 185040)
        echo_csv, = (r for r in cc['Expedition'] if r['Index'] == '185040')
        echo_row['UpgradeGem'] = echo_price(0)
        echo_csv['UpgradeGem'] = str(echo_price(0))
        echo_row['PlayTime'] = AUTOPLAY_INTERVAL
        echo_csv['PlayTime'] = str(AUTOPLAY_INTERVAL)
        active['BUYECOBUFF']['Contents'] = (
            "Add [color #FFA500]2 hours of Auto Play[/color]?\r\n"
            "Unused time carries over. The next free Auto Play resets its price.\r\n"
            "Echo Replay has a separate daily charge.")
        active['187150']['Contents'] = (
            "[color #000000][color #FFD700]Echo's Relic[/color]\r\n"
            "Auto Play fights for you for two hours. Claim it free every six hours.\r\n"
            "Echo Replay adds instant clears once a day. It has its own timer and gem prices.[/color]")
        active['187155']['Contents'] = (
            "[color #000000][color #FFD700]Echo's Relic[/color]\r\n"
            "Extra charges in each mode cost 200, then 500, then 2,000 gems each.\r\n"
            "This Auto Play charge is free. It adds two hours to any time left.[/color]")
        # The Quarry popup, regular collection, Collect All and raid offers
        # read the same grade table. Keep the existing timers and prices.
        mines = {r['Grade']: r for r in tt['Expedition'] if r['Index'] == 185010}
        exported = {int(r['Grade']): r for r in cc['Expedition'] if r['Index'] == '185010'}
        if not mines.keys() == exported.keys() == set(range(1, 21)):
            raise ValueError('Unexpected Quarry grades')
        for grade, row in mines.items():
            orig = exported[grade]
            if (row['Type'],row['RewardType'],orig['Type'],orig['RewardType']) != (2,1,'Mine','Gold'):
                raise ValueError(('Unexpected Quarry payout',grade))
            if row['RewardAmount'] != int(orig['RewardAmount']):
                raise ValueError(('Different Quarry amounts',grade))
            row['RewardAmount'] *= 2
            orig['RewardAmount'] = str(row['RewardAmount'])
    if revision >= 16:
        # Both localization bundles and the server export share these rows.
        local_offers.update_descriptions(active)
    if revision >= 100:
        from expansion import shop100
        shop100.bake(tt, cc, active)
    if revision >= 106:
        for index, description in (
            ('97251', "Combine 700 Feronia's Shreds and 520 gold. Appraise the box for a Cloak of Feronia."),
            ('97250', "Combine 300 Feronia's Splinters and 520 gold. Appraise the box for a ring, necklace or bracelet."),
        ):
            label = active[index]
            label['Contents'] = description
            label['Tooltip'] = label['Name'] + '\n' + description
    if revision>=48:
        # Store offers are formatted separately, after localization.
        for row in active.values():
            for key in ('Name','Contents','Tooltip'):
                row[key]=terminology.translate(row[key])
    originals=[r for r in cc['Localize_EN'] if r['Name']!=active[r['Keyword']]['Name'] or
               r['Contents'].replace('\r\n','\n')!=active[r['Keyword']]['Contents'].replace('\r\n','\n')]
    (out/'tests/fixtures').mkdir(parents=True,exist_ok=True)
    emit(out/'tests/fixtures/pre_solo_strings.csv',originals)
    cc['Localize_EN']=[dict(row) for row in tt['Localize_EN']]
    if revision>=50:restore_campaign_npcs(tt)
    if revision >= 56:
        from expansion import composition
        composition.bake(tt, cc)
    hidden = []
    if revision >= 58:
        # Read box pools from this build, never from an older release.
        import tempfile
        with tempfile.TemporaryDirectory() as scratch:
            for key in ('Item','PremiumShop','Localize_EN'):
                emit(Path(scratch)/f'SystemData_{key}.csv',cc[key])
            hidden = collection_gaps.link_items(tt, cc, Path(scratch))
    if revision>=79:
        # The guild bundle was previously copied from the static revision 8
        # patch. Unity uses its own timers as soon as the summon is accepted.
        from scripts.local_tables import guild
        files['guild.10birds']=('GuildRaid',)
        tt['GuildRaid']=guild('GuildRaid',solo_raid=True)
    if revision >= 92:
        from expansion import endgame92
        endgame92.bake(tt, cc)
    if revision >= 93:
        from expansion import guild_supply
        guild_supply.bake(tt, cc)
        files['guild.10birds'] = ('GuildRaid', 'GuildLevel')
    if revision >= 96:
        from expansion import challenge_cards
        challenge_cards.bake(tt, cc)
    verify(tt,cc)
    shutil.copytree(ROOT,out,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.runtime','.git','__pycache__','ire_players.json','*.log','*.xapk','*.apk','*.obb','*.pem'))
    if revision >= 93:
        from QuestsHandlers.raid_rules import payout_cs
        (out/'expansion/MotPayout.cs').write_text(payout_cs())
    if revision >= 91:
        (out/'expansion/SalvageTable.cs').write_text(salvage.preview_code())
    if revision>=26:progression.remap_actors(out/'DB_Data/Android251_Actors.json', tt['Player'])
    for k,rows in cc.items():
        if k=='Collection':
            if tt[k]!=rows: raise ValueError('Collection export differs from Android')
            (out/'DB_Data/SystemData_Collection.json').write_text(json.dumps(rows,ensure_ascii=False))
        else:emit(out/'DB_Data'/f'SystemData_{k}.csv',rows)
    (out/'DB_Data/SystemData_Recipe.json').write_text(json.dumps(tt['Recipe'],ensure_ascii=False))
    emit(out/'inventorydata/SystemData_Item.csv',cc['Item'])
    if revision >= 81:
        # Derive positive XP, gold, Discovery and Atone points from the exact shipped
        # Unity lookup. Shards use slot zero, equipment can contribute three skills.
        rewards = {}
        for item in tt['Item']:
            skills = item['Lookup']['SkillPoints'][:1 if item['Category'] == 4 else 3]
            points = [sum(s['Value'] for s in skills if s['Type']==i and s['Value']>0) for i in range(26,30)]
            if any(points):
                rewards[str(item['Index'])] = points
        (out/'DB_Data/Android251_Replay.json').write_text(json.dumps(rewards,sort_keys=True))
    fields=['Index','BonusAttackPower','BonusElementPower','BonusAbnormalPower']
    emit(out/'inventorydata/SystemData_ItemBonus.csv',[dict(Index=x['Index'],**{k:x['Lookup'][k]for k in fields[1:]})for x in tt['Item']])
    if revision >= 29:
        emit(out/'inventorydata/SystemData_Transcendence.txt', plus_levels.server_rows(tt['Transcendence']))
    if revision >= 62:
        polishing = {r["BonusReset"] for r in tt["Item"] if r["BonusReset"]}
        emit(out/"DB_Data/SystemData_Hone.csv",
             [dict(Index=r["Index"], Price=r["Price"], ResultIndex=r["ResultIndex"],
                   Materials="|".join(str(m["Index"])+":"+str(m["Value"]) for m in r["Materials"]))
              for r in tt["Recipe"] if r["Index"] in polishing])
        emit(out/'inventorydata/SystemData_BonusPassiveUpgrade.txt',
             [dict(r, Materials="|".join(str(m["Index"])+":"+str(m["Amount"]) for m in r["Materials"]))
              for r in tt['BonusPassiveUpgrade']])
    if revision >= 41:
        emit(out/'inventorydata/SystemData_PresetSlot.txt',tt['PresetSlot'])
    folder=out/'patch/Android/251'/str(revision)
    shutil.copytree(PATCH/'8',folder,dirs_exist_ok=True)
    for name,keys in files.items():
        env=package(name)
        for key,obj in objects(env,keys).items():
            block=obj.read_typetree()
            block['data']=tt[key]
            obj.save_typetree(block)
        if name=='gamedata.10birds':restore_game_scripts(env)
        blob=env.file.save(packer='lz4')
        check=UnityPy.load(blob)
        verify_script_slots(check,name)
        for key,obj in objects(check,keys).items():
            stream=obj.read_typetree()['data']
            if stream!=tt[key]:
                for pos,(got,exp) in enumerate(zip(stream,tt[key])):
                    if got!=exp:
                        diff={k:[str(got.get(k))[:200],str(exp[k])[:200]]for k in exp if exp[k]!=got.get(k)}
                        raise ValueError((key,pos,diff))
                raise ValueError((key,len(stream),len(tt[key])))
        (folder/name).write_bytes(blob)
        print('roundtrip',name,len(blob),flush=True)
    (folder.parent/'0/bundle_version.txt').write_text(str(revision))
    # Identical resource mapping on both sides. Only the scene name, never the key, is substituted.
    selectors=dict(world_rules.SCENES)
    for k in [*rifts.ALL_CARDS,175600,175601,175602]:selectors[k]=rifts.scene_id(k)
    cases=''.join(f'case "{k}": return "{v}";\n'for k,v in selectors.items())
    # Emit the exact same spawn identifiers consumed by the server.
    teams = ''.join('case '+str(card)+': return new string[]{'+
                    ','.join('"'+uid+'"' for uid,_,_ in bindings)+'};\n'
                    for card,bindings in rifts.returns.SPAWNS.items())
    # CrackSection.Clear can empty the lobby's CrackMgr while loading a fight.
    # Embed the actual depth of each card, including out-of-order return cards.
    depths = {row["Index"]: row["Difficulty"] for row in tt["Crack"]}
    if depths != {int(r["Index"]):int(r["Difficulty"]) for r in cc["Crack"]} or min(depths.values()) < 1:
        raise ValueError("Rift difficulty differs between Unity and server")
    layers = ''.join(f'case {card}: return {depth};\n' for card, depth in sorted(depths.items()))
    (out/'expansion/Map.cs').write_text(
        'namespace Ire {public static class EditionMap {public static string Scene(string id) {switch(id){'
        + cases + 'default:return id;}} public static string[] ExtraSpawns(int id){switch(id){'
        + teams + 'default:return null;}} public static int RiftDepth(int id){switch(id){'
        + layers + 'default:return 0;}}'
        + 'static readonly int[] oldItems = new int[]{' + ','.join(map(str,hidden)) + '};'
        + 'public static bool RetiredExample(int id){return System.Array.BinarySearch(oldItems,id)>=0;}}}')
    (out/'checks.json').write_text(json.dumps(dict(revision=revision,base=base,now={k:len(v)for k,v in tt.items()},bundles={n:hashlib.sha256((folder/n).read_bytes()).hexdigest()for n in files})))
if __name__=='__main__':bake(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
