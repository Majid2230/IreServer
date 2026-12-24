"""Solo endgame routes. Persist the draw before starting a native scene.

Wire slots 41..44 only select a route on CreateQuest. Unity receives the
ordinary level-one scene and all of its spawner UIDs. Only the route's own
ledger advances. Runs share neither ranks nor first clears with the story.
"""
import os
import random

from QuestsHandlers import encounters

RUSH, ABYSS, NIGHTMARE, RETURN = range(4)
TITLES = ("Boss Rush", "Endless Abyss", "Nightmare Expedition", "NG+  /  The Hollow March")
# Two maps with only key mothers. No ambient waves, seal, actor or cutscene.
PAIRS = (
    (20032, "Nir & Munin", 182502, 182632),
    (20055, "The two kings", 182712, 182713),
    (20032, "Morgan & Aker", 182662, 182663),
    (20055, "The king & the hunt", 182592, 182593),
    (20032, "The blood oath", 182482, 182592),
)
# All patrols are drawn from the same tribe. Names and groups are the
# original ones from the baked campaign. The three roles rotate through the
# authored trigger groups, retaining their navmesh, patrols and objectives.
PATROLS = (
    ("The bone archers", 182671, 182650, 182590),
    ("Hounds of ash", 182691, 182620, 182600),
    ("Dolls of silence", 182480, 182621, 182630),
    ("The lost vanguard", 182711, 182691, 182710),
    ("Night watch", 182621, 182600, 182620),
)
BOSSES = (182502, 182632, 182482, 182592, 182593)
MAPS = (20003, 20008, 20010, 20013, 20014, 20017, 20021, 20024, 20027, 20029,
        20034, 20036, 20039, 20043, 20046, 20048, 20049, 20054, 20056, 20061)
# Scene, title, patrol, key enemies, ambush (a lesser boss replaces an
# ordinary sentry in a non-key wave), modifier. Checkpoints every victory.
MARCH = (
    (20008, "The broken bridge", 2, (182593,), 182583, 0),
    (20017, "The empty shrine", 0, (182632,), 182623, 1),
    (20027, "The lion patrol", 1, (182502,), 182552, 2),
    (20034, "Twin lanterns", 3, (182592,182712), 182654, 3),
    (20013, "The ashen road", 4, (182482,), 182622, 4),
    (20039, "Mourners", 2, (182592,), 182672, 5),
    (20046, "A traitor in the ranks", 1, (182593,), 182654, 2),
    (20048, "The last sentries", 0, (182632,182502), 182643, 4),
    (20054, "The hollow king", 3, (182592,), 182682, 1),
    (20056, "A stolen voice", 4, (182632,), 182654, 3),
    (20061, "The royal guard", 2, (182482,), 182583, 5),
    (20055, "Night falls twice", 0, (182592,182482), 0, 2),
)
MODS = ("Clear skies", "Ironhide  /  +40% enemy HP", "Fury  /  +22% enemy attack",
        "Drought  /  no flasks", "Short fuse  /  210 seconds", "Thin air  /  start at 65% HP")
AURAS = ("No aura", "Cinder  /  foes hit 8% softer", "Tide  /  foes lose 10% max HP",
         "Dawn  /  +25% gold and XP")
LENGTH = (len(PAIRS), 0, 4, len(MARCH))
LOOT = {96200:"Rift Shard", 97202:"Greater Amber", 98763:"Tear of the Wound", 97400:"Expansion Key"}


def _unlocked(p):
    clear = p.get("quests", {}).get("cleared_map", {})
    return any(clear.get(f"20063:{level}") for level in range(1,7))


