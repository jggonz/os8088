/* xt_stub.c - the Gate B slice's TEMPORARY interaction (runtime lane): just
 * enough keys and clicks to drive input -> command -> dirty rect -> render,
 * load -> pack -> draw, and save/load, before the UI lane's screens land.
 * The UI lane DELETES this file when xt_ui*.c defines these seams.
 *
 *   1 bauble  2 gift  3 cat  4 wreath  5 lights  6 tinsel  0 / Esc no tool
 *   click: place / select
 *   drag: move   Del: remove   C: next colour   Ctrl+Z / Ctrl+Y: undo / redo
 *   S: snow   H: fire   L: lights   R: Kyiv <-> London   F2 / F3: save / load
 *   M: music on/off
 *
 * Every drawing is in xt_ui_strip, from state, into the band; every change
 * says what it dirtied. Nothing here reads a disk except the commands that
 * are explicitly loads and saves. */

static int xt_tool;                     /* def id, 0 = none */
static const char *xt_msg = "Loading...";
static const char *xt_msg2 = "";
static int xt_drag = -1, xt_drag_x, xt_drag_y, xt_moved;
static struct os88_mouse xt_ms;
static int xt_ms_x = -1, xt_ms_y = -1;
static int xt_slx, xt_sly;              /* a click's logical point */
static int xt_music_on;

static const char *xt_file_items[] = {"Quit  Ctrl+Q"};
static const char *xt_deco_items[] = {"\001Choose a room...", "\001Choose a tree..."};
static const char *xt_music_items[] = {"Play", "Stop"};
static const char *xt_help_items[] = {"About Tree Decorator"}; /* the full name ran off a VGA screen */
struct os88_menuset xt_ui_menus = {"Tree Decorator", 0, 4,
    {{"File", xt_file_items, 1}, {"Decorate", xt_deco_items, 2},
     {"Music", xt_music_items, 2}, {"Help", xt_help_items, 1}}};

static void xt_say(const char *a, const char *b);
void xt_ui_cmd(int item, int menu, void *win)
{
    if (menu == 0) xt_pf_quit();
    else if (menu == 2) {
        xt_music_on = item == 0; xt_music(xt_music_on);
        xt_say(xt_music_on ? "Music on." : "Music off.", xt_route_text());
    }
    else if (menu == 3) os88_about(win);
}

int xt_ui_may_close(void) { return 1; }
int xt_ui_room_shown(void) { return 1; }

static void xt_say(const char *a, const char *b)
{
    xt_msg = a; xt_msg2 = b;
    xt_invalidate_region(XT_LR_STAT);
    xt_invalidate_region(XT_LR_ACT);
}

static const char *xt_reason(int r)
{
    switch (r) {
    case XT_R_OK: return "Done.";
    case XT_R_NOOP: return "Nothing to do.";
    case XT_R_FULL: return "128 decorations is the limit.";
    case XT_R_UNIQUE: return "Only one of those.";
    case XT_R_NOWALL: return "That needs a wall.";
    case XT_R_NOSHELF: return "That needs the mantel or a sill.";
    case XT_R_NOFLOOR: return "That needs the floor.";
    case XT_R_NOTREE: return "Hang it on the branches.";
    case XT_R_STAND: return "Not on the stand.";
    case XT_R_NOHEAT: return "This room has no fireplace.";
    case XT_R_NOTHING: return "Nothing to undo or redo.";
    case XT_R_NOMEDIA: return "Insert the disk with the room or tree.";
    case XT_R_EDGE: return "Outside the room.";
    }
    return "That does not fit there.";
}

void xt_busy_hook(int on)
{
    if (on) xt_say("Loading...", "");
}

