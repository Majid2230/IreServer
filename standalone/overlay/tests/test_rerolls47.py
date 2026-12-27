"""Server reforge contract and migrations, using disposable local characters."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import os
import unittest
from unittest.mock import patch

from expansion import arsenal, forge_slot
from replay import ROOT
from test_server import EncryptedBMNet


def pairs(lines):
    return [(line["skill_index"], line["skill_point"]) for line in lines]


def decode(text):
    return [tuple(map(int, row.split(":"))) for row in text.split(",") if row]


@unittest.skipUnless((ROOT / "DB_Data/Gear46.json").exists(), "Requires the Edition 47 catalog")
class Rerolls47(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.c = self.create()
        self.char = self.db.get_player("guest-A")["character_sn"]
        self.db.set_currency("guest-A", gem=10000, gold=100000000)

    def grant(self, idx, count=1):
        return self.db.add_item("guest-A", idx, count)

    def saved(self, serial):
        return next(v for v in self.db.get_player("guest-A")["inventory"] if v["inven_sn"] == serial)

    def forge(self, serial, action=-1, revision=0, mask=0, *, http=200, **kw):
        data = dict(profile="guest-A", character=self.char, serial=serial, action=action,
                    revision=revision, mask=mask)
        data.update(kw)
        resp = self.server.app.test_client().post("/patch/", json=dict(pid=91547, packet=data))
        self.assertEqual(resp.status_code, http, resp.data)
        if http == 200:
            tag, rev, gems, bits, old, new, note = resp.get_data(as_text=True).split("|")
            self.assertEqual(tag, "47")
            return int(rev), int(gems), int(bits), decode(old), decode(new)

    def test_wind_migration_with_paid_preview(self):
        for idx in (3134830, 3139230):
            sn = self.grant(idx)["inven_sn"]
            with self.db.packet():
                slot = self.saved(sn)
                lines = [dict(skill_index=k, skill_point=p) for k,p in [(9,51),(4,26),(6,16),(15,11),(31,6)]]
                slot.update(items_skill=lines, forge_revision=5, forge_offer=dict(mask=1,lines=deepcopy(lines)))
                slot["items_socket"][0]["socket_index"] = 3150109
            for _ in range(2):
                self.db._load()
                self.login("guest-A")
                revision, gems, locks, old, new = self.forge(sn)
                self.assertEqual((revision, locks, old[0], new[0]), (5, 1, (8,51), (8,51)))
                self.assertEqual(self.saved(sn)["items_socket"][0]["socket_index"], 3150109)
            self.assertEqual(self.forge(sn, 1, revision)[1:4], (gems,0,new))

    def test_every_catalog_pool_and_roll(self):
        from WorldUtilities import item_handler as h
        h._load_item_master()
        found = set()
        for index, info in h._ITEM_MASTER.items():
            if not forge_slot.eligible(info):
                continue
            found.add(index)
            maximum = info["MaxSkillCount"]
            self.assertEqual(maximum, {"Weapon": 5, "Armor": 4, "Accessory": 4}[info["Category"]]
                             if info["Rarity"] == "Chaos" else (3 if info["Category"] == "Accessory" else 4))
            if info["Grade"] >= 26:
                self.assertEqual(info["MinSkillCount"], maximum)
            legal = set(h._skill_pool_for_info(info))
            if info["Category"] == "Weapon":
                a, b, s, t = arsenal.profile(index)
                channels = {7 + n for n in (a, b) if n >= 0} | {16+s, 16+t}
                if a == -1 or info["Rarity"] == "Chaos":
                    channels.add(4)
                self.assertEqual(legal & {4, 7, 8, 9, 10, 16, 17, 18, 19}, channels)
            elif info["TypeName"] == "Bracelet":
                self.assertTrue({6, 16, 17, 18, 19} <= legal)
            elif info["TypeName"] == "Cape":
                self.assertTrue({1, 2, 3, 32, 35} <= legal)
            for seed in range(6):
                lines = pairs(h._skill_rolls(index, seed, maximum))
                self.assertEqual(len(set(k for k, p in lines)), maximum)
                self.assertTrue(all(0 <= k <= 39 and 4 <= p <= 5 for k, p in lines))
                if info["Category"] == "Accessory" and maximum == 4:
                    self.assertIn(lines[-1][0], (1, 2, 3, 29, 32, 33, 35))
                    lines = lines[:-1]
                self.assertTrue(all(k in legal for k, p in lines))
        self.assertEqual(len(found), 1320+40*15)
        self.assertEqual({i for i in found if 3230000<=i<3231600},
                         {root+grade for root in range(3230000,3231600,40) for grade in range(16,31)})
        self.assertNotIn(3150000, found)
        self.assertEqual(h._skill_pool_for_info(h._item_master(3090570)), h._skill_pool_for_info(h._item_master(3090260)))
        self.assertEqual(h._skill_pool_for_info(h._item_master(3090571)), h._skill_pool_for_info(h._item_master(3090261)))
        self.assertNotEqual(h._skill_pool_for_info(h._item_master(3090570)), h._skill_pool_for_info(h._item_master(3090571)))

    def test_all_weapon_rolls_retain_combined_progress(self):
        from WorldUtilities import item_handler as h
        for idx in arsenal.WEAPONS:
            a, e, s = arsenal.legacy(idx)
            info = h._item_master(idx)
            caps = forge_slot.caps(info)
            for fraction in (0, .4, 1):
                roll = dict(bonusattack=round(a*fraction), bonuselement=round(e*fraction), bonusabnormal=round(s*fraction))
                slot = dict(inven_sn=14, item_index=idx, item_count=1, bonus_roll=roll)
                before = h._build_inventorydata(slot)
                h.initialize_endgame(slot)
                total = (roll["bonusattack"] + roll["bonuselement"]) / (a+e)
                self.assertAlmostEqual(sum(caps[:2])*total, slot["bonusattack"]+slot["bonuselement"], delta=.501)
                self.assertAlmostEqual(caps[2]*(roll["bonusabnormal"]/s if s else total), slot["bonusabnormal"], delta=.501)
                self.assertTrue(all(0 <= n <= cap for n, cap in zip(slot["bonus_roll"].values(), caps)))
                copy = deepcopy(slot)
                h.initialize_endgame(slot)
                self.assertEqual(slot, copy)
                self.assertEqual(h._build_inventorydata(slot), before)

    def test_login_repairs_only_endgame_keeps_paid_points_sockets_plus_and_gear(self):
        sn, stock = [self.grant(idx)["inven_sn"] for idx in (3026230, 45015)]
        with self.db.packet():
            item = self.saved(sn)
            item.pop("hone_caps",None)  # emulate a pre-47 roll
            item.update(items_skill=[dict(skill_index=k, skill_point=p) for k,p in [(4,51),(6,21),(6,49),(99,30)]],
                        bonus_roll=dict(bonusattack=364, bonuselement=594, bonusabnormal=313),
                        transcendence_level=60, transcendence_exp=11, is_lock=True)
            item["items_socket"][0]["socket_index"] = 3150106
            protected = deepcopy(self.saved(stock))
        self.db._load()
        c, _ = self.login("guest-A")
        after = self.inventory(c)[sn]
        rolled = pairs(after["items_skill"])
        self.assertEqual(rolled[0], (9, 51))
        self.assertEqual(rolled[2], (6, 49))
        self.assertEqual(len(dict(rolled)), 4)
        self.assertEqual([p for _, p in rolled], [51, 21, 49, 30])
        self.assertEqual([after[k] for k in ("bonusattack","bonuselement","bonusabnormal")], [0, 958, 313])
        self.assertEqual(after["items_socket"][0]["socket_index"], 3150106)
        self.assertEqual((after["transcendence_level"], after["transcendence_exp"], after["is_lock"]), (60, 11, True))
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(after, self.inventory(c)[sn])
        self.assertEqual(self.saved(stock), protected)

    def test_stale_malformed_and_unfunded_actions_do_not_spend(self):
        sn = self.grant(3048030)["inven_sn"]
        stock = self.grant(45015)
        self.db.set_currency("guest-A", gem=209)
        before = self.save.read_bytes()
        for i in (0, True, -1, 123456789, 3150000, stock["inven_sn"]):
            self.forge(i, http=400)
        for bad in (dict(action=True), dict(action=3), dict(mask=32), dict(mask=15), dict(mask=-1),
                    dict(mask="1"), dict(revision=None), dict(character=self.char+1)):
            self.forge(sn, http=400, **dict({"action": 0}, **bad))
        current = self.forge(sn)
        for mode, rev in ((0,0), (0,1), (1,0), (2,0)):
            self.assertEqual(self.forge(sn, mode, rev), current)
        self.assert_rejected(self.c, 80237, 307, inven_sn=sn)
        self.assertEqual(self.save.read_bytes(), before)
        self.db.set_currency("guest-A",gem=1000)
        self.assertTrue(self.send(self.c, 80237, inven_sn=stock["inven_sn"])["item_info"]["items_skill"])

    def test_lock_prices_and_limits_on_all_kinds(self):
        budget = 10000
        for idx, mask in ((3026230, 1), (3048030, 21), (3048430, 3), (3046430, 1),
                          (3090260, 10), (3090571, 1), (3090264, 9)):
            sn = self.grant(idx)["inven_sn"]
            shown = self.forge(sn)[3]
            extra = next(1 << i for i in range(len(shown)) if not mask & (1 << i))
            self.forge(sn, 0, 0, mask | extra, http=400)
            result = self.forge(sn, 0, 0, mask)
            budget -= 210 * (1 << mask.bit_count())
            self.assertEqual(result[:4], (1, budget, mask, shown))
            self.assertEqual(len(dict(result[4])), len(shown))
            for i, row in enumerate(shown):
                self.assertEqual(row == result[4][i], bool(mask & (1 << i)))
            self.assertEqual(self.forge(sn, 2, 1, mask), (2, budget, 0, shown, []))

    def test_concurrent_replay_disconnect_keep_and_accept(self):
        sn = self.grant(3048030)["inven_sn"]
        with self.db.packet():
            self.saved(sn)["items_skill"][4]["skill_point"] = 51
        before = self.forge(sn)[3]
        with ThreadPoolExecutor(max_workers=2) as threads:
            a, b = threads.map(lambda _: self.forge(sn, 0, 0, 21), range(2))
        self.assertEqual(a, b)
        self.assertEqual(a[:4], (1, 8320, 21, before))
        self.assertEqual(self.forge(sn, 0, 1), a)
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.forge(sn), a)
        item = self.inventory(c)[sn]
        self.assertEqual(pairs(item["items_skill"]), before)
        self.assert_rejected(c, 80213, 306, items=[item])
        self.assert_rejected(c, 80413, 306, type=before[0][0], item_main=item, item_material=[])
        self.assertEqual(self.forge(sn, 2, 1), (2, 8320, 0, before, []))
        pending = self.forge(sn, 0, 2, 16)
        self.assertEqual(self.forge(sn, 1, 1), pending)
        self.assertEqual(pending[4][4], before[4])
        accepted = self.forge(sn, 1, 3, 16)
        self.assertEqual(accepted, (4, 7900, 0, pending[4], []))
        self.db._load()
        self.assertEqual(self.forge(sn, 1, 3), accepted)
        self.assertEqual(pairs(self.inventory(c)[sn]["items_skill"]), accepted[3])

    def test_lower_rank_fills_and_passive_upgrade_survives(self):
        sn = self.grant(3048016)["inven_sn"]
        self.forge(sn, 0, 0, 2, http=400)
        offer = self.forge(sn, 0, 0, 1)
        self.assertEqual((offer[1], len(offer[3]), len(offer[4])), (9760, 1, 5))
        self.forge(sn, 1, 1)
        item = self.inventory(self.c)[sn]
        kind, points = offer[4][4]
        stone = self.grant(98760)
        target = self.send(self.c, 80413, type=kind, item_main=item, item_material=[stone])["item_result"]
        self.assertEqual(pairs(target["items_skill"])[4], (kind, points + 5))
        self.assertEqual(self.forge(sn, 0, 2)[0], 3)
        self.assertEqual(self.forge(sn, 0, 3, 16)[4][4], (kind, points+5))

    def test_legacy_resource_settings_never_refill_forge_costs(self):
        sn = self.grant(3048030)["inven_sn"]
        with self.db.packet():
            self.db.get_player("guest-A")["journey"] = {"stock": True, "loan": {"slots": {}}}
        paid = self.forge(sn, 0, 0, 7)
        self.assertEqual(paid[1], 8320)
        self.db._load()
        picked = self.forge(sn, 1, 1)
        self.assertEqual(picked[1], 8320)
        self.assertEqual(picked[3], paid[4])
        self.assertEqual(self.forge(sn, 0, 2, 7)[1], 6640)

    def test_polish_rank_up_and_hone_preserve_individual_fractions(self):
        from WorldUtilities import item_handler as h
        sn = self.grant(3048025)["inven_sn"]
        old = self.inventory(self.c)[sn]
        with patch("random.randint", side_effect=lambda lo,hi: (lo+hi)//2):
            result = self.send(self.c,80243,bonusreset_item=old,bonusreset_material=[self.grant(i,2) for i in (98200,98204,98208)])
        polished = result["bonusreset_item_result"]
        self.db._load()
        self.assertEqual(self.inventory(self.c)[sn],polished)
        self.assertEqual([polished[k] for k in forge_slot._HONES],
                         [(old[k]+1+v)//2 for k,v in zip(forge_slot._HONES,forge_slot.caps(h._item_master(3048025)))])
        extra, mat = self.grant(3048025), self.grant(3160020, 27)
        made = self.send(self.c,82325,compose_main=polished,compose_sub=[extra],compose_material=[mat,self.grant(98763,5)])["compose_result"]
        self.assertEqual((made["inven_sn"],made["item_index"]),(sn,3048026))
        self.assertEqual(made["items_skill"][:2],polished["items_skill"])
        self.assertEqual(len(dict(pairs(made["items_skill"]))),5)
        result = self.send(self.c,80211,inven_sn=sn,item_index=3048026,level_point=0,
                           ugr_stone=[self.grant(97027,100)])["upgrade_item"]
        self.assertGreater(result["item_index"],3048026)
        self.assertEqual(result["items_skill"],made["items_skill"])
        for item in (made, result):
            limits = forge_slot.caps(h._item_master(item["item_index"]))
            for key, limit in zip(forge_slot._HONES,limits):
                self.assertAlmostEqual(item[key]/limit,polished[key]/forge_slot.caps(h._item_master(3048025))[forge_slot._HONES.index(key)],delta=.01)
        self.db._load()
        self.assertEqual(self.inventory(self.c)[sn],result)
