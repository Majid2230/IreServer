# Ire • Solo Edition

Open **Play Ire Expansion.command** in the folder above this one. Keep this folder beside the launcher. Leave Terminal open while playing. If Docker Desktop has restarted, the game may need several minutes to start. During a cold boot, a dark screen or the Android desktop can appear before the game loads.

Choose your starting option and click **Create**. Click the name field and type with the Mac keyboard. Use 2 to 20 letters or digits. If you see the Android keyboard, finish with Return. You can use the pointer for every on-screen button.

## Controls

| Input | Action |
| --- | --- |
| Click or drag | Tap, swipe, scroll or use the movement stick |
| Arrow keys | Move, including diagonals |
| Tab | Switch between typing and combat keys |
| A / S | Green attack / Red attack |
| D / F | Dodge / Guard |
| Q / W / E | Skill / Potion / Target |

The window title shows which keyboard mode is active. It starts in typing mode. Press **Tab** when you want the combat shortcuts. You can hold an arrow while attacking. On this Mac the player uses software emulation. Let the loading screen finish and give the game time to register a tap before pressing again.

## Virtual shop budget

Each character has **$1,000 in virtual USD per day** for offers that originally cost real money. The budget resets at 3 a.m. in Riyadh (00:00 UTC). Unused funds expire at reset. No real money changes hands.

Open an offer to see its virtual price at the top of its description. A button showing zero gems means the offer costs no gems. After character creation, the Mac window shows the remaining virtual balance below the game. A purchase that would exceed the balance is declined in full.

Regular currency purchases, trades, free draws and earned rewards do not use this allowance. A subscription uses the budget once when claimed. Its later deliveries cost nothing. Individual item limits still apply.

## Stopping and returning

Finish a fight and wait for its reward screen before quitting if you want the win saved. Close the **game window** and let Terminal report suspension. Open the same launcher to return. A full Docker or computer restart can close the current scene. The server retains confirmed progress.

Once you have a character, a normal window close also saves a local snapshot under `.runtime/backups` inside the edition folder. The launcher leaves backups untouched when it resumes.

The edition has its own Android installation and one local character in the Docker volume `ire-solo-edition-saves`. Keep that volume and leave the original game's launcher in place. You can play offline after installation. The player and server communicate inside a private network on this Mac. No outside account or payment is needed.

The package is for personal use with your supplied game files on this Apple Silicon Mac. Keep the game data, local images and server together.

## What was tested

The launcher reached a fresh character screen on this Mac, resumed it and suspended it again. A separate Android test profile was used to play combat, collect rewards and reload progress. I confirmed audio output from the Android preview. The idle selection screen can be quiet. I left Mac speaker playback untested.

All 456 automated tests passed. A separate simulation checked the campaign path through 379 stage clears. I haven’t manually played every encounter. A disposable character confirmed that the installed server build rejects purchases over budget and preserves the balance after restarting.