void xt_load_failed(int code)
{
    const char *t;
    t = code == XP_E_MISSING ? "Insert the content disk"
      : code == XP_E_BUILD ? "Wrong content disk"
      : code == XP_E_DAMAGED ? "Content pack damaged"
      : code == XP_E_NODISK ? "No disk in the drive"
      : "Not enough memory";
    if (code == XP_E_MISSING) os88_toast("Insert the content disk", 0);
    else if (code == XP_E_BUILD) os88_toast("Wrong content disk", 0);
    else if (code == XP_E_DAMAGED) os88_toast("Content pack damaged", 0);
    else if (code == XP_E_NODISK) os88_toast("No disk in the drive", 0);
    else os88_toast("Not enough memory", 0);
    xt_say(t, xp_pack_file(xp_err_pack));
}

/* the first wake: the bank, then Kyiv with the Classic Fir */
void xt_slice_start(void)
{
    int r;
    if (xt_bank_open() != 0) { xt_say("The decorations did not load.", ""); return; }
    r = xt_scene_start(1, 1, 0);
    if (r) { xt_load_failed(xp_err); return; }
    xt_fx_reset();
    xt_say("Kyiv with the Classic Fir. 1-4 pick, click to place.", "");
    xt_invalidate_all();
    xt_perf_reset();
}

static void xt_after_scene(int r)
{
    if (r == XT_R_NOMEDIA) { xt_load_failed(xp_err); return; }
    xt_say(xt_reason(r), "");
}

static void xt_room_toggle(void)
{
    int r, id;
    id = xt_room == 1 ? 4 : 1;
    r = xt_stage_room((XTWord)id);
    if (!r) r = xt_cmd_set_room(XT_ROOM_KEEP, 0);
    else xt_stage_cancel();
    if (r == XT_R_NOMEDIA || r == XT_R_BADMETA) { xt_load_failed(xp_err); return; }
    xt_select(-1);
    xt_fx_reset();
    xt_say(id == 1 ? "Kyiv." : "London: H lights the fire.", "");
}

/* T: the Classic Fir <-> the Slim Fir (both in XMSTART and XMBASE) */
static void xt_tree_toggle(void)
{
    int r, id;
    id = xt_tree == 1 ? 5 : 1;
    r = xt_stage_tree((XTWord)id);
    if (!r) r = xt_cmd_set_tree(0);
    else xt_stage_cancel();
    if (r == XT_R_NOMEDIA || r == XT_R_BADMETA) { xt_load_failed(xp_err); return; }
    xt_select(-1);
    xt_fx_reset();
    xt_say(id == 1 ? "Classic Fir." : "Slim Fir.", "");
}

