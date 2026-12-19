"""Rank weights apply to ordinary Rift equipment after selecting an item family."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class RiftRanks(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.items = {int(row["Index"]): row for row in csv.DictReader(stream)}

    def test_all_openable_rooms_keep_exact_families_rarities_and_ranks(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses, quests_handler as quests
        from expansion import rifts, gear, returns

        lines = Counter()
        fixed = set()
        for card in bosses.cracks.by_index:
            offers = bosses.timespace_quests.get(card, 1)["drop_items"]
            families = defaultdict(list)
            for i in offers:
                item = self.items[i]
                if item["Category"] in ("Weapon", "Armor"):
                    key = item["Group"], item["Type"], item["Rarity"]
                    families[key].append(i)
            # Use the independent item group and slot from the CSV. The
            # runtime groups by Localize so interleaved item IDs are valid.
            expected = [tuple(sorted(pool, key=lambda i: int(self.items[i]["Grade"])))
                        for pool in families.values() if len(pool) > 1]
            self.assertCountEqual(quests._items_index.equipment_ranks(offers), expected, card)
            for pool in families.values():
                line = sorted(pool, key=lambda i: int(self.items[i]["Grade"]))
                rarity = self.items[line[0]]["Rarity"]
                lines[len(line)] += 1
                if len(line) == 1:
                    fixed.add(rarity)
                    continue
                odds = {2: (7, 3), 3: (6, 3, 1)}[len(line)]
                winners = Counter()
                # Exhaust every ticket using a real item packet and card.
                original = bosses._itemdata_entry(line[-1])
                for roll in range(10):
                    drop = original.copy()
                    with patch.object(bosses.random, "choice", side_effect=lambda tickets: tickets[roll]):
                        bosses._rank_rift_pickups(quests._items_index, [dict(drop_items=[drop])], offers)
                    winners[drop["item_index"]] += 1
                    self.assertEqual(drop, bosses._itemdata_entry(drop["item_index"]))
                self.assertEqual(winners, dict(zip(line, odds)), (card, line))
            if card in rifts.ALL_CARDS:
                depth, lead = rifts.ALL_CARDS[card]
                for profile in returns.members(depth, lead):
                    for rarity in gear.bonus_tiers(depth, profile):
                        for i in gear.bonus_gear(depth, profile, rarity):
                            self.assertNotIn(i, offers)
                            if self.items[i]["Category"] in ("Weapon", "Armor"):
                                self.assertEqual(int(self.items[i]["Grade"]), 16)
                                fixed.add(rarity)
        self.assertEqual(len(bosses.cracks.by_index), 50)
        self.assertEqual(lines[3], 42)
        self.assertEqual(lines[2], 179)
        self.assertEqual(fixed, {"Normal", "OtherWorldly", "Hero", "Legendary", "Mythical", "Chaos"})

    def test_no_replacement_within_actor_and_fixed_materials(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses, quests_handler as quests

        # Lyrius has interleaved weapon IDs. Twin ranks can both appear,
        # across two actors, without either actor picking the same ID twice.
        actors = [dict(drop_items=[bosses._itemdata_entry(i) for i in ids])
                  for ids in ((39002, 38992, 96200), (39002, 97309))]
        expected = deepcopy(actors)
        expected[0]["drop_items"][0:2] = reversed(expected[0]["drop_items"][0:2])
        expected[1]["drop_items"][0] = bosses._itemdata_entry(38992)
        with patch.object(bosses.random, "choice", side_effect=lambda tickets: tickets[0]) as draw:
            bosses._rank_rift_pickups(quests._items_index, actors, bosses.timespace_quests.get(175103, 1)["drop_items"])
        self.assertEqual(draw.call_count, 3)
        self.assertEqual(actors, expected)

    def test_native_and_expansion_spawns_use_weights_once_per_selected_piece(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses, quests_handler as quests

        for card in bosses.cracks.by_index:
            quest = bosses.timespace_quests.get(card, 1)
            lines = quests._items_index.equipment_ranks(quest["drop_items"])
            last = {i: line[-1] for line in lines for i in line}
            # Always choose the last ticket for rank draws. Force other
            # choices to their first ticket so an omitted draw is visible.
            def pick(pool):
                return pool[-1] if len(set(pool)) < len(pool) else pool[0]

            with patch.object(bosses.random, "shuffle"), patch.object(bosses.random, "choice", side_effect=pick), \
                    patch.object(bosses.random, "randrange", return_value=0), \
                    patch.object(bosses, "_rank_rift_pickups", wraps=bosses._rank_rift_pickups) as rank:
                actors = bosses._build_boss_spawn_data(quest, card, 1)
            self.assertEqual(rank.call_count, 1, card)
            selected = [drop["item_index"] for actor in actors for drop in actor["drop_items"]]
            self.assertEqual(len(selected), 3 * len(actors))
            self.assertTrue(set(selected).issubset(quest["drop_items"]))
            if lines:
                ranked = [i for i in selected if i in last]
                self.assertTrue(ranked, card)
                self.assertEqual(ranked[0], last[ranked[0]], card)

    def test_paid_attempt_replays_the_saved_rank_and_refuses_another_rank(self):
        from QuestsHandlers import quests_bosscrack_handler as bosses

        self.enterContext(patch.dict(os.environ, IRE_SOLO="1"))
        self.enterContext(patch("time.time", return_value=1780000000))
        client = self.create()
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"]["20001:1"] = True
        self.db.add_item("guest-A", 97510, 1)
        self.send(client, 82005, crack_index=175000, is_gem=False)
        req = dict(crack_index=175000, crack_level=1)
        with patch.object(bosses, "_boss_pickup_count", return_value=1), \
                patch.object(bosses.random, "shuffle"), \
                patch.object(bosses.random, "choice", side_effect=lambda tickets: tickets[-1]):
            result = self.send(client, 82009, **req)
        drop, = result["boss_data"][0]["drop_items"]
        self.assertEqual(drop["item_index"], 32260)
        self.db._load()
        with patch.object(bosses, "_rank_rift_pickups") as reroll:
            self.assertEqual(self.send(client, 82009, **req), result)
            reroll.assert_not_called()
        self.assert_rejected(client, 82015, 306, items_drop=[dict(drop, item_index=32250)])
        self.assertEqual(self.send(client, 82015, items_drop=[drop])["get_items_drop"], [drop])
