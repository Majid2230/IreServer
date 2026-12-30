"""Round-trip the entire Android progression and all high-level XP thresholds."""
import csv
from bisect import bisect_right
from importlib.util import find_spec
import json
import unittest
from replay import ROOT
from expansion import progression

class Progression(unittest.TestCase):
    def setUp(self):
        with (ROOT/'DB_Data/SystemData_Player.csv').open(encoding='utf-8-sig') as f:
            self.rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
        self.cap=len(self.rows)
        self.revision = int((ROOT/'patch/Android/251/0/bundle_version.txt').read_text().strip())
        self.assertEqual(self.cap, 150 if self.revision>=92 else 120 if self.revision >= 24 else 90)

    def test_xp_ranges_dungeons_and_status(self):
        starts=[r['Start_Exp'] for r in self.rows]
        if self.revision >= 26:
            self.assertEqual((starts[89], starts[119]), (2105821, 6545821))
            costs = [right-left for left, right in zip(starts, starts[1:])]
            self.assertEqual(costs[88:91], [86097, 90000, 94000])
            for a, b in zip(costs[48:118], costs[49:119]):
                self.assertTrue(a < b <= a * 1.05, (a, b))
        else:
            self.assertEqual(starts[89],186831456)
            self.assertEqual(starts[-1],191271456 if self.cap==120 else 186831456)
        self.assertEqual(self.rows[-1]['End_Exp'],starts[-1])
        for lv,r in enumerate(self.rows,1):
            self.assertEqual(r['Level'],lv)
            for edge in ('Start_Exp','End_Exp'):
                self.assertEqual(bisect_right(starts,r[edge]),lv)
            if lv<self.cap:
                self.assertEqual(r['End_Exp']+1,starts[lv])
                if lv >= (50 if self.revision >= 26 else 90):
                    self.assertEqual(starts[lv]-r["Start_Exp"],progression.cost(lv))
            if lv>90:
                self.assertEqual(r['Max_HP'],400+100*min(120,lv)+20*max(0,lv-120))
                self.assertLess(r['ExplosionResist'],12400)
                self.assertEqual(r['StunResist'],6050+100*(min(lv,120)-90))
        self.assertEqual(bisect_right(starts,10**10),self.cap)
        self.assertEqual(progression.dungeon_grade(self.cap),{90:15,120:20,150:23}[self.cap])

    @unittest.skipUnless(find_spec('UnityPy'),'Requires UnityPy')
    def test_actual_android_tables(self):
        import UnityPy
        root=ROOT/'patch/Android/251'
        def rows(rev):
            env=UnityPy.load(str(root/rev/'defaultdata.10birds'))
            return next(o for o in env.objects if o.type.name=='MonoBehaviour' and o.peek_name()=='SystemData_Player').read_typetree()['data']
        base=rows('8')
        active=rows((root/'0/bundle_version.txt').read_text().strip())
        early = 49 if self.revision >= 26 else 89
        self.assertEqual(base[:early], active[:early])
        self.assertEqual(tuple(r['Start_Exp'] for r in base[49:]), progression.OLD_STARTS)
        for old, new in zip(base[early:], active[early:]):
            self.assertEqual(old, dict(new, Start_Exp=old['Start_Exp'], End_Exp=old['End_Exp']))
        self.assertEqual(len(active),self.cap)
        for r,data in zip(self.rows,active):
            self.assertEqual({k.replace('Stabililty','Stability'):v for k,v in r.items()},data)


from test_server import EncryptedBMNet
from unittest.mock import patch
import os


class CapReceipts(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ,IRE_SOLO='1',IRE_CAMPAIGN_GRACE_SECONDS='0'))
        from player_db import _level_starts
        if len(_level_starts())!=progression.CAP:
            self.skipTest('Requires the expanded catalog')
        self.cap=_level_starts()[-1]
        self.c=self.create()
        with self.db.packet():
            player=self.db.get_player('guest-A')
            player['character_exp']=self.cap-105
            player['quests']['cleared_map']['20063:6']=True
        self.db.set_currency('guest-A', gold=500000)

    def test_rift_rewards_on_crossing_and_after_max_level(self):
        self.db.add_item('guest-A',3100203,2)
        for earned in (106,0):
            self.send(self.c,82005,crack_index=175503,is_gem=False)
            start=self.send(self.c,82009,crack_index=175503,crack_level=1)
            drops=start['boss_data'][0]['drop_items']
            gold=self.profile(self.c)['character_gold']
            out=self.send(self.c,82015,items_drop=drops)
            self.assertEqual(out['remain_exp'], self.cap+1)
            self.assertEqual(out['reward_exp']+out['get_exp'],earned)
            self.assertGreater(out['remain_gold'],gold)
            self.assertEqual(out['get_items_drop'],drops)
            self.db._load()
            self.c,_=self.login('guest-A')
            self.assertEqual(self.profile(self.c)['character_level'],progression.CAP)
            self.assertEqual(self.profile(self.c)['character_exp'],self.cap+1)

    def test_exp_item_is_not_wasted_at_cap(self):
        sn=self.db.add_item('guest-A',96550,3)['inven_sn']
        item=dict(inven_sn=sn,item_index=96550,item_type=313,item_count=1)
        self.assertEqual(self.send(self.c,80255,use_item=[item])['remain_exp'],self.cap+1)
        self.assert_rejected(self.c,80255,306,use_item=[item])
        self.assertEqual(self.inventory(self.c)[sn]['item_count'],2)


