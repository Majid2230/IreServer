"""Test every weapon grade and transcendence step in the serialized Android data."""
from collections import defaultdict
import csv
from hashlib import sha256
from importlib.util import find_spec
from math import floor
from pathlib import Path
import struct
import unittest
from replay import ROOT
from expansion import bosses, gear, return_gear, arsenal

def int_product(value, n):
    return floor(struct.unpack("<f", struct.pack("<f", value * n))[0])

def direct(w, n, capped):
    a = w["Ability"]
    return int(sum(a["Ability"][k]+int_product(a["Tc"+k],n)+(w["Lookup"]["Bonus"+k] if capped else 0)
                   for k in ("AttackPower","ElementPower")))


def contribution(w, defense, level, n, capped):
    """Unit-rate hit against base defenses. Excludes status, skills and crits."""
    a=w["Ability"]
    total=0.
    for field, channel in (("AttackPower", 0), ("ElementPower", a["ElementType"]+1)):
        r=defense[channel]
        mitigation=r*(1.15-.001*level)/((125-.25*level)*level+r+400-level)
        amount=a["Ability"][field]+int_product(a["Tc"+field],n)
        if capped:
            amount+=w["Lookup"]["Bonus"+field]
        profile=arsenal.profile(w['Index'])
        if field=='ElementPower' and profile and profile[1]>=0:
            first=gear._round(amount*139/279)
            other=defense[profile[1]+1]
            second=other*(1.15-.001*level)/((125-.25*level)*level+other+400-level)
            total+=(amount-first)*(1-min(.95,max(.1,second)))
            amount=first
        total+=amount*(1-min(.95,max(.1,mitigation)))
    return floor(total)

