#include "port/archipelago/archipelago.h"
#include "constants.h"
#include "main.h"
#include "port/archipelago/ap_ids.h"
#include "port/archipelago/ap_moves.h"
#include "port/archipelago/ap_overlay.h"
#include "port/paths.h"
#include "sf33rd/Source/Game/engine/cmd_data.h"
#include "sf33rd/Source/Game/engine/plcnt.h"
#include "sf33rd/Source/Game/engine/workuser.h"
#include "sf33rd/Source/Game/sound/se.h"
#include "sf33rd/Source/Game/system/sysdir.h"
#include "sf33rd/Source/Game/system/work_sys.h"
#include "sf33rd/Source/Game/ui/count.h"

#include "sf33rd/AcrSDK/common/pad.h"

#include <SDL3/SDL.h>
#include <stdarg.h>

#define POLL_INTERVAL_FRAMES 30
#define DEFAULT_SOUND_ITEM 151
#define DEFAULT_SOUND_ALERT 0xB6 // "Here comes a new challenger!"
#define MAX_ITEMS 4096

// Game input bits of the six attack buttons, in item order LP, MP, HP, LK, MK, HK
static const u16 button_bits[AP_BUTTON_COUNT] = { 0x10, 0x20, 0x40, 0x100, 0x200, 0x400 };
// All attack-related input bits, including the 3-punch/3-kick bits, which are stripped unless all three are unlocked
#define ALL_ATTACK_BITS 0x0FF0
#define PUNCH_MACRO_BIT 0x80
#define KICK_MACRO_BIT 0x800

typedef struct {
    u32 ng;
    u32 ng2;
} MechanicFlags;

// Item order matches AP_ITEM_MECHANIC_FIRST + index and the apworld's mechanic list
static const MechanicFlags mechanic_flags[AP_MECHANIC_COUNT] = {
    { 0, DIP2_THROW_DISABLED },                                                      // Grab
    { DIP_FORWARD_DASH_DISABLED, 0 },                                                // Forward Dash
    { DIP_BACK_DASH_DISABLED, 0 },                                                   // Back Dash
    { DIP_JUMP_DISABLED, 0 },                                                        // Jump
    { DIP_HIGH_JUMP_DISABLED, 0 },                                                   // High Jump
    { DIP_HIGH_PARRY_DISABLED, 0 },                                                  // High Parry
    { DIP_LOW_PARRY_DISABLED, 0 },                                                   // Low Parry
    { DIP_AIR_PARRY_DISABLED | DIP_ANTI_AIR_PARRY_DISABLED, 0 },                     // Air Parry
    { DIP_RED_PARRY_DISABLED, 0 },                                                   // Red Parry
    { 0, DIP2_THROW_BREAK_DISABLED },                                                // Grab Break
    { 0, DIP2_QUICK_STAND_DISABLED },                                                // Quick Stand
    { DIP_TAUNT_DISABLED, 0 },                                                       // Taunt
    { 0, DIP2_TARGET_COMBO_DISABLED },                                               // Target Combos
    { 0, 0 }, // Super Art Cancels: retired, cancels are never locked (the item ID stays reserved)
    { 0, DIP2_UNIVERSAL_OVERHEAD_DISABLED },                                         // Universal Overhead
};

#define PARRY_FLAGS                                                                                                        (DIP_HIGH_PARRY_DISABLED | DIP_LOW_PARRY_DISABLED | DIP_AIR_PARRY_DISABLED | DIP_ANTI_AIR_PARRY_DISABLED |            DIP_RED_PARRY_DISABLED)

static const int combo_tiers[AP_COMBO_TIERS] = { 3, 5, 8 };
static const int parry_tiers[AP_PARRY_TIERS] = { 10, 25, 50 };

typedef struct {
    // Which categories the connected slot randomizes. A category that isn't randomized is always unlocked.
    bool lock_buttons;
    bool lock_specials;
    bool lock_supers;
    bool lock_ex;
    bool lock_mechanics;
    bool lock_characters;
    bool death_link;
    int seed_protocol; // protocol of the apworld that generated the seed (0 if unknown)
    bool trap_on_setback; // traps wait for a setback (round lost, stunned, hit by a Super Art)
    // Game sound effect numbers (SsRequest codes) for notifications; 0 is silent
    int sound_item;
    int sound_alert;
    // Grade index thresholds (0..31), see grade_t_table
    int grade_fight;
    int grade_final[AP_FINAL_GRADE_TIERS];
} SessionSettings;

typedef struct {
    u16 buttons;                   // game input bits
    bool mechanics[AP_MECHANIC_COUNT];
    bool characters[CHAR_COUNT];
    u16 specials[CHAR_COUNT];      // bit per special-move ordinal
    u8 supers[CHAR_COUNT];         // bit per Super Art
    bool ex[CHAR_COUNT];
    u16 shared_specials;           // bit per shared special slot
    int progressive_specials;      // copies of Progressive Special Move
    int progressive_supers_shared; // copies of Progressive Super Art
    u8 progressive_supers[CHAR_COUNT]; // copies of <Character> Progressive Super Art
    u8 shared_supers;              // bit per Super Art, every character
    bool shared_ex;
} Unlocks;

static bool active = false;
static SessionSettings settings;
static Unlocks unlocks;
static int poll_timer = 0;
static char* dir_path = NULL;
static SDL_Time session_mtime = 0;
static SDL_Time items_mtime = 0;
static Uint64 items_size = 0;
static bool sent_locations[CHAR_COUNT][AP_LOCATIONS_PER_CHARACTER];
static bool sent_shared_locations[AP_SHARED_LOCATION_COUNT];
static int parry_count = 0; // since the game was started

// ---- Inbox (client -> game) ----

#define MAX_DONE_IDS 8192
#define MAX_ID_LEN 48
#define MAX_ARG_LEN 80
#define MAX_PENDING_TRAPS 32
#define MAX_PENDING_RAGE 8

typedef enum {
    TRAP_HIT,
    TRAP_STUN,
    TRAP_METER,
    TRAP_JAM,
    TRAP_REVERSE,
    TRAP_RAGE,
    TRAP_TAUNT,
    TRAP_COUNT,
} TrapKind;

static const char* const trap_keys[TRAP_COUNT] = { "hit", "stun", "meter", "jam", "reverse", "rage", "taunt" };
static const char* const trap_names[TRAP_COUNT] = {
    "Hit Trap", "Stun Trap", "Meter Drain", "Button Jam", "Reversed Controls", "CPU Rage", "Taunt Trap",
};

typedef struct {
    char id[MAX_ID_LEN];
    TrapKind kind;
    char sender[MAX_ARG_LEN];
} PendingTrap;

static char (*done_ids)[MAX_ID_LEN] = NULL;
static int done_count = 0;
static SDL_Time inbox_mtime = 0;
static Uint64 inbox_size = 0;

static PendingTrap pending_traps[MAX_PENDING_TRAPS];
static int pending_trap_count = 0;
static PendingTrap pending_rage[MAX_PENDING_RAGE]; // CPU Rage waits for the next match
static int pending_rage_count = 0;

static bool death_pending = false;
static char death_id[MAX_ID_LEN];
static char death_source[MAX_ARG_LEN];

// ---- Fight state ----

static u32 frame_counter = 0;
static u32 last_fight_frame = 0;
static bool fight_active = false; // a round is being played (stays set while paused)
static bool match_over = true;    // no match in progress: the next round start begins a new match
static int round_frames = 0;      // frames since the current round started

// Traps
#define TRAP_WARNING_FRAMES 60
#define TRAP_GAP_FRAMES 120
#define JAM_FRAMES (20 * 60)
#define JAM_FRAMES_ONLY_BUTTON (8 * 60)
#define REVERSE_FRAMES (15 * 60)
#define TAUNT_WAIT_FRAMES (3 * 60)
#define TAUNT_PRESS_FRAMES 4
#define HIT_TRAP_PERCENT 10
#define ROUND_SETTLE_FRAMES 60 // no trap in the first second of a round