def _draw(mode, floor, run):
    mod, extra, offset = 0, 0, floor % 3
    if mode == RUSH or mode == ABYSS and floor % 5 == 0:
        pair = floor-1 if mode == RUSH else (floor//5-1) % len(PAIRS)
        scene, name, *leaders = PAIRS[pair]
        patrol = 0
    elif mode == ABYSS:
        scene = MAPS[(floor-1-floor//5) % len(MAPS)]
        patrol = (floor+floor//5) % len(PATROLS)
        name, *mob = PATROLS[patrol]
        # The objective on floors 1-4 is a regular soldier, never a boss.
        leaders = [mob[offset]]
    elif mode == NIGHTMARE:
        scene = random.choice([x for x in MAPS if x not in run['visited']])
        run['visited'].append(scene)
        patrol = random.randrange(len(PATROLS))
        name = PATROLS[patrol][0]
        leaders = random.sample(BOSSES, 2)
        mod = random.choice([x for x in range(1,len(MODS)) if x not in run['weather']])
        run['weather'].append(mod)
        offset = random.randrange(3)
    else:
        scene, name, patrol, leaders, extra, mod = MARCH[floor-1]
    return dict(scene=scene, name=name, patrol=patrol, leaders=list(leaders),
                extra=extra, mod=mod, offset=offset)


def _stats(s, mode, run):
    floor = run["floor"]
    mod = run["stage"]["mod"]
    aura = s.get("aura",0)
    life, power = ((100+floor*8, 95+floor*3), (100+floor*9, 100+floor*4),
                   (130+floor*10, 105+floor*4), (120+floor*11, 100+floor*4))[mode]
    # No arbitrary last Abyss floor. Every floor raises both multipliers.
    if mod == 1: life = life*14//10
    if mod == 2: power = power*122//100
    if aura == 1: power = power*92//100
    if aura == 2: life = life*9//10
    return dict(life=life, power=power, seconds=210 if mod == 4 else 420,
                hp=650 if mod == 5 else run["hp"], flasks=0 if mod == 3 else run["flasks"],
                aura=aura)


# All four routes share the regular combat rate even when borrowing an
# endgame arena. Keep original rounding on the Dawn aura and equipment.
CLEAR_RATE = 2


def _prize(mode, floor, aura):
    special = floor == LENGTH[mode] or mode == ABYSS and floor%5 == 0
    index = (98763, 96200, 97202, 98763)[mode] if special else (96200, 97202, 96200, 97202)[mode]
    units = (3 if special else 1) + min(5, floor//10) * (mode == ABYSS)
    gold = (1500 + min(40,floor)*200)*(2 if special else 1)
    if aura == 3: gold = gold*5//4
    # Preserve the existing XP, Dawn aura and final-stage special. The
    # interval floors of Endless Abyss are ordinary enemies.
    boss = mode != ABYSS or floor % 5 == 0
    return gold * (2 if boss else 1), gold*2, [(index,units)] + ([(97400,1)] if special else [])


def request_board(player, packet, now):
    from QuestsHandlers.quests_handler import quests
    mode, tap = packet["mode"], packet["tap"]
    if type(mode) is not int or mode not in range(4) or type(tap) is not int or tap not in range(4):
        raise ValueError("Invalid route")
    s = player.setdefault("gauntlet", dict(seq=0))
    route = s.setdefault(str(mode), dict(best=0,wins=0))
    unlocked = _unlocked(player) and quests.get_exact(20055,6) is not None
    encounters.expire(player)
    run = route.get("run")
    active = player.get("quests",{}).get("active") or {}
    available = (s.get("3") or {}).get("best",0)//4
    serial = s["seq"]
    if unlocked and tap and type(packet.get("seq")) is int and packet["seq"] == serial:
        if tap == 2 and run:
            if active.get("gauntlet") == mode: encounters.end(player)
            route.pop("run")
            run = None
            route["note"] = "Run retired. Earned rewards kept."
        elif tap == 3 and available and "gauntlet" not in active:
            s["aura"] = (s.get("aura",0)+1) % (available+1)
        elif tap == 1 and not run:
            run = route["run"] = dict(floor=1, hp=1000, flasks=2, visited=[], weather=[])
            run["stage"] = _draw(mode,1,run)
            route.pop("note",None)
        s["seq"] += 1
    aura = s.get("aura",0)
    name, mod, loot = "", "", ""
    scene = floor = 0
    stats = dict(life=100,power=100,seconds=420,hp=1000,flasks=2)
    if run:
        # SuccessQuest carries a serial but no scene or route ID. Two
        # already-drawn routes must never offer the same result serial.
        if s.get("selected") != mode:
            if s["seq"] == serial:
                s["seq"] += 1
            s["selected"] = mode
        floor = run["floor"]
        stage = run["stage"]
        name,scene,mod = stage["name"],stage["scene"],MODS[stage["mod"]]
        stats = _stats(s,mode,run)
        gold, xp, items = _prize(mode,floor,aura)
        loot = f"{gold * CLEAR_RATE} gold   /   " + " + ".join(f"{n} {LOOT[k]}" for k,n in items)
    note = route.get("note","")
    if not unlocked: note = "Finish the campaign to unlock. Recommended level 100+."
    return "|".join(map(str,(s["seq"],mode,int(unlocked),TITLES[mode],route["best"],route["wins"],
        note,floor,LENGTH[mode],scene,name,mod,stats["life"],stats["power"],stats["hp"],
        stats["flasks"],stats["seconds"],loot,aura,AURAS[aura],available)))


def _actors(stage):
    from QuestsHandlers.quests_handler import spawner_index, monsters
    points = spawner_index.find_spawners_for_quest(stage["scene"], ("Monster",))
    guards, keys = [], []
    for sp in sorted(points, key=lambda p:(p["parent"],p["guid"])):
        role = keys if sp["parent"].startswith("KeyMother") or sp["name"].startswith("[Boss]") else guards
        role.append(sp["guid"])
    if not keys: raise ValueError("Missing key mother")
    patrol = PATROLS[stage["patrol"]][1:]
    result = []
    for group, choices in ((guards,patrol), (keys,stage["leaders"])):
        for i, uid in enumerate(group):
            actor = choices[(i+(stage["offset"] if group is guards else 0)) % len(choices)]
            if group is guards and i == len(guards)//2 and stage["extra"]: actor = stage["extra"]
            if not monsters.get(actor): raise ValueError("Missing route actor")
            result.append(dict(uid=uid, index=actor, spawner_type=1, drop_items=[]))
    return result


def start(uid, scene, level):
    from QuestsHandlers import quests_handler as q
    from QuestsHandlers.otherquests_handler import get_character_buffs
    p = q.db.get_player(uid)
    s = p.get("gauntlet",{})
    mode = level-41
    route = s.get(str(mode),{})
    run = route.get("run")
    if not (encounters.solo() and os.environ.get("IRE_EDITION_SOLO") == "1" and
            _unlocked(p) and run and s.get("selected") == mode and run["stage"]["scene"] == scene):
        return {"error_code":403}
    row = q.quests.get_exact(scene,1)
    if not any(p["quests"]["cleared_map"].get(f"{scene}:{lv}") for lv in range(1,7)):
        return {"error_code":403}
    if not row or row["quest_type"] != "Normal" or not q.quests.get_exact(scene,6):
        return {"error_code":401}
    active = p["quests"].get("active") or {}
    if active.get("gauntlet") == mode:
        # A different tab may have changed the board serial after an app
        # restart. Bind this resume to the last panel without redrawing.
        active["token"] = s["seq"]
        return active["start"]
    stats = _stats(s,mode,run)
    out = dict(q._ok_base(), monster_data=_actors(run["stage"]), item_data=[], object_data=[],
               comrade_data=[], is_first_try=False, character_buff=get_character_buffs(uid),
               subquest_index=[x for x in row["subquests"] if x], event_flow_index=0)
    # The client clock starts at Play, stops on death and pauses for menus.
    # Allow scene loading and the delayed result packet even without an
    # emulator-specific grace period. The combat clock remains unchanged.
    allowance = max(0,180-encounters.combat_grace())
    encounters.begin(p, "gauntlet", dict(row,level=level,limit_time=stats["seconds"]+allowance))
    p["quests"]["active"] = dict(gauntlet=mode, quest_index=scene, quest_level=level,
                                  start=out, stats=stats, token=s["seq"])
    return out


def finish(uid, active, packet, win):
    from QuestsHandlers import quests_handler as q
    p = q.db.get_player(uid)
    if not encounters.solo() or os.environ.get("IRE_EDITION_SOLO") != "1":
        return {"error_code":403}
    mode = active["gauntlet"]
    s = p["gauntlet"]
    route = s[str(mode)]
    run = route["run"]
    floor = run["floor"]
    out = dict(q._ok_base(),quest_index=active["quest_index"],quest_level=active["quest_level"],
               achieve_update_datas=[])
    if not win:
        if mode != RETURN: route.pop("run")
        route["note"] = "Fallen. " + ("Retry this chapter." if mode == RETURN else "Begin a new run.")
        out.update(dead_count=0,try_again_sec=0)
    else:
        # Preserve the five native objective bits. The client appends the
        # accepted draw serial (31 bits) and remaining life in thousandths.
        bits = packet.get("quest")
        used = packet.get("recovery_use_count",0)
        if (not isinstance(bits,list) or len(bits)!=46 or any(type(v) is not bool for v in bits)
                or type(used) is not int or not 0 <= used <= active["stats"]["flasks"]
                or packet.get("items_drop") or packet.get("summonedCompanions")):
            return {"error_code":9999}
        code = sum(int(v)<<k for k,v in enumerate(bits[5:]))
        hp = code>>31
        if not 1 <= hp <= 1000 or (code & 0x7fffffff) != active["token"]:
            return {"error_code":9997}
        gold, xp, items = _prize(mode,floor,active["stats"]["aura"])
        row = q.quests.get_exact(active["quest_index"],1)
        base = xp // 2
        bonuses = q.reward_skills.bonuses(packet,xp,base,active=active)
        if bonuses is None:
            return {"error_code":9999}
        if gold != base:
            bonuses = bonuses._replace(gold=bonuses.gold*2)
        bonus_xp = (bonuses.exp + q.subquest_exp(row,packet,xp)) * CLEAR_RATE
        gold, xp = gold * CLEAR_RATE, xp * CLEAR_RATE
        bonuses = bonuses._replace(gold=bonuses.gold * CLEAR_RATE)
        rank = q.quest_rank(row,dict(packet,quest=bits[:5]),0)
        prizes = [dict(inven_sn=0,item_index=i,item_type=q.util_item_type_num_for_index(i),item_count=n)
                  for i,n in items]
        # Only the repeatable material can roll Discovery, never the key.
        prizes.extend(q.discovery.rewards(bonuses.discovery_bp,{items[0][0]:items[0][1]}))
        grants = encounters.grant(uid,prizes)
        cur = q.db.adjust_currency(uid,gold=gold+bonuses.gold)
        out.update(clear_rank=rank,
                   get_exp=bonus_xp, reward_exp=xp, remain_exp=q._add_character_exp(uid,xp+bonus_xp),
                   get_gold=bonuses.gold, reward_gold=gold, remain_gold=cur["gold"],
                   get_bone=0, reward_bone=0, remain_bone=cur["bone"], get_first_clear_item=[],
                   get_items_drop=[], get_quest_Items=prizes, total_remain_items=grants,
                   is_new_clear=False, tutorial_index=0, shop_index=0)
        previous = route["best"]
        route["best"] = max(previous,floor)
        route["note"] = f"Cleared {floor}. Rewards added."
        if floor == LENGTH[mode]:
            route["wins"] += 1
            route["note"] = "Route complete! Rewards added."
            route.pop("run")
        else:
            if mode == RUSH: run.update(hp=min(1000,hp+100),flasks=run["flasks"]-used)
            if mode == ABYSS and floor%5 == 0: route["wins"] += 1
            run.update(floor=floor+1,stage=_draw(mode,floor+1,run))
        if mode == RETURN and previous < floor and floor%4 == 0:
            route["note"] = "Aura unlocked!  " + AURAS[floor//4]
    s["seq"] += 1
    encounters.end(p)
    return out
