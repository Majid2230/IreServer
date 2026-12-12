"""Replay RevivePopup choices and spawner requests against isolated campaign saves."""
from test_server import EncryptedBMNet


class Consumables(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.client = self.create()
        self.db.set_currency("guest-A", gold=2000, gem=100, bone=5)

    def begin(self, quest=20001):
        self.send(self.client, 80407, quest_index=quest, quest_level=1)

    def use(self, trade, item=305):
        reply = self.send(self.client, 80221, use_type=item, trade_type=trade)
        self.assertEqual(reply["return_type"], item)
        return reply

    def reject(self, code, trade, item=305):
        self.assert_rejected(self.client, 80221, code, use_type=item, trade_type=trade)

    def test_free_then_paid_and_limit_persist(self):
        self.begin()
        self.reject(9999, 0)
        first = self.use(-1)
        self.assertEqual((first["remain_count"], first["remain_gold"], first["remain_gem"]), (0, 2000, 100))
        self.reject(9999, -1)
        self.reject(9999, 0)
        self.db._load()
        self.assertEqual(self.use(1)["remain_gem"], 60)
        self.db.set_currency("guest-A", gem=59)
        self.reject(302, 1)
        self.db.set_currency("guest-A", gem=60)
        self.assertEqual(self.use(1)["remain_gem"], 0)
        self.reject(502, 1)
        self.send(self.client, 80405)
        self.reject(9997, -1)
        self.begin()
        self.assertEqual(self.use(-1)["remain_count"], 0)

    def test_gems_on_first_death_disable_gold_and_potion(self):
        self.begin()
        self.assertEqual(self.use(1)["remain_gem"], 80)
        self.reject(9999, -1)
        self.reject(9999, 0)

    def test_gold_scales_with_level_when_no_potion(self):
        for index in range(20001, 20006):
            self.begin(index)
            self.send(self.client, 80403, quest=[True, True, True])
        with self.db.packet():
            self.db.get_player("guest-A")["character_exp"] = 637  # Level 11
        self.begin(20006)
        self.assertEqual(self.profile(self.client)["character_level"], 11)
        self.reject(9999, -1)
        self.db.set_currency("guest-A", gold=799)
        self.reject(303, 0)
        self.db.set_currency("guest-A", gold=800)
        self.assertEqual(self.use(0)["remain_gold"], 0)
        self.reject(9999, 0)

    def test_spawner_bone_costs_and_rejections(self):
        self.reject(9997, 2, 307)
        self.begin()
        self.reject(9999, 1, 307)
        self.reject(9999, 2, 305)
        self.reject(9999, 2, 999)
        self.assertEqual(self.use(2, 303)["remain_count"], 5)
        self.assertEqual(self.use(2, 350)["remain_count"], 5)
        self.assertEqual(self.use(2, 307)["remain_count"], 0)
        self.reject(317, 2, 307)
        self.assertEqual(self.use(2, 303)["remain_count"], 0)
        self.assertEqual(self.profile(self.client)["character_bone"], 0)

    def test_no_revives_in_prologue(self):
        self.begin(20000)
        self.reject(502, 1)
