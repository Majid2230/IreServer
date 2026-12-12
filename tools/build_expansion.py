"""Build the private edition from the supplied catalog and local revision 8."""
import argparse, csv, hashlib, json, shutil, sys
from collections import Counter
from pathlib import Path
import UnityPy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from expansion import bosses, gear, rifts, world, world_rules, vanilla_bosses
from scripts import local_offers
PATCH=ROOT/'patch/Android/251'
FILES={
    'gamedata.10birds':('MonsterAction','MonsterAffect'),
    'defaultdata.10birds':('Quest','Item','Monster'),
    'crack.10birds':('Crack',),
    'inventorydata.10birds':('Recipe',),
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

def verify(tables,csvs):
    for table,fields in (('Quest',['Index','QuestLevel']),('Monster',['Index']),('Crack',['Index']),('Item',['Index']),('WorldBoss',['Index','BossGrade']),('Localize_EN',['Keyword']),('Recipe',['Index'])):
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
        if card in rifts.CARDS:
            d,p=rifts.CARDS[card]
            for q in gear.BONUS_TIERS[d]:
                ids=gear.bonus_gear(d,p,q)
                assert ids and all(items[x]['Rarity']==q for x in ids)
    for (idx,lvl),q in quests.items():
        if not (175300<=idx<176000 or idx in world_rules.SCENES or lvl==6 and 20001<=idx<=20063):continue
        assert all(k in items for k in q['DropItems'] if k),(idx,q['DropItems'])
        assert not q['Boss'] or q['Boss'] in mobs,(idx,q['Boss'])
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
    assert 9<=revision<100
    tt={}
    for name,keys in FILES.items():
        if name=='localize.fallback':continue
        for key,obj in objects(package(name),keys).items():tt[key]=obj.read_typetree()['data']
    # Keep the pre-expansion tables separate from the ready-to-run server.
    source=ROOT/'tools/base8/DB_Data'
    cc={key:csvread(source/f'SystemData_{key}.csv') for key in tt if key!='Recipe'}
    base={k:len(v)for k,v in tt.items()}
    bosses.apply(tt,cc)
    gear.apply(tt,cc)
    rifts.apply(tt,cc)
    world.apply(tt,cc)
    vanilla_bosses.apply(tt,cc,managed=True)
    # Sort within each quest index as Find(index,level) uses array offsets.
    for t in tt,cc:
        for key,step in [('WorldBoss','BossGrade'),('Quest','QuestLevel')]:
            t[key].sort(key=lambda r:(int(r['Index']),int(r[step])))
    # Ship the actual text displayed by this release, including the offline
    # store and mileage strings from the base server's local patch.
    # Keep the pre-localization offers solely for transformation and stale-text tests.
    active={r['Keyword']:r for r in tt['Localize_EN']}
    if revision >= 16:
        # Both localization bundles and the server export share these rows.
        local_offers.update_descriptions(active)
    originals=[r for r in cc['Localize_EN'] if r['Name']!=active[r['Keyword']]['Name'] or
               r['Contents'].replace('\r\n','\n')!=active[r['Keyword']]['Contents'].replace('\r\n','\n')]
    (out/'tests/fixtures').mkdir(parents=True,exist_ok=True)
    emit(out/'tests/fixtures/pre_solo_strings.csv',originals)
    cc['Localize_EN']=[dict(row) for row in tt['Localize_EN']]
    verify(tt,cc)
    shutil.copytree(ROOT,out,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.runtime','.git','.venv','.env','__pycache__','solo','*.log','*.xapk','*.apk','*.obb','*.pem','*.key','*.jks','*.keystore','*.iso','*.tar.gz','ire_players.json','players.json','*.crt'))
    for k,rows in cc.items():emit(out/'DB_Data'/f'SystemData_{k}.csv',rows)
    (out/'DB_Data/SystemData_Recipe.json').write_text(json.dumps(tt['Recipe'],ensure_ascii=False))
    emit(out/'inventorydata/SystemData_Item.csv',cc['Item'])
    fields=['Index','BonusAttackPower','BonusElementPower','BonusAbnormalPower']
    emit(out/'inventorydata/SystemData_ItemBonus.csv',[dict(Index=x['Index'],**{k:x['Lookup'][k]for k in fields[1:]})for x in tt['Item']])
    folder=out/'patch/Android/251'/str(revision)
    shutil.copytree(PATCH/'8',folder,dirs_exist_ok=True)
    for name,keys in FILES.items():
        env=package(name)
        for key,obj in objects(env,keys).items():
            block=obj.read_typetree()
            block['data']=tt[key]
            obj.save_typetree(block)
        blob=env.file.save(packer='lz4')
        check=UnityPy.load(blob)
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
    for k in [*rifts.CARDS,175600,175601,175602]:selectors[k]=rifts.scene_id(k)
    cases=''.join(f'case "{k}": return "{v}";\n'for k,v in selectors.items())
    (out/'expansion/Map.cs').write_text('namespace Ire {public static class EditionMap {public static string Scene(string id) {switch(id){'+cases+'default:return id;}}}}')
    (out/'checks.json').write_text(json.dumps(dict(revision=revision,base=base,now={k:len(v)for k,v in tt.items()},bundles={n:hashlib.sha256((folder/n).read_bytes()).hexdigest()for n in FILES})))
if __name__=='__main__':bake(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