static int trap_warning = -1; // index into pending_traps being announced, or -1

// trap_on_setback: each setback lets one waiting trap through. Traps waiting through SETBACK_FALLBACK_MATCHES
// matches without a setback get through anyway, one per match.
#define SETBACK_FALLBACK_MATCHES 3
#define CPU_SUPER_WINDOW_FRAMES 180
static int setback_credits = 0;
static int matches_without_setback = 0;
static const char* setback_reason = "";
static int cpu_super_window = 0;
static bool super_hit_pending = false; // a Super Art hit the player this frame, unless it turns out blocked
static bool was_stunned = false;
static int trap_warning_timer = 0;
static int trap_gap_timer = 0;
static u16 jam_bit = 0;
static int jam_timer = 0;
static int reverse_timer = 0;
static int taunt_wait = 0;
static int taunt_press = 0;
static bool rage_active = false;
static u8 saved_difficulty = 0;

// DeathLink
static bool death_shield = false;
static bool round_lost_to_deathlink = false; // the current round was ended by a received death
static bool last_round_by_deathlink = false;

// Gift boosts
static int heal_pool = 0;     // life points restored as soon as they're missing
static int heal_queued = 0;   // waiting for the next fight
static int damage_pct = 0;    // bonus damage dealt this match
static int damage_queued = 0;
static int armor_pct = 0;     // damage taken reduced this match
static int armor_queued = 0;
static int meter_queued = 0;  // in percent of a gauge, added at the start of the next match

// Arcade run
static int run_losses = 0;
static int last_select_frame = -1000;

#define MAX_DAMAGE_PCT 100
#define MAX_ARMOR_PCT 60

// Round_Result bits (see Setup_Win_Mark and Update_BI_Term in manage.c)
#define ROUND_TIME_OVER 0x0001
#define ROUND_SUPER_ART_FINISH 0x0980
#define ROUND_CHIP_FINISH 0x0200
#define ROUND_JUDGEMENT 0x8000

static char* make_path(const char* file) {
    char* path = NULL;
    SDL_asprintf(&path, "%s%s", dir_path, file);
    return path;
}

static bool get_file_info(const char* file, SDL_PathInfo* info) {
    char* path = make_path(file);
    const bool ok = SDL_GetPathInfo(path, info) && info->type == SDL_PATHTYPE_FILE;
    SDL_free(path);
    return ok;
}

static char* load_text_file(const char* file) {
    char* path = make_path(file);
    size_t size = 0;
    char* data = SDL_LoadFile(path, &size);
    SDL_free(path);
    return data; // SDL_LoadFile null-terminates
}

static bool parse_bool(const char* value) {
    return SDL_atoi(value) != 0;
}

static void reset_unlocks() {
    SDL_zero(unlocks);
}

static void restore_difficulty();
static void end_match_effects();

static void reset_effects() {
    pending_trap_count = 0;
    pending_rage_count = 0;
    death_pending = false;
    trap_warning = -1;
    trap_warning_timer = 0;
    setback_credits = 0;
    matches_without_setback = 0;
    cpu_super_window = 0;
    super_hit_pending = false;
    was_stunned = false;
    trap_gap_timer = 0;
    jam_bit = 0;
    jam_timer = 0;
    reverse_timer = 0;
    taunt_wait = 0;
    taunt_press = 0;
    restore_difficulty();
    death_shield = false;
    round_lost_to_deathlink = false;
    last_round_by_deathlink = false;
    heal_pool = heal_queued = 0;
    damage_pct = damage_queued = 0;
    armor_pct = armor_queued = 0;
    meter_queued = 0;
}

static void reset_session() {
    active = false;
    SDL_zero(settings);
    reset_unlocks();
    SDL_zero(sent_locations);
    SDL_zero(sent_shared_locations);
    session_mtime = 0;
    items_mtime = 0;
    items_size = 0;
    inbox_mtime = 0;
    inbox_size = 0;
}

static char session_seed[96] = "";

/// Forgets everything tied to one seed: handled inbox events, pending traps, boosts and the DeathLink shield
static void reset_seed_state() {
    done_count = 0;
    session_seed[0] = 0;
    reset_effects();
    APOverlay_Clear();
}

static void load_done_ids();

static void load_session() {
    char* text = load_text_file("session.txt");

    if (text == NULL) {
        reset_session();
        reset_seed_state();
        return;
    }

    reset_session();
    active = true;
    int protocol = 0;
    char seed[96] = "";
    // Defaults if the seed doesn't say; tuned once grade letters are confirmed in game
    settings.grade_fight = 12;
    settings.sound_item = DEFAULT_SOUND_ITEM;
    settings.sound_alert = DEFAULT_SOUND_ALERT;
    settings.grade_final[0] = 9;
    settings.grade_final[1] = 12;
    settings.grade_final[2] = 15;

    char* save = NULL;
    for (char* line = SDL_strtok_r(text, "\r\n", &save); line != NULL; line = SDL_strtok_r(NULL, "\r\n", &save)) {
        char* eq = SDL_strchr(line, '=');

        if (eq == NULL) {
            continue;
        }

        *eq = '\0';
        const char* key = line;
        const char* value = eq + 1;

        if (SDL_strcmp(key, "protocol") == 0) {
            protocol = SDL_atoi(value);
        } else if (SDL_strcmp(key, "seed") == 0 || SDL_strcmp(key, "slot") == 0) {
            SDL_strlcat(seed, value, sizeof(seed));
            SDL_strlcat(seed, ":", sizeof(seed));
        } else if (SDL_strcmp(key, "lock_buttons") == 0) {
            settings.lock_buttons = parse_bool(value);
        } else if (SDL_strcmp(key, "lock_specials") == 0) {
            settings.lock_specials = parse_bool(value);
        } else if (SDL_strcmp(key, "lock_supers") == 0) {
            settings.lock_supers = parse_bool(value);
        } else if (SDL_strcmp(key, "lock_ex") == 0) {
            settings.lock_ex = parse_bool(value);
        } else if (SDL_strcmp(key, "lock_mechanics") == 0) {
            settings.lock_mechanics = parse_bool(value);
        } else if (SDL_strcmp(key, "lock_characters") == 0) {
            settings.lock_characters = parse_bool(value);
        } else if (SDL_strcmp(key, "death_link") == 0) {
            settings.death_link = parse_bool(value);
        } else if (SDL_strcmp(key, "trap_on_setback") == 0) {
            settings.trap_on_setback = parse_bool(value);
        } else if (SDL_strcmp(key, "seed_protocol") == 0) {
            settings.seed_protocol = SDL_atoi(value);
        } else if (SDL_strcmp(key, "sound_item") == 0) {
            settings.sound_item = SDL_atoi(value);
        } else if (SDL_strcmp(key, "sound_alert") == 0) {
            settings.sound_alert = SDL_atoi(value);
        } else if (SDL_strcmp(key, "grade_fight") == 0) {
            settings.grade_fight = SDL_atoi(value);
        } else if (SDL_strncmp(key, "grade_final_", 12) == 0) {
            const int tier = SDL_atoi(key + 12) - 1;

            if (tier >= 0 && tier < AP_FINAL_GRADE_TIERS) {
                settings.grade_final[tier] = SDL_atoi(value);
            }
        }
    }

    SDL_free(text);

    if (protocol != AP_PROTOCOL_VERSION) {
        SDL_Log("[AP] Warning: client protocol %d, game protocol %d. Update the game or the apworld.",
                protocol,
                AP_PROTOCOL_VERSION);
    }

    if (SDL_strcmp(seed, session_seed) != 0) {
        reset_seed_state();
        SDL_strlcpy(session_seed, seed, sizeof(session_seed));
    }

    load_done_ids();
    SDL_Log("[AP] Session active");
}

