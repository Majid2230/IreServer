"""Expedition rewards, world refreshes and real-time cooldowns in one local save."""
import csv
from datetime import datetime, timezone
import json
import os
from unittest.mock import patch

from crypto_utils import aes_decode_urlsafe, aes_encode_urlsafe
from replay import ROOT
from test_server import EncryptedBMNet


TEMPLE, MINE, CATACOMB, REFINERY, ECHO = 185000, 185010, 185020, 185030, 185040
MONDAY = (1464 * 14 - 3) * 86400


def rows(kind):
    with (ROOT / "DB_Data" / f"SystemData_{kind}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class SoloExpeditions(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.facilities = {(int(r["Index"]), int(r["Grade"])): r for r in rows("Expedition")}
        cls.durations = {r["Type"]: int(r["KeepTime"]) for r in rows("PlayerSkill") if r["Category"] == "Buff"}
        cls.xp = {int(r["Level"]): int(r["Start_Exp"]) for r in rows("Player")}

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_CAMPAIGN_GRACE_SECONDS="3600"))
        self.clock = self.enterContext(patch("time.time", return_value=MONDAY + 120))
        self.c = self.create()

    def reload(self):
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.db.list_players(), ["guest-A"])

    def clear(self, index):
        with self.db.packet():
            self.db.get_player("guest-A")["quests"]["cleared_map"][f"{index}:1"] = True

    def tasks(self):
        return {t["expedition_index"]: t for t in self.send(self.c, 82501)["expedition"]}

    def buffs(self):
        return {b["type"]: b["remain_sec"] for b in self.send(self.c, 82507)["character_buff"]}

    def enum_packet(self, pid):
        # BMNet.dll lists these IDs without packet classes. Verify the local
        # replies through subsequent typed world and character packets.
        self.assertNotIn(self.names[pid], self.schemas)
        self.assertNotIn(self.names[pid + 1], self.schemas)
        request = json.dumps({"pid": pid, "packet": "{}"}).encode()
        response = self.c.post("/patch/", data={"payload": aes_encode_urlsafe(request)})
        self.assertEqual(response.status_code, 200)
        payload = json.loads(aes_decode_urlsafe(response.get_data(as_text=True)))
        self.assertEqual(payload["pid"], pid + 1)
        result = json.loads(payload["packet"])
        self.assertEqual(result["error_code"], 0)
        return result

    def complete_all(self):
        self.assertEqual(self.names[82215], "Req_ExpeditionCompleteAll")
        self.enum_packet(82215)

    def test_quarry_all_grades_collect_once_and_keep_cooldown(self):
        self.clear(20012)
        self.tasks()
        self.db.set_currency("guest-A",gold=0)
        original=(4000,8800,12800,18400,24000,29600,36000,43200,50400,57600,
                  65600,73600,81600,88800,96800,104800,113600,122400,131200,140800)
        for grade,amount in enumerate(original,1):
            cycle=1200+grade*600
            with self.db.packet():
                state = self.db.get_player("guest-A")["exped_state"]
                state["levels"]["2"]=grade
                state["last_collect"]["2"]=self.clock.return_value-cycle
            with self.subTest(grade=grade):
                before=self.profile(self.c)["character_gold"]
                result=self.send(self.c, 82205,index=MINE)
                self.assertEqual(result["get_gold"],amount*2)
                self.assertEqual(self.profile(self.c)["character_gold"],before+amount*2)
                self.assertEqual(self.tasks()[MINE]["remain_sec"],cycle)
                self.assert_rejected(self.c,82205,1007,index=MINE)

    def test_bulk_collect_follows_world_unlocks_and_survives_reload(self):
        self.db.set_currency("guest-A", gold=0, bone=0)
        visible = set()
        for stage, index in ((20000, ECHO), (20012, MINE), (20018, TEMPLE), (20039, CATACOMB), (20047, REFINERY)):
            self.clear(stage)
            visible.add(index)
            tasks = self.tasks()
            self.assertEqual(set(tasks), visible)
            self.assertEqual({i for i, t in tasks.items() if not t["remain_sec"]}, {index})
            self.complete_all()
            self.reload()
            tasks = self.tasks()
            self.assertEqual(set(tasks), visible)
            self.assertTrue(all(t["remain_sec"] == t["total_sec"] for t in tasks.values()))
            profile = self.profile(self.c)
            self.assertEqual(profile["character_gold"], 8000 if MINE in visible else 0)
            self.assertEqual(profile["character_bone"], 21 if CATACOMB in visible else 0)
            self.assertEqual(225 in self.buffs(), TEMPLE in visible)
            self.assertIn(101, self.buffs())
            self.assertEqual(sum(i["item_count"] for i in self.inventory(self.c).values()
                                 if i["item_index"] == 97200), 6 if REFINERY in visible else 0)
            self.assert_rejected(self.c, 82205, 1007, index=index)
            before = self.save.read_bytes()
            self.complete_all()
            self.assertEqual(self.save.read_bytes(), before)
        self.clock.return_value += 1800
        self.complete_all()
        self.assertEqual(self.profile(self.c)["character_gold"], 16000)
        self.assertEqual(self.profile(self.c)["character_bone"], 21)
        self.assertNotIn(225, self.buffs())
        self.assertEqual(self.tasks()[TEMPLE]["remain_sec"], 1800)

    def test_direct_collect_and_upgrade_follow_campaign_tiles(self):
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = self.xp[90]
            self.db.set_currency("guest-A", gem=5000, gold=1000000)
        for gate, index in ((20012, MINE), (20018, TEMPLE), (20039, CATACOMB), (20047, REFINERY)):
            self.clear(gate - 1)
            self.assertNotIn(index, self.tasks())
            for reference in (index, (index - TEMPLE) // 10 + 1):
                self.assert_rejected(self.c, 82205, 403, index=reference)
                for currency in (0, 1):
                    self.assert_rejected(self.c, 82209, 403, expedition_index=reference, pay_type=currency)
            self.reload()
            self.assertNotIn(index, self.tasks())
            self.clear(gate)
            self.assertEqual(self.send(self.c, 82205, index=index)["task"]["expedition_level"], 1)
            result = self.send(self.c, 82209, expedition_index=index, pay_type=0)
            self.assertEqual(result["task"]["expedition_level"], 2)
            self.reload()
            self.assertEqual(self.tasks()[index]["expedition_level"], 2)

    def test_bulk_collection_preserves_old_upgraded_and_used_tiles(self):
        self.tasks()
        with self.db.packet():
            state = self.db.get_player("guest-A")["exped_state"]
            state["levels"]["2"] = 2
            state["last_collect"]["3"] = self.clock.return_value - 3600
        self.reload()
        self.assertEqual(set(self.tasks()), {MINE, CATACOMB, ECHO})
        self.db.set_currency("guest-A", gold=0, bone=0)
        self.complete_all()
        self.assertEqual(self.profile(self.c)["character_gold"], 17600)
        self.assertEqual(self.profile(self.c)["character_bone"], 21)
        self.assertEqual(self.tasks()[MINE]["remain_sec"], 2400)
        self.assertFalse(set(self.tasks()) & {TEMPLE, REFINERY})

    def test_temple_callback_only_in_gap_between_blessing_and_recharge(self):
        self.assert_rejected(self.c, 82219, 851)
        self.clear(20018)
        self.assert_rejected(self.c, 82219, 851)
        before = self.profile(self.c)
        result = self.send(self.c, 82205, index=TEMPLE)
        self.assertEqual(result["get_buff"], dict(type=225, remain_sec=600))
        self.assertEqual(result["task"]["remain_sec"], 3600)
        self.clock.return_value += 599
        self.assertEqual(self.buffs(), {225: 1})
        self.assert_rejected(self.c, 82219, 851)
        self.clock.return_value += 1
        self.reload()
        self.assertEqual(self.buffs(), {})
        self.assert_rejected(self.c, 82205, 1007, index=TEMPLE)
        # Req_TempleBuffAD has no fields. Exercise the server callback
        # directly, without invoking an ad service or inventing a receipt.
        callback = self.send(self.c, 82219)
        self.assertEqual(callback["character_buff"], result["get_buff"])
        self.assertEqual(callback["task"]["remain_sec"], 3000)
        self.assert_rejected(self.c, 82219, 851)
        self.reload()
        self.assertEqual(self.buffs(), {225: 600})
        self.assertEqual(self.profile(self.c)["character_gem"], before["character_gem"])
        self.clock.return_value += 3000
        self.assertEqual(self.tasks()[TEMPLE]["remain_sec"], 0)
        self.assertEqual(self.buffs(), {})
        self.assert_rejected(self.c, 82219, 851)
        self.assertEqual(self.send(self.c, 82205, index=TEMPLE)["get_buff"], result["get_buff"])

    def test_all_temple_grades_follow_skill_duration_and_level_gate(self):
        self.clear(20018)
        self.db.set_currency("guest-A", gem=5000, gold=1000000)
        for grade in range(1, 12):
            row = self.facilities[TEMPLE, grade]
            if grade > 1:
                pay = grade % 2
                upgrade = dict(expedition_index=TEMPLE, pay_type=pay)
                self.assert_rejected(self.c, 82209, 310, **upgrade)
                with self.db.packet():
                    player = self.db.get_player("guest-A")
                    if grade == 11:
                        # The last tier needs level 100. The supplied player
                        # rows end at 90, so only an older save can expose it.
                        player["exped_state"]["levels"]["1"] = grade
                    else:
                        player["character_exp"] = self.xp[int(row["RequireLevel"])]
                if grade < 11:
                    before = self.profile(self.c)
                    result = self.send(self.c, 82209, **upgrade)
                    previous = self.facilities[TEMPLE, grade - 1]
                    currency = "gem" if pay else "gold"
                    self.assertEqual(result["remain_" + currency],
                                     before["character_" + currency] - int(previous["Upgrade" + currency.title()]))
            self.reload()
            result = self.send(self.c, 82205, index=TEMPLE)
            duration = self.durations[row["BuffType"]]
            self.assertEqual(result["task"]["expedition_level"], grade)
            self.assertEqual(result["get_buff"], dict(type=224 + grade, remain_sec=duration))
            self.clock.return_value += duration
            boost = self.send(self.c, 82219)
            self.assertEqual(boost["character_buff"], result["get_buff"])
            self.assertEqual(boost["task"]["remain_sec"], int(row["PlayTime"]) - duration)
            self.clock.return_value += boost["task"]["remain_sec"]
        self.assert_rejected(self.c, 82209, 1011, expedition_index=TEMPLE, pay_type=1)

    def test_refinery_delta_and_atomic_bulk_capacity_failure(self):
        self.clear(20047)
        stack = self.db.add_item("guest-A", 97200, 994)
        self.assert_rejected(self.c, 82205, 304, index=REFINERY)
        self.assert_rejected(self.c, 82215, 304)
        self.reload()
        self.assertTrue(all(not t["remain_sec"] for t in self.tasks().values()))
        self.assertEqual(self.buffs(), {})
        self.db.consume_inventory_slot("guest-A", stack["inven_sn"], 7)
        for count in (993, 999):
            result = self.send(self.c, 82205, index=REFINERY)
            item = result["get_item"]
            self.assertEqual(item["inven_sn"], stack["inven_sn"])
            self.assertEqual((item["item_count"], item["get_item_count"]), (count, 6))
            self.assert_rejected(self.c, 82205, 1007, index=REFINERY)
            self.clock.return_value += 43200
        self.reload()
        self.assertEqual(self.inventory(self.c)[stack["inven_sn"]]["item_count"], 999)

    def test_utc_season_rollover_refreshes_events_without_resetting_facilities(self):
        self.clock.return_value = MONDAY - 1
        self.clear(20047)
        self.complete_all()
        before = self.send(self.c, 82501)
        self.assertEqual(before["bloodmemory"]["remain_sec"], 1)
        self.assertEqual(self.send(self.c, 80551)["remain_season_end_sec"], 1)
        self.assertEqual(self.send(self.c, 83101)["remaind_sec"], 1)
        buffs = self.buffs()
        self.clock.return_value += 1
        self.reload()
        after = self.send(self.c, 82501)
        self.assertNotEqual(after["bloodmemory"]["bm_index"], before["bloodmemory"]["bm_index"])
        self.assertEqual(after["bloodmemory"]["remain_sec"], 28800)
        self.assertEqual(self.send(self.c, 80551)["remain_season_end_sec"], 7 * 86400)
        self.assertEqual(self.send(self.c, 83101)["remaind_sec"], 3 * 86400)
        self.assertEqual(self.buffs(), {k: v - 1 for k, v in buffs.items()})
        for task in after["expedition"]:
            self.assertEqual(task["remain_sec"], task["total_sec"] - 1)
        self.assert_rejected(self.c, 82205, 1007, index=MINE)

    def test_echo_price_resets_on_facility_clock_and_paid_time_is_retained(self):
        self.db.set_currency("guest-A", gem=2900)
        self.assert_rejected(self.c, 82217, 851)
        free = self.send(self.c, 82205, index=ECHO)["get_buff"]["remain_sec"]
        self.assertEqual(self.tasks()[ECHO]["total_sec"], 21600)
        self.clock.return_value += 21599
        for i, gems in enumerate((2700, 2200, 200), 1):
            buy = self.send(self.c, 82217)
            self.assertEqual(buy["remain_gem"], gems)
            self.assertEqual(buy["eco_expedition"], i)
            self.assertEqual(buy["character_buff"]["remain_sec"], 7200 * i)
        self.assert_rejected(self.c, 82217, 302)
        self.clock.return_value += 1
        self.reload()
        self.assertEqual(self.send(self.c, 82501)["eco_expedition"], 0)
        self.assert_rejected(self.c, 82217, 851)
        self.complete_all()
        self.assertEqual(self.buffs(), {101: 21599 + free})
        self.assertEqual(self.send(self.c, 82217)["remain_gem"], 0)

    def test_clock_and_session_refresh_never_collect_or_restart_a_task(self):
        self.clear(20047)
        self.complete_all()
        for elapsed in (0, 60, 299, 1800):
            self.clock.return_value = MONDAY + 120 + elapsed
            status = self.send(self.c, 10001, device_uid="guest-A", version_string="2.5.1", os_type_I0_A1=1)
            self.assertEqual(status["server_time"], self.clock.return_value)
            self.enum_packet(82902)
            event = self.enum_packet(82900)
            camp = self.send(self.c, 82507)
            for key in ("event_type", "event_status", "event_remind_sec"):
                self.assertEqual(event[key], camp[key])
            self.assertEqual(self.tasks()[MINE]["remain_sec"], 1800 - elapsed)
        self.assertEqual(self.send(self.c, 82205, index=MINE)["get_gold"], 8000)

    def test_restored_production_for_each_mine_catacomb_and_refinery_grade(self):
        self.clear(20047)
        self.tasks()
        checks = 0
        types = {MINE: "2", CATACOMB: "3", REFINERY: "4"}
        for (index, grade), row in self.facilities.items():
            if index not in types:
                continue
            # Use fresh independent production cycles for restored grades.
            self.clock.return_value += 43200
            with self.db.packet():
                state = self.db.get_player("guest-A")["exped_state"]
                state["levels"][types[index]] = grade
            self.reload()
            task = self.tasks()[index]
            self.assertEqual(task["expedition_level"], grade)
            self.assertEqual(task["remain_sec"], 0)
            result = self.send(self.c, 82205, index=index)
            amount = int(row["RewardAmount"])
            if index == REFINERY:
                self.assertEqual(result["get_item"]["item_index"], int(row["RewardIndex"]))
                self.assertEqual(result["get_item"]["get_item_count"], amount)
            else:
                self.assertEqual(result["get_" + row["RewardType"].lower()], amount)
            self.assertEqual(result["task"]["remain_sec"], int(row["PlayTime"]))
            self.clock.return_value += int(row["PlayTime"]) - 1
            self.assert_rejected(self.c, 82205, 1007, index=index)
            self.clock.return_value += 1
            self.assertEqual(self.tasks()[index]["remain_sec"], 0)
            checks += 1
        self.assertEqual(checks, 26 + 25 + 23)
