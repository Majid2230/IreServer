"""Edition 27. Check combat pressure against the serialized Android catalog."""
import csv
from importlib.util import find_spec
import math
import unittest

from expansion import bosses, world
from replay import ROOT


CHANNELS = ("DefensePower", "FireResist", "WindResist", "ElectronicResist", "DarknessResist")
AILMENTS = ("Stun", "Weak", "Poison", "Explosion")


def throughput(lv, resistance):
    # Affect_Damage.CalculateDamage, both physical and elemental paths.
    reduction = resistance*(1.15-.001*lv)/((125-.25*lv)*lv+resistance+400-lv)
    return 1-max(.1, min(.95, reduction))


def hull(row, lv):
    return [row["MaxHP"]/throughput(lv, row[k]) for k in CHANNELS]


def strike(row, kit):
    """A 40% unguarded single hit before criticals and temporary buffs."""
    p = row["AttackPower"] * throughput(row["Level"], kit["DefensePower"])
    e = row["ElementPower"] * throughput(row["Level"], kit.get(row["ElementType"]+"Resist", 0))
    return math.floor(.4*(p+e))


class EncounterPressure(unittest.TestCase):
    def test_every_attack_channel_and_susceptibility(self):
        for index, profile, row in bosses._actors():
            self.assertEqual(min(CHANNELS, key=row.get), bosses._RESIST[profile.weakness], index)
            self.assertEqual(min(AILMENTS, key=lambda k: row[k+"Resist"]), profile.susceptible, index)
            self.assertEqual(row["ElementPower"] == 0, profile.element == "None")
            self.assertTrue(0 < row["CriticalRate"] < 2000)
            self.assertTrue(0 < row["AbnormalPower"])

    def test_best_route_and_physical_armor_across_rifts(self):
        rooms = {i:[r] for i, _, r in bosses._actors() if 181000 <= i < 181015}
        rooms[bosses.CROWN].append(next(r for i, _, r in bosses._actors() if i == bosses.VEIL))
        self.assertEqual(len(rooms), 15)
        for lv in (90, 100, 110, 120):
            values = []
            for room in rooms.values():
                # Sum each warden's best route, then compare the same channel
                # across both health pools for the single-weapon budget.
                paths = [hull(r, lv) for r in room]
                values.append([sum(channel) for channel in zip(*paths)] + [sum(map(min, paths))])
            for before, after in zip(values, values[1:]):
                self.assertTrue(1 < min(after)/min(before) < 1.10)
                self.assertTrue(.90 < after[0]/before[0] < 1.26)
            for combat in values:
                self.assertLess(max(combat)/min(combat), 2.5)
                self.assertLess(max(combat)/600, 28000)


def rows(key):
    with (ROOT/"DB_Data"/f"SystemData_{key}.csv").open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


