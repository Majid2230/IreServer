"""Guild catalog shared by the standalone Android builder and the server."""
import csv
from pathlib import Path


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
    return rows
