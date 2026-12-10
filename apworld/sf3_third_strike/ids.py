"""Item and location IDs.

KEEP IN SYNC with 3sx/src/port/archipelago/ap_ids.h: the game computes the same numbers.
Bump PROTOCOL_VERSION whenever the numbering or the file protocol changes.
"""

PROTOCOL_VERSION = 6

ID_BASE = 3300000

# Items (ID_BASE + offset)
ITEM_BUTTON_FIRST = 1
ITEM_MECHANIC_FIRST = 20
ITEM_CHARACTER_FIRST = 100
ITEM_SPECIAL_FIRST = 200
SPECIALS_PER_CHARACTER = 16
ITEM_SUPER_ART_FIRST = 600
SUPER_ARTS_PER_CHARACTER = 4
ITEM_EX_FIRST = 700
# Shared moves (free-pick mode): unlock a slot for every character
ITEM_SHARED_SPECIAL_FIRST = 800
SHARED_SPECIALS = 9
# One item, SHARED_SPECIALS copies: each unlocks the next special of whoever you play
ITEM_PROGRESSIVE_SPECIAL = 809
PROGRESSIVE_SPECIAL_ITEM = "Progressive Special Move"
ITEM_SHARED_SUPER_ART_FIRST = 820
# One item, 3 copies: each lets you use one more Super Art (the ones you pick first)
ITEM_PROGRESSIVE_SUPER_ART = 823
PROGRESSIVE_SUPER_ART_ITEM = "Progressive Super Art"
# Per character: the unused 4th Super Art slot, ITEM_SUPER_ART_FIRST + cid * 4 + 3
PROGRESSIVE_SUPER_ART_SLOT = 3
ITEM_SHARED_EX = 830
ITEM_FILLER_FIRST = 900
ITEM_TRAP_FIRST = 950

# Locations (ID_BASE + LOCATION_FIRST + character * LOCATIONS_PER_CHARACTER + n)
LOCATION_FIRST = 10000
LOCATIONS_PER_CHARACTER = 20
LOC_FIGHT_FIRST = 0
ARCADE_FIGHTS = 10
LOC_SUPER_ART_FINISH = 10
LOC_PERFECT = 11

# Shared locations, any character (ID_BASE + SHARED_LOCATION_FIRST + n)
SHARED_LOCATION_FIRST = 20000
SLOC_FIGHT_FIRST = 0
SLOC_ROUND_FIRST = 10
SLOC_SUPER_ART_FINISH = 20
SLOC_CHIP_FINISH = 21
SLOC_PERFECT = 22
SLOC_TIME_OVER_WIN = 23
SLOC_JUDGEMENT_WIN = 24
SLOC_BONUS_CAR = 25
SLOC_BONUS_BALLS_10 = 26
SLOC_BONUS_BALLS_20 = 27
SLOC_GRADE_FIRST = 28
SLOC_FINAL_GRADE_FIRST = 38
SLOC_BONUS_BALLS_5 = 41
SLOC_BONUS_BALLS_15 = 42
SLOC_COMBO_FIRST = 43
SLOC_PARRY_FIRST = 46

COMBO_TIERS = [3, 5, 8]
PARRY_TIERS = [10, 25, 50]
FINAL_GRADE_TIERS = 3

# Character ids as in the game (constants.h). Gill (0) isn't playable in Arcade, so he's never in the pool.
CHARACTERS = {
    1: "Alex",
    2: "Ryu",
    3: "Yun",
    4: "Dudley",
    5: "Necro",
    6: "Hugo",
    7: "Ibuki",
    8: "Elena",
    9: "Oro",
    10: "Yang",
    11: "Ken",
    12: "Sean",
    13: "Urien",
    14: "Akuma",
    15: "Chun-Li",
    16: "Makoto",
    17: "Q",
    18: "Twelve",
    19: "Remy",
}
CHARACTER_IDS = {name: cid for cid, name in CHARACTERS.items()}

# Number of special-move command slots per character, from pl_cmd_num in cmd_data.c.
# The game numbers them in the same order (see special_ordinal in archipelago.c).
SPECIAL_COUNTS = {
    1: 6, 2: 5, 3: 5, 4: 6, 5: 5, 6: 6, 7: 9, 8: 5, 9: 7, 10: 5,
    11: 4, 12: 5, 13: 4, 14: 14, 15: 4, 16: 5, 17: 6, 18: 7, 19: 4,
}