static void apply_item(int offset) {
    if (offset >= AP_ITEM_BUTTON_FIRST && offset < AP_ITEM_BUTTON_FIRST + AP_BUTTON_COUNT) {
        unlocks.buttons |= button_bits[offset - AP_ITEM_BUTTON_FIRST];
    } else if (offset >= AP_ITEM_MECHANIC_FIRST && offset < AP_ITEM_MECHANIC_FIRST + AP_MECHANIC_COUNT) {
        unlocks.mechanics[offset - AP_ITEM_MECHANIC_FIRST] = true;
    } else if (offset >= AP_ITEM_CHARACTER_FIRST && offset < AP_ITEM_CHARACTER_FIRST + CHAR_COUNT) {
        unlocks.characters[offset - AP_ITEM_CHARACTER_FIRST] = true;
    } else if (offset >= AP_ITEM_SPECIAL_FIRST &&
               offset < AP_ITEM_SPECIAL_FIRST + CHAR_COUNT * AP_SPECIALS_PER_CHARACTER) {
        const int rel = offset - AP_ITEM_SPECIAL_FIRST;
        unlocks.specials[rel / AP_SPECIALS_PER_CHARACTER] |= 1 << (rel % AP_SPECIALS_PER_CHARACTER);
    } else if (offset >= AP_ITEM_SUPER_ART_FIRST &&
               offset < AP_ITEM_SUPER_ART_FIRST + CHAR_COUNT * AP_SUPER_ARTS_PER_CHARACTER) {
        const int rel = offset - AP_ITEM_SUPER_ART_FIRST;

        if (rel % AP_SUPER_ARTS_PER_CHARACTER == AP_PROGRESSIVE_SUPER_ART_SLOT) {
            unlocks.progressive_supers[rel / AP_SUPER_ARTS_PER_CHARACTER]++;
        } else {
            unlocks.supers[rel / AP_SUPER_ARTS_PER_CHARACTER] |= 1 << (rel % AP_SUPER_ARTS_PER_CHARACTER);
        }
    } else if (offset >= AP_ITEM_EX_FIRST && offset < AP_ITEM_EX_FIRST + CHAR_COUNT) {
        unlocks.ex[offset - AP_ITEM_EX_FIRST] = true;
    } else if (offset >= AP_ITEM_SHARED_SPECIAL_FIRST && offset < AP_ITEM_SHARED_SPECIAL_FIRST + AP_SHARED_SPECIALS) {
        unlocks.shared_specials |= 1 << (offset - AP_ITEM_SHARED_SPECIAL_FIRST);
    } else if (offset >= AP_ITEM_SHARED_SUPER_ART_FIRST && offset < AP_ITEM_SHARED_SUPER_ART_FIRST + 3) {
        unlocks.shared_supers |= 1 << (offset - AP_ITEM_SHARED_SUPER_ART_FIRST);
    } else if (offset == AP_ITEM_PROGRESSIVE_SUPER_ART) {
        unlocks.progressive_supers_shared++;
    } else if (offset == AP_ITEM_PROGRESSIVE_SPECIAL) {
        unlocks.progressive_specials++;
    } else if (offset == AP_ITEM_SHARED_EX) {
        unlocks.shared_ex = true;
    }
    // Anything else (filler) has no effect in game
}

// Super Arts claimed with Progressive Super Art items, bit per art, per character. Saved in super_arts.txt
// (the client clears it for a new seed).
static u8 bound_supers[CHAR_COUNT];

static int count_bits(unsigned value) {
    int count = 0;

    for (; value != 0; value &= value - 1) {
        count++;
    }

    return count;
}

static void load_bound_supers() {
    SDL_zeroa(bound_supers);
    char* text = load_text_file("super_arts.txt");

    if (text == NULL) {
        return;
    }

    char* save = NULL;

    for (char* line = SDL_strtok_r(text, "\r\n", &save); line != NULL; line = SDL_strtok_r(NULL, "\r\n", &save)) {
        char* rest = NULL;
        const long character = SDL_strtol(line, &rest, 10);

        if (character >= 0 && character < CHAR_COUNT && rest != NULL) {
            bound_supers[character] = (u8)SDL_strtol(rest, NULL, 10);
        }
    }

    SDL_free(text);
}

static void save_bound_supers() {
    char* path = make_path("super_arts.txt");
    SDL_IOStream* io = SDL_IOFromFile(path, "wb");
    SDL_free(path);

    if (io == NULL) {
        return;
    }

    for (int c = 0; c < CHAR_COUNT; c++) {
        if (bound_supers[c] != 0) {
            SDL_IOprintf(io, "%d %d\n", c, bound_supers[c]);
        }
    }

    SDL_CloseIO(io);
}

static void announce_new_specials(const Unlocks* before);
static bool items_loaded_once = false;

static void load_items() {
    char* text = load_text_file("items.txt");
    const Unlocks before = unlocks;
    reset_unlocks();

    if (text == NULL) {
        return;
    }

    int count = 0;
    char* save = NULL;
    for (char* line = SDL_strtok_r(text, "\r\n", &save); line != NULL && count < MAX_ITEMS;
         line = SDL_strtok_r(NULL, "\r\n", &save)) {
        const long id = SDL_strtol(line, NULL, 10);

        if (id > AP_ID_BASE) {
            apply_item((int)(id - AP_ID_BASE));
            count++;
        }
    }

    SDL_free(text);

    load_bound_supers();

    if (settings.seed_protocol > 0 && settings.seed_protocol < 6) {
        unlocks.mechanics[AP_MECHANIC_OVERHEAD] = true;
    }

    SDL_Log("[AP] Loaded %d items", count);

    // Not at startup: only items that arrive while playing
    if (items_loaded_once) {
        announce_new_specials(&before);
    }

    items_loaded_once = true;
}


// ---- Inbox ----

static bool is_done(const char* id) {
    for (int i = 0; i < done_count; i++) {
        if (SDL_strcmp(done_ids[i], id) == 0) {
            return true;
        }
    }

    return false;
}

static void remember_done(const char* id) {
    if (done_ids == NULL) {
        done_ids = SDL_calloc(MAX_DONE_IDS, MAX_ID_LEN);
    }

    if (done_ids == NULL || done_count >= MAX_DONE_IDS || is_done(id)) {
        return;
    }

    SDL_strlcpy(done_ids[done_count++], id, MAX_ID_LEN);
}

static void load_done_ids() {
    done_count = 0;
    char* text = load_text_file("inbox_done.txt");

    if (text == NULL) {
        return;
    }

    char* save = NULL;
    for (char* line = SDL_strtok_r(text, "\r\n", &save); line != NULL; line = SDL_strtok_r(NULL, "\r\n", &save)) {
        remember_done(line);
    }

    SDL_free(text);
}

/// Marks an inbox event handled, here and in inbox_done.txt so the client stops sending it
static void mark_done(const char* id) {
    if (is_done(id)) {
        return;
    }

    remember_done(id);
    char* path = make_path("inbox_done.txt");
    SDL_IOStream* io = SDL_IOFromFile(path, "ab");
    SDL_free(path);

    if (io == NULL) {
        return;
    }

    SDL_IOprintf(io, "%s\n", id);
    SDL_CloseIO(io);
}

static bool is_queued(const char* id) {
    for (int i = 0; i < pending_trap_count; i++) {
        if (SDL_strcmp(pending_traps[i].id, id) == 0) {
            return true;
        }
    }

    for (int i = 0; i < pending_rage_count; i++) {
        if (SDL_strcmp(pending_rage[i].id, id) == 0) {
            return true;
        }
    }

    return death_pending && SDL_strcmp(death_id, id) == 0;
}

static u32 note_color(const char* code) {
    switch (code[0]) {
    case 'p':
        return AP_COLOR_PROGRESSION;
    case 'u':
        return AP_COLOR_USEFUL;
    case 't':
        return AP_COLOR_TRAP;
    case 'd':
        return AP_COLOR_DEATHLINK;
    case 'g':
        return AP_COLOR_GIFT;
    case 'h':
        return AP_COLOR_HINT;
    case 'c':
        return AP_COLOR_CHECK;
    default:
        return AP_COLOR_WHITE;
    }
}