int xt_ui_key(int ascii, int scan)
{
    int r, fx;
    if (ascii >= '1' && ascii <= '4') {
        xt_tool = ascii == '1' ? 1 : ascii == '2' ? 20 : ascii == '3' ? 24 : 25;
        xt_select(-1);
        xt_ms_x = -1;
        xt_say(ascii == '1' ? "Bauble: click the tree." : ascii == '2' ? "Gift: click the floor."
            : ascii == '3' ? "Cat: click the floor." : "Wreath: click a wall.", "");
        return 1;
    }
    if (ascii == '5' || ascii == '6') {           /* path-stamped: lights, tinsel */
        xt_tool = ascii == '5' ? XT_DEC_LIGHTS : XT_DEC_TINSEL;
        xt_select(-1);
        xt_ms_x = -1;
        xt_say(ascii == '5' ? "Lights: click the tree." : "Tinsel: click the tree.", "");
        return 1;
    }
    if (ascii == 27 && xt_full) return 0;          /* Esc leaves full screen */
    if (ascii == '0' || ascii == 27) { xt_tool = 0; xt_preview_off(); xt_select(-1); xt_say("", ""); return 1; }
    fx = xt_fx;
    if (ascii == 's' || ascii == 'S') { xt_after_scene(xt_cmd_effects((XTByte)(fx ^ XT_FX_SNOW))); xt_fx_reset(); return 1; }
    if (ascii == 'h' || ascii == 'H') { xt_after_scene(xt_cmd_effects((XTByte)(fx ^ XT_FX_FIRE))); return 1; }
    if (ascii == 'l' || ascii == 'L') {
        r = (XT_FX_LIGHTS(fx) + 1) % 3;
        xt_after_scene(xt_cmd_effects((XTByte)((fx & ~XT_FX_LIGHTS_MASK) | (r << XT_FX_LIGHTS_SHIFT))));
        return 1;
    }
    if (ascii == 'r' || ascii == 'R') { xt_room_toggle(); return 1; }
    if (ascii == 't' || ascii == 'T') { xt_tree_toggle(); return 1; }
    if (ascii == 'p' || ascii == 'P') { xt_invalidate_all(); return 1; }   /* a full repaint (measurement) */
    if (ascii == 26) { xt_select(-1); xt_after_scene(xt_undo()); xt_fx_reset(); return 1; }
    if (ascii == 25) { xt_select(-1); xt_after_scene(xt_redo()); xt_fx_reset(); return 1; }
    if ((ascii == 'c' || ascii == 'C') && xt_sel >= 0) { xt_after_scene(xt_cmd_cycle((XTWord)xt_sel)); return 1; }
    if (!ascii && scan == 0x53 && xt_sel >= 0) {
        r = xt_sel; xt_select(-1); xa_sfx(XA_SFX_REMOVE); xt_after_scene(xt_cmd_remove((XTWord)r)); return 1;
    }
    if (ascii == 'm' || ascii == 'M') {
        xt_music_on = !xa_music(); xt_music(xt_music_on);
        xt_say(xt_music_on ? "Music on." : "Music off.", xt_route_text());
        return 1;
    }
    if (!ascii && scan == 0x3C) {
        r = xt_files_save_slot(0);
        if (r == XT_F_OK) xa_sfx(XA_SFX_SAVED);
        xt_say(r == XT_F_OK ? "Saved to slot 1." : "Save failed.", "");
        return 1;
    }
    if (!ascii && scan == 0x3D) {
        xt_select(-1);
        r = xt_files_load_slot(0);
        if (r == XT_F_SCENE) xt_load_failed(xp_err);
        else xt_say(r == XT_F_OK ? "Loaded slot 1." : r == XT_F_EMPTY ? "Slot 1 is empty." : "Load failed.", "");
        xt_fx_reset();
        return 1;
    }
    return 0;
}

int xt_ui_click(int x, int y)
{
    int r;
    if (!xt_to_logical(x, y, &xt_slx, &xt_sly)) return 0;
    if (xt_tool) {
        r = xt_cmd_place((XTWord)xt_tool, xt_slx, xt_sly, 0);
        xt_preview_off();
        xa_sfx(r ? XA_SFX_INVALID : XA_SFX_PLACE);
        if (!r) xt_select(xt_last_slot);
        xt_after_scene(r);
        return 0;
    }
    r = xt_hit(xt_slx, xt_sly);
    xt_select(r);
    xt_drag = r; xt_drag_x = xt_slx; xt_drag_y = xt_sly; xt_moved = 0;
    xt_say(r >= 0 ? "Selected: drag, C colour, Del remove." : "", "");
    return 0;
}

void xt_ui_mouseup(int x, int y)
{
    int r, s, px, py;
    s = xt_drag;
    xt_drag = -1;
    if (s < 0 || !xt_to_logical(x, y, &xt_slx, &xt_sly)) return;
    if (xt_slx == xt_drag_x && xt_sly == xt_drag_y) return;
    px = (int)xt_item[s].x; py = (int)xt_item[s].y;
    if ((xt_item[s].attach & 15) >= XT_S_TREE) { px += xt_tree_x(); py += xt_tree_y(); }
    xt_select(-1);
    r = xt_cmd_move((XTWord)s, px + xt_slx - xt_drag_x, py + xt_sly - xt_drag_y);
    xt_select(s);
    xt_after_scene(r);
}

/* the pulse: the hover preview follows the pointer (polled: no C drag or
 * move callback exists); the timer only queues, the wake draws */