@unittest.skipUnless(find_spec("UnityPy"), "Requires a baked catalog and UnityPy")
class WeaponBalance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import UnityPy
        base=ROOT/'patch/Android/251'
        directory=base/(base/'0/bundle_version.txt').read_text().strip()
        b=UnityPy.load(str(directory/"defaultdata.10birds"))
        tables={t.peek_name():t for t in b.objects if t.type.name=="MonoBehaviour"}
        items=tables["SystemData_Item"].read_typetree()["data"]
        cls.weapons=[w for w in items if w["Category"]==0]
        cls.armor={w["Index"]:w for w in items if w["Category"]==1
                   and gear.BASE<=w["Index"]<gear.LIMIT and w["DropQuestIndex"]}
        cls.monsters={w["Index"]:w for w in tables["SystemData_Monster"].read_typetree()["data"]}

    def test_armor_profiles_and_five_piece_progression(self):
        suits=defaultdict(list)
        for j,item in self.armor.items():
            ability=item["Ability"]["Ability"]
            if item["Grade"]<30:
                for field in gear._FIELDS:
                    self.assertGreaterEqual(self.armor[j+1]["Ability"]["Ability"][field],
                                            ability[field],(j,field))
                continue
            family=((j-gear.BASE)%2000//40-10)//5
            depth=(j-gear.BASE)//20000+4
            suits[depth,family,item["Rarity"]].append(item)
        self.assertEqual(len(suits),19)
        self.assertEqual(len({(d,k) for d,k,_ in suits}),9)
        profiles=set()
        for key,pieces in suits.items():
            self.assertEqual(len(pieces),5)
            self.assertEqual(len({p["Type"] for p in pieces}),5)
            self.assertEqual(len({tuple(p["DropQuestIndex"]) for p in pieces}),1)
            stats=tuple(sum(v["Ability"]["Ability"][k] for v in pieces) for k in gear._FIELDS)
            profiles.add(stats)
            if key==(4,2,"Legendary"):
                self.assertEqual(stats[2:],(12200,)*4)
            if key==(4,1,"Hero"):
                self.assertGreater(stats[5],max(stats[2:5]))
            if key[1]==0:
                self.assertGreater(stats[0],max(stats[2:]))
        self.assertEqual(len(profiles),19)

    def test_all_thirteen_apex_lines_against_entire_grade_ladder(self):
        weapons=self.weapons
        ref=defaultdict(list)
        for w in weapons:
            if w["Rarity"] in ("Hero","Legendary"):
                ref[w["Type"],w["Grade"],w["Rarity"]].append(w)
        # Retain the original thirteen expectations. The returning roster
        # and its independent class ladder are checked in test_return_gear.
        original=[w for w in weapons if gear.BASE <= w['Index'] < gear.LIMIT]
        chaos=[w for w in original if w['Rarity']=='Chaos']
        self.assertEqual(len(chaos),60)
        self.assertEqual(len({c['Type'] for c in chaos}),4)
        myths=[w for w in original if w['Rarity']=='Mythical']
        self.assertEqual(len(myths),135)
        self.assertEqual(len({c['Type'] for c in myths}),3)
        variants = {3026320:(1,1,15),3046320:(-1,0,25),3046360:(0,3,35)}
        for c in chaos+myths:
            a=c["Ability"]
            if c["Rarity"]=="Chaos":
                self.assertGreater(a["Ability"]["AbnormalPower"],0)
                self.assertGreater(a["Ability"]["ElementPower"],0)
            root=c["Index"]-c["Grade"]
            if root in variants:
                self.assertEqual((a["ElementType"],a["AbnormalType"],c["Lookup"]["SkillPoints"][1]["Type"]),
                                 variants[root])
                self.assertGreater(a["Ability"]["AbnormalPower"],0)
            premium=11025 if c["Rarity"]=="Chaos" else 10500
            for cap in (False,True):
                for n in range(61):
                    value=direct(c,n,cap)
                    for tier,percent in (("Hero",10000),("Legendary",premium)):
                        pool=ref[c["Type"],c["Grade"],tier]
                        top=max(direct(w,n,cap) for w in pool)
                        self.assertGreaterEqual(value*10000,top*percent,(c["Index"],tier,n,cap,top,value))

    def test_preserve_equipped_rolls_and_direct_budgets(self):
        # Edition 46 fingerprint excluding the two intentionally rebuilt tiers. Freeze
        # both direct channels, their growth, every individual saved bonus
        # cap, full status curves and the budget for intrinsic skills.
        h=sha256()
        for w in sorted(self.weapons,key=lambda row:row["Index"]):
            if not gear.BASE <= w["Index"] < gear.LIMIT:
                continue
            if w["Index"] // 40 in (3000000 // 40, 3024000 // 40, 3024200 // 40, 3024280 // 40):
                # One new OW and three Legendary tracks have no edition 26 fingerprint.
                continue
            if w["Rarity"] in ("Mythical","Chaos"):
                continue  # checked across all plus levels by test_arsenal47
            a=w["Ability"]
            fields=[w["Index"],w["Type"],w["Grade"],w["Group"],w["Rarity"]]
            for k in ("AttackPower","ElementPower","AbnormalPower"):
                cap=w["Lookup"]["Bonus"+k]
                fields.append(cap)
                if k!="AbnormalPower" or cap:
                    fields.extend((a["Ability"][k],a["Tc"+k]))
            fields.append(sum(row["Value"] for row in w["Lookup"]["SkillPoints"]))
            h.update((",".join(map(str,fields))+"\n").encode())
        self.assertEqual(h.hexdigest(),"5f8026d2b6bc49d87aaa3c7ba70507e3f80a572a70d1957cacadfee8465a0ec3")

    def test_expansion_weapons_have_distinct_combat_profiles(self):
        def identity(w):
            profile=arsenal.profile(w["Index"])
            return (w["Type"],w["Ability"]["ElementType"],w["Ability"]["AbnormalType"],
                    profile[1] if profile else -1, profile[3] if profile else -1)
        stock={identity(w) for w in self.weapons if w["Index"]<gear.BASE}
        with (ROOT/"DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig",newline="") as source:
            rows={int(r["Index"]):r for r in csv.DictReader(source)}
        with (ROOT/"DB_Data/SystemData_Localize_EN.csv").open(encoding="utf-8-sig",newline="") as source:
            labels={r["Keyword"]:r["Name"] for r in csv.DictReader(source)}
        profiles,techniques,models,icons,owners={},{},{},{},{}
        light=set()
        for w in self.weapons:
            if not gear.BASE <= w["Index"] < gear.LIMIT:
                continue
            row=rows[w["Index"]]
            name=row["Name"]
            self.assertEqual(name,labels[w["Localize"]])
            for key in ("Localize","IconName","Prefab","Rarity","Group"):
                self.assertEqual(row[key],w[key])
            self.assertEqual(row["DropQuestIndex"],",".join(w["DropQuestIndex"]) or "0_0")
            if w["DropQuestIndex"]:
                # Shared Legendary pickups retain their statue in addition to the Rift.
                routes=w["DropQuestIndex"]
                self.assertEqual(len(routes),len(set(routes)))
                self.assertLessEqual(sum(x.startswith("175") for x in routes),1)
                self.assertLessEqual(sum(x.startswith("176") for x in routes),1)
                self.assertEqual(owners.setdefault(name,row["DropQuestIndex"]),row["DropQuestIndex"])
            pair=identity(w)
            self.assertNotIn(pair,stock,name)
            skill,technique,unused=w["Lookup"]["SkillPoints"]
            self.assertTrue(skill["Value"]>0 and technique["Value"]>0 and unused["Value"]==0)
            for seen,key in ((profiles,pair),(techniques,(w["Type"],technique["Type"])),
                             (models,w["Prefab"]),(icons,w["IconName"])):
                self.assertEqual(seen.setdefault(key,name),name,(name,key))
            buildup=w["Ability"]["Ability"]["AbnormalPower"]
            if pair[2]<0:
                self.assertEqual((name,buildup),("Midnight Arc",0))
            else:
                self.assertGreater(buildup,0,name)
                if not w["Lookup"]["BonusAbnormalPower"]:
                    light.add(name)
        self.assertEqual([len(x) for x in (profiles,techniques,models,icons,owners)],[37]*5)
        self.assertEqual(light,{"Floodtide","Stormwall","Emberbrand","Hearthkeeper",
                                "Occultation","Afterimage","Door of the Kiln"})

    def test_upgrading_never_trades_direct_power_or_status_for_grade(self):
        lines={w["Index"]:w for w in self.weapons if gear.BASE<=w["Index"]<gear.LIMIT}
        def buildup(w,n,capped):
            a=w["Ability"]
            return (a["Ability"]["AbnormalPower"]+int_product(a["TcAbnormalPower"],n)
                    +(w["Lookup"]["BonusAbnormalPower"] if capped else 0))
        self.assertEqual(len(lines),1015)
        for i,w in lines.items():
            if w["Grade"]==30:
                continue
            upgraded=lines[i+1]
            self.assertEqual(upgraded["Localize"],w["Localize"])
            for n in range(61):
                for capped in (False,True):
                    self.assertGreater(direct(upgraded,n,capped),direct(w,n,capped),(i,n,capped))
                    self.assertGreaterEqual(buildup(upgraded,n,capped),buildup(w,n,capped),(i,n,capped))

    def test_rift_and_grade_fifteen_boss_matchups(self):
        actors=[bosses.rift(d,p)[0] for d in (4,5,6) for p in range(5)]
        actors.extend(bosses.world(i,15)[0] for i in range(3))
        keys=("DefensePower","FireResist","WindResist","ElectronicResist","DarknessResist")
        targets={i:[self.monsters[i]["Ability"][k] for k in keys] for i in actors}
        roster=[w for w in self.weapons if w["Grade"]==30 and w["Group"]!="TrialOnly"]
        apex=[w for w in roster if w["Rarity"] in ("Mythical","Chaos")
              and not return_gear.BASE <= w["Index"] < return_gear.LIMIT]
        chaos=[w["Ability"] for w in apex if w["Rarity"]=="Chaos"]
        for k,added in (("ElementType",[0,1,0,0]),("AbnormalType",[0,3,3,0])):
            self.assertCountEqual((a[k] for a in chaos),list(range(4))+added)
        for a in chaos:
            self.assertGreater(a["Ability"]["ElementPower"],a["Ability"]["AttackPower"])
            self.assertGreater(a["Ability"]["AttackPower"],0)
        pure={3026190,3026230,3026270,3026350,3046190,3046230,3046270,3046390,3230070,3230150,3230190,3230230}
        self.assertEqual({w["Index"] for w in apex if not w["Ability"]["Ability"]["AttackPower"]},pure)
        for w in apex:
            element=w["Ability"]["ElementType"]
            rivals=[v for v in roster if v["Type"]==w["Type"] and v["Rarity"]=="Legendary"]
            same=[v for v in rivals if v["Ability"]["ElementType"]==element]
            self.assertTrue(same)
            for lv in (90,110,120):
                for n in (0,30,60):
                    for capped in (False,True):
                        for i,defense in targets.items():
                            match=defense[element+1]==min(defense)
                            if not match and w["Index"] in pure:
                                continue
                            # On a weakness beat even a rival free to switch
                            # elements. Otherwise compare like elements.
                            rivals_here=rivals if match else same
                            lower=max(contribution(v,defense,lv,n,capped) for v in rivals_here)
                            actual=contribution(w,defense,lv,n,capped)
                            self.assertGreaterEqual(actual,lower,(w["Index"],i,lv,n,capped))
