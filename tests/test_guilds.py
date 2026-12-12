"""Guild packet integration tests against encrypted requests and temporary saves."""
from datetime import datetime, timezone
from unittest.mock import patch

import test_server


class Guilds(test_server.EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.now = int(datetime(2026, 1, 10, tzinfo=timezone.utc).timestamp())
        clock = patch("WorldUtilities.guilds.time.time", return_value=self.now)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.master = self.create("device-master", "Hazel")
        self.other = self.create("device-applicant", "Sage")
        self.master_sn = self.profile(self.master)["character_sn"]
        self.other_sn = self.profile(self.other)["character_sn"]
        self.send(self.master, 84105, guild_name="Winter", emblem=2, guild_info="Climb")
        self.sn = self.send(self.master, 84103)["guild_sn"]

    def admit(self, client):
        sn = self.profile(client)["character_sn"]
        self.send(client, 84107, guild_sn=self.sn)
        self.send(self.master, 84111, target_character_sn=sn, proc_type=0)
        return sn

    def test_applications_search_rejection_expiry_and_restart(self):
        self.assert_rejected(self.other, 84105, 1100, guild_name="WINTER", emblem=1)
        self.assert_rejected(self.other, 84105, 1101, guild_name="x", emblem=1)
        self.assert_rejected(self.other, 84105, 1102, guild_name="Summer", emblem=0)
        self.assertEqual(self.send(self.other, 84101)["guild_list"][0]["guild_sn"], self.sn)
        self.assertEqual(self.send(self.other, 84127, search_name="inTE")["guild_list"][0]["info"], "Climb")
        self.send(self.master, 84131, status=False)
        self.assert_rejected(self.other, 84107, 1115, guild_sn=self.sn)
        self.send(self.master, 84131, status=True)
        self.send(self.other, 84107, guild_sn=self.sn)
        self.assert_rejected(self.other, 84107, 1127, guild_sn=self.sn)
        self.assertEqual(self.send(self.master, 84109)["character_list"][0]["character_sn"], self.other_sn)
        self.send(self.master, 84111, target_character_sn=self.other_sn, proc_type=1)
        self.assertEqual(self.send(self.master, 84109)["character_list"], [])
        self.send(self.other, 84107, guild_sn=self.sn)
        self.clock.return_value += 2 * 86400
        self.assertEqual(self.send(self.master, 84109)["character_list"], [])
        self.admit(self.other)
        self.db._load()
        self.assertEqual(self.profile(self.other)["guild_name"], "Winter")
        self.assertEqual(self.send(self.master, 84103)["member_count"], 2)
        roster = self.send(self.other, 84143, guild_sn=self.sn)["member"]
        self.assertEqual(roster, self.send(self.master, 84129)["member"])
        self.assertNotIn("device-", str(roster))
        self.assertNotIn("device-", str(self.db.data["guilds"]))

    def test_permissions_transfer_departure_and_disband(self):
        self.admit(self.other)
        self.assert_rejected(self.master, 84115, 1108)
        self.assert_rejected(self.master, 84113, 1123, target_character_sn=self.master_sn, proc_type=0)
        self.assert_rejected(self.other, 84125, 1110, text_value="Invalid", proc_type=0)
        self.send(self.master, 84123, target_character_sn=self.other_sn, proc_type=1)
        self.send(self.other, 84125, text_value="News", proc_type=0)
        self.send(self.other, 84125, text_value="Climb again", proc_type=1)
        self.assertEqual(self.send(self.master, 84103)["notice"], "News")
        self.assert_rejected(self.other, 84113, 1110, target_character_sn=self.master_sn, proc_type=1)
        self.assert_rejected(self.other, 84123, 1110, target_character_sn=self.other_sn, proc_type=0)
        self.send(self.master, 84123, target_character_sn=self.other_sn, proc_type=0)
        self.assertEqual(self.send(self.master, 84103)["grade"], 2)
        self.assertEqual(self.send(self.other, 84103)["master_name"], "Sage")
        self.send(self.master, 84113, target_character_sn=self.master_sn, proc_type=0)
        self.assert_rejected(self.master, 84107, 1107, guild_sn=self.sn)
        self.assertEqual(self.profile(self.master)["guild_sn"], 0)
        self.clock.return_value += 86400
        self.send(self.master, 84107, guild_sn=self.sn)
        self.send(self.other, 84115)
        self.assertEqual(self.send(self.master, 84101)["guild_list"], [])
        self.assertEqual(self.profile(self.other)["guild_name"], "")

    def test_officers_and_expulsion(self):
        self.admit(self.other)
        first = self.admit(self.create("device-first", "Birch"))
        second = self.admit(self.create("device-second", "Ash"))
        for sn in (self.other_sn, first):
            self.send(self.master, 84123, target_character_sn=sn, proc_type=1)
        self.assert_rejected(self.master, 84123, 1117, target_character_sn=second, proc_type=1)
        self.assert_rejected(self.other, 84113, 1110, target_character_sn=first, proc_type=1)
        self.send(self.master, 84123, target_character_sn=first, proc_type=2)
        self.send(self.other, 84113, target_character_sn=first, proc_type=1)
        self.assertEqual(self.send(self.master, 84103)["member_count"], 3)

    def test_attendance_and_supply_once(self):
        self.send(self.master, 84121)
        self.assertEqual(self.send(self.master, 84103)["attend_time"], 86400)
        self.assert_rejected(self.master, 84121, 1114)
        reward = self.send(self.master, 84139)["item_list"][0]
        self.assertEqual(reward["item_index"], 96520)
        self.assertEqual(self.inventory(self.master)[reward["inven_sn"]]["item_count"], 1)
        self.assert_rejected(self.master, 84139, 1120)
        self.clock.return_value += 86400
        self.send(self.master, 84121)
        self.assert_rejected(self.master, 84139, 1120)
        self.assertEqual(self.send(self.master, 84103)["fame"], 1)

    def test_donation_rates_limits_and_monthly_rank(self):
        self.send(self.other, 84105, guild_name="Summer", emblem=3)
        self.assert_rejected(self.other, 84117, 1125, give_coin=1, trade_type=0)
        with self.db.packet():
            self.db.get_player("device-applicant")["character_exp"] = 38444
            self.db.set_currency("device-applicant", gold=1000, gem=2, bone=500)
        self.assert_rejected(self.other, 84117, 303, give_coin=2, trade_type=0)
        for trade, amount in enumerate((1, 1, 98)):
            funds = self.send(self.other, 84117, trade_type=trade, give_coin=amount)
        self.assertEqual((funds["remain_gem"], funds["remain_gold"], funds["remain_bone"]), (0, 0, 10))
        self.assert_rejected(self.other, 84117, 1111, give_coin=1, trade_type=2)
        info = self.send(self.other, 84103)
        self.assertEqual((info["coin"], info["fame"]), (100, 500))
        ranks = self.send(self.master, 84133)
        self.assertEqual(ranks["list"][0]["guild_name"], "Summer")
        self.clock.return_value += ranks["remain_sec"]
        info = self.send(self.other, 84103)
        self.assertEqual((info["coin"], info["fame"]), (100, 0))
        self.send(self.other, 84117, trade_type=2, give_coin=1)
