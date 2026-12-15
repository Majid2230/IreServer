"""Character-scoped development supplies through the local and encrypted routes."""
from copy import deepcopy
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class Journey(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.c = self.create()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1",
                                     IRE_TEST_UNLIMITED="0"))
        from expansion import journey
        self.rules = journey

    def player(self):
        return self.db.get_player("guest-A")

    def board(self, tap=0, profile="guest-A", character=10000, status=200, **extra):
        packet = dict(pid=91542,packet=dict(profile=profile,character=character,tap=tap,**extra))
        response = self.c.post("/patch/",json=packet)
        self.assertEqual(response.status_code,status)
        return response.get_data(as_text=True).split("|")

    def test_revision_negotiation_and_legacy_writes(self):
        before = self.save.read_bytes()
        legacy = self.board()
        self.assertEqual(len(legacy),5)
        self.assertEqual(self.board(revision=0),legacy+["0"])
        self.assertEqual(self.save.read_bytes(),before)
        on = self.board(1)
        self.assertEqual(len(on),5)
        self.assertEqual(self.board(revision=0),on+["1"])
        self.assertEqual(self.board(2,revision=0),["STALE"]+on[1:]+["1"])
        off = self.board(2)
        self.db._load()
        self.assertEqual(self.board(revision=1),off+["2"])
        self.assertEqual(self.board(1,revision=1),["STALE"]+off[1:]+["2"])

    def test_delayed_on_and_duplicate_sets_keep_reclaimed_balances(self):
        self.db.add_item("guest-A",97000,1)
        original = self.inventory(self.c)
        on = self.board(1,revision=0)
        self.assertEqual(on[1:],["1","Unlimited","","1","1"])
        self.assertEqual(self.board(1,revision=0),["STALE"]+on[1:])
        self.send(self.c,80803,index=125160)
        off = self.board(2,revision=1)
        self.assertEqual(off[1:],["0","$100.00 left today","","0","2"])
        self.db._load()
        self.c,_ = self.login("guest-A")
        cash = self.db.get_currency("guest-A")
        before = self.save.read_bytes()
        for tap, rev in ((2,1),(1,0),(1,100)):
            self.assertEqual(self.board(tap,revision=rev),["STALE"]+off[1:])
        self.assertEqual(self.save.read_bytes(),before)
        self.assertEqual(self.inventory(self.c),original)
        self.assertEqual(self.db.get_currency("guest-A"),cash)
        self.assertEqual(self.board(1,revision=2),on[:-1]+["3"])
        self.assertEqual(self.board(2,revision=3),off[:-1]+["4"])
        self.assertEqual(self.inventory(self.c),original)
        self.assertEqual(self.db.get_currency("guest-A"),cash)

    def test_revision_invalid_or_busy_does_not_consume_retry(self):
        before = self.save.read_bytes()
        for bad in (False,None,0.0,"0",-1,2**63):
            self.board(1,revision=bad,status=400)
        self.assertEqual(self.save.read_bytes(),before)
        self.send(self.c,80407,quest_index=20001,quest_level=1)
        before = self.save.read_bytes()
        self.assertEqual(self.board(1,revision=0),["BUSY"])
        self.assertEqual(self.board(1,revision=3)[0],"STALE")
        self.assertEqual(self.save.read_bytes(),before)
        self.send(self.c,80405)
        self.assertEqual(self.board(1,revision=0)[5],"1")

    def test_virtual_budget_and_currency_earned_during_testing(self):
        with patch.dict(os.environ,IRE_TEST_UNLIMITED="1"):
            self.assertEqual(self.board()[1:3],["0","Unlimited"])
            self.assertEqual(self.board(2)[2],"$100.00 left today")
        self.send(self.c,80803,index=125105)
        self.assertEqual(self.board()[2],"$98.01 left today")
        cash = self.db.get_currency("guest-A")
        self.assertEqual(self.board(1)[1:3],["1","Unlimited"])
        self.assertEqual(self.board(1)[1],"1")
        self.assertEqual(self.db.get_currency("guest-A"),self.rules.FLOORS)
        for _ in range(2):
            self.send(self.c,80803,index=125160)
        self.assertEqual(self.send(self.c,80235,inven_sn=1)["remain_gem"],
                         self.rules.FLOORS["gem"]+25000)
        self.db._load()
        self.assertEqual(self.board(2)[1:3],["0","$98.01 left today"])
        self.board(2)
        self.assertEqual(self.db.get_currency("guest-A"),dict(cash,gem=cash["gem"]+25000,mileage=cash["mileage"]+20000))
        self.assert_rejected(self.c,80803,901,index=125160)
        self.board(1)
        self.board(2)
        self.assertEqual(self.db.get_currency("guest-A"),dict(cash,gem=cash["gem"]+25000,mileage=cash["mileage"]+20000))

    def test_owned_serials_only_upgrade_and_earned_items(self):
        stone = self.db.add_item("guest-A",97000,1)
        amber = self.db.add_item("guest-A",97200,5)
        locked = self.db.add_item("guest-A",97100,2)
        self.send(self.c,80257,inven_sn=locked["inven_sn"],islock=True)
        prior = self.inventory(self.c)
        self.assertEqual(self.board(1)[4],"2")
        now = self.inventory(self.c)
        self.assertEqual(set(now),set(prior))
        self.assertEqual(now[locked["inven_sn"]]["item_count"],2)
        self.assertEqual(now[stone["inven_sn"]]["item_count"],999)
        result = self.send(self.c,80211,inven_sn=1,item_index=45000,level_point=0,ugr_stone=[stone])
        self.assertEqual(result["remain_stone"][0]["item_count"],999)
        self.assertEqual(result["remain_gold"],self.rules.FLOORS["gold"])
        self.assertEqual(result["upgrade_item"]["inven_sn"],1)
        self.assertEqual(result["upgrade_item"]["item_index"],45002)
        self.send(self.c,80201,item_index=97200,buy_count=4)
        new = self.db.add_item("guest-A",99000,4)
        packet = dict(compose_main=dict(new,item_count=1),compose_material=[],compose_sub=[dict(new,item_count=3)])
        gain = self.send(self.c,82325,**packet)["compose_result"]
        self.assertNotIn(new["inven_sn"],self.inventory(self.c))
        self.board(2)
        self.db._load()
        inv = self.inventory(self.c)
        self.assertEqual(set(inv),set(prior)|{gain["inven_sn"]})
        self.assertEqual(inv[1]["item_index"],45002)
        self.assertEqual(inv[stone["inven_sn"]]["item_count"],1)
        self.assertEqual(inv[amber["inven_sn"]]["item_count"],9)
        self.assertEqual(len(inv),len(self.player()["inventory"]))
        self.assertGreater(self.player()["next_inven_sn"],max(inv))

    def test_refill_reserves_fully_consumed_stack_at_capacity(self):
        self.db.set_currency("guest-A",gold=10000000)
        self.db.add_item("guest-A",99000,1000)
        self.db.add_item("guest-A",45000,51)
        self.board(1)
        before = self.inventory(self.c)
        self.assertEqual(len(before),self.player()["inven_index"])
        first, second = [i for i in before.values() if i["item_index"] == 99000]
        craft = dict(compose_main=dict(first,item_count=250),compose_material=[],
                     compose_sub=[dict(first,item_count=749),dict(second,item_count=1)])
        # The main stack vanishes while crafting, but replenishment puts
        # its serial back. Both inputs and the result need their own slot.
        self.assert_rejected(self.c,82325,324,**craft)
        self.db._load()
        self.assertEqual(self.inventory(self.c),before)
        spare = next(i for i in before.values() if i["item_index"] == 45000 and not i["item_state"])
        self.send(self.c,80213,items=[spare])
        result = self.send(self.c,82325,**craft)
        self.assertEqual(result["compose_main"]["item_count"],999)
        self.assertEqual(result["compose_result"]["item_count"],250)
        self.assertEqual(len(self.inventory(self.c)),len(before))
        self.board(2)
        self.db._load()
        restored = self.inventory(self.c)
        self.assertEqual(len(restored),len(before))
        self.assertEqual(restored[first["inven_sn"]]["item_count"],999)
        self.assertEqual(restored[second["inven_sn"]]["item_count"],1)
        self.assertEqual(restored[result["compose_result"]["inven_sn"]]["item_count"],250)
        # Once supplies are off, consuming an actual stack frees a slot.
        self.send(self.c,82325,**craft)
        self.assertEqual(len(self.inventory(self.c)),len(before)-2)

    def test_shards_move_without_duplication(self):
        shard = self.db.add_item("guest-A",99000,1)
        self.board(1)
        args = dict(inven_sn=1,item_index=45000,shard_item_index=99000)
        for pos in (1,2):
            self.send(self.c,80235,inven_sn=1)
            res = self.send(self.c,80223,shard_inven_sn=shard["inven_sn"],shard_slot_num=pos,**args)
            self.assertEqual(res["remain_gold"],self.rules.FLOORS["gold"])
            self.assertEqual(res["remain_shard"]["item_count"],999-pos)
        self.db._load()
        old = self.send(self.c,80225,shard_slot_num=2,**args)
        self.assertEqual(old["new_shard"]["inven_sn"],shard["inven_sn"])
        self.assertEqual(old["new_shard"]["item_count"],998)
        self.assertEqual(old["remain_gem"],self.rules.FLOORS["gem"])
        self.send(self.c,80223,shard_inven_sn=shard["inven_sn"],shard_slot_num=2,**args)
        self.board(2)
        slots = self.inventory(self.c)
        self.assertNotIn(shard["inven_sn"],slots)
        self.assertEqual([s["socket_index"] for s in slots[1]["items_socket"]],[99000,0])

    def test_stock_sales_preserve_gear_proceeds_and_stack_serials(self):
        stone = self.db.add_item("guest-A",97000,1)
        spare = self.db.add_item("guest-A",30000)
        initial = self.db.get_currency("guest-A")["gold"]
        self.board(1)
        r = self.send(self.c,80213,items=[dict(stone,item_count=999),spare])
        self.assertEqual(r["remain_gold"],self.rules.FLOORS["gold"]+50)
        self.assertEqual(r["remain_item"][0]["item_count"],999)
        self.assertEqual(r["remain_item"][0]["inven_sn"],stone["inven_sn"])
        self.board(2)
        self.assertNotIn(spare["inven_sn"],self.inventory(self.c))
        self.assertEqual(self.inventory(self.c)[stone["inven_sn"]]["item_count"],1)
        self.assertEqual(self.db.get_currency("guest-A")["gold"],initial+50)

    def test_new_device_uses_only_unambiguous_single_character(self):
        self.assertEqual(self.board(1,profile="reinstalled")[1],"1")
        self.board(2)
        with patch.dict(os.environ,IRE_SOLO="0"):
            self.create("guest-B","Oak")
        other = deepcopy(self.db.get_player("guest-B"))
        self.board(1,profile="reinstalled",status=400)
        self.board(1,profile="guest-B",status=400)
        self.board(1,character=10001,status=400)
        self.assertEqual(self.board()[1],"0")
        self.board(1)
        self.assertEqual(self.db.get_player("guest-B"),other)

    def test_no_switch_during_combat_and_first_clear_marks(self):
        with self.db.packet():
            self.player()["quests"]["cleared_map"].update({"20001:1":True,"20014:1":True})
        self.send(self.c,82704,boss_index=176000,boss_grade=1)
        self.assertEqual(self.board(1),["BUSY"])
        self.assert_rejected(self.c,82710,9999,add_reward_gold=101)
        self.assertNotIn("boss_marks",self.player())
        res = self.send(self.c,82710,recovery_use_count=0)
        self.assertTrue({96200,97200}.issubset(x["item_index"] for x in res["get_quest_Items"]))
        self.db._load()
        self.assertIn("176000:1:3",self.board()[3])
        self.assert_rejected(self.c,82710,9997,recovery_use_count=0)

    def test_fifth_clear_and_flaskless_each_paid_once(self):
        p = {"exp_cards":{"175300":3}}
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":1}),[96200])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[3160000,97202])
        self.assertEqual(self.rules.mastery(p,175300,{"recovery_use_count":0}),[])
        self.assertEqual(p["boss_marks"]["175300"],dict(wins=6,badges=7))

    def test_expired_combat_releases_switch_but_live_and_untimed_fights_do_not(self):
        self.send(self.c,80407,quest_index=20001,quest_level=1)
        self.assertEqual(self.board(1),["BUSY"])
        with self.db.packet():
            self.player()["battle"]["expires"] = 1
        self.assertEqual(self.board(1)[1],"1")
        self.assertIsNone(self.player()["quests"]["active"])
        self.assertNotIn("battle",self.player())
        self.assert_rejected(self.c,80403,9997)
        self.send(self.c,80407,quest_index=20000,quest_level=1)
        with self.db.packet():
            self.player()["battle"]["expires"] = 1
        self.assertEqual(self.board(2),["BUSY"])
        self.assertEqual(self.player()["battle"]["quest_index"],20000)
        self.send(self.c,80405)
        self.assertEqual(self.board(2)[1],"0")
