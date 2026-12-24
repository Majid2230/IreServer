"""Edition 82 automatic gift, offline delivery and save upgrades."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from hashlib import sha256
import json
import os
from unittest.mock import patch

from replay import ROOT
from test_server import EncryptedBMNet


class Update82(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_EDITION_SOLO="1", IRE_SOLO="1",
                                     IRE_ALTERNATE_CYCLE="0"))
        from expansion import campaign_repair, field_parcel
        self.receipt = campaign_repair.receipt_path(self.db, "guest-A")
        self.marker = campaign_repair.UPDATE_GIFT
        self.parcel = field_parcel
        self.c = self.create()

    def counts(self):
        result = Counter()
        for row in self.inventory(self.c).values():
            result[row["item_index"]] += row["item_count"]
        return result

    def funds(self):
        p = self.profile(self.c)
        return p["character_gold"], p["character_gem"]

    def legacy(self):
        # Restore the previous release's claim state and a partially filled stack.
        with self.db.packet():
            p = self.db.get_player("guest-A")
            del p[self.marker]
            self.db.set_currency("guest-A", gold=12345, gem=789)
            self.db.consume_item("guest-A", 97751, 30)
            self.db.add_item("guest-A", 97751, 17)
            p["quests"]["cleared_map"] = {"20063:6": True}
        receipt = json.loads(self.receipt.read_text())
        del receipt[self.marker]
        self.receipt.write_text(json.dumps(receipt))
        return self.save.read_bytes()

    def test_create_and_duplicate_character_request(self):
        before, funds = self.counts(), self.funds()
        self.assertEqual(before[97751], 30)
        self.assertFalse(any(before[i] for i in (97203, 97752, 97761, 97762, 3100208, 97602)))
        self.assertTrue(json.loads(self.receipt.read_text())[self.marker])
        self.send(self.c, 80101, character_name="Raven", weapon_item_type=3, device_type=2)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual((self.counts(), self.funds()), (before, funds))

    def test_upgrade_duplicate_logins_and_restored_save(self):
        old = self.legacy()
        before = self.counts()
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(self.db.mark_login, ["guest-A"]*8))
        self.db._load()
        self.c, _ = self.login("replacement-android")
        self.assertEqual(self.counts(), before + Counter({97751:30}))
        self.assertEqual(self.funds(), (1012345, 2789))
        self.assertTrue(self.db.get_player("guest-A")["quests"]["cleared_map"]["20063:6"])
        self.assertTrue(json.loads(self.receipt.read_text())[self.marker])
        self.save.write_bytes(old)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.funds(), (12345, 789))

    def test_failure_rolls_back_then_retries(self):
        from player_db import _AtomicFile
        old = self.legacy()
        receipt = self.receipt.read_bytes()
        with patch.object(_AtomicFile, "write", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                self.db.mark_login("guest-A")
        self.assertEqual(self.save.read_bytes(), old)
        self.assertEqual(self.receipt.read_bytes(), receipt)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(self.counts()[97751], 47)
        self.assertEqual(self.funds(), (1012345, 2789))
        self.receipt.unlink()
        self.db.mark_login("guest-A")
        self.assertEqual(self.counts()[97751], 47)
        self.assertTrue(json.loads(self.receipt.read_text())[self.marker])

    def test_full_inventory_holds_memory_without_repaying_currency(self):
        self.legacy()
        with self.db.packet():
            p = self.db.get_player("guest-A")
            self.db.consume_item("guest-A", 97751, 17)
            while len(p["inventory"]) < p["inven_index"]:
                self.db.add_item("guest-A", 35015)
        for i in range(4):
            self.db._load()
            self.c, _ = self.login("guest-A")
            self.assertEqual(self.funds(), (1012345, 2789))
            self.assertEqual(self.counts()[97751], 0 if i < 2 else 30)
            if i == 1:
                with self.db.packet():
                    for _ in range(2):
                        self.assertIsNotNone(self.db.consume_item("guest-A", 35015, 1))

    def test_two_account_receipts_do_not_mix(self):
        from expansion.campaign_repair import receipt_path
        self.legacy()
        with self.db.packet():
            clone = deepcopy(self.db.get_player("guest-A"))
            clone.update(udid="guest-B", character_sn=10001)
            self.db.data["players"]["guest-B"] = clone
        for owner in ("guest-B", "guest-A", "guest-B", "guest-A"):
            self.db.mark_login(owner)
            self.assertEqual(self.db.get_player(owner)["currency"]["gem"], 2789)
            self.assertTrue(json.loads(receipt_path(self.db, owner).read_text())[self.marker])

    def test_gem_delivery_replay_and_alias(self):
        from expansion import campaign_repair
        proof = sha256(os.urandom(32)).hexdigest()
        verifier = sha256(b"ire/offline/verify/1/" + proof.encode("ascii")).hexdigest()
        self.enterContext(patch.object(self.parcel, "_GEM_VERIFIER", verifier))
        before, (gold, gems) = self.counts(), self.funds()
        sn = self.db.get_player("guest-A")["character_sn"]
        packet = dict(profile="guest-A", character=sn, proof=proof)

        def submit(**changes):
            r = self.server.app.test_client().post("/patch/", json=dict(pid=91548, packet=dict(packet, **changes)))
            self.assertEqual(r.status_code, 200)
            return r.get_data(as_text=True).strip()

        self.assertEqual(submit(gem=8000), "0")
        self.assertEqual(submit(character=sn+1), "0")
        self.assertEqual(submit(proof="0"*64), "0")
        old = self.save.read_bytes()
        ok, used = "6|8000|" + str(gems+8000), "6|0|" + str(gems+8000)
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda _: submit(), range(5)))
        self.assertCountEqual(results, [ok] + [used]*4)
        self.db._load()
        self.c, _ = self.login("replacement-android")
        self.assertEqual(submit(profile="replacement-android"), used)
        self.assertEqual(self.counts(), before)
        self.assertEqual(self.funds(), (gold, gems+8000))
        receipt = json.loads(self.receipt.read_text())
        for k in (campaign_repair.UPDATE_GIFT, self.parcel.GEM_STAMP):
            self.assertTrue(receipt[k])
        self.assertNotIn(proof.encode(), self.save.read_bytes())
        self.save.write_bytes(old)
        self.db._load()
        self.c, _ = self.login("guest-A")
        self.assertEqual(submit(), "6|0|" + str(gems))
        self.assertEqual(self.funds(), (gold, gems))
