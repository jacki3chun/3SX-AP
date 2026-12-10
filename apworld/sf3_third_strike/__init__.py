import dataclasses
import math
from collections import Counter
from typing import Any, Callable, ClassVar, Optional

from BaseClasses import CollectionState, Item, ItemClassification, Location, LocationProgressType, Region, Tutorial
from Options import OptionError
from worlds.AutoWorld import WebWorld, World
from worlds.LauncherComponents import Component, Type, components, launch_subprocess

from . import ids
from . import options as sf3_options
from .options import SF3Options, option_groups

GAME = "Street Fighter III 3rd Strike"
GILL_EVENT = "Gill Defeated"

# Free-pick logic counts at most this many shared specials: every character has at least 4
SHARED_SPECIALS_IN_LOGIC = 4
# Locked mechanics that count as abilities in fight logic (any of them)
MECHANICS_IN_LOGIC = 4
# A character's own specials that count in fight logic (Akuma has 14: the rest are extras)
CHARACTER_SPECIALS_IN_LOGIC = 5
# per_character: each character has only ~12 checks for their own items, so the requirement is applied at 80%
PER_CHARACTER_SCALE_FACTOR = 0.8
PER_CHARACTER_BUTTON_DELAY = 2
MIN_CHECKS_FOR_BUTTON_GUARANTEE = 20

# Grade index thresholds (0..31, see grade_t_table in the game). Provisional until the letters are confirmed in game.
GRADE_FIGHT_THRESHOLD = 12
GRADE_FINAL_THRESHOLDS = [9, 12, 15]
# Top grade for a single fight (performance hints and automatic gifts)
GRADE_TOP_THRESHOLD = 15


def launch_client(*args: str) -> None:
    from .client import launch

    launch_subprocess(launch, name="SF3Client", args=args)


components.append(Component("Street Fighter III 3rd Strike Client", func=launch_client, component_type=Type.CLIENT))


class SF3Item(Item):
    game = GAME


class SF3Location(Location):
    game = GAME


class SF3WebWorld(WebWorld):
    theme = "partyTime"
    option_groups = option_groups
    tutorials = [
        Tutorial(
            "Setup Guide",
            "How to set up Street Fighter III 3rd Strike (3SX) for Archipelago.",
            "English",
            "setup_en.md",
            "setup/en",
            ["3rdstrike-ap contributors"],
        ),
        Tutorial(
            "Guía de instalación",
            "Cómo instalar Street Fighter III 3rd Strike (3SX) para Archipelago.",
            "Español",
            "setup_es.md",
            "setup/es",
            ["3rdstrike-ap contributors"],
        ),
    ]


