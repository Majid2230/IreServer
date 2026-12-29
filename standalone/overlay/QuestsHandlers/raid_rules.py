"""Guild catalog shared by the standalone Android builder and the server."""
import csv
from pathlib import Path


MOT = 750000
MOT_PERIOD = 8 * 3600
# Black chests, tribute and chance of a bonus Deathly Set box.
MOT_PRIZES = {1: (5, 50, 0), 2: (8, 100, 10), 3: (15, 200, 25)}


def payout_cs():
    lines = ["namespace Ire { static class MotPayout {"]
    for i, name in enumerate(("Chests", "Tribute", "Chance")):
        numbers = ",".join(str(MOT_PRIZES[step][i]) for step in (1, 2, 3))
        lines.append("public static readonly int[] "+name+" = {"+numbers+"};")
    return "\n".join(lines + ["}}", ""])



def guild_rows(directory, name, *, solo_raid):
    def value(key, raw):
        if key in ("DropItems", "BossEquipments"):
            return [int(n) for n in raw.split(",") if n.strip()]
        return raw if key in ("Scene", "BossImage") else int(raw)

    path = Path(directory, f"SystemData_{name}.csv")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = [{k: value(k, v) for k, v in r.items()} for r in csv.DictReader(stream)]
    if name == "GuildRaid" and solo_raid:
        # Pool one starting guild's attempts for its sole player. A chosen
        # companion may assist on every attempt. Both counters are BMNet bytes.
        limits = guild_rows(directory, "GuildMemberLimit", solo_raid=False)
        members = min(r["MemberLimit"] for r in limits)
        for row in rows:
            attempts = members * row["LimitBattleCount"]
            if not 1 <= attempts <= 255:
                raise ValueError("Guild raid attempts exceed the Android counter range")
            row.update(LimitBattleCount=attempts, LimitHelpChance=attempts)
            if row["RaidIndex"] == MOT:
                # Unity reads the battle timer directly at summon. The server
                # sends the remaining portion of that same window on victory.
                row.update(BattleEndTimer=MOT_PERIOD, RaidEndTimer=MOT_PERIOD,
                           ResummonTimer=MOT_PERIOD)
    return rows
