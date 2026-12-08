#ifndef PORT_ARCHIPELAGO_AP_OVERLAY_H
#define PORT_ARCHIPELAGO_AP_OVERLAY_H

// Notification strip in the top right corner (where player 2's score would be in single player).

#include "types.h"

// Text colors (ARGB, multiplied with the white font)
#define AP_COLOR_WHITE 0xFFFFFFFF
#define AP_COLOR_PROGRESSION 0xFFD090FF
#define AP_COLOR_USEFUL 0xFF80B8FF
#define AP_COLOR_TRAP 0xFFFF6060
#define AP_COLOR_DEATHLINK 0xFFFFA040
#define AP_COLOR_GIFT 0xFF80FF90
#define AP_COLOR_HINT 0xFFFFF070
#define AP_COLOR_CHECK 0xFFC8C8C8

/// Queues a message. Long messages are cut to fit.
void APOverlay_Push(u32 color, const char* text);

/// Text shown when no message is queued (active trap countdowns, unlocked characters), or NULL. Copied.
void APOverlay_SetStatus(u32 color, const char* text);

void APOverlay_Clear();

void APOverlay_Render();

#endif