static void notify(u32 color, const char* fmt, ...) SDL_PRINTF_VARARG_FUNC(2);

static void notify(u32 color, const char* fmt, ...) {
    char text[160];
    va_list ap;
    va_start(ap, fmt);
    SDL_vsnprintf(text, sizeof(text), fmt, ap);
    va_end(ap);
    SDL_Log("[AP] %s", text);
    APOverlay_Push(color, text);
}

static void play_sound(int code) {
    if (code > 0 && code < 0x8000) {
        Sound_SE((s16)code);
    }
}

static void queue_trap(const char* id, const char* key, const char* sender) {
    for (int k = 0; k < TRAP_COUNT; k++) {
        if (SDL_strcmp(key, trap_keys[k]) != 0) {
            continue;
        }

        PendingTrap* list = (k == TRAP_RAGE) ? pending_rage : pending_traps;
        int* count = (k == TRAP_RAGE) ? &pending_rage_count : &pending_trap_count;
        const int cap = (k == TRAP_RAGE) ? MAX_PENDING_RAGE : MAX_PENDING_TRAPS;

        if (*count >= cap) {
            return; // stays in the inbox until there's room
        }

        PendingTrap* trap = &list[(*count)++];
        SDL_strlcpy(trap->id, id, sizeof(trap->id));
        trap->kind = (TrapKind)k;
        SDL_strlcpy(trap->sender, sender, sizeof(trap->sender));
        return;
    }

    SDL_Log("[AP] Unknown trap '%s'", key);
    mark_done(id);
}

static void receive_death(const char* id, const char* source) {
    if (!fight_active) {
        // Deaths only count during a round
        notify(AP_COLOR_DEATHLINK, "DeathLink from %s (not in a fight)", source);
        mark_done(id);
        return;
    }

    if (death_pending) {
        mark_done(id); // one at a time is plenty
        return;
    }

    death_pending = true;
    SDL_strlcpy(death_id, id, sizeof(death_id));
    SDL_strlcpy(death_source, source, sizeof(death_source));
}

static void receive_boost(const char* id, const char* kind, int amount, const char* sender) {
    // amount is the gift's quality in percent (100 = average)
    if (amount <= 0) {
        amount = 100;
    }

    if (SDL_strcmp(kind, "heal") == 0) {
        heal_queued += 160 * HIT_TRAP_PERCENT * amount / 10000;
        notify(AP_COLOR_GIFT, "Gift from %s: Heal", sender);
    } else if (SDL_strcmp(kind, "damage") == 0) {
        damage_queued = SDL_min(damage_queued + 25 * amount / 100, MAX_DAMAGE_PCT);
        notify(AP_COLOR_GIFT, "Gift from %s: Damage up", sender);
    } else if (SDL_strcmp(kind, "armor") == 0) {
        armor_queued = SDL_min(armor_queued + 25 * amount / 100, MAX_ARMOR_PCT);
        notify(AP_COLOR_GIFT, "Gift from %s: Armor", sender);
    } else if (SDL_strcmp(kind, "meter") == 0) {
        meter_queued = SDL_min(meter_queued + 50 * amount / 100, 300);
        notify(AP_COLOR_GIFT, "Gift from %s: Meter", sender);
    } else {
        SDL_Log("[AP] Unknown boost '%s'", kind);
    }

    play_sound(settings.sound_item);
    mark_done(id);
}

static void handle_inbox_line(char* line) {
    char* fields[5] = { NULL };
    int n = 0;
    char* save = NULL;

    for (char* f = SDL_strtok_r(line, "\t", &save); f != NULL && n < 5; f = SDL_strtok_r(NULL, "\t", &save)) {
        fields[n++] = f;
    }

    if (n < 2) {
        return;
    }

    const char* id = fields[0];
    const char* kind = fields[1];
    const char* a = n > 2 ? fields[2] : "";
    const char* b = n > 3 ? fields[3] : "";
    const char* c = n > 4 ? fields[4] : "";

    if (SDL_strlen(id) >= MAX_ID_LEN || is_done(id) || is_queued(id)) {
        return;
    }

    if (SDL_strcmp(kind, "note") == 0) {
        notify(note_color(a), "%s", b);

        // Items, gifts, hints and the goal chime; checks you send for others don't
        if (a[0] != 0 && SDL_strchr("pugh", a[0]) != NULL) {
            play_sound(settings.sound_item);
        }

        mark_done(id);
    } else if (SDL_strcmp(kind, "sound") == 0) {
        // Sound test from the client's /sound command
        play_sound(SDL_atoi(a));
        mark_done(id);
    } else if (SDL_strcmp(kind, "trap") == 0) {
        queue_trap(id, a, b);
    } else if (SDL_strcmp(kind, "death") == 0) {
        receive_death(id, a);
    } else if (SDL_strcmp(kind, "boost") == 0) {
        receive_boost(id, a, SDL_atoi(b), c);
    } else {
        mark_done(id);
    }
}

static void poll_inbox() {
    SDL_PathInfo info;

    if (!get_file_info("inbox.txt", &info)) {
        return;
    }

    // Re-read when the file changes, and every poll while something waits for room in a queue
    if (info.modify_time == inbox_mtime && info.size == inbox_size) {
        return;
    }

    char* text = load_text_file("inbox.txt");

    if (text == NULL) {
        return;
    }

    inbox_mtime = info.modify_time;
    inbox_size = info.size;
    char* save = NULL;

    for (char* line = SDL_strtok_r(text, "\r\n", &save); line != NULL; line = SDL_strtok_r(NULL, "\r\n", &save)) {
        handle_inbox_line(line);
    }

    SDL_free(text);
}

// ---- Events (game -> client) ----

static void write_event(const char* fmt, ...) SDL_PRINTF_VARARG_FUNC(1);

static void write_event(const char* fmt, ...) {
    char text[256];
    va_list ap;
    va_start(ap, fmt);
    SDL_vsnprintf(text, sizeof(text), fmt, ap);
    va_end(ap);

    char* path = make_path("events.txt");
    SDL_IOStream* io = SDL_IOFromFile(path, "ab");
    SDL_free(path);

    if (io == NULL) {
        return;
    }

    SDL_IOprintf(io, "%s\n", text);
    SDL_CloseIO(io);
}

static void poll_files() {
    SDL_PathInfo info;

    if (!get_file_info("session.txt", &info)) {
        if (active) {
            SDL_Log("[AP] Session ended");
        }

        reset_session();
        reset_seed_state();
        return;
    }

    if (!active || info.modify_time != session_mtime) {
        load_session();
        session_mtime = info.modify_time;
        items_mtime = 0; // force an items reload
        items_size = 0;
    }

    if (get_file_info("items.txt", &info)) {
        if (info.modify_time != items_mtime || info.size != items_size) {
            load_items();
            items_mtime = info.modify_time;
            items_size = info.size;
        }
    } else if (items_mtime != 0) {
        reset_unlocks();
        items_mtime = 0;
        items_size = 0;
    }

    poll_inbox();
}

void AP_Init() {
    const char* pref = Paths_GetPrefPath();

    if (pref == NULL) {
        SDL_Log("[AP] No pref path, Archipelago disabled");
        return;
    }

    SDL_asprintf(&dir_path, "%sarchipelago/", pref);
    SDL_CreateDirectory(dir_path);
    reset_session();
    poll_files();
}

static void tick_effects();

void AP_Tick() {
    if (dir_path == NULL) {
        return;
    }

    frame_counter++;

    // Pauses (menu, super freezes) keep the fight going; otherwise a round is on while plcnt_move runs
    if (!Game_pause) {
        fight_active = (frame_counter - last_fight_frame) <= 2;
    }

    if (--poll_timer <= 0) {
        poll_timer = POLL_INTERVAL_FRAMES;
        poll_files();
    }

    if (active) {
        tick_effects();
    }
}

bool AP_IsActive() {
    return active;
}

