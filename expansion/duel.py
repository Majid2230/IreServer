"""Deterministic single-player bouts. Only return JSON primitives in a save.

The enemy declares its next stance before the player commits. All feedback
and rules depend only on that saved state, so reopening never rerolls a tell.
The caller owns entry, record keeping, settlement and any training retries.
"""
from typing import NamedTuple


NAMES = ("Nera", "Gall", "Ishar", "Veska", "Kor", "Mara", "Oris")
CLASSES = ("Sword", "Gauntlets", "Lance", "Dual blades", "Hammer", "Katana", "Shield")
HERO_HP = 100
HEALTH = (104, 116, 120, 126, 144, 132, 154)


class Move(NamedTuple):
    hint: str
    power: int
    opening: str


# Quick strikes interrupt a windup. Sweeps catch dodges. Piercing strikes
# and crushing blows break guard. A steady guard prepares the next riposte.
MOVES = {
    "cut": Move("Blade at the hip. Guard the cut to earn a riposte.", 19, "guard"),
    "feint": Move("A false step. Strike first to interrupt the real cut.", 24, "strike"),
    "rush": Move("Shoulder drops. Dodge the rush to get behind the sword.", 32, "dodge"),
    "hooks": Move("Both fists rise. Guard the hooks or lose your charge.", 22, "guard"),
    "clinch": Move("Hands open for a throw. Dodge out of reach.", 30, "dodge"),
    "breath": Move("A deep breath restores health. Strike to stop it.", 0, "strike"),
    "point": Move("A low point pins your guard. Dodge past the lance.", 39, "dodge"),
    "sweep": Move("A wide sweep catches a dodge. Guard and riposte.", 23, "guard"),
    "brace": Move("Braced lance. Break it with a heavy blow or lantern light.", 18, "break"),
    "venom": Move("Green edges cross. Guard to keep the poison out.", 20, "guard"),
    "vanish": Move("A shadow falls behind you. Dodge the backstab.", 30, "dodge"),
    "vial": Move("An open vial. Strike now to knock the poison away.", 9, "strike"),
    "slam": Move("Hammer overhead. Dodge the blow before it breaks guard.", 42, "dodge"),
    "quake": Move("The hammer drags low. Guard the shockwave.", 25, "guard"),
    "forge": Move("A slow windup. Strike before the hammer gathers force.", 37, "strike"),
    "draw": Move("A thumb slips under the hilt. Guard the sudden draw.", 26, "guard"),
    "mark": Move("A curse takes shape. Strike to interrupt the chant.", 16, "strike"),
    "sheath": Move("A waiting blade. Heavy blows and light break the parry.", 28, "break"),
    "wall": Move("Shield locked. Heavy blows and light break the wall.", 8, "break"),
    "bash": Move("Shield turns sideways. Dodge the crushing bash.", 42, "dodge"),
    "return": Move("Blocked! The shield swings wide. Guard the counter.", 29, "guard"),
    "thrust": Move("Sword over shield. Guard the thrust to riposte.", 30, "guard"),
    "open": Move("An opening. Spend your charge or build up a lantern pool.", 0, "free"),
}

# The second sequence begins below half health. Oris also reacts to a
# blocked attack, entering his counter instead of following his usual order.
PATTERNS = (
    (("cut","feint","rush","open"), ("rush","cut","feint","cut")),
    (("hooks","clinch","breath","hooks"), ("clinch","hooks","hooks","breath")),
    (("point","sweep","brace","open"), ("brace","point","sweep","point")),
    (("venom","vanish","vial","open"), ("vial","venom","vanish","venom")),
    (("forge","quake","slam","open"), ("slam","forge","slam","quake")),
    (("draw","mark","sheath","open"), ("mark","draw","sheath","draw")),
    (("wall","thrust","bash","open"), ("bash","wall","thrust","wall")),
)


def start(rival, lantern):
    if type(rival) is not int or rival not in range(len(NAMES)) or type(lantern) is not bool:
        raise ValueError("Invalid rival or kit")
    return dict(rival=rival, lantern=lantern, turn=0, hp=HERO_HP, foe=HEALTH[rival],
                move=PATTERNS[rival][0][0], charge=0, pool=0, follow="",
                poison=0, curse=0, last="", result="")