class SF3World(World):
    """Street Fighter III: 3rd Strike, played through the 3SX native port.
    Fight through Arcade mode while your buttons, special moves, Super Arts, EX moves and mechanics are
    scattered across the multiworld."""

    game = GAME
    web = SF3WebWorld()
    options_dataclass = SF3Options
    options: SF3Options
    topology_present = False
    # Universal Tracker rebuilds the logic from the slot data's "options" (see generate_early)
    ut_can_gen_without_yaml = True

    item_name_to_id: ClassVar[dict[str, int]] = ids.ITEM_TABLE
    location_name_to_id: ClassVar[dict[str, int]] = ids.LOCATION_TABLE

    item_name_groups: ClassVar[dict[str, set[str]]] = {
        "Buttons": set(ids.BUTTONS),
        "Punches": set(ids.PUNCHES),
        "Kicks": set(ids.KICKS),
        "Mechanics": set(ids.MECHANICS),
        "Characters": {ids.character_item(c) for c in ids.CHARACTERS},
        "Parries": {"High Parry", "Low Parry", "Air Parry", "Red Parry"},
        "Special Moves": {ids.shared_special_item(k) for k in range(ids.SHARED_SPECIALS)} | {ids.PROGRESSIVE_SPECIAL_ITEM},
        "Super Arts": {ids.shared_super_art_item(a) for a in range(3)} | {ids.PROGRESSIVE_SUPER_ART_ITEM},
    }

    @property
    def per_character(self) -> bool:
        return self.options.character_mode == self.options.character_mode.option_per_character

    @property
    def progressive_specials(self) -> bool:
        return self.options.shared_specials == self.options.shared_specials.option_progressive

    @property
    def progressive_super_arts(self) -> bool:
        return self.options.super_art_unlocks == self.options.super_art_unlocks.option_progressive

    @property
    def characters_locked(self) -> bool:
        return self.per_character or bool(self.options.lock_characters)

    def generate_early(self) -> None:
        self._apply_tracker_options()

        # Characters that can be unlocked (and in per_character mode, that have checks). Empty when characters
        # aren't locked: then every character is selectable from the start.
        self.characters: list[int] = []
        self.starting_characters: list[int] = []

        if self.characters_locked:
            names = [n for n in ids.CHARACTERS.values() if n in self.options.included_characters.value]

            if not names:
                raise OptionError(f"{self.player_name}: included_characters is empty")

            self.characters = [ids.CHARACTER_IDS[n] for n in names]
            start_count = min(self.options.starting_characters.value, len(self.characters))
            self.starting_characters = self.random.sample(self.characters, start_count)

        # Different characters needed: no more than there are characters, nor clears
        available = len(self.characters) if self.characters_locked else len(ids.CHARACTERS)
        self.goal_clears = self.options.goal_clears.value
        self.goal_characters = min(self.options.goal_distinct_characters.value, available, self.goal_clears)

        # Items moved to the starting inventory because the pool had no room for them
        self.overflow_items: list[str] = []

    def _apply_tracker_options(self) -> None:
        """When Universal Tracker regenerates this world, takes the seed's options from its slot data."""
        passthrough = getattr(self.multiworld, "re_gen_passthrough", None) or {}
        saved = (passthrough.get(GAME) or {}).get("options")

        if not isinstance(saved, dict):
            return  # a real generation, or a seed from before the options were saved: defaults

        for name, value in saved.items():
            option = getattr(self.options, name, None)

            if option is None:
                continue

            option.value = set(value) if isinstance(option.value, set) else value

    def _saved_options(self) -> dict[str, Any]:
        """This game's own options, for Universal Tracker (common ones like item links are left out)."""
        saved = {}

        for field in dataclasses.fields(self.options):
            option = getattr(self.options, field.name)

            if type(option).__module__ != sf3_options.__name__:
                continue

            value = option.value
            saved[field.name] = sorted(value) if isinstance(value, set) else value

        return saved

    # ---- Logic helpers ----
    # `cid` is a character id in per_character mode, or None for the shared (free-pick) items.

    def _button_count(self, state: CollectionState) -> int:
        if not self.options.lock_buttons:
            return 6

        return sum(1 for b in ids.BUTTONS if state.has(b, self.player))

    def _has_punch_and_kick(self, state: CollectionState) -> bool:
        if not self.options.lock_buttons:
            return True

        return state.has_any(ids.PUNCHES, self.player) and state.has_any(ids.KICKS, self.player)

    def _special_count(self, state: CollectionState, cid: Optional[int]) -> int:
        if cid is None:
            if not self.options.lock_specials:
                return SHARED_SPECIALS_IN_LOGIC

            owned = state.count(ids.PROGRESSIVE_SPECIAL_ITEM, self.player)
            owned += sum(1 for k in range(ids.SHARED_SPECIALS) if state.has(ids.shared_special_item(k), self.player))
            return min(owned, SHARED_SPECIALS_IN_LOGIC)

        cap = min(ids.SPECIAL_COUNTS[cid], CHARACTER_SPECIALS_IN_LOGIC)

        if not self.options.lock_specials:
            return cap

        return min(cap, sum(1 for k in range(ids.SPECIAL_COUNTS[cid]) if state.has(ids.special_item(cid, k), self.player)))

    def _super_art_count(self, state: CollectionState, cid: Optional[int]) -> int:
        if not self.options.lock_super_arts:
            return 3

        names = [ids.shared_super_art_item(a) if cid is None else ids.super_art_item(cid, a) for a in range(3)]
        progressive = ids.PROGRESSIVE_SUPER_ART_ITEM if cid is None else ids.progressive_super_art_item(cid)
        owned = sum(1 for name in names if state.has(name, self.player)) + state.count(progressive, self.player)
        return min(owned, 3)

    def _has_ex(self, state: CollectionState, cid: Optional[int]) -> bool:
        if not self.options.lock_ex:
            return True

        return state.has(ids.SHARED_EX_ITEM if cid is None else ids.ex_item(cid), self.player)

    def _locked_mechanics(self) -> list[str]:
        if not self.options.lock_mechanics:
            return []

        return [m for m in ids.MECHANICS if m in self.options.locked_mechanics.value]

    def _mechanic_cap(self) -> int:
        return min(MECHANICS_IN_LOGIC, len(self._locked_mechanics()))

    def _power(self, state: CollectionState, cid: Optional[int]) -> int:
        """Rough measure of how equipped the player is. Specials, Super Arts and EX only count once there's both a
        punch and a kick, since most of them need one of each. Up to MECHANICS_IN_LOGIC locked mechanics count."""
        power = self._button_count(state)
        cap = self._mechanic_cap()

        if cap:
            power += min(cap, sum(1 for m in self._locked_mechanics() if state.has(m, self.player)))

        if not self._has_punch_and_kick(state):
            return power

        power += self._special_count(state, cid)
        power += min(self._super_art_count(state, cid), 2)

        if self._has_ex(state, cid):
            power += 1

        return power

    def _max_power(self, cid: Optional[int]) -> int:
        specials = SHARED_SPECIALS_IN_LOGIC if cid is None else min(ids.SPECIAL_COUNTS[cid], CHARACTER_SPECIALS_IN_LOGIC)
        return 6 + specials + 2 + 1 + self._mechanic_cap()

    def _fight_requirement(self, cid: Optional[int], fight_index: int) -> int:
        """Fights 1-3 are free; from fight 4 the requirement rises evenly to the scale's share of the kit at Gill."""
        steps = (fight_index + 1) - 3

        if steps <= 0:
            return 0

        scale = self.options.fight_requirement_scale.value / 100

        if self.per_character:
            scale *= PER_CHARACTER_SCALE_FACTOR

        top = self._max_power(cid) * scale
        required = math.ceil(top * steps / (ids.ARCADE_FIGHTS - 3) - 1e-9)
        return min(required, self._max_power(cid))

    def _needs_all_buttons(self, fight_index: int) -> bool:
        by = self.options.all_buttons_by_fight.value

        if by > 0 and self.per_character:
            per_char = ids.ARCADE_FIGHTS + bool(self.options.include_perfects) + bool(self.options.include_super_art_finishes)

            if len(self.characters) * per_char < MIN_CHECKS_FOR_BUTTON_GUARANTEE:
                return False  # too few checks to fit every button before the late fights

            # Each character has only ~12 checks of their own: two fights later
            by = min(by + PER_CHARACTER_BUTTON_DELAY, ids.ARCADE_FIGHTS)

        return bool(self.options.lock_buttons) and by > 0 and fight_index + 1 >= by

    def _fight_rule(self, cid: Optional[int], fight_index: int, required: int) -> Callable[[CollectionState], bool]:
        """A power rule for something in arcade fight fight_index, plus every button from All Buttons By Fight on."""
        if not self._needs_all_buttons(fight_index):
            return self._power_rule(cid, required)

        return lambda state: self._power(state, cid) >= required and state.has_all(ids.BUTTONS, self.player)

    def _power_rule(self, cid: Optional[int], required: int) -> Callable[[CollectionState], bool]:
        return lambda state: self._power(state, cid) >= required

    def _super_art_finish_rule(self, cid: Optional[int]) -> Callable[[CollectionState], bool]:
        return lambda state: self._has_punch_and_kick(state) and self._super_art_count(state, cid) >= 1

    # ---- Regions and locations ----

    def _add_location(self, region: Region, name: str, rule: Callable[[CollectionState], bool]) -> SF3Location:
        loc = SF3Location(self.player, name, ids.LOCATION_TABLE[name], region)
        loc.access_rule = rule
        region.locations.append(loc)
        return loc

    def _add_hard_location(self, region: Region, name: str, rule: Callable[[CollectionState], bool]) -> None:
        loc = self._add_location(region, name, rule)

        if self.options.hard_checks_filler_only:
            loc.progress_type = LocationProgressType.EXCLUDED

    def _has_any_parry(self, state: CollectionState) -> bool:
        return not self.options.lock_mechanics or state.has_any(["High Parry", "Low Parry"], self.player)

    def _has_both_parries(self, state: CollectionState) -> bool:
        return not self.options.lock_mechanics or state.has_all(["High Parry", "Low Parry"], self.player)

    def _final_grade_requirement(self, cid: Optional[int], tier: int) -> int:
        """Power expected for final grade tier 1..3."""
        gill = self._fight_requirement(cid, ids.ARCADE_FIGHTS - 1)
        return min([gill, gill + 2, self._max_power(cid)][tier - 1], self._max_power(cid))

    def _add_gill_event(self, region: Region, name: str, cid: Optional[int]) -> None:
        event = SF3Location(self.player, name, None, region)
        required = self._fight_requirement(cid, ids.ARCADE_FIGHTS - 1)

        if self.options.goal_final_grade.value:
            required = max(required, self._final_grade_requirement(cid, self.options.goal_final_grade.value))

        event.access_rule = self._fight_rule(cid, ids.ARCADE_FIGHTS - 1, required)
        event.place_locked_item(SF3Item(GILL_EVENT, ItemClassification.progression, None, self.player))
        region.locations.append(event)

    def create_regions(self) -> None:
        menu = Region("Menu", self.player, self.multiworld)
        self.multiworld.regions.append(menu)

        if self.per_character:
            self._create_per_character_regions(menu)
        else:
            self._create_free_pick_region(menu)

    def _create_free_pick_region(self, menu: Region) -> None:
        region = Region("Arcade", self.player, self.multiworld)
        self.multiworld.regions.append(region)
        menu.connect(region)

        for n in range(ids.ARCADE_FIGHTS):
            # Checks on the way through Arcade hold real items first; filler goes to the optional ones
            fight = self._add_location(region, ids.shared_fight_location(n), self._fight_rule(None, n, self._fight_requirement(None, n)))
            fight.progress_type = LocationProgressType.PRIORITY

            if self.options.include_round_checks:
                # Winning a round is a bit easier than winning the match: use the previous fight's requirement
                round_req = self._fight_requirement(None, n - 1) if n > 0 else 0
                won = self._add_location(region, ids.shared_round_location(n), self._fight_rule(None, n, round_req))
                won.progress_type = LocationProgressType.PRIORITY

        if self.options.include_finish_checks:
            self._add_location(region, "Super Art Finish", self._super_art_finish_rule(None))
            self._add_location(
                region,
                "Chip KO Finish",
                lambda state: self._has_punch_and_kick(state)
                and (self._special_count(state, None) >= 1 or self._super_art_count(state, None) >= 1),
            )
            self._add_location(region, "Perfect Round", self._power_rule(None, 3))
            self._add_location(region, "Time Over Win", lambda state: True)
            # A judgement only happens when time runs out with equal health: too random to hold anything important
            judgement = self._add_location(region, "Judgement Win", lambda state: True)
            judgement.progress_type = LocationProgressType.EXCLUDED

        if self.options.include_bonus_stages:
            # The car comes after fight 3, the basketballs after fight 6
            self._add_location(region, "Bonus Stage - Destroy the Car", self._power_rule(None, self._fight_requirement(None, 2)))
            # Parries always work in the basketball stage, even before the parry items are found
            balls_power = self._power_rule(None, self._fight_requirement(None, 5))
            self._add_location(region, "Bonus Stage - Parry 5 Balls", balls_power)
            self._add_location(region, "Bonus Stage - Parry 10 Balls", balls_power)
            self._add_location(region, "Bonus Stage - Parry 15 Balls", balls_power)
            self._add_hard_location(region, "Bonus Stage - Parry All 20 Balls", balls_power)

        if self.options.include_grade_checks:
            for n in range(ids.ARCADE_FIGHTS):
                # A good grade asks a bit more than just winning
                required = min(self._fight_requirement(None, n) + 1, self._max_power(None))
                self._add_location(region, ids.grade_location(n), self._fight_rule(None, n, required))

            for tier in (1, 2):
                rule = self._fight_rule(None, ids.ARCADE_FIGHTS - 1, self._final_grade_requirement(None, tier))
                self._add_location(region, ids.final_grade_location(tier - 1), rule)

            self._add_hard_location(
                region, ids.final_grade_location(2), self._fight_rule(None, ids.ARCADE_FIGHTS - 1, self._final_grade_requirement(None, 3))
            )

        if self.options.include_skill_checks:
            self._add_location(region, ids.combo_location(0), self._power_rule(None, 3))
            self._add_location(region, ids.combo_location(1), self._power_rule(None, 6))
            self._add_hard_location(region, ids.combo_location(2), self._power_rule(None, 9))
            self._add_location(region, ids.parry_location(0), lambda state: self._has_any_parry(state))
            self._add_location(region, ids.parry_location(1), lambda state: self._has_both_parries(state))
            self._add_hard_location(region, ids.parry_location(2), lambda state: self._has_both_parries(state))

        self._add_gill_event(region, GILL_EVENT, None)

    def _create_per_character_regions(self, menu: Region) -> None:
        for cid in self.characters:
            region = Region(f"{ids.CHARACTERS[cid]} Arcade", self.player, self.multiworld)
            self.multiworld.regions.append(region)
            char_item = ids.character_item(cid)
            menu.connect(region, f"Play {ids.CHARACTERS[cid]}", lambda state, item=char_item: state.has(item, self.player))

            for n in range(ids.ARCADE_FIGHTS):
                fight = self._add_location(region, ids.fight_location(cid, n), self._fight_rule(cid, n, self._fight_requirement(cid, n)))
                fight.progress_type = LocationProgressType.PRIORITY

            if self.options.include_super_art_finishes:
                self._add_location(region, ids.super_art_finish_location(cid), self._super_art_finish_rule(cid))

            if self.options.include_perfects:
                self._add_location(region, ids.perfect_location(cid), self._power_rule(cid, 3))

            self._add_gill_event(region, f"{ids.CHARACTERS[cid]} - {GILL_EVENT}", cid)

    # ---- Items ----

    def create_item(self, name: str) -> SF3Item:
        if name in self._logic_mechanics():
            classification = ItemClassification.progression
        elif name in ids.CHARACTER_IDS and not self.per_character and self.goal_characters <= 1:
            # In free_pick, checks don't depend on the character: more characters is choice, not progress
            classification = ItemClassification.useful
        elif name in ids.TRAPS:
            classification = ItemClassification.trap
        elif name in ids.MECHANICS:
            classification = ItemClassification.useful
        elif name in ids.FILLERS:
            classification = ItemClassification.filler
        else:
            classification = ItemClassification.progression

        return SF3Item(name, classification, ids.ITEM_TABLE[name], self.player)

    def _logic_mechanics(self) -> set[str]:
        """Mechanics that some location's rule requires."""
        needed = set(self._locked_mechanics()) if self._mechanic_cap() else set()

        if not self.per_character and self.options.include_skill_checks:
            needed |= {"High Parry", "Low Parry"}

        return needed

    def get_filler_item_name(self) -> str:
        return ids.FILLERS[0]

    def _filler_or_trap(self) -> str:
        weights = {name: w for name, w in self.options.trap_weights.value.items() if w > 0}

        if weights and self.random.randrange(100) < self.options.trap_percentage.value:
            return self.random.choices(list(weights), list(weights.values()))[0]

        return self.get_filler_item_name()

    def _starting_button(self) -> str:
        choice = self.options.starting_button.value

        if choice == self.options.starting_button.option_random_heavy:
            return self.random.choice(["Heavy Punch", "Heavy Kick"])

        if choice == self.options.starting_button.option_random:
            return self.random.choice(ids.BUTTONS)

        return ids.BUTTONS[choice - 1]

    def _place_early_buttons(self, start_button: str) -> None:
        """Puts some buttons in this world's first checks. The first one is of the other kind than the starting
        button (a kick for a punch), so specials work early."""
        count = self.options.early_buttons.value
        others = [b for b in ids.BUTTONS if b != start_button]

        if count <= 0:
            return

        other_kind = ids.KICKS if start_button in ids.PUNCHES else ids.PUNCHES
        first = self.random.choice(other_kind)
        rest = [b for b in others if b != first]
        self.random.shuffle(rest)

        for button in [first] + rest[: count - 1]:
            self.multiworld.local_early_items[self.player][button] = 1

    def create_items(self) -> None:
        precollected: list[str] = []
        pool: list[str] = []
        # Moved to the starting inventory first, in this order, when the pool is bigger than the locations
        spillable: list[str] = []

        for cid in self.characters:
            if cid in self.starting_characters:
                precollected.append(ids.character_item(cid))
            else:
                pool.append(ids.character_item(cid))

        if self.options.lock_buttons:
            start_button = self._starting_button()
            precollected.append(start_button)
            pool += [b for b in ids.BUTTONS if b != start_button]
            self._place_early_buttons(start_button)

        if self.options.lock_mechanics:
            for mechanic in ids.MECHANIC_SPILL_ORDER:
                if mechanic in ids.RETIRED_MECHANICS:
                    continue

                if mechanic in self.options.locked_mechanics.value:
                    pool.append(mechanic)
                    spillable.append(mechanic)
                else:
                    precollected.append(mechanic)

        # Spilled after everything in `spillable`, only when that still isn't enough
        last_resort: list[str] = []

        if self.per_character:
            for cid in self.characters:
                if self.options.lock_specials:
                    specials = [ids.special_item(cid, k) for k in range(ids.SPECIAL_COUNTS[cid])]
                    pool += specials
                    # Highest-numbered first, always keeping the first two
                    last_resort += specials[:1:-1]

                if self.options.lock_super_arts:
                    if self.progressive_super_arts:
                        arts = [ids.progressive_super_art_item(cid)] * 3
                    else:
                        arts = [ids.super_art_item(cid, art) for art in range(3)]
                    pool += arts
                    spillable += arts[1:]

                if self.options.lock_ex:
                    pool.append(ids.ex_item(cid))
                    spillable.append(ids.ex_item(cid))
        else:
            if self.options.lock_specials:
                if self.progressive_specials:
                    specials = [ids.PROGRESSIVE_SPECIAL_ITEM] * ids.SHARED_SPECIALS
                else:
                    specials = [ids.shared_special_item(k) for k in range(ids.SHARED_SPECIALS)]
                pool += specials
                # The highest slots only matter to characters with many specials
                spillable += specials[:SHARED_SPECIALS_IN_LOGIC - 1:-1]

            if self.options.lock_super_arts:
                if self.progressive_super_arts:
                    pool += [ids.PROGRESSIVE_SUPER_ART_ITEM] * 3
                else:
                    pool += [ids.shared_super_art_item(art) for art in range(3)]

            if self.options.lock_ex:
                pool.append(ids.SHARED_EX_ITEM)

        # Buttons, specials, Super Arts and EX: everything in the pool except characters and mechanics
        self._arsenal_names = [
            name for name in pool if name not in ids.MECHANICS and name not in ids.CHARACTER_IDS
        ]
        locations = [loc for loc in self.multiworld.get_locations(self.player) if loc.address is not None]
        # Excluded locations need filler, so keep room for at least that much
        excluded = sum(1 for loc in locations if loc.progress_type == LocationProgressType.EXCLUDED)
        location_count = len(locations) - excluded
        # Across characters, highest move number first ("Akuma Special Move 14" before "Ryu Special Move 5")
        spillable += sorted(last_resort, key=lambda name: -int(name.rsplit(" ", 1)[1]))

        while len(pool) > location_count and spillable:
            item = spillable.pop(0)
            pool.remove(item)
            precollected.append(item)
            self.overflow_items.append(item)

        if len(pool) > location_count:
            raise OptionError(
                f"{self.player_name}: {len(pool)} items but only {location_count} locations. "
                "Include more characters or turn on more check types."
            )

        for name in precollected:
            self.multiworld.push_precollected(self.create_item(name))

        items = [self.create_item(name) for name in pool]
        items += [self.create_item(self._filler_or_trap()) for _ in range(location_count + excluded - len(pool))]
        self.multiworld.itempool += items

    def _arsenal(self) -> list[str]:
        """The move items that Full Arsenal requires: every one placed in the pool."""
        remaining = Counter(self._arsenal_names)
        remaining.subtract(Counter(self.overflow_items))
        return list(remaining.elements())

    def set_rules(self) -> None:
        player = self.player
        characters = [ids.character_item(c) for c in self.characters]
        arsenal = self._arsenal() if self.options.goal_full_arsenal else []
        arsenal_counts = Counter(arsenal)

        def goal(state: CollectionState) -> bool:
            if self.per_character:
                # Every character's own Gill event counts as one different character
                if not state.has(GILL_EVENT, player, self.goal_characters):
                    return False
            else:
                if not state.has(GILL_EVENT, player):
                    return False

                if self.characters_locked and self.goal_characters > 1:
                    if sum(1 for c in characters if state.has(c, player)) < self.goal_characters:
                        return False

            return state.has_all_counts(arsenal_counts, player)

        self.multiworld.completion_condition[player] = goal

    def _performance_hints(self) -> list[list[int]]:
        """Where some of this world's progression items are, for top performances to reveal: items in other worlds
        first, then our own."""
        count = self.options.performance_hints.value

        if count <= 0:
            return []

        spots = [
            loc
            for loc in self.multiworld.get_locations()
            if loc.address is not None
            and loc.item is not None
            and loc.item.player == self.player
            and loc.item.advancement
        ]
        others = [loc for loc in spots if loc.player != self.player]
        own = [loc for loc in spots if loc.player == self.player]
        self.random.shuffle(others)
        self.random.shuffle(own)
        return [[loc.address, loc.player] for loc in (others + own)[:count]]

    def fill_slot_data(self) -> dict[str, Any]:
        return {
            "protocol": ids.PROTOCOL_VERSION,
            "character_mode": "per_character" if self.per_character else "free_pick",
            "lock_buttons": int(bool(self.options.lock_buttons)),
            "lock_specials": int(bool(self.options.lock_specials)),
            "lock_supers": int(bool(self.options.lock_super_arts)),
            "lock_ex": int(bool(self.options.lock_ex)),
            "lock_mechanics": int(bool(self.options.lock_mechanics)),
            "lock_characters": int(self.characters_locked),
            "goal_clears": self.goal_clears,
            "goal_characters": self.goal_characters,
            "goal_final_grade": self.options.goal_final_grade.value,
            "goal_full_arsenal": int(bool(self.options.goal_full_arsenal)),
            "goal_no_continue": int(bool(self.options.goal_no_continue)),
            "goal_check_percentage": self.options.goal_check_percentage.value,
            "arsenal": [ids.ITEM_TABLE[n] for n in self._arsenal()],
            "grade_top": GRADE_TOP_THRESHOLD,
            "perf_hints": self._performance_hints(),
            "death_link": int(bool(self.options.death_link)),
            "trap_link": int(bool(self.options.trap_link)),
            "send_traps": ["on_setback", "on_success", "off"][self.options.send_traps.value],
            "send_traps_traplink": int(bool(self.options.send_traps_traplink)),
            "receive_traps": int(bool(self.options.receive_traps)),
            "trap_on_setback": int(self.options.trap_timing == self.options.trap_timing.option_on_setback),
            "gifting": int(bool(self.options.gifting)),
            "energy_multiplier": self.options.energy_multiplier.value,
            "trap_weights": {ids.TRAPS[n]: w for n, w in self.options.trap_weights.value.items()},
            "grade_fight": GRADE_FIGHT_THRESHOLD,
            **{f"grade_final_{i + 1}": t for i, t in enumerate(GRADE_FINAL_THRESHOLDS)},
            "characters": self.characters,
            "options": self._saved_options(),
        }
