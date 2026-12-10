"""Archipelago client for Street Fighter III 3rd Strike (3SX).

Bridges the Archipelago server and the game through files in the game's data folder
(<3SX pref path>/archipelago/, see 3sx/src/port/archipelago/archipelago.h):
  session.txt     written here: settings of the connected slot. The game is in Archipelago mode while it exists.
  items.txt       written here: every received item ID, one per line.
  checks.txt      appended by the game: completed location IDs. Read here and sent to the server.
  inbox.txt       written here: events for the game (notifications, traps, DeathLink, gift boosts).
  inbox_done.txt  appended by the game: inbox events it has handled. Those are dropped from inbox.txt.
  events.txt      appended by the game: matches, grades, bonus stages and clears. Read here for the goal,
                  EnergyLink, gifts, performance hints and DeathLink.
"""

import asyncio
import os
import random
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from CommonClient import (
    CommonContext as BaseCommonContext,
    get_base_parser,
    gui_enabled,
    handle_url_arg,
    logger,
    server_loop,
)
from NetUtils import ClientStatus, NetworkItem

from . import ids, moves

# With Universal Tracker installed, the client is built on its classes: a Tracker tab with the checks in logic, and
# in-logic fights outlined in the item grid. Without it, plain Archipelago.
try:
    from worlds.tracker.TrackerClient import TrackerCommandProcessor as ClientCommandProcessor
    from worlds.tracker.TrackerClient import TrackerGameContext as CommonContext
    from worlds.tracker.TrackerClient import UT_VERSION

    tracker_loaded = True
except ImportError:
    from CommonClient import ClientCommandProcessor, CommonContext

    UT_VERSION = ""
    tracker_loaded = False

GAME = "Street Fighter III 3rd Strike"
POLL_SECONDS = 0.5
DEFAULT_SOUND_ITEM = 151
DEFAULT_SOUND_ALERT = 0xB6  # "Here comes a new challenger!"
NOTE_LIFETIME_SECONDS = 20  # notifications the game hasn't shown by then are dropped

# Gifting API, data version 3
GIFT_DATA_VERSION = 3
GIFT_TRAITS = {
    "heal": ["Heal", "Life", "Food", "Drink", "Cure"],
    "damage": ["Damage", "Weapon", "Fire", "Ice"],
    "armor": ["Armor"],
    "meter": ["Energy", "Mana"],
    "trap": ["Trap", "Bomb", "Slowness"],
}
TRAIT_TO_EFFECT = {trait: effect for effect, traits in GIFT_TRAITS.items() for trait in traits}
# Traps sent to other players (send_traps): gift name and traits; the receiving game decides the effect
TRAP_GIFTS = [
    ("Hadoken Trap", [("Trap", 1.0), ("Fire", 1.0), ("Damage", 1.0)]),
    ("Dizzy Trap", [("Trap", 1.0), ("Stun", 1.0)]),
    ("Shin Shoryuken Trap", [("Trap", 1.0), ("Bomb", 1.0), ("Damage", 1.0)]),
]
# Names sent over TrapLink with send_traps_traplink. A game links a name it knows (exactly or as an alias) and drops
# the rest, so these are common trap names rather than ours. TODO: check against the TrapLink spreadsheet.
TRAP_LINK_SENT = ["Stun Trap", "Freeze Trap", "Damage Trap", "Reverse Trap"]
# Safety cap on traps you send (every setback counts, but a bug or a loop can't flood the others)
TRAP_SEND_LIMIT = 6
TRAP_SEND_WINDOW = 60.0
TRAP_TRAITS = {"Trap"}

GIFTS_SENT = {
    "perfect": ("Fighter's Tonic", [("Heal", 1.0), ("Drink", 1.0)]),
    "top_grade": ("Power Glove", [("Damage", 1.0), ("Buff", 1.0)]),
}

# EnergyLink amounts per milestone, before the multiplier
ENERGY = {
    "match_won": 1_000_000_000,
    "good_grade": 500_000_000,
    "perfect": 500_000_000,
    "bonus": 1_000_000_000,
    "bonus_perfect": 2_000_000_000,
    "clear": 5_000_000_000,
    "final_grade": [2_000_000_000, 4_000_000_000, 6_000_000_000],
}
ENERGY_CAP = 100_000_000_000
ENERGY_REPEAT_RATE = 0.25  # after the first clear

# TrapLink: other games' trap names that map to one of ours
TRAPLINK_NAMES = {
    "hit": ["damage", "bomb", "hit", "fire", "ice", "poison", "spike"],
    "stun": ["stun", "paralyze", "paralysis", "freeze", "frozen", "sleep"],
    "meter": ["drain", "meter", "mana", "energy", "power"],
    "jam": ["jam", "disable", "lock", "button", "fumble"],
    "reverse": ["reverse", "reversal", "confus", "invert", "mirror"],
    "rage": ["rage", "difficulty", "boss", "ambush"],
    "taunt": ["taunt", "dance", "emote", "laugh"],
}
TRAP_KEY_TO_NAME = {key: name for name, key in ids.TRAPS.items()}


def default_game_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))

    return base / "CrowdedStreet" / "3SX" / "archipelago"


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def clean_field(text: str) -> str:
    """Inbox fields can't hold tabs or line breaks."""
    return " ".join(str(text).split())


