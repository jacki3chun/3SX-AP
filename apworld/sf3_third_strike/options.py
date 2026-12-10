from dataclasses import dataclass

from Options import (
    Choice,
    DeathLink,
    DefaultOnToggle,
    OptionDict,
    OptionError,
    OptionGroup,
    OptionSet,
    PerGameCommonOptions,
    Range,
    StartInventoryPool,
    Toggle,
)

from .ids import CHARACTERS, MECHANICS, RETIRED_MECHANICS, TRAPS, UNLOCKED_BY_DEFAULT


class CharacterMode(Choice):
    """free_pick: moves unlock as shared slots ("Special Move 2", "Super Art II", "EX Moves") that work for whoever
    you play, and the checks come from a single arcade run with any character.
    per_character: characters are items, every move of every character is its own item, and each character has
    their own arcade checks. Much longer: meant for playing arcade with several characters."""

    display_name = "Character Mode"
    option_free_pick = 0
    option_per_character = 1
    default = 0


class LockCharacters(Toggle):
    """(free_pick mode) Start with only some characters (see Starting Characters) and find the rest as items.
    Checks stay shared, so any unlocked character can earn them. per_character mode always locks characters."""

    display_name = "Lock Characters"


class IncludedCharacters(OptionSet):
    """Characters that can be unlocked: in per_character mode, also the characters that have arcade checks.
    Fewer characters means a shorter per_character game. Only used when characters are locked."""

    display_name = "Included Characters"
    valid_keys = sorted(CHARACTERS.values())
    default = sorted(CHARACTERS.values())


class StartingCharacters(Range):
    """How many of the included characters you start with, picked at random. The rest are items.
    Only used when characters are locked."""

    display_name = "Starting Characters"
    range_start = 1
    range_end = 19
    default = 1


class StartingButton(Choice):
    """The attack button you start with. The other five are items.
    random_heavy (default) picks Heavy Punch or Heavy Kick, so early fights don't drag on with weak hits.
    random picks any of the six."""

    display_name = "Starting Button"
    option_random_heavy = 7
    option_random = 0
    option_light_punch = 1
    option_medium_punch = 2
    option_heavy_punch = 3
    option_light_kick = 4
    option_medium_kick = 5
    option_heavy_kick = 6
    default = 7


class EarlyButtons(Range):
    """How many extra attack buttons are placed in your first checks (arcade fights 1 to 3 and their rounds), so you
    aren't stuck with one button. At least one of them is a punch or kick to go with your starting button, since
    special moves need both."""

    display_name = "Early Buttons"
    range_start = 0
    range_end = 5
    default = 2


class AllButtonsByFight(Range):
    """Every attack button is guaranteed by this arcade fight: it and every later fight (with their round wins and
    grades, Gill and the final grade) need all six buttons. Without the mediums or a full set of punches and kicks,
    the late fights are very hard. In per_character mode it applies two fights later (fewer checks per character),
    and not at all with fewer than 20 checks.
    0: no guarantee (only Fight Requirement Scale counts)."""

    display_name = "All Buttons By Fight"
    range_start = 0
    range_end = 10
    default = 7


class GoalClears(Range):
    """How many times you must clear Arcade (beat Gill, fight 10). Every condition of the goal must be met."""

    display_name = "Arcade Clears Required"
    range_start = 1
    range_end = 10
    default = 1


class GoalDistinctCharacters(Range):
    """How many different characters must have cleared Arcade. Can't be more than the clears required, and is
    limited to the characters you can unlock when characters are locked."""

    display_name = "Different Characters Required"
    range_start = 1
    range_end = 19
    default = 1


class GoalFinalGrade(Choice):
    """Also require an Arcade clear with a final grade at or above this tier (the same tiers as the final grade
    checks)."""

    display_name = "Final Grade Required"
    option_none = 0
    option_tier_1 = 1
    option_tier_2 = 2
    option_tier_3 = 3
    default = 0


class GoalFullArsenal(Toggle):
    """Also require every locked button, special move, Super Art and EX item before the goal counts."""

    display_name = "Full Arsenal Required"


class GoalNoContinue(Toggle):
    """Also require one Arcade clear without losing a match (no continues)."""

    display_name = "Clear Without Continues Required"


