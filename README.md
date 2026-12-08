# 3SX-AP: Street Fighter III 3rd Strike for Archipelago

Archipelago multiworld support for Street Fighter III: 3rd Strike, built on [3SX](https://github.com/crowded-street/3sx),
a native PC port of the PS2 version.

You start with one heavy attack button. The other buttons, special moves, Super Arts, EX moves and universal
mechanics (grab, dashes, parries, ...) are items. By default you pick any character and moves unlock for everyone
("Progressive Special Move", "Progressive Super Art"); a per_character mode makes characters and each of their moves
separate items.
Checks are arcade wins, finishes, bonus stages, grades and skills. The goal is clearing Arcade, with optional extra
conditions. Traps, DeathLink, TrapLink, gifting, EnergyLink and performance hints are supported.

## Playing

Download `3sx-ap-windows.zip` from the [Releases](../../releases) page: it has the game, the apworld and a setup guide
([English](apworld/sf3_third_strike/docs/setup_en.md), [español](apworld/sf3_third_strike/docs/setup_es.md)). You
need your own copy of the game. See the [game page](apworld/sf3_third_strike/docs/en_Street%20Fighter%20III%203rd%20Strike.md)
for the options, checks and goals.

## Layout

This repository is [3SX](https://github.com/crowded-street/3sx) with Archipelago support added. 3SX's own readme is
[README-3SX.md](README-3SX.md).

| Path | What |
|---|---|
| `src/port/archipelago/` | The game-side code, plus small hooks in the game engine (compare with 3SX's history). |
| `apworld/sf3_third_strike/` | The Archipelago world and client. |
| `tools/archipelago/build_apworld.py` | Builds `dist/sf3_third_strike.apworld`. |
| `tools/archipelago/package_game.py` | Packages `dist/3sx-ap-windows.zip`: game build, apworld, setup guide and source. |
| `tools/archipelago/gen_moves.py` | Decodes the special move inputs from the game's command tables. |
| `ROADMAP.md` | What's planned. |

## How the game and the client talk

Through files in `<3SX data folder>/archipelago/` (on Windows `%APPDATA%\CrowdedStreet\3SX\archipelago`):

- `session.txt`: written by the client. The game is restricted only while it exists.
- `items.txt`: written by the client, every received item ID.
- `checks.txt`: appended by the game, every completed location ID.
- `inbox.txt` / `inbox_done.txt`: events for the game (notifications, traps, DeathLink, gift boosts), and the ones it
  has handled.
- `events.txt`: appended by the game: matches, grades, bonus stages and clears, for the goal and the links.

Item and location IDs are defined twice and must stay in sync: `src/port/archipelago/ap_ids.h` and
`apworld/sf3_third_strike/ids.py`.

## Building

Game (MSYS2 MinGW64 shell, see `docs/building.md` for the one-time setup):

```
sh build-deps.sh
CC=clang CXX=clang++ cmake -G Ninja -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
cmake --install build --prefix build/application
```

apworld: `python tools/archipelago/build_apworld.py`. Release zip: `python tools/archipelago/package_game.py`.

## License

- The game (everything from 3SX, and the game-side Archipelago code in `src/port/archipelago/`) is under the
  [GNU AGPL v3](LICENSE), like 3SX. Whoever gets a game build must be able to get its source: the release zip includes
  it.
- The apworld (`apworld/`) and the scripts in `tools/archipelago/` are under the [MIT license](apworld/LICENSE), like
  Archipelago itself.

Street Fighter III: 3rd Strike is a trademark of Capcom. This project is not affiliated with Capcom, and contains no
game data: you need your own copy.
