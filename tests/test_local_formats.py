"""Static Android 2.5.1 menu and inbox checks. No server or save required."""
import csv
from importlib.util import find_spec
import re
import unittest
from zipfile import ZipFile

from replay import ROOT
from scripts import local_tables


def rows(table):
    with (ROOT / "DB_Data" / f"SystemData_{table}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


FORMAT = re.compile(r'(?:string\.Format|\.AppendFormat)\(Util\.Localized(Name|Contents|Tooltip)String\("([^"]+)"\)')
TOKENS = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[(){},\[\]]''')


def argument_count(source, start):
    """Count commas after the format expression, ignoring nested calls and arrays."""
    depth = count = 0
    for match in TOKENS.finditer(source, start):
        token = match.group()
        if token in "([{":
            depth += 1
        elif token in ")]}":
            if not depth:
                return count
            depth -= 1
        elif token == "," and not depth:
            count += 1
    raise AssertionError("Unclosed format call")


class LocalFormats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.english = {r["Keyword"]: r for r in rows("Localize_EN")}

    def test_english_templates(self):
        # The CSV is the portable export. With the patch builder installed,
        # also verify it against the Unity MonoBehaviour used by the client.
        if find_spec("UnityPy"):
            import UnityPy
            patch = ROOT / "patch/Android/251"
            revision = (patch / "0/bundle_version.txt").read_text().strip()
            active = patch / revision / "localize.en"
            bundle = UnityPy.load(str(active if active.is_file() else ROOT / "Bundles/Android/251/251/localize.en"))
            table, = [o.read_typetree()["data"] for o in bundle.objects if o.type.name == "MonoBehaviour"]
            self.assertEqual(len(table), len(self.english))
            for row in table:
                self.assertEqual({k: v.replace("\r\n", "\n") for k, v in self.english[row["Keyword"]].items()},
                                 {k: v.replace("\r\n", "\n") for k, v in row.items()})
        for key, row in self.english.items():
            for field in ("Name", "Contents", "Tooltip"):
                self.assertNotRegex(re.sub(r"\{\d+\}", "", row[field]), r"[{}]", (key, field))

    def test_menu_format_calls_have_enough_arguments(self):
        checked = set()
        with ZipFile(ROOT / "Ire_Game.zip") as archive:
            for path in archive.namelist():
                if not path.startswith("Ire_dll/") or not path.endswith(".cs"):
                    continue
                if re.search("Despair|Hunt|Salvation", path, re.I):
                    continue
                source = archive.read(path).decode("utf-8-sig")
                for call in FORMAT.finditer(source):
                    field, key = call.groups()
                    args = argument_count(source, call.end())
                    text = self.english[key][field]
                    # .NET ignores surplus arguments, e.g. the guild summon
                    # cap is rendered as a literal 2 in the English bundle.
                    for slot in re.findall(r"\{(\d+)\}", text):
                        self.assertLess(int(slot), args, (path, key, field, text))
                    checked.add(key)
        self.assertTrue({"BLOODMEMORYRANKING", "GUILDRAIDREWARDGROUP", "GUILDMEMBER"} <= checked)

    def test_solo_memory_rank_labels(self):
        items = {int(r["Index"]): dict(r, Index=int(r["Index"])) for r in rows("Item")}
        memories = local_tables.blood_memory({"Item": items.values()})
        self.assertEqual(len(memories), 10)
        for row in memories:
            self.assertEqual(row["WinnerReward"], 97200)
            for group in range(1, 4):
                key = f"RankGroup{group}Reward"
                self.assertEqual(row[key+"Type"], 4)
                self.assertEqual(row[key+"Index"], row["WinnerReward"])
                self.assertEqual(row[key+"Amount"], 0)
                self.assertEqual(row[f"GuildFameRewardGroup{group+1}"], 0)

    def test_indirect_labels_for_blood_memory_and_guild_raids(self):
        items = {int(r["Index"]): dict(r, Index=int(r["Index"])) for r in rows("Item")}
        for memory in local_tables.blood_memory({"Item": items.values()}):
            self.assertTrue(self.english[str(memory["Index"])]["Name"])
            self.assertTrue(self.english[str(memory["PlayerCharacter"])]["Name"])
            self.assertTrue(self.english[items[memory["WinnerReward"]]["Localize"]]["Name"])
        for raid in local_tables.guild("GuildRaid"):
            self.assertTrue(self.english[str(raid["RaidIndex"])]["Name"])
            for index in raid["BossEquipments"] + raid["DropItems"]:
                self.assertTrue(self.english[items[index]["Localize"]]["Name"])
        for rewards in local_tables.guild("GuildRaidReward"):
            for group in range(1, 6):
                index = rewards[f"RewardItemIndex_Group{group}"]
                self.assertTrue(self.english[items[index]["Localize"]]["Name"])
        # SetRankGroupData formats Name with contribution, Contents with fame and item.
        reward = self.english["GUILDRAIDREWARDGROUP"]
        self.assertEqual(re.findall(r"\{(\d+)\}", reward["Name"]), ["0"])
        self.assertEqual(re.findall(r"\{(\d+)\}", reward["Contents"]), ["0", "1"])
        self.assertEqual(len(self.english["TimeFormat"]["Contents"].split(",")), 4)

    def test_inbox_arguments_match_post_send_types(self):
        # PostBox.SetList resolves "Post" + PostSendType.ToString() at runtime.
        with ZipFile(ROOT / "Ire_Game.zip") as archive:
            source = archive.read("BMNet/PostSendType.cs").decode("utf-8-sig")
        names = {}
        number = -1
        for name, value in re.findall(r"^\s*(\w+)\s*(?:=\s*(\d+))?\s*,?\s*$", source, re.M):
            number = int(value) if value else number + 1
            names[number] = "Post" + name
        fields = {
            8: (),  # Blood Memory supplies a quest name, ignored by the English text.
            9: (0,), 15: (0,), 16: (0,),  # subscription day_count
            13: (0, 1), 150: (0,),  # rift sender + quest name, world boss name
            151: (), 152: (), 204: (),  # reinforcement packages and welcome gifts
            209: (0,), 210: (0,), 211: (0,), 212: (0,),  # guild sender
        }
        for code, expected in fields.items():
            key = names[code]
            text = self.english[key]["Contents"]
            self.assertTrue(text, key)
            self.assertEqual(tuple(map(int, re.findall(r"\{(\d+)\}", text))), expected, key)
        for table in ("Crack", "WorldBoss"):
            for row in rows(table):
                self.assertTrue(self.english[row["Index"]]["Name"])