BUTTONS = ["Light Punch", "Medium Punch", "Heavy Punch", "Light Kick", "Medium Kick", "Heavy Kick"]
PUNCHES = BUTTONS[:3]
KICKS = BUTTONS[3:]

# Order matches mechanic_flags in archipelago.c
MECHANICS = [
    "Grab",
    "Forward Dash",
    "Back Dash",
    "Jump",
    "High Jump",
    "High Parry",
    "Low Parry",
    "Air Parry",
    "Red Parry",
    "Grab Break",
    "Quick Stand",
    "Taunt",
    "Target Combos",
    "Super Art Cancels",
    "Universal Overhead",
]

# Mechanics that work from the start unless added to locked_mechanics
UNLOCKED_BY_DEFAULT = {
    "Jump", "High Jump", "Forward Dash", "Back Dash", "Target Combos", "Grab Break", "Quick Stand",
    "High Parry", "Low Parry", "Air Parry", "Red Parry",
}
# Still in MECHANICS so item IDs don't move, but never an item: cancels always work
RETIRED_MECHANICS = {"Super Art Cancels"}

FILLERS = ["Fighting Spirit"]

# Trap items, and the key the game uses for each (see trap_keys in archipelago.c)
TRAPS = {
    "Hit Trap": "hit",
    "Stun Trap": "stun",
    "Meter Drain": "meter",
    "Button Jam": "jam",
    "Reversed Controls": "reverse",
    "CPU Rage": "rage",
    "Taunt Trap": "taunt",
}

# Least important first: moved to the starting inventory first when there are more items than locations
MECHANIC_SPILL_ORDER = [
    "Taunt",
    "Target Combos",
    "Super Art Cancels",
    "Quick Stand",
    "Universal Overhead",
    "Grab Break",
    "Red Parry",
    "Air Parry",
    "High Jump",
    "Back Dash",
    "Forward Dash",
    "Low Parry",
    "High Parry",
    "Grab",
    "Jump",
]
assert sorted(MECHANIC_SPILL_ORDER) == sorted(MECHANICS)

ROMAN = ["I", "II", "III"]


def character_item(cid: int) -> str:
    return f"{CHARACTERS[cid]}"


def special_item(cid: int, ordinal: int) -> str:
    return f"{CHARACTERS[cid]} Special Move {ordinal + 1}"


def super_art_item(cid: int, art: int) -> str:
    return f"{CHARACTERS[cid]} Super Art {ROMAN[art]}"


def ex_item(cid: int) -> str:
    return f"{CHARACTERS[cid]} EX Moves"


def shared_special_item(k: int) -> str:
    return f"Special Move {k + 1}"


def progressive_super_art_item(cid: int) -> str:
    return f"{CHARACTERS[cid]} Progressive Super Art"


def shared_super_art_item(art: int) -> str:
    return f"Super Art {ROMAN[art]}"


SHARED_EX_ITEM = "EX Moves"


def shared_fight_location(n: int) -> str:
    return f"Arcade Fight {n + 1}"


def shared_round_location(n: int) -> str:
    return f"Arcade Fight {n + 1} - Round Won"


SHARED_FINISH_LOCATIONS = {
    "Super Art Finish": SLOC_SUPER_ART_FINISH,
    "Chip KO Finish": SLOC_CHIP_FINISH,
    "Perfect Round": SLOC_PERFECT,
    "Time Over Win": SLOC_TIME_OVER_WIN,
    "Judgement Win": SLOC_JUDGEMENT_WIN,
}


BONUS_LOCATIONS = {
    "Bonus Stage - Destroy the Car": SLOC_BONUS_CAR,
    "Bonus Stage - Parry 5 Balls": SLOC_BONUS_BALLS_5,
    "Bonus Stage - Parry 10 Balls": SLOC_BONUS_BALLS_10,
    "Bonus Stage - Parry 15 Balls": SLOC_BONUS_BALLS_15,
    "Bonus Stage - Parry All 20 Balls": SLOC_BONUS_BALLS_20,
}


def grade_location(n: int) -> str:
    return f"Arcade Fight {n + 1} - Good Grade"


def final_grade_location(tier: int) -> str:
    return f"Final Grade - Tier {tier + 1}"


