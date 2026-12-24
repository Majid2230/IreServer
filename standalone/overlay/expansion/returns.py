"""Return engagements. Bind supplied spawners and the matching native AI by name."""
from copy import deepcopy
from typing import NamedTuple
from . import bosses


class Return(NamedTuple):
    name: str
    model: int
    scene: int
    rating: int
    hp: int
    power: int
    weak: str
    ailment: str
    clue: str


# Native patterns are keyed by Resource/Name, not the visible localized name.
# Card IDs stay stable even when an encounter moves out of rotation.
ROSTER = {
 (4,5): Return("Rifthound",179006,175000,178,965000,47600,"Wind","Weak","Its howl is answered from the water."),
 (4,6): Return("Shadow Soldier",179016,175001,176,1005000,31300,"Fire","Explosion","The tide has washed the poison from his blade into the sand."),
 (4,7): Return("The Faint",179026,175002,178,1038000,32600,"Electronic","Poison","Only the shadow of the knight survived the crossing."),
 (4,10): Return("Adjudicator Klaus",179122,175050,182,1130000,36600,"Wind","Poison","Frost creeps along the flooded quay."),
 (4,11): Return("Dainn",179600,175206,179,1060000,33100,"Wind","Weak","Watch the axe head. Dodge across its arc."),
 (4,12): Return("Bloodwed",179650,175000,181,1105000,35200,"Fire","Stun","Wait out the last sweep before closing in."),
 (5,13): Return("Kerr the Breaker",19650,175206,192,1460000,40600,"Electronic","Poison","Bring lightning. Break the seals to forge Mythical jewels."),
 (5,5): Return("Lyrius the Spared",179036,175103,190,1200000,38000,"Darkness","Weak","The pale shadow of the son answers the king."),
 (5,6): Return("Dust",179046,175104,190,1320000,39900,"Fire","Stun","The foundry wakes under a shell of hammered brass."),
 (5,7): Return("The Gatekeeper",179056,175105,192,1420000,40700,"Wind","Poison","The gate opens into a furnace."),
 (5,11): Return("Adjudicator Klaus",179122,175150,191,1390000,39800,"Wind","Poison","His sentence falls like winter on the forge."),
 (5,12): Return("Morgan the Pilgrim",19551,175206,193,1500000,41200,"Darkness","Weak","Separate the two Sunken Knights. Watch for the faster hammer."),
 (6,5): Return("Vidar the Spartoi",179066,175206,198,1660000,37900,"Electronic","Poison","Vidar rises beneath a sky without stars."),
 (6,6): Return("Destroyer's Overwatch",179076,175207,199,1680000,38700,"Fire","Explosion","The eye of the storm has opened a second time."),
 (6,7): Return("Western Shadow",179086,175208,200,1702000,35700,"Defense","Explosion","The western blade drinks the last light of day."),
 (6,8): Return("Mot, King of the Dead",179905,750000,211,1660000,46200,"Defense","Stun","Break the rider. The king beneath the armor must fall as well."),
}
SUN = 175504
DAINN, BLOODWED, KERR, MORGAN = 175311, 175312, 175313, 175412
# These IDs belong only to this room. Their spawners join the same Mother.
GUARDS = (("ab1ce8dc-5983-43c1-a8ba-b1ea73f091ea",183592,16500),
          ("7b1c8a95-2c87-4b46-b620-589a91bd86da",183593,16600))
MOT=175508
KING=175405
RIDER=183590
SON=183591
MOT_ROOM='GuildRaid_Sasin_01'
NATIVE_EXTRA = {KING: ("Shadow",SON), MOT: ("[Boss] HorseRider",RIDER)}
# Card display order. Stable indices keep existing paid summons and records.
ORDER={4:(0,1,2,11,3,12,4,10,5), 5:(0,1,2,3,4,11,7,5,13,12), 6:(0,1,2,3,5,6,7,4,8)}


def actor(d,p):
    if (d,p)==(5,13): return 183513  # Keep the original Kerr portrait and actor.
    return 183500 + 20*(d-4) + p


# A shared room has one payment and clear, with a separate native
# controller, hitbox, equipment family and carving material per member.
PACK = 175305
PARTIES = {(4,5):(5,6,7), (5,5):(5,6)}
WINGS = {(d,p):leader for (d,leader),members in PARTIES.items() for p in members[1:]}
TITLES = {PACK: "The Drowned Three", KING: "Lyrius & Dust"}
CLUES = {PACK: "Rifthound, Shadow Soldier and the Faint. Split the pack.",
         KING: "Dust guards Lyrius. Watch for the king's shadow."}