// Restrictions apply to a human player in Arcade mode
static bool applies_to_side(int side) {
    if (!active || side < 0 || side > 1) {
        return false;
    }

    return Mode_Type == MODE_ARCADE && Play_Type == PLAY_TYPE_PLAYER_VS_CPU && plw[side].wu.operator != 0;
}

static bool valid_character(int character) {
    return character >= 0 && character < CHAR_COUNT;
}

static u16 apply_input_traps(u16 sw) {
    if (jam_timer > 0) {
        sw &= ~jam_bit;

        // The 3-button bits would let the jammed button through
        if (jam_bit & 0x70) {
            sw &= ~PUNCH_MACRO_BIT;
        } else {
            sw &= ~KICK_MACRO_BIT;
        }
    }

    if (reverse_timer > 0) {
        const u16 left = sw & SWK_LEFT;
        const u16 right = sw & SWK_RIGHT;
        sw &= ~(SWK_LEFT | SWK_RIGHT);

        if (left) {
            sw |= SWK_RIGHT;
        }

        if (right) {
            sw |= SWK_LEFT;
        }
    }

    if (taunt_press > 0) {
        sw |= 0x40 | 0x400; // Heavy Punch + Heavy Kick: Taunt
    }

    return sw;
}

#define MECHANIC_GRAB 0
#define MECHANIC_GRAB_BREAK 9
#define MECHANIC_TAUNT 11
#define MECHANIC_OVERHEAD 14
#define PAIR_PRESS_WINDOW 3 // frames between the two presses that still count as together

// Moves done with two buttons at once are unlocked separately from the buttons: the pair pressed together (within a
// few frames) passes through while both are held, even if a button is locked. Pressed one at a time they stay locked.
typedef struct {
    u16 a, b;        // the two button bits
    int mechanics[2]; // either mechanic unlocks the pair (-1 for none)
} ButtonPair;

static const ButtonPair button_pairs[] = {
    { 0x10, 0x100, { MECHANIC_GRAB, MECHANIC_GRAB_BREAK } }, // LP + LK: Grab and Grab Break
    { 0x20, 0x200, { MECHANIC_OVERHEAD, -1 } },              // MP + MK: Universal Overhead
    { 0x40, 0x400, { MECHANIC_TAUNT, -1 } },                 // HP + HK: Taunt
};

static bool mechanic_unlocked(int index) {
    return index >= 0 && (!settings.lock_mechanics || unlocks.mechanics[index]);
}

// Extra button bits to let through this frame for pairs pressed together
static bool pair_usable(size_t pair, int side) {
    const ButtonPair* p = &button_pairs[pair];

    if (mechanic_unlocked(p->mechanics[0])) {
        return true;
    }

    // Grab Break alone (Grab locked): only while being grabbed, so LP+LK doesn't come out as a light punch
    if (p->mechanics[1] == MECHANIC_GRAB_BREAK) {
        return mechanic_unlocked(MECHANIC_GRAB_BREAK) && plw[side].tsukamare_f;
    }

    return mechanic_unlocked(p->mechanics[1]);
}

static u16 pair_bypass(int side, u16 sw, u16 allowed) {
    static u16 previous;
    static int age[SDL_arraysize(button_pairs)][2];
    static bool active[SDL_arraysize(button_pairs)];
    u16 extra = 0;

    for (size_t i = 0; i < SDL_arraysize(button_pairs); i++) {
        const ButtonPair* pair = &button_pairs[i];
        const bool a = sw & pair->a;
        const bool b = sw & pair->b;

        age[i][0] = !a ? 1000 : ((previous & pair->a) ? age[i][0] + 1 : 0);
        age[i][1] = !b ? 1000 : ((previous & pair->b) ? age[i][1] + 1 : 0);

        if (!a || !b) {
            active[i] = false;
        } else if (!active[i] && SDL_abs(age[i][0] - age[i][1]) <= PAIR_PRESS_WINDOW &&
                   SDL_max(age[i][0], age[i][1]) <= PAIR_PRESS_WINDOW) {
            active[i] = true;
        }

        const u16 bits = pair->a | pair->b;

        if (active[i] && (allowed & bits) != bits && pair_usable(i, side)) {
            extra |= bits;
        }
    }

    previous = sw;
    return extra;
}

u16 AP_FilterInput(int side, u16 sw) {
    if (!mpp_w.inGame || !applies_to_side(side)) {
        return sw;
    }

    if (!settings.lock_buttons) {
        return apply_input_traps(sw);
    }

    u16 allowed = unlocks.buttons;

    allowed |= pair_bypass(side, sw, allowed);

    if ((allowed & 0x70) == 0x70) {
        allowed |= PUNCH_MACRO_BIT;
    }

    if ((allowed & 0x700) == 0x700) {
        allowed |= KICK_MACRO_BIT;
    }

    return apply_input_traps(sw & (~ALL_ATTACK_BITS | allowed));
}

// The command slots of a character's special moves, in the order the apworld numbers them.
// The ranges match waza_compel_all_init, so they hold whichever command table is in use.
static int special_ordinal(int character, int slot) {
    static const struct {
        s16 first;
        s16 end_index; // index into pl_cmd_num
    } ranges[] = { { 24, 2 }, { 28, 3 }, { 38, 4 }, { 42, 5 }, { 46, 6 } };

    int ordinal = 0;

    for (size_t r = 0; r < SDL_arraysize(ranges); r++) {
        const int end = pl_cmd_num[character][ranges[r].end_index];

        for (int s = ranges[r].first; s < end; s++) {
            if (s == slot) {
                return ordinal;
            }

            ordinal++;
        }
    }

    return -1; // not a special-move slot
}

bool AP_IsCommandSlotAllowed(const PLW* pl, int slot) {
    if (!settings.lock_specials || !applies_to_side(pl->wu.id)) {
        return true;
    }

    const int character = pl->player_number;

    if (!valid_character(character)) {
        return true;
    }

    const int ordinal = special_ordinal(character, slot);

    if (ordinal < 0 || ordinal >= AP_SPECIALS_PER_CHARACTER) {
        return true;
    }

    return ((unlocks.specials[character] >> ordinal) & 1) || ((unlocks.shared_specials >> (ordinal % AP_SHARED_SPECIALS)) & 1) ||
           ordinal < unlocks.progressive_specials;
}

// As in the apworld's item names
static const char* const character_names[CHAR_COUNT] = {
    "Gill", "Alex", "Ryu", "Yun", "Dudley", "Necro", "Hugo", "Ibuki", "Elena", "Oro",
    "Yang", "Ken", "Sean", "Urien", "Akuma", "Chun-Li", "Makoto", "Q", "Twelve", "Remy",
};

// The character the player is on (or last played), to name the move a special item unlocks
static int current_character = -1;

void AP_OnCommandsChecked(const PLW* pl) {
    const int side = pl->wu.id;

    if (side >= 0 && side <= 1 && applies_to_side(side) && valid_character(pl->player_number)) {
        current_character = pl->player_number;
    }
}

static bool special_unlocked_in(const Unlocks* u, int character, int ordinal) {
    return ((u->specials[character] >> ordinal) & 1) || ((u->shared_specials >> (ordinal % AP_SHARED_SPECIALS)) & 1) ||
           ordinal < u->progressive_specials;
}

// When a special move item arrives, name the move it gives: per-character items name their own character, shared and
// progressive ones the character being played (/moves in the client lists everyone's)
static void announce_new_specials(const Unlocks* before) {
    for (int c = 0; c < CHAR_COUNT; c++) {
        const bool own_item = unlocks.specials[c] != before->specials[c];

        if (!own_item && c != current_character) {
            continue;
        }

        for (int ordinal = 0; ordinal < AP_SPECIALS_PER_CHARACTER; ordinal++) {
            const char* input = ap_move_inputs[c][ordinal];

            if (input == NULL) {
                break;
            }

            if (special_unlocked_in(&unlocks, c, ordinal) && !special_unlocked_in(before, c, ordinal)) {
                notify(AP_COLOR_PROGRESSION, "%s special %d: %s", character_names[c], ordinal + 1, input);
            }
        }
    }
}