def combo_location(tier: int) -> str:
    return f"Land a {COMBO_TIERS[tier]}-Hit Combo"


def parry_location(tier: int) -> str:
    return f"Parry {PARRY_TIERS[tier]} Times"


def shared_location_id(n: int) -> int:
    return ID_BASE + SHARED_LOCATION_FIRST + n


def fight_location(cid: int, n: int) -> str:
    return f"{CHARACTERS[cid]} - Arcade Fight {n + 1}"


def super_art_finish_location(cid: int) -> str:
    return f"{CHARACTERS[cid]} - Super Art Finish"


def perfect_location(cid: int) -> str:
    return f"{CHARACTERS[cid]} - Perfect Round"


def build_item_table() -> dict[str, int]:
    table: dict[str, int] = {}

    for i, name in enumerate(BUTTONS):
        table[name] = ID_BASE + ITEM_BUTTON_FIRST + i

    for i, name in enumerate(MECHANICS):
        table[name] = ID_BASE + ITEM_MECHANIC_FIRST + i

    for cid in CHARACTERS:
        table[character_item(cid)] = ID_BASE + ITEM_CHARACTER_FIRST + cid

        for k in range(SPECIAL_COUNTS[cid]):
            table[special_item(cid, k)] = ID_BASE + ITEM_SPECIAL_FIRST + cid * SPECIALS_PER_CHARACTER + k

        for art in range(3):
            table[super_art_item(cid, art)] = ID_BASE + ITEM_SUPER_ART_FIRST + cid * SUPER_ARTS_PER_CHARACTER + art

        table[progressive_super_art_item(cid)] = (
            ID_BASE + ITEM_SUPER_ART_FIRST + cid * SUPER_ARTS_PER_CHARACTER + PROGRESSIVE_SUPER_ART_SLOT
        )
        table[ex_item(cid)] = ID_BASE + ITEM_EX_FIRST + cid

    for k in range(SHARED_SPECIALS):
        table[shared_special_item(k)] = ID_BASE + ITEM_SHARED_SPECIAL_FIRST + k
    table[PROGRESSIVE_SPECIAL_ITEM] = ID_BASE + ITEM_PROGRESSIVE_SPECIAL
    table[PROGRESSIVE_SUPER_ART_ITEM] = ID_BASE + ITEM_PROGRESSIVE_SUPER_ART

    for art in range(3):
        table[shared_super_art_item(art)] = ID_BASE + ITEM_SHARED_SUPER_ART_FIRST + art

    table[SHARED_EX_ITEM] = ID_BASE + ITEM_SHARED_EX

    for i, name in enumerate(FILLERS):
        table[name] = ID_BASE + ITEM_FILLER_FIRST + i

    for i, name in enumerate(TRAPS):
        table[name] = ID_BASE + ITEM_TRAP_FIRST + i

    return table


def location_id(cid: int, n: int) -> int:
    return ID_BASE + LOCATION_FIRST + cid * LOCATIONS_PER_CHARACTER + n


def build_location_table() -> dict[str, int]:
    table: dict[str, int] = {}

    for cid in CHARACTERS:
        for n in range(ARCADE_FIGHTS):
            table[fight_location(cid, n)] = location_id(cid, LOC_FIGHT_FIRST + n)

        table[super_art_finish_location(cid)] = location_id(cid, LOC_SUPER_ART_FINISH)
        table[perfect_location(cid)] = location_id(cid, LOC_PERFECT)

    for n in range(ARCADE_FIGHTS):
        table[shared_fight_location(n)] = shared_location_id(SLOC_FIGHT_FIRST + n)
        table[shared_round_location(n)] = shared_location_id(SLOC_ROUND_FIRST + n)

    for name, n in {**SHARED_FINISH_LOCATIONS, **BONUS_LOCATIONS}.items():
        table[name] = shared_location_id(n)

    for n in range(ARCADE_FIGHTS):
        table[grade_location(n)] = shared_location_id(SLOC_GRADE_FIRST + n)

    for tier in range(FINAL_GRADE_TIERS):
        table[final_grade_location(tier)] = shared_location_id(SLOC_FINAL_GRADE_FIRST + tier)

    for tier in range(len(COMBO_TIERS)):
        table[combo_location(tier)] = shared_location_id(SLOC_COMBO_FIRST + tier)

    for tier in range(len(PARRY_TIERS)):
        table[parry_location(tier)] = shared_location_id(SLOC_PARRY_FIRST + tier)

    return table


