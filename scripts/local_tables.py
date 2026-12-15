"""Build 2.5.1 data for private play from the supplied catalogs and local mode rules."""
import json
from runpy import run_path
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "DB_Data"


# Keep the standalone builder independent of the Flask app and player DB.
def load_rules(module):
    return run_path(str(DATA.parent / "QuestsHandlers" / (module + ".py")))


def guild(name, *, solo_raid=True):
    return load_rules("raid_rules")["guild_rows"](DATA, name, solo_raid=solo_raid)


def blood_memory(tables, *, item_labels=True):
    # All ten memory loadouts and the portraits exist in the shipped resources.
    players = (19100, 19752, 15900, 19550, 179550, 19751, 19754, 19350, 19753, 19450)
    opponents = "aker undeadlion gopha prowler vidar golem undeadsoldier petrum_red ash kerr".split()
    items = {r["Index"]: r for r in tables["Item"]}
    records = []
    for i, player in enumerate(players):
        group = items[180000 + i * 10]["Group"]
        texture = group.removeprefix("MemoryOfThe").lower()
        if texture == "petram":
            texture = "petrum_blue"
        row = dict(Index=177000+i, WinnerReward=97200, PlayerCharacter=player, ItemGroup=group,
                   PlayerTexture="bm_" + texture, TargetTexture="bm_" + opponents[i])
        for n in range(1, 4):
            # BloodMemory only writes the rank header for item rewards.
            # Show zero amber for the three unused groups in solo play.
            row[f"RankGroup{n}RewardType"] = 4 if item_labels else 2
            row[f"RankGroup{n}RewardIndex"] = row["WinnerReward"] if item_labels else 0
            row[f"RankGroup{n}RewardAmount"] = 0
        for n in range(1, 5):
            row[f"GuildFameRewardGroup{n}"] = 0
        for n in range(1, 6):
            row[f"Skill{n}"] = -1
        records.append(row)
    return records


def despair(quests):
    rules = json.loads((DATA / "DespairRules.json").read_text())
    fields = ("QuestLevel", "LimitTime", "Boss", "Monsters", "RecommendLevel", "RecommendAttack",
              "RecommendDefense", "CorruptBuff", "CompanionBuff", "EnableAutoFight", "ReviveLimit", "Scene")
    package_id = load_rules("despair_prizes")["package_id"]
    # InGameData.Act is displayed as the floor by DespairHUD. The network
    # and the preset lookup still use the full quest index.
    return [dict({key: q[key] for key in fields}, Name=q["Index"] - 270000, QuestIndex=q["Index"],
                 **rules, RewardSoul=q["QuestLevel"], RewardEXP=q["EXP"],
                 RewardGold=q["Gold"], RewardItemIndex=package, RewardItemAmount=int(bool(package)))
            for q in quests if q["QuestType"] == 11 and 270001 <= q["Index"] <= 270050
            for package in (package_id(q["Index"], q["QuestLevel"]),)]


def load(t, *, solo_raid=True, item_labels=True):
    # Salvation.StartSalvation<T> uses this fixed minimum before asking
    # the server, even for an already-paid encounter. The rank sets the
    # displayed price. The server checks that price and charges fresh starts.
    hunt, = (r for r in t["Item"] if r["Index"] == 96002)
    if hunt["BuyPrice"] != 5:
        raise ValueError("Review the supplied Hunt minimum before publishing")
    hunt["BuyPrice"] = 0
    # Legacy sale periods and platform purchase routes are inapplicable here.
    for r in t["PremiumShop"]:
        if r["BuyType"] == 3:
            r.update(BuyType=1, BuyPrice=0.0, EventBuyPrice=0.0, Discount=0, DiscountType="None",
                     Sell=1, SaleStartDate=1.0, SaleEndDate=73415.0)
            if r["DailyRewardAmount"]:
                r["LimitBuyCount"] = 1
    for r in t["NPC"]:
        r.pop("Name", None)
    for r in t["Transcendence"]:
        r.setdefault("LimitItemGrade", 0)
        r["Level"] -= 1
        r["SumExp"] -= r["Exp"]
    for r in t["PresetSlot"]:
        r.pop("GemPrice", None)
    for r in t["BonusPassiveUpgrade"]:
        r["Materials"] = [{"Index": 97200, "Amount": 3 * r["SkillPoint"]}]
    for key in ("Collection", "Recipe", "Arena"):
        t[key] = json.loads((DATA / f"SystemData_{key}.json").read_text())
    leagues = load_rules("leagues")["leagues"]
    t.update(BloodMemory=blood_memory(t, item_labels=item_labels), Despair=despair(t["Quest"]), DespairRank=leagues(),
             CorruptHunt=leagues(), Policy=[{"Index": 1}])
    assert len(t["Despair"]) in (250, 400)
    for key in ("GuildLevel", "GuildMemberLimit", "GuildRank", "GuildRaid", "GuildRaidReward"):
        t[key] = guild(key, solo_raid=solo_raid)
    return t
