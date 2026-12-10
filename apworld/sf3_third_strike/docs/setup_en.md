# Street Fighter III 3rd Strike Setup Guide

This guide takes you from nothing to playing 3rd Strike in an Archipelago multiworld. It takes about 10 minutes.

## What you need

- **Your own copy of the game** for PlayStation 2: *Street Fighter III: 3rd Strike* or *Street Fighter Anniversary
  Collection*, as an `.iso` file made from your disc. This project doesn't provide the game.
- **Archipelago**, version 0.6.4 or later. Download it from [archipelago.gg](https://archipelago.gg/tutorial/Archipelago/setup/en)
  and install it.
- **`3sx-ap-windows.zip`**, the 3SX-AP download. It holds the game program, the Street Fighter world for
  Archipelago and this guide.
- A Windows PC. A controller is recommended (Xbox-style controllers work out of the box).

## Setting up (once)

### 1. Unzip the download

Right-click `3sx-ap-windows.zip` and choose **Extract All**. Put the folder anywhere you like, for example your
Desktop. Inside you'll find:

- `game` — the game itself
- `sf3_third_strike.apworld` — adds 3rd Strike to Archipelago
- `SETUP.md` / `SETUP_es.md` — this guide in English and Spanish
- `source` — the source code (you don't need it to play)

### 2. Add 3rd Strike to Archipelago

Double-click `sf3_third_strike.apworld`. Archipelago installs it.

If double-clicking doesn't work, copy the file into the `custom_worlds` folder inside your Archipelago folder
(usually `C:\ProgramData\Archipelago\custom_worlds`).

If the Archipelago Launcher was open, close it and open it again.

### 3. Start the game once

Open the `game` folder and double-click `3sx.exe`.

- **Windows may warn you** ("Windows protected your PC") because the program isn't signed. Click **More info**, then
  **Run anyway**.
- **The game asks for your copy of 3rd Strike** the first time. Click **OK**, find your `.iso` file in the window that
  opens and select it. The game copies what it needs, which can take a minute, and tells you when it's done. This only
  happens once: you can move or delete the `.iso` afterwards.

If you see an error after choosing the file, it's not a valid copy of one of the two supported games. The window
opens again so you can pick another file.

Close the game for now.

### 4. Make your player file

Archipelago needs a small settings file (a "YAML") for each player.

1. Open the **Archipelago Launcher** and click **Options Creator**.
2. Pick **Street Fighter III 3rd Strike**.
3. Type your **player name**. Remember it exactly: you'll need it to connect.
4. Change any options you like. The defaults are a good start: you pick any character, start with one heavy attack
   button, and find the rest of your moves. In a big multiworld (8+ players), consider lowering **Fight Requirement
   Scale** to 60-70; the game page explains each option with suggestions.
5. Click **Export Options** and save the file.

Send that file to whoever is hosting the game (the "host"). The host gives you back a **server address**, something
like `archipelago.gg:38281`.

## Playing

1. Open the **Archipelago Launcher** and click **Street Fighter III 3rd Strike Client**.
2. In the box at the top of the client, type the server address the host gave you and click **Connect**.
3. When it asks, type your **player name**, exactly as in your player file.
4. Start the game (`game\3sx.exe`) and choose **Arcade** mode.

Keep the client open the whole time you play: it's what sends your progress to the others and brings you your items.

Versus, Training and the other modes are never affected. If you close the client, the game goes back to normal.

### The item grid and the tracker (optional)

The column on the right of the client is your item grid: buttons, special moves, Super Arts, EX, locked mechanics,
characters and arcade fights. Orange means found, gray means still locked, green means a fight won. In per_character
mode, tap a character to see their moves.

For a full tracker, also install **Universal Tracker**: download `tracker.apworld` from its
[releases page](https://github.com/FarisTheAncient/Archipelago/releases) and double-click it, like the 3rd Strike
apworld. The client then adds a **Tracker** tab listing every check you can do with what you have, and outlines in
green the arcade fights that are in logic. Nothing else changes: the client works the same without it.

## What to expect in game

- **You start with only one attack button.** The other buttons, special moves, Super Arts, EX moves and moves like
  throws, dashes and parries are items you or other players find.
- **Checks** are things you do in Arcade mode: winning fights and rounds, special finishes, bonus stages, good
  grades, combos and parries.
- **Messages appear in the top right corner**: items you receive, traps, gifts and hints.
- **Playing badly sabotages the others:** when you lose a round, get stunned or get hit by a Super Art, a trap is
  sent to the other players whose games accept traps (TrapLink). By default nothing sabotages you; if you turn traps on for
  yourself, they're announced a second before they hit.
- **The goal** is clearing Arcade mode (beating Gill), plus anything extra the options asked for.

## Useful client commands

Type these in the box at the bottom of the client and press Enter:

- `/unlocks` — what you've unlocked so far (the item grid shows it too)
- `/goal` — how close you are to your goal
- `/moves Hugo` — a character's special moves and their inputs
- `/explain Taunt` — what an item does (the client also explains each new kind of item the first time
  you get one)
- `/sound 120` — plays game sound 120, to find one you like; `/itemsound 120` uses it when you receive items and
  `/alertsound 120` for traps (`0` turns a sound off)

## If something goes wrong

- **"Connection refused" or it won't connect:** check the server address with the host. If you're hosting on the
  same PC, use `localhost:38281` (with your port number).
- **"Invalid slot" or "name not found":** the player name you typed doesn't match the one in your player file.
  Names are case sensitive.
- **The client warns about a "protocol" mismatch:** the game, the 3rd Strike world and the seed come from different
  versions. Make sure everyone uses the same `3sx-ap-windows.zip`, and install its `sf3_third_strike.apworld` again.
- **The game still restricts you after you stopped playing Archipelago:** open the client and close it again. If that
  doesn't help, press Windows + R, paste `%APPDATA%\CrowdedStreet\3SX\archipelago`, press Enter and delete
  `session.txt`.
- **Reporting a problem:** please include the logs.
  - Game log: press Windows + R, paste `%APPDATA%\CrowdedStreet\3SX\logs`, press Enter. Send the newest file.
  - Client log: in your Archipelago folder, open `logs` and send the newest `SF3Client_...` file.