class SF3CommandProcessor(ClientCommandProcessor):
    ctx: "SF3Context"

    def _cmd_gamedir(self) -> bool:
        """Show the folder used to talk to the game."""
        logger.info(f"Game folder: {self.ctx.game_dir}")
        return True

    def _cmd_unlocks(self) -> bool:
        """List what you've unlocked so far."""
        names = sorted({self.ctx.item_names.lookup_in_game(item.item) for item in self.ctx.items_received})
        names = [n for n in names if n not in ids.TRAPS and n not in ids.FILLERS]

        if not names:
            logger.info("Nothing unlocked yet.")
        else:
            logger.info("Unlocked: " + ", ".join(names))

        return True

    def _cmd_sound(self, number: str = "") -> bool:
        """Play game sound effect NUMBER in 3SX, to find one you like (the game must be running)."""
        if not number.isdigit():
            logger.info("Usage: /sound NUMBER, for example /sound 98")
            return False

        self.ctx.queue_event(f"s{int(time.time() * 1000)}", "sound", number)
        return True

    def _cmd_itemsound(self, number: str = "") -> bool:
        """Use game sound NUMBER when you receive items, gifts and hints (0 for silence)."""
        return self.ctx.set_sound("sound_item", number)

    def _cmd_alertsound(self, number: str = "") -> bool:
        """Use game sound NUMBER for traps and DeathLink (0 for silence)."""
        return self.ctx.set_sound("sound_alert", number)

    def _cmd_moves(self, *words: str) -> bool:
        """List a character's special moves and their inputs, for example /moves Hugo."""
        query = " ".join(words).strip().lower()
        matches = [name for name in moves.MOVE_INPUTS if name.lower().startswith(query)] if query else []

        if not matches:
            logger.info("Usage: /moves CHARACTER, for example /moves Hugo")
            return False

        name = matches[0]
        logger.info(f"{name}'s special moves:")

        for number, text in enumerate(moves.MOVE_INPUTS[name], start=1):
            logger.info(f"  Special Move {number}: {text}")

        logger.info(moves.NOTATION)
        return True

    def _cmd_explain(self, *words: str) -> bool:
        """Explain what an item does, for example /explain Red Parry."""
        query = " ".join(words).strip().lower()

        if not query:
            logger.info("Usage: /explain ITEM NAME, for example /explain Taunt")
            return False

        matches = [name for name in ids.ITEM_TABLE if query in name.lower()]
        exact = [name for name in matches if name.lower() == query]

        for name in (exact or matches)[:5]:
            logger.info(f"{name}: {ids.item_help(name)}")

        if not matches:
            logger.info(f"No item called '{query}'.")

        return True

    def _cmd_goal(self) -> bool:
        """Show progress toward your goal."""
        for line in self.ctx.goal_report():
            logger.info(line)

        return True


