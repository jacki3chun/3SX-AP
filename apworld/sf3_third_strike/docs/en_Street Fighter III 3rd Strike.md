# Street Fighter III 3rd Strike

## What does randomization do to this game?

You play Arcade mode in 3SX, a native PC port of the PS2 version. You start with one heavy attack button (Heavy Punch
or Heavy Kick, configurable). Two more buttons (`early_buttons`) are placed in your first checks, one of them a punch or kick to go with your starting button. Everything else is an item:

- The other five attack buttons
- Special moves, Super Arts and EX moves
- Universal mechanics (`locked_mechanics`). Locked by default: grab, taunt and universal overhead.
  Working from the start unless you add them: jump, high jump, dashes, target combos, grab break, quick stand and
  the four parries (high, low, air, red). Cancels (normals into specials or Super Arts, specials into Super Arts) are never
  locked. Grab (LP+LK), universal overhead (MP+MK) and taunt (HP+HK) work
  with the two buttons pressed together even if those buttons are still locked.

### Character modes

- **free_pick (default):** pick any character at any time. Moves unlock for everyone, and one arcade run holds all
  the checks. Each "Progressive Special Move" unlocks the next special of whoever you play (`shared_specials:
  numbered` uses "Special Move 1" to "9" instead, fixed move numbers). "EX Moves" unlocks EX for everyone.
- **Super Arts:** each "Progressive Super Art" lets you use one more Super Art, and the first one you pick at the
  selection becomes yours for that character, so your favorite comes first (`super_art_unlocks: numbered` uses
  "Super Art I", "II" and "III" instead). In per_character mode they're per character ("Ryu Progressive Super Art").
- When a special move item arrives, the strip names the move it gives the character you're playing ("Hugo special 1:
  360+P"). `/moves CHARACTER` in the client lists any character's special moves with their inputs.
- **per_character:** characters are items too, every move of every character is its own item ("Ken Special Move 3"),
  and each character has their own arcade checks. Meant for playing arcade with several characters.

## What are the checks?

free_pick:
- Winning each of the 10 arcade fights, and winning a round in each fight
- Finishes: Super Art finish, chip KO, perfect round, time over win and judgement win (judgement only holds filler)
- Bonus stages: destroying the car, and parrying 5, 10, 15 and 20 basketballs (parries always work there)
- Grades: a good grade in each fight, and three tiers of final grade when you clear arcade
- Skills: 3, 5 and 8 hit combos, and 10, 25 and 50 parries

The hardest checks (top final grade, 20 balls, 8-hit combo, 50 parries) only hold filler by default.

per_character: for each included character, winning each of the 10 arcade fights, a Super Art finish and a perfect
round.

There are more checks than items (about 50 checks for 33 items with the defaults), so some checks hold filler
("Fighting Spirit", which does nothing). Arcade fight and round wins are priority checks: they hold real items first,
so the filler ends up in the optional checks (combos, parries, grades, bonus stages, finishes).

## How equipped will I be? (Fight Requirement Scale)

`fight_requirement_scale` decides how much of your kit the game guarantees before the later arcade fights. What
counts: the 6 buttons, specials (4 in free_pick, up to 5 per character), 2 Super Arts, EX and up to 4 locked
mechanics: 16 in free_pick with the default locks. Fights 1-3 are always free; from fight 4 the requirement rises evenly up to the scale's
share at Gill (fight 10). In per_character mode it's applied at 80%, since each character has only ~12 checks.

| Scale | Fight 4 | Fight 7 | Gill (fight 10) |
|-------|---------|---------|-----------------|
| 100   | 3       | 10      | 16 (everything) |
| 85    | 2       | 8       | 14              |
| 70    | 2       | 7       | 12              |
| 50    | 2       | 5       | 8               |
| 0     | 0       | 0       | 0               |