ITEM_TABLE = build_item_table()
LOCATION_TABLE = build_location_table()


# One-line explanations, shown by the client when an item first arrives and by /explain
ITEM_HELP = {
    "Light Punch": "Attack button.",
    "Medium Punch": "Attack button.",
    "Heavy Punch": "Attack button.",
    "Light Kick": "Attack button.",
    "Medium Kick": "Attack button.",
    "Heavy Kick": "Attack button.",
    "Grab": "Throw the opponent: Light Punch + Light Kick up close. Works even if those buttons are locked.",
    "Forward Dash": "Tap forward twice to dash in.",
    "Back Dash": "Tap back twice to dash away.",
    "Jump": "Jumping (up, up-forward or up-back).",
    "High Jump": "A higher, longer jump: tap down, then up.",
    "High Parry": "Tap forward just as a high, middle or jumping attack hits to take no damage.",
    "Low Parry": "Tap down just as a low attack hits to take no damage.",
    "Air Parry": "Parry while you're in the air.",
    "Red Parry": "Parry while you're blocking.",
    "Grab Break": "Escape a grab: press Light Punch + Light Kick when grabbed. Works even if those buttons are locked or Grab is.",
    "Quick Stand": "Tap down as you land after a knockdown to get up faster.",
    "Taunt": "Your character's taunt (Heavy Punch + Heavy Kick, works even if those buttons are locked). "
    "Finishing it gives a small bonus that "
    "depends on the character: more damage, defense or stun.",
    "Target Combos": "Button chains some characters have (special sequences of normal attacks).",
    "Universal Overhead": "A slow hit that must be blocked standing: Medium Punch + Medium Kick. Works even if "
    "those buttons are locked.",
    "Super Art Cancels": "Retired: every cancel always works.",
    "EX Moves": "Stronger special moves for every character: do a special with two buttons. Uses some meter.",
    "Fighting Spirit": "Filler: does nothing. It's what a check holds when there's nothing else to put there.",
    "Hit Trap": "Trap: you lose 10% of your life.",
    "Stun Trap": "Trap: your stun gauge fills, so the next hit dizzies you.",
    "Meter Drain": "Trap: your super meter is emptied.",
    "Button Jam": "Trap: one of your buttons stops working for 20 seconds.",
    "Reversed Controls": "Trap: left and right are swapped for 15 seconds.",
    "CPU Rage": "Trap: your next fight is at the highest CPU difficulty.",
    "Taunt Trap": "Trap: your character taunts on the spot.",
}


def item_help(name: str) -> str:
    """Explanation for any item, including the numbered moves."""
    if name in ITEM_HELP:
        return ITEM_HELP[name]

    if name == PROGRESSIVE_SUPER_ART_ITEM or name.endswith(" Progressive Super Art"):
        return ("Lets you use one more Super Art. The first Super Art you pick at the selection after getting it "
                "becomes yours for that character (one per copy).")

    if name == PROGRESSIVE_SPECIAL_ITEM:
        return ("Unlocks the next special move of whoever you play: with 3 of these, every character has their first 3. "
                "Use /moves to see the order.")

    if name.startswith("Special Move "):
        return (f"Unlocks special move number {name.rsplit(' ', 1)[1]} for every character that has one. "
                "/moves CHARACTER shows what it is for each.")

    if name.startswith("Super Art "):
        return f"Unlocks Super Art {name.rsplit(' ', 1)[1]} for every character: the one you pick after your character."

    if name in CHARACTER_IDS:
        return "A character you can now pick."

    for cid, character in CHARACTERS.items():
        if name.startswith(character + " "):
            rest = name[len(character) + 1:]

            if rest.startswith("Special Move "):
                from .moves import MOVE_INPUTS

                number = int(rest.rsplit(" ", 1)[1])
                inputs = MOVE_INPUTS.get(character, [])
                move = f" ({inputs[number - 1]})" if number <= len(inputs) else ""
                return f"Unlocks {character}'s special move number {number}{move}."

            if rest.startswith("Super Art "):
                return f"Unlocks {character}'s Super Art {rest.rsplit(' ', 1)[1]}."

            if rest == "EX Moves":
                return f"Unlocks {character}'s EX moves (a special with two buttons, uses meter)."

    return ""
