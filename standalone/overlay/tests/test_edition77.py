"""Fixed shop credit using the offline chat delivery channel."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
import os
from unittest.mock import patch

from test_server import EncryptedBMNet


class ShopCredit77(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO="1", IRE_SOLO="1"))
        self.clock = self.enterContext(patch("expansion.shop_clock.elapsed",return_value=2000000))
        self.c = self.create()
        from expansion import campaign_repair, field_parcel
        self.field = field_parcel
        self.receipt = campaign_repair.receipt_path(self.db, "guest-A")
        self.proof, self.items = (sha256(os.urandom(32)).hexdigest() for _ in range(2))
        for attr, proof in [("_CREDIT_VERIFIER", self.proof), ("_VERIFIER", self.items)]:
            check = sha256(b"ire/offline/verify/1/" + proof.encode("ascii")).hexdigest()
            self.enterContext(patch.object(field_parcel, attr, check))
        self.sn = self.player()["character_sn"]

    def player(self):
        return self.db.get_player("guest-A")

    def submit(self, **change):
        payload = dict(profile="guest-A", character=self.sn, proof=self.proof)
        payload.update(change)
        r = self.server.app.test_client().post("/patch/", json=dict(pid=91548, packet=payload))
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True).strip()

    def wallet(self):
        from Shop_Handler.budget import balance
        return balance(self.player())

    def test_empty_wallet_full_bag_purchase_and_next_day(self):
        with self.db.packet():
            p = self.player()
            p["virtual_shop"] = {"balance_cents":0, "next_credit":self.clock.return_value+9}
            while len(p["inventory"]) < p["inven_index"]:
                self.db.add_item("guest-A",35015,1)
            self.assertEqual(len(p["inventory"]),p["inven_index"])
        before = deepcopy(self.player())
        self.assertEqual(self.submit(), "4|$500.00|$500.00")
        self.db._load()
        self.assertEqual(self.wallet()["remaining_cents"], 50_000)
        self.assertEqual(self.wallet()["seconds_left"], 9)
        for key in ("currency","inventory","quests","character_exp"):
            self.assertEqual(self.player()[key],before[key])
        self.assertNotIn(self.proof.encode(), self.save.read_bytes())
        self.assertEqual(self.submit(proof=self.items), "3")
        self.send(self.c,80803,index=125160)
        self.assertGreater(self.player()["currency"]["gem"],before["currency"]["gem"])
        self.assertEqual(self.wallet()["remaining_cents"], 40_001)
        self.clock.return_value += 9
        self.db._load()
        self.login("replacement-android")
        self.assertEqual(self.submit(profile="replacement-android"), "2")
        self.assertEqual(self.wallet()["remaining_cents"], 44_001)
        self.assertEqual(self.wallet()["seconds_left"], 86400)

    def test_overdue_funds_first_claim_then_inventory(self):
        self.clock.return_value += 3*86400 + 312
        due = self.wallet()["next_credit"]
        self.assertEqual(self.submit(), "4|$500.00|$660.00")
        self.assertEqual(self.submit(proof=self.items), "1")
        self.db._load()
        self.assertEqual(self.submit(), "2")
        self.assertEqual(self.submit(proof=self.items), "2")
        self.assertEqual(self.wallet()["remaining_cents"], 66000)
        self.assertEqual(self.wallet()["next_credit"],due)
        status=self.c.post("/patch/",json=dict(pid=91542,packet=dict(
            character=self.sn,profile="guest-A",tap=0))).get_data(as_text=True)
        self.assertIn("$660.00 banked / +$40",status)

    def test_other_coupon_first_and_concurrent_claims(self):
        self.assertEqual(self.submit(proof=self.items),"1")
        items = deepcopy(self.player()["inventory"])
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = Counter(pool.map(lambda _: self.submit(),range(12)))
        self.assertEqual(results, {"4|$500.00|$540.00":1,"2":11})
        self.db._load()
        self.assertEqual(self.player()["inventory"], items)
        self.assertEqual(self.submit(proof=self.items), "2")
        self.assertEqual(self.wallet()["remaining_cents"],54000)

    def test_independent_owners_replacement_and_restore(self):
        with patch.dict(os.environ, IRE_SOLO="0"):
            self.create("guest-B","Robin")
        with self.db.packet():
            self.db.data["paired_devices"] = {"paired-A":"guest-A"}
        sn = self.db.get_player("guest-B")["character_sn"]
        initial = self.save.read_bytes()
        self.assertEqual(self.submit(profile="paired-A"),"4|$500.00|$540.00")
        self.assertEqual(self.submit(),"2")
        self.assertEqual(self.db.get_player("guest-B")["virtual_shop"]["balance_cents"],4000)
        self.assertEqual(self.submit(profile="guest-B",character=sn),"4|$500.00|$540.00")
        self.save.write_bytes(initial)
        self.db._load()
        self.assertEqual(self.submit(proof=self.items),"1")
        self.assertEqual(self.submit(),"2")
        self.login("guest-A")
        self.assertEqual(self.submit(),"2")
        self.assertEqual(self.wallet()["remaining_cents"],4000)
        receipt = json.loads(self.receipt.read_bytes())
        self.assertTrue(receipt[self.field.CREDIT_STAMP] and receipt[self.field.STAMP])

    def test_reject_changed_payload_and_retry_failed_save(self):
        from player_db import _AtomicFile
        old = self.save.read_bytes()
        aux = self.receipt.read_bytes()
        for x in (dict(character=self.sn+1),dict(amount=123),dict(proof="0"*64),dict(proof=False)):
            self.assertEqual(self.submit(**x),"0")
        with patch.object(_AtomicFile,"write",side_effect=OSError("save failed")):
            with self.assertRaises(OSError):
                with self.db.packet():
                    fields=dict(profile="guest-A",character=self.sn,proof=self.proof)
                    self.assertEqual(self.field.deliver(self.db,"guest-A",self.player(),fields),"4|$500.00|$540.00")
        self.assertEqual(self.save.read_bytes(),old)
        self.assertEqual(self.receipt.read_bytes(),aux)
        self.assertEqual(self.submit(), "4|$500.00|$540.00")
