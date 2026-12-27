"""Edition 62 Forge and saved-roll regressions through the game's packet handlers."""
from unittest.mock import patch
import test_rerolls47 as fixtures


class Forge62(fixtures.EncryptedBMNet):

    def setUp(self):
        import os
        super().setUp()
        self.enterContext(patch.dict(os.environ, IRE_SOLO="1", IRE_EDITION_SOLO="1"))
        self.c = self.create()
        self.db.set_currency("guest-A", gold=100000000)

    grant = fixtures.Rerolls47.grant
    saved = fixtures.Rerolls47.saved

    def test_earned_fraction_and_paid_minimum(self):
        from WorldUtilities import item_handler as h
        sn = self.grant(35004)["inven_sn"]
        with self.db.packet():
            self.saved(sn)["bonus_roll"]["bonusattack"] = 7
        old = self.inventory(self.c)[sn]
        self.assertEqual(old["bonusattack"], 7)
        other = self.grant(35004)
        result = self.send(self.c, 82325, compose_main=old, compose_sub=[other], compose_material=[])
        self.assertEqual(result["compose_result"]["bonusattack"], 21)
        self.db._load()
        self.assertEqual(self.inventory(self.c)[sn]["bonusattack"], 21)
        sn = self.grant(35000)["inven_sn"]
        sword = self.inventory(self.c)[sn]
        start = sword["bonusattack"]
        self.assertIn(start, (8,9,10))
        amber = self.grant(97200)
        def hone(material):
            return dict(bonusreset_item=self.inventory(self.c)[sn], bonusreset_material=[material])
        self.assert_rejected(self.c, 80243, 839, **hone(amber))
        essence = self.grant(98200, 3)
        one = dict(essence, item_count=1)
        with patch("random.randint", side_effect=lambda a,b:a):
            gain = self.send(self.c, 80243, **hone(one))
        self.assertEqual(gain["bonusreset_item_result"]["bonusattack"], start + 1)
        self.db._load()
        self.assertEqual(self.inventory(self.c)[sn]["bonusattack"], start + 1)
        with patch("random.randint", side_effect=lambda a,b:b):
            capped = self.send(self.c, 80243, **hone(one))
        self.assertEqual(capped["bonusreset_item_result"]["bonusattack"], h._item_master(35000)["BonusAttackPower"])
        self.assert_rejected(self.c, 80243, 332, **hone(one))
        self.assertEqual(self.inventory(self.c)[one["inven_sn"]]["item_count"], 1)

    def test_transcend_and_memory(self):
        for main, mat in ((35015,35010),(55015,55010)):
            a,b = self.grant(main),self.grant(mat)
            self.send(self.c, 80257, inven_sn=b["inven_sn"], islock=True)
            self.assert_rejected(self.c, 80249, 306, item_main=a, item_material=[b])
            self.send(self.c, 80257, inven_sn=b["inven_sn"], islock=False)
            made = self.send(self.c, 80249, item_main=a, item_material=[b])
            self.assertEqual(made["item_material"][0]["item_count"], 0)
            self.assertGreater(made["item_result"]["transcendence_exp"], 0)
        gear = self.grant(835029)
        reward = self.send(self.c, 82321, items=[gear])["items_get"][0]
        self.assertEqual((reward["item_index"], reward["item_count"]), (97753, 20))
        self.assert_rejected(self.c, 82321, 306, items=[gear])
        stack = self.grant(97753, 80)
        made = self.send(self.c, 82325, compose_main=dict(stack,item_count=1), compose_sub=[],
                         compose_material=[dict(stack,item_count=99)])
        self.assertEqual(made["compose_result"]["item_index"], 97763)

    def test_two_channel_payment(self):
        from WorldUtilities import item_handler as h
        from expansion import honing
        sn = self.grant(3134830)["inven_sn"]
        weapon = self.inventory(self.c)[sn]
        info = h._item_master(weapon["item_index"])
        costs = honing.cost_options(weapon, info, h._recipe_table()[info["BonusReset"]])
        self.assertEqual(costs, [([98200],3), ([98204,98202],3), ([98206,98207],3)])
        parts = [self.grant(idx,3) for idx in (98200,98202,98207)]
        reply = self.send(self.c, 80243, bonusreset_item=weapon, bonusreset_material=parts)
        for key in ("bonusattack", "bonuselement", "bonusabnormal"):
            self.assertGreater(reply["bonusreset_item_result"][key], weapon[key])

    def test_composition_debits_and_otherworldly_conversion(self):
        # Main, primary, number of units, Wound, additional Refined Amber.
        cases = [(base+offset, part or 97200+n, qty if base == 37150 else ((1,2,3,5) if part else (1,2,3,2))[n], 98760+n, 0)
                 for base,part in ((35000,None), (55000,None), (37150,97300), (50000,97350))
                 for n,(offset,qty) in enumerate(((9,1),(14,3),(19,6),(24,9)))]
        cases.extend(((3000015,3160000,3,98761,0), (35029,97203,2,98763,0),
                      (50029,97350,2,98763,2)))
        for idx, material, units, wound, extra in cases:
            with self.subTest(main=idx):
                main = self.grant(idx)
                subs = [] if idx in (35029,50029) else [self.grant(idx)]
                args = dict(compose_main=main, compose_sub=subs)
                mats = [self.grant(material, units), self.grant(wound)]
                if extra:
                    mats.append(self.grant(97203, extra))
                    self.assert_rejected(self.c, 82325, 839, **args, compose_material=mats[:2])
                short = mats[1:] if units == 1 else [dict(mats[0], item_count=units-1)] + mats[1:]
                self.assert_rejected(self.c, 82325, 839, **args, compose_material=short)
                result = self.send(self.c, 82325, **args, compose_material=mats)["compose_result"]
                self.assertEqual((result["item_index"], result["inven_sn"]), (idx+1, main["inven_sn"]))
                self.db._load()
                bag = self.inventory(self.c)
                self.assertEqual(bag[main["inven_sn"]]["item_index"], idx+1)
                for item in mats + subs:
                    self.assertNotIn(item["inven_sn"], bag)

    def test_hone_skips_capped_pool_and_rejects_wrong_quantity(self):
        from WorldUtilities import item_handler as h
        sn = self.grant(3134830)["inven_sn"]
        cap = h._item_master(3134830)["BonusAttackPower"]
        with self.db.packet():
            self.saved(sn)["bonus_roll"]["bonusattack"] = cap
        weapon = self.inventory(self.c)[sn]
        self.assertEqual(weapon["bonusattack"], cap)
        physical, element, effect = [self.grant(idx, 3) for idx in (98200,98204,98206)]
        for mats in ([physical, element, effect], [dict(element, item_count=2), effect], [element]):
            self.assert_rejected(self.c, 80243, 839, bonusreset_item=weapon, bonusreset_material=mats)
        self.send(self.c, 80243, bonusreset_item=weapon, bonusreset_material=[element, effect])
        self.db._load()
        bag = self.inventory(self.c)
        self.assertEqual(bag[physical["inven_sn"]]["item_count"], 3)
        self.assertEqual(bag[sn]["bonusattack"], cap)
        for key in ("bonuselement", "bonusabnormal"):
            self.assertGreater(bag[sn][key], weapon[key])