def view(d):
    i = d["rival"]
    title = f"{NAMES[i]} / {CLASSES[i]}"
    lantern, pool, charge = d["lantern"], d["pool"], d["charge"]
    first = d["follow"] or ("Spark" if lantern else "Slash")
    if (lantern and 0 < pool < 3) or (not lantern and charge < 3):
        first += " +1"
    second = (f"Recall x{pool}" if pool else "Light pool") if lantern else f"Heavy +{charge}"
    actions = [first, second, "Guard", "Dodge"]
    kit = (f"Pool {pool}/3" if pool else "Lantern") if lantern else f"Sword {charge}/3"
    effect = " Poison" if d["poison"] else " Cursed" if d["curse"] else ""
    status = f"T{d['turn']+1} {kit}{effect}  {d['last']}".rstrip()
    if d["result"]:
        hint = "Victory" if d["result"] == "win" else "Defeat"
        status = f"{d['turn']} turns  {d['last']}"
    else:
        move = MOVES[d["move"]]
        hint = move.hint
        if move.opening == "break":
            hint = hint.split(".")[0] + (". Pool or recall breaks it." if lantern else ". Use a heavy blow to break it.")
        elif move.opening == "free":
            hint = ("An opening. A spark charges a lit pool. Recall for a pulse."
                    if lantern else "An opening. Slash to charge or spend it on a heavy blow.")
        elif d["move"] == "mark" and lantern:
            hint = "A curse takes shape. Strike or leave your pool alight."
        elif d["poison"] and move.opening == "dodge":
            hint = "Blades behind you! Dodge to escape and shake off poison."
    return title, status, hint, actions, d["hp"], HERO_HP, d["foe"], HEALTH[i]


def step(d, action):
    """One atomic round. 0 attack/follow-up, 1 kit, 2 guard, 3 dodge."""
    if type(action) is not int or action not in range(4):
        raise ValueError("Invalid duel action")
    if d["result"]:
        return d["result"]

    i = d["rival"]
    attack = d["move"]
    move = MOVES[attack]
    opening = move.opening
    follow = d["follow"]
    d["follow"] = ""
    damage, taken = 0, move.power
    matched = False
    light = d["lantern"]
    counter = False

    if action == 0:
        damage = 12 if light else 15
        if follow:
            damage += 15 if follow == "Riposte" else 10
        if opening == "strike":
            taken, matched = 0, True
        elif opening == "break":
            damage = 0
            counter = attack == "wall"
        if damage and light and d["pool"]:
            d["pool"] = min(3, d["pool"]+1)
        elif damage and not light:
            d["charge"] = min(3, d["charge"]+1)
    elif action == 1:
        if light:
            if d["pool"]:
                damage = 9 + 11*d["pool"]
                d["pool"] = 0
            else:
                d["pool"] = 1
                damage = 7
        else:
            damage = 14 + 10*d["charge"]
            d["charge"] = 0
        if opening == "break":
            damage += 8
            taken, matched = 0, True
    elif action == 2:
        if opening == "guard":
            damage, taken, matched = 6, 0, True
            d["follow"] = "Riposte"
        elif opening == "strike":
            taken //= 2
    elif opening == "dodge":
        damage, taken, matched = 5, 0, True
        d["follow"] = "Pursuit"
        d["poison"] = 0
    elif opening == "strike":
        taken //= 2

    # Light persists while defending and blunts Mara's curse. A recall
    # removes that protection, exchanging future pulses for one large hit.
    if d["pool"]:
        damage += 4
        if attack == "mark":
            taken, matched = 0, True
    if d["curse"]:
        damage = damage*2//3
        d["curse"] -= 1
    if d["poison"]:
        taken += 5
        d["poison"] -= 1
    if not matched:
        if attack in ("venom", "vial"):
            d["poison"] = 2
        elif attack == "mark":
            d["curse"] = 2
        elif attack == "hooks":
            d["charge"] = d["pool"] = 0
        elif attack == "breath":
            d["foe"] = min(HEALTH[i], d["foe"]+16)

    d["turn"] += 1
    d["foe"] = max(0, d["foe"]-damage)
    # A finishing hit stops the response. Stalling cannot earn a draw.
    if d["foe"] == 0:
        taken = 0
        d["result"] = "win"
    d["hp"] = max(0, d["hp"]-taken)
    if not d["hp"] or (d["turn"] >= 24 and not d["result"]):
        d["result"] = "loss"
    d["last"] = f"Hit {damage} Lost {taken}"
    if not d["result"]:
        phase = int(d["foe"]*2 <= HEALTH[i])
        pattern = PATTERNS[i][phase]
        d["move"] = "return" if counter else pattern[d["turn"] % len(pattern)]
    return d["result"]
