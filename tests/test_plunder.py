"""Exercise expedition raid accounting with test-only scene identifiers."""
from unittest.mock import patch
from test_server import EncryptedBMNet


class Raids(EncryptedBMNet):
    index = 185010

    def start(self):
        first = self.create()
        second = self.create("guest-B", "Dawn")
        self.db.adjust_currency("guest-A", bone=10)
        self.send(first, 82623, plunder_message=4)
        self.assertEqual(self.send(first, 82601)["plunder_massage"], 4)
        return first, second

    def test_no_fee_without_valid_scene(self):
        first, second = self.start()
        with patch("QuestsHandlers.plunder.scene", return_value=None):
            self.assert_rejected(first, 82603, 1001, expedition_index=self.index)
        self.assertFalse(self.send(first, 82501)["Mine"])

    def test_shield_purchase_extension_and_price(self):
        c = self.create()
        self.db.adjust_currency("guest-A", gem=100)
        before = self.profile(c)["character_gem"]
        with patch("QuestsHandlers.plunder.time", return_value=1800000000), \
                patch("QuestsHandlers.otherquests_handler._now", return_value=1800000000):
            for offset in [1, 2]:
                r = self.send(c, 82621, expedition_index=self.index, item_index=96020)
                self.assertEqual(r["expedition"]["shield_remain_sec"], 21600 * offset)
                self.assertEqual(r["remain_gem"], before - 10 * offset)
        self.assert_rejected(c, 82621, 306, expedition_index=self.index, item_index=96550)

    def conquer(self):
        raider, owner = self.start()
        self.assert_rejected(raider, 82609, 9997)
        listing = self.send(raider, 82603, expedition_index=self.index)
        target, = listing["target_list"]
        self.assertEqual(target["character_sn"], self.profile(owner)["character_sn"])
        attack = dict(target_character_sn=target["character_sn"], expedition_index=self.index)
        self.send(raider, 82605, **attack)
        self.assert_rejected(owner, 82205, 1013, index=self.index)
        self.send(raider, 82611)
        self.send(raider, 82603, expedition_index=self.index)
        battle = self.send(raider, 82605, **attack)
        self.assertEqual(battle["comrade_data"][0]["uid"], "test-defender")
        self.assertTrue(battle["object_data"])
        self.assertEqual(self.send(raider, 82609)["get_count"], 4000)
        self.assert_rejected(raider, 82609, 9997)
        self.assertTrue(self.send(raider, 82501)["Mine"])
        self.assert_rejected(raider, 82615, 1007, expedition_index=self.index)
        return raider, owner

    def setUp(self):
        super().setUp()
        scene = patch("QuestsHandlers.plunder.scene", return_value={
            "corrupt": [{"guid": "test-defender"}], "companion": [],
            "object": [{"guid": "test-statue", "index": 1}]})
        scene.start()
        self.addCleanup(scene.stop)

    def test_retake_splits_next_production_and_cannot_duplicate(self):
        a, b = self.conquer()
        info = self.send(b, 82619, expedition_index=self.index)
        self.assertEqual(info["plunder_massage"], 4)
        self.send(b, 82605, expedition_index=self.index, is_retake=True,
                  target_character_sn=info["plunder_data"]["character_sn"])
        self.assertEqual(self.send(b, 82609)["get_count"], 2000)
        self.assertEqual(self.send(a, 82615, expedition_index=self.index)["get_count"], 2000)
        self.assert_rejected(a, 82615, 1015, expedition_index=self.index)
        self.assert_rejected(b, 82205, 1007, index=self.index)

    def test_uncontested_production_once(self):
        a, b = self.conquer()
        expiry = self.db.get_player("guest-A")["exped_state"]["held"][str(self.index)]["end"]
        with patch("QuestsHandlers.plunder.time", return_value=expiry):
            self.assertEqual(self.send(a, 82615, expedition_index=self.index)["get_count"], 4000)
            self.send(b, 82617, expedition_index=self.index, plunder_name="Raven")
            self.assert_rejected(b, 82617, 1014, expedition_index=self.index, plunder_name="Raven")
        self.assertFalse(self.send(a, 82501)["Mine"])
