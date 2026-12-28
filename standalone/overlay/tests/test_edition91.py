"""Edition 91 disassembly transactions. Use local, disposable inventories."""
from collections import Counter
from test_server import EncryptedBMNet


def gained(result):
    totals = Counter()
    for row in result['items_get']:
        totals[row['item_index']] += row['get_item_count']
    return totals


class Salvage91(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.c = self.create()

    def give(self, item, n=1):
        return self.db.add_item('guest-A', item, n)

    def burn(self, pieces):
        return self.send(self.c, 82321, items=pieces)

    def test_first_and_max_rank_same_memory_different_bonus(self):
        for idx, shard in ((35025, 97027), (55025, 97127)):
            self.assertEqual(gained(self.burn([self.give(idx)])), {97751:20})
            self.assertEqual(gained(self.burn([self.give(idx+4)])), {97751:20, shard:4})

    def test_mixed_ranks_and_plus_do_not_change_the_quote(self):
        pieces = [self.give(idx) for idx in (35015,35019,35024,35025,35029)]
        with self.db.packet():
            for row in self.db.get_player('guest-A')['inventory']:
                if row['inven_sn'] in {p['inven_sn'] for p in pieces}:
                    row['transcendence_level'] = 40
        self.assert_rejected(self.c,82321,306,items=[pieces[0],pieces[0]])
        self.assert_rejected(self.c,82321,306,items=[dict(pieces[0],item_index=3134830)])
        self.assertEqual(gained(self.burn(pieces)), {97751:47,97017:2,97022:3,97027:4})
        self.assert_rejected(self.c,82321,306,items=pieces)

    def test_full_inventory_thread_rejects_all_rewards_then_retries(self):
        piece = self.give(3026430)
        with self.db.packet():
            player = self.db.get_player('guest-A')
            while len(player['inventory']) < player['inven_index'] - 1:
                self.give(35015)
        self.assert_rejected(self.c,82321,324,items=[piece])
        with self.db.packet():
            self.db.consume_item('guest-A', 35015, 1)
        result = self.burn([piece])
        self.assertEqual(gained(result), {3090350:1,97755:20,97127:100})
        self.db._load()
        self.assert_rejected(self.c,82321,306,items=[piece])

    def test_ten_chaos_max_both_rewards_cross_stack_limits(self):
        self.give(97756,990)
        self.give(97027,998)
        pieces = [self.give(3134830) for _ in range(10)]
        response = self.burn(pieces)
        self.assertEqual(gained(response), {97756:200,97027:2000})
        self.assertEqual(len({r['inven_sn'] for r in response['items_get']}), 6)
        self.db._load()
        saved = self.inventory(self.c)
        for idx, stacks in ((97027,[1,999,999,999]),(97756,[191,999])):
            self.assertEqual(sorted(r['item_count'] for r in saved.values() if r['item_index']==idx),stacks)
        self.assert_rejected(self.c,82321,306,items=pieces)

    def test_every_special_set_keeps_thread_and_adds_memory(self):
        from expansion import gear
        for box, roots in gear.REWOVEN.items():
            myth = box-100 in (3090350,3090351,3090360,3090361)
            for offset in (0,4,5,9,10,14):
                expected = {box-100:5, 97755 if myth else 97756:100}
                if offset % 5 == 4:
                    expected[97117+offset-4] = 500 if myth else 1000
                self.assertEqual(gained(self.burn([self.give(base+offset) for base in roots])),expected)
