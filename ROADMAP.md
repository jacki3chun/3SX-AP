# Roadmap

The queue for the next build. Items are built together in one batch, then tested in one session.

## Built, not yet tested in game (batch of 2026-12-05, protocol 5)

Generation tests pass for every option combination tried, and the client logic passed a scripted session. Nothing
below has been played yet.

- Options: `lock_characters` for free_pick, `locked_mechanics`, `include_round_checks`, `include_finish_checks`.
- Goals: `goal_clears`, `goal_distinct_characters`, `goal_final_grade`, `goal_full_arsenal`, `goal_no_continue`,
  `goal_check_percentage`. `/goal` in the client.
- Score logging (game log and client), EnergyLink deposits logged in the client.
- Performance hints (5) and own-check scouts.
- Traps (seven), trap banner, countdown in the strip, TrapLink.
- DeathLink with the perfect-round shield.
- Gifting (receive as boosts or traps, refund the rest, automatic sending).
- EnergyLink.
- Notification strip, unlocked characters listed in the strip on the select screen.
- Packaging as 3SX-AP with the apworld, guide and source.

To check in the first session: the strip's position and that its background sits behind the text; the trap sound
(game sound 0xB6, a guess); that the taunt trap triggers the taunt; that DeathLink ends the round cleanly; the
locked character marker (only a list in the strip for now: portrait labels need on-screen positions).

## Built after the first play feedback (compiled, game build not yet installed)

- `early_buttons` (default 2): buttons in your own first checks, one of the other kind than the starting button.
- Notification sounds: item sound for items, gifts, hints and the goal; alert sound for traps and DeathLink.
  `/sound`, `/itemsound`, `/alertsound` in the client.
- Item explanations the first time each kind arrives, and `/explain`.
- Grab (LP+LK), Universal Overhead (MP+MK, new mechanic item) and Taunt (HP+HK) work with the pair pressed together
  even if those buttons are locked. Renamed Throw -> Grab, Throw Break -> Grab Break, Personal Action -> Taunt.
- When a special item arrives, the strip names the move it gives the character being played ("Hugo special 1:
  360+P"; per-character items name their own character). `/moves CHARACTER` lists them (inputs decoded from the game's command tables by tools/gen_moves.py).
- `shared_specials` (progressive default / numbered) and `super_art_unlocks` (progressive default / numbered):
  progressive specials unlock the next special of whoever you play; progressive Super Arts are claimed by the first
  pick (saved in super_arts.txt).
- Protocol 6. Seeds from protocol 5 keep the universal overhead unlocked.
- Fixes from play: Super Art false alarms (stock reset at a new fight, then blocked/parried Super Arts) now use the
  hit's attack kind and the game's block/parry decision; cancels are never locked (Super Art Cancels retired, its ID reserved);
  `locked_mechanics` default is now Grab, Taunt and Universal Overhead (Quick Stand since 2026-12-09; Jump, High Jump, dashes, Target
  Combos, Grab Break and the four parries work from the start unless added); the special move is named when its item arrives instead of when it's used.
- Logic: arcade fight and round-win checks are priority (real items first, filler to optional checks); up to 4 locked
  mechanics count as abilities; `fight_requirement_scale` is now the share of the kit Gill expects (0-100, default
  85, rising evenly from fight 4), applied at 80% in per_character; per-character specials capped at 5 in logic.
  Game page has a table and suggested values per group size.
  `all_buttons_by_fight` (default 7): fight 7 on (rounds, grades, Gill, final grades) also needs all six buttons.
  To test in a multiworld: whether it holds players up waiting on others.
- `trap_timing` (on_setback default / immediate): traps wait for a round lost, a stun or a Super Art hit (CPU spends a
  stock and hits within 3 s); after 3 fights without a setback, one gets through per fight. Old seeds get on_setback.
- Notification strip: border in the message color, white flashing border for new messages (1.25 s), taller strip,
  drawn in front of every game layer (was behind "Press Start" for P2).
- No self-sabotage by default: `trap_percentage` 0, `receive_traps` off (trap gifts refunded, TrapLink traps ignored).
- `send_traps` (on_setback default / on_success / off): the game writes `setback` / `success` events; the client
  sends a Trap-trait gift to a random box that explicitly wants "Trap" (every setback, being perfected counts twice, max 6 a minute). `send_traps_traplink`
  (default on) also bounces it on TrapLink (names: Stun / Freeze / Damage / Reverse Trap, to check against the
  TrapLink spreadsheet's games tab). TrapLink itself stays mirror-only (default on). Conventions checked on the
  Archipelago wiki: TrapLink mirrors received traps; the Trap gift trait is the intended way to send traps.

## Built 2026-12-09 (apworld 0.2.0, no game rebuild)

- Item grid in the client (gui.py): buttons, specials, Super Arts, EX, locked mechanics, characters (first in
  per_character, tap one to show it), arcade fights, goal lines. Kivy shapes and text only (no game art).
- Universal Tracker: slot data carries the seed's options (`options`) and `ut_can_gen_without_yaml` is set, so UT's
  own tracker window can rebuild the logic (older seeds fall back to defaults). 0.2.1 took UT out of our client:
  building on its classes risked breaking the client on UT updates, and for a linear arcade the grid is enough.
- Quick Stand unlocked by default (16 tools in free_pick logic).
- Later: rows or a count for optional checks (rounds, finishes, bonus stages, grades, skills); character faces
  exported by 3SX from the player's own game files (with the select screen "LOCKED" labels).

## Waiting on a play session

- **Credit sound.** Find the "credit inserted" sound number with `/sound`, then make it the default item sound
  Done: 107, then 151 (louder over the end-of-fight sounds).

- **Grade letters.** The game logs `[AP] Fight N graded: grade=X final_grade=Y` (grade indexes 0..31). Note the
  letters shown on screen, then rename the grade checks and set real thresholds (slot data, no game rebuild).
- **Bonus stage numbers.** Confirm the car logs `result=1` when destroyed, and the basketballs' `result` is the number
  parried.
- **Special move names.** Inputs are decoded now; real names are optional. Check the moves with super-style inputs
  counted as specials: Gill 1-2, Ibuki 8, Oro 1, Twelve 3, Akuma 11-12 (QCF x2). If they're Super Art versions, they
  should leave the special list (numbering change, protocol bump).

## Queue

### Fight money and shop (low priority)
- Arcade score becomes fight money, saved in server data storage.
- Shop in the client:
  - Checks: "Shop Item 1..N" with rising prices.
  - One-fight boosts: button / special / Super Art rental, full meter start, extra life, damage boost, easier CPU,
    longer round timer.
  - Protection: trap shield, continue token.
  - Information: scout one of your own checks.
  - Gifts to send (if gifting is built).
  - Cosmetic: alternate colors.

### Later
- Calibrate EnergyLink amounts against what other EnergyLink games deposit in an hour.
- "LOCKED" labels on the select screen portraits.
- Speed gifts: refunded for now (the round timer is already at its 99 maximum by default).
- Public GitHub fork; telling the 3SX developers (the user's call).

