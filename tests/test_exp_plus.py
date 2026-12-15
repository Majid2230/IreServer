"""Check the actual Unity and solo forge curves and exercise BMNet with disposable saves."""
import csv
from importlib.util import find_spec
import unittest

from replay import ROOT
from test_server import EncryptedBMNet


# Independent checks for the first step, terminal plus level and total XP.
CURVES = {
    1: (2560, 40, 2_099_200),
    3: (5120, 50, 6_528_000),
    4: (5760, 55, 8_870_400),
    5: (10240, 60, 18_739_200),
    6: (12800, 65, 27_456_000),
    7: (15360, 70, 38_169_600),
}
# IDs, multiplier in quarters, XP cost to hone A1, gold for sacrificing A1.
APEX = {"Mythical": (6, 5, 156364, 179000), "Chaos": (7, 6, 187637, 214800)}


def catalog():
    with (ROOT / "DB_Data/SystemData_Item.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = {int(r["Index"]): r for r in csv.DictReader(f)}
    if not any(r["TranscendenceIndex"] == "7" for r in rows.values()):
        raise unittest.SkipTest("Bake Edition 29 or later for the expanded forge")
    return rows


def unity_rows(bundle, table):
    import UnityPy
    root = ROOT / "patch/Android/251"
    revision = (root / "0/bundle_version.txt").read_text().strip()
    assets = UnityPy.load(str(root / revision / bundle))
    obj = next(o for o in assets.objects if o.type.name == "MonoBehaviour"
               and o.peek_name() == "SystemData_" + table)
    return obj.read_typetree()["data"]


@unittest.skipUnless(find_spec("UnityPy"), "UnityPy required to read baked Android bundles")
class ForgeCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = catalog()

    def test_eclipse_base_plus_and_polish_are_separate(self):
        from expansion.workshop import TACHI
        from struct import pack, unpack
        if TACHI not in self.items:
            self.skipTest("Bake the training item first")
        gear = {r["Index"]: r for r in unity_rows("defaultdata.10birds", "Item")}
        blade = gear[TACHI]
        self.assertEqual((blade["Grade"], blade["TranscendenceIndex"]), (30, 7))
        ref = gear[951229]["Ability"]  # stock S+ Night Tachi
        for field in ("AttackPower", "ElementPower", "AbnormalPower", "CriticalRate"):
            stats = blade["Ability"]
            base = stats["Ability"][field]
            critical = field == "CriticalRate"
            self.assertEqual(base, 10000 if critical else 9999)
            growth = stats["Tc" + field]
            self.assertAlmostEqual(growth/base, ref["Tc" + field]/ref["Ability"][field], places=6)
            for plus in range(71):
                # Match the single-precision multiplication before Unity floors it.
                increment = int(unpack("<f", pack("<f", growth * plus))[0])
                self.assertEqual(increment, base * 7 * plus // (600 if critical else 300))
            if critical:
                self.assertEqual(base + increment, 18166)
            else:
                self.assertEqual(base + increment, 26330)
                self.assertEqual(base + increment + blade["Lookup"]["Bonus" + field], 27329)

    def test_every_plus_step_matches_the_server_and_ends_at_zero(self):
        from WorldUtilities.item_handler import _transcendence_entry
        rows = unity_rows("inventorydata.10birds", "Transcendence")
        self.assertEqual({r["Index"] for r in rows}, set(CURVES))
        for index, (base, cap, total) in CURVES.items():
            # The client indexes the stored array directly by current plus level.
            steps = [r for r in rows if r["Index"] == index]
            self.assertEqual(len(steps), cap + 1)
            for level, row in enumerate(steps):
                exp = base * (level + 1) if level < cap else 0
                self.assertEqual((row["Level"], row["Exp"], row["SumExp"]),
                                 (level, exp, base * level * (level + 1) // 2))
                self.assertEqual(_transcendence_entry(index, level),
                                 {k: row[k] for k in ("Index", "Level", "Exp", "SumExp", "Gem")})
            self.assertEqual(steps[-1]["SumExp"], total)
            self.assertIsNone(_transcendence_entry(index, cap + 1))

    def test_all_mythical_and_chaos_tracks_share_their_tier_cost(self):
        from WorldUtilities.item_handler import _item_master, _upgrade_cost
        client = unity_rows("defaultdata.10birds", "Item")
        legend = {r["Grade"]: r["UpgradeExp"] for r in client
                  if r["Category"] == 0 and r["Rarity"] == "Legendary"}
        checked = set()
        for item in client:
            rarity, grade = item["Rarity"], item["Grade"]
            if rarity not in APEX:
                continue
            ident = item["Index"]
            index, mult, _, _ = APEX[rarity]
            if item["Category"] not in (0, 1):
                self.assertEqual(item["TranscendenceIndex"], 0)
                continue
            checked.add((rarity, item["Category"], grade))
            csv_item, server = self.items[ident], _item_master(ident)
            self.assertEqual(item["TranscendenceIndex"], index)
            self.assertEqual(item["UpgradeExp"], (legend[grade] * mult + 2) // 4, ident)
            self.assertEqual(_upgrade_cost(ident), item["UpgradeExp"])
            self.assertEqual(bool(item["UpgradeIndex"]), bool(item["UpgradeExp"]))
            for key in ("TranscendenceIndex", "TranscendenceEXP", "TranscendenceGold"):
                self.assertEqual(item[key], int(csv_item[key]))
                self.assertEqual(server[key.replace("EXP", "Exp")], item[key])
        self.assertEqual(checked, {(r, c, g) for r in APEX for c in (0, 1) for g in range(16, 31)})


class ForgePackets(EncryptedBMNet):
    @classmethod
    def setUpClass(cls):
        cls.items = catalog()
        super().setUpClass()

    def test_hone_and_one_plus_from_mot_drops(self):
        from expansion import return_gear
        c = self.create()
        for rarity, (index, _, xp, price) in APEX.items():
            drops = return_gear.bonus_gear(6, 8, rarity)
            for j in (drops[0], drops[4], drops[5]):  # weapon, crown, cuirass
                with self.subTest(item=j, tier=rarity):
                    self.db.set_currency("guest-A", gold=10_000_000)
                    slot = self.db.add_item("guest-A", j)
                    stone = 97027 if self.items[j]["Category"] == "Weapon" else 97127
                    material = self.db.add_item("guest-A", stone, 2)
                    honed = self.send(c, 80211, inven_sn=slot["inven_sn"], item_index=j,
                                      level_point=0, ugr_stone=[material])["upgrade_item"]
                    self.assertEqual((honed["item_index"], honed["item_exp"]), (j + 1, 2 * 122880 - xp))
                    extra = self.db.add_item("guest-A", j)
                    req = dict(item_main=honed, item_material=[extra])
                    self.db.set_currency("guest-A", gold=price - 1)
                    self.assert_rejected(c, 80249, 303, **req)
                    self.db.set_currency("guest-A", gold=price)
                    res = self.send(c, 80249, **req)
                    after = res["item_result"]
                    self.assertEqual((res["remain_gold"], after["transcendence_level"],
                                      after["transcendence_exp"]), (0, 1, 0))
                    self.assertEqual(int(self.items[j]["TranscendenceEXP"]), CURVES[index][0])
                    self.assert_rejected(c, 80249, 306, **req)

    def test_saved_plus_60_advances_to_both_new_caps_and_reconnects(self):
        from expansion import gear, return_gear
        c = self.create()
        self.db.set_currency("guest-A", gold=200_000_000)
        expected = {}
        for rarity, (index, _, _, _) in APEX.items():
            base, cap, total = CURVES[index]
            targets = (gear.bonus_gear(5 if index == 6 else 6, 0, rarity)[0],
                       return_gear.bonus_gear(6, 8, rarity)[-1])
            for ident in targets:
                # Previous editions allowed both of these item types to reach +60.
                ident += 14
                with self.db.packet():
                    sn = self.db.add_item("guest-A", ident)["inven_sn"]
                    target = next(i for i in self.db.get_player("guest-A")["inventory"] if i["inven_sn"] == sn)
                    target.update(transcendence_level=60, transcendence_exp=0)
                self.db._load()
                before = self.inventory(c)[sn]
                self.assertEqual(before["transcendence_level"], 60)
                # One grade 30 sacrifice is 64 units. The first payment buys
                # +61 for 61 units and retains three units toward +62.
                unit_cost = int(self.items[ident]["TranscendenceGold"])
                gold = self.db.get_currency("guest-A")["gold"]
                count = (total - 60*61//2 * base + 64*base - 1) // (64*base)
                for step in range(count):
                    gift = self.db.add_item("guest-A", ident)
                    res = self.send(c, 80249, item_main=before, item_material=[gift])
                    before = res["item_result"]
                    self.assertEqual(res["remain_gold"], gold - (step + 1) * unit_cost)
                    if not step:
                        self.assertEqual((before["transcendence_level"], before["transcendence_exp"]),
                                         (61, 3 * base))
                    if step + 1 < count:
                        self.assertLess(before["transcendence_level"], cap)
                self.assertEqual((before["transcendence_level"], before["transcendence_exp"]), (cap, 0))
                extra = self.db.add_item("guest-A", ident)
                self.assert_rejected(c, 80249, 306, item_main=before, item_material=[extra])
                expected[sn] = (ident, cap)
        self.db._load()
        c, _ = self.login("guest-A")
        stored = self.inventory(c)
        for sn, (ident, cap) in expected.items():
            self.assertEqual((stored[sn]["item_index"], stored[sn]["transcendence_level"],
                              stored[sn]["transcendence_exp"]), (ident, cap, 0))
