# Ire Solo • Edition 48 playtest notes

[Open the encounter and gear guide](Ire%20-%20Rift%20Trials%2048.html) · [View the Depth VI selection screen](Ire%20-%20Depth%20VI%20portraits%2048.png)

For a normal challenge, take off the temporary developer katana and switch off unlimited HP. Check socketed shards if you used Lightning on the Chaos Deathly Sword or Morgan’s Chaos hammer. Their Lightning bonus lines now boost Wind, and you keep the points. Socketed shards stay as you left them.

## How quickly can a strong build win?

Estimated median seconds of combat for a repeat clear at one landed hit per second. Both Spirit columns include max Codex and Aid. Spirit is active only while alive at 30% HP or less.

| Encounter | Ordinary bonuses | Max build without Spirit | Spirit +70% | Spirit +100% |
| --- | ---: | ---: | ---: | ---: |
| Rift IV, Legendary +60 | 192 | 71 | 43 | 37 |
| Rift V, Mythical +65 | 225 | 100 | 64 | 57 |
| Rift VI, Chaos +70 | 212 | 98 | 65 | 56 |
| World Boss grades 1–5 | 63 | 25 | 17 | 14 |
| World Boss grades 6–10 | 63 | 30 | 20 | 18 |
| World Boss grades 11–15 | 77 | 35 | 22 | 19 |
| Bridge league 6 checkpoints | 31 | 14 | 9 | 9 |
| Bridge league 7 checkpoints | 42 | 20 | 13 | 12 |
| Bridge league 8 checkpoints | 31 | 17 | 11 | 10 |
| NG+5 named opponents | 23 | 11 | 6 | 6 |

An optimized build can still beat an individual Bridge or campaign opponent in seconds. The Bridge has short timers and other waves. Most extra HP went to the key fights. The 15 rival floors and base campaign retain their existing tuning. The two wardens of the Empty Throne share one room’s HP budget. Each has its own health and resistances. Against Morgan, deal with the knights first.

**How to read the estimates.** Ordinary builds use S+ MAX equipment, no polish, +36% direct damage bonuses, +18% status and Codex 4. Optimized builds use level 120, max polish, +100% direct and status bonuses, Codex 9 and Aid 11. The model chooses a suitable available weapon from three tested classes per room. It applies resistances, expected critical hits, status effects and a 12% super-combo share. It counts group targets one at a time, assumes sustained low HP for Spirit, and leaves out travel, misses, deaths, phase changes, temporary skills and hits on multiple targets at once.

All 28 Rift rooms also had a modeled route using previous-tier gear within the 600-second timer at 1.2 seconds per contact. The tightest estimates were 547 seconds in IV, 484 in V and 544 in VI. That leaves little margin for misses or phase changes in a few fights. These are estimates, and a live clear can take longer.

## Reading the new attacks

The original Overwatch’s long windup and quick follow-up, Vidar’s irregular rhythm and Dust’s clustered casts informed the design. A held weapon can now lead into a short follow-up. Watch where the shoulders and weapon point before rolling. Cross a locked charge sideways, step between converging strikes or move inside a ring. Leaving melee range can provoke a pursuit. The bosses use authored motion on existing rigs, with some shared basic actions.

## What was checked

- 714 automated tests and seven separate installer rollback tests passed. A copy of the save was used for inventory checks.
- Both release clients passed 78 preview and 126 damage checks each using the game assemblies with simulated Unity dependencies. The same test hit dealt 10,842 without Spirit, 18,432 at +70%, and 21,684 at +100%.
- Tests covered 76 actors, 211 phase configurations and 289 moves per client. Each build passed 31,914 centered melee contact checks. Each of 119,412 threatened open-floor samples had at least three escape directions within 3.14 game units. Walls, simultaneous attacks and device latency can reduce that margin.
- Independent checks reproduced the encounter estimates, the 28 first-clear routes and 135 PvE Bridge floor estimates. The guide uses separate recommendations for ordinary and optimized builds.
- A level 111 test character in the isolated Android guest lost to Crown with unlimited HP off. The server closed the attempt. With unlimited HP on for the retry, Crown attacked alone, then Veil, then both together. The cycle repeated. A menu crash found during testing was fixed. A separate Android System UI hang during an emulator update cleared after a fresh boot.
- This was targeted live testing plus automated coverage. There was no physical Galaxy S24 test or full manual playthrough of every fight.