void AP_AdjustMoveFlags(PLW* wk) {
    const int side = wk->wu.id;

    if (!applies_to_side(side)) {
        return;
    }

    const int character = wk->player_number;

    if (settings.lock_mechanics) {
        // The basketball bonus stage is all about parrying, so parries always work there
        const u32 exempt_ng = (Bonus_Game_Flag == STAGE_3S_BONUS_BALLS) ? PARRY_FLAGS : 0;

        for (int i = 0; i < AP_MECHANIC_COUNT; i++) {
            if (!unlocks.mechanics[i]) {
                wk->spmv_ng_flag |= mechanic_flags[i].ng & ~exempt_ng;
                wk->spmv_ng_flag2 |= mechanic_flags[i].ng2;
            }
        }
    }

    if (!valid_character(character)) {
        return;
    }

    if (settings.lock_ex && !unlocks.ex[character] && !unlocks.shared_ex) {
        wk->spmv_ng_flag2 |= DIP2_EX_MOVE_DISABLED;
    }

    if (settings.lock_supers) {
        const int art = Super_Arts[side];
        const u8 arts = unlocks.supers[character] | unlocks.shared_supers;
        const bool valid_art = art >= 0 && art < 3;
        bool unlocked = valid_art && ((arts >> art) & 1);

        // Progressive Super Arts: the first ones picked are claimed, one per copy
        if (!unlocked && valid_art) {
            const int available = unlocks.progressive_supers_shared + unlocks.progressive_supers[character];

            if ((bound_supers[character] >> art) & 1) {
                unlocked = true;
            } else if (count_bits(bound_supers[character]) < available) {
                static const char* const roman[3] = { "I", "II", "III" };
                bound_supers[character] |= (u8)(1 << art);
                save_bound_supers();
                notify(AP_COLOR_USEFUL, "Super Art %s is yours!", roman[art]);
                SDL_Log("[AP] %s claimed Super Art %s", character_names[character], roman[art]);
                unlocked = true;
            }
        }

        if (!unlocked) {
            wk->spmv_ng_flag |= DIP_GROUND_SUPER_ARTS_DISABLED | DIP_AIR_SUPER_ARTS_DISABLED;
        }
    }
}

bool AP_IsCharacterSelectable(int character) {
    if (!active || !settings.lock_characters || Mode_Type != MODE_ARCADE) {
        return true;
    }

    if (!valid_character(character)) {
        return false;
    }

    // Until a character has arrived (items not loaded yet), lock nothing: the select screen needs at least one
    for (int i = 0; i < CHAR_COUNT; i++) {
        if (unlocks.characters[i]) {
            return unlocks.characters[character];
        }
    }

    return true;
}

static void write_location(long id) {
    char* path = make_path("checks.txt");
    SDL_IOStream* io = SDL_IOFromFile(path, "ab");
    SDL_free(path);

    if (io == NULL) {
        SDL_Log("[AP] Couldn't write checks.txt: %s", SDL_GetError());
        return;
    }

    SDL_IOprintf(io, "%ld\n", id);
    SDL_CloseIO(io);
    SDL_Log("[AP] Location %ld", id);
}

// Per-character check. The client sends it only if the seed has it (per-character mode).
static void send_location(int character, int n) {
    if (!valid_character(character) || n < 0 || n >= AP_LOCATIONS_PER_CHARACTER || sent_locations[character][n]) {
        return;
    }

    sent_locations[character][n] = true;
    write_location(AP_ID_BASE + AP_LOCATION_FIRST + character * AP_LOCATIONS_PER_CHARACTER + n);
}

// Shared check, any character. The client sends it only if the seed has it (free-pick mode).
static void send_shared_location(int n) {
    if (n < 0 || n >= AP_SHARED_LOCATION_COUNT || sent_shared_locations[n]) {
        return;
    }

    sent_shared_locations[n] = true;
    write_location(AP_ID_BASE + AP_SHARED_LOCATION_FIRST + n);
}

static int human_side();

/// Something went wrong for the player: one waiting trap may now hit (with trap_on_setback)
static int rounds_lost_this_match = 0;

static void on_setback(const char* reason) {
    // The client may send a trap to other players for it (send_traps: on_setback)
    write_event("setback\t%s", reason);

    if (!settings.trap_on_setback || pending_trap_count == 0) {
        return;
    }

    matches_without_setback = 0;

    if (setback_credits < pending_trap_count) {
        setback_credits++;
        setback_reason = reason;
        SDL_Log("[AP] Setback (%s): a trap can hit", reason);
    }
}

void AP_OnRoundWon(int side, int stage_index, u16 round_result, bool perfect) {
    // Called for either side: remember whether the round just lost was ended by a received death
    last_round_by_deathlink = round_lost_to_deathlink;
    round_lost_to_deathlink = false;

    const int human = human_side();

    if (human >= 0 && side != human && !last_round_by_deathlink) {
        rounds_lost_this_match++;
        // Being perfected is two setbacks: the round lost, and the perfect
        on_setback("round lost");

        if (perfect) {
            on_setback("perfected");
        }
    }

    // Good play, for send_traps: on_success
    if (human >= 0 && side == human) {
        if (perfect) {
            write_event("success\tperfect round");
        } else if (round_result & 0x980) {
            write_event("success\tSuper Art finish");
        }
    }

    if (!applies_to_side(side)) {
        return;
    }

    if (perfect) {
        write_event("perfect	%d", stage_index);

        if (settings.death_link && !death_shield) {
            death_shield = true;
            notify(AP_COLOR_DEATHLINK, "DeathLink shield ready");
        }
    }

    if (stage_index >= 0 && stage_index < AP_ARCADE_FIGHTS) {
        send_shared_location(AP_SLOC_ROUND_FIRST + stage_index);
    }

    if (perfect) {
        send_location(plw[side].player_number, AP_LOC_PERFECT);
        send_shared_location(AP_SLOC_PERFECT);
    }

    if (round_result & ROUND_SUPER_ART_FINISH) {
        send_shared_location(AP_SLOC_SUPER_ART_FINISH);
    }

    if (round_result & ROUND_CHIP_FINISH) {
        send_shared_location(AP_SLOC_CHIP_FINISH);
    }

    if (round_result & ROUND_JUDGEMENT) {
        send_shared_location(AP_SLOC_JUDGEMENT_WIN);
    } else if (round_result & ROUND_TIME_OVER) {
        send_shared_location(AP_SLOC_TIME_OVER_WIN);
    }
}

void AP_OnBonusStageEnd(int stage, int result, int ex_result) {
    if (!active) {
        return;
    }

    // Logged even outside checks, to confirm what the game reports
    SDL_Log("[AP] Bonus stage %s ended: result=%d ex_result=%d", stage == 0 ? "car" : "balls", result, ex_result);

    if (Mode_Type != MODE_ARCADE || Play_Type != PLAY_TYPE_PLAYER_VS_CPU) {
        return;
    }

    write_event("bonus	%d	%d", stage, result);

    if (stage == 0) {
        if (result >= 1) {
            send_shared_location(AP_SLOC_BONUS_CAR);
        }
    } else {
        if (result >= 5) {
            send_shared_location(AP_SLOC_BONUS_BALLS_5);
        }

        if (result >= 15) {
            send_shared_location(AP_SLOC_BONUS_BALLS_15);
        }

        if (result >= 10) {
            send_shared_location(AP_SLOC_BONUS_BALLS_10);
        }

        if (result >= 20) {
            send_shared_location(AP_SLOC_BONUS_BALLS_20);
        }
    }
}