class GoalCheckPercentage(Range):
    """Also require this percentage of your checks to be done."""

    display_name = "Checks Done Required (%)"
    range_start = 0
    range_end = 100
    default = 0


class LockButtons(DefaultOnToggle):
    """Attack buttons are items. When off, all six buttons work from the start."""

    display_name = "Lock Buttons"


class LockSpecials(DefaultOnToggle):
    """Special moves are items: shared slots in free_pick mode, one item per move in per_character mode."""

    display_name = "Lock Special Moves"


class SharedSpecials(Choice):
    """How special moves unlock in free_pick mode.
    progressive: "Progressive Special Move" items; each one unlocks the next special of whoever you play, so every
    item helps your character until they have all their moves.
    numbered: "Special Move 1" to "Special Move 9", each a fixed move number. Characters have 4 to 14 specials, so
    some numbers do nothing for some characters (Hugo has 6)."""

    display_name = "Shared Specials"
    option_progressive = 0
    option_numbered = 1
    default = 0


class SuperArtUnlocks(Choice):
    """How Super Arts unlock.
    progressive: "Progressive Super Art" items. Each one lets you use one more Super Art: the first one you pick at
    the Super Art selection becomes yours (for that character), so your favorite comes first.
    numbered: "Super Art I", "II" and "III", each a fixed Super Art, with even odds."""

    display_name = "Super Art Unlocks"
    option_progressive = 0
    option_numbered = 1
    default = 0


class LockSuperArts(DefaultOnToggle):
    """Super Arts I, II and III are items (per character in per_character mode).
    A locked Super Art can still be picked but won't come out."""

    display_name = "Lock Super Arts"


class LockEX(DefaultOnToggle):
    """EX moves are an item (one per character in per_character mode)."""

    display_name = "Lock EX Moves"


class LockMechanics(DefaultOnToggle):
    """Universal mechanics are items. Which ones is set by Locked Mechanics."""

    display_name = "Lock Mechanics"


class LockedMechanics(OptionSet):
    """Which mechanics are items when Lock Mechanics is on. The others work from the start.
    Locked by default: Grab, Taunt, Universal Overhead.
    Working from the start by default (add them here to make them items): Jump, High Jump, Forward Dash, Back Dash,
    Target Combos, Grab Break, Quick Stand, High Parry, Low Parry, Air Parry, Red Parry.
    Cancels (normals into specials or Super Arts, specials into Super Arts) are never locked."""

    display_name = "Locked Mechanics"
    valid_keys = [m for m in MECHANICS if m not in RETIRED_MECHANICS]
    default = [m for m in MECHANICS if m not in UNLOCKED_BY_DEFAULT and m not in RETIRED_MECHANICS]


class FightRequirementScale(Range):
    """How much of your kit the game makes sure you have before the later arcade fights, in percent. What counts:
    the 6 buttons, specials (4 in free_pick, up to 5 per character), 2 Super Arts, EX and up to 4 locked mechanics
    (16 in free_pick with the default locks). Fights 1-3 are free; from fight 4 it rises evenly up to this share at Gill (fight 10).
    85 (default): Gill expects about 14 of 16. Best solo and in small groups (up to ~6 players).
    60-70: for big multiworlds (8+ players), where your items are spread over many worlds and a strict requirement
    means waiting on others more often.
    100: everything that counts before Gill. 0: no requirement, you may reach Gill with one button.
    In per_character mode it's applied at 80%, since each character has only ~12 checks of their own."""

    display_name = "Fight Requirement Scale"
    range_start = 0
    range_end = 100
    default = 85


class IncludeRoundChecks(DefaultOnToggle):
    """(free_pick mode) A check for winning a round in each of the 10 arcade fights."""

    display_name = "Include Round Checks"


class IncludeFinishChecks(DefaultOnToggle):
    """(free_pick mode) Checks for a Super Art finish, chip KO, perfect round, time over win and judgement win
    (judgement only holds filler)."""

    display_name = "Include Finish Checks"


class IncludeBonusStages(DefaultOnToggle):
    """(free_pick mode) The bonus stages are checks: destroying the car (after fight 3), and parrying 5, 10, 15 and
    20 basketballs (after fight 6). Parries always work in the basketball stage, even before the parry items.
    Turn this off if you've disabled bonus stages in the game's Extra Options."""

    display_name = "Include Bonus Stage Checks"


