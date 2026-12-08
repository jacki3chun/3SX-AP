#ifndef PORT_ARCHIPELAGO_H
#define PORT_ARCHIPELAGO_H

// Archipelago multiworld integration.
//
// The game talks to the Archipelago client (a Python program shipped in the apworld) through plain files in
// <pref path>/archipelago/:
//   session.txt      written by the client: key=value settings of the connected slot. Its presence turns AP mode on.
//   items.txt        written by the client: every item ID received so far, one per line.
//   checks.txt       appended by the game: every location ID completed, one per line.
//   inbox.txt        written by the client: events for the game (notifications, traps, DeathLink, gift boosts), one
//                    per line as `id<TAB>kind<TAB>args...`.
//   inbox_done.txt   appended by the game: ids of inbox events it has handled, so they're never handled twice.
//   events.txt       appended by the game: what happened in game (matches, grades, clears...), read by the client.
//
// Restrictions apply only to the human player in Arcade mode, never to the CPU or to other modes.

#include "structs.h"
#include "types.h"

#include <stdbool.h>

void AP_Init();

/// Call once per frame. Polls the client's files for changes and runs timed effects.
void AP_Tick();

bool AP_IsActive();

/// Removes the attack buttons the player hasn't unlocked from a game input word (`side` is 0 or 1), and applies
/// input traps.
u16 AP_FilterInput(int side, u16 sw);

/// Whether the command (special move) in slot `slot` of the command table may be recognized for this player.
// Names special moves on the notification strip as the player does them (once per match each)
void AP_OnCommandsChecked(const PLW* pl);

bool AP_IsCommandSlotAllowed(const PLW* pl, int slot);

/// ORs the move-disable flags for everything the player hasn't unlocked into the player's flags.
/// Call wherever `spmv_ng_flag` / `spmv_ng_flag2` are loaded at round start.
void AP_AdjustMoveFlags(PLW* wk);

/// Whether the character may be confirmed on the character select screen.
bool AP_IsCharacterSelectable(int character);

/// Call every frame the character select screen runs.
void AP_OnSelectScreen();

/// Call every frame of a round in progress (from plcnt_move, before the players move).
void AP_FightFrame();

/// Scales damage `*damage` dealt by `attacker_side` to `defender_side` for one-fight boosts.
// attack_kind: the attacker's at_koa (0x980 = Super Art), as the game uses for Super Art finishes
void AP_ScaleDamage(int attacker_side, int defender_side, s16* damage, int attack_kind);
// A hit was blocked or parried (it still went through AP_ScaleDamage, for chip damage)
void AP_OnHitGuarded(int defender_side);

/// A round was won (not a double KO). `stage_index` is the 0-based arcade fight, `round_result` the game's
/// Round_Result bits for the round. Called for either side.
void AP_OnRoundWon(int side, int stage_index, u16 round_result, bool perfect);

/// A bonus stage ended. `stage` is 0 for the car, 1 for the basketballs. For the car, `result` is 1 when it was fully
/// destroyed. For the basketballs, `result` counts parried balls (20 is perfect) and `ex_result` the other hits.
void AP_OnBonusStageEnd(int stage, int result, int ex_result);

/// The player's grade for a won arcade fight was computed. `fight_index` is 0-based, `grade` and `final_grade` are
/// grade indexes 0..31 (see grade_t_table). `final_grade` is the running final grade of the arcade run.
void AP_OnFightGraded(int side, int fight_index, int grade, int final_grade);

/// A combo ended on the opponent of `side`'s attacker: `side` is the attacking player.
void AP_OnCombo(int side, int hits);

/// The player on `side` parried.
void AP_OnParry(int side);

/// A match was won in Arcade mode. `stage_index` is the 0-based fight number before it's advanced.
void AP_OnArcadeMatchWon(int side, int character, int stage_index, bool super_art_finish);

/// The human on `side` lost a match against the CPU in Arcade mode.
void AP_OnArcadeMatchLost(int side, int stage_index);

/// Draws the notification strip. Call once per frame, before the frame is rendered.
void AP_RenderOverlay();

#endif