@unittest.skipUnless(find_spec("UnityPy"), "Requires serialized Android data")
class CatalogPressure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import UnityPy
        base = ROOT/"patch/Android/251"
        revision = (base/"0/bundle_version.txt").read_text().strip()
        cls.revision = int(revision)
        if cls.revision < 27:
            raise unittest.SkipTest("Build the edition 27 catalog")
        data = UnityPy.load(str(base/revision/"defaultdata.10birds"))
        objects = {o.peek_name(): o for o in data.objects if o.type.name == "MonoBehaviour"}
        def table(key):
            return objects["SystemData_"+key].read_typetree()["data"]
        cls.gear = {r["Index"]: r for r in table("Item")}
        cls.actors = {r["Index"]: r for r in table("Monster")}
        cls.players = {r["Level"]: r for r in table("Player")}
        cls.quests = {(r["Index"],r["QuestLevel"]): r for r in table("Quest")}
        cls.server = {int(r["Index"]): r for r in rows("Monster")}

    def outfit(self, head):
        pieces = [self.gear[head+5000*i]["Ability"]["Ability"] for i in range(5)]
        return {k: sum(piece[k] for piece in pieces) for k in CHANNELS}

    def enemy(self, idx):
        m = self.actors[idx]
        row = self.server[idx]
        keys = CHANNELS+("Level", "MaxHP", "GroggyResist", "CriticalRate", "AbnormalPower",
                        "AttackPower", "ElementPower")+tuple(s+"Resist" for s in AILMENTS)
        values = {key: int(row[key]) for key in keys}
        for key, value in values.items():
            self.assertEqual(m[key] if key in m else m["Ability"][key], value, (idx, key))
        return dict(values, ElementType=row["ElementType"], AbnormalType=row["AbnormalType"])

    def pressure(self, actor, head, hero, lower, upper):
        row = self.enemy(actor)
        hp = self.players[hero]["Max_HP"]
        amount = strike(row, self.outfit(head))
        self.assertTrue(lower < amount/hp < upper, (actor, amount, hp))
        # Abnormal.OnDamage requires strictly crossing zero, even on a tie.
        threshold = self.players[hero][row["AbnormalType"]+"Resist"]
        contacts = 1 + threshold*100//(16*row["AbnormalPower"])
        self.assertIn(contacts, range(3, 8), (actor, contacts))
        return amount

    def test_normal_hero_armor_and_readiness_levels(self):
        self.assertEqual(list(self.outfit(855129).values()), [29006, 9263, 9263, 9263, 9263])
        for first in (181000, 181101, 181121, 181141):
            previous = 0
            for step in range(15):
                level = 90 + (30*step+7)//14
                if self.revision >= 87 and first != 181000:
                    # Plain Hero without sockets underestimates the gear in grades
                    # 6-15. Check both raw force and the live direct-hit limit.
                    amount = self.pressure(first+step, 855129, level, .42, 1.06)
                    hp = self.players[level]["Max_HP"]
                    cap = min(hp*(.43+.07*step/14),9400+5100*step/14)
                    knee = .8*cap
                    hit = amount if amount <= knee else knee + (cap-knee)*(amount-knee)/(amount+cap-2*knee)
                    self.assertTrue(.35 < hit/hp < .501)
                    if previous:
                        self.assertTrue(previous < amount < previous*1.07)
                    previous = amount
                    continue
                amount = self.pressure(first+step, 855129, level, .42, .78)
                if first + step == bosses.CROWN:
                    veil = self.pressure(bosses.VEIL, 855129, level, .42, .78)
                    self.assertTrue(previous < veil < previous*1.05)
                    row_hp = sum(self.enemy(i)["MaxHP"] for i in (bosses.CROWN, bosses.VEIL))
                    self.assertEqual(row_hp, 3036690 if self.revision >= 48 else 1851640)
                    self.assertLess(self.enemy(first+step-1)["MaxHP"], row_hp)
                    self.assertLess(row_hp, self.enemy(first+step+1)["MaxHP"])
                if previous:
                    self.assertTrue(previous < amount < previous*1.05)
                previous = amount

    def test_bounty_roles_and_normal_gear(self):
        previous = None
        for grade, (template, _, _) in enumerate(world.HUNTS, 1):
            idx = 182900+grade
            row = self.enemy(idx)
            if self.revision >= 87:
                from expansion import balance87
                lv = balance87.TARGET[grade-1]
                head = 855129 if lv >= 90 else 55099+round(.33*lv)
                amount = self.pressure(idx, head, lv, .25, .45 if grade <= 7 else 1.75)
                old = self.actors[template]
                for key in ("ElementType", "AbnormalType", "Resource"):
                    self.assertEqual(self.actors[idx][key], old[key])
                self.assertEqual(min(CHANNELS,key=row.get), min(CHANNELS,key=old["Ability"].get))
                self.assertEqual(row["Level"],self.quests[176080,grade]["RecommendLevel"])
                self.assertEqual(row["Level"],balance87.HUNTS[grade-1][0])
                current = (min(hull(row,lv)), row["MaxHP"], row["GroggyResist"], row["AbnormalPower"])
                if previous:
                    for a,b in zip(previous,current):
                        self.assertTrue(a < b <= a*2.1, (idx,a,b))
                previous = current
                continue
            lv = min(90, row["Level"])
            head = 55130 if lv == 90 else 55099+round(.33*lv)
            amount = self.pressure(idx, head, lv, .25, .45)
            old = self.actors[template]
            self.assertEqual(row["Level"], old["Level"])
            for key in ("ElementType", "AbnormalType", "Resource"):
                self.assertEqual(self.actors[idx][key], old[key])
            self.assertEqual(min(CHANNELS, key=row.get), min(CHANNELS, key=old["Ability"].get))
            current = (min(hull(row, lv)), hull(row, lv)[0], amount)
            if previous:
                for x, y in zip(previous, current):
                    self.assertTrue(x < y < x*1.4, (idx, x, y))
            previous = current

    def test_status_recommendations_use_the_selected_fight(self):
        if self.revision < 99:
            self.skipTest("Edition 99 recommendations")
        labels = {r["Keyword"]:r["Name"] for r in rows("Localize_EN")}
        def hint(i, grade=1):
            return [labels[k] for k in self.quests[i, grade]["RecommendAttack"]]
        self.assertEqual(hint(175003), ["Night", "Curse"])
        self.assertEqual(hint(175103), ["Poison"])  # all direct damage channels tie
        self.assertEqual(hint(175206), ["Lightning", "Poison"])
        self.assertEqual(hint(175207), ["Night"])  # no distinct ailment weakness
        for i in (175050, 175150, 175250):
            self.assertEqual(hint(i), ["Wind", "Poison"])
        for i in (215001, 215002, 215003):
            self.assertEqual(hint(i, 23), ["Night", "Burst"])
        for grade in (1, 28):
            self.assertEqual(hint(176020, grade), ["Wind", "Poison"])
        self.assertEqual(hint(bosses.THRONE), ["Night", "Lightning"])
        self.assertEqual(hint(20001), ["Flame", "Burst"])
        self.assertEqual(hint(20001, 6), ["Wind", "Stun"])

    def test_all_new_recommendations_survive_serialization(self):
        text = {r["Keyword"] for r in rows("Localize_EN") if r["Name"]}
        checked = 0
        for server in rows("Quest"):
            i,j = int(server["Index"]), int(server["QuestLevel"])
            if not (175300 <= i <= 175602 or 176050 <= i <= 176080):
                continue
            quest = self.quests[i,j]
            actor = self.actors[quest["Boss"]]
            attack, defense = bosses.counters(actor)
            if i == bosses.THRONE:
                self.assertEqual(quest["Monsters"], [181012,181018,0,0,0])
                self.assertEqual(server["Monsters"], "181012,181018,0,0,0")
                attack = ["DARKNESSELEMENTAL", "ELECTRONICELEMENTAL"]
                defense = ["DEFENSEPOWER", "DARKNESSRESIST"]
            self.assertEqual(len(attack), 1 if i >= 175600 and i < 176000 else 2)
            for key, expected in (("RecommendAttack", attack), ("RecommendDefense", defense)):
                self.assertEqual(quest[key], expected)
                self.assertEqual(server[key].split(","), expected)
                self.assertTrue(set(expected) <= text)
                self.assertNotIn("NOBODYKNOWS", expected)
            checked += 1
        self.assertEqual(checked, 88)