class SF3Context(CommonContext):
    game = GAME
    items_handling = 0b111  # receive items from other worlds, own world and starting inventory
    want_slot_data = True
    command_processor = SF3CommandProcessor

    def __init__(self, server_address: str | None, password: str | None, game_dir: str | None) -> None:
        super().__init__(server_address, password)
        self.game_dir = Path(game_dir) if game_dir else default_game_dir()
        self.game_dir.mkdir(parents=True, exist_ok=True)
        self.slot_data: dict = {}
        self.written_item_count = -1
        self.goal_sent = False
        self.room_seed: str = ""
        self.announced = False
        # Inbox events not yet handled by the game: id -> (line, created time)
        self.inbox: dict[str, tuple[str, float]] = {}
        self.inbox_written = ""
        self.note_counter = 0
        self.items_synced = -1  # items present when we connected: no notifications or TrapLink for those
        # Saved in server data storage so it survives restarts (see progress_key)
        self.progress: dict[str, Any] = {}
        self.progress_loaded = False
        self.gift_boxes: dict[str, dict] = {}
        self.gifts_handled: set[str] = set()  # the box is re-sent after every removal
        self.explained: set[str] = set()  # kinds of items already explained this session
        self.trap_send_times: list[float] = []
        self.events_offset = 0

    # ---- Paths ----

    @property
    def session_path(self) -> Path:
        return self.game_dir / "session.txt"

    @property
    def items_path(self) -> Path:
        return self.game_dir / "items.txt"

    @property
    def checks_path(self) -> Path:
        return self.game_dir / "checks.txt"

    @property
    def state_path(self) -> Path:
        return self.game_dir / "client_state.txt"

    @property
    def inbox_path(self) -> Path:
        return self.game_dir / "inbox.txt"

    @property
    def done_path(self) -> Path:
        return self.game_dir / "inbox_done.txt"

    @property
    def events_path(self) -> Path:
        return self.game_dir / "events.txt"

    @property
    def events_offset_path(self) -> Path:
        return self.game_dir / "client_events_offset.txt"

    # ---- Server keys ----

    @property
    def progress_key(self) -> str:
        return f"SF3AP_{self.team}_{self.slot}"

    @property
    def energy_key(self) -> str:
        return f"EnergyLink{self.team}"

    @property
    def gift_boxes_key(self) -> str:
        return f"GiftBoxes;{self.team}"

    def gift_box_key(self, slot: int, team: int | None = None) -> str:
        return f"GiftBox;{self.team if team is None else team};{slot}"

    # ---- Connection ----

    async def server_auth(self, password_requested: bool = False) -> None:
        if password_requested and not self.password:
            # Archipelago's own password prompt (Universal Tracker's would connect a second time)
            await BaseCommonContext.server_auth(self, password_requested)

        await self.get_username()
        await self.send_connect()

    def on_package(self, cmd: str, args: dict) -> None:
        if cmd == "RoomInfo":
            self.room_seed = str(args.get("seed_name", ""))
        elif cmd == "Connected":
            self.slot_data = args.get("slot_data", {})
            self.goal_sent = False
            self.announced = False
            self.items_synced = -1
            self.progress_loaded = False
            self._start_session()
            asyncio.create_task(self._after_connect())
        elif cmd == "ReceivedItems":
            self._write_items()
            self._on_items()
            self._announce_loadout()
        elif cmd in ("Retrieved", "SetReply"):
            self._on_data(cmd, args)
        elif cmd == "Bounced":
            if "TrapLink" in args.get("tags", []):
                self._on_traplink(args.get("data", {}))

        super().on_package(cmd, args)  # Universal Tracker rebuilds its logic here
        self._refresh_item_panel(rebuild=cmd == "Connected")

    def _refresh_item_panel(self, rebuild: bool = False) -> None:
        ui = self.ui

        if ui is None or not hasattr(ui, "item_panel"):
            return

        try:
            ui.build_item_panel() if rebuild else ui.update_item_panel()
        except Exception as e:  # the grid must never break the client
            logger.debug(f"Item grid: {e}")

    async def _after_connect(self) -> None:
        keys = [self.progress_key]
        notify = [self.progress_key]

        if self.slot_data.get("gifting"):
            keys += [self.gift_boxes_key, self.gift_box_key(self.slot)]
            notify += [self.gift_boxes_key, self.gift_box_key(self.slot)]
            await self._open_gift_box()

        await self.send_msgs([{"cmd": "Get", "keys": keys}, {"cmd": "SetNotify", "keys": notify}])

        tags = set(self.tags)

        if self.slot_data.get("trap_link"):
            tags.add("TrapLink")

        if tags != self.tags:
            self.tags = tags
            await self.send_msgs([{"cmd": "ConnectUpdate", "tags": list(self.tags)}])

        if self.slot_data.get("death_link"):
            await self.update_death_link(True)

    def _on_data(self, cmd: str, args: dict) -> None:
        if cmd == "Retrieved":
            values = args.get("keys", {})
        else:
            values = {args.get("key"): args.get("value")}

        if self.progress_key in values and not self.progress_loaded:
            self.progress = values[self.progress_key] or {}
            self.progress_loaded = True
            logger.info(f"Loaded progress: {self.progress.get('clears', 0)} Arcade clear(s).")

        if self.gift_boxes_key in values:
            self.gift_boxes = values[self.gift_boxes_key] or {}

        if self.slot is not None and self.gift_box_key(self.slot) in values:
            gifts = values[self.gift_box_key(self.slot)] or {}

            if gifts:
                asyncio.create_task(self._receive_gifts(gifts))

    def _announce_loadout(self) -> None:
        """Tells the player once per connection which characters and buttons they have."""
        if self.announced or not self.slot_data or not self.items_received:
            return

        self.announced = True
        names = {self.item_names.lookup_in_game(item.item) for item in self.items_received}
        buttons = [b for b in ids.BUTTONS if b in names]

        if self.slot_data.get("lock_characters", 1):
            characters = [n for n in ids.CHARACTERS.values() if n in names]
            logger.info(f"Characters you can pick: {', '.join(characters) or 'none yet'}")
        else:
            logger.info("Pick any character. Moves unlock for everyone (Special Move 1, Super Art I, ...).")

        if self.slot_data.get("lock_buttons", 1):
            logger.info(f"Attack buttons that work: {', '.join(buttons) or 'none yet'}")

    def _start_session(self) -> None:
        protocol = self.slot_data.get("protocol")

        if protocol != ids.PROTOCOL_VERSION:
            logger.warning(
                f"This seed was generated with protocol {protocol}, this client uses {ids.PROTOCOL_VERSION}. "
                "Update the apworld so the client and the seed match."
            )

        # A different seed or slot starts with clean files, so nothing from another game is sent here
        session_key = f"{self.room_seed or self.seed_name}:{self.team}:{self.slot}"
        previous = self.state_path.read_text(encoding="utf-8").strip() if self.state_path.exists() else ""

        if previous != session_key:
            for path in (self.checks_path, self.inbox_path, self.done_path, self.events_path, self.game_dir / "super_arts.txt"):
                path.write_text("", encoding="utf-8")

            write_atomic(self.events_offset_path, "0")
            write_atomic(self.state_path, session_key)

        try:
            self.events_offset = int(self.events_offset_path.read_text(encoding="utf-8").strip() or 0)
        except (OSError, ValueError):
            self.events_offset = 0

        self.inbox = {}
        self.inbox_written = ""
        self.written_item_count = -1
        self._write_items()
        self._write_session()
        logger.info(f"Game session ready. Start 3SX and play Arcade mode. (Folder: {self.game_dir})")

    def _write_session(self) -> None:
        lines = [f"protocol={ids.PROTOCOL_VERSION}", f"seed={self.room_seed or self.seed_name}", f"slot={self.slot}"]
        lines.append(f"seed_protocol={int(self.slot_data.get('protocol', 0))}")

        for key in ("lock_buttons", "lock_specials", "lock_supers", "lock_ex", "lock_mechanics", "lock_characters"):
            lines.append(f"{key}={int(self.slot_data.get(key, 1))}")

        for key in ("grade_fight", "grade_final_1", "grade_final_2", "grade_final_3", "death_link"):
            if key in self.slot_data:
                lines.append(f"{key}={int(self.slot_data[key])}")

        # Seeds from before Trap Timing get the new default
        lines.append(f"trap_on_setback={int(self.slot_data.get('trap_on_setback', 1))}")
        lines += [f"{key}={value}" for key, value in self.load_sounds().items()]
        write_atomic(self.session_path, "\n".join(lines) + "\n")

    # ---- Sounds ----

    @property
    def sounds_path(self) -> Path:
        return self.game_dir / "client_sounds.txt"

    def load_sounds(self) -> dict[str, int]:
        sounds = {"sound_item": DEFAULT_SOUND_ITEM, "sound_alert": DEFAULT_SOUND_ALERT}

        if self.sounds_path.exists():
            for line in self.sounds_path.read_text(encoding="utf-8").splitlines():
                key, _, value = line.partition("=")

                if key in sounds and value.strip().isdigit():
                    sounds[key] = int(value)

        return sounds

    def set_sound(self, key: str, number: str) -> bool:
        if not number.isdigit():
            logger.info(f"Usage: /{key.replace('sound_', '')}sound NUMBER (try numbers with /sound first)")
            return False

        sounds = self.load_sounds()
        sounds[key] = int(number)
        write_atomic(self.sounds_path, "".join(f"{k}={v}\n" for k, v in sounds.items()))
        logger.info(f"Saved. The {'item' if key == 'sound_item' else 'alert'} sound is now {number}.")

        if self.slot_data:
            self._write_session()

        return True

    # ---- Items ----

    def _write_items(self) -> None:
        if not self.slot_data or len(self.items_received) == self.written_item_count:
            return

        write_atomic(self.items_path, "".join(f"{item.item}\n" for item in self.items_received))
        self.written_item_count = len(self.items_received)

    def _sender_name(self, item: NetworkItem) -> str:
        return "yourself" if item.player == self.slot else self.player_names.get(item.player, f"Player {item.player}")

    def _on_items(self) -> None:
        if not self.slot_data:
            return

        first_sync = self.items_synced < 0

        for index, item in enumerate(self.items_received):
            name = self.item_names.lookup_in_game(item.item)
            new = not first_sync and index >= self.items_synced

            if new:
                self._explain_once(name)

            if name in ids.TRAPS:
                # Every trap item goes to the game once (the id is stable, so a restart doesn't repeat it)
                self.queue_event(f"t{index}", "trap", ids.TRAPS[name], self._sender_name(item))

                if new and self.slot_data.get("trap_link"):
                    asyncio.create_task(self._send_traplink(name))
            elif new and name not in ids.FILLERS:
                color = "p" if item.flags & 0b001 else "u"
                text = name if item.player == self.slot else f"{name} ({self._sender_name(item)})"
                self.queue_note(color, text)

        self.items_synced = len(self.items_received)

    def _explain_once(self, name: str) -> None:
        """Explains each kind of item the first time it arrives (all "Special Move" items count as one kind)."""
        kind = name

        for prefix in ("Special Move ", "Super Art "):
            if prefix in name:
                kind = name[: name.index(prefix) + len(prefix)]

        if kind in self.explained:
            return

        self.explained.add(kind)
        text = ids.item_help(name)

        if text and not text.startswith("Attack button"):
            logger.info(f"  {name}: {text}")

    def on_print_json(self, args: dict) -> None:
        super().on_print_json(args)

        # Items this slot found for other players
        if args.get("type") == "ItemSend" and self.slot is not None:
            item = args.get("item")

            if isinstance(item, dict):
                item = NetworkItem(item.get("item", 0), item.get("location", 0), item.get("player", 0),
                                   item.get("flags", 0))

            if item is not None and item.player == self.slot and args.get("receiving") != self.slot:
                name = self.item_names.lookup_in_slot(item.item, args["receiving"])
                receiver = self.player_names.get(args["receiving"], "someone")
                self.queue_note("c", f"Sent {name} to {receiver}")

    # ---- Inbox ----

    def queue_event(self, event_id: str, kind: str, *fields: Any) -> None:
        if event_id in self.inbox:
            return

        line = "\t".join([event_id, kind] + [clean_field(f) for f in fields])
        self.inbox[event_id] = (line, time.time())

    def queue_note(self, color: str, text: str) -> None:
        self.note_counter += 1
        self.queue_event(f"n{int(time.time() * 1000)}_{self.note_counter}", "note", color, text)

    def _read_done(self) -> set[str]:
        if not self.done_path.exists():
            return set()

        return {line.strip() for line in self.done_path.read_text(encoding="utf-8").splitlines() if line.strip()}

    def _sync_inbox(self) -> None:
        done = self._read_done()
        now = time.time()

        for event_id in list(self.inbox):
            line, created = self.inbox[event_id]

            if event_id in done:
                del self.inbox[event_id]
            elif line.split("\t", 2)[1] in ("note", "sound") and now - created > NOTE_LIFETIME_SECONDS:
                del self.inbox[event_id]

        text = "".join(line + "\n" for line, _ in self.inbox.values())

        if text != self.inbox_written:
            write_atomic(self.inbox_path, text)
            self.inbox_written = text

    # ---- Checks ----

    def _read_checks(self) -> set[int]:
        if not self.checks_path.exists():
            return set()

        found: set[int] = set()

        for line in self.checks_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()

            if line.isdigit():
                found.add(int(line))

        return found

    # ---- Game events ----

    def _read_events(self) -> list[list[str]]:
        if not self.events_path.exists():
            return []

        with open(self.events_path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()

            if size < self.events_offset:
                self.events_offset = 0  # the file was reset

            f.seek(self.events_offset)
            data = f.read()

        # Only whole lines
        end = data.rfind(b"\n") + 1
        self.events_offset += end
        write_atomic(self.events_offset_path, str(self.events_offset))
        return [line.split("\t") for line in data[:end].decode("utf-8", "replace").splitlines() if line]

    async def _handle_event(self, fields: list[str]) -> None:
        kind, args = fields[0], fields[1:]
        p = self.progress

        def num(i: int) -> int:
            try:
                return int(args[i])
            except (IndexError, ValueError):
                return 0

        if kind == "match_won":
            fight = num(0)
            logger.info(f"Won arcade fight {fight + 1} (score {num(2):,}).")
            await self._add_energy(ENERGY["match_won"], f"fight {fight + 1} won")
        elif kind == "match_lost":
            fight = num(0)
            by_deathlink = num(3) == 1
            logger.info(f"Lost arcade fight {fight + 1} (score {num(2):,}).")

            if self.slot_data.get("death_link") and not by_deathlink:
                await self.send_death(f"{self.player_names.get(self.slot, 'A fighter')} lost arcade fight {fight + 1}")
        elif kind == "perfect":
            await self._add_energy(ENERGY["perfect"], "perfect round")
            await self._send_gift("perfect")
        elif kind == "graded":
            fight, grade, final = num(0), num(1), num(2)
            logger.info(f"Fight {fight + 1} graded: {grade} (final grade so far {final}).")

            if grade >= int(self.slot_data.get("grade_fight", 12)):
                await self._add_energy(ENERGY["good_grade"], f"good grade in fight {fight + 1}")
                await self._scout_own_check(f"grade{fight}")

            if grade >= int(self.slot_data.get("grade_top", 15)):
                await self._send_gift("top_grade")

                if fight >= 6:
                    await self._reveal_hint(f"top{fight}")

            if fight == ids.ARCADE_FIGHTS - 1:
                p["best_final_grade"] = max(int(p.get("best_final_grade", -1)), final)
                tiers = [int(self.slot_data.get(f"grade_final_{i + 1}", 99)) for i in range(3)]
                reached = sum(1 for t in tiers if final >= t)

                if reached:
                    await self._add_energy(ENERGY["final_grade"][reached - 1], f"final grade tier {reached}")

                if reached >= 3:
                    await self._reveal_hint("final")
                elif reached >= 1:
                    await self._scout_own_check(f"final{reached}")

                await self._save_progress()
        elif kind == "bonus":
            stage, result = num(0), num(1)
            logger.info(f"Bonus stage {'car' if stage == 0 else 'basketballs'}: result {result}.")

            if stage == 1 and result >= 20:
                await self._add_energy(ENERGY["bonus_perfect"], "perfect basketball stage")
                await self._reveal_hint("balls20")
            elif result >= (1 if stage == 0 else 10):
                await self._add_energy(ENERGY["bonus"], "bonus stage")
        elif kind == "clear":
            character, score, losses = num(0), num(1), num(2)
            name = ids.CHARACTERS.get(character, f"character {character}")
            await self._add_energy(ENERGY["clear"], "Arcade clear")
            p["clears"] = int(p.get("clears", 0)) + 1
            p["characters"] = sorted(set(p.get("characters", [])) | {character})

            if losses == 0:
                p["no_continue"] = True

            logger.info(f"Arcade cleared with {name}! Score {score:,}, {losses} continue(s). Clears: {p['clears']}.")
            await self._save_progress()
        elif kind in ("setback", "success"):
            mode = self.slot_data.get("send_traps", "on_setback")

            if (kind == "setback" and mode == "on_setback") or (kind == "success" and mode == "on_success"):
                await self._send_caused_trap(args[0] if args else kind)
        elif kind == "trap":
            pass  # the game shows it

    async def _save_progress(self) -> None:
        if not self.progress_loaded:
            return

        await self.send_msgs(
            [{"cmd": "Set", "key": self.progress_key, "default": {}, "want_reply": False,
              "operations": [{"operation": "replace", "value": self.progress}]}]
        )

    # ---- EnergyLink ----

    async def _add_energy(self, amount: int, reason: str) -> None:
        multiplier = int(self.slot_data.get("energy_multiplier", 0))

        if multiplier <= 0 or not self.progress_loaded:
            return

        amount = amount * multiplier // 100

        if int(self.progress.get("clears", 0)) > 0:
            amount = int(amount * ENERGY_REPEAT_RATE)

        total = int(self.progress.get("energy", 0))
        cap = ENERGY_CAP * multiplier // 100
        amount = min(amount, cap - total)

        if amount <= 0:
            return

        self.progress["energy"] = total + amount
        await self.send_msgs(
            [{"cmd": "Set", "key": self.energy_key, "default": 0, "want_reply": False,
              "operations": [{"operation": "add", "value": amount}]}]
        )
        await self._save_progress()
        logger.info(f"+{amount / 1e9:.2f} billion energy to the team: {reason}")

    # ---- Performance hints ----

    async def _reveal_hint(self, trigger: str) -> None:
        if not self.progress_loaded:
            return

        used = self.progress.setdefault("hint_triggers", [])
        hints = self.slot_data.get("perf_hints", [])
        revealed = len(used)

        if trigger in used or revealed >= len(hints):
            return

        location, player = hints[revealed]
        used.append(trigger)
        await self._save_progress()
        await self.send_msgs([{"cmd": "CreateHints", "locations": [location], "player": player}])
        where = self.location_names.lookup_in_slot(location, player)
        owner = self.player_names.get(player, f"Player {player}")
        logger.info(f"Performance hint: one of your items is at {owner}'s {where}.")
        self.queue_note("h", f"Hint: item at {owner}'s {where}")

    async def _scout_own_check(self, trigger: str) -> None:
        """Mid-tier reward: reveal what one of your own unchecked locations holds."""
        if not self.progress_loaded:
            return

        used = self.progress.setdefault("scout_triggers", [])

        if trigger in used:
            return

        hinted = set(self.progress.get("scouted", []))
        candidates = sorted(loc for loc in self.missing_locations if loc not in hinted)

        if not candidates:
            return

        location = random.choice(candidates)
        used.append(trigger)
        self.progress.setdefault("scouted", []).append(location)
        await self._save_progress()
        await self.send_msgs([{"cmd": "LocationScouts", "locations": [location], "create_as_hint": 2}])
        name = self.location_names.lookup_in_game(location)
        logger.info(f"Scouted your check: {name}")
        self.queue_note("h", f"Scouted: {name}")

    # ---- DeathLink ----

    def on_deathlink(self, data: dict) -> None:
        super().on_deathlink(data)
        source = data.get("source", "someone")
        self.queue_event(f"d{int(time.time() * 1000)}", "death", source, data.get("cause", "") or "")

    # ---- TrapLink ----

    async def _send_traplink(self, trap_name: str) -> None:
        await self.send_msgs([{
            "cmd": "Bounce",
            "tags": ["TrapLink"],
            "data": {"time": time.time(), "source": self.player_names.get(self.slot, ""), "trap_name": trap_name},
        }])

    def _on_traplink(self, data: dict) -> None:
        if not self.slot_data.get("trap_link") or data.get("source") == self.player_names.get(self.slot):
            return

        if not self.slot_data.get("receive_traps", 1):  # seeds from before Receive Traps keep receiving
            logger.info(f"Ignored a TrapLink trap from {data.get('source', 'someone')} (Receive Traps is off).")
            return

        name = str(data.get("trap_name", ""))
        key = ids.TRAPS.get(name) or self._match_trap(name)
        self.queue_event(f"l{int(time.time() * 1000)}", "trap", key, f"{data.get('source', 'TrapLink')} (TrapLink)")

    def _match_trap(self, name: str) -> str:
        lower = name.lower()

        for key, words in TRAPLINK_NAMES.items():
            if any(word in lower for word in words):
                return key

        return self._random_trap()

    def _random_trap(self) -> str:
        weights = {k: w for k, w in self.slot_data.get("trap_weights", {}).items() if w > 0}

        if not weights:
            return "hit"

        return random.choices(list(weights), list(weights.values()))[0]

    # ---- Gifting ----

    async def _open_gift_box(self) -> None:
        traits = {t for kind, ts in GIFT_TRAITS.items() for t in ts if kind != "trap" or self.slot_data.get("receive_traps")}
        traits = sorted(traits)
        box = {
            "is_open": True,
            "accepts_any_gift": False,
            "desired_traits": traits,
            "minimum_gift_data_version": GIFT_DATA_VERSION,
            "maximum_gift_data_version": GIFT_DATA_VERSION,
        }
        await self.send_msgs([
            {"cmd": "Set", "key": self.gift_boxes_key, "default": {}, "want_reply": False,
             "operations": [{"operation": "update", "value": {str(self.slot): box}}]},
            {"cmd": "Set", "key": self.gift_box_key(self.slot), "default": {}, "want_reply": False,
             "operations": [{"operation": "default", "value": {}}]},
        ])

    async def _receive_gifts(self, gifts: dict) -> None:
        for gift_id, gift in list(gifts.items()):
            if gift_id in self.gifts_handled:
                continue

            self.gifts_handled.add(gift_id)
            await self.send_msgs([{"cmd": "Set", "key": self.gift_box_key(self.slot), "default": {},
                                   "want_reply": False, "operations": [{"operation": "pop", "value": gift_id}]}])

            if not isinstance(gift, dict):
                continue

            sender_slot = int(gift.get("sender_slot", 0))
            sender = self.player_names.get(sender_slot, "someone")
            item_name = str(gift.get("item_name", "a gift"))

            if gift.get("is_refund"):
                logger.info(f"{sender} sent back {item_name}.")
                continue

            effect, quality = self._gift_effect(gift)

            if effect is None:
                await self._refund_gift(gift)
                logger.info(f"Sent back {item_name} from {sender}: nothing in 3rd Strike uses it.")
                continue

            if effect == "trap" and not self.slot_data.get("receive_traps"):
                await self._refund_gift(gift)
                logger.info(f"Sent back {item_name} from {sender}: Receive Traps is off.")
                continue

            amount = max(1, min(int(gift.get("amount", 1)), 3))
            logger.info(f"Gift from {sender}: {item_name} x{amount} ({effect}).")

            for n in range(amount):
                if effect == "trap":
                    self.queue_event(f"g{gift_id}_{n}", "trap", self._random_trap(), sender)
                else:
                    self.queue_event(f"g{gift_id}_{n}", "boost", effect, int(quality * 100), sender)

    def _gift_effect(self, gift: dict) -> tuple[str | None, float]:
        for trait in gift.get("traits", []) or []:
            name = trait.get("trait") if isinstance(trait, dict) else None
            effect = TRAIT_TO_EFFECT.get(name)

            if effect is not None:
                return effect, float(trait.get("quality", 1.0) or 1.0)

        return None, 0.0

    async def _refund_gift(self, gift: dict) -> None:
        refund = dict(gift)
        refund["is_refund"] = True
        key = self.gift_box_key(int(gift.get("sender_slot", 0)), int(gift.get("sender_team", self.team)))
        await self.send_msgs([{"cmd": "Set", "key": key, "default": {}, "want_reply": False,
                               "operations": [{"operation": "update", "value": {refund["id"]: refund}}]}])

    def _gift_recipients(self, traits: list[str], require: set[str] | None = None) -> list[int]:
        """Open boxes that accept these traits; with `require`, only boxes that explicitly want one of those."""
        recipients = []

        for slot_text, box in self.gift_boxes.items():
            try:
                slot = int(slot_text)
            except ValueError:
                continue

            if slot == self.slot or not isinstance(box, dict) or not box.get("is_open"):
                continue

            if not (box.get("minimum_gift_data_version", 0) <= GIFT_DATA_VERSION
                    <= box.get("maximum_gift_data_version", GIFT_DATA_VERSION)):
                continue

            desired = set(box.get("desired_traits", []))

            if require is not None:
                if require & desired:
                    recipients.append(slot)
            elif box.get("accepts_any_gift") or set(traits) & desired:
                recipients.append(slot)

        return recipients

    async def _send_caused_trap(self, reason: str) -> None:
        """send_traps: sabotage another player for a setback or a success (gift, and TrapLink if allowed)."""
        now = time.time()
        self.trap_send_times = [t for t in self.trap_send_times if now - t < TRAP_SEND_WINDOW]

        if len(self.trap_send_times) >= TRAP_SEND_LIMIT:
            logger.info(f"Trap not sent ({reason}): already {TRAP_SEND_LIMIT} in the last minute.")
            return

        sent_to: list[str] = []

        if self.slot_data.get("gifting"):
            recipients = [slot for slot in self._gift_recipients(["Trap"], require=TRAP_TRAITS)]

            if recipients:
                name, traits = random.choice(TRAP_GIFTS)
                receiver = random.choice(recipients)
                await self._put_gift(receiver, name, traits)
                sent_to.append(f"{name} to {self.player_names.get(receiver, f'Player {receiver}')}")

        if self.slot_data.get("send_traps_traplink", 1):
            trap_name = random.choice(TRAP_LINK_SENT)
            await self._send_traplink(trap_name)
            sent_to.append(f"{trap_name} to TrapLink")

        if not sent_to:
            logger.info(f"No one to send a trap to for that ({reason}): no game here accepts trap gifts and TrapLink sending is off.")
            return

        self.trap_send_times.append(now)
        logger.info(f"Trap sent ({reason}): {', '.join(sent_to)}.")
        self.queue_note("t", f"Trap sent! ({reason})")

    async def _send_gift(self, reason: str) -> None:
        if not self.slot_data.get("gifting"):
            return

        item_name, traits = GIFTS_SENT[reason]
        recipients = self._gift_recipients([t for t, _ in traits])

        if not recipients:
            return

        receiver = random.choice(recipients)
        await self._put_gift(receiver, item_name, traits)
        name = self.player_names.get(receiver, f"Player {receiver}")
        logger.info(f"Sent a {item_name} to {name}.")
        self.queue_note("g", f"Gift sent: {item_name} to {name}")

    async def _put_gift(self, receiver: int, item_name: str, traits: list[tuple[str, float]]) -> None:
        gift_id = uuid.uuid4().hex
        gift = {
            "id": gift_id,
            "item_name": item_name,
            "amount": 1,
            "traits": [{"trait": t, "quality": q, "duration": 1.0} for t, q in traits],
            "sender_slot": self.slot,
            "receiver_slot": receiver,
            "sender_team": self.team,
            "receiver_team": self.team,
            "is_refund": False,
        }
        await self.send_msgs([{"cmd": "Set", "key": self.gift_box_key(receiver), "default": {}, "want_reply": False,
                               "operations": [{"operation": "update", "value": {gift_id: gift}}]}])

    # ---- Goal ----

    def _goal_status(self) -> list[tuple[str, bool]]:
        sd, p = self.slot_data, self.progress
        clears = int(p.get("clears", 0))
        characters = len(p.get("characters", []))
        status = [(f"Arcade clears: {clears}/{sd.get('goal_clears', 1)}", clears >= int(sd.get("goal_clears", 1)))]
        need_chars = int(sd.get("goal_characters", 1))

        if need_chars > 1:
            status.append((f"Different characters: {characters}/{need_chars}", characters >= need_chars))

        tier = int(sd.get("goal_final_grade", 0))

        if tier:
            threshold = int(sd.get(f"grade_final_{tier}", 99))
            best = int(p.get("best_final_grade", -1))
            status.append((f"Final grade tier {tier} clear", best >= threshold))

        if sd.get("goal_no_continue"):
            status.append(("Clear without continues", bool(p.get("no_continue"))))

        if sd.get("goal_full_arsenal"):
            owned = {item.item for item in self.items_received}
            arsenal = sd.get("arsenal", [])
            have = sum(1 for i in arsenal if i in owned)
            status.append((f"Full arsenal: {have}/{len(arsenal)}", have >= len(arsenal)))

        percent = int(sd.get("goal_check_percentage", 0))

        if percent:
            total = len(self.checked_locations) + len(self.missing_locations)
            done = len(self.checked_locations) * 100 // max(1, total)
            status.append((f"Checks done: {done}%/{percent}%", done >= percent))

        return status

    def goal_report(self) -> list[str]:
        if not self.slot_data:
            return ["Not connected."]

        return [f"{'[x]' if ok else '[ ]'} {text}" for text, ok in self._goal_status()]

    async def _check_goal(self) -> None:
        if self.goal_sent or not self.progress_loaded:
            return

        if all(ok for _, ok in self._goal_status()):
            self.goal_sent = True
            await self.send_msgs([{"cmd": "StatusUpdate", "status": ClientStatus.CLIENT_GOAL}])
            logger.info("Goal complete!")
            self.queue_note("p", "GOAL COMPLETE!")

    # ---- Main loop ----

    async def poll_game(self) -> None:
        if not self.slot or not self.slot_data:
            return

        self._write_items()
        new_checks = self._read_checks() - self.checked_locations

        if new_checks:
            await self.check_locations(new_checks)

        # Events wait until the saved progress is loaded, so counts aren't lost
        if self.progress_loaded:
            for fields in self._read_events():
                await self._handle_event(fields)

        self._sync_inbox()
        await self._check_goal()

    def end_session(self) -> None:
        """Takes the game out of Archipelago mode, so normal play isn't restricted."""
        try:
            self.session_path.unlink(missing_ok=True)
        except OSError as e:
            logger.warning(f"Couldn't remove {self.session_path}: {e}")

    async def shutdown(self) -> None:
        self.end_session()
        await super().shutdown()

    def make_gui(self):
        from . import gui

        ui = gui.make_gui(super().make_gui())

        if tracker_loaded:
            ui.base_title += f" | Universal Tracker {UT_VERSION}"

        return ui


async def game_loop(ctx: SF3Context) -> None:
    while not ctx.exit_event.is_set():
        try:
            await ctx.poll_game()
        except Exception as e:  # keep the loop alive on a bad file read
            logger.exception(f"Error talking to the game: {e}")

        await asyncio.sleep(POLL_SECONDS)


def launch(*launch_args: str) -> None:
    import Utils

    Utils.init_logging("SF3Client", exception_logger="Client")

    async def main(args) -> None:
        ctx = SF3Context(args.connect, args.password, args.game_dir)

        if tracker_loaded:
            # Connect as the player, not as a tracker (a tracker can't send checks). Universal Tracker builds its
            # logic when the connection is made.
            ctx.tags = set(ctx.tags) - {"Tracker"}

        ctx.server_task = asyncio.create_task(server_loop(ctx), name="ServerLoop")

        if gui_enabled:
            ctx.run_gui()

        if tracker_loaded and ctx.ui is not None:
            ctx.set_callback(ctx.ui.set_in_logic)

        ctx.run_cli()
        game_task = asyncio.create_task(game_loop(ctx), name="GameLoop")
        await ctx.exit_event.wait()
        ctx.server_address = None
        await ctx.shutdown()
        game_task.cancel()

    parser = get_base_parser(description="Street Fighter III 3rd Strike (3SX) Archipelago client.")
    parser.add_argument("--game-dir", default=None, help="3SX archipelago folder (defaults to the 3SX data folder)")
    parser.add_argument("url", default="", type=str, nargs="?", help="Archipelago connection url")
    args = parser.parse_args(launch_args)
    args = handle_url_arg(args, parser=parser)

    try:
        import colorama

        colorama.just_fix_windows_console()
    except Exception:
        pass

    asyncio.run(main(args))
