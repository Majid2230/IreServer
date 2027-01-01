"""Sample a trusted Edition 106 or archived Edition 81 APK's loot code in a disposable directory."""
from collections import Counter
import csv
import json
import io
from zipfile import ZipFile
import math
import os
from pathlib import Path
import random
import sys
from tempfile import TemporaryDirectory
from test_campaign_upgrade import unpack


def sample(apk, base, n=100000):
    with ZipFile(apk) as host, ZipFile(io.BytesIO(host.read('assets/ire-data.zip'))) as data:
        revision = int(data.read('patch/Android/251/0/bundle_version.txt'))
    if revision not in (81, 105, 106):
        raise ValueError('Supply a trusted Edition 106 or 81 APK')
    old, source = base / str(revision-1), base / str(revision)
    unpack(apk, source, revision)
    if len(sys.argv)>2:
        unpack(Path(sys.argv[2]).resolve(), old, revision-1)
    os.chdir(source)
    sys.path.insert(0,str(source))
    for k in list(os.environ):
        if k.startswith("IRE_"):
            del os.environ[k]
    os.environ.update(IRE_DB_PATH=str(base/'isolated.json'),IRE_DB_DATA_DIR=str(source/'DB_Data'),
                      IRE_SOLO='1',IRE_EDITION_SOLO='1',IRE_GUILD_RELOAD='1',IRE_LOCAL_SHOP='0')
    import bmnet_handler
    from WorldUtilities import item_handler_boxes as boxes
    from WorldUtilities.item_handler import ITEM_CSV
    from QuestsHandlers.quests_bosscrack_handler import _boss_pickup_count
    from expansion import rifts,returns,gear,forgotten
    def items(root):
        with (root/'DB_Data/SystemData_Item.csv').open(encoding='utf-8-sig') as f:
            return {int(r['Index']):r for r in csv.DictReader(f)}
    from QuestsHandlers.raid_rules import guild_rows
    mot=guild_rows(source/'DB_Data','GuildRaid',solo_raid=True)
    assert [row['Difficulty'] for row in mot]==[1,2,3]
    assert all(row['RaidIndex']==750000 and row['BattleEndTimer']==row['RaidEndTimer']==row['ResummonTimer']==28800
               and row['LimitBattleCount']==15 and row['SummonPrice']==1 for row in mot)
    print('PASS packaged Mot rules for all three difficulties, 8 hours, 15 attempts, 1 coin')
    rows=items(source)
    if revision >= 105:
        with (source/'DB_Data/SystemData_Localize_EN.csv').open(encoding='utf-8-sig') as stream:
            label = next(row for row in csv.DictReader(stream) if row['Keyword']=='97764')
        for field in ('Contents', 'Tooltip'):
            assert '75% Legendary, 20% Mythical, 5% Chaos' in label[field]
        if old.exists():
            before = items(old)
            if revision == 106:
                for entry in before.values():
                    if (entry['Category']=='Accessory' and entry['Rarity'] in ('Chaos','Mythical')
                            or entry['Category']=='Armor' and entry['Rarity']=='Chaos'):
                        entry["MaxSkillCount"] = '5' if entry['Rarity']=='Chaos' else '4'
                        if int(entry['Grade']) >= 26:
                            entry["MinSkillCount"] = entry["MaxSkillCount"]
            assert before == rows
            for file in ('SystemData_Collection.json', 'SystemData_Crack.csv', 'SystemData_Monster.csv',
                         'SystemData_Quest.csv', 'SystemData_WorldBoss.csv'):
                assert (old/'DB_Data'/file).read_bytes() == (source/'DB_Data'/file).read_bytes(), file
            print('Verified equipment slots and unchanged Codex, Rift, boss and quest data.', len(rows))
    elif old.exists():
        before=items(old)
        assert all(rows[i]==v for i,v in before.items())
        from expansion import festival
        assert rows==before
        assert rows[festival.NEW_YEAR_BOX]['Type']=='Box'
        boxed=boxes.pools(ITEM_CSV)[0][festival.NEW_YEAR_BOX]
        assert len(boxed)==1 and boxed[0][0]==1000
        assert len(boxed[0][1])==125
        assert all(rows[i]['Rarity']=='Normal' and int(rows[i]['Grade'])==26 for i in boxed[0][1])
        print('PASS 125 Normal S+ items in the dedicated New Year box')
        for name in ('Monster', 'WorldBoss', 'Crack', 'GuildRaid', 'GuildRaidReward'):
            rel='DB_Data/SystemData_'+name+'.csv'
            assert (old/rel).read_bytes()==(source/rel).read_bytes(),name
        def expeditions(root):
            with (root/'DB_Data/SystemData_Expedition.csv').open(encoding='utf-8-sig') as f:
                return list(csv.DictReader(f))
        for prev, now in zip(expeditions(old),expeditions(source),strict=True):
            if prev['Index']=='185010':
                prev['RewardAmount']=str(2*int(prev['RewardAmount']))
            assert prev==now,(prev,now)
        print('Verified double Quarry gold and unchanged prices, timers and other facilities.')
        def quests(root):
            with (root/'DB_Data/SystemData_Quest.csv').open(encoding='utf-8-sig') as f:
                return list(csv.DictReader(f))
        changed=0
        for previous,current in zip(quests(old),quests(source),strict=True):
            if previous['QuestType']=='Despair':
                changed+=1
                for field in ('RecommendAttack','RecommendDefense'):
                    assert current[field] and '0' not in current[field]
                    previous[field]=current[field]
            if previous['QuestType']=='BloodMemory':
                assert int(current['Gold'])==2*int(previous['Gold'])==300000
                previous['Gold']=current['Gold']
            assert previous==current,(previous,current)
        assert changed==250
        oldbook,book=(json.loads((p/'DB_Data/SystemData_Collection.json').read_text()) for p in (old,source))
        assert len(oldbook)==699 and book==oldbook
        print('Original items and 699 Codex grades preserved. Enemy and loot tables preserved. Checked Bridge guides and Penitence amounts.',len(before),len(rows))
    def check(k,N,prob):
        assert abs(k-prob*N)<=6*math.sqrt(N*prob*(1-prob))+1,(k,N,prob)
    random.seed(7301)
    fifth = (dict(Legendary=.75, Mythical=.20, Chaos=.05) if revision >= 105 else
             dict(Legendary=.895, Mythical=.10, Chaos=.005))
    for box,want in [(97764,fifth),
                     (97765,dict(Mythical=.9,Chaos=.05,split=.05)),(97766,dict(Chaos=.8,split=.2))]:
        tiers=Counter()
        ranks=Counter()
        seen=set()
        for _ in range(n):
            idx,num=boxes.draw(ITEM_CSV,box,random)
            if idx==box:
                assert num==2
                tiers['split']+=1
                continue
            r=rows[idx]
            assert num==1 and r['Category'] in ('Weapon','Armor')
            tiers[r['Rarity']]+=1
            rank=int(r['Grade'])
            ranks[rank]+=1
            if 3230000<=idx<3231600:seen.add(idx-rank)
        assert set(tiers)==set(want)
        for t,p in want.items():check(tiers[t],n,p)
        assert set(ranks)==({26} if box==97766 else {16,21,26})
        for g in ranks:check(ranks[g],sum(ranks.values()),1. if box==97766 else {16:.6,21:.3,26:.1}[g])
        print(box,dict(tiers),'gear ranks',dict(ranks),'new tracks',len(seen))
    c=Counter(_boss_pickup_count(world_or_rift=True) for i in range(n))
    for k,p in enumerate((.4,.45,.15),1):check(c[k],n,p)
    print('One / two / three slots',dict(c))
    for off,(a,b) in enumerate(((8,12),(7,10),(5,20))):
        card=175600+off
        player={'exp_cards':{str(card):1}}
        w,*other=forgotten.EARLY[off]
        got=Counter(j for _ in range(n) for j in rifts.clear(player,card))
        assert set(got)=={w,*other}
        check(got[w],n,a/100)
        check(sum(got[o] for o in other),n,b/100)
        print(card,'Depth I',got[w],sum(got[o] for o in other))
    frequencies=Counter()
    for card,(d,p) in sorted(rifts.ALL_CARDS.items()):
        want={4:{'Legendary':20},5:{'Mythical':10},6:{'Mythical':15,'Chaos':2}}[d].copy()
        if (d,p)==(5,12):want['Chaos']=1
        if (d,p)==(5,13):want['Mythical']=30
        table=Counter(rifts.draw(d,p,r) for r in range(1000))
        del table[None]
        assert table==want,(card,table,want)
        player={}
        got=Counter()
        sun=0
        families=returns.PARTIES.get((d,p),(p,))
        allowed={i for f in families for t in want for i in gear.bonus_gear(d,f,t)}
        assert all(not 3230000<=i<3231600 for f in families for i in gear.main_gear(d,f))
        for i in range(1,n+1):
            result=rifts.clear(player,card)
            if card==returns.SUN and i%25==0:
                assert any(j in gear.SUN_CHAOS for j in result)
            for j in result:
                assert not 3230000<=j<3231600
                if card==returns.SUN and j in gear.SUN_CHAOS:
                    sun+=1
                    continue
                assert j in allowed,(card,d,p,j)
                got[rows[j]['Rarity']]+=1
        for t,v in want.items():check(got[t],n,v/1000)
        assert set(got)==set(want),(card,got,want)
        if card==returns.SUN:check(sun-n//25,n-n//25,.008)
        print(card,'Depth',d,dict(got),'Sun extras',sun)
        frequencies[d]+=n
    # Exercise the concrete encounter spawns as well as the count picker.
    # Multi-actor fights carry a separate set of pickups on each actor.
    from QuestsHandlers import quests_bosscrack_handler as b
    random.seed(301)
    totals=Counter()
    assert len(b.cracks.by_index)==50
    for card in sorted(b.cracks.by_index):
        quest=b.timespace_quests.get(card,1)
        ctr=Counter()
        for _ in range(2000):
            spawns=b._build_boss_spawn_data(quest,card,1)
            assert spawns
            for actor in spawns:
                drops=actor['drop_items']
                assert 1<=len(drops)<=3
                assert all(j['item_index']!=96200 and not 3230000<=j['item_index']<3231600 for j in drops)
                ctr[len(drops)]+=1
        for k,p in enumerate((.4,.45,.15),1):check(ctr[k],sum(ctr.values()),p)
        totals.update(ctr)
        print(card,'actor pickups',dict(ctr))
    for k,p in enumerate((.4,.45,.15),1):check(totals[k],sum(totals.values()),p)
    print('All 50 Rift cards, 2,000 starts each',dict(totals))
    print('PASS',frequencies,'plus',3*n,'early clears and',3*n,'independent Relic appraisals')


if __name__=='__main__':
    with TemporaryDirectory() as temp:
        sample(Path(sys.argv[1]).resolve(),Path(temp).resolve())
