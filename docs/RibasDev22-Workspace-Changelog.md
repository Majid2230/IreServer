# RibasDev22 Workspace — development changelog

**Scope:** IreServer 2.5.1 / Solo Edition 48 source tree  
**Branch:** `RibasDev22-Workspace`  
**Starting point:** [bae819b](https://github.com/Majid2230/IreServer/commit/bae819b32e32f756337fc9c0347565f0e42ad9be)  
**Last implementation commit:** [02ca7ba](https://github.com/Majid2230/IreServer/commit/02ca7ba5f34ef62381df4627fe2b783f0aea20b2)

These changes are intended to improve the existing client/server implementation, restore ordinary gameplay behavior, and reduce regressions. They do not introduce a new campaign or replace the native protocol. No changes were pushed to the upstream `master` branch.

> **Release status:** source changes only. The APK checked into the repository has not been rebuilt or updated by these commits. The revised managed client needs a successful build against the matching game assemblies and a real gameplay test before it can be described as a verified release.

## Round 1 — Native damage and removal of test controls

[9f755bd — Restore native player damage and retire private developer controls](https://github.com/Majid2230/IreServer/commit/9f755bd75f1157401691260ebc0c245f6f7d1be3)

### Native player damage and death

The previous `PracticeHP` component enabled its test protection by default for character 10000. It intercepted the normal `PlayerController.OnDamage` → `HP.OnDamage` call, passed a suspended/protected flag, and restored missing HP. Separate hooks prevented certain finishing moves from killing that character.

- Removed `expansion/PracticeHP.cs` and its managed assembly patch hooks.
- Restored the direct native health deduction and death calls, including the paths used by part-release and groggy finishers.
- Kept ordinary guard, dodge, resistances, hit reactions, quest recording, and legitimate passive effects in place.

**Expected result:** ordinary enemy hits can reduce the player's health and lethal hits can trigger native death processing. The interception was a confirmed source-level cause of missing damage for the test character; other damage or balance problems still require device testing.

### Developer controls and legacy saves

- Removed the Developer panel from the title screen and its unlimited-HP and unlimited-supplies controls.
- Retired the server-side test supply activation and automatic replenishment paths. Old setting requests cannot reactivate these functions; the read-only journal keeps its existing response format.
- Reclaimed previously issued temporary resources using the saved loan ledger. Legitimate progression records and untracked earned rewards are not deliberately reset.
- Disabled the test-only all-element and all-status combat handling for the private test katana. Existing copies of this specific weapon are moved to an archive in the player record during login; if it occupied the weapon slot, a native starter weapon is restored when necessary. Its historical catalog entry remains for compatibility.
- Preserved authenticated server administration separately from the player-facing test controls.

**Save migration note:** the archived weapon record is retained in the save rather than silently erased. Take a backup before testing with an existing character, particularly if that character previously used developer supplies or equipment.

### Connection and journal behavior

- Added a ten-second deadline to the client bootstrap connection check.
- Added a bounded retry interval (2–8 seconds) using real time, so an unavailable endpoint does not leave the startup coroutine waiting forever on an individual request.
- Simplified the journey journal to read-only synchronization. Parsed records replace the previous journal snapshot only after successful parsing, reducing inconsistent displays after an interrupted response.
- Removed test replenishment bookkeeping from inventory capacity and reforge paths, so those paths use ordinary resource and slot handling.

## Round 2 — Actual damage reporting and session recovery

[dd95b51 — Improve combat reporting, session retry recovery and read-only probes](https://github.com/Majid2230/IreServer/commit/dd95b51dd8b7366a9833720d53d79f5896cec57f)

### Combat reporting

The old battle report used the nominal hit damage before the native health calculation completed. A prevented or modified hit could therefore inflate damage dealt or received.

- The managed patch now samples actual health loss immediately after the native HP subtraction, before the existing post-damage passive processing.
- The report uses the difference between pre-hit HP and post-hit HP, capped by health available before the hit, rather than the predicted amount.
- Damage dealt, damage taken, damage-over-time totals, critical hit counts, and strongest-hit statistics are based on recorded landed damage. Explicitly suppressed hits are considered separately from actual HP loss.
- The instrumentation does not replace the underlying damage formula.

### Combat lifecycle and stability

- Reset the evade-contact state after death and reset the observer when the local player instance changes. This prevents an unfinished evade window from carrying over to a different character.
- Guard against missing player or inventory references during equipment initialization.
- Skip relic processing while a game is suspended or the actor is a network player.
- Validate hazard source, positive attack rate, and rendering object availability before handling a floor hit.

These are lifecycle and defensive checks, not a blanket boost to enemy damage.

### Rift result recovery

The existing server cached one completed tagged Rift result so the client could recover from a lost response. The cache was consumed by the first retry.

- Repeated requests with the exact same transport identity and committed character state may now reuse the original successful response within its original 60-second deadline.
- Replaying a cached response does not re-enter the gameplay transaction, grant rewards again, or advance progress a second time.
- Different requests still invalidate the cache. A changed save, changed session, expired deadline, or server restart prevents reuse. The deadline does not slide with retries.
- Only this existing tagged Rift result path is covered; this is not a general resumption protocol.

### Server status probes

The reserved client status probes (82900 and 82902) are read-only. They now bypass the full write transaction and associated database copy, progression migration and encounter processing while retaining the existing response contract and account resolution.

## Round 3 — Save integrity, asset delivery, and emulator stability

[02ca7ba — Protect save commits and recover stalled display connections](https://github.com/Majid2230/IreServer/commit/02ca7ba5f34ef62381df4627fe2b783f0aea20b2)

### Safer save commits

- Track the underlying save file identity using device, inode, modification timestamp, size, and change timestamp rather than relying only on modification time.
- Check that the source save has not changed before serializing a new snapshot and again immediately before replacing it with the flushed temporary file.
- Abort and roll back the in-memory transaction when an externally restored or replaced save is detected, preserving that external file.
- Reject nested write transactions explicitly rather than allowing an inner transaction to publish the outer transaction's incomplete changes.
- Clean up equipment preset references to removed inventory serials even for profiles still using an older XP curve.
- Include the stronger save identity in the existing Rift result cache guard.

This is an optimistic conflict check within the existing single-server architecture. It does not make a shared JSON file safe for unrestricted concurrent writers across separate server processes.

### Asset delivery and health checks

- Versioned static bundles now permit private cache storage with mandatory revalidation using the existing ETag support. A matching conditional request can receive a 304 without another full bundle download.
- Revision markers and gameplay responses remain non-cacheable.
- Missing or inaccessible files during a patch replacement are reported as missing or temporarily unavailable instead of causing an unhandled file error in the health or bundle endpoint.

Actual download savings depend on client and intermediary cache behavior. No FPS or throughput improvement has been measured.

### Android emulator viewer

The desktop viewer previously had no deadline for a frame that never arrived or an input pipe that stopped accepting bytes.

- A 15-second watchdog now detects stalled frame delivery and input writes.
- Partial write progress refreshes the write watchdog, and a received frame clears the outstanding frame watchdog.
- A stalled viewer reports a reconnect error; the user can reopen the viewer without deliberately restarting the entire guest or server.
- Existing one-frame-in-flight behavior, duplicate frame suppression, asynchronous input, and partial-write handling are preserved.

## Validation and remaining work

| Area | Validation performed | Remaining |
| --- | --- | --- |
| Python source | Syntax compilation of changed Python files | Complete repository test suite |
| Developer controls | Isolated source-contract and legacy-setting checks | Managed client build and in-game verification |
| Save migration | Isolated tests using disposable data for recorded temporary resources, weapon archive, fallback weapon and preset cleanup | Existing full saves and full integration suite |
| Combat reporting | Source-contract test for the native HP subtraction hook | Compiled assembly and real combat, including lethal hits, evasion, guard, damage-over-time and revival |
| Rift recovery | Isolated request/replay simulation; regression tests added/updated | Full encrypted BMNet integration tests |
| Save conflicts | Disposable-file simulation of replacement with identical timestamp and nested transaction rollback | Multi-process deployment policy; full HTTP integration |
| Viewer | All nine headless viewer tests passed, including real pipe and timeout scenarios | Live Android guest / physical device performance measurements |
| Asset delivery | Source checks and integration test added for conditional requests | Live Flask HTTP test and actual client caching behavior |

### Recommended verification sequence

1. Back up the existing character save and use a disposable copy during testing.
2. Build the managed client using the repository's existing build process and its matching original inputs.
3. Verify normal enemy health deduction, lethal hits, legitimate defensive mechanics, and revival.
4. Check a previously affected test character: developer options should be absent and archived test gear should not be usable.
5. Verify interrupted Rift result requests do not duplicate progression or rewards.
6. Run the repository's full automated suite and check viewer recovery, conditional bundle requests, and gameplay performance.

No benchmark figures or APK release claims are made here. The changes are intended to preserve the existing behavior and improve fidelity, reliability and maintainability of the current implementation.
