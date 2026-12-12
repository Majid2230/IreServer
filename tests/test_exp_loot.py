"""Rift IV–VI loot, unlocks and interrupted attempts on the encrypted solo API."""
from collections import Counter
import csv
import os
from unittest.mock import patch

from expansion import gear, rifts
from replay import ROOT
from test_server import EncryptedBMNet


# Independent cutoffs. Each interval includes its first and last possible roll.
BANDS = {
    4: ((0, 7, "Legendary"), (8, 99, None)),
    5: ((0, 3, "Mythical"), (4, 99, None)),
    6: ((0, 6, "Mythical"), (7, 11, "Chaos"), (12, 99, None)),
}
GATES = {4: "20063:5", 5: "20035:6", 6: "20063:6"}


class RiftLoot(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.items = {int(r["Index"]): r for r in csv.DictReader(f)}

    def setUp(self):
        super().setUp()
        if gear.mats(4)[0] not in self.items:
            self.skipTest("Generate the expansion catalogs before running Rift tests")
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="0"))
        self.enterContext(patch("time.time", return_value=1780000000))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=2_000_000)
        with self.db.packet():
            self.player()["inven_index"] = 1050

    def player(self):
        return self.db.get_player("guest-A")

    def unlock(self, depth):
        with self.db.packet():
            self.player()["quests"]["cleared_map"][GATES[depth]] = True

    def reconnect(self):
        self.db.data = {"players": {}}
        self.db._load()
        self.c, _ = self.login("guest-A")

    def quantities(self):
        counts = Counter()
        for slot in self.inventory(self.c).values():
            counts[slot["item_index"]] += slot["item_count"]
        return counts

    def summon(self, depth, profile):
        index = 175000 + (depth - 1) * 100 + profile
        token = 3100000 + index - 175300
        self.db.add_item("guest-A", token, 1)
        result = self.send(self.c, 82005, crack_index=index, is_gem=False)
        item = result["item_data"]
        self.assertEqual((item["item_index"], item["item_count"]), (token, 0))
        self.assertEqual(self.quantities()[token], 0)
        return dict(crack_index=index, crack_level=1)

    def boundaries(self, depth):
        self.unlock(depth)
        clears = 0
        for p in range(5):
            # Force one direct gear pickup and one matching material from the
            # real quest list, keeping the bonus draw independent.
            main = gear.main_gear(depth, p)
            material = gear.mats(depth)[p % 2]
            target = next(i for i in main if self.items[i]["Category"] == ("Weapon" if p < 2 else "Armor"))
            def prioritize(entries):
                entries.sort(key=lambda i: i not in (material, target))

            runs = 0
            for lo, hi, tier in BANDS[depth]:
                for roll in (lo, hi):
                    with self.subTest(depth=depth, profile=p, roll=roll), \
                            patch.object(rifts, "randrange", return_value=roll) as draw:
                        req = self.summon(depth, p)
                        before = self.quantities()
                        with patch("QuestsHandlers.quests_handler.random.shuffle", side_effect=prioritize):
                            start = self.send(self.c, 82009, **req)
                        drops = start["boss_data"][0]["drop_items"][:2]
                        self.assertCountEqual([i["item_index"] for i in drops], [target, material])
                        self.reconnect()
                        self.assertEqual(self.send(self.c, 82009, **req)["boss_data"], start["boss_data"])
                        draw.assert_not_called()
                        win = self.send(self.c, 82015, items_drop=drops)
                        self.assertEqual(win["crack_index"], req["crack_index"])
                        self.assertEqual(win["get_items_drop"], drops)
                        bonus = win["get_quest_Items"]
                        expected = Counter([material, target])
                        if tier:
                            reward, = bonus
                            index = reward["item_index"]
                            self.assertIn(index, gear.bonus_gear(depth, p, tier))
                            self.assertEqual(reward["item_count"], 1)
                            self.assertEqual(self.items[index]["Rarity"], tier)
                            self.assertEqual(self.items[index]["Category"], "Weapon" if p < 2 else "Armor")
                            expected[index] += 1
                        else:
                            self.assertEqual(bonus, [])
                        changed = win["total_remain_items"]
                        self.assertCountEqual([i["item_index"] for i in changed], expected.elements())
                        self.assertTrue(all(i["get_item_count"] == 1 for i in changed))
                        self.assert_rejected(self.c, 82015, 9997, items_drop=drops)
                        self.reconnect()
                        self.assert_rejected(self.c, 82015, 9997, items_drop=drops)
                        self.assert_rejected(self.c, 82009, 957, **req)
                        self.assertEqual(self.quantities(), before + expected)
                        runs += 1
                        clears += 1
                        self.assertEqual(self.player()["exp_depths"], {str(depth): clears})
                        self.assertEqual(self.player()["exp_cards"][str(req["crack_index"])], runs)
                        draw.assert_called_once_with(100)

    def test_depth_iv(self):
        self.boundaries(4)

    def test_depth_v(self):
        self.boundaries(5)

    def test_depth_vi(self):
        self.boundaries(6)

    def test_bonus_probabilities(self):
        for depth, bands in BANDS.items():
            self.assertEqual([rifts.bonus_tier(depth, n) for n in range(100)],
                             [tier for lo, hi, tier in bands for _ in range(lo, hi+1)])

    def test_unlock_only_on_success_and_persistent_after_restart(self):
        for depth in (4, 5, 6):
            with self.subTest(depth=depth):
                self.assert_rejected(self.c, 82005, 403, crack_index=rifts.index(depth, 0), is_gem=False)
                self.unlock(depth)
                requests = {}
                for mat in gear.mats(depth):
                    _, box, count = gear.EXCHANGES[mat]
                    slot = self.db.add_item("guest-A", mat, count)
                    fields = dict(compose_main=dict(slot, item_count=1),
                                  compose_material=[dict(slot, item_count=count-1)])
                    requests[mat] = fields
                    self.assert_rejected(self.c, 82325, 309, **fields)

                req = self.summon(depth, 0)
                self.send(self.c, 82009, **req)
                self.send(self.c, 82013)
                self.reconnect()
                self.assert_rejected(self.c, 82015, 9997)
                self.send(self.c, 82009, **req)
                with patch.object(rifts, "randrange", return_value=99) as draw:
                    self.assert_rejected(self.c, 82015, 306, items_drop=[dict(item_index=1, item_count=1)])
                    for fields in requests.values():
                        self.assert_rejected(self.c, 82325, 309, **fields)
                    draw.assert_not_called()
                    self.send(self.c, 82015)
                    draw.assert_called_once_with(100)
                self.reconnect()
                for mat, fields in requests.items():
                    _, box, _ = gear.EXCHANGES[mat]
                    crafted = self.send(self.c, 82325, **fields)
                    self.assertEqual(crafted["compose_result"]["item_index"], box)
                    self.reconnect()
                    counts = self.quantities()
                    self.assertEqual(counts[mat], 0)
                    self.assertEqual(counts[box], 1)
                self.assertEqual(self.player()["exp_depths"], {str(i): 1 for i in range(4, depth+1)})
