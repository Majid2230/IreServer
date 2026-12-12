"""Exercise the two login calendars and camp guide using encrypted requests."""
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from test_server import EncryptedBMNet

DAY = 86400
NOON = 20500 * DAY + DAY // 2


class Calendar(EncryptedBMNet):
    def test_credit_on_creation_and_thirty_visits(self):
        with patch("player_db._now", return_value=NOON) as clock:
            c = self.create()
            player = self.send(c, 80103)
            self.assertEqual((player["attend_count"], player["lete_count"]), (1, 1))
            first = player["character_data"]
            self.assertEqual((first["character_gold"], first["character_mileage"]), (1500, 15))
            self.assertEqual(len(self.send(c, 80701)["post_list"]), 2)
            inventory = self.inventory(c)
            self.send(c, 80101, character_name="Raven", weapon_item_type=3)
            self.assertEqual(self.profile(c), first)
            for visit in range(2, 31):
                clock.return_value += DAY
                before = self.profile(c)
                c, status = self.login("guest-A")
                self.assertTrue(status["is_today_first_login"])
                got = self.send(c, 80103)
                self.assertEqual((got["attend_count"], got["lete_count"]), (visit, min(visit, 8)))
                profile = got["character_data"]
                if visit in (8, 9):
                    self.assertEqual(profile["character_mileage"] - before["character_mileage"],
                                     {8: 40, 9: 45}[visit])
                if visit == 11:
                    self.assertEqual(profile["character_gold"] - before["character_gold"], 4000)
                self.db._load()
                c, duplicate = self.login("guest-A")
                self.assertFalse(duplicate["is_today_first_login"])
                self.assertEqual(self.profile(c), profile)
            self.assertEqual(profile["character_gold"], 59500 + 2500)
            self.assertEqual(profile["character_mileage"], 2270 + 155)
            self.assertEqual(profile["character_gem"], first["character_gem"] + 1261 + 77)
            self.assertEqual(self.inventory(c), inventory)
            clock.return_value += DAY
            c, _ = self.login("guest-A")
            day31 = self.send(c, 80103)
            self.assertEqual((day31["attend_count"], day31["lete_count"]), (1, 8))
            self.assertEqual(day31["character_data"]["character_gold"], profile["character_gold"] + 1000)

    def test_return_after_absence_concurrent_login_and_clock_rewind(self):
        with patch("player_db._now", return_value=NOON) as clock:
            c = self.create()
            before = self.profile(c)
            clock.return_value += 6 * DAY
            with ThreadPoolExecutor(max_workers=2) as workers:
                logins = list(workers.map(self.login, ["guest-A", "guest-A"]))
            self.assertEqual(sum(r["is_today_first_login"] for _, r in logins), 1)
            self.assertEqual([r["attend_count"] for _, r in logins], [2, 2])
            after = self.profile(c)
            self.assertEqual(after["character_gem"], before["character_gem"] + 25)
            self.assertEqual(after["character_gold"], before["character_gold"] + 1500)
            self.db._load()
            for elapsed in (2, 6):
                clock.return_value = NOON + elapsed * DAY
                c, status = self.login("guest-A")
                self.assertFalse(status["is_today_first_login"])
                self.assertEqual(self.profile(c), after)

    def test_migrate_cumulative_counter_without_retroactive_credit(self):
        with patch("player_db._now", return_value=NOON) as clock:
            c = self.create()
            with self.db.packet():
                player = self.db.get_player("guest-A")
                del player["calendar"]
                player["counters"].update(attend_count=64, lete_count=0)
            before = self.profile(c)
            c, status = self.login("guest-A")
            self.assertEqual(status["attend_count"], 4)
            self.assertEqual(self.send(c, 80103)["lete_count"], 8)
            self.assertEqual(self.profile(c), before)
            clock.return_value += DAY
            c, _ = self.login("guest-A")
            self.assertEqual(self.profile(c)["character_gem"], before["character_gem"] + 1)


class CampGuides(EncryptedBMNet):
    def clear(self, c, index):
        self.send(c, 80407, quest_index=index, quest_level=1)
        return self.send(c, 80403)["tutorial_index"]

    def gifts(self, c):
        return {i["item_index"]: i for i in self.send(c, 80411)["item_list"]}

    def test_reinforce_disassemble_compose_and_armor(self):
        c = self.create()
        self.assertEqual(self.gifts(c), {})
        self.clear(c, 20000)
        self.assertEqual(self.clear(c, 20001), 187005)
        self.assertEqual(self.send(c, 82507)["tutorial_index"], 187005)
        stone = self.gifts(c)[97002]
        self.assertEqual((stone["item_count"], stone["get_item_count"]), (3, 3))
        self.db._load()
        c, _ = self.login("guest-A")
        self.assertEqual(self.gifts(c), {})
        self.assertEqual(self.send(c, 82507)["tutorial_index"], 187005)
        weapon = next(x for x in self.inventory(c).values() if x["item_index"] == 45000)
        reinforced = self.send(c, 80211, inven_sn=weapon["inven_sn"], item_index=45000,
                               level_point=0, ugr_stone=[stone])["upgrade_item"]
        self.assertEqual(reinforced["item_index"], 45004)
        c, _ = self.login("guest-A")
        self.assertEqual(self.send(c, 82507)["tutorial_index"], 187020)
        self.assertEqual(self.clear(c, 20002), 187030)
        self.assertEqual(self.gifts(c), {})
        self.assertEqual(self.clear(c, 20003), 187060)
        spare = self.gifts(c)[45000]
        self.assertNotEqual(spare["inven_sn"], weapon["inven_sn"])
        self.assertFalse(spare["item_state"])
        self.assertEqual(self.send(c, 82321, items=[spare])["items_get"][0]["item_index"], 97002)
        self.assertEqual(self.gifts(c), {})
        self.assertEqual(self.clear(c, 20004), 187090)
        kit = self.gifts(c)
        self.assertEqual(set(kit), {45004, 97200})
        self.assertEqual(self.gifts(c), {})
        composed = self.send(c, 82325, compose_main=reinforced, compose_sub=[kit[45004]],
                             compose_material=[kit[97200]])
        self.assertEqual(composed["compose_result"]["item_index"], 45005)
        self.assertEqual(composed["remain_gold"], 1500 + 41*3 + 46 - 390 - 1160)
        for index in (20005, 20006, 20007):
            self.clear(c, index)
        armor = next(x for x in self.inventory(c).values() if x["item_index"] == 55000)
        item = self.gifts(c)[97102]
        self.assertEqual(item["item_count"], 1)
        self.send(c, 80211, inven_sn=armor["inven_sn"], item_index=55000, level_point=0, ugr_stone=[item])
        self.assertEqual(self.gifts(c), {})

    def test_only_fill_missing_supplies_and_clear_old_guides(self):
        c = self.create()
        self.clear(c, 20000)
        self.db.add_item("guest-A", 97002, 2)
        self.clear(c, 20001)
        stone = self.gifts(c)[97002]
        self.assertEqual((stone["item_count"], stone["get_item_count"]), (3, 1))
        self.send(c, 80407, quest_index=20002, quest_level=1)
        self.send(c, 80405)
        self.assertEqual(self.send(c, 82507)["tutorial_index"], 0)
        self.assertEqual(self.clear(c, 20001), 0)
        self.assertEqual(self.gifts(c), {})
