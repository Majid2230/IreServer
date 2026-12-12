"""Local solo rank prizes shared by the 2.5.1 tables and season settlement."""


def leagues():
    """Build fresh rows for both CorruptHunt and DespairRank.

    The original per-rank payouts are unavailable. The local first-place
    prize scales from 100 to 300 gems (Hunt) or bones (Despair), plus 30
    to 50 of the corresponding Feronia material. No guild fame is awarded.
    The client uses a two-value label for group six, omitting the material.
    """
    rows = []
    for league in range(1, 6):
        row = {"League": league}
        for group, share in enumerate((100, 70, 50, 30, 20, 10), start=1):
            row[f"RewardGroup{group}"] = (50 + 50 * league) * share // 100
            row[f"PeroniaRewardGroup{group}"] = (25 + 5 * league) * share // 100 if group < 6 else 0
            row[f"GuildFameRewardGroup{group}"] = 0
        rows.append(row)
    return rows