(free_pick with the default locks, out of 16. A higher scale doesn't make fights harder: it makes sure your tools come before them.)

### Suggested settings

- **Solo, or learning the game (1 player):** 85 (default). Every tool you're going to get arrives in your own
  checks anyway; this makes sure most of them come before the boss.
- **Small group (2-6 players):** 85. Your items are spread over a few worlds; the others' early checks unlock you
  for the next fights, and you rarely wait long.
- **Big multiworld (8+ players):** 60-70. Your items are spread over many worlds and some players progress slowly.
  A strict requirement means waiting on them more often; a lower one lets you keep playing with what you have.
- **Async, or players who play at very different times:** 50-60, for the same reason.
- **Veterans who want a challenge:** 30-50: you'll often face the later fights short of tools. 0 means you may
  reach Gill with a single button.

Related options that change how equipped you feel:

- `all_buttons_by_fight` (default 7): all six attack buttons are guaranteed by this fight, on top of the scale.
  Without the mediums or a full set of punches and kicks, Gill is very hard. 0 turns the guarantee off.
- `early_buttons` (default 2): extra buttons placed in your first checks.
- `include_skill_checks`, `include_round_checks`, `include_finish_checks`, `include_grade_checks`,
  `include_bonus_stages`: turning some off means fewer checks, less filler and a shorter run.
- `locked_mechanics`: fewer locked mechanics means fewer items to find (Jump is unlocked by default).

## What's the goal?

Clear Arcade (beat Gill, fight 10). Options can ask for more, and every condition must be met:
- `goal_clears`: clear Arcade several times
- `goal_distinct_characters`: with this many different characters
- `goal_final_grade`: a clear with a final grade at or above a tier
- `goal_full_arsenal`: every locked button, special, Super Art and EX item first
- `goal_no_continue`: a clear without losing a match
- `goal_check_percentage`: a share of your checks done

Use `/goal` in the client to see your progress.

## Traps

### Sabotaging others

With `send_traps: on_setback` (default), playing badly sabotages the other players, like DeathLink for small things:
when you lose a round, get stunned or get hit by a Super Art, a trap is sent to every player with TrapLink on (about
40 games support it), and as a gift (with the "Trap" trait) to a random player whose game accepts trap gifts.
`on_success` sends them for perfect rounds, Super Art finishes and fights won without losing a round instead; `off`
never sends any. Every setback sends one (being perfected is two: the round and the perfect), up to 6 a minute. Players without TrapLink or trap gifts are never affected.
`send_traps_traplink: false` keeps them to gifts only (TrapLink usually only shares traps players receive).

### Traps on you

By default nothing sabotages you: `trap_percentage` is 0 and `receive_traps` is off (trap gifts are sent back,
TrapLink traps ignored). If you want traps too, part of your filler can be traps (`trap_percentage`,
`trap_weights`): Hit Trap (lose 10% life), Stun Trap (the next hit dizzies you), Meter Drain, Button Jam (a button
stops working for 20 seconds), Reversed Controls (15 seconds), CPU Rage (the next fight at the highest difficulty) and
Taunt Trap. `receive_traps` also lets trap gifts and TrapLink traps from others hit you. Traps are announced a second
before they hit.

With `trap_timing: on_setback` (default), a trap you receive waits until something goes wrong for you: losing a
round, getting stunned or getting hit by a Super Art. One trap per setback; a trap that waits through 3 fights without
a setback hits anyway. `immediate` makes traps hit as soon as they arrive.

## Multiworld links

- **DeathLink:** losing an Arcade match sends a death. A death from someone else costs you the round you're playing;
  outside a fight it's ignored. A perfect round earns a shield that blocks one death.
- **TrapLink** (on by default): trap items you receive are shared with other TrapLink games; theirs only reach you with
  `receive_traps`.
- **Gifting:** gifts with Heal, Damage, Armor or Energy traits become one-fight boosts, trap gifts become traps, and
  anything else goes back to the sender. Perfect rounds and top grades send gifts to a random player whose game
  accepts them.
- **EnergyLink:** wins, grades, perfect rounds, bonus stages and clears add energy to the team pool
  (`energy_multiplier`).

## Performance hints

Top performances (an S-tier final grade, all 20 basketballs, top grades in fights 7 to 10) reveal where one of your
progression items is (`performance_hints`, 5 by default). Good grades reveal what one of your own checks holds.

## Notifications

Items, traps, DeathLink, gifts and hints show in a strip in the top right corner of the game.

## Item grid and tracker

The client shows an item grid beside its log: buttons, specials, Super Arts, EX, the seed's locked mechanics,
characters (per_character: tap one to see their moves) and arcade fights won. With
[Universal Tracker](https://github.com/FarisTheAncient/Archipelago/releases) installed, it adds a Tracker tab with the
checks in logic and outlines the arcade fights in logic. Seeds save their options in the slot data for this; seeds
generated before 0.2.0 are tracked with default options.

## Which item is which special move?

For now special moves are numbered in the order of the game's command table. They'll get real names once each one
has been checked in game.
