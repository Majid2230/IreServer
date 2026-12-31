"""Offline delivery, inventory and independent save regression checks."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from unittest.mock import patch

from test_server import EncryptedBMNet
from test_exp_plus import catalog


class Delivery74(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO="1", IRE_SOLO="1", IRE_ALTERNATE_CYCLE="0"))
        self.c = self.create()
        from expansion import field_parcel, campaign_repair
        self.field = field_parcel
        self.receipt = campaign_repair.receipt_path(self.db, "guest-A")
        self.proof = sha256(os.urandom(32)).hexdigest()
        verifier = sha256(b"ire/offline/verify/1/" + self.proof.encode("ascii")).hexdigest()
        self.enterContext(patch.object(field_parcel, "_VERIFIER", verifier))
        self.sn = self.db.get_player("guest-A")["character_sn"]
        self.expected = Counter({97761:3, 97762:1, 163076:2, 163176:2, 97203:10})

    def post(self, **change):
        fields = dict(profile="guest-A", character=self.sn, proof=self.proof)
        fields.update(change)
        response = self.server.app.test_client().post("/patch/", json=dict(pid=91548, packet=fields))
        self.assertEqual(response.status_code, 200)
        return response.get_data(as_text=True).strip()

    def inventory_counts(self, client=None):
        counts = Counter()
        for row in self.inventory(client or self.c).values():
            counts[row["item_index"]] += row["item_count"]
        return counts

    def test_bad_input_no_grants(self):
        before = self.save.read_bytes()
        for change in (dict(character=self.sn+1), dict(character=True), dict(proof="0"*64),
                       dict(proof=""), dict(proof=None), dict(proof=[]), dict(proof="é"*64),
                       dict(items={97203:999})):
            self.assertEqual(self.post(**change), "0")
        self.assertEqual(self.save.read_bytes(), before)
        self.assertEqual(self.post(), "1")

    def test_claim_appraise_reload_and_repeat(self):
        rows = catalog()
        before = self.inventory_counts()
        self.assertEqual(self.post(), "1")
        self.db._load()
        self.assertEqual(self.inventory_counts(), before + self.expected)
        self.assertTrue(json.loads(self.receipt.read_bytes())[self.field.STAMP])
        self.assertNotIn(self.proof.encode("ascii"), self.save.read_bytes())
        self.assertEqual(self.post(), "2")
        self.assertEqual(self.post(profile="replaced-install"), "2")
        for box in (97761,97762,163076,163176):
            got = set()
            for _ in range(self.expected[box]):
                item = next(i for i in self.inventory(self.c).values() if i["item_index"]==box)
                result = self.send(self.c,80239,item_index=box,inven_sn=item["inven_sn"])["get_item"]
                index = result["item_index"]
                self.assertEqual(rows[index]["Rarity"], "Hero" if box==97762 else "OtherWorldly")
                if box in self.field.CHESTS:
                    self.assertIn(index, self.field.CHESTS[box])
                    self.assertEqual(int(rows[index]["Grade"]),30)
                    self.assertNotIn(index, got)
                    got.add(index)
                self.db._load()
        self.assertEqual(self.db.get_player("guest-A")[self.field.STAMP], {})
        self.assertEqual(self.post(), "2")
        self.assertEqual(self.inventory_counts()[97203], before[97203] + 10)

    def test_inventory_capacity_retry(self):
        with self.db.packet():
            p = self.db.get_player("guest-A")
            self.db.add_item("guest-A",97203,995)
            self.db.add_item("guest-A",97761,1)
            p["inventory"][-1]["is_lock"] = True
            while len(p["inventory"]) < p["inven_index"] - 4:
                last = self.db.add_item("guest-A",35015,1)
        before = self.inventory_counts()
        original = self.save.read_bytes()
        self.assertEqual(self.post(), "3")
        self.assertEqual(original,self.save.read_bytes())
        with self.db.packet():
            self.db.consume_inventory_slot("guest-A",last["inven_sn"],1)
        before[35015] -= 1
        self.assertEqual(self.post(), "1")
        self.assertEqual(self.inventory_counts(),before+self.expected)

    def test_multiple_sends_and_stale_save(self):
        original = self.save.read_bytes()
        before = self.inventory_counts()
        with ThreadPoolExecutor(max_workers=6) as pool:
            self.assertEqual(Counter(pool.map(lambda _:self.post(),range(12))), {"1":1,"2":11})
        self.assertEqual(self.inventory_counts(),before+self.expected)
        self.save.write_bytes(original)
        self.db._load()
        self.assertEqual(self.post(), "2")
        self.login("replacement-android")
        self.assertEqual(self.post(), "2")
        self.assertEqual(self.inventory_counts(),before)

    def test_failed_commit_can_retry(self):
        from player_db import _AtomicFile
        original = self.save.read_bytes()
        receipt = self.receipt.read_bytes() if self.receipt.exists() else None
        with patch.object(_AtomicFile,"write",side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                with self.db.packet():
                    p = self.db.get_player("guest-A")
                    packet = dict(profile="guest-A",character=self.sn,proof=self.proof)
                    self.assertEqual(self.field.deliver(self.db,"guest-A",p,packet),"1")
        self.assertEqual(original,self.save.read_bytes())
        self.assertEqual(receipt,self.receipt.read_bytes() if self.receipt.exists() else None)
        self.assertEqual(self.post(), "1")

    def test_independent_profiles_and_alias(self):
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.create("guest-B","Robin")
        b,_ = self.login("guest-B")
        with self.db.packet():
            self.db.data["paired_devices"] = {"paired-A":"guest-A"}
        sn = self.db.get_player("guest-B")["character_sn"]
        first,second = self.inventory_counts(),self.inventory_counts(b)
        self.assertEqual(self.post(profile="paired-A"), "1")
        self.assertEqual(self.post(), "2")
        self.assertEqual(self.inventory_counts(b),second)
        self.assertEqual(self.post(profile="guest-B",character=sn), "1")
        self.assertEqual(self.inventory_counts(),first+self.expected)
        self.assertEqual(self.inventory_counts(b),second+self.expected)

    def rift_proof(self):
        token=sha256(os.urandom(32)).hexdigest()
        verifier=sha256(b"ire/offline/verify/1/"+token.encode("ascii")).hexdigest()
        self.enterContext(patch.object(self.field,"_RIFT_VERIFIER",verifier))
        return token

    def test_94_combined_rift_claim_exactly_once_and_appraise(self):
        from Shop_Handler import budget
        from expansion import campaign_repair
        proof=self.rift_proof()
        self.assertEqual(self.post(proof=proof,character=self.sn+1),"0")
        self.assertEqual(self.post(proof=proof,amount=600),"0")
        before=self.save.read_bytes()
        def wallet():
            return budget.balance(self.db.get_player("guest-A"))["remaining_cents"]
        items,funds=self.inventory_counts(),wallet()
        currency=self.db.get_player("guest-A")["currency"].copy()
        expected=dict(currency,gem=currency["gem"]+5000)
        suffix=f"|{expected['gem']}|{expected['gold']}"
        with ThreadPoolExecutor(max_workers=4) as workers:
            replies=list(workers.map(lambda _: self.post(proof=proof),range(6)))
        self.assertCountEqual(replies,["10|1"+suffix]+["10|0"+suffix]*5)
        self.db._load()
        self.assertEqual(self.db.get_player("guest-A")["currency"],expected)
        self.assertEqual(wallet(),funds+60000)
        self.assertEqual(self.inventory_counts()-items,{163076:2,163176:2})
        self.assertTrue(campaign_repair.received(self.db,"guest-A",self.field.RIFT_STAMP))
        self.assertNotIn(proof.encode("ascii"),self.save.read_bytes())
        for box in (163076,163176)*2:
            row=next(i for i in self.inventory(self.c).values() if i["item_index"]==box)
            actual=self.send(self.c,80239,item_index=box,inven_sn=row["inven_sn"])["get_item"]
            self.assertIn(actual["item_index"],self.field.CHESTS[box])
        self.assertNotIn(self.field.STAMP,self.db.get_player("guest-A"))
        self.assertEqual(self.post(),"1")
        self.save.write_bytes(before)
        self.db._load()
        self.login("reinstalled")
        self.assertTrue(self.post(proof=proof).startswith("10|0|"))
        self.assertEqual(wallet(),funds)
        self.assertEqual(self.inventory_counts(),items)

    def test_94_combined_rift_full_bag_overflow_and_interrupted_save(self):
        from player_db import _AtomicFile
        proof=self.rift_proof()
        with self.db.packet():
            p=self.db.get_player("guest-A")
            p["inven_index"]=60
            while len(p["inventory"])<60:
                self.db.add_item("guest-A",30005,1)
        self.assertEqual(self.post(proof=proof),"3")
        with self.db.packet():
            p=self.db.get_player("guest-A")
            p["inven_index"]=100
            p["currency"]["gem"]=2147483647-4999
        self.assertEqual(self.post(proof=proof),"9")
        self.db.set_currency("guest-A",gem=101)
        before=self.save.read_bytes()
        with patch.object(_AtomicFile,"write",side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                with self.db.packet():
                    req=dict(profile="guest-A",character=self.sn,proof=proof)
                    self.assertTrue(self.field.deliver(self.db,"guest-A",self.db.get_player("guest-A"),req).startswith("10|1|"))
        self.assertEqual(self.save.read_bytes(),before)
        self.assertTrue(self.post(proof=proof).startswith("10|1|5101|"))

    def relic_proof(self):
        token = sha256(os.urandom(32)).hexdigest()
        check = sha256(b"ire/offline/verify/1/" + token.encode("ascii")).hexdigest()
        self.enterContext(patch.object(self.field, "_RELIC_VERIFIER", check))
        return token

    def test_relic_delivery_once_and_open_every_box(self):
        from Shop_Handler import budget
        from expansion import campaign_repair
        from test_edition73 import Pick
        proof = self.relic_proof()
        self.assertEqual(self.post(proof=proof, character=self.sn+1), "0")
        self.assertEqual(self.post(proof=proof, amount=10), "0")
        def wallet():
            funds = budget.balance(self.db.get_player("guest-A"))
            return funds["remaining_cents"], funds["next_credit"]
        funds, due = wallet()
        items = self.inventory_counts()
        before = self.save.read_bytes()
        with ThreadPoolExecutor(max_workers=4) as workers:
            replies = list(workers.map(lambda _: self.post(proof=proof), range(8)))
        self.assertCountEqual(replies, ["11|$1,000.00|" + budget.dollars(funds+100000)] + ["2"]*7)
        self.db._load()
        self.assertEqual(wallet(), (funds+100000, due))
        self.assertEqual(self.inventory_counts(), items + Counter({97765:2, 163325:10}))
        self.assertTrue(campaign_repair.received(self.db, "guest-A", self.field.RELIC_STAMP))
        self.assertNotIn(proof.encode("ascii"), self.save.read_bytes())
        def request(box):
            row = next(r for r in self.inventory(self.c).values() if r["item_index"] == box)
            return dict(item_index=box, inven_sn=row["inven_sn"])
        self.assert_rejected(self.c, 80239, 10406, **request(97765))
        self.assertEqual(self.inventory_counts()[97765], items[97765]+2)
        with self.db.packet():
            self.db.get_player("guest-A")["exp_depths"] = {"6":1}
        rows = catalog()
        for roll, tier in ((0, "Mythical"), (900, "Chaos")):
            req = request(97765)
            with patch("WorldUtilities.item_handler._RNG", Pick(roll, 0)):
                got = self.send(self.c, 80239, **req)["get_item"]
            self.assertEqual(rows[got["item_index"]]["Rarity"], tier)
        for _ in range(10):
            got = self.send(self.c, 80239, **request(163325))["get_item"]
            row = rows[got["item_index"]]
            self.assertEqual((row["Category"], row["Grade"]), ("Shard", "30"))
        self.assertEqual(self.inventory_counts()[97765], items[97765])
        self.assertEqual(self.inventory_counts()[163325], items[163325])
        self.assertEqual(self.post(proof=proof), "2")
        self.assertEqual(self.post(), "1")
        self.save.write_bytes(before)
        self.db._load()
        self.login("reinstalled")
        self.assertEqual(self.post(proof=proof), "2")
        self.assertEqual(wallet(), (funds, due))
        self.assertEqual(self.inventory_counts(), items)

    def test_relic_delivery_atomic_full_bag_and_write_failure(self):
        from player_db import _AtomicFile
        from Shop_Handler import budget
        proof = self.relic_proof()
        with self.db.packet():
            p = self.db.get_player("guest-A")
            p["inven_index"] = 60
            while len(p["inventory"]) < 59:
                self.db.add_item("guest-A", 30005, 1)
        funds = budget.balance(p)["remaining_cents"]
        items = self.inventory_counts()
        self.assertEqual(self.post(proof=proof), "3")
        self.assertEqual(self.inventory_counts(), items)
        self.assertEqual(budget.balance(self.db.get_player("guest-A"))["remaining_cents"], funds)
        with self.db.packet():
            self.db.get_player("guest-A")["inven_index"] = 100
        before = self.save.read_bytes()
        with patch.object(_AtomicFile, "write", side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                with self.db.packet():
                    req = dict(profile="guest-A", character=self.sn, proof=proof)
                    reply = self.field.deliver(self.db, "guest-A", self.db.get_player("guest-A"), req)
                    self.assertTrue(reply.startswith("11|"))
        self.assertEqual(self.save.read_bytes(), before)
        self.assertNotIn(self.field.RELIC_STAMP, json.loads(self.receipt.read_text()))
        self.assertTrue(self.post(proof=proof).startswith("11|$1,000.00|"))
        self.assertEqual(self.inventory_counts(), items + Counter({97765:2, 163325:10}))
        self.assertEqual(budget.balance(self.db.get_player("guest-A"))["remaining_cents"], funds+100000)
