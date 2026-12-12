"""Time-space rift lifecycle using the supplied crack, quest and spawner catalogs."""
from unittest.mock import patch

from test_server import EncryptedBMNet


class Rifts(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        clock = patch("QuestsHandlers.quests_bosscrack_handler.time.time", return_value=1770000000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.owner = self.create("summoner", "Fern")
        self.db.set_currency("summoner", gem=300)

    def unlock(self, client):
        for index in (20000, 20001):
            self.send(client, 80407, quest_index=index, quest_level=1)
            self.send(client, 80403, quest=[True] * 3)

    def invite(self, name):
        client = self.create(name, name)
        self.unlock(client)
        self.db.set_currency(name, bone=100)
        self.send(self.owner, 80607, character_sn_res=self.profile(client)["character_sn"])
        self.send(client, 80609, request_sn=self.profile(self.owner)["character_sn"], is_accept=True)
        return client

    def test_costs_retry_and_saved_attempt(self):
        self.assert_rejected(self.owner, 82005, 403, crack_index=175000, is_gem=True)
        self.unlock(self.owner)
        self.assert_rejected(self.owner, 82005, 954, crack_index=175000, is_gem=False)
        self.assert_rejected(self.owner, 82009, 957, crack_index=175000, crack_level=1)
        self.assert_rejected(self.owner, 82015, 9997)
        offered = self.db.add_item("summoner", 97510, 1)
        self.send(self.owner, 80257, inven_sn=offered["inven_sn"], islock=True)
        self.assert_rejected(self.owner, 82005, 954, crack_index=175000, is_gem=False)
        self.send(self.owner, 80257, inven_sn=offered["inven_sn"], islock=False)
        opened = self.send(self.owner, 82005, crack_index=175000, is_gem=False)
        self.assertEqual(opened["item_data"]["item_index"], 97510)
        self.assertEqual(opened["item_data"]["item_count"], 0)
        self.assertEqual(opened["remain_gem"], 300)
        self.assertEqual(opened["cracks_data"][0]["play_end_sec"], 3600)
        self.assert_rejected(self.owner, 82005, 952, crack_index=175000, is_gem=True)
        self.assert_rejected(self.owner, 82001, 512, crack_index=175000)
        self.send(self.owner, 82009, crack_index=175000, crack_level=1)
        self.send(self.owner, 82013)
        self.assert_rejected(self.owner, 82015, 9997)
        self.assert_rejected(self.owner, 82013, 9997)
        self.send(self.owner, 84105, guild_name="Autumn", emblem=2)
        start = self.send(self.owner, 82009, crack_index=175000, crack_level=1)
        boss = start["boss_data"][0]
        self.assertEqual(boss["index"], 179000)
        self.assertTrue(boss["uid"])
        self.db._load()
        self.assertEqual(self.send(self.owner, 82009, crack_index=175000, crack_level=1), start)
        drop = boss["drop_items"][0]
        self.assert_rejected(self.owner, 82015, 306, items_drop=[drop, dict(item_index=1, item_count=10)])
        before = self.profile(self.owner)
        result = self.send(self.owner, 82015, items_drop=[drop], quest=[True] * 3)
        self.assertEqual(result["crack_index"], 175000)
        self.assertEqual(result["get_items_drop"], [drop])
        self.assertEqual(result["remain_exp"], before["character_exp"] + 665)
        self.assertEqual(result["remain_gold"], before["character_gold"] + 780)
        self.assertEqual(self.send(self.owner, 84103)["fame"], 10)
        self.assert_rejected(self.owner, 82015, 9997, items_drop=[drop])
        self.assertEqual(self.send(self.owner, 82003)["cracks_data"], [])

    def test_join_friend_and_send_summoner_reward_once(self):
        self.unlock(self.owner)
        friend = self.invite("Sage")
        outsider = self.create("visitor", "Ash")
        opened = self.send(self.owner, 82005, crack_index=175000, is_gem=True)
        self.assertEqual(opened["remain_gem"], 240)
        self.assertEqual(self.send(outsider, 82003)["cracks_data"], [])
        self.assert_rejected(outsider, 82007, 953, crack_index=175000)
        card = self.send(friend, 82003)["cracks_data"][0]
        self.assertEqual(card["status_type"], 1)
        self.assertEqual(card["crack_sn"], opened["cracks_data"][0]["crack_sn"])
        self.assert_rejected(friend, 82009, 957, crack_index=175000, crack_level=1)
        self.db.set_currency("Sage", bone=29)
        self.assert_rejected(friend, 82007, 317, crack_index=175000)
        self.db.set_currency("Sage", bone=30)
        joined = self.send(friend, 82007, crack_index=175000)
        self.assertEqual(joined["remain_bone"], 0)
        self.assertEqual(joined["cracks_data"][0]["status_type"], 2)
        self.assert_rejected(friend, 82007, 951, crack_index=175000)
        self.assertEqual(self.send(self.owner, 82003)["cracks_data"][0]["add_member_count"], 2)
        for client in (self.owner, friend):
            self.send(client, 82009, crack_index=175000, crack_level=1)
            self.send(client, 82015)
            self.assert_rejected(client, 82015, 9997)
        mail = [p for p in self.send(self.owner, 80701)["post_list"] if p["post_type"] == 13]
        self.assertEqual(len(mail), 1)
        self.assertEqual(mail[0]["quest_index"], 175000)
        self.assertEqual(mail[0]["target_character_name"], "Sage")
        self.assertEqual(mail[0]["remain_sec"], 7 * 86400)
        claimed = self.send(self.owner, 80703, post_sn=mail[0]["post_sn"])
        self.assertEqual(claimed["item_list"][0]["item_index"], 96200)
        self.assertEqual(self.send(self.owner, 80703, post_sn=mail[0]["post_sn"])["item_list"], [])

    def test_capacity_hide_and_expiry(self):
        self.unlock(self.owner)
        friends = [self.invite(name) for name in ("Alder", "Yew", "Maple", "Pine", "Rowan")]
        self.db.set_currency("summoner", gem=59)
        self.assert_rejected(self.owner, 82005, 302, crack_index=175000, is_gem=True)
        self.db.set_currency("summoner", gem=60)
        self.send(self.owner, 82005, crack_index=175000, is_gem=True)
        self.assertEqual(self.send(friends[-1], 82001, crack_index=175000)["cracks_data"], [])
        for friend in friends[:3]:
            self.send(friend, 82007, crack_index=175000)
        self.assert_rejected(friends[3], 82007, 955, crack_index=175000)
        self.send(self.owner, 82009, crack_index=175000, crack_level=1)
        self.clock.return_value += 3600
        self.assert_rejected(self.owner, 82015, 9997)
        for client in [self.owner, *friends]:
            self.assertEqual(self.send(client, 82003)["cracks_data"], [])

    def test_every_catalog_rift_cleared_in_reverse_order(self):
        from QuestsHandlers.quests_bosscrack_handler import cracks
        self.assertGreaterEqual(len(cracks.by_index), 16)
        with self.db.packet():
            cleared = self.db.get_player("summoner")["quests"]["cleared_map"]
            for row in cracks.by_index.values():
                cleared[f"{row['quest_index']}:{row['quest_level']}"] = True
        self.db.set_currency("summoner", gem=100000)
        for index in cracks.by_index:
            self.send(self.owner, 82005, crack_index=index, is_gem=True)
        for index in reversed(cracks.by_index):
            start = self.send(self.owner, 82009, crack_index=index, crack_level=1)
            self.assertTrue(start["boss_data"])
            self.assertTrue(all(b["index"] and b["uid"] for b in start["boss_data"]))
            self.assertEqual(self.send(self.owner, 82015)["crack_index"], index)
        self.assertEqual(self.send(self.owner, 82003)["cracks_data"], [])