SPAWNS = {
    PACK: (("a83fbf33-6628-46c1-8e61-382334aacc26",actor(4,6),179016),
           ("c86384a7-6ab6-42f0-90c9-c6e7b09efb1c",actor(4,7),179026)),
    KING: (("777029e5-5416-4bee-8e4f-e79be546f6c2",actor(5,6),179046),),
    MORGAN: GUARDS,
    bosses.THRONE: (("0c11e25c-bcd7-489b-b0df-7bb6f0633b10",bosses.VEIL,bosses.VEIL_SPEC.model),),
}


def members(d,p):
    return PARTIES.get((d,p),(p,))


def apply(tables,csvs):
    db={int(v['Index']):v for v in csvs["Monster"]}
    native={v['Index']:v for v in tables["Monster"]}
    def add(ident, spec, d, p):
        base=db[spec.model]
        source=native[spec.model]
        power=spec.power
        fraction=int(base["ElementPower"])/(int(base["ElementPower"])+int(base["AttackPower"]))
        element=base["ElementType"]
        status=base["AbnormalType"]
        if (d,p)==(6,7):
            element="Darkness"
        power_e=round(power*fraction)
        depth_step=min(14,max(0,(spec.rating-173)//2))
        enc=bosses.Encounter(spec.model,spec.scene,spec.name,spec.clue,spec.hp,power-power_e,
                             power_e,element,status,spec.weak,spec.ailment)
        values=bosses._stats(enc,depth_step,spec.rating,False)
        values['GroggyResist']=round(spec.hp*(.49 if d==4 else .53 if d==5 else .59))
        if ident==SON:values["GroggyResist"]=0
        if status=="None":values['AbnormalPower']=0
        if d==6:
            # Interpolate the three challengers between the Astronomer and
            # the Sun. Mot's combined 2,565,000 HP covers both bodies.
            if p != 8:
                for key in bosses._RESIST.values():
                    if key == bosses._RESIST[spec.weak]:
                        values[key] = 25240 + 120*(p-4)
                    elif values[key] > 40000:
                        values[key] = 51410 + 117*(p-4)
        row=deepcopy(source)
        row.update(Index=ident,Localize=str(ident),ElementType=bosses._ELEMENTS[element])
        record=dict(base,Index=str(ident),Localize=str(ident),ElementType=element)
        for k,v in values.items():
            target=row if k in row else row["Ability"]
            target[k]=type(target[k])(v)
            record[k]=str(v)
        assert ident not in native
        tables["Monster"].append(row)
        if ident==actor(5,13):
            # The finale stage had no harvest table. Rift break slots
            # each carry a seal from the server's explicit part packet.
            for i in (1,2,3):
                record[f"Parts{i}DropIndex"]=db[179600][f"Parts{i}DropIndex"]
                record[f"Parts{i}DropLoopCount"]="1"
        csvs["Monster"].append(record)
        for dest in tables,csvs:
            dest["Localize_EN"].append(dict(Keyword=str(ident),Name=spec.name,Contents=spec.clue,Tooltip=spec.clue))
    for (d,p),spec in ROSTER.items():
        if (d,p) in WINGS:
            # Support fighters keep their own native patterns and power.
            # Scale groggy resistance along with their reduced health.
            spec=spec._replace(hp=spec.hp//2)
        add(actor(d,p),spec,d,p)
    m = ROSTER[5,12]
    for _,ident,model in GUARDS:
        add(ident,m._replace(model=model,name="Sunken Knight ("+("Sword" if model==16500 else "Polearm")+")",
                             hp=m.hp//2,weak="Fire",ailment="Poison"),5,12)
        # Allied with the Pilgrim even though campaign knights are Nightmare.
        row=tables["Monster"][-1]
        ref=next(t for t in tables["Monster"] if t["Index"]==actor(5,12))
        row["Tribe"]=ref["Tribe"]
        row["Ability"]["AbnormalPower"]=0
        csvs["Monster"][-1].update(Tribe=db[m.model]["Tribe"],AbnormalPower="0")
    add(RIDER, ROSTER[6,8]._replace(model=179902,name="Mot, the Pale Rider",hp=905000,
                                   weak="Fire",ailment="Explosion",power=44300),6,8)
    add(SON, ROSTER[5,5]._replace(model=179037,name="Pale Shadow of the Son",hp=262000,
                                  weak="Fire",ailment="Explosion",power=21400),5,5)
