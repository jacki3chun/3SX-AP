"""The item grid beside the client's log: buttons, special moves, Super Arts, EX, mechanics, characters and arcade
progress, lit up as they're found. Everything is drawn with Kivy shapes (no game art).

With Universal Tracker installed, the arcade fights that are in logic but not done get a green outline.
"""

from collections import Counter
from typing import Any

from . import ids

# Arcade button colors, by strength (light, medium, heavy)
STRENGTH_COLORS = [(0.25, 0.65, 1.0, 1), (1.0, 0.8, 0.15, 1), (0.95, 0.25, 0.25, 1)]
LIT = (0.85, 0.45, 0.1, 1)  # moves, mechanics and characters found
DONE = (0.2, 0.7, 0.3, 1)  # arcade fights won
OFF = (0.22, 0.22, 0.25, 1)
OFF_TEXT = (0.55, 0.55, 0.6, 1)
LIT_TEXT = (1, 1, 1, 1)
IN_LOGIC = (0.3, 0.95, 0.4, 1)
NO_OUTLINE = (0, 0, 0, 0)

BUTTON_LABELS = ["LP", "MP", "HP", "LK", "MK", "HK"]
MECHANIC_LABELS = {
    "Grab": "Grab",
    "Forward Dash": "Dash",
    "Back Dash": "Back Dash",
    "Jump": "Jump",
    "High Jump": "Hi Jump",
    "High Parry": "Parry",
    "Low Parry": "Low Parry",
    "Air Parry": "Air Parry",
    "Red Parry": "Red Parry",
    "Grab Break": "Grab Break",
    "Quick Stand": "Quick Stand",
    "Taunt": "Taunt",
    "Target Combos": "Target",
    "Universal Overhead": "Overhead",
}
def make_gui(base_class: type) -> type:
    """Wraps the client window class (Archipelago's, or Universal Tracker's) with the item grid."""
    from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
    from kivy.metrics import dp
    from kivy.uix.behaviors import ButtonBehavior
    from kivy.uix.label import Label
    from kivymd.uix.boxlayout import MDBoxLayout
    from kivymd.uix.gridlayout import MDGridLayout
    from kivymd.uix.label import MDLabel
    from kivymd.uix.scrollview import MDScrollView

    class Tile(ButtonBehavior, Label):
        """A rounded tile (or a round arcade button) with a label, lit or not, optionally outlined."""

        def __init__(self, text: str, round_shape: bool = False, lit_color=LIT, size_dp=(0, 26), **kwargs):
            super().__init__(text=text, font_size=dp(11), halign="center", valign="middle", shorten=True,
                             shorten_from="right", **kwargs)
            self.round_shape = round_shape
            self.lit_color = lit_color
            self.size_hint_y = None
            self.height = dp(size_dp[1])

            if size_dp[0]:
                self.size_hint_x = None
                self.width = dp(size_dp[0])

            with self.canvas.before:
                self._fill = Color(*OFF)
                self._shape = Ellipse() if round_shape else RoundedRectangle(radius=[dp(5)])
                self._border_color = Color(*NO_OUTLINE)
                self._border = Line(width=dp(1.4))

            self.bind(pos=self._redraw, size=self._redraw)
            self.set_state(False)

        def _redraw(self, *_args) -> None:
            self.text_size = self.size

            if self.round_shape:
                d = min(self.width, self.height)
                x = self.x + (self.width - d) / 2
                y = self.y + (self.height - d) / 2
                self._shape.pos, self._shape.size = (x, y), (d, d)
                self._border.ellipse = (x, y, d, d)
            else:
                self._shape.pos, self._shape.size = self.pos, self.size
                self._border.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(5))

        def set_state(self, lit: bool, outline: bool = False, color=None) -> None:
            self._fill.rgba = (color or self.lit_color) if lit else OFF
            self.color = LIT_TEXT if lit else OFF_TEXT
            self._border_color.rgba = IN_LOGIC if outline else NO_OUTLINE

    def section(title: str) -> MDLabel:
        return MDLabel(text=title, role="small", bold=True, size_hint_y=None, height=dp(20), adaptive_height=False)

    def tile_row(cols: int, spacing: float = 4) -> MDGridLayout:
        return MDGridLayout(cols=cols, spacing=dp(spacing), size_hint_y=None, adaptive_height=True)

    class SF3Manager(base_class):
        base_title = "Street Fighter III 3rd Strike Client"

        in_logic: set[str] = set()
        selected_character: int | None = None

        def build(self):
            container = super().build()
            self.item_panel = MDBoxLayout(orientation="vertical", size_hint_y=None, adaptive_height=True,
                                          spacing=dp(4), padding=(dp(8), dp(6)))
            scroll = MDScrollView(size_hint_x=None, width=dp(250))
            scroll.add_widget(self.item_panel)
            self.main_area_container.add_widget(scroll)
            self.build_item_panel()
            return container

        # ---- Layout ----

        def build_item_panel(self) -> None:
            """(Re)builds the tiles: which ones exist depends on the seed's options."""
            panel = self.item_panel
            panel.clear_widgets()
            data: dict[str, Any] = self.ctx.slot_data or {}
            options: dict[str, Any] = data.get("options") or {}
            self.per_character = data.get("character_mode") == "per_character"
            self.character_tiles: dict[int, Tile] = {}

            if self.per_character:  # the character list first: it picks what the rest shows
                self.add_character_tiles(data)

            panel.add_widget(section("Buttons"))
            grid = tile_row(6, 4)
            self.button_tiles = []

            for i, label in enumerate(BUTTON_LABELS):
                tile = Tile(label, round_shape=True, lit_color=STRENGTH_COLORS[i % 3], size_dp=(0, 30))
                self.button_tiles.append(tile)
                grid.add_widget(tile)

            panel.add_widget(grid)

            if self.per_character:
                self.characters: list[int] = list(data.get("characters") or [])

                if self.selected_character not in self.characters:
                    # Start on the first character you have
                    owned = {self.ctx.item_names.lookup_in_game(item.item) for item in self.ctx.items_received}
                    playable = [c for c in self.characters if ids.character_item(c) in owned]
                    self.selected_character = (playable or self.characters or [None])[0]

                self.moves_title = section("")
                panel.add_widget(self.moves_title)
            else:
                panel.add_widget(section("Special moves"))

            special_slots = ids.SHARED_SPECIALS

            if self.per_character and self.selected_character is not None:
                special_slots = ids.SPECIAL_COUNTS[self.selected_character]

            grid = tile_row(7)
            self.special_tiles = [Tile(str(k + 1)) for k in range(special_slots)]

            for tile in self.special_tiles:
                grid.add_widget(tile)

            panel.add_widget(grid)

            panel.add_widget(section("Super Arts and EX"))
            grid = tile_row(4)
            self.super_tiles = [Tile(numeral) for numeral in ("I", "II", "III")]
            self.ex_tile = Tile("EX")

            for tile in self.super_tiles + [self.ex_tile]:
                grid.add_widget(tile)

            panel.add_widget(grid)

            locked = options.get("locked_mechanics")

            if locked is None:  # a seed from before the options were saved: the default locks
                locked = [m for m in ids.MECHANICS if m not in ids.UNLOCKED_BY_DEFAULT]

            self.mechanics = [m for m in ids.MECHANICS if m in locked and m not in ids.RETIRED_MECHANICS]

            if not options.get("lock_mechanics", 1):
                self.mechanics = []

            self.mechanic_tiles: dict[str, Tile] = {}

            if self.mechanics:
                panel.add_widget(section("Mechanics"))
                grid = tile_row(3)

                for mechanic in self.mechanics:
                    tile = Tile(MECHANIC_LABELS.get(mechanic, mechanic))
                    self.mechanic_tiles[mechanic] = tile
                    grid.add_widget(tile)

                panel.add_widget(grid)

            if not self.per_character:
                self.add_character_tiles(data)

            self.arcade_title = section("Arcade")
            panel.add_widget(self.arcade_title)
            grid = tile_row(5)
            self.fight_tiles = [Tile(str(n + 1)) for n in range(ids.ARCADE_FIGHTS)]
            self.fight_tiles[-1].text = "Gill"

            for tile in self.fight_tiles:
                grid.add_widget(tile)

            panel.add_widget(grid)
            self.goal_label = MDLabel(text="", role="small", adaptive_height=True)
            panel.add_widget(self.goal_label)
            self.update_item_panel()

        def add_character_tiles(self, data: dict[str, Any]) -> None:
            if not (data.get("lock_characters") or self.per_character):
                return

            self.item_panel.add_widget(section("Characters" + (" (tap one to show it)" if self.per_character else "")))
            grid = tile_row(4)

            for cid in data.get("characters") or []:
                tile = Tile(ids.CHARACTERS[cid], size_dp=(0, 24))

                if self.per_character:
                    tile.bind(on_release=lambda _t, c=cid: self.select_character(c))

                self.character_tiles[cid] = tile
                grid.add_widget(tile)

            self.item_panel.add_widget(grid)

        def select_character(self, cid: int) -> None:
            self.selected_character = cid
            self.build_item_panel()

        # ---- State ----

        def update_item_panel(self) -> None:
            ctx = self.ctx
            data: dict[str, Any] = ctx.slot_data or {}
            names = Counter(ctx.item_names.lookup_in_game(item.item) for item in ctx.items_received) if data else Counter()

            def owned(name: str) -> int:
                return names.get(name, 0)

            lock_buttons = data.get("lock_buttons", 1)

            for name, tile in zip(ids.BUTTONS, self.button_tiles):
                tile.set_state(not lock_buttons or owned(name) > 0)

            cid = self.selected_character if self.per_character else None

            if cid is None:
                progressive = owned(ids.PROGRESSIVE_SPECIAL_ITEM)
                special_owned = [k < progressive or owned(ids.shared_special_item(k)) > 0 for k in range(len(self.special_tiles))]
                arts = [ids.shared_super_art_item(a) for a in range(3)]
                art_count = owned(ids.PROGRESSIVE_SUPER_ART_ITEM)
                ex = owned(ids.SHARED_EX_ITEM) > 0
            else:
                character = ids.CHARACTERS[cid]
                self.moves_title.text = f"{character}: special moves"
                special_owned = [owned(ids.special_item(cid, k)) > 0 for k in range(len(self.special_tiles))]
                arts = [ids.super_art_item(cid, a) for a in range(3)]
                art_count = owned(ids.progressive_super_art_item(cid))
                ex = owned(ids.ex_item(cid)) > 0

            if not data.get("lock_specials", 1):
                special_owned = [True] * len(self.special_tiles)

            for tile, lit in zip(self.special_tiles, special_owned):
                tile.set_state(lit)

            # Progressive Super Arts light up in order; numbered ones by number
            for a, tile in enumerate(self.super_tiles):
                tile.set_state(not data.get("lock_supers", 1) or a < art_count or owned(arts[a]) > 0)

            self.ex_tile.set_state(not data.get("lock_ex", 1) or ex)

            for mechanic, tile in self.mechanic_tiles.items():
                tile.set_state(owned(mechanic) > 0)

            for c, tile in self.character_tiles.items():
                tile.set_state(owned(ids.character_item(c)) > 0, outline=self.per_character and c == cid)

            # Arcade fights: won (filled), in logic per Universal Tracker (outlined)
            checked = ctx.checked_locations or set()

            for n, tile in enumerate(self.fight_tiles):
                name = ids.fight_location(cid, n) if cid is not None else ids.shared_fight_location(n)
                location = ids.LOCATION_TABLE.get(name)
                done = location in checked
                tile.set_state(done, outline=not done and name in self.in_logic, color=DONE)

            self.arcade_title.text = f"Arcade ({ids.CHARACTERS[cid]})" if cid is not None else "Arcade"
            total = len(ctx.server_locations or ()) if hasattr(ctx, "server_locations") else 0
            text = f"Checks: {len(checked)}/{total}" if total else ""

            if hasattr(ctx, "goal_report") and data:
                try:
                    text += "\nGoal:\n" + "\n".join(ctx.goal_report())
                except Exception:  # never let the panel break the client
                    pass

            self.goal_label.text = text

        def set_in_logic(self, locations: list[str]) -> bool:
            self.in_logic = set(locations)

            if hasattr(self, "fight_tiles"):  # Universal Tracker can report before the window is built
                self.update_item_panel()

            return True

    return SF3Manager