void AP_OnFightGraded(int side, int fight_index, int grade, int final_grade) {
    if (!applies_to_side(side)) {
        return;
    }

    // Logged to map grade indexes to the letters shown on screen
    SDL_Log("[AP] Fight %d graded: grade=%d final_grade=%d", fight_index + 1, grade, final_grade);
    write_event("graded	%d	%d	%d", fight_index, grade, final_grade);

    if (fight_index < 0 || fight_index >= AP_ARCADE_FIGHTS) {
        return;
    }

    if (grade >= settings.grade_fight) {
        send_shared_location(AP_SLOC_GRADE_FIRST + fight_index);
    }

    if (fight_index == AP_ARCADE_FIGHTS - 1) {
        for (int i = 0; i < AP_FINAL_GRADE_TIERS; i++) {
            if (final_grade >= settings.grade_final[i]) {
                send_shared_location(AP_SLOC_FINAL_GRADE_FIRST + i);
            }
        }
    }
}

void AP_OnCombo(int side, int hits) {
    if (!applies_to_side(side)) {
        return;
    }

    for (int i = 0; i < AP_COMBO_TIERS; i++) {
        if (hits >= combo_tiers[i]) {
            send_shared_location(AP_SLOC_COMBO_FIRST + i);
        }
    }
}

void AP_OnParry(int side) {
    if (!applies_to_side(side)) {
        return;
    }

    parry_count++;

    for (int i = 0; i < AP_PARRY_TIERS; i++) {
        if (parry_count >= parry_tiers[i]) {
            send_shared_location(AP_SLOC_PARRY_FIRST + i);
        }
    }
}

void AP_OnArcadeMatchWon(int side, int character, int stage_index, bool super_art_finish) {
    if (!applies_to_side(side)) {
        return;
    }

    const u32 score = Score[side][0];
    SDL_Log("[AP] Match won: fight %d, score %u", stage_index + 1, score);

    if (rounds_lost_this_match == 0) {
        write_event("success\tflawless fight");
    }

    write_event("match_won	%d	%d	%u", stage_index, character, score);
    end_match_effects();

    if (stage_index == AP_ARCADE_FIGHTS - 1) {
        SDL_Log("[AP] Arcade cleared with character %d: score %u, %d continue(s)", character, score, run_losses);
        write_event("clear	%d	%u	%d", character, score, run_losses);
    }

    if (stage_index >= 0 && stage_index < AP_ARCADE_FIGHTS) {
        send_location(character, AP_LOC_FIGHT_FIRST + stage_index);
        send_shared_location(AP_SLOC_FIGHT_FIRST + stage_index);
    }

    if (super_art_finish) {
        send_location(character, AP_LOC_SUPER_ART_FINISH);
    }
}

// ---- Fight effects: traps, DeathLink, gift boosts ----

static const char* const button_short[AP_BUTTON_COUNT] = { "LP", "MP", "HP", "LK", "MK", "HK" };

static int human_side() {
    for (int side = 0; side < 2; side++) {
        if (applies_to_side(side)) {
            return side;
        }
    }

    return -1;
}

static int max_life(const PLW* pl) {
    return pl->wu.vitality > 0 ? pl->wu.vitality : 160;
}

static void restore_difficulty() {
    if (rage_active) {
        save_w[Present_Mode].Difficulty = saved_difficulty;
        rage_active = false;
    }
}

static void end_match_effects() {
    restore_difficulty();
    damage_pct = 0;
    armor_pct = 0;
    heal_pool = 0;
    jam_timer = 0;
    reverse_timer = 0;
    taunt_wait = taunt_press = 0;
    match_over = true;
}

/// First round of a new match: start the effects that last one fight
static void begin_match(int side) {
    rounds_lost_this_match = 0;

    if (settings.trap_on_setback && pending_trap_count > 0 && setback_credits == 0 &&
        ++matches_without_setback >= SETBACK_FALLBACK_MATCHES) {
        matches_without_setback = 0;
        setback_credits = 1;
        setback_reason = "waited too long";
    }


    PLW* pl = &plw[side];

    if (pending_rage_count > 0 && !rage_active) {
        const PendingTrap* trap = &pending_rage[0];
        saved_difficulty = save_w[Present_Mode].Difficulty;
        save_w[Present_Mode].Difficulty = 7;
        rage_active = true;
        notify(AP_COLOR_TRAP, "TRAP! CPU Rage (%s)", trap->sender);
        play_sound(settings.sound_alert);
        mark_done(trap->id);
        SDL_memmove(&pending_rage[0], &pending_rage[1], sizeof(PendingTrap) * (--pending_rage_count));
    }

    if (damage_queued > 0) {
        damage_pct = damage_queued;
        damage_queued = 0;
        notify(AP_COLOR_GIFT, "Damage +%d%% this fight", damage_pct);
    }

    if (armor_queued > 0) {
        armor_pct = armor_queued;
        armor_queued = 0;
        notify(AP_COLOR_GIFT, "Damage taken -%d%% this fight", armor_pct);
    }

    if (heal_queued > 0) {
        heal_pool += heal_queued;
        heal_queued = 0;
    }

    if (meter_queued > 0 && pl->sa != NULL) {
        SA_WORK* sa = pl->sa;
        int gain = sa->gauge_len * meter_queued / 100;
        meter_queued = 0;

        while (gain > 0 && sa->store < sa->store_max) {
            const int room = sa->gauge_len - sa->gauge.s.h;

            if (gain < room) {
                sa->gauge.s.h += gain;
                gain = 0;
            } else {
                gain -= room;
                sa->store++;
                sa->gauge.s.h = (sa->store < sa->store_max) ? 0 : sa->gauge_len;
            }
        }

        notify(AP_COLOR_GIFT, "Meter boost!");
    }

    if (VS_Index[side] == 0) {
        run_losses = 0; // a new arcade run
    }

    match_over = false;
}

static u16 pick_jam_button() {
    u16 owned[AP_BUTTON_COUNT];
    int count = 0;

    for (int i = 0; i < AP_BUTTON_COUNT; i++) {
        if (!settings.lock_buttons || (unlocks.buttons & button_bits[i])) {
            owned[count++] = (u16)i;
        }
    }

    if (count == 0) {
        return 0;
    }

    return owned[SDL_rand(count)];
}

static void fire_trap(int side, const PendingTrap* trap) {
    PLW* pl = &plw[side];
    char detail[24] = "";

    switch (trap->kind) {
    case TRAP_HIT: {
        const int loss = max_life(pl) * HIT_TRAP_PERCENT / 100;
        pl->wu.vital_new = (s16)SDL_max(1, pl->wu.vital_new - loss);
        break;
    }

    case TRAP_STUN:
        // The game only dizzies on a hit: fill the stun gauge to the brink so the next hit does it
        if (pl->py != NULL && pl->py->flag == 0) {
            pl->py->now.quantity.h = pl->py->genkai - 1;
        }

        break;

    case TRAP_METER:
        if (pl->sa != NULL) {
            pl->sa->gauge.s.h = 0;
            pl->sa->store = 0;
        }

        break;

    case TRAP_JAM: {
        const int button = pick_jam_button();
        int owned = 0;

        for (int i = 0; i < AP_BUTTON_COUNT; i++) {
            owned += (!settings.lock_buttons || (unlocks.buttons & button_bits[i])) ? 1 : 0;
        }

        jam_bit = button_bits[button];
        jam_timer = owned <= 1 ? JAM_FRAMES_ONLY_BUTTON : JAM_FRAMES;
        SDL_snprintf(detail, sizeof(detail), " (%s)", button_short[button]);
        break;
    }

    case TRAP_REVERSE:
        reverse_timer = REVERSE_FRAMES;
        break;

    case TRAP_TAUNT:
        taunt_wait = TAUNT_WAIT_FRAMES;
        break;

    default:
        break;
    }

    notify(AP_COLOR_TRAP, "TRAP! %s%s (%s)", trap_names[trap->kind], detail, trap->sender);
    play_sound(settings.sound_alert);
    write_event("trap\t%s", trap_keys[trap->kind]);
    mark_done(trap->id);
}