class IncludeGradeChecks(DefaultOnToggle):
    """(free_pick mode) Checks for performance grades: a good grade in each arcade fight, and three tiers of final
    grade when you clear arcade."""

    display_name = "Include Grade Checks"


class IncludeSkillChecks(DefaultOnToggle):
    """(free_pick mode) Checks for landing 3, 5 and 8 hit combos, and for parrying 10, 25 and 50 times.
    Parries count from when the game is started, so they reset if you restart 3SX."""

    display_name = "Include Skill Checks"


class HardChecksFillerOnly(DefaultOnToggle):
    """The hardest performance checks only hold filler, so a seed never depends on them: top final grade tier, all
    20 basketballs, an 8-hit combo and 50 parries."""

    display_name = "Hard Checks Hold Only Filler"


class IncludePerfects(DefaultOnToggle):
    """(per_character mode) Each character has a check for winning a round without taking damage."""

    display_name = "Include Perfect Round Checks"


class IncludeSuperArtFinishes(DefaultOnToggle):
    """(per_character mode) Each character has a check for finishing a match with a Super Art."""

    display_name = "Include Super Art Finish Checks"


class PerformanceHints(Range):
    """How many hints top performances can reveal: an S-tier final grade, all 20 basketballs, and top grades in
    fights 7 to 10. Each reveals where one of your progression items is."""

    display_name = "Performance Hints"
    range_start = 0
    range_end = 10
    default = 5


class TrapPercentage(Range):
    """Percentage of your own filler items replaced with traps that hit you. 0 by default: traps are for the other
    players (see Send Traps). Raise it if you want to be sabotaged too."""

    display_name = "Trap Percentage"
    range_start = 0
    range_end = 100
    default = 0


class SendTraps(Choice):
    """Sabotage the other players: a trap is sent to every player with TrapLink on (see Send Traps over TrapLink) and
    as a gift (with the "Trap" trait) to a random player whose game accepts trap gifts.
    on_setback: when you lose a round, get stunned or get hit by a Super Art, like DeathLink for small things.
    on_success: when you win a round with a perfect or a Super Art finish, or win a fight without losing a round.
    off: never.
    Every setback sends one (being perfected is two: the round and the perfect), up to 6 a minute."""

    display_name = "Send Traps"
    option_on_setback = 0
    option_on_success = 1
    option_off = 2
    default = 0


class SendTrapsTrapLink(DefaultOnToggle):
    """Send the traps from Send Traps to every player who has TrapLink on (about 40 games support it). Players without
    TrapLink are never affected. TrapLink usually only shares traps that players receive; these come from how you
    play instead, so turn this off if the other players would rather not."""

    display_name = "Send Traps over TrapLink"


class ReceiveTraps(Toggle):
    """Accept traps from other players: trap gifts and TrapLink traps hit you (following Trap Timing). Off by default:
    trap gifts are sent back and TrapLink traps are ignored."""

    display_name = "Receive Traps"


class TrapTiming(Choice):
    """When a trap you receive hits.
    on_setback: it waits until something goes wrong for you: losing a round, getting stunned or getting hit by a
    Super Art. One trap per setback. A trap that waits through 3 fights without a setback hits anyway.
    immediate: it hits as soon as it arrives (at a safe moment in a fight)."""

    display_name = "Trap Timing"
    option_on_setback = 0
    option_immediate = 1
    default = 0


class TrapWeights(OptionDict):
    """How often each trap appears, relative to the others. 0 removes a trap."""

    display_name = "Trap Weights"
    valid_keys = list(TRAPS)
    default = {
        "Hit Trap": 30,
        "Stun Trap": 5,
        "Meter Drain": 20,
        "Button Jam": 20,
        "Reversed Controls": 15,
        "CPU Rage": 10,
        "Taunt Trap": 20,
    }

    def verify_keys(self) -> None:
        super().verify_keys()

        for name, weight in self.value.items():
            if not isinstance(weight, int) or weight < 0:
                raise OptionError(f"Trap weight for {name} must be a whole number of 0 or more")


class SF3DeathLink(DeathLink):
    """When you lose an Arcade match, everyone on DeathLink dies. When someone else dies, you lose the round you're
    playing (deaths outside a fight are ignored). A perfect round earns a shield that blocks one death."""