class LevelMigration(EncryptedBMNet):
    """Exercise fresh and imported profiles with real packets and disposable saves."""

    def setUp(self):
        super().setUp()
        from player_db import _level_starts
        self.starts = _level_starts()
        if not progression.active(self.starts):
            self.skipTest("Requires an edition 26 player table")
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.c = self.create(name="iretest")

    def imported(self, level, xp):
        data = json.loads(self.save.read_text())
        p = data["players"]["guest-A"]
        p.update(character_level=level, character_exp=xp)
        p.pop("xp_curve", None)
        p.pop("xp_legacy", None)
        self.save.write_text(json.dumps(data))
        self.db._load()
        return self.save.read_bytes()

    def test_fresh_does_not_migrate_and_level_50_is_continuous(self):
        p = self.db.get_player("guest-A")
        self.assertEqual(p["xp_curve"], 26)
        self.assertNotIn("xp_legacy", p)
        self.assertEqual((p["character_exp"], p["character_level"]), (0, 1))
        with self.db.packet():
            p["character_exp"] = self.starts[50] - 2
        self.assertEqual(self.profile(self.c)["character_level"], 50)
        sn = self.db.add_item("guest-A", 96550, 1)["inven_sn"]
        item = dict(inven_sn=sn, item_index=96550, item_type=313, item_count=1)
        receipt = self.send(self.c, 80255, use_item=[item])
        self.assertGreaterEqual(receipt["remain_exp"], self.starts[50])
        self.assertEqual(self.profile(self.c)["character_level"], 51)
        self.assertNotIn("xp_legacy", self.db.get_player("guest-A"))

    def test_preserves_level_fraction_and_original_integer_at_all_edges(self):
        old = list(self.starts[:49]) + list(progression.OLD_STARTS)
        for lv in range(90, 120):
            old.append(old[-1]+progression.cost(lv))
        for i in range(119):
            old_width = old[i+1] - old[i]
            new_width = self.starts[i+1] - self.starts[i]
            for earned in (0, 1, old_width//2, old_width-1):
                source = dict(character_level=i+1, character_exp=old[i]+earned)
                player = dict(source)
                self.assertTrue(progression.migrate(player, self.starts))
                self.assertEqual(player["xp_legacy"], source)
                self.assertEqual(player["character_level"], i+1)
                actual = player["character_exp"] - self.starts[i]
                self.assertLessEqual(actual * old_width, earned * new_width)
                self.assertLess(earned * new_width, (actual + 1) * old_width)
                self.assertFalse(progression.migrate(player, self.starts))

    def test_cap_overflow_and_old_90_cap_cannot_promote(self):
        for level, xp, expected in ((90, 186831456 + 1234, self.starts[89]+1234),
                                    (90, 200000000, self.starts[90]-1),
                                    (120, 191271456, self.starts[119]),
                                    (120, 900000000, self.starts[119]+1)):
            with self.subTest(level=level, xp=xp):
                self.imported(level, xp)
                client, _ = self.login("guest-A")
                profile = self.profile(client)
                self.assertEqual((profile["character_level"], profile["character_exp"]), (level, expected))
                self.assertEqual(self.db.get_player("guest-A")["xp_legacy"]["character_exp"], xp)
                self.db._load()
                self.assertEqual(self.profile(client)["character_exp"], expected)

    def test_migration_is_atomic_and_does_not_touch_dormant_characters(self):
        self.create("guest-B", "Spare")
        original = self.imported(89, 161597541 + 12345678)
        self.login("guest-B")
        self.assertEqual(json.loads(self.save.read_bytes())["players"]["guest-A"],
                         json.loads(original)["players"]["guest-A"])
        before = self.save.read_bytes()
        self.assert_rejected(self.c, 82015, 9997)
        self.assertEqual(self.save.read_bytes(), before)
        self.assertNotIn("xp_curve", self.db.data["players"]["guest-A"])
        profile = self.profile(self.c)
        self.assertEqual(profile["character_level"], 89)
        self.assertEqual(profile["character_exp"], self.starts[88] + 12345678*86097//25233915)

    def test_recovery_accepts_only_the_exact_conversion(self):
        from scripts import save_check, rehearse_recovery
        from copy import deepcopy
        self.send(self.c, 80701)
        original = self.imported(68, 3700000)
        self.assertTrue(rehearse_recovery.rehearse(original)["lock_round_trip"])
        self.assertEqual(self.save.read_bytes(), original)
        self.login("guest-A")
        migrated = json.loads(self.save.read_bytes())
        for field in ("character_level", "character_exp", "xp_legacy", "xp_curve"):
            damaged = deepcopy(migrated)
            del damaged["players"]["guest-A"][field]
            with self.assertRaisesRegex(ValueError, "Recovery changed"):
                save_check.check_fidelity(json.loads(original), damaged)

    def test_npc_levels_and_shop_gates_follow_the_same_curve(self):
        actors = json.loads((ROOT/"DB_Data/Android251_Actors.json").read_text())["templates"]
        self.assertEqual(len(actors), 11)
        for actor in actors:
            self.assertEqual(actor["exp"], self.starts[actor["level"]-1])
        with (ROOT/"DB_Data/SystemData_PremiumShop.csv").open(encoding="utf-8-sig") as f:
            rows = {int(r["Index"]): r for r in csv.DictReader(f)}
        self.assertEqual(int(rows[125164]["EndBuyExp"]), self.starts[50]-1)
        self.assertEqual(int(rows[128042]["StartBuyExp"]), self.starts[50])
        self.assertEqual(int(rows[128042]["EndBuyExp"]), self.starts[65]-1)
        self.assertEqual(int(rows[128040]["EndBuyExp"]), self.starts[79])
        if not find_spec("UnityPy"):
            return
        import UnityPy
        root = ROOT/"patch/Android/251"
        active = (root/"0/bundle_version.txt").read_text().strip()
        def shop(rev):
            env = UnityPy.load(str(root/rev/"premiumshop.10birds"))
            native = next(o for o in env.objects if o.type.name == "MonoBehaviour"
                          and o.peek_name() == "SystemData_PremiumShop").read_typetree()["data"]
            return {r["Index"]: r for r in native}
        old, new = shop("8"), shop(active)
        # Compare the new level gates against the actual XP curve, and
        # keep the original products and all Black Market trades intact.
        from expansion.shop100 import NEW_PACKS, RETIRED
        extra = set()
        if int(active) >= 62:
            from expansion import rift_forge
            extra = {203000, 203001, 203100, 203101}
            extra.update(203010 + part - 3160000 for part, _, _ in rift_forge.PARTS.values())
        self.assertEqual(set(old) | extra | NEW_PACKS, set(new))
        self.assertEqual(rows.keys(), new.keys())
        for i, row in rows.items():
            if i in extra:
                current = new[i]
                self.assertEqual((current["Category"], current["Sell"], current["StartBuyExp"],
                                  current["EndBuyExp"], current["MustBuyIndex"]), (6, 1, -1, 900000000, 0))
                for field in ("BuyIndex", "BuyPrice", "RewardAmount", "RewardIndex", "StartBuyExp", "EndBuyExp"):
                    self.assertEqual(current[field], int(row[field]), (i, field))
                continue
            thresholds = {k: int(row[k]) for k in ("StartBuyExp", "EndBuyExp")}
            if i in NEW_PACKS:
                expected = dict(old[128042], Index=i, Mileage=int(row["Mileage"]), **thresholds)
            else:
                expected = dict(old[i], **thresholds)
            if int(active)>=76 and row['Category'] in ('Money','Forge','Mileage') and row['BuyType'] in ('Gold','Gem','Mileage'):
                discount=50 if row['Category']=='Mileage' else 80
                price=(int(float(row['BuyPrice']))*discount+50)//100
                self.assertEqual(int(row['EventBuyPrice']),price)
                expected['EventBuyPrice']=float(price)
            if int(active) >= 53 and i in (RETIRED | {125000, 125001}):
                expected["Sell"] = 0
                self.assertEqual(int(row["Sell"]), 0)
            self.assertEqual(new[i], expected)
