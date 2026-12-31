"""Check actual Android rows, inventory packets, and pre-update Memory stacks."""
from collections import Counter
from copy import deepcopy

from test_exp_plus import catalog, unity_rows
from test_server import EncryptedBMNet


class Relics104(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.rows = catalog()

    def setUp(self):
        super().setUp()
        self.c = self.create()
        self.db.set_currency("guest-A", gold=1_000_000)

    def give(self, index, amount=1):
        return self.db.add_item("guest-A", index, amount)

    def player(self):
        return self.db.get_player("guest-A")

    def stack(self, index, amount, **extra):
        # Deliberately make a new serial, as if resuming an old split stack.
        with self.db.packet():
            p = self.player()
            slot = dict(inven_sn=p["next_inven_sn"], item_index=index, item_count=amount,
                        item_state=0, is_lock=False)
            p["next_inven_sn"] += 1
            slot.update(extra)
            p["inventory"].append(slot)
        return dict(slot)

    def payment(self, stack, times=1):
        return dict(compose_main=dict(stack,item_count=times), compose_sub=[],
                    compose_material=[dict(stack,item_count=99)])

    def totals(self):
        inv = Counter()
        for item in self.inventory(self.c).values():
            inv[item["item_index"]] += item["item_count"]
        return inv

    def test_lower_rank_unity_server_and_real_salvage(self):
        from WorldUtilities.item_handler import _disassemble_entry
        examples = {}
        for entry in unity_rows("defaultdata.10birds","Item"):
            i = entry["Index"]
            row = self.rows[i]
            tier, cat, grade = row["Rarity"], row["Category"], entry["Grade"]
            if (not 1 <= grade <= 15 or tier not in ("Hero","OtherWorldly") or
                    cat not in ("Weapon","Armor") or row["Group"].startswith("MemoryOf")):
                continue
            expected = ((96200, (1,1,1,2,2,4,6,6,6,8,8,8,10,10,10)[grade-1])
                        if tier == "OtherWorldly" else
                        ((96200,1),(97751,3),(97751,5))[(grade-1)//5])
            seen = _disassemble_entry(i)
            self.assertEqual((entry["Disassemble"], entry["DisassembleRewardIndex"],
                              entry["DisassembleRewardAmount"]), (1, *expected), i)
            self.assertEqual((seen["allowed"], seen["reward_idx"], seen["reward_amount"]),
                             (1,*expected), i)
            examples.setdefault((tier,cat,grade),(i,expected))
        self.assertEqual(len(examples), 2*2*15)
        for i, expected in examples.values():
            with self.subTest(item=i):
                result = self.send(self.c,82321,items=[self.give(i)])
                self.assertEqual([(r["item_index"],r["get_item_count"]) for r in result["items_get"]],
                                 [expected])

    def test_ten_legendary_a_to_v_and_open(self):
        with self.db.packet():
            self.player()["exp_depths"] = {"5":1}
        batch = [self.give(930015) for _ in range(10)]
        rewards = self.send(self.c,82321,items=batch)["items_get"]
        self.assertEqual([(s["item_index"],s["get_item_count"]) for s in rewards], [(97754,100)])
        box = self.send(self.c,82325,**self.payment(rewards[0]))["compose_result"]
        self.assertEqual((box["item_index"],box["item_count"]), (97764,1))
        self.db._load()
        self.send(self.c,80239,inven_sn=box["inven_sn"],item_index=97764)
        self.assertEqual((self.totals()[97754],self.totals()[97764]), (0,0))

    def test_old_text_ids_counts_serials_and_victory_survive_restart(self):
        with self.db.packet():
            self.player()["exp_cards"] = {"175400":1}
        a = self.stack("97754","60",item_state="0",is_lock="false")
        b = self.stack(97754,40)
        with self.db.packet():
            self.player()["inventory"][-2]["inven_sn"] = str(a["inven_sn"])
        self.db._load()
        self.c,_ = self.login("guest-A")
        self.c,_ = self.login("guest-A")
        inv = self.inventory(self.c)
        self.assertEqual([inv[x["inven_sn"]]["item_count"] for x in (a,b)], [60,40])
        req = self.payment(inv[b["inven_sn"]])
        res = self.send(self.c,82325,**req)
        self.assertEqual(res["remain_gold"], 999000)
        self.assertEqual({i["inven_sn"]:i["item_count"] for i in res["compose_material"]},
                         {a["inven_sn"]:0,b["inven_sn"]:0})
        self.db._load()
        self.assertEqual((self.totals()[97754],self.totals()[97764]), (0,1))
        self.assert_rejected(self.c,82325,306,**req)

    def test_all_seven_recipes_split_first_serial_one_and_multicraft(self):
        with self.db.packet():
            self.player()["boss_marks"] = {"175400":{"wins":1},"175500":{"wins":2}}
        for i in range(97750,97757):
            with self.subTest(memory=i):
                a = self.stack(i,1)
                b = self.stack(i,99)
                c = self.stack(i,180)
                before = self.db.get_currency("guest-A")["gold"]
                made = self.send(self.c,82325,**self.payment(a,2))
                self.assertEqual(made["remain_gold"], before - (i-97749)*400)
                self.assertEqual((made["compose_result"]["item_index"],made["compose_result"]["item_count"]),
                                 (i+10,2))
                self.assertEqual(made["compose_main"]["item_count"],0)
                self.assertEqual({r["inven_sn"]:r["item_count"] for r in made["compose_material"]},
                                 {a["inven_sn"]:0,b["inven_sn"]:0,c["inven_sn"]:80})
                self.db._load()
                self.assertEqual((self.totals()[i],self.totals()[i+10]), (80,2))

    def test_locked_equipped_or_pending_and_wrong_tier_never_spent(self):
        with self.db.packet():
            self.player()["exp_depths"] = {"5":1}
        a = self.stack(97754,99)
        locked = self.stack(97754,2,is_lock=True)
        pending = self.stack(97754,2,forge_offer={"pending":1})
        self.stack(97754,2,item_state=1)
        other = self.stack(97753,200)
        req = self.payment(a)
        self.assert_rejected(self.c,82325,839,**req)
        self.assert_rejected(self.c,82325,306,**self.payment(locked))
        self.assert_rejected(self.c,82325,306,**self.payment(pending))
        b = self.stack(97754,1)
        for bad in (other, locked, b, dict(a,inven_sn=0), dict(a,item_index=97753)):
            self.assert_rejected(self.c,82325,306,**dict(req,compose_material=[dict(bad,item_count=99)]))
        self.assert_rejected(self.c,82325,306,**dict(req,compose_material=req["compose_material"]*2))
        self.assert_rejected(self.c,82325,836,**dict(req,compose_sub=[b]))
        self.assert_rejected(self.c,82325,839,**self.payment(a,2))
        self.db.set_currency("guest-A",gold=999)
        self.assert_rejected(self.c,82325,303,**req)
        self.db.set_currency("guest-A",gold=1000)
        self.send(self.c,82325,**req)
        self.assertEqual(self.totals()[97754],6)
        self.assertEqual(self.totals()[97753],200)

    def test_exact_depth_only_and_no_fake_clear(self):
        a = self.give(97754,100)
        b = self.give(97755,100)
        with self.db.packet():
            self.player().update(exp_cards={"175300":5,"175400":0},
                                 boss_marks={"175500":{"wins":0,"badges":7}})
        self.assert_rejected(self.c,82325,10405,**self.payment(a))
        self.assert_rejected(self.c,82325,10406,**self.payment(b))
        with self.db.packet():
            self.player()["exp_depths"]={"6":"1"}
        self.assert_rejected(self.c,82325,10405,**self.payment(a))
        self.send(self.c,82325,**self.payment(b))

    def test_no_room_then_freed_slot_and_stack_rollover(self):
        with self.db.packet():
            self.player()["exp_depths"]={"5":1}
        a = self.give(97754,999)
        b = self.stack(97754,1)
        with self.db.packet():
            p=self.player()
            while len(p["inventory"]) < p["inven_index"]:
                self.give(35015)
        self.assert_rejected(self.c,82325,324,**self.payment(a))
        self.assert_rejected(self.c,82325,839,**self.payment(b,10))
        self.send(self.c,82325,**self.payment(b,9))
        self.assertEqual(self.totals()[97754],100)
        self.send(self.c,82325,**self.payment(a))
        self.assertEqual((self.totals()[97754],self.totals()[97764]),(0,10))
