# ire_slop · standalone Android edition 106

[How we rebuilt the Unity client](reference/) · [Run the C# example](reference/example/) · [Inspect an APK](reference/README.md#inspect-a-release-apk)

This is an unofficial educational project by an Ire fan. It is not for sale. Rights in the original game and assets remain with their owners. Use your own copies of the original Android files.

Everything needed for play lives in a single APK. A private game service starts in the app process, so no external server, desktop computer, separate OBB installation or online account is needed during play. Startup uses Android's network permission to connect to a loopback address with a fresh per-process path. The character and the cumulative virtual shop balance are saved privately on the device. Removing the app or clearing its storage erases that progress. The developer menu, unlimited HP, test equipment and private shop controls are excluded from this build.

| Build target | Android requirement | How it runs |
| --- | --- | --- |
| `arm64-v8a` | Android 12 or later | ARM64 launcher and local service with a bundled ARMv7 Unity guest using Armbat |
| `armeabi-v7a` | Android 7 or later with 32-bit ARM support | Direct Unity player |
| `x86` | Android 7 or later with 32-bit x86 support | Direct Unity player for emulator testing |

Unity requests 60 FPS. Actual performance depends on the device, graphics driver, encounter and compatibility layer. The original engine remains 32-bit. Package verification cannot establish performance or compatibility on a specific phone.

## Edition 106

Mythical accessories now have four bonus skills. Chaos accessories and S+ Chaos armour have five. Lower ranks of Chaos armour can roll up to five. On Chaos accessories the fourth bonus remains a utility skill and the fifth follows the accessory type. Existing rolls, paid previews and invested points carry over.

New accessory bonuses follow their slot. Rings focus on attacks, necklaces on defence and recovery, bracelets on status effects and critical hits, and cloaks on movement, dodging, stamina, Poise and Collect Drops. Farming bracelets and shards keep their built-in effects. Weapon rolls and armour skill choices stay the same.

The Forge can combine unlocked Feronia stacks. Use 700 Shreds for a cloak box or 300 Splinters for an accessory box. Each costs 520 gold. Select the box in Harvest and choose Appraise.

## Edition 105

Relic V now gives 75% Legendary, 20% Mythical and 5% Chaos equipment. The odds apply when you open the chest, including ones already in your bag. Relic VI and VII keep their previous odds. Install over the same APK type to keep your save.

## Edition 104

The Forge now counts matching Memories across unlocked stacks. It recognizes numeric IDs saved as text and accepts older victories recorded in the Rift journal. If a Relic needs a first clear, the message names the required depth.

See [Disassembly](#disassembly) for the new weapon and armour payouts, including lower ranks. Install over the same APK type to keep your character. The ARM64 build uses version code 305 and the ARMv7 and x86 builds use 304.

## Edition 103

Evading a new boss attack now fills the Devastate gauge by 20 points, the same amount as an original enemy attack. A dodge must avoid actual contact during its invulnerable frames. The full dodge window counts, including time added by Evade shards. Overlapping custom attacks award one increase per dodge. Perfect counters and equipment effects keep their own timing.

This build includes Edition 102 Rift Auto Play. Install over the matching build to keep your character. ARM64 uses version code 300. ARMv7 and x86 use 299.

## Edition 102

Keep Echo Auto Play on through a Rift victory to fight that same Rift again. The results screen shows the entry cost and a five-second countdown. Tap Stop or leave the results screen to cancel. Each new fight uses the usual offering or Rift Shards. Auto Play never uses gems, Echo Replay charges or additional summoned friends.

A loss ends the chain. After a win, Auto Play returns to the Rifts when the required key or shards run out, the Echo timer expires or inventory fills up. Rewards from the last win count toward the next entry.

Install over the matching build to keep your character. ARM64 uses version code 295. ARMv7 and x86 use 294.

## Edition 101

[Level-up packages I through XI](reference/level-up-packages.md) now contain accessory boxes, skill shard boxes and crafting materials. From level 36 they also include Memories. The level-up packs no longer grant XP scrolls. Gems, gold sacks, Bone Shards, Mileage, virtual prices and level windows stay the same. Previously purchased packs stay claimed, and scrolls already earned remain in inventory.

Level 65 can still buy both IV and V if unclaimed. The S+ accessory boxes use the standard pool of Normal, Otherworldly and Heroic accessories. At level 150 the pack includes 50 Memory V. Together with 50 from the Guild Supply milestone, that covers one Relic V after the required Rift V win.

Install over the matching build to keep your character. ARM64 uses version code 290. ARMv7 and x86 use 289.

## Edition 100

Install over the matching build to keep your character. ARM64 uses version code 285. ARMv7 and x86 use 284.

Level-up packages extend through level 150. Former weekly deals reset every two days and monthly deals reset on Monday, all at midnight UTC. The three daily delivery passes still run for 30 days. The Black Market keeps its own hourly rotation.

New World Boss fights award two Wound materials per successful roll. In the Forge, combine five Blood of the Wound and 4,000 gold for one Tear of the Wound.

## Edition 99

Install over the matching build to keep the character. ARM64 uses version code 280. ARMv7 and x86 use 279.

The ATK line before a fight now pairs the damage recommendation with the boss’s most effective status when there is a clear pick. For example, Klaus shows **Wind, Poison**. The recommendation follows the selected grade and Rift depth. The Empty Throne keeps both damage types for its two targets. The layout and DEF line stay the same.

## Edition 98

Install over your current build to keep the character. ARM64 uses version code 275. ARMv7 and x86 use 274.

### Bounty skill shards

Open **Battle → World Boss → Bounties**. Starting at grade 5, each win adds one random skill shard directly to inventory. The Bounties screen and the Echo Replay preview show the current odds. Manual clears and Echo Replay use the same odds for the grade you fought. Grades 1–4 keep their existing rewards.

| Grade | B | A | S | Normal S+ | Otherworldly S+ |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5–8 | 80% | 20% | — | — | — |
| 9–10 | 40% | 50% | 10% | — | — |
| 11 | — | 70% | 25% | 5% | — |
| 12 | — | 40% | 45% | 13% | 2% |

Amber, Spalls, other drops, clear limits and the First Hunter's one-time mail stay the same. Compose three matching Otherworldly skill shards with 30,000 gold to make one Heroic shard.

## Edition 97

Install over the same Android build type. ARM64 uses version code 270. ARMv7 and x86 use 269.

### Bounties

Open **Battle**, select a World Boss statue, then choose **Bounties**. Grade 12 is **The First Hunter**, a level 216 boss recommended for level 150 players. Bring Lightning or Night damage and Burst. Night resistance helps against his elemental attacks. The 12-minute fight has three phases and one more attack choice per phase. His HP rises from 5,630,000 to 6,250,000, combined attack from 88,000 to 90,000 and stability from 90,500 to 104,000.

| Win | Rewards |
| --- | --- |
| Every grade 12 clear, including eligible Echo replays | 500,000 gold and 150,000 XP before bonuses or the level cap, 5 Refined Amber, 30 Rift Shards, 10 Memory VI and 5 Memory VII |
| First manual grade 12 win since installing Edition 97 | Two extra inbox gifts with 1,000 gems and 50 Memory VII |

An earlier clear still counts for Echo eligibility. It does not use the new inbox reward. Lowering and raising the grade never refreshes that prize. Manual clears and Echo share the three wins at the final grade. Gear drops, break rewards and Relic depth requirements still apply.

### Rift IV to VI

The 16 custom fighters across 15 rooms deal more damage on swings with at least half a second of windup. The increase tapers for hits that were already strong and is smaller during long combinations. Fast follow-ups, signature attacks, timing, parries and hit protection stay the same. Returning bosses, the three expansion World Bosses and bounty grades 1–11 keep their Edition 96 balance. Endless Abyss still scales beyond floor 15.

## Edition 96

Install over the same Android build type to keep your save. ARM64 uses version code 265. ARMv7 and x86 use 264. Finish the campaign to open **Challenges** at camp.

All four routes change together every 72 hours. Stages 1–5 are Medium, 6–10 are Endgame and 11–15 are Extreme. Open **Rewards** to see the milestones, the exclusive item and your progress toward a guaranteed drop. The encounter preview shows enemies, weaknesses, arena rules, carried supplies and the locked reward. Closing the app, retiring or losing a fight preserves the draw. A battle in progress at reset keeps its old payout until it ends or expires.

| Route | How to play | Exclusive Legendary equipment |
| --- | --- | --- |
| Boss Rush | Fight pairs, carry HP and flasks, and recover 15% HP after each win. Stages 5 and 10 refill HP and flasks and unlock the next checkpoint. | Executioner's Ring adds 12% damage against bosses below 30% HP. |
| Endless Abyss | Repel waves. Every fifth floor has bosses. Floor 15 introduces a third champion. Continue past 15 for a personal best and smaller supply rewards. | Abyssal Necklace restores 2% HP on a kill, once every three seconds. |
| Nightmare | Learn one arena rule at a time, then combine two and finally three. The shrinking circle, pursuing blade, linked kills and 90-second swarm each require a different approach. | Nightmare Bracelet boosts status buildup by 25% for four seconds after a perfect dodge. |
| NG+ March | Advance through shuffled campaign maps with elite ambushes. Every win saves progress. Stages 4, 8 and 12 unlock auras usable across the four routes. | Wanderer's Cloak restores 20% stamina and adds 8% attack for six seconds after an elite or boss kill. |

Every fight has one free revive at half HP. Each new stage through 15 gives gold, XP and a random item stack. The following rewards are added on the first clear of each milestone per route per rotation.

| Stage | Gems | Extra rewards |
| --- | ---: | --- |
| 5 | 200 | One normal S+ weapon or armour box |
| 10 | 350 | 10 Memory IV and 3 Refined Amber |
| 15 | 700 | 10 Memory V, 5 Memory VI and 2 Memory VII |

Finishing all four tracks awards **5,000 gems** plus 5,100,000 gold and 3,400,000 XP before bonuses. Repeating a stage pays 20% gold and XP. New Abyss floors past 15 use the reduced rate, with 10 Rift Shards and 1 Refined Amber on each new fifth floor. Acquiring the exclusive item resets its counter. The chance is 5% at stage 10 and 15% at stage 15. The tenth eligible stage 15 clear without a drop guarantees it. Each route keeps its own record, unlocks and counter between rotations.

Run `bash controls/tests.sh` after preparing the game data to test the reward service and sweep 1,000 rotations. Run `bash controls/build.sh` for the managed hooks, gear checks and timing tests. Compare interrupted battles with `python3 -B controls/test_trials_upgrade96.py edition95.apk edition106.apk` using local, trusted packages. Run `python3 -B controls/test_trial_payouts96.py edition106.apk` to exercise two rotations at levels 96 and 150 through the packaged reward service.

## Edition 95

Install over the same build type to keep your save. The version code is 260 for ARM64 and 259 for the two direct builds.

Equipped accessories and armour sets now activate their combat effects in each local fight. Sunforge and Eclipse rings benefit from active status effects, and Breaker Ring rewards hits while an enemy is down. Critical hits can build status faster, necklaces can reduce damage at low HP, and perfect dodges can restore stamina. A single roll can trigger equipment once even when several attacks overlap. The counterattack window stays exclusive to its original encounters.

## Edition 94

Update the installed APK of the same type to keep your character. The version code is 255 on ARM64 and 254 on both direct builds. Unused Echo Replay balances carry over.

### Echo Replay and Auto Play

At **Echo's Relic**, take the free daily Replay refill or buy another for 200, 500 and then 2,000 gems each. Each refill adds the same amounts up to three refills per pool. World Boss replays increase from 10 to 20 per refill. Live **Auto Play** stays on its own timer with two hours of combat assistance per charge and one free charge every six hours.

Campaign **Echo Replay** pays repeat gold, XP, Amber and shards only. This applies to ordinary drops, boss loot, missed pickups and Discovery rolls. Check the stage payout before committing the batch. The campaign finale gives no repeat gold or XP. Play in person or use live Auto Play for the regular campaign loot table. Other modes keep their existing rewards, unlocks and entry costs. See the [allowance table](#echo-replay).

### Rift attacks

In Depths IV–VI, the 16 custom fighters deal more damage on attacks with a readable buildup. The increase tapers off on heavier hits and in the middle of long combinations. Fast follow-ups under half a second, signature attacks and the protections against overlapping hits keep their previous damage rules. The leading hand or weapon now lights earlier and attack paths show their edges. The animation, hit timing, parry timing and recovery stay in sync with the previous edition.

## Edition 93

Update the installed APK of the same type to keep your character. The ARM64 compatibility build uses version code 250. The two direct builds use 249.

### Guild Supply

Open **Guild → Info → Supply**. Choose **Level rewards** and tap **Claim all earned** for outstanding level supplies and milestones. New milestones count previous levels, including levels whose original rewards you already took. Disbanding and rejoining a guild keeps the same claim history. A full inventory leaves the claim available.

| Player level | Gold | Gems | Additional rewards |
|---:|---:|---:|---|
| 10 | 100,000 | — | — |
| 20 | 200,000 | — | 10 Amber (B) |
| 30 | 300,000 | — | 5 Expansion Keys |
| 40 | 400,000 | 1,500 | — |
| 50 | 500,000 | 1,000 | 5 Expansion Keys, 5 weapon boxes |
| 60 | 600,000 | — | 60 Memory II |
| 70 | 700,000 | — | 70 Greater Amber |
| 80 | 800,000 | — | 80 Memory II |
| 90 | 900,000 | — | 9 Refined Amber, 9 skill shard boxes |
| 100 | 1,000,000 | 1,000 | 100 Memory III |
| 110 | 1,100,000 | 1,100 | 5 weapon boxes, 6 armour boxes |
| 120 | 1,200,000 | 1,200 | 120 Memory III |
| 130 | 1,300,000 | 1,300 | 30 Memory IV |
| 140 | 1,400,000 | 1,400 | 40 Memory IV |
| 150 | 10,000,000 | 10,000 | 10 boxes each of weapons, armour, accessories and skill shards, 300 Memory II, 200 Memory III, 100 Memory IV, 50 Memory V |

All four Guild Supply box types give Normal S+ items. Other box pools retain their usual odds.

**Daily supply** refreshes 24 hours after collection. Each claim gives 3 Guild Coins and the rewards below. Excess Guild Coins stay in reserve for the next claim with treasury space.

| Player level | Base gold | Amber | Expansion Keys | Rift Shards |
|---:|---:|---|---:|---:|
| 1–29 | 15,000 | 5 Lesser | 0 | 0 |
| 30–49 | 37,500 | 10 Lesser | 0 | 4 |
| 50–69 | 75,000 | 3 B | 0 | 6 |
| 70–89 | 112,500 | 5 B | 0 | 10 |
| 90–109 | 150,000 | 1 Greater | 1 | 12 |
| 110–119 | 187,500 | 2 Greater | 2 | 16 |
| 120–129 | 225,000 | 3 Greater | 3 | 20 |
| 130–139 | 300,000 | 4 Greater | 3 | 24 |
| 140–149 | 375,000 | 5 Greater | 3 | 30 |
| 150 | 450,000 | 6 Greater | 4 | 40 |

Guild levels 1–10 unlock at 0, 500, 1,500, 3,000, 5,000, 8,000, 12,000, 18,000, 25,000 and 40,000 lifetime tribute. The current season counts when upgrading an old save. Future season resets preserve progress. Daily gold bonuses are 0%, 2%, 4%, 6%, 8%, 10%, 13%, 16%, 20% and 25%. Only daily gold gets the bonus. At player level 150 and guild level 10, the daily total is 562,500 gold. XP, other daily items, milestones and battle rewards stay fixed. There is no weekly claim.

### Mot in Guild Raid

One Guild Coin opens an eight-hour raid with up to 15 attempts. The three steps share one health bar. Pickups and break rewards use the step of that attempt. The final payout depends on how much health you removed at each step.

| Step | Deathly Black Chests | Tribute | Parts per pickup | Extra Deathly Set box |
|---:|---:|---:|---:|---:|
| 1 | 5 | 50 | ×1 | 0% |
| 2 | 8 | 100 | ×2 | 10% |
| 3 | 15 | 200 | ×3 | 25% |

For Step 3 rewards, remove at least half of Mot’s total HP on Step 3. Otherwise clearing at least half on Steps 2 and 3 combined earns Step 2 rewards. Other victories earn Step 1. Damage beyond the remaining HP does not count. When you defeat Mot, the game rolls for one extra box. If you win it, you’ll receive it by mail when you collect the chests. If the raid expires after you win, reopen Guild Raid to receive outstanding rewards by mail and the tribute automatically. An unfinished raid earns no victory reward.

The extra box is equally likely to be Set A, B or C. Opening it gives one rank C–A Deathly item. The rarity odds are 96% Otherworldly, 3% Heroic and 1% Legendary.

| Set | Possible items |
|---|---|
| A | Sword, helmet, gloves |
| B | Lance, leg armour, boots |
| C | Gauntlet, Dual, chest armour |

## Edition 92

### Levels and Lost Corridor

Levels 120 to 130 cost 8 million XP, 130 to 140 cost 20 million and 140 to 150 cost 50 million. Level 150 starts at 84,545,821 total XP. Each level above 120 adds 20 base HP, reaching 13,000. The attack multiplier rises gradually to 1.05 for physical and elemental damage. Combat uses level 120 for player resistance penetration and reward penalties stop increasing there. Stamina, recovery, status resistances and skill limits stay at their previous values.

All three routes use the same grade bands. Regular rank odds apply to an equipment slot on a final boss or a Sunken Knight armour roll. The order in the middle columns is B, A, S, S+. Amber weights are Lesser, standard, Greater. The Amber and shard quantities cover the two ordinary rooms.

| Levels | Grade | Equipment % | Shards % | Shards | Amber | Amber % | Refined Amber per clear |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 121–130 | 21 | 60 / 39 / 1 / 0 | 60 / 38 / 2 / 0 | 10–14 | 30 | 50 / 40 / 10 | 1% |
| 131–140 | 22 | 10 / 85 / 4 / 1 | 25 / 70 / 5 / 0 | 12–16 | 35 | 45 / 40 / 15 | 3% |
| 141–150 | 23 | 0 / 87 / 10 / 3 | 0 / 90 / 8 / 2 | 14–18 | 40 | 40 / 40 / 20 | 5% |

The final boss rolls one, two or three items at 60%, 30% and 10%. The bonus has a 1% chance at Grade 21 and a 5% chance at Grades 22 and 23 to make an existing equipment slot at least S. Grade 23 also has a separate 3% chance to upgrade a slot to S+. A clear can win at most one upgrade. The odds account for material-only boss drops. The upgrade preserves any stronger result and the existing item count. Each Sunken Knight still rolls 40% armour, 50% two fragments or 10% two Greater Amber. Discovery and optional parts can add to final totals.

At victory in Grades 21–23 the game recovers missing ordinary Amber and equipment shards from the saved enemy rolls. This leaves personal equipment, chest pickups, fragments and optional break rewards separate. Echo Replay collects all ordinary drops in Grades 21–23. Grades 1–20 retain their 85% rule. A paid attempt stores its enemies, loot and Refined Amber roll on entry. Echo batches stop at grade changes and charge only completed runs.

### Facilities and raids

Six upgrades open at levels 125, 130, 135, 140, 145 and 150. Each price uses 125%, 150%, 180%, 215%, 255% or 300% of the previous edition's last paid step. The final Quarry pays 1,000,000 gold every 6 hours, the Smelter pays 100 Lesser Amber every 10 hours and the Catacomb pays 500 Bones every 8 hours. At the matching grade, each successful raid pays the same amount up front and once more on collection after the timer.

## Edition 91

Select **Update** over the same APK type to keep your local save. The changes below are included in the Edition 92 release.

Disassembly now previews Memories, matching MAX reinforcement shards and any set Thread. Check the [payouts](#disassembly) before you confirm. The new amounts apply to items you already own. Past disassemblies stay settled.

## Edition 90

### Echo's Relic

Both buttons are available at the same relic. **Auto Play** adds two hours of live combat assistance. Its free charge returns six hours after collection. **Echo Replay** refills all nine pools once per game day at the same reset as daily attendance. Each mode has a separate timer and price. Extra charges in each mode cost **200 gems**, **500 gems**, then **2,000 gems each**. A paid charge leaves the free reset time in place. Check the two countdowns at the relic.

Saved replays and existing Auto Play time carry over. The previous facility timer and purchases stay with Auto Play for the remainder of its six-hour window. The first daily Replay refill is available on update. Each pool stores up to three refills. Full pools stay full. Unused daily claims do not accumulate.

### Equipment

Compose counts now depend on the rarity of the main item. Chaos boss equipment costs three times as many boss parts as Otherworldly equipment. An A → S promotion takes 18 parts and 5 Blood of the Wound. S → S+ takes 27 parts and 5 Tears of the Wound. See [Forge](#forge) for the full table.

A MAX weapon or armour piece supplies 25% more base Transcendence EXP than a level 1 piece of the same rank and rarity. Disassembly still awards the same Memories at every reinforcement level.

Select **Update** over the same APK type to keep the local save. Edition 90 uses Android version code 238 for ARM64 compatibility and 237 for either 32-bit build.

## Edition 89

### Skill shards and rings

Select a shard to see the current stat, the result, the cap and any wasted points before confirming. Green stats in the skill list show when you have reached the cap. The preview accounts for the selected equipment, including a ring you are considering swapping in. Existing stat limits stay the same.

Rings with open shard sockets can now accept compatible shards. Cancelling leaves your inventory and gold untouched.

### Memories

Edition 89 introduced rank-based Memory payouts. See [Disassembly](#disassembly) for the current amounts and MAX shard bonuses.

### Boss fights

- Ballista bolts aim at the boss when the shot releases. A valid direct hit on an eligible boss deals at least 3% of its maximum HP before Siege and critical bonuses. Guard, evasion and protected phases still apply.
- Returning bosses in later Rifts spend less time waiting between selected combo attacks.

Select **Update** over the same APK type. Edition 89 uses Android version code 236 for ARM64 compatibility and 235 for either 32-bit build.

## Edition 88

Tap **Events** in the upper right of camp to see the current goal, time left, rewards and daily bonus. Each seasonal event has a page. On double days the two active events share the same wins. Other pages show the rules before an event returns. Rifts and World Bosses count repeat victories, including Echo Replay. The Bridge counts only when you advance a floor.

Every fifth Christmas win adds a Klaus offering to inventory. The page shows the next offering, the count earned this event and the one-time Memory II mail at ten wins. Halloween and Chuseok show how many tokens you hold toward the next box. Item descriptions now explain the ranks and odds for Unknown Chests I through IV.

Select **Update** over the same APK type. Edition 88 uses Android version code 234 for ARM64 compatibility and 233 for either 32-bit build.

## Edition 87

The 12 bounties now progress from early hunts to a fight beyond Rift VI. Each clear awards Amber. The Salt Collector, Mother of Coals and Keeper of Noon have new stat curves across all 15 grades.

Echo Replay collects all ordinary enemy materials in Lost Corridor Grades 21–23. At earlier grades the chance is 85% per unit. Each eligible boss has a 25% chance to give one break reward. In Lost Corridor, equipment, chests, currency, experience and guaranteed rewards use the standard rolls. See the [current campaign replay rules](#edition-94).

Install over the matching architecture to retain progress. Use Android build 232 for ARM64 compatibility or 231 for either 32-bit build.

## Edition 86

Rifts IV through VI have new defense profiles, status thresholds and selected adjustments to life and stagger. The original primary weaknesses remain available. Group fights retain a shared way to deal damage. Heavier blows gain power on selected long windups. The late Rift damage limit now also covers the new bosses and simultaneous direct hits.

Install over the matching architecture to retain progress. Use Android build 230 for ARM64 compatibility or 229 for either 32-bit build.

## Edition 85

Edition 85 introduced paid charges at 200, 500 and 2,000 gems. Edition 90 separates the two modes and their reset times.

Install over the same architecture to keep your progress. The Android codes are 227 for the two 32-bit builds and 228 for ARM64 compatibility.

## Edition 84

Choose **Update** over the installed app of the same architecture to keep local progress. The Android codes are 225 for the two 32-bit builds and 226 for ARM64 compatibility.

### Echo Replay

The table reflects Edition 94. At **Echo's Relic**, choose **Refill Replay** to add the amounts below. Each balance holds three grants, never expires and stops independently at its cap. Check the preview to see how many will fit. You can use Auto Play separately.

| Pool | Per charge | Eligibility | Entry for each replay |
| --- | ---: | --- | --- |
| Campaign | 100 | Clear all 63 stages of the selected NG cycle | No extra cost |
| Lost Corridor | 7 | Win all three rooms of the selected expedition in one run | One unlocked expedition key |
| World Boss | 20 | Win against that exact boss at the selected grade | Normal Bones, including seasonal pricing |
| Rift I through VI | 15 / 10 / 5 / 3 / 2 / 1 | Win every encounter in the selected depth | Matching offering or Rift Shards, with a valid paid summon used first |

Select a stage or boss, tap **Echo Replay**, review the count and entry total, then confirm. Each pool is shared across its eligible encounters. For example, five Rifthounds, four Shadow Soldiers and six Faints spend the fifteen Rift I uses. A single batch covers one encounter up to one grant. Unspent uses stay available for other encounters. The game never buys a missing entry with gems.

The game rolls each victory separately. Campaign replays pay only gold, XP, Amber and shards. Other modes use their regular gear, Discovery, gold, experience, event and bonus rules. Each eligible boss has one 25% break-part roll. Echo collects all ordinary enemy materials in Lost Corridor Grades 21–23 and 85% per unit in earlier grades. Replays earn no first clears, perfect ranks or World Boss promotions. The final World Boss grade still has its three-win limit, shared with manual clears. Suspended fights must be finished or abandoned through the normal menu. The game stops before an unaffordable run, a dungeon grade change or an inventory overflow. A lost response can be retried without repeating the purchase or victories.

Older saves keep recorded victories. Older Lost Corridor records cannot reliably distinguish an attempt from a completed three-room run. Each expedition needs a recorded victory in this edition to unlock replay.

## Edition 83

Install the same architecture over the existing app and choose **Update** to keep your save. Version `2.5.1-offline.83` uses Android build 224 for ARM64 and 223 for ARMv7 and x86. It preserves paid Rift entries, the original timer and rolled loot. An active timer can still expire.

In Rift IV, **The Drowned Three** could keep walking or stand still instead of starting attacks. Rifthound, Shadow Soldier and The Faint now use the attack choices available at level 80, the upper limit in their original decision trees. They keep their full combat levels of 178, 176 and 178 respectively. Their own AI controls movement, attacks and phase changes. The old timer that forced an attack when a boss looked idle has been removed. This fix applies only to this encounter.

## Edition 82

Install the same architecture over your existing copy and choose **Update**. Version `2.5.1-offline.82` uses Android build 222 for ARM64 and 221 for ARMv7 and x86. The bundled game tables still use revision 81. This update preserves progress.

### A thank-you for playing

Sorry for the issues in recent builds. Each new or returning offline account gets **1,000,000 gold, 2,000 gems and 30 Memory II** once, automatically on entering the game. In the Forge, 100 Memory II make one Relic II for Otherworldly equipment.

If the materials cannot fit in an unlocked stack, the game leaves one slot free for battle loot. Make two free inventory slots and reopen Ire to collect any pending Memories. You keep the gold and gems in the meantime. Reopening or updating over the same saved account does not repeat the reward. Keep the app and its data installed.

### New boss attacks

The 31 custom fighters have 512 moves in their rotations, including 374 combos. A sword fighter has at most two moves that use projectiles. Some attacks share choreography across fighters. Watch for a planted foot or a change of facing before the next hit. Quick return strikes continue toward the previous target, so a sidestep can avoid the follow-up. Longer chains leave a recovery opening.

## Edition 81

### Combat rewards and Bridge of Despair

Gold and character XP for a win now scale from the Edition 80 amounts. Each fight uses a single multiplier after level penalties, event rates and individual bonuses have been rounded. Select the same difficulty and event for a direct comparison. The original character level cap still applies.

| Where you win | Gold and character XP |
| --- | --- |
| NG+5 campaign and Rifts IV through VI | ×4 |
| NG+4 campaign and Deepest Rift III | ×3 |
| Campaign through NG+3, Deep Rift I, Deeper Rift II, World Bosses, Lost Corridor, Bridge of Despair and the four Challenges | ×2 |

The Quarry pays twice as much gold at all 20 grades. Grade 1 gives 8,000 and grade 20 gives 281,600 per cycle. Timers and upgrade prices stay the same. Penitence now gives 300,000 gold on the first win of each eight-hour rotation. Repeating the fight can improve your time. Loot odds, milestone gifts, achievements, sales, shop prices and timers are unchanged.

Bridge of Despair shows the attack that targets each enemy’s weakest defence and the defence that matches incoming damage. Physical means physical attack or defence, as indicated by the row. Gold league floor 8 lists both Lightning and Flame. On floors with an opponent whose equipment depends on the roster, both hints read “Varies”.

### Daily events

Each character rolls once per 24 hours. A normal day has one 24-hour event. On 20% of days two different events run together for all 24 hours. Camp shows both goals and the shared countdown. Each eligible win counts toward both reward tracks. The separate daily bonus applies once, including progress toward a gem rebate. Neither of today’s events can repeat tomorrow. The rotation draws from six seasonal themes and 14 daily bonuses. The first day starts when a new character begins playing. Existing characters keep active goals and counters with up to 24 hours remaining. Each deck shuffles independently, with no consecutive repeats. The camp banner shows the current objective, bonus and countdown. Successful Rifts, World Bosses and newly cleared Bridge floors count once per fight. See the [loot guide](reference/Loot-guide.html) for all six prize lists.

The rotation uses the same elapsed clock as the standalone shop. A fully offline reboot can leave some powered-off time uncounted. Saved attempts keep their entry conditions. Previously collected tokens and mail survive rotation. Seasonal quantities and milestones are offline design choices inspired by 2.5.1.

Christmas keeps the rotating Klaus offerings every five wins and sends 30 Memory II at ten wins. New Year sends 300,000 gold and a Normal S+ equipment box at five wins. The box can contain a Normal S+ weapon or armour. Saved items and inbox attachments keep their original rewards.

### Guild Raid

You can summon Mot again eight hours after the previous summon. Winning early leaves the rest of that window for collecting your reward. An expired raid adds no extra wait. Reopen Guild Raid to receive any earned, unclaimed chests by mail. Summoning still costs one Guild Coin and allows 15 attempts across the three difficulties. This change only affects Guild Raid.

An older active raid keeps its damage and used attempts with up to eight hours remaining. Old results close eight hours after victory. A completed cooldown stays complete.

## Previous updates

### Rift IV–VI

* Klaus now comes before the Drowned Three in IV. Entry and clear amounts follow those slots. Active summons keep their identities. Vey has 6% more physical defence.
* Nine returning solo bosses reach yellow break at 55%, 58% and 60% of spawn HP by depth. White stagger recovery varies with the opponent. Grouped and sequential actors retain their original break thresholds.
* The Drowned Bell and Ophir have stronger final hits on selected chains of at least three strikes. Ophir’s buff applies after his opening phase. Timings, HP, dodge rules and existing gear rolls stay intact.

### Rift rematches

* Dainn, Bloodwed and both versions of Klaus switch phase at 55% health after finishing their current action. A red aura marks phase two. The transition protects the boss until the animation ends. Each fight has three follow-up sequences with different rhythms. The same sequence cannot occur twice in a row.
* The Gatekeeper, Lyrius, Dust, Kerr and Western Shadow move more quickly through pursuit, selected windups and empty recovery frames. The 20% tempo increase stops before contact. Very short attacks keep their existing pace. The second cut of Western Shadow's jump arrives 567–600 ms after the first in frame sampling. Use a directional dodge, or invest in Evade for two stationary taps.
* Western Shadow gains three linked attacks. His tackle now uses physical attack, while his other attacks still deal Night damage. Mot can link his teleporting cut, ranged field and finishing strike. He waits for the echo to disappear.
* Late Rift stat tables include changes to attack, armour, elemental resistance, poise and break thresholds. A room shares a short damage budget for overlapping direct hits from returning bosses. Effects over time and blocked or evaded hits retain their normal rules. Campaign, original Rift encounters and World Bosses keep their previous profiles.
* Run `python3 -B controls/verify_rift75.py` after the catalog build to check contact and recovery against the original controller events. The timing model covers 30, 45 and 60 FPS, all seven weapon classes and 50–120 ms input delay. A stationary double dodge is not guaranteed with every weapon and shard setup.

### Transcendence

Sacrificing an eligible item gives more base EXP. The multiplier depends on the rank of the material. A weapon feeds a weapon and armour feeds armour. The target must be A rank or higher. Gold per item, the level requirements, maximum + levels and Hone costs stay the same.

| Rank sacrificed | B | A | S | S+ |
| --- | ---: | ---: | ---: | ---: |
| Base EXP compared with Edition 71 | ×5 | ×4 | ×3 | ×2 |

The reinforcement level of the sacrificed B, A, S or S+ weapon or armour piece increases its base Transcendence EXP.

| Level | 1 | 2 | 3 | 4 | MAX |
| --- | ---: | ---: | ---: | ---: | ---: |
| Extra base EXP | 0% | 5% | 10% | 17% | 25% |

The game rounds the base EXP for each item. Separately, 90% of earned + EXP carries over, including progress toward the next level, rounded down once per batch. Excess EXP at the cap is lost. A fresh Chaos weapon takes 16 S+ MAX Chaos weapons or 20 level 1 S+ Chaos weapons to reach +70 when the sacrifices have no existing + EXP.

### Disassembly

Otherworldly C and B weapons and armour give twice their previous Rift Shards. From the first reinforcement step to MAX, C pays 4, 6, 6, 6 and 8. B pays 8, 8, 10, 10 and 10. Heroic D gives one Rift Shard. Heroic C and B give 3 and 5 Memory II respectively.

From A onward, weapons and armour give the same number of Memories from level 1 through MAX. Fully reinforce the piece within its rank to also receive the matching Weapon Shard or Armour Shard. The + level has no effect.

| Rarity | Memory | A | S | S+ | Extra at A MAX | Extra at S MAX | Extra at S+ MAX |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | II | 1 | 5 | 20 | 2 | 3 | 4 |
| Otherworldly | III | 1 | 5 | 20 | 4 | 6 | 8 |
| Heroic | IV | 2 | 8 | 20 | 6 | 9 | 12 |
| Legendary | V | 10 | 20 | 20 | 50 | 50 | 50 |
| Mythical | VI | 20 | 20 | 20 | 100 | 100 | 100 |
| Chaos | VII | 20 | 20 | 20 | 200 | 200 | 200 |

Each of the six special armour sets also grants one matching Thread. Memory I pieces, accessories and skill shards keep their existing rules. A full bag that cannot hold the entire payout leaves the equipment untouched.

### Relics

Combine 100 matching Memories at the Forge. Select an unlocked stack. The Forge spends that stack first and takes any balance from other unlocked stacks of the same Memory. Win one fight at the indicated depth to craft and open that Relic. Each opening gives exactly one of the outcomes in its row.

| Relic | Gold | Clear first | Legendary | Mythical | Chaos | Two unopened Relics of the same type |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| V | 1,000 | Rift V | 75% | 20% | 5% | — |
| VI | 1,200 | Rift VI | — | 90% | 5% | 5% |
| VII | 1,400 | Rift VI | — | — | 80% | 20% |

Replacement boxes go straight to the inventory. Each rolls independently when you open it. The two-box outcome consumes one box and returns two, so your balance increases by one.

On an equipment roll, V and VI give A 60%, S 30% and S+ 10%. VII always gives S+ gear. The pool covers obtainable weapons and armour across all depths. Accessories stay with their own sources. After choosing the rarity, the game prefers missing pieces within that rarity. It counts all owned ranks, including equipped gear. Once you own every piece in a pool, duplicates can drop. S+ rewards start at the first reinforcement step and give 20 Memories even before reinforcement.

| Exclusive to Relics | Weapons | Five-piece armour sets |
| --- | --- | --- |
| Mythical | Gravebind, Viper's Brand, Iron Fangs, Carrion Wings, Storm Needle, Hollow Reed | Emberwing, Stormglass |
| Chaos | Furnace Ward, Tempest Ward, Cinder Fang, Thunder Pike | Ashen Gale, Pyre Knight, Mourning Flame, Thunderhead |

### Codex

Eleven new pages add 44 grades. The Codex now has 699 grades over 140 pages. The next four permanent boosts use your existing claimed grades. Each replaces the previous boost. Values here are totals.

| Level | Grades | HP and stamina | Physical and elemental attack | Status |
| --- | ---: | ---: | ---: | ---: |
| 10 | 500 | 40% | 30% | 15% |
| 11 | 550 | 42% | 32% | 16% |
| 12 | 600 | 44% | 34% | 17% |
| 13 | 650 | 46% | 36% | 18% |

For reproducible random draws against the APK, run `python3 controls/check_relics.py /path/to/edition106.apk /path/to/edition105.apk` from this directory using your trusted builds. The earlier APK is optional. The check runs in a temporary folder and compares the saved item definitions and Codex grades when both builds are supplied.

## Edition 71

Install the matching APK over your current installation to keep your local character. The version is `2.5.1-offline.71`, with Android build 200 for ARM64 and 199 for ARMv7 and x86. Updating from Edition 70 keeps the NG+5 replay state, the compensation receipts and the banked shop balance. It does not grant another reset or another payment.

This update adjusts the Rift and raid bosses that appear in the NG+5 campaign. Each of 46 boss placements is compared with the enemy at the same spawn in NG+4. The two extra actors in linked encounters keep their existing stats. Some bosses already exceeded the target.

| Encounter | Minimum HP increase | Minimum combined attack increase |
| --- | ---: | ---: |
| Solo | 25% | 12% |
| Shared fight | 16% | 8% |
| Respawning seal guards | 12% | 5% |

The percentages use NG+4 as the baseline, rounded to whole points. Attack combines physical and elemental power before move multipliers and player defenses. Heavy strikes, repeated hits and overlapping attacks have separate limits on their increases. Elemental weaknesses still reward a matching loadout. Attack timing, ordinary campaign enemies, regular campaign bosses, loot and standalone Rift battles retain their Edition 70 settings.

## Edition 70

Install over the matching APK to keep your local character. The release name remains Edition 70. Android build 198 for ARM64 and build 197 for ARMv7 and x86 allow an in-place update from the first Edition 70 build.

* **Existing accounts get 1,000 gems once.** This is independent of the earlier one-time NG+5 replay and six Greater Ambers (A). If you already received the replay, your new clears and Ambers stay in place. Upgrading directly from Edition 68 gives both awards. New characters start with normal supplies.
* **The virtual shop banks $40 every 24 hours.** Day one opens with $40 before any applicable prior spending. Each further day adds $40 to the unspent credit. You can spend the entire balance at once, subject to each product's own purchase rules. The shop shows the amount available and the time until the next credit.

The game retains the Edition 69 marker and writes a separate private receipt for the same account after the save commits. Installing the APK again, changing the Unity device profile or restoring only an older player file over this installation cannot renew the claim. Restoring an old save also restores its old inventory. The receipt prevents another payment and cannot recover later inventory or campaign progress. Clearing storage or uninstalling can erase the save and the receipt. An offline app cannot detect an old backup moved to a fresh installation with neither record.

* All 55 regular NG+5 boss placements across 45 stages have more HP and combined attack power than the NG+4 boss at the matching spawn. The comparison uses physical and elemental power before individual skill multipliers. Different moves can still deal less damage.
* Multi-boss fights, seal waves and the rescue mission receive smaller increases. White-bar recovery takes higher HP into account. Existing elemental resistances, attack timing, boss scripts and drop rules stay in place.
* Prowler in 2-2, 2-4 and 2-7 now uses Wind power on 25 damaging actions. Only the NG+5 copies use these effects. The other 48 Rift and raid replacements retain their Edition 69 tuning.
* The campaign upgrade check supports 68 to 70 and 69 to 70. The account tests exercise old player-file restores, interrupted saves, repeat logins, distinct owners and paired devices.

## Edition 69

Install over the matching Android build with app storage intact. On the first login, each existing character receives six Greater Ambers (A) and can replay NG+5 from 1-1. The save archives the old NG+5 results and any suspended NG+5 campaign fight. New characters and later logins skip this one-time change. Earlier campaign clears, earned Rift V and VI access, inventory and paid Rift and Lost Corridor attempts carry over.

* Rifthound, Wind Rifthound, Shadow Soldier and The Faint now use their highest supported attack branch at NG+5 levels. The AI reads 80 only for its own level condition on those 19 campaign placements. Damage, defenses, the displayed level and player-level checks use the actual level.
* Regular enemies gain health at each of 659 ordinary spawn points. The balance test compares the stage average for ordinary attacks against NG+4 over all 60 stages with patrols, using the action and damage rates for the replacement enemies.
* The campaign upgrade check covers first logins, completed stages, failed attempts and a second login after saving. Attack checks on Android are separate from the packaged data and reward tests.

## Edition 68

Install over the matching Edition 67 APK. Keep app storage intact to preserve the character and paid attempts.

* Read the boss’s motion. The expansion no longer marks incoming attacks with advance outlines, a separate sound, or closing sparks. The moving effect for a delayed ground attack appears in the last 680 ms. Live spells, damage effects, phase changes and trial objectives still appear.
* In Rift VI, six boss forms can use a quick return stroke on 12 selected attacks. The first windup takes 675–700 ms. The second hit follows the first by 500–540 ms before frame rounding. Both blows take the same aim and allow a parry. The first has no forced stagger or knockback. Roll sideways to leave the line of attack. These pairs stay out of joint attacks and scripted trials.
* Western Shadow in Rift VI moves faster between the two cuts of the jumping attack. The original damage events keep their normal playback speed. The Edition 68 model gave a gap of 533–567 ms at 30, 45 and 60 FPS. Edition 75 revises this to 567–600 ms. This change leaves the original Depth III and NG+5 timings intact.
* A stationary double dodge can be tight with slow weapons. At low frame rates and high input delay, even an upgraded dodge can miss the second hit. Shards lengthen invulnerability but do not shorten recovery. A directional dodge remains the better option when there is space. Device lag and obstacles matter.

Run `bash controls/test_pairs.sh` on a prepared build to check the move selection, the side exits in open space, interrupted visibility and the timing at 24–120 FPS. Run `python3 controls/measure_timing.py` with and without `--stress` to check the returning bosses against the original player animations.

## Edition 67

Install the APK over the matching Edition 66 build and keep app storage intact. The update keeps paid fights and their loot. Start a fresh NG+5 mission to see the new roster.

* Chapters 1–7 feature new patrols and returning bosses. 5-11 still protects Aker and the finale still uses Kerr. Chapter 7 pairs Lyrius with Pale Shadow, gives Mot mounted and unmounted forms and features a Night and Lightning duo.
* Edition 67 introduced faster and delayed windups for returning bosses in Rift IV–VI. Edition 68 removes the closing sparks and changes the paired cut in Rift VI.
* NG+5 doubles chapter first-clear quantities. The final chapter gives two different Otherworldly Rift weapons, two different armour pieces and 30 Refined Amber. Finite and seal missions share two distinct prize categories. A seal mission pays its pair once on success.
* Penitence rotates every eight hours. The first victory pays 300,000 gold and the rank-one prize is 20 Lesser Ambers by mail at rotation end. Repeat clears can improve your time and give no additional loot. Bridge of Despair resets every three days. Hunt seasons last seven days with daily opponents.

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

Edition 62 doubled clear gold for campaign victories, World Bosses, Rifts, Lost Corridor runs, Bridge boss floors and Challenge boss rounds. Edition 81 uses that bonus when calculating the previous payout.

### Forge

**Compose** uses the rarity of the main item. For weapons and armour, follow the recipe shown in the Forge. Each promotion below requires either Amber or the matching boss part, plus Wound materials, a second MAX piece of the same category and rank, and gold.

| Rarity | C → B | B → A | A → S | S → S+ | Wounds per step |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Amber recipes** | **Lesser** | **Amber** | **Greater** | **Refined** | |
| Normal | 1 | 2 | 3 | 2 | 1 |
| Otherworldly | 1 | 3 | 6 | 3 | 1 |
| Heroic | 2 | 6 | 12 | 6 | 2 |
| Legendary | — | — | 18 | 9 | 3 |
| Mythical | — | — | 24 | 12 | 4 |
| Chaos | — | — | 30 | 15 | 5 |
| **Boss part recipes** | | | | | |
| Normal | 1 | 2 | 3 | 5 | 1 |
| Otherworldly | 1 | 3 | 6 | 9 | 1 |
| Heroic | 2 | 4 | 8 | 12 | 2 |
| Legendary | — | — | 9 | 14 | 3 |
| Mythical | — | — | 11 | 16 | 4 |
| Chaos | — | — | 18 | 27 | 5 |

The Wound material changes from Fragment at C → B to Crystal at B → A, Blood at A → S and Tear at S → S+. From A to S+, one Chaos piece using boss parts costs 45 parts, 5 Blood and 5 Tears along with the normal MAX pieces and gold. Five such pieces take 225 parts in total. Some Chaos armour uses the Amber recipes.

D → C still takes two MAX pieces. Converting eligible normal S+ MAX gear to Otherworldly takes one main item, two Refined Ambers and one Tear. Gear tied to a boss also needs two of its parts. The source client identifies the conversion. The material quantities are reconstructed.

Accessories and skill shards use four pieces at D and C. B, A and S upgrades use three pieces with Amber, Greater Amber and Refined Amber respectively. Normal accessories require 2, 3 and 2 of those materials. Skill shards require 3, 6 and 9. An S+ conversion takes two pieces and two Refined Ambers. Three identical Otherworldly skill shards still make one Heroic shard.

**Hone and other upgrades**

* New eligible weapons start with about 60–80% of their **Hone bonus**. Base attack stays the same. Existing saves keep their rolls, including older weapons that were already full. Reinforce and Compose retain earned progress as a fraction of each new cap.
* Hone raises every unfinished bonus and charges only for the active pools. Each pool needs one matching material at D through B, two at A or S, or three at S+. For dual powers the panel can use a matching alternate if the first stack is short or locked. A finished weapon cannot spend more on Hone.
* Timed World Boss wins grant one additional matching material from the table below. The roll is saved when a paid fight begins during the bonus window. Ordinary gear drops and break rewards are independent.
* B-rank weapons and armour can feed an eligible A or higher target of the same category. Heroic S+ salvage grants 2, 4, 6, 8 or 13 Memory IV in Edition 62. Edition 72 raises the last payout to 20. Exchange 100 for one Relic IV. Bonus Skills use ten steps with Wound ingredients and gems.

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

Edition 70 replaces the earlier 72-hour limit. The first login starts the credit schedule. With no spending, day ten opens with $400. With an empty wallet, ten full days add $400. A purchase never changes the next deposit time. Deposits have no expiry or balance cap. The debit and the items commit in the same transaction. No real money is involved.

When converting an earlier counter, spending recorded in an active period reduces the opening $40 down to a minimum of zero. It cannot reduce a later deposit. Without a cached Android network time reading, the original save's last login determines whether a legacy period was still active. A long absence before upgrading may therefore count an old purchase toward the first day.

The app uses [Android elapsed time](https://developer.android.com/reference/android/os/SystemClock#elapsedRealtime()) through sleep and app restarts. Changing the clock or time zone does not speed up deposits. A [boot counter](https://developer.android.com/reference/android/provider/Settings.Global#BOOT_COUNT) identifies device restarts. On Android 13 and later, two [cached Android time samples](https://developer.android.com/reference/android/os/SystemClock#currentNetworkTimeClock()) can recover time spanning a reboot. The game makes no external time request. Without both samples, credit is preserved and only elapsed time that can be measured counts. Time between the last saved checkpoint and reboot may be missed. An offline installation cannot protect against someone replacing all private data or controlling the OS.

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

For levels 121–150, see the [Grades 21–23 tables](#levels-and-lost-corridor). The following rules cover levels 1–120. All three routes share the same equipment rank rules. Morgan, Eastern Advocate and Rector each keep their own gear pools. A boss still rolls one, two or three items at 60%, 30% and 10%. The table applies only when that roll awards equipment. Each piece uses the player's level at entry.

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

The Codex has 699 claimable grades across 140 pages. The highest permanent boost unlocks at 650 points. Later claims still award gems. Legendary variants and classic accessories count toward their families without changing the forge, crafting recipes or bonus rolls. Missing-item previews use currently obtainable gear. Old items still qualify for claims.

The Warrior's Cloak page accepts the starter grant recorded in the save, including after the cloak has been sold. The game never returns an item to inventory for a Codex claim.

### Other Edition 58 changes

* The nine seal stages are 2-7, 3-2, 3-9, 4-3, 4-8, 4-13, 5-6, 6-2 and 7-2. Chests, Discovery and chapter prizes still count separately from the stage roll.
* NG+5 has its own chapter prizes. The three introductory Deep Rift encounters now consume summon materials.
* The original Bridge of Despair format returns. Challenges replaces Crossroads and keeps Boss Rush, Endless Abyss, Nightmare and NG+ March. Each Challenge fight allows one free revive at 50% HP.
* Android controller support includes DualSense input on the ARM64 compatibility build. Edition 70 supersedes the former midnight reset with banked daily credit.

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

Use the matching final file under `android/ire_slop-106-<ABI>.apk`. The build creates a private key and password in the ignored `.signing/` directory on first use. Keep both private and back them up securely if you plan to install updates. Android requires a matching signer for an in-place update. Each fresh signing identity produces different APK hashes. Never install the internal guest separately.

## Rebuild details

* `prepare.py` reads the exact Edition 48 files in `base-files.json`. It restores 16 original table inputs from `tools/base8/DB_Data`, uses the revision 8 bundles and applies `overlay/`. This excludes the old admin handler, grants page, practice classes and previously generated map and tables. Edit the overlay to change game logic. The build replaces only its generated `src/` and `baked106/` trees.
* `src/tools/build_expansion.py` regenerates the active tables, inventory exports, Unity bundles and scene map. `backend/pack.py` assembles an allowlisted data archive and gets the packet compatibility constant from the existing base implementation. The runtime package contains no personal profiles, developer console or signing material. See [local game logic](backend/README.md).
* `inputs.py` verifies the original files and extracts the game's assembly references and matching player libraries locally. It fetches Mono.Cecil 0.11.5 from NuGet. `controls/build.sh` compiles the managed client with Mono in an isolated Docker container, then checks the resulting methods for private features and tests incoming campaign damage, the original HP application, pause and finisher paths.
* `runtime/acquire.py` fetches pinned Chaquopy components. `runtime/build.py` packages CPython 3.11, the local game logic, the startup service and the loading screen. `android/assemble.py` includes the supplied data and verifies the direct APK.
* For ARM64, `port/upstream.py` downloads the [pinned Armbat source](https://github.com/dima-xd/armbat/tree/2ca9fbd60a58bf358d705dccea7377bdeb2b20bb). `port/deps-build/runtime.py` checks the [official 0.2.1 release](https://github.com/dima-xd/armbat/releases/tag/v0.2.1) and extracts the runtime, platform shim and notices. `port/guest.py` signs the private game. The host build regenerates its source and guest digest from these inputs. `port/assemble_host.py` combines both layers, checks the embedded game and verifies the resulting APK. See [host dependencies](port/deps-build/README.md) and the [license](port/host/ARMBAT-LICENSE) and [notice](port/host/ARMBAT-NOTICE).

## Focused checks

After a successful build, run `bash controls/tests.sh` to check equipment, progression, shop limits, saves and the absence of test controls. The Mono cross-check runs when the Docker image is available. Some tests deliberately submit invalid requests and produce error logs. Check the final unittest result. The catalog and transport tests use disposable saves.

```sh
python3 -B backend/check_package.py android/ire_slop-106-arm64-v8a.apk
python3 -B controls/check_scenes.py android/ire_slop-106-arm64-v8a.apk baked106/expansion/Map.cs
python3 -B controls/check_campaign.py android/ire_slop-106-arm64-v8a.apk
python3 -B controls/test_echo92_parity.py android/ire_slop-106-arm64-v8a.apk
for grade in 21 22 23
do
    for route in 215000 215010 215020
    do
        python3 -B controls/verify_endgame.py "$grade" "$route" 100000
    done
done
```

The campaign check loads all 379 stage and cycle combinations through the packaged backend. It checks enemy roles against the serialized Unity prefabs, verifies that ordinary enemies can lose HP under the damage formula, and checks scripted encounter actions and seal bindings. It simulates victory reports to verify clear ranks. For a real gameplay check, launch the resulting package offline, create a character, enter combat, check the pause screen and damage, then close and reopen it to check save persistence. Measure frame timing during actual combat separately.

To check an upgrade from Edition 105 to 106, supply the two trusted, signed APKs for one architecture. The test runs their packaged Python services in separate processes with temporary profiles. It compares the saved attempts and rewards across the prologue and all six cycles, including retries after a revive and already cleared stages.

```sh
python3 -B controls/test_shop_upgrade.py android/ire_slop-100-arm64-v8a.apk android/ire_slop-106-arm64-v8a.apk
python3 -B controls/test_campaign_upgrade.py android/ire_slop-105-arm64-v8a.apk android/ire_slop-106-arm64-v8a.apk
python3 -B controls/test_corridor_upgrade.py android/ire_slop-105-arm64-v8a.apk android/ire_slop-106-arm64-v8a.apk
python3 -B controls/test_rift_upgrade.py android/ire_slop-105-arm64-v8a.apk android/ire_slop-106-arm64-v8a.apk
```

The shop upgrade test buys Pack IV at level 65 on Edition 100. It checks that Edition 106 preserves the scrolls, refuses a duplicate purchase and grants the new Pack V rewards exactly once.

The Rift upgrade test resumes a paid save for each of the 50 Rift cards, then plays a new victory through the packaged service on each card. It checks shard counts, missed pickups and repeated claims. It also checks successful and unsuccessful Klaus rolls on all 50 Rift cards and 197 World Boss grades. It checks the 12 bounty grades against the new reward schedule. It compares gold, XP and skill bonuses across releases for the remaining fights and all 250 Bridge floors, including repeat claims.

The Lost Corridor upgrade test opens 69 paid attempts in the older edition and resumes them in Edition 106. It checks all 23 grades of each route, compares each room with the paid roll and checks the gem balance. It then verifies missed boss pickups on victory and rejects a second claim.
