# ire_slop · standalone Android edition 68

[How we rebuilt the Unity client](reference/) · [Run the C# example](reference/example/) · [Inspect an APK](reference/README.md#inspect-a-release-apk)

This is an unofficial educational project by an Ire fan. It is not for sale. Rights in the original game and assets remain with their owners. Use your own copies of the original Android files.

Everything needed for play lives in a single APK. A private game service starts in the app process, so no external server, desktop computer, separate OBB installation or online account is needed during play. Startup uses Android's network permission to connect to a loopback address with a fresh per-process path. The character and the virtual $100 shop allowance for each 72-hour period are saved privately on the device. Removing the app or clearing its storage erases that progress. The developer menu, unlimited HP, test equipment and private shop controls are excluded from this build.

| Build target | Android requirement | How it runs |
| --- | --- | --- |
| `arm64-v8a` | Android 12 or later | ARM64 launcher and local service with a bundled ARMv7 Unity guest using Armbat |
| `armeabi-v7a` | Android 7 or later with 32-bit ARM support | Direct Unity player |
| `x86` | Android 7 or later with 32-bit x86 support | Direct Unity player for emulator testing |

Unity requests 60 FPS. Actual performance depends on the device, graphics driver, encounter and compatibility layer. The original engine remains 32-bit. Package verification cannot establish performance or compatibility on a specific phone.

## Edition 68

Install over the matching Edition 67 APK. Keep app storage intact to preserve the character and paid attempts.

* Read the boss’s motion. The expansion no longer marks incoming attacks with advance outlines, a separate sound, or closing sparks. The moving effect for a delayed ground attack appears in the last 680 ms. Live spells, damage effects, phase changes and trial objectives still appear.
* In Rift VI, six boss forms can use a quick return stroke on 12 selected attacks. The first windup takes 675–700 ms. The second hit follows the first by 500–540 ms before frame rounding. Both blows take the same aim and allow a parry. The first has no forced stagger or knockback. Roll sideways to leave the line of attack. These pairs stay out of joint attacks and scripted trials.
* Western Shadow in Rift VI moves faster between the two cuts of the jumping attack. The original damage events keep their normal playback speed. The modeled gap is 533–567 ms at 30, 45 and 60 FPS. This change leaves the original Depth III and NG+5 timings intact.
* A stationary double dodge can be tight with slow weapons. At low frame rates and high input delay, even an upgraded dodge can miss the second hit. Shards lengthen invulnerability but do not shorten recovery. A directional dodge remains the better option when there is space. Device lag and obstacles matter.

Run `bash controls/test_pairs.sh` on a prepared build to check the move selection, the side exits in open space, interrupted visibility and the timing at 24–120 FPS. Run `python3 controls/measure_timing.py` with and without `--stress` to check the returning bosses against the original player animations.

## Edition 67

Install the APK over the matching Edition 66 build and keep app storage intact. The update keeps paid fights and their loot. Start a fresh NG+5 mission to see the new roster.

* Chapters 1–7 feature new patrols and returning bosses. 5-11 still protects Aker and the finale still uses Kerr. Chapter 7 pairs Lyrius with Pale Shadow, gives Mot mounted and unmounted forms and features a Night and Lightning duo.
* Edition 67 introduced faster and delayed windups for returning bosses in Rift IV–VI. Edition 68 removes the closing sparks and changes the paired cut in Rift VI.
* NG+5 doubles chapter first-clear quantities. The final chapter gives two different Otherworldly Rift weapons, two different armour pieces and 30 Refined Amber. Finite and seal missions share two distinct prize categories. A seal mission pays its pair once on success.
* Penitence rotates every eight hours. The first victory pays 150,000 Gold and the rank-one prize is 20 Lesser Ambers by mail at rotation end. Repeat clears can improve your time and give no additional loot. Bridge of Despair resets every three days. Hunt seasons last seven days with daily opponents.

Run `python3 controls/measure_timing.py` and `python3 controls/measure_timing.py --stress` after preparing the build to check neutral dodge timing. These tests use the C# attack speeds and native animation events. They model contact onset and do not simulate overlapping bodies, camera occlusion or device-specific stalls.

The odds below are offline balance choices. The original client has no complete server drop tables. The APK includes no test saves or testing controls.

## Edition 66 Klaus offerings

Every World Boss or Rift victory has a **5% chance of one extra Adjudicator Klaus offering**. This includes repeat wins and fights against Klaus. The game rolls once per fight, even when you defeat multiple bosses. The bonus goes straight into your inventory, in addition to regular loot, break rewards and Rift Shards. Discovery cannot multiply it. A loss or an abandoned fight awards nothing.

The three guaranteed offerings are still available **once each**. You can earn a guaranteed offering and a random one on the same win.

| Offering | Guaranteed first victory | Clear this stage to summon Klaus |
| --- | --- | --- |
| Deep | A Lantern at Sea | 7-6 on NG |
| Deeper | Three Knocks | 7-6 on NG+2 |
| Deepest | The Unbarred Gate | 7-6 on NG+4 |

The 5% chance is shared equally among the Klaus summoning tiers you have unlocked. With two unlocked, each has a 2.5% chance per win. With all three, each has about a 1.67% chance. Before you unlock your first tier, you can collect Deep offerings and save them for later. The offerings do not skip the campaign requirements.

## Edition 65 Rift rewards

Every victory grants one stack of Rift Shards. The stack appears on the results screen and does not consume an ordinary drop. The card's depth sets the amount, including Kerr at Depth V.

| Rift | Shards per victory |
| --- | ---: |
| Deep (I) | 3 |
| Deeper (II) | 5 |
| Deepest (III) | 8 |
| IV | 14 |
| V | 17 |
| VI | 25 |

The stack replaces the loose shard rolls, extra Prelude shards and first-win shard. Discovery cannot multiply it. A Lantern at Sea costs three shards and returns three on a win. Losses and abandoned attempts award nothing. A new summon is still required after a win. A saved battle keeps its existing rolls, with any previously rolled Rift Shards counted toward the new payout.

Each fighter rolls one, two or three ordinary items independently at 40%, 45% and 15%. Two bosses can therefore award two to six ordinary items. Three can award three to nine. Clear bonuses, including the rare equipment roll, still occur once per fight. You still need to break parts to earn the separate carving rewards.

| Fight | Ordinary equipment by fighter |
| --- | --- |
| Deeper Lyrius | Pale drops the Pale Sword and Pale armour. Lyrius drops the Tarnished Sword, King's Sword and King's armour. Deep Lyrius fights alone. |
| The Drowned Three | Rifthound and Shadow Soldier each drop their own weapons. The Faint drops armour. |
| Lyrius and Dust | Lyrius has King's armour and the Tarnished Sword. Dust has Surge weapons. Pale has the Pale Sword and Pale armour. |
| Morgan the Pilgrim | Morgan drops his armour. Each Sunken Knight has Sunken armour and a chance at its armour fragment. |
| The Empty Throne | Crown has the Hollow Crown helm, cuirass and cuisses. Veil has the gauntlets and boots. |
| Mot | The rider has the Deathly Gauntlet, Lance, gloves and boots. The King has the Sword, Dual, crown, cuirass and cuisses. |

The victory screen recovers ordinary drops missed at the end of a multi-boss fight. Reconnecting reuses the saved rolls. Picking up two identical items or a matching carve credits the inventory once per item.

## Edition 64 Black Market and Forge

Each of the 12 Black Market offers can be bought once per character per rotation. A purchase removes that offer and leaves the other offers in order. Reopening the market or restarting the game keeps the remaining stock. The usual one-hour rotation or a 50-gem refresh restocks the market, even if all offers have sold. Upgrading an existing save carries over recorded purchases from the current rotation.

The S → S+ recipe for equipment that uses Amber now costs **3 S-rank Refined Ambers**. This applies to weapons, armour, rings, necklaces, bracelets and capes. Recipes using boss parts keep their existing part cost. Skill shards, Wound catalysts, gold, donor items and S+ → Otherworldly costs are unchanged.

## Edition 63 rewards and finish screens

| Exactly this many ordinary pickups | World Boss or Rift | Dungeon boss or Mot raid |
| --- | --- | --- |
| One | 40% | 60% |
| Two | 45% | 30% |
| Three | 15% | 10% |

A new World Boss or Rift encounter has five percentage points more chance of two ordinary pickups. The three-item chance stays at 15%. Starting in Edition 65 each Rift boss rolls independently. Timed bonuses, Discovery, break materials and special clear awards are separate. Saved attempts keep their original rolls.

The victory countdown now starts at one second. During that second nearby drops can finish collecting without the normal pickup delay. Drops still use the character’s pickup radius. Results reveal the reward cards together and shorten the victory and defeat banners. Revive choices, automatic retry deadlines and transfers between dungeon rooms keep their original timing.

## Edition 62 combat and progression

New bosses start their next approach sooner and vary the rhythm of longer combos. They can choose a counter to a repeated sidestep or retreat before the next attack begins. A committed strike keeps its collision shape, aim and parry rules. The original standard moves have minimum windups of 610 ms for melee and 700 ms for ranged attacks. The quick pairs in Edition 68 have separate timings above. Practice the timing by watching the windup and using the recovery after a long chain.

The Greater Falich tentacle attack now closes the first of five hits under the correct name. Normal Falich keeps four active windows. A redundant Witchdoll sound message is disabled and the working sound is retained. When a Faint chain or handle attack opens and closes between physics ticks, the client checks the actual closing pose against the hero and respects invulnerability.

Campaign victories across six cycles, World Bosses, Rifts, Lost Corridor runs, Bridge boss floors and Challenge boss rounds pay double clear gold. The game rounds the original gold bonus before doubling it. This change leaves XP, gems, regular loot rolls and non-boss Challenge rounds alone.

### Forge

**Compose** uses the following costs on both the item panel and the offline service. A weapon or armour piece uses the Amber in the table or the matching boss part. Each also uses one Wound catalyst. The first four steps below take a second MAX piece of the same category and rank.

| Promotion | Amber for regular gear | Parts for boss gear | Wound |
| --- | --- | --- | --- |
| C → B | 1 Lesser | 1 | 1 Fragment |
| B → A | 3 Amber | 3 | 1 Crystal |
| A → S | 6 Greater | 6 | 1 Blood |
| S → S+ | 3 Refined | 9 | 1 Tear |

D → C still takes two MAX pieces. Converting eligible normal S+ MAX gear to Otherworldly takes one main item, two Refined Ambers and one Tear. Gear tied to a boss also needs two of its parts. The source client identifies the conversion, but its matching recipe rows are missing. These material quantities are reconstructed.

Accessories and skill shards use four pieces at D and C. B and A upgrades use three pieces and 3 or 6 Amber respectively. S → S+ uses three pieces plus 3 Refined Ambers for accessories or 9 for skill shards. At S+ they take two pieces and two Refined Ambers. Three identical Otherworldly skill shards still make one Heroic shard.

**Hone and other upgrades**

* New eligible weapons start with about 60–80% of their **Hone bonus**. Base attack stays the same. Existing saves keep their rolls, including older weapons that were already full. Reinforce and Compose retain earned progress as a fraction of each new cap.
* Hone raises every unfinished bonus and charges only for the active pools. Each pool needs one matching material at D through B, two at A or S, or three at S+. For dual powers the panel can use a matching alternate if the first stack is short or locked. A finished weapon cannot spend more on Hone.
* Timed World Boss wins grant one additional matching material from the table below. The roll is saved when a paid fight begins during the bonus window. Ordinary gear drops and break rewards are independent.
* B-rank weapons and armour can feed an eligible A or higher target of the same category. Heroic S+ salvage grants 2, 4, 6, 8 or 13 Memory IV according to upgrade step. Exchange 100 for one Relic IV. Bonus Skills use ten steps with Wound ingredients and gems.

| Timed World Boss | Possible Hone material |
| --- | --- |
| Prowler | Physical Essence or Curse Orb |
| Lyrius | Night Essence |
| Dainn | Lightning Essence or Stun Orb |
| Bloodwed | Wind Essence or Burst Orb |
| Munin | Flame Essence or Poison Orb |

The client identifies the ingredients. The quantities and guaranteed timed bonus are reconstructed rules for offline play.

### Black Market

The Black Market displays 12 distinct offers per rotation. Upgrading a current six-offer rotation keeps the six original trades in order and adds six more without charging gems or resetting the countdown. Automatic rotation takes one hour. A manual refresh costs 50 gems and starts a fresh hour.

The 168 trades include bundles of three S+ Weapon Shards or three S+ Armour Shards for 350,000 gold. Each of the 18 new crafting parts is sold in bundles of three for 60, 90 or 120 Rift Shards at Depths IV, V and VI. Three of Mot’s Death Sigils cost 150 Rift Shards.

Each new rotation has a 0.5% chance to include one Heroic weapon or armour box. Both types are equally likely. Each costs 500 Rift Shards and yields a rank S item from the ordinary Heroic pool. Buying a box uses up its slot until the next refresh. The market excludes Heroic skill shards, higher-tier boxes, Hone Orbs and Refined Amber.

### Virtual purchases

The first successful virtual purchase starts a fixed 72-hour period with a total allowance of $100 per character. Later purchases keep the same reset time. The shop shows remaining credit and the countdown. On updating, any recorded spending in the active UTC day counts toward the first period starting at that day's midnight UTC. Older daily history was never stored. Item timers and gem purchases have separate limits.

### Timing checks

The attack simulation sampled 87,624 positions across 205 combinations of actor, grade and phase. The mean of those profiles' warning times fell from 0.902 seconds to 0.820 seconds. All 50,678 threatening samples allowed a safe roll endpoint in open space without relying on invulnerability. This check cannot predict obstacles, overlapping attackers or how timing feels on a particular device.

## Edition 61 combat fixes

* **Rector’s Shadow, Depth III.** The Shadow animation called 38 action names under a missing controller key. All 44 start and play events now resolve, including staff and orb contact, projectile chains and the phase change. The two follow-up actions use the Shadow’s own table. Damage rates come from dungeon Rector and scale with the Shadow’s stats.
* **Dust, Bridge of Despair floor 10.** In each of the five leagues, Dust had lightning power but no physical power. Nine direct hits now use the lightning stat with the original multipliers. Poison buildup and the Rift version of Dust are unchanged.
* **Munin’s Shadow and Destroyer’s Overwatch.** Reconnected three wind casts for Munin and restored missing arrival, phase and buff cues where the animations call them.
* **Other encounters.** Reconnected Dainn’s evade, Lyrius’s weapon and summon cues, the left and right Hellhound claws, Rector’s entry and Gohpa’s projectile impacts. Morgan’s opening hit in skill 3 uses its own collider. The three secondary hammer flashes have no damage because the hammer and floor are already active.

The [binding rules](overlay/expansion/combat_bindings.py) rebuild the Unity and service tables together. These are reconstructed bindings based on the supplied animations and related actors. The original server combat rules are unavailable.

The [APK check](controls/check_monster_actions.py) runs through the scene checker. It resolves 2,752 start and play events across 118 native combat profiles, checks follow-ups, contact volumes and effects, and requires a reachable direct hit with positive power before mitigation for every covered variant. Scripted allies, objectives and Bridge player doubles use other controllers or action tables. This check cannot prove that each attack connects during play. The ARM64 compatibility build was also tested in an Android 14 emulator with a temporary character.

## Campaign and Lost Corridor drops


New attempts use the rates below. Existing attempts keep their saved rolls. These are local balance choices. The client supplies the stage lists, while the original server weights remain unknown.

### Campaign enemies

An eligible stage places 1–4 Weapon or Armour Shards across ordinary enemies. The stage independently rolls a 10% chance of one Lesser Amber (20% in NG+5) and one chance at a weapon using the table below. The percentages apply to the entire stage. Pick up these items during the fight. There can be at most six pickups from ordinary enemies.

| Cycle | D | C | B | A |
| --- | --- | --- | --- | --- |
| NG | 5% | — | — | — |
| NG+ | — | 5% | 0.25% | — |
| NG+2 and NG+3 | — | 5% | 0.5% | — |
| NG+4 | — | 5% | 1% | — |
| NG+5 | — | 10% | 2% | 0.2% |

Each weapon comes from the current stage and cycle, at Normal rarity and the first upgrade step of its rank. A missing rank gives no weapon. Stages with ordinary enemies and no listed weapons can still give shards and Amber. Scripted, boss-only and respawning seal stages have no ordinary enemy loot. The boss roll is separate. If an enemy and the boss both give the same weapon, collecting the ordinary drop and winning the stage earns two separate copies.

### Lost Corridor

The three routes share the same equipment rank rules. Morgan, Eastern Advocate and Rector each keep their own gear pools. A boss still rolls one, two or three items at 60%, 30% and 10%. The table applies only when that roll awards equipment. Each piece uses the player's level at entry.

| Player level | D | C | B | A |
| --- | --- | --- | --- | --- |
| 1–30 | 80% | 20% | — | — |
| 31–66 | 55% | 35% | 10% | — |
| 67–120 | — | 65% | 30% | 5% |

Only D armour is listed for Rector at levels 1–30. His early armour drops stay 100% D. This change preserves material rolls, part breaks and the equipment category. Ordinary enemies carry 12 Amber units in the first room and 13 in the second, plus 4–6 Forge shards per room. Multiple units can share one pickup. Collect the drops to keep them. Each Sunken Knight separately rolls 40% armour, 50% two fragments or 10% two of the highest available Amber tier. Each Chaplain rolls 65% two Rector fragments or 35% two of the highest available Amber tier. Campaign weapon rolls never apply here.

## Campaign and boss rewards

The campaign pause menu has no instant win or stage skip. New solo attempts share one boss roll per stage through NG+4, then draw two categories in NG+5. The prologue and 7-6 follow their own scripts. On the nine seal stages, the saved item roll is paid once on victory. Respawning guards carry no loot. Destroying the seals without killing a guard gives the same odds. In other stages only the designated boss can carry the stage roll. Each eligible item of the rolled rank has equal odds. The original server weights are unavailable, so the following rates are local choices.

| Cycle | D | C | B | A | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| NG | 60% | 10% | 0% | 0% | 30% |
| NG+ | 50% | 20% | 5% | 0% | 25% |
| NG+2 | 40% | 25% | 15% | 0% | 20% |
| NG+3 | 30% | 30% | 15% | 5% | 20% |
| NG+4 | 0% | 40% | 30% | 10% | 20% |
| NG+5 | 0% | 70% | 60% | 30% | 40% |

The NG+5 row shows the chance that each category appears in a pair. The six possible pairs are C+B (35%), C+A (15%), B+A (10%), C+Other (20%), B+Other (15%) and A+Other (5%). Each category draws only from that stage’s list.

The other outcome selects one listed material or offering, or gives no item on stages with only equipment. If the top rank is missing, its share goes to the next available lower rank. In 5-11 the rescue target never holds the drop. A successful clear credits a missed boss pickup once. Map chests still require opening and award Gold Ore. Saved rolls, chapter rewards and Discovery remain separate.

See the [current pickup odds](#edition-63-rewards-and-finish-screens) for boss encounters.

### Lost Corridor and the Codex

Eastern Advocate now has the D-rank Night Tachi through player level 66. This is a local correction inferred from the higher ranks and weapon families. Morgan keeps his Night Hammer. After a successful dungeon clear, any missing part of the saved boss roll is credited once. Only reported pickups can pay chests or breaks. The client tracks breaks before the recorder merges identical fragment IDs, so a picked-up fragment and a missed boss roll with the same ID can both be credited.

The Codex keeps all 495 earlier milestones and adds 160 across 31 new pages. The nine permanent buffs still end at 450 points. Later claims award gems. Legendary variants and classic accessories count toward their families without changing the forge, crafting recipes or bonus rolls. Missing-item previews use currently obtainable gear. Old items still qualify for claims.

The Warrior's Cloak page accepts the starter grant recorded in the save, including after the cloak has been sold. The game never returns an item to inventory for a Codex claim.

### Other Edition 58 changes

* The nine seal stages are 2-7, 3-2, 3-9, 4-3, 4-8, 4-13, 5-6, 6-2 and 7-2. Chests, Discovery and chapter prizes still count separately from the stage roll.
* NG+5 has its own chapter prizes. The three introductory Deep Rift encounters now consume summon materials.
* The original Bridge of Despair format returns. Challenges replaces Crossroads and keeps Boss Rush, Endless Abyss, Nightmare and NG+ March. Each Challenge fight allows one free revive at 50% HP.
* Android controller support includes DualSense input on the ARM64 compatibility build. The virtual shop allowance resets at 00:00 UTC.

## Edition 57 changes

* Regular attacks use full power again in every campaign cycle. Enemies and bosses have 60% more HP in campaign stages, including NG+ through NG+5. The prologue, scripted invulnerable actors, allies and objectives are excluded. The same equipment can still defeat low-level opponents in a single hit.
* At spawn, Rift bosses gain 50% HP in Deep, 30% in Deeper and 20% in Deepest and Depths IV–VI. The increase applies once per actor and leaves the underlying monster record intact. It also covers grouped bosses and both Mot bodies.
* Rift weapon and armor ranks now favor lower grades among the available versions of the same item and rarity. On the first draw the three-rank split is 60% / 30% / 10% and the two-rank split is 70% / 30%, low to high. These are local odds. Fixed-rank rewards, the chance of drawing gear, rarity rolls and existing saved attempts are preserved.
* Added 62 attacks across 31 custom boss forms. The longest new final-phase combos span four strikes in IV, five in V and six in VI. Crown and Veil each stay at four strikes to leave time for the handoff. Eleven bosses gain additional delayed terrain effects. The original warning shapes were removed in Edition 68. A break or phase change clears the active hazard.

## Previous rules in Edition 56

* Edition 56 used 60%, 30% and 10% across all four encounter types. See the Edition 58 rates above for the updated World Boss and Rift odds.
* In the forge, D MAX gear needs only its matching-grade donor. From C MAX onward, use the appropriate World Boss Wound and a matching Amber or a part from the item's family. A C MAX Rifthound Sword takes a C MAX weapon, a Rifthound's Horn and a Wound Fragment. Accessories, capes and socket shards keep all original donor counts and fit the four visible slots. Their Amber costs start at B. Exact costs are reconstructed. The generator and the Unity bundle builder share `overlay/expansion/composition.py`.
* Regular campaign strikes from overpowered weapons scale more gently during New Game, NG+ and NG+2. The reference uses each of the seven starter weapon families and the stage level. Crit and equipment modifiers still matter. Skills, special attacks, later cycles, Rifts and enemy damage keep their prior tuning. Inventory stats are unchanged.

## Edition 55 changes

* Positive direct hits below one damage now survive rounding in both directions for local PvE. Incoming damage is finalized after equipment. The player calculation keeps the later encounter modifiers. Blocks, parries, dodges, immunity, periodic effects and zero-power actions keep their normal rules.
* Nine early mini-boss variants reused across eight first-cycle maps get a bounded correction when armour absorbs most of the hit. Existing regular enemy tuning and the later campaign cycles keep their damage curves.
* If a player melee box opens and closes without a physics tick, the normal end event checks its closing pose against actual hostile capsules. Normal physics samples, interrupted swings and the original per-swing victim list stay intact.
* Combat setup prepares the equipped relics and a spare campaign enemy gauge. Campaign hits skip the expansion boss journal lookup. On the ARM64 compatibility build, ordinary enemies use native death and decay animations and ordinary scenery keeps its break effect without generating a pile of physical fragments. Bosses, bombs and pickup objects keep their own logic.

## Edition 54 changes

* Selling reports every changed stack and every removed serial back to the inventory screen. You can sell consecutive batches without reloading. A rejected sale changes neither gold nor inventory.
* Edition 54 used a 5% equipment chance on gear rolls in map chests. Edition 58 supersedes this rule for new fights.
* The Dual 1-3 finisher now dispatches the intended hit start at 45.9% of its animation, with its original end at 61%.
* Combat labels on monsters, bosses, allies and the player show positive fractions below one as <1. A real zero stays zero. This formatting leaves defensive windows and collision timing intact.

## Edition 53 changes

* Ordinary weapon and armour appraisals now award the first available upgrade step of the rolled rank and rarity. Single-step variants can still be fully upgraded. Appraisals exclude two NPC costume groups. Existing gear and explicit prizes keep their properties.
* When original odds were unavailable, the local edition previously gave equal weight to each eligible item. That made rare pools grow with the number of variants. The free Forge now has a 3% special pool, Fortune Pouch and Hallow Pumpkin each have a 10% S+ pool, and Deathly boxes roll 96% Otherworldly, 3% Heroic and 1% Legendary. Two 100-gold test offers have been retired.
* Fresh first-cycle runs on 4-4, 4-5, 4-6, 4-13, 5-3, 5-9, 6-1, 6-2, 6-4, 6-6, 7-1, 7-2 and 7-3 use stronger versions of 102 ordinary enemies and 16 stage leaders. The actor models, actions, elements and weaknesses remain the same. Existing attempts retain their old lineup.
* Ordinary unblocked enemy strikes in first-cycle normal campaign fights retain fractional damage through armour. They gain 15% before later modifiers, or more against heavy armour to retain at least 20% of the move’s power at the defence step. The multiplier is limited to 4×. A positive eligible strike costs at least 1 HP. This damage formula excludes bosses, guards, evades, damage-over-time, story scenes, Gauntlet, NG+ and other modes. The quest HUD displays <1 for any remaining positive damage below one point.
* The player skips effect-list snapshots for actors without effects, skips idle trail updates after the final clear, reuses combat references and avoids repeated forced collections on model changes. Animation timing, hit volumes, resolution and the 60 FPS target are unchanged.

## Upgrading an existing installation

Install the matching updated APK **over** your existing app. Keep the same signing key, application ID and Android user. Leave app storage intact. Edition 52 corrects campaign enemy assignments, including the nine ordinary lions and single Nir in 5-4. It also clarifies the 5-11 rescue and protects Lyrius from the other boss’s scripted death on NG+5. Re-entering an affected stage also repairs saved enemy assignments while preserving the attempt, drops and progress. If Android refuses the update, check the signing certificate and package before making changes to your installation.

The original launcher artwork and adaptive icon are retained. The original combat guides use Unity’s dialog completion callbacks again. Muting boss messages no longer dismisses tutorial prompts. The opening enemy lineup and first-clear requirements are unchanged.

The Pilgrim (1-5), Pillar of Strife (2-7) and Road to Perdition (3-1) require two Morgan records in the first campaign cycle. The new catalog supplies both at the level of their first encounter. The [scene check](controls/check_scenes.py) compares the packaged Unity scenes, spawners, gear, event chains and catalog after each build. It also reads the nested Unity guest in the ARM64 package.

## Build on an Apple silicon Mac

Start in a clean Edition 48 checkout with this folder at `standalone/`. Use a path without spaces and keep the original line endings. The build verifies the base files with SHA-256. Use Python 3.12, Docker, curl, unzip and a JDK 8 with `JAVA_HOME` set. Set `ANDROID_SDK_ROOT` to a local Android SDK with platform 28 and Build Tools 29.0.3 and 36.0.0. Set `AAPT2` if your current aapt2 binary lives elsewhere. The legacy tools provide the D8 and APK signer JARs. The ARM64 host build downloads a separate Corretto 17 toolchain, Android 36 API, Kotlin compiler and D8.

The catalog and transport checks only need Python and the base files.

```sh
cd standalone
python3.12 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
bash build.sh check
```

For Android builds place your original files in `standalone/inputs/`. Extract the APK and OBB intact from the Android package. The scripts also read `solo/client.apk` and `solo/sha256.json` from the Edition 48 root.

| Local input | Required SHA-256 |
| --- | --- |
| `com.tenbirds.ire.apk` | `a9b35c16b458a0fee14722ba1cdfedb5ae01a93d3be8528d6a5fd081cc60af3f` |
| `main.132.com.tenbirds.ire.obb` | `a2745b72c729911707d2a30b9679f356e2b5a79f81d13cced0b6892f565d6415` |

Choose a target. The ARM64 build also constructs the ARMv7 guest. Reserve several gigabytes of free space for temporary packages and downloads. Run the commands with ordinary Python assertions enabled.

```sh
bash build.sh arm64-v8a
# Other targets
bash build.sh armeabi-v7a
bash build.sh x86
bash build.sh all
```

Use the matching final file under `android/ire_slop-68-<ABI>.apk`. The build creates a private key and password in the ignored `.signing/` directory on first use. Keep both private and back them up securely if you plan to install updates. Android requires a matching signer for an in-place update. Each fresh signing identity produces different APK hashes. Never install the internal guest separately.

## Rebuild details

* `prepare.py` reads the exact Edition 48 files in `base-files.json`. It restores 16 original table inputs from `tools/base8/DB_Data`, uses the revision 8 bundles and applies `overlay/`. This excludes the old admin handler, grants page, practice classes and previously generated map and tables. Edit the overlay to change game logic. The build replaces only its generated `src/` and `baked68/` trees.
* `src/tools/build_expansion.py` regenerates the active tables, inventory exports, Unity bundles and scene map. `backend/pack.py` assembles an allowlisted data archive and gets the packet compatibility constant from the existing base implementation. The runtime package contains no personal profiles, developer console or signing material. See [local game logic](backend/README.md).
* `inputs.py` verifies the original files and extracts the game's assembly references and matching player libraries locally. It fetches Mono.Cecil 0.11.5 from NuGet. `controls/build.sh` compiles the managed client with Mono in an isolated Docker container, then checks the resulting methods for private features and tests incoming campaign damage, the original HP application, pause and finisher paths.
* `runtime/acquire.py` fetches pinned Chaquopy components. `runtime/build.py` packages CPython 3.11, the local game logic, the startup service and the loading screen. `android/assemble.py` includes the supplied data and verifies the direct APK.
* For ARM64, `port/upstream.py` downloads the [pinned Armbat source](https://github.com/dima-xd/armbat/tree/2ca9fbd60a58bf358d705dccea7377bdeb2b20bb). `port/deps-build/runtime.py` checks the [official 0.2.1 release](https://github.com/dima-xd/armbat/releases/tag/v0.2.1) and extracts the runtime, platform shim and notices. `port/guest.py` signs the private game. The host build regenerates its source and guest digest from these inputs. `port/assemble_host.py` combines both layers, checks the embedded game and verifies the resulting APK. See [host dependencies](port/deps-build/README.md) and the [license](port/host/ARMBAT-LICENSE) and [notice](port/host/ARMBAT-NOTICE).

## Focused checks

After a successful build, run `bash controls/tests.sh` to check equipment, progression, shop limits, saves and the absence of test controls. The Mono cross-check runs when the Docker image is available. Some tests deliberately submit invalid requests and produce error logs. Check the final unittest result. The catalog and transport tests use disposable saves.

```sh
python3 -B backend/check_package.py android/ire_slop-68-arm64-v8a.apk
python3 -B controls/check_scenes.py android/ire_slop-68-arm64-v8a.apk baked68/expansion/Map.cs
python3 -B controls/check_campaign.py android/ire_slop-68-arm64-v8a.apk
```

The campaign check loads all 379 stage and cycle combinations through the packaged backend. It checks enemy roles against the serialized Unity prefabs, verifies that ordinary enemies can lose HP under the damage formula, and checks scripted encounter actions and seal bindings. It simulates victory reports to verify clear ranks. For a real gameplay check, launch the resulting package offline, create a character, enter combat, check the pause screen and damage, then close and reopen it to check save persistence. Measure frame timing during actual combat separately.

To check an upgrade from Edition 67 to 68 or a supported earlier pair, supply the two trusted, signed APKs for one architecture. The test runs their packaged Python services in separate processes with temporary profiles. It compares the saved attempts and rewards across the prologue and all six cycles, including retries after a revive and already cleared stages.

```sh
python3 -B controls/test_campaign_upgrade.py android/ire_slop-67-arm64-v8a.apk android/ire_slop-68-arm64-v8a.apk
python3 -B controls/test_corridor_upgrade.py android/ire_slop-67-arm64-v8a.apk android/ire_slop-68-arm64-v8a.apk
python3 -B controls/test_rift_upgrade.py android/ire_slop-67-arm64-v8a.apk android/ire_slop-68-arm64-v8a.apk
```

The Rift upgrade test resumes a paid save for each of the 50 Rift cards, then plays a new victory through the packaged service on each card. It checks shard counts, missed pickups and repeated claims. It also checks successful and unsuccessful Klaus rolls on all 50 Rift cards and 197 World Boss grades.

The Lost Corridor upgrade test opens 60 paid attempts in Edition 67 and resumes them in Edition 68. It checks all 20 grades of each route, compares each room with the paid roll and checks the gem balance. It then verifies missed boss pickups on victory and rejects a second claim.