void xt_tick(void)
{
    int ok;
    if (!xt_tool || !xt_win) return;
    os88_mouse(&xt_ms);
    if (xt_ms.x == xt_ms_x && xt_ms.y == xt_ms_y) return;
    xt_ms_x = xt_ms.x; xt_ms_y = xt_ms.y;
    xt_perf_input();
    if (!xt_to_logical(xt_ms.x, xt_ms.y, &xt_slx, &xt_sly)) { xt_preview_off(); xt_kick(); return; }
    ok = xt_place_test((XTWord)xt_tool, xt_slx, xt_sly);
    xt_preview(xt_tool, 0, xt_pt_rx, xt_pt_ry, ok);
    xt_kick();
}

void xt_wake(void) { }
void xt_alertdone(int button) { (void)button; }

/* the chrome: a toolbox panel of keys, the action bar, the status line */
static const char *const xt_keys[] = {
    "1 Bauble   2 Gift", "3 Cat     4 Wreath", "5 Lights  6 Tinsel", "Click: place / select", "Drag: move  Del: remove",
    "C: colour", "Ctrl+Z / Ctrl+Y: undo, redo", "S snow  H fire  L lights", "R: Kyiv / London  T: tree",
    "F2 save   F3 load", "M: music   F: full screen", 0};

static int xt_meets(int which, int x, int y, int w, int h)
{
    return xt_lr[which][2] > 0 && x < xt_lr[which][0] + xt_lr[which][2] && x + w > xt_lr[which][0]
        && y < xt_lr[which][1] + xt_lr[which][3] && y + h > xt_lr[which][1];
}

void xt_ui_strip(int x, int y, int w, int h)
{
    int tx, ty, i, ink;
    if (xt_meets(XT_LR_TOOL, x, y, w, h)) {
        tx = xt_lr[XT_LR_TOOL][0] + 4; ty = xt_lr[XT_LR_TOOL][1] + 4;
        ty = gk_panel(tx, ty, xt_lr[XT_LR_TOOL][2] - 8, xt_lr[XT_LR_TOOL][3] - 8, 18,
            "Decorate", XT_F_TEXT13, GK_SHADOW);
        ink = gk_role(GK_R_TEXT);
        for (i = 0; xt_keys[i] && ty + 12 * i + 12 < xt_lr[XT_LR_TOOL][1] + xt_lr[XT_LR_TOOL][3]; i++)
            if (ty + 6 + 12 * i <= y + h - 1 && ty + 6 + 12 * i + 11 >= y)   /* meets the strip */
                bx_text(tx + 6, ty + 6 + 12 * i, xt_keys[i], ink, XT_F_TEXT10);
    }
    if (xt_meets(XT_LR_ACT, x, y, w, h)) {
        bx_fill(xt_lr[XT_LR_ACT][0], xt_lr[XT_LR_ACT][1], xt_lr[XT_LR_ACT][0] + xt_lr[XT_LR_ACT][2] - 1,
            xt_lr[XT_LR_ACT][1] + xt_lr[XT_LR_ACT][3] - 1, XT_C_GREEN);
        bx_text(xt_lr[XT_LR_ACT][0] + 8, xt_lr[XT_LR_ACT][1] + 4, xt_route_text(), XT_C_WHITE, XT_F_TEXT10);
        bx_text(xt_lr[XT_LR_ACT][0] + 8, xt_lr[XT_LR_ACT][1] + 18,
            xt_scene_dirty() ? "Unsaved changes" : "Saved", XT_C_GOLD, XT_F_TEXT10);
    }
    if (xt_meets(XT_LR_STAT, x, y, w, h)) {
        bx_fill(xt_lr[XT_LR_STAT][0], xt_lr[XT_LR_STAT][1], xt_lr[XT_LR_STAT][0] + xt_lr[XT_LR_STAT][2] - 1,
            xt_lr[XT_LR_STAT][1] + xt_lr[XT_LR_STAT][3] - 1, XT_C_BLACK);
        tx = bx_text(xt_lr[XT_LR_STAT][0] + 6, xt_lr[XT_LR_STAT][1] + 2, xt_msg, XT_C_WHITE, XT_F_TEXT10);
        bx_text(tx + 8, xt_lr[XT_LR_STAT][1] + 2, xt_msg2, XT_C_GOLD, XT_F_TEXT10);
    }
}
