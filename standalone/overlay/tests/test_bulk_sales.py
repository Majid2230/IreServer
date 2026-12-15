"""Replay the original SellConfirm -> WebController -> InventoryMgr flow."""
from unittest.mock import patch

from test_server import EncryptedBMNet


def item_data(slot, count=None):
    # Util.ToItemData copies four fields. SellConfirm replaces just the count.
    row = {field: slot[field] for field in ("inven_sn", "item_index", "item_type", "item_count")}
    if count is not None:
        row["item_count"] = count
    return row


class BulkSales(EncryptedBMNet):
    def setUp(self):
        super().setUp()
        self.client = self.create()
        self.gold = self.db.get_currency("guest-A")["gold"]

    def test_auto_select_two_batches_without_refetch(self):
        # Grade 1 gauntlets with the same item index but distinct inventory IDs.
        self.db.add_item("guest-A", 30000, 20)
        inventory = self.inventory(self.client)
        owned = {sn: item_data(slot) for sn, slot in inventory.items()
                 if slot["item_index"] == 30000 and not slot["item_state"] and not slot["is_lock"]}
        self.assertGreaterEqual(len(owned), 20)
        for batch in (1, 2):
            selection = list(owned.values())[:10]
            self.assertEqual(len(selection), 10)
            result = self.send(self.client, 80213, items=selection)
            self.assertEqual(result["remain_gold"], self.gold + batch * 10 * 50)
            # 80214 only calls SetItems. The next selection is made from this
            # local list with no intervening request for the full inventory.
            for row in result["remain_item"]:
                sn = row["inven_sn"]
                self.assertEqual(row, dict(owned[sn], item_count=0))
                del owned[sn]
        fresh = self.inventory(self.client)
        self.assertEqual(set(owned), {sn for sn, slot in fresh.items()
                                     if slot["item_index"] == 30000 and not slot["item_state"]
                                     and not slot["is_lock"]})
        self.assertEqual(len(fresh), len(inventory) - 20)

    def test_fully_and_partly_sold_stacks_report_exact_counts(self):
        first = self.db.add_item("guest-A", 96500, 4)["inven_sn"]
        second = self.db.add_item("guest-A", 96520, 3)["inven_sn"]
        slots = self.inventory(self.client)
        full, partial = item_data(slots[first]), item_data(slots[second], 2)
        result = self.send(self.client, 80213, items=[full, partial])
        self.assertEqual(result["remain_item"], [dict(full, item_count=0), dict(partial, item_count=1)])
        self.assertEqual(result["remain_gold"], self.gold + 4 * 200 + 2 * 1000)
        # The first slot is already gone. A mixed stale batch cannot consume
        # the valid remainder or grant its gold before failing.
        last = dict(partial, item_count=1)
        self.assert_rejected(self.client, 80213, 306, items=[last, full])
        self.assert_rejected(self.client, 80213, 306, items=[last, last])
        result = self.send(self.client, 80213, items=[last])
        self.assertEqual(result["remain_item"], [dict(last, item_count=0)])
        self.assertEqual(result["remain_gold"], self.gold + 4 * 200 + 3 * 1000)
        self.assertFalse({first, second}.intersection(self.inventory(self.client)))

    def test_bulk_sale_rollback_on_save_failure(self):
        ids = [self.db.add_item("guest-A", i)["inven_sn"] for i in (30000, 30001)]
        slots = self.inventory(self.client)
        rows = [item_data(slots[sn]) for sn in ids]
        with patch("player_db._AtomicFile.write", side_effect=OSError("write failure")), \
                self.assertLogs(self.server.app.logger, level="ERROR"):
            self.assert_rejected(self.client, 80213, 9998, items=rows)
        result = self.send(self.client, 80213, items=rows)
        self.assertEqual(result["remain_gold"], self.gold + 50 + 80)
        self.assert_rejected(self.client, 80213, 306, items=rows)