static void apply_death(int side) {
    if (death_shield) {
        death_shield = false;
        notify(AP_COLOR_DEATHLINK, "DeathLink blocked! (%s)", death_source);
        play_sound(settings.sound_item);
    } else {
        // Ends the round as a loss: no life left and the clock at zero
        PLW* pl = &plw[side];
        pl->wu.vital_new = 0;
        round_timer = 0;
        Counter_hi = 0;
        round_lost_to_deathlink = true;
        notify(AP_COLOR_DEATHLINK, "DEATHLINK from %s", death_source);
        play_sound(settings.sound_alert);
    }

    mark_done(death_id);
    death_pending = false;
}

void AP_FightFrame() {
    if (!active || Bonus_Game_Flag || !Allow_a_battle_f || pcon_dp_flag) {
        return;
    }

    const int side = human_side();

    if (side < 0) {
        return;
    }

    const bool round_start = (frame_counter - last_fight_frame) > 30;
    last_fight_frame = frame_counter;
    fight_active = true;

    if (round_start) {
        round_frames = 0;
        round_lost_to_deathlink = false;

        if (match_over) {
            begin_match(side);
        }
    }

    round_frames++;
    PLW* pl = &plw[side];

    // Setbacks: getting stunned, and the CPU spending a Super Art (a hit soon after counts, see AP_ScaleDamage)
    const bool stunned = pl->py != NULL && pl->py->flag != 0;

    if (stunned && !was_stunned) {
        on_setback("stunned");
    }

    was_stunned = stunned;

    // One setback per Super Art, not per hit of it
    if (super_hit_pending) {
        super_hit_pending = false;

        if (cpu_super_window == 0) {
            on_setback("hit by a Super Art");
        }

        cpu_super_window = CPU_SUPER_WINDOW_FRAMES;
    }

    if (cpu_super_window > 0) {
        cpu_super_window--;
    }

    if (death_pending) {
        apply_death(side);
        return;
    }

    // Healing fills in life as soon as some is missing
    if (heal_pool > 0 && pl->wu.vital_new > 0 && pl->wu.vital_new < max_life(pl)) {
        const int amount = SDL_min(heal_pool, max_life(pl) - pl->wu.vital_new);
        pl->wu.vital_new += (s16)amount;
        heal_pool -= amount;
    }

    // Taunt trap: wait for the character to be free, then press Taunt (HP + HK)
    if (taunt_wait > 0) {
        if (pl->wu.routine_no[1] == 0) {
            pl->spmv_ng_flag &= ~DIP_TAUNT_DISABLED;
            taunt_press = TAUNT_PRESS_FRAMES;
            taunt_wait = 0;
        } else {
            taunt_wait--;
        }
    }

    // Traps: one at a time, announced a second before they hit
    if (trap_warning >= 0) {
        if (--trap_warning_timer <= 0) {
            PendingTrap trap = pending_traps[trap_warning];
            SDL_memmove(&pending_traps[trap_warning],
                        &pending_traps[trap_warning + 1],
                        sizeof(PendingTrap) * (pending_trap_count - trap_warning - 1));
            pending_trap_count--;
            trap_warning = -1;
            trap_gap_timer = TRAP_GAP_FRAMES;
            fire_trap(side, &trap);
        }
    } else if (pending_trap_count > 0 && trap_gap_timer <= 0 && round_frames > ROUND_SETTLE_FRAMES &&
               (!settings.trap_on_setback || setback_credits > 0)) {
        trap_warning = 0;
        trap_warning_timer = TRAP_WARNING_FRAMES;

        if (settings.trap_on_setback) {
            setback_credits--;
            notify(AP_COLOR_TRAP, "TRAP INCOMING (%s)", setback_reason);
        } else {
            APOverlay_Push(AP_COLOR_TRAP, "TRAP INCOMING...");
        }
    }
}

/// Timers that run every frame (input traps also count down outside rounds, e.g. while the round ends)
static void tick_effects() {
    const int side = human_side();

    if (trap_gap_timer > 0) {
        trap_gap_timer--;
    }

    if (jam_timer > 0) {
        jam_timer--;
    }

    if (reverse_timer > 0) {
        reverse_timer--;
    }

    if (taunt_press > 0 && --taunt_press == 0 && side >= 0 && settings.lock_mechanics) {
        // Put the Taunt lock back if it isn't unlocked
        AP_AdjustMoveFlags(&plw[side]);
    }

    // CPU Rage must never outlive Arcade
    if (rage_active && Mode_Type != MODE_ARCADE) {
        restore_difficulty();
    }

    // Status line: countdowns, or the characters you can pick on the select screen
    char status[96] = "";

    if (jam_timer > 0) {
        for (int i = 0; i < AP_BUTTON_COUNT; i++) {
            if (button_bits[i] == jam_bit) {
                SDL_snprintf(status, sizeof(status), "%s JAMMED %ds", button_short[i], (jam_timer + 59) / 60);
            }
        }
    }

    if (reverse_timer > 0) {
        char part[40];
        SDL_snprintf(part, sizeof(part), "%sREVERSED %ds", status[0] ? "  " : "", (reverse_timer + 59) / 60);
        SDL_strlcat(status, part, sizeof(status));
    }

    if (status[0]) {
        APOverlay_SetStatus(AP_COLOR_TRAP, status);
        return;
    }

    if (settings.lock_characters && (int)frame_counter - last_select_frame < 10) {
        int shown = 0;

        for (int c = 1; c < CHAR_COUNT; c++) {
            shown += unlocks.characters[c] ? 1 : 0;
        }

        // Names keep the line readable; fall back to a count when there are many
        if (shown > 0) {
            if (shown <= 4) {
                status[0] = '\0';

                for (int c = 1; c < CHAR_COUNT; c++) {
                    if (unlocks.characters[c]) {
                        if (status[0]) {
                            SDL_strlcat(status, ", ", sizeof(status));
                        }

                        SDL_strlcat(status, character_names[c], sizeof(status));
                    }
                }
            } else {
                SDL_snprintf(status, sizeof(status), "%d characters unlocked", shown);
            }

            APOverlay_SetStatus(AP_COLOR_WHITE, status);
            return;
        }
    }

    APOverlay_SetStatus(0, NULL);
}

#define ATTACK_KIND_SUPER_ART 0x980 // the bits Update_BI_Term checks for a Super Art finish

void AP_OnHitGuarded(int defender_side) {
    if (active && defender_side == human_side()) {
        super_hit_pending = false;
    }
}

void AP_ScaleDamage(int attacker_side, int defender_side, s16* damage, int attack_kind) {
    if (!active || damage == NULL || *damage <= 0) {
        return;
    }

    const int side = human_side();

    if (side < 0) {
        return;
    }

    // Damage is worked out before the game decides whether the hit was blocked or parried: only remember it here,
    // AP_OnHitGuarded cancels it, and the next frame counts what's left
    if (defender_side == side && attacker_side != side && (attack_kind & ATTACK_KIND_SUPER_ART)) {
        super_hit_pending = true;
    }

    if (attacker_side == side && damage_pct > 0) {
        *damage = (s16)(*damage * (100 + damage_pct) / 100);
    } else if (defender_side == side && armor_pct > 0) {
        *damage = (s16)SDL_max(1, *damage * (100 - armor_pct) / 100);
    }
}

void AP_OnSelectScreen() {
    last_select_frame = (int)frame_counter;
}

void AP_OnArcadeMatchLost(int side, int stage_index) {
    if (!applies_to_side(side)) {
        return;
    }

    run_losses++;
    const u32 score = Score[side][0];
    SDL_Log("[AP] Match lost: fight %d, score %u%s", stage_index + 1, score, last_round_by_deathlink ? " (DeathLink)" : "");
    write_event("match_lost\t%d\t%d\t%u\t%d", stage_index, plw[side].player_number, score, last_round_by_deathlink ? 1 : 0);
    end_match_effects();
}

void AP_RenderOverlay() {
    if (!active) {
        return;
    }

    APOverlay_Render();
}
