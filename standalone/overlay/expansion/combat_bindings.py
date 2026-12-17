"""Repair missing native animation bindings in the generated client and offline tables."""
from struct import pack, unpack

MUNIN_SHADOW = {179090, 179093, 179096}
BRIDGE_DUST = {300106 + 10000 * league for league in range(5)}
MORGAN_KEYS = ("Morgan", "Tide02A", "Tide02Prelude", "Tide07A")


def apply(tables, csvs):
    rows, affects = tables["MonsterAction"], tables["MonsterAffect"]
    actions = {(a["Key"], a["Name"]): a for a in rows}
    effects = {a["Name"]: a for a in affects}
    if len(actions) != len(rows) or len(effects) != len(affects):
        raise ValueError("Non-unique monster combat table")
    before = len(rows), len(affects)

    def assign(ids, base, resource, key):
        for catalog in (tables, csvs):
            selected = {int(m["Index"]): m for m in catalog["Monster"] if int(m["Index"]) in ids}
            if set(selected) != ids or any(m["Name"] != base or m["Resource"] != resource
                                           for m in selected.values()):
                raise ValueError(("Unexpected roster", key))
            for m in selected.values():
                m["Name"] = key

    def bind(key, name, template, **changes):
        if (key, name) in actions:
            raise ValueError((key, name))
        a = dict(actions[template], Key=key, Name=name, **changes)
        actions[key, name] = a
        rows.append(a)

    def affect(name, template, **changes):
        if name in effects:
            raise ValueError(name)
        effects[name] = dict(effects[template], Name=name, **changes)
        affects.append(effects[name])

    # Encounter animations can push the player but must never inflict HP damage.
    intro = ("Dainn", "Dainn_Boss_001_Encounter")
    for part in ("Staff", "Bead"):
        bind("Rector", "Rector_Boss_001_Encounter_01_" + part, intro,
             Type=0, ProjectileName="WeaponCol_" + part)

    # Rector's Shadow has its own controller and animation prefix. The two
    # secondary hits must resolve in that controller too. Keep the native
    # projectile/affect names. The unused LightShot has no Shadow collider.
    def shadow(name):
        return name.replace("Rector_Boss_001_", "Rector_EliteBoss_001_")

    for a in tuple(rows):
        if a["Key"] == "Rector" and a["Name"] != "Rector_Boss_001_Skill_01_LightShot":
            bind("RectorElite", shadow(a["Name"]), ("Rector", a["Name"]),
                 NextAction=shadow(a["NextAction"]))
    for phase in ("Phase", "Phase_Push"):
        bind("RectorElite", "Rector_EliteBoss_001_" + phase,
             ("Dust", "Dust_EliteBoss_001_" + phase))

    # Three casts have elite names, while all other events and the projectile
    # follow-up keep the ordinary prefix. Do not add ambiguous aliases to Munin.
    assign(MUNIN_SHADOW, "Munin", "EliteBoss/Munin_EliteBoss_001", "MuninElite")
    for a in tuple(rows):
        if a["Key"] == "Munin":
            name = a["Name"]
            if name.removeprefix("Munin_Boss_001_") in ("Attack_02_4", "Skill_03_1", "Skill_03_2"):
                name = name.replace("Munin_Boss_", "Munin_EliteBoss_")
            bind("MuninElite", name, ("Munin", a["Name"]))
    for key, prefix in (("MuninElite", "Munin_EliteBoss_001_"),
                        ("DestroyerOverwatch", "DestroyerOverwatch_Boss_001_")):
        for phase in ("Phase", "PowerUp", "DefenseUp"):
            bind(key, prefix + phase, ("EasternAdvocate", "EasternAdvocate_Boss_001_" + phase))
    bind("MuninElite", "Munin_EliteBoss_001_PhasePush",
         ("EasternAdvocate", "EasternAdvocate_Boss_001_PhasePush"))
    for event in ("Encounter", "Encounter_2"):
        bind("DestroyerOverwatch", "DestroyerOverwatch_Boss_001_" + event, intro)

    # Evade targets Dainn himself for the short sword dodge window.
    affect("Evade_Sword", "Evade_Witchdoll", HoldTime=unpack("<f", pack("<f", 0.2))[0])
    bind("Dainn", "Evade_Sword", ("Witchdoll", "Evade_Witchdoll"),
         ProjectileName="WeaponCol_Encounter", AffectName="Evade_Sword")
    bind("Lyrius", "Lyrius_Boss_001_Skill_06_2", ("Lyrius", "Lyrius_Boss_001_Skill_06_1"))
    # Allies are spawned by the encounter. Both Lyrius Shadow prefabs have
    # the push collider, but only the Rift prefab has WeaponCol_Summon.
    bind("Lyrius", "Lyrius_Boss_001_Summon", intro, ProjectileName="WeaponCol_Skill2Push")
    for kind in ("Normal", "LesserBoss"):
        prefix = "Hellhound_" + kind + "_001_Skill_"
        for side in ("L", "R"):
            bind("Hellhound", prefix + "06_" + side, ("Hellhound", prefix + "07_" + side))
        # Goupha's spit should finish with its own impact, not Deadman's.
        name = "Goupha_" + kind + "_001_Attack_02_4"
        actions["Goupha", name]["NextAction"] = name + "_Hit"
        for a in csvs["MonsterAction"]:
            if a["Key"] == "Goupha" and a["Name"] == name:
                a["NextAction"] = name + "_Hit"

    for key in MORGAN_KEYS:
        prefix = "Morgan_Boss_001_"
        for attack in ("Attack_01_1", "Attack_01_2", "Attack_02_2"):
            # These coincide with the hammer AND its ground field. Render
            # the impact only, never a third source of damage.
            impact = actions[key, prefix + attack + "_Light"]["ProjectileName"]
            bind(key, prefix + attack + "_02", (key, prefix + "Skill_05_1_Hit"),
                 ProjectileName=impact)
        bind(key, prefix + "Skill_03_1_01", (key, prefix + "Skill_03_2"),
             Type=12, ProjectileName="WeaponCol_Skill_03_1")

    # Bridge Dust has lightning power only. Preserve its stat budget, ailment
    # and animations. Rift Dust must continue using the original physical hits.
    assign(BRIDGE_DUST, "Dust", "Despair/Dust_EliteBoss_001", "BridgeDust")
    for a in tuple(rows):
        if a["Key"] != "Dust":
            continue
        effect = a["AffectName"]
        e = effects[effect]
        if a["Target"] == 2 and e["Type"] == 0 and e["AttackRate"] > 0:
            effect = "Bridge_" + effect
            if effect not in effects:
                affect(effect, a["AffectName"], AttackRate=0, ElementRate=e["AttackRate"])
        bind("BridgeDust", a["Name"], ("Dust", a["Name"]), AffectName=effect)

    for a in rows:
        if a["NextAction"] and (a["Key"], a["NextAction"]) not in actions:
            raise ValueError(("Unresolved follow-up", a))
        if a["AffectName"] and a["AffectName"] not in effects:
            raise ValueError(("Unresolved affect", a))
    for table, start in zip(("MonsterAction", "MonsterAffect"), before):
        csvs[table].extend({k: str(v) for k, v in row.items()} for row in tables[table][start:])