class TrapLink(DefaultOnToggle):
    """Take part in TrapLink: trap items you receive are also sent to every other player who turned TrapLink on.
    Their TrapLink traps only reach you with Receive Traps on."""

    display_name = "Trap Link"


class Gifting(DefaultOnToggle):
    """Take part in Archipelago gifting. Gifts from other games become one-fight boosts (Heal, Damage, Armor,
    Meter) or traps, and anything else goes back to the sender. Perfect rounds and top grades automatically send
    gifts to a random player whose game accepts them."""

    display_name = "Gifting"


class EnergyMultiplier(Range):
    """EnergyLink: wins, grades, perfect rounds, bonus stages and clears add energy to your team's shared pool,
    which other EnergyLink games can spend. In percent of the default amounts; 0 turns it off.
    Arcade runs after your first clear pay a quarter, and each seed has a cap."""

    display_name = "Energy Multiplier"
    range_start = 0
    range_end = 500
    default = 100


@dataclass
class SF3Options(PerGameCommonOptions):
    start_inventory_from_pool: StartInventoryPool
    character_mode: CharacterMode
    lock_characters: LockCharacters
    included_characters: IncludedCharacters
    starting_characters: StartingCharacters
    goal_clears: GoalClears
    goal_distinct_characters: GoalDistinctCharacters
    goal_final_grade: GoalFinalGrade
    goal_full_arsenal: GoalFullArsenal
    goal_no_continue: GoalNoContinue
    goal_check_percentage: GoalCheckPercentage
    lock_buttons: LockButtons
    starting_button: StartingButton
    early_buttons: EarlyButtons
    all_buttons_by_fight: AllButtonsByFight
    lock_specials: LockSpecials
    shared_specials: SharedSpecials
    lock_super_arts: LockSuperArts
    super_art_unlocks: SuperArtUnlocks
    lock_ex: LockEX
    lock_mechanics: LockMechanics
    locked_mechanics: LockedMechanics
    fight_requirement_scale: FightRequirementScale
    include_round_checks: IncludeRoundChecks
    include_finish_checks: IncludeFinishChecks
    include_bonus_stages: IncludeBonusStages
    include_grade_checks: IncludeGradeChecks
    include_skill_checks: IncludeSkillChecks
    hard_checks_filler_only: HardChecksFillerOnly
    include_perfects: IncludePerfects
    include_super_art_finishes: IncludeSuperArtFinishes
    performance_hints: PerformanceHints
    trap_percentage: TrapPercentage
    trap_weights: TrapWeights
    trap_timing: TrapTiming
    send_traps: SendTraps
    send_traps_traplink: SendTrapsTrapLink
    receive_traps: ReceiveTraps
    death_link: SF3DeathLink
    trap_link: TrapLink
    gifting: Gifting
    energy_multiplier: EnergyMultiplier


option_groups = [
    OptionGroup("Characters", [CharacterMode, LockCharacters, IncludedCharacters, StartingCharacters]),
    OptionGroup(
        "Goal",
        [
            GoalClears,
            GoalDistinctCharacters,
            GoalFinalGrade,
            GoalFullArsenal,
            GoalNoContinue,
            GoalCheckPercentage,
        ],
    ),
    OptionGroup(
        "What's Locked",
        [LockButtons, StartingButton, EarlyButtons, AllButtonsByFight, LockSpecials, SharedSpecials, LockSuperArts, SuperArtUnlocks, LockEX, LockMechanics, LockedMechanics],
    ),
    OptionGroup(
        "Checks (free_pick)",
        [
            IncludeRoundChecks,
            IncludeFinishChecks,
            IncludeBonusStages,
            IncludeGradeChecks,
            IncludeSkillChecks,
            HardChecksFillerOnly,
        ],
    ),
    OptionGroup("Checks (per_character)", [IncludePerfects, IncludeSuperArtFinishes]),
    OptionGroup("Logic and Hints", [FightRequirementScale, PerformanceHints]),
    OptionGroup("Traps", [TrapPercentage, TrapWeights, TrapTiming, SendTraps, SendTrapsTrapLink, ReceiveTraps]),
    OptionGroup("Multiworld Links", [SF3DeathLink, TrapLink, Gifting, EnergyMultiplier]),
]
