#ifndef PORT_ARCHIPELAGO_AP_IDS_H
#define PORT_ARCHIPELAGO_AP_IDS_H

// Archipelago item and location IDs.
//
// KEEP IN SYNC with apworld/sf3_third_strike/ids.py: both sides compute the same numbers.
// Bump AP_PROTOCOL_VERSION whenever the numbering or the file protocol changes.

#define AP_PROTOCOL_VERSION 6

#define AP_ID_BASE 3300000

// ---- Items (AP_ID_BASE + offset) ----

// Attack buttons: offsets 1..6 in the order LP, MP, HP, LK, MK, HK
#define AP_ITEM_BUTTON_FIRST 1
#define AP_BUTTON_COUNT 6

// Mechanics: offsets 20..(20 + AP_MECHANIC_COUNT - 1), see ap_mechanics in archipelago.c
#define AP_ITEM_MECHANIC_FIRST 20
#define AP_MECHANIC_COUNT 15

// Character unlock: 100 + character id (see constants.h Character)
#define AP_ITEM_CHARACTER_FIRST 100

// Special move: 200 + character * 16 + ordinal
#define AP_ITEM_SPECIAL_FIRST 200
#define AP_SPECIALS_PER_CHARACTER 16

// Super Art: 600 + character * 4 + art (0..2, the order of the Super Art select screen)
#define AP_ITEM_SUPER_ART_FIRST 600
#define AP_SUPER_ARTS_PER_CHARACTER 4

// EX moves for one character: 700 + character
#define AP_ITEM_EX_FIRST 700

// Shared moves (free-pick mode): unlock a slot for every character.
// Special move slot k unlocks ordinal k of every character, and k + 9, k + 18, ... for characters with more.
#define AP_ITEM_SHARED_SPECIAL_FIRST 800
#define AP_SHARED_SPECIALS 9
// Progressive special move (free-pick): each copy unlocks the next special of every character
#define AP_ITEM_PROGRESSIVE_SPECIAL 809
// Universal Overhead became a mechanic in protocol 6; older seeds keep it unlocked
#define AP_MECHANIC_OVERHEAD 14
// Super Art I/II/III for every character: 820 + art
#define AP_ITEM_SHARED_SUPER_ART_FIRST 820
// EX moves for every character
// Progressive Super Art: each copy lets you use one more Super Art (the first ones picked). Shared item 823;
// per character, the unused 4th slot (600 + character * 4 + 3)
#define AP_ITEM_PROGRESSIVE_SUPER_ART 823
#define AP_PROGRESSIVE_SUPER_ART_SLOT 3
#define AP_ITEM_SHARED_EX 830

// ---- Per-character locations (AP_ID_BASE + 10000 + character * 20 + n) ----

#define AP_LOCATION_FIRST 10000
#define AP_LOCATIONS_PER_CHARACTER 20

// n = 0..9: win arcade fight n+1 (fight 10 is Gill)
#define AP_LOC_FIGHT_FIRST 0
#define AP_ARCADE_FIGHTS 10
// n = 10: win a match with a Super Art finish
#define AP_LOC_SUPER_ART_FINISH 10
// n = 11: win a round without taking damage
#define AP_LOC_PERFECT 11

// ---- Shared locations, any character (AP_ID_BASE + 20000 + n) ----

#define AP_SHARED_LOCATION_FIRST 20000
// n = 0..9: win arcade fight n+1
#define AP_SLOC_FIGHT_FIRST 0
// n = 10..19: win a round in arcade fight n-9
#define AP_SLOC_ROUND_FIRST 10
#define AP_SLOC_SUPER_ART_FINISH 20
#define AP_SLOC_CHIP_FINISH 21
#define AP_SLOC_PERFECT 22
#define AP_SLOC_TIME_OVER_WIN 23
#define AP_SLOC_JUDGEMENT_WIN 24
// Bonus stages (on by default in Extra Options): car after fight 3, basketballs after fight 6
#define AP_SLOC_BONUS_CAR 25
#define AP_SLOC_BONUS_BALLS_10 26
#define AP_SLOC_BONUS_BALLS_20 27
// n = 28..37: arcade fight n-27 won with a grade at or above the seed's per-fight threshold
#define AP_SLOC_GRADE_FIRST 28
// n = 38..40: arcade cleared with a final grade at or above tier 1, 2, 3 (thresholds from the seed)
#define AP_SLOC_FINAL_GRADE_FIRST 38
#define AP_FINAL_GRADE_TIERS 3
#define AP_SLOC_BONUS_BALLS_5 41
#define AP_SLOC_BONUS_BALLS_15 42
// n = 43..45: land a 3, 5, 8 hit combo
#define AP_SLOC_COMBO_FIRST 43
#define AP_COMBO_TIERS 3
// n = 46..48: parry 10, 25, 50 times (counted since the game was started)
#define AP_SLOC_PARRY_FIRST 46
#define AP_PARRY_TIERS 3
#define AP_SHARED_LOCATION_COUNT 49

#endif
