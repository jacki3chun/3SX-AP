#include "port/archipelago/ap_overlay.h"
#include "core/render_primitives.h"
#include "core/renderer.h"
#include "sf33rd/Source/Game/rendering/mtrans.h"
#include "sf33rd/Source/Game/ui/sc_sub.h"

#include <SDL3/SDL.h>

#define MAX_MESSAGES 32
#define MAX_TEXT 96
#define MESSAGE_FRAMES 180   // 3 s
#define BUSY_MESSAGE_FRAMES 90 // when more than 3 are waiting
#define BUSY_THRESHOLD 3

// The strip: right-aligned, in the score row above the CPU's life bar (canvas is 384x224)
#define STRIP_RIGHT 381
#define STRIP_MIN_LEFT 214 // stays clear of the round timer in the middle
#define STRIP_TEXT_Y 3
#define STRIP_TOP 0
#define STRIP_BOTTOM 14
#define STRIP_PADDING 4
#define FLASH_FRAMES 75     // new messages flash their border (1.25 s)
#define FLASH_BLINK_FRAMES 6 // white / color every 6 frames
#define WHITE 0xFFFFFFFF
#define STRIP_BACKGROUND 0xC0000000
#define FONT_PALETTE 9

s32 SSGetDrawSizePro(const char* str);

typedef struct {
    u32 color;
    char text[MAX_TEXT];
} Message;

static Message queue[MAX_MESSAGES];
static int queue_head = 0;
static int queue_count = 0;
static int current_timer = 0;
static int current_total = 0;
static Message status;
static bool has_status = false;

static void copy_printable(char* dst, const char* src) {
    size_t n = 0;

    // The game font only has printable ASCII
    for (; *src != '\0' && n < MAX_TEXT - 1; src++) {
        const unsigned char c = (unsigned char)*src;
        dst[n++] = (c >= 0x20 && c < 0x7F) ? (char)c : '?';
    }

    dst[n] = '\0';
}

/// Cuts `text` with ".." until it fits the strip
static void fit_text(char* text) {
    const int max_width = STRIP_RIGHT - STRIP_MIN_LEFT - 2 * STRIP_PADDING;
    size_t len = SDL_strlen(text);

    if (SSGetDrawSizePro(text) <= max_width) {
        return;
    }

    while (len > 2) {
        len--;
        text[len - 2] = '.';
        text[len - 1] = '.';
        text[len] = '\0';

        if (SSGetDrawSizePro(text) <= max_width) {
            return;
        }
    }
}

void APOverlay_Push(u32 color, const char* text) {
    if (text == NULL || *text == '\0') {
        return;
    }

    if (queue_count == MAX_MESSAGES) {
        // Drop the oldest waiting message
        queue_head = (queue_head + 1) % MAX_MESSAGES;
        queue_count--;
    }

    Message* msg = &queue[(queue_head + queue_count) % MAX_MESSAGES];
    msg->color = color;
    copy_printable(msg->text, text);
    fit_text(msg->text);
    queue_count++;
}

void APOverlay_SetStatus(u32 color, const char* text) {
    if (text == NULL || *text == '\0') {
        has_status = false;
        return;
    }

    status.color = color;
    copy_printable(status.text, text);
    fit_text(status.text);
    has_status = true;
}

void APOverlay_Clear() {
    queue_head = 0;
    queue_count = 0;
    current_timer = 0;
    has_status = false;
}

static void fill(float left, float top, float right, float bottom, float z, u32 color) {
    Quad quad;
    quad.v[0] = (Vec3) { left, top, z };
    quad.v[1] = (Vec3) { right, top, z };
    quad.v[2] = (Vec3) { left, bottom, z };
    quad.v[3] = (Vec3) { right, bottom, z };
    Renderer_DrawSolidQuad(&quad, color);
}

/// `age` is frames since the message appeared (-1 for the status line, which doesn't flash)
static void draw_strip(const Message* msg, int age) {
    const int width = SSGetDrawSizePro(msg->text);
    const int text_x = STRIP_RIGHT - STRIP_PADDING - width;
    const float left = (float)(text_x - STRIP_PADDING);
    const float right = (float)STRIP_RIGHT;
    // In front of every game layer (smaller is nearer; the game's front layer is PrioBase[0]): the background just
    // behind the text, so "Press Start" for player 2 and the like don't cover the strip
    const float z = PrioBase[0] * 0.5f;

    fill(left, STRIP_TOP, right, STRIP_BOTTOM, z, STRIP_BACKGROUND);

    // Border in the message's color; new messages get a thicker border that blinks white
    const bool flashing = age >= 0 && age < FLASH_FRAMES;
    const float t = flashing ? 2.0f : 1.0f;
    const u32 border = (flashing && (age / FLASH_BLINK_FRAMES) % 2 == 0) ? WHITE : (msg->color | 0xFF000000);
    fill(left, STRIP_TOP, right, STRIP_TOP + t, z, border);
    fill(left, STRIP_BOTTOM - t, right, STRIP_BOTTOM, z, border);
    fill(left, STRIP_TOP, left + t, STRIP_BOTTOM, z, border);
    fill(right - t, STRIP_TOP, right, STRIP_BOTTOM, z, border);

    // SSPutStrPro always draws at PrioBase[2]: move that layer in front of the background for this call
    const float text_layer = PrioBase[2];
    PrioBase[2] = PrioBase[0] * 0.25f;
    SSPutStrPro(0, (u16)text_x, STRIP_TEXT_Y, FONT_PALETTE, msg->color, msg->text);
    PrioBase[2] = text_layer;
}

void APOverlay_Render() {
    if (queue_count > 0) {
        if (current_timer <= 0) {
            current_timer = queue_count > BUSY_THRESHOLD ? BUSY_MESSAGE_FRAMES : MESSAGE_FRAMES;
            current_total = current_timer;
        }

        draw_strip(&queue[queue_head], current_total - current_timer);

        if (--current_timer <= 0) {
            queue_head = (queue_head + 1) % MAX_MESSAGES;
            queue_count--;
        }

        return;
    }

    if (has_status) {
        draw_strip(&status, -1);
    }
}
