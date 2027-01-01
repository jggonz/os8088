#!/usr/bin/env python3
"""Generate docs/INDEX.md - the "does this already exist?" index.

WHY THIS EXISTS, stated plainly because the reason is a mistake rather than a
plan. SPEC.md is over 240,000 lines and answers any question you know to ask it.
Grep answers a narrow question fast. Neither answers the question you have
BEFORE you write code, which is not "how does OSAPI_ABOUT_SET work" but "is
there already a way to put my application's name in the menu bar". Sheet and
Chart shipped without an About handler for exactly that reason: seventeen other
packages declared one, the slot was documented in SPEC.md 12.2, and a Help menu
got invented instead because nothing pointed at the question.

So this indexes CAPABILITIES, grouped by subject, each pointing at the SPEC
section and the API slot or include that provides it. It is GENERATED from the
tree - the slots from apps/os88api.inc, the sections from SPEC.md's own
headings, the shared includes from their exported labels, the packages from the
Makefile - so it cannot describe something that is not there, and it cannot go
quietly stale while the tree moves.

  python3 tools/os88index.py            rewrite docs/INDEX.md
  python3 tools/os88index.py --check    exit 1 if it would change (the gate)

The --check mode runs in the default build beside checkdocs.py. A stale index
is a build failure for the same reason a stale citation is: an index nobody can
trust is worse than no index, because it is consulted and believed.
"""

import os
import re
import subprocess
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "INDEX.md")

# --- the subject groups -------------------------------------------------------
# Each is (title, SPEC sections, [slot-name prefixes or exact names]). The
# ORDER is the order a package author meets them, not the API's own numbering:
# you draw before you handle a click, and you open a window before either.
#
# Every slot must land in exactly one group: a prefix is tried against the
# groups in this order and the first match wins, and a slot no prefix claims
# fails the run by name (see build()) rather than being filed under a heading
# nobody reads. Add the prefix here when a slot is added there.
GROUPS = [
    ("Serial ports", ["115"], ["SERIAL"]),
    ("Windows", ["11", "20"],
     ["WM_", "ABOUT_SET"]),
    ("Packages and the desktop", ["21", "26", "110"],
     ["PKG_", "DESK_"]),
    ("Menus and the menu bar", ["12", "59"],
     ["MENU_", "TOAST"]),
    ("Drawing", ["5", "25", "32", "39", "76"],
     ["GFX_", "SET_COLOR", "ICON_", "THM_"]),
    ("Text and fonts", ["6", "83"],
     ["FONT_"]),
    ("Input - keyboard and mouse", ["9", "10", "13"],
     ["KEY_", "KEYBOARD", "MOUSE", "EVQ_", "CUR_"]),
    ("Files and volumes", ["18", "19", "22", "38", "54", "20.13"],
     ["FILE_", "VOL_", "FS_", "ASSOC", "ARG_FILE", "ARG_TEXT", "BATCH_", "DECOMP",
      "DSK_", "FERR_"]),
    ("Memory", ["2", "41", "50", "66"],
     ["MEM_", "XMEM_", "CLAIM_SNAPSHOT", "SYS_KB", "IMG_NAME", "SEG"]),
    ("Tasks, timing and the clock", ["7", "8", "37"],
     ["TASK_", "GET_TICKS", "BOOT_TICKS", "CLK_"]),
    ("Sound", ["34", "35"],
     ["SND_"]),
    ("The system - CPU, video, clipboard, drivers", ["31", "51", "55", "57", "60"],
     ["CPU_INFO", "VIDEO", "CLIP_", "DRV_", "SYS_SNAPSHOT", "REBOOT"]),
    ("Networking", ["62", "70", "71", "72", "77"],
     []),
    ("Fullscreen and the screen saver", ["53", "64", "79"],
     ["FSX_", "FULLSCREEN"]),
    ("Randomness and maths", ["84"],
     ["RAND", "SRAND"]),
    ("Running a DOS program", ["96"],
     ["DOS_"]),
]

# What a group with no slots of its own says instead of a table.
GROUP_NOTES = {
    "Networking":
        "No kernel slot: a package reaches the network through a DRIVER "
        "(`OSAPI_DRV_CALL`, SPEC.md 20.11), with the verbs in "
        "`drivers/net/netpkg.inc` and the driver found by `apps/os88sock.inc`.",
}

# Shared includes a package opts into. The blurb is this file's own - it is the
# one thing here not extracted, because "what is this FOR" is not in the source
# in a form worth parsing, and a wrong blurb is visible where a wrong slot is
# not.
#
# The NAMES are checked against the tree by check_includes() below, because a
# hand-written list is exactly what goes quietly stale: a new shared include was
# added and this list was not, so the index that exists to answer "does this
# already exist?" answered no about a file that did.
INCLUDES = [
    ("os88mixui.inc", "34.15",
     "The hardware mixer family\'s mechanical slider: an opaque band with a "
     "recessed track, scale, ridged thumb, caption and percentage, shared by "
     "SOUND.DRV and MIXER.O88. mixui_hit maps the pointer and mixui_scale "
     "retains stereo balance."),
    ("os88ui.inc", "13, 75",
     "Buttons, check boxes, radio dots, scroll bars, group boxes, the "
     "standard alert, the standard About card and the drop-down. Opt into "
     "the alert with `%define OS88UI_ALERT`, the About card with `%define "
     "OS88UI_ABOUT`, the scroll bar with `%define OS88UI_SCROLL` and its "
     "thumb-drag half with `%define OS88UI_SBDRAG`, and the drop-down - one "
     "pick out of a short list, a Macintosh popup's gesture - with `%define "
     "OS88UI_DROP` (SPEC.md 13.14). Buttons that carry an ICON_DRAW image in "
     "place of a caption, drawn in one write with no ground fill, are `%define "
     "OS88UI_BIMG` and the `OS88UI_IMG` flag (SPEC.md 13.8.9); a button whose "
     "face the PACKAGE paints, keeping the library's press gesture, is `%define "
     "OS88UI_BOWN` and the `OS88UI_OWN` flag (SPEC.md 13.8.10); a package with "
     "no check box or radio sheds that code with `%define OS88UI_NOGLYPH`, "
     "and one whose every button is a picture sheds the caption, ink and "
     "default-ring paths with `%define OS88UI_BIMGONLY`."),
    ("os88kbd.inc", "9.16",
     "Optional CP850 glyph lifetime for native text: prepare a bounded buffer "
     "from the UI task before drawing, retain an idempotent instance hold "
     "while extended content remains, and release it after all consumers clear. "
     "Painting and workers never load the keyboard module."),
    ("os88alt.inc", "11.2.1.1",
     "Alt+Enter, the full-screen key, for a package on SPEC.md 53's BRACKET - "
     "where no event is dispatched, so the kernel's synthesised keystroke "
     "cannot reach you and your own int 16h poll cannot see the key either. "
     "`os88alt_edge` asks the key-state map and finds the edge in it. A "
     "package on SPEC.md 11.2's LATCH needs none of this file: one "
     "`cmp ax, KEY_ALTENTER` in its W_ONKEY is both directions. Both want "
     "`OS88_ALTENTER_ARM` (apps/os88api.inc) in the entry proc, without which "
     "the chord is silently dead."),
    ("os88stik.inc", "110",
     "A STICKY APP - a widget that lives in STIKAPPS\\ "
     "and comes back at the next boot where it was left. Its state file "
     "(SYSTEM\\APPDATA, a 16-byte Sticky App header then your payload), its Sticky App row "
     "in SYSTEM.CFG's desktop trailer, registered on the first tick and "
     "removed by name on close, and a 36-tick poll that saves the window's "
     "place once a drag settles. `stik_load` in the entry proc (size your "
     "template for the adapter first), `stik_made` after OSAPI_WM_CREATE and "
     "your own KEEPH/PREFER, `stik_painted` as the LAST thing your W_PAINT "
     "does (kern_small's worker is hired there - without it that kernel has "
     "no tick, no save and no reminders, and says nothing), and `stik_touch` "
     "whenever your payload changes. `%define STIK_WIDGET` (§110.11) is the "
     "widget TREATMENT: a desk window (§11.103) of chromeless cards with the "
     "desktop between them and a name tag that becomes a handle - x to "
     "close, drag by the tag or a gap - under the pointer; you give "
     "`STIK_LAYOUT`s (picked by the screen's height) and a card painter "
     "(`stik_slabs` + `STIK_COMPOSE` into os88gfx.inc's band), it owns every "
     "other pixel, the gestures, the hover and focus states and the titled "
     "fallback on kern_small. A kern_big widget (`STIK_DESKONLY`) that adds "
     "`%define STIK_LIB` before its OS88_HEADER carries none of the code: "
     "it far-calls the ONE copy in DESK.DRV (§110.15)."),
    ("os88stikc.inc", "110.15",
     "The Sticky App library's CLIENT, and you do not include it: "
     "os88stik.inc does for a package built `%define STIK_LIB` - the "
     "descriptor's values, the thunks into DESK.DRV's copy, the trampoline "
     "the library calls back through, and the bind in `stik_load`."),
    ("os88line.inc", "83",
     "A one-line text field: caret, horizontal scroll, focus, click-to-position "
     "and the editing keys. The caller owns a 20-byte block."),
    ("os88text.inc", "83",
     "The multi-line sibling of os88line.inc. Enter inserts a newline; no wrap, "
     "no selection, no undo."),
    ("os88chart.inc", "82",
     "A 4bpp offscreen canvas and all seven chart types - area, bar, column, "
     "line, pie, scatter, combination - plus a BMP writer. Shared by CHART.O88 "
     "and Sheet's chart window."),
    ("os88chartbss.inc", "82",
     "The ch_* working set os88chart.inc runs on, declared once instead of "
     "hand-copied into both callers. Set `CH_BSS_BASE` to where the block "
     "goes and carry on from `CH_BSS_END`."),
    ("os88chartovl.inc", "82.16",
     "The resident half of SHEET's chart module (a part of SHEET.O88): its "
     "loader, verb dispatch and the "
     "shims os88chart.inc calls back out through. Only a package that %defines "
     "CH_OVERLAY needs it - today that is SHEET alone."),
    ("os88fp.inc", "84",
     "IEEE-754 double arithmetic in software, with an 8087 path chosen at run "
     "time. Parse, format, add, subtract, multiply, divide, compare, sqrt, "
     "trunc, floor, round."),
    ("os88xgap.inc", "41.14",
     "Where a buffer that copies to and from XMS should START: `xg_gap` times "
     "8 KB copies at six gaps against a block the caller owns and answers G, "
     "half a page-interleaved board's period, or 0. Place by (conventional - "
     "extended) mod 2G = G. Measured, never assumed - the period is the "
     "board's DRAM page."),
    ("os88la.inc", "41.13",
     "LOADALL on a 286: memory above 1 MB read and written IN PLACE through "
     "a hidden segment base, as one BORROW of the API table at physical "
     "0x800 inside one cli window (`la_capture`, `la_probe`, `la_borrow`, "
     "`la_restore`). Tier 1 only, behind the INT 6 probe. XMEM.DRV's tier-1 "
     "copy is built on it, so a package that only wants bytes moved wants "
     "OSAPI_XMEM_COPY, not this."),
    ("os88ub.inc", "41.15",
     "A 386's segment BASE loaded where it is wanted: `ub_set` puts DS's "
     "and/or ES's hidden base at any linear address through a moment of "
     "protected mode, limit 64 KB, so 16-bit code reads and writes extended "
     "memory unchanged until the register is next loaded. The 386's answer "
     "to os88la.inc, under the same cli rule. Tier 2 only. XMEM.DRV's "
     "tier-2 copy is built on it, so a package that only wants bytes moved "
     "wants OSAPI_XMEM_COPY, not this."),
    ("os88lzw.inc", "106.18",
     "LZW DECODE, GIF's flavour: Paint's reader with Paint taken out - a code "
     "past the table or a non-root after a Clear is refused, a chain cannot "
     "cycle - over the includer's 18 KB table segment, input appended by "
     "`LZW_FILL`, strings handed to `LZW_RUN`. PiXEL's GIF part first; "
     "TIFF's reader, the GIF encoder and Paint are to share it as source."),
    ("os88img.inc", "93",
     "Picture decoders: .PIX, .BMP and .PCX into the packed 4bpp that "
     "OSAPI_GFX_BLIT4 takes. Owns no state - the caller passes a block "
     "in SI. 8-bit files are refused by name, not approximated."),
    ("os88rgb.inc", "93",
     "An RGB triple to the nearest of os8088's sixteen colours "
     "(`rgb_near`, |dR|+|dG|+|dB|, no mul) and the table of them "
     "(`rgb_pal8088`, read through CS). Shared as source by os88img.inc's "
     "palette map and the Browser's colour part (71.34)."),
    ("os88spkfx.inc", "34.11.9",
     "The SPEAKER SHAPER, beside os88spk.inc: 8-bit PCM made into pulse "
     "counts a 5150's cone can play - a first-difference pre-emphasis, a "
     "leveller chosen per span from the peak held over three spans, a soft "
     "clip and the "
     "carrier put away in the quiet, all one `xlatb` and one subtract a "
     "sample. `os88spkfx_init` builds the level family in your own segment "
     "after `os88spk_init`; `os88spkfx_level` decides a span, "
     "`os88spkfx_emit` translates it into the ring in any number of pieces. "
     "tools/os88spkfx.py is its reference to the byte."),
    ("os88spkfx_t.inc", "34.11.9",
     "os88spkfx.inc's tables - the soft clip's curve, the level gains, the "
     "peak-to-level table - GENERATED by `tools/os88spkfx.py gen`; never "
     "edited by hand, and t_spkfx holds it to the model."),
    ("os88mega.inc", "20.18",
     "A package's KERN_MEGA ARM: what it assembles only for kern_mega goes "
     "under `%ifdef PKG_MEGA`, which no shipped build defines - `make mega` "
     "builds that arm onto kern_mega's own disks. `OS88_MEGA_REFUSE`, the "
     "first line of an entry proc, is the shipped build refusing to start on "
     "a protected-mode kernel when every path it has assumes real mode. "
     "tests/unit/t_megapkg.py holds every shipped build to it."),
    ("os88spk.inc", "34.11",
     "PCM through the PC SPEAKER, with no card, from inside your own "
     "FSXF_RATE bracket: the ring player on OSAPI_FSX_SPK. The ring is the "
     "external ring's layout (SPEC.md 34.5.3), so a player that feeds a Sound "
     "Blaster feeds this the same way, but it holds PWM COUNTS - "
     "`os88spk_init` writes the table a sample goes through. `os88spk_go` "
     "plays, `os88spk_stop` pauses or stops. It costs the machine an "
     "interrupt a sample (SPEC.md 34.11 has the measured share)."),
    ("os88pcm.inc", "34.4",
     "A PWM CLIP through the PC speaker on the desktop, run to completion: "
     "`os88pcm_play` takes ES:SI, CX samples and a rate and answers AX = 0 "
     "or 1..5, the contract OSAPI_SND_PLAY had before it became this "
     "player's door (grant, release, the scheduler lock and the click's "
     "drain). It FREEZES the desktop for the clip; a click skips it. UI task "
     "only. BX names 256 bytes of YOUR scratch for its rescale table."),
    ("os88speak.inc", "143",
     "SPOKEN LINES from a speech bank: `os88speak_say` plays clip AX of the "
     "bank at segment DX through `os88pcm_play` (include os88pcm.inc too). "
     "The bank is text-to-speech rendered on the HOST by tools/os88speak.py "
     "with eSpeak NG from a TOML voice script, the clips committed and "
     "packed at build time; carry it as a lazy OS88_PART asset. UI task "
     "only - a worker parks the clip and OSAPI_WM_WAKEs its window "
     "(apps/roboches). AX = 6 for no bank or a bad clip."),
    ("os88sbmix.inc", "143.4",
     "SPEECH-BANK CLIPS ON A SOUND BLASTER, MIXED: `sbmix_play` plays clip AX "
     "of an SPK1 bank at segment DX through the DSP by DMA and returns at "
     "once - no frozen desktop - summing it into whatever still sounds, so a "
     "voice and an effect overlap. One 8KB external ring in your own DMA "
     "claim (`sbmix_init`, CF=1 = no card stream: play the speaker's way), "
     "pinned while the stream is open. `sbmix_idle` (any task) says when to "
     "`sbmix_stop` on the UI task and give the card back. UI task only to "
     "play: a worker parks the clip and OSAPI_WM_WAKEs (apps/roboches)."),
    ("os88sock.inc", "20.11, 62.11, 72",
     "Finding the socket driver: `net_find` answers CF=1 when neither "
     "ETHER.DRV nor NET.DRV is loaded and sets `NET_CLASS` otherwise, so every "
     "`OSAPI_DRV_CALL` after it addresses the right class. `%define "
     "OS88SOCK_STATE` makes it ask NETV_STATE as well (ZF=1 = no NSTF_SOCK), "
     "for a package whose every `net_find` wants that. The verbs "
     "themselves are `drivers/net/netpkg.inc`'s."),
    ("os88joy.inc", "137.4",
     "The joystick: `joy_find` answers CF=1 when no JOYSTICK.DRV is attached "
     "(every kern_small, an unticked row) and INFO's axes and type otherwise; "
     "`joy_read` is one calibrated sample of stick A or B (position, "
     "buttons, presses since the last read, a JOYD_* direction), "
     "`joy_state` the whole port into a JOYS_SIZE record, and `joy_dirkeys` "
     "ORs the arrow keys into a JOYD_* byte. The verbs and the record are in "
     "os88api.inc beside DRVC_JOY; keep your keys - a stick adds a control."),
    ("os88flat.inc", "20.5.3",
     "The FLAT vocabulary for a colour face on a 4bpp display: a card with a "
     "title (`flat_card`), a status lamp (`flat_lamp`), a check box in one "
     "BLIT1 (`flat_check`), an `OS88UI_OWN` button painter with a per-button "
     "face colour and pressed/greyed looks (`flat_btn`, `%define FLAT_BCAP` / "
     "`FLAT_BSTY`) and a double-size bold caption with an icon in one BLIT1 "
     "(`flat_big`, over os88gfx.inc's band). Each element writes a pixel once. "
     "WireFleet's colour face (114.10) is the worked example; MIDIRack's "
     "bevelled face (105.9.5) is the other look."),
    ("os88gfx.inc", "5.12",
     "The EMBEDDABLE graphics library: drawing code that lives in the PACKAGE "
     "rather than in the kernel, taken one capability at a time. `%define "
     "GFXE_BAND` composes into your own 1bpp band and commits it with one "
     "`OSAPI_GFX_BLIT1` - the pixel primitive is a bit-set, not a slot - and "
     "`%define GFXE_LINE` adds the Bresenham, which implies the band because a "
     "line needs somewhere to land. An app-side rasteriser is FASTER than the "
     "slot (24.6 us a pixel against `gfx_line`'s 31.6 with the arrival "
     "removed). `%define GFXE_TEXT` puts the kernel's 8x8 glyphs into the "
     "band at any x - normal or inverse, x1/x2/x3, bold - plus a rectangle "
     "fill, and `%define GFXE_BITS` a 16-wide bit record (a tick, a bell): "
     "a whole card composed and put down in one BLIT1, nothing drawn twice "
     "(§5.12.8). `GFXE_ASPECT`, `GFXE_ROWS` and `GFXE_COLS` convert physical "
     "shape extents using the window display's pixel aspect (§5.12.10)."),
    ("os88dec.inc", "20.5.2",
     "Number -> decimal text, 0 resident: `dec_u16`/`dec_s16`/`dec_u32` at "
     "DS:DI, NUL-ended with DI left on the NUL so the next piece appends, "
     "`dec_fld` as a right-aligned space-padded FIELD for one opaque "
     "`font_run`, and `DEC_SEP` for `16,384`. Each arm a `%define`; every "
     "register but DI kept. Reach for it before writing a `div 10` loop."),
    ("os88m83.inc", "77.20.1",
     "The 8.3 name mangle: `m83_mangle` turns a sender's pathname into the "
     "name this machine stores it under (`banana split.mod` -> "
     "`BANANA~1.MOD`, a legal name left alone, always `~1`). ONE copy, so "
     "FTPD's uploads and Telnet's Zmodem downloads land on the same name by "
     "construction; `tools/os88bbs.py`'s `mangle83` is its reference."),
    ("os88real.inc", "53.2.3",
     "A package's half of `FSXF_REAL`, the fsx bracket in real mode on "
     "kern_mega: `os88real_prep` asks `SEG_REAL` for every claim word of an "
     "`OS88REAL_LIST` at the door (CF = 1: one has no real segment - do not "
     "ask for the bit), and `os88real_swap`, first and last in the entry "
     "proc, exchanges them with the answers only when the bracket IS real - "
     "so a bracket the kernel ran in protected mode instead keeps its "
     "selectors. The kernel renames nothing of yours."),
    ("os88rseq.inc", "18.4.8.1",
     "`os88_rseq`: `OSAPI_FILE_READ_AT`'s registers plus a 16-byte cursor at "
     "`DS:DI`, served by `OSAPI_FILE_READ_SEQ` - one FAT link a chunk where "
     "`READ_AT` walks the chain from the front every call. The offset stays "
     "yours and a cursor whose offset differs is re-seeded, so a seek needs "
     "nothing; the small kernel's `FERR_NAME` is retried as `READ_AT`. Zero "
     "the cursor with `os88_rseq_new` whenever the FILE changes."),
    ("os88huge.inc", "50.3.8",
     "WALKING AN OSAPI_MEM_HUGE CLAIM by the step it answered, on every "
     "kernel: a 14-byte record (`HW_SEG`, `HW_STEP`, `HW_LEN`, `HW_CUT`, "
     "`HW_FOFF`) and `hw_aim` (a 32-bit offset as ES:DI, with how far its "
     "window reaches), `hw_get`/`hw_put` (copies to and from ES:DI), "
     "`hw_claim` (the cell and the record), `hw_claimfit` (a HOLD: the "
     "ask first, the claim with the heap's largest run kept N KB, the one "
     "forced-bridge retry - every whole-file hold's), `hw_fread` (a file read into "
     "the claim in window-sized `os88_rseq` calls) and `hw_fwrite` (onto an "
     "`os88_wseq` stream) - every span split where a window ends, so never "
     "across a kern_mega bridge's cut. One `%define` an arm. XTMP3's "
     "kern_mega hold is the worked example (SPEC.md 121.6.1)."),
    ("os88wseq.inc", "18.4.9.4",
     "An APPEND OF ANY SIZE: `os88_wseq_open` (a name, a stream record of "
     "`WSEQ_SIZE` and a buffer of yours) creates the file empty, "
     "`os88_wseq_put` takes ES:SI and any count as often as you like, and "
     "`os88_wseq_close` writes the tail. It buffers into whole clusters for "
     "`OSAPI_FILE_WRITE_SEQ` - which, like `OSAPI_FILE_APPEND`, refuses a "
     "chunk that is not one - and falls back to `OSAPI_FILE_APPEND` on the "
     "small kernel. The read side is os88rseq.inc."),
    ("os88data.inc", "19.9.1",
     "SYSTEM\\APPDATA on your own volume: `od_read` and `od_write`, which walk "
     "there with `OSAPI_FILE_GOTO_QM` (never the display remount), bank the "
     "folder's cluster, rewrite a file of unchanged length in ONE sector with "
     "`OSAPI_FILE_WRITE_AT`, and put the instance back on every path out. For "
     "a high-score table or a settings file; five packages carry it."),
    ("os88link.inc", "26.10.6",
     "LINKS and AUTOSTART: `OS88_LINK` lays down a 50-byte `.LNK` record and "
     "`ol_autostart` writes it into `\\AUTOSTRT` on the BOOT volume, making "
     "the folder if need be, so the program it names is opened at every boot "
     "(Shift held skips it). Over os88data.inc's walk, so it needs "
     "`OD_BOOTVOL`; REDLINE's Apply on boot is the worked example."),
    ("os88cable.inc", "115",
     "TWO MACHINES OVER A NULL MODEM, on the desktop serial lease: `lk_auto` "
     "and `lk_connect` find the port (SPEC.md 114.9's search: COM2 first, the "
     "lease MOVED between the ports after a random dwell), `lk_tick` runs it "
     "from the window, and `lk_poll`/`lk_send` - legal inside a SPEC.md 53 "
     "bracket - carry typed frames of up to 32 bytes: 7Eh/7Dh framing, "
     "CRC-16/CCITT-FALSE, a length per type from your `lk_lens`. Wire Arena "
     "is the user (docs/plans/completed/WIREARENA-LINK-PLAN.md); WireFleet's own copy "
     "moves onto it later."),
    ("os88raw.inc", "72.22",
     "A GAME'S FRAMES OVER THE ETHERNET CARD, on ETHER.DRV's raw verbs: "
     "`rw_open` attaches the driver if need be and claims the card (our "
     "station address back), `rw_send` puts a body in a frame of your "
     "EtherType to a station address or everyone, `rw_poll` drains up to N "
     "frames and hands yours to your `rw_take` with their source. A length "
     "byte before the body, as a padded frame does not say where it ends. "
     "The claim stops the driver's own pump: hold it only while linking. "
     "Wire Arena carries os88cable.inc's bodies on it "
     "(docs/plans/completed/WIREARENA-LINK-PLAN.md 12)."),
    ("os88udp.inc", "72.24",
     "A GAME'S DATAGRAMS ON ETHER.DRV's UDP VERBS: `ud_open` binds your "
     "`UD_PORT`, attaching the driver if nobody answers, and asks our IP "
     "address (NETE_NOLINK until DHCP has bound, NETE_BUSY while another "
     "program has the port: ask again); `ud_close` can fail; `ud_send` to six bytes - an "
     "IP address and a port - or everyone (255.255.255.255); `ud_poll` "
     "drains datagrams to your `ud_take` with their source. os88raw.inc's "
     "twin, for a network with an address: a host on UDP is found by a "
     "broadcast and by its address at once (docs/plans/completed/WIREARENA-NET-PLAN.md)."),
    ("os88match.inc", "155.8",
     "A WIREGAMES ROOM MATCH FOR A GAME, over os88udp.inc: `mt_arg` reads the "
     "lobby's ticket in the entry proc (OSAPI_ARG_TEXT), `mt_tick` opens the "
     "port from the window's timer, `mt_send`/`mt_poll` carry the game's own "
     "frames to and from the peer, `mt_ident` is an identity that puts seat 0 "
     "first, `mt_close` gives the port back and can fail, `mt_open` "
     "(MT_REOPEN) asks for it again. `MT_TICKETONLY` is the ticket and the "
     "identity alone."),
    ("os88inflate.inc", "106.18",
     "INFLATE for a raw DEFLATE stream held WHOLE: `inflate` takes DS:SI, "
     "writes exactly CX bytes at ES:DI and sets carry on a bad stream. zlib's "
     "`puff` in 8086, ~1KB of work space (`INF_WS`) and no window of its own. "
     "ARCADE's zip import is the user (ARCADE-SPEC, its section on import); a stream too "
     "big to hold wants PIXEL's table-driven ring decoder, 106.18's."),
    ("os88fsxw.inc", "53.1.2.1",
     "`fsxw_pick`: the display a full screen goes to - the window's own when "
     "it can set one of your modes, else the first display that can, and the "
     "`OSAPI_FSX_RUN` CH for it. In C, `os88_fsx_pick()`."),
    ("os88pit.inc", "72.15.1",
     "`pit_now`: a 32-bit clock in 838ns units off the 8253 and the BIOS tick, "
     "good for an hour before it wraps. Sub-tick timing for a profiler."),
    ("os88type.inc", "6.3, 6.5",
     "Proportional type: composes a row of glyphs from an `.F88` face into a "
     "1bpp band in your own RAM and puts it up with one `OSAPI_GFX_BLIT1`."),
    ("os88parts.inc", "20.12",
     "Package parts: named, sized parts inside one `.O88` - claimed, loaded on "
     "demand, optionally into XMS, and refused with an arithmetic the package "
     "states itself. A package over 64KB is still a package."),
    ("os88con.inc", "70.8, 96.32",
     "An 80x25 TEXT CONSOLE: a fixed buffer of (character, IBM attribute) "
     "pairs - text VRAM's own layout - a dirty-ROW bitmap, and a composer that "
     "writes eight bytes a cell and calls nothing. `con_putc`, `con_clear`, "
     "the two scrolls, and `con_rows_owed` to draw what is owed. The CARRIER "
     "owes it the geometry at every paint - the 8-aligned text pen, the "
     "content top, the first text row below it, the visible columns and rows "
     "and [con_mono] - and nothing else: not the window's left edge, its width "
     "or its height, so a carrier may centre or inset the band freely. It "
     "carries the CP437 face and declares its own bss off `CON_BSS_AT`."),
    ("os88cp437.inc", "70.8.6",
     "The 160 CP437 glyphs a machine cannot be asked for - 0x00..0x1F and "
     "0x80..0xFF, eight bytes each. GENERATED by `tools/cp437font.py` and "
     "committed, the way docs/INDEX.md is. `os88con.inc` includes it, so a "
     "carrier never names it."),
    ("os88pself.inc", "20.12.9.1",
     "`op_self`: ONE compressed lazy row (`OP_LAZY | OP_COMP | OP_SELF`) "
     "read off your own file and expanded into a claim of its own - the "
     "`OP_SELF` read written once, for a fetch `op_fetch` cannot make (after "
     "a re-home, or where its ~800 bytes do not fit). Row, name and format "
     "are arguments; it touches no op_* bss, so a carrier with no table can "
     "`%include` it. `%define OP_WANT_SELF` emits it from the body instead. "
     "187 bytes; DOS's HELP is the first consumer (DOS-PARTS-PLAN 1.1)."),
    ("os88pinto.inc", "20.12.9.1",
     "`op_into`: `op_self`'s read WITHOUT a claim - one lazy `OP_SELF` row "
     "read and expanded into a segment the CALLER names (ES, with its "
     "capacity in DX), which is used as the read buffer too, so it must hold "
     "the part plus 1,536 bytes. For a package granted all its memory at "
     "launch that loads lazy parts into fixed regions of it. Whole sectors: "
     "kern_big and kern_mega. Regulus Run's module slots are the first "
     "consumer (docs/REGULUS-SPEC.md 7.2)."),
    ("os88partsbody.inc", "20.12.9",
     "The parts standard's CODE, and you do not include it: OS88_PARTS_END "
     "emits it after your table, gated on the OP_HAS_* flags the table itself "
     "derived. One plain part carries 1,018 bytes of it where every consumer "
     "used to carry 2,536."),
]


def check_includes():
    """Every apps/os88*.inc a package opts into must have a row here.

    os88api.inc is excluded: it is not opted into, it is the API itself and
    every package includes it. Anything else that appears in apps/ and not in
    INCLUDES - or the reverse - is a stale index, and this says so by name
    rather than leaving it to be noticed.
    """
    on_disk = {f for f in os.listdir(os.path.join(ROOT, "apps"))
               if f.startswith("os88") and f.endswith(".inc")
               and f != "os88api.inc"}
    listed = {name for name, _, _ in INCLUDES}
    missing = sorted(on_disk - listed)
    ghost = sorted(listed - on_disk)
    if missing or ghost:
        for f in missing:
            print("os88index: apps/%s is in the tree and not in INCLUDES" % f)
        for f in ghost:
            print("os88index: INCLUDES lists %s, which is not in apps/" % f)
        return False
    return True


def anchor(num, title):
    """GitHub's heading anchor for "## <num>. <title>".

    github-slugger's rule: lowercase, drop every character that is not a
    letter, digit, mark, space, `-` or `_`, then turn EACH space into a
    hyphen. Spaces are not collapsed, so "wm.inc — windows" is
    `wminc--windows` - the em dash goes and both spaces around it stay.
    """
    text = ("%s. %s" % (num, title)).lower()
    kept = "".join(c for c in text
                   if c.isalnum() or c in " -_"
                   or unicodedata.category(c).startswith("M"))
    return kept.replace(" ", "-")


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def spec_headings():
    """{number: title} for every numbered heading in SPEC.md."""
    out = {}
    for m in re.finditer(r"^#{2,6}\s+([0-9]+(?:\.[0-9]+)*)\.?\s+(.+?)\s*$",
                         read("SPEC.md"), re.M):
        out.setdefault(m.group(1), m.group(2).strip())
    return out


def api_slots():
    """[(name, slot, its comment)] in file order.

    A slot's comment runs on over following comment-only lines, and the FIRST
    line is usually just the register list - "BX = a window of YOURS; the gfx"
    cut there says nothing. So the continuation is joined and the whole thing
    trimmed to a sentence.
    """
    lines = read("apps/os88api.inc").split("\n")
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import os88cells
    door = os88cells.block_rare("apps/os88api.inc", root=ROOT) or {}
    out = []
    for i, ln in enumerate(lines):
        m = re.match(r"^%define\s+(OSAPI_[A-Z0-9_]+)\s+(?:KERNEL_SEG:(0x[0-9A-Fa-f]+)|OS88_DOOR)"
                     r"\s*(?:;\s*(.*))?$", ln)
        if not m:
            continue
        note = (m.group(3) or "").strip()
        for cont in lines[i + 1:]:
            c = re.match(r"^\s+;\s?(.*)$", cont)
            if not c:
                break
            note += " " + c.group(1).strip()
        slot = m.group(2)
        if slot is None:                # a DOOR cell (SPEC.md 20.3.4): its
            ix = door.get(m.group(1))   # index, from the generated block
            slot = "door 0x%02X" % ix[0] if ix else "door"
        out.append((m.group(1), slot, " ".join(note.split())))
    return out


def trim(note, width=150):
    """The first `width` characters of a slot's comment, cut at a sentence.

    A slot's comment opens with its register list and the prose about what
    the call is FOR follows it, so the cut is made at the last sentence, clause
    or dash boundary inside the width (never in its first third) and marked
    with an ellipsis. The full text is in apps/os88api.inc.
    """
    note = " ".join(note.replace("|", r"\|").split())
    if len(note) <= width:
        return note
    cut = note[:width]
    for stop in (". ", "; ", " - "):
        if stop in cut and cut.index(stop) > width // 3:
            return cut[:cut.rindex(stop)].rstrip(" -;.") + "..."
    return (cut[:cut.rindex(" ")] if " " in cut else cut) + "..."


def make_vars(mk):
    """{NAME: value} for every plain variable assignment in the Makefile.

    Continuations are already joined. `+=` appends; the last assignment of a
    name wins, which is right for the two APPS_DATA arms and wrong for
    nothing this file reads."""
    out = {}
    for m in re.finditer(r"^([A-Za-z0-9_]+)\s*([:?+]?)=\s*(.*)$", mk, re.M):
        name, op, val = m.group(1), m.group(2), m.group(3).strip()
        out[name] = (out.get(name, "") + " " + val) if op == "+" else val
    return out


def make_expand(text, mvars, depth=12):
    """`text` with every `$(NAME)` that names a plain variable replaced by its
    value, recursively. A function call - `$(filter-out a,b)`, `$(addprefix
    p,l)` - keeps its ARGUMENTS and loses the function, which over-includes
    (a filter-out's filtered names survive) and never drops a name; the caller
    only wants the set of names reachable at all. `$(BUILD)` is left alone
    so the `$(BUILD)/x.o88` shape stays greppable."""
    for _ in range(depth):
        def sub(m):
            inner = m.group(1)
            if inner == "BUILD":
                return m.group(0)
            if inner in mvars:
                return mvars[inner]
            if " " in inner:                   # a function call
                return inner.split(" ", 1)[1].replace(",", " ")
            return ""
        new = re.sub(r"\$\(([^()$]+)\)", sub, text)
        if new == text:
            break
        text = new
    return text


def packages():
    """[(NAME, source, ships)] for every package the Makefile builds.

    TWO SHAPES, because there are two, and reading only the first left five
    packages out of an index whose whole claim is that it cannot drift:

      * an assembly package has an open-coded `$(BUILD)/x.bin:` rule whose
        prerequisites name `apps/x/x.asm` - directly, or through a variable
        such as `$(FROTZSRC)`, which is why the prerequisites are expanded
        before they are searched - and its name is in its own `OS88_HEADER`;
      * a C package (SPEC.md 73) is `$(eval $(call CC_PACKAGE,name,dir))` -
        the rule is generated, so there is no `.bin:` line to find - and its
        name is the `CC_PKG_NAME` in the same shim. LOOM open-codes its rules
        for an include-path reason, so it is found the first way.

    `ships` is whether `$(BUILD)/<stem>.o88` is reachable from ALLAPPSFILES,
    the payload of `make allapps` and the live media (SPEC.md 19.10, 80) -
    the one list every shipped application is on. What `all` builds and no
    disk carries (WIREFRAME, SPEC.md 78.9) or a test only its own target
    builds (FPTEST) is still a worked example, and the column says so.

    ...AND `retired` IS ITS OWN ANSWER, read from apps/RETIRED.txt (SPEC.md
    20.16). A retired package and an instrument are both `no` on the disks
    and they are not the same fact - one is a failure kept as a record, the
    other is a bench doing its job - so the column would be saying "not
    shipped" about two things a reader needs to tell apart. The registry is
    the source, never a list here: tests/unit/t_retired.py gates that file,
    so a name added there reaches this index at the next `make` with no
    second edit.
    """
    mk = re.sub(r"\\\n\s*", " ", read("Makefile"))
    mvars = make_vars(mk)
    # ...OR the system disk's own SYSTEM/ and STIKAPPS/ (SPEC.md 92, 110):
    # The Wire and the Desk Calendar ride every system floppy and no apps
    # disk, so the everything-set alone called both "built by its own target
    # only", which is the one thing neither is. WALLIMP ($(SYSWIMP), SPEC.md
    # 136.12.8) rides the roomy system disks the same way
    shipped = set(re.findall(r"\$\(BUILD\)/([a-z0-9]+)\.o88",
                             make_expand("$(ALLAPPSFILES) $(SYSAPPS) "
                                         "$(STIKAPPS) $(SYSTOOLS) "
                                         "$(SYSWIMP)", mvars)))
    retired = set()
    rp = os.path.join(ROOT, "apps", "RETIRED.txt")
    if os.path.exists(rp):
        for line in read(os.path.join("apps", "RETIRED.txt")).splitlines():
            t = line.split("#", 1)[0].split()
            if len(t) == 2 and t[0] == "retired":
                retired.add(t[1])
    srcs = []
    for m in re.finditer(r"^\$\(BUILD\)/([a-z0-9]+)\.bin:([^\n]*)$", mk, re.M):
        got = re.search(r"(apps/[a-z0-9]+/[a-z0-9]+\.asm)",
                        make_expand(m.group(2), mvars))
        if got:
            srcs.append((m.group(1), got.group(1)))
    for m in re.finditer(r"CC_PACKAGE,([a-z0-9]+),([a-z0-9]+)", mk):
        srcs.append((m.group(1), "apps/%s/%s.asm" % (m.group(2), m.group(1))))
    out = {}
    for stem, src in srcs:
        if not os.path.exists(os.path.join(ROOT, src)):
            continue
        text = read(src)
        hdr = re.search(r"OS88_HEADER\s+'([^']+)'", text) \
            or re.search(r"CC_PKG_NAME\s+'([^']+)'", text)
        if hdr:
            # One source can be built under several stems (calc.bin and the
            # calcref.bin gate, notepad.bin and its small build): one row,
            # and it ships if any of them does.
            key = (hdr.group(1), src)
            # A retired package is 'retired' whatever a disk list says, which
            # is deliberate: if one reappears in ALLAPPSFILES this column goes
            # on reading 'retired' and t_retired.py is what fails. The index
            # reports the DECISION; the gate reports the disagreement.
            if src.split("/")[1] in retired:
                out[key] = "retired"
            else:
                out[key] = out.get(key) or stem in shipped
    return sorted((n, s, v) for (n, s), v in out.items())


def own_specs():
    """{NAME: 'X-SPEC'} for a package whose contract is a document of its own.

    Read out of each docs/*-SPEC.md's own H1 rather than from a table here:
    C64-SPEC and WEAVE-SPEC exist because SPEC.md is not the right home for
    them (C64-SPEC 1, WEAVE-SPEC's own preamble), and a hand-written mapping
    in a GENERATED index would be the one line in it that can go stale."""
    out = {}
    d = os.path.join(ROOT, "docs")
    for n in sorted(os.listdir(d)):
        if not n.endswith("-SPEC.md"):
            continue
        first = read("docs/" + n).split("\n")[0]
        out[n[:-3]] = first.lstrip("# ").strip()
    return out


# Where a document lives is what it IS, and that is the whole point of the
# layout: docs/ describes how the system works TODAY, docs/plans/ is work that
# is proposed or half-done, docs/plans/completed/ is the design record behind
# something that shipped, and docs/history/ is a record of a moment that has
# passed. The filename used to carry that meaning - "plan" if "PLAN" in the
# name - and it was wrong in both directions: HANDOFF-REDRAW.md is a plan with
# no PLAN in it, and KERNEL-MEMORY.md is maintained reference that happens to
# sit beside eighty design records. A reader could not tell which of the two
# any given file was, which is exactly the misleading the split exists to end.
DOC_KINDS = [
    ("docs/plans/completed/", "completed"),
    # RETIRED is the third way a plan ends, and it is not COMPLETED: the goal
    # may have been met, but not by the route the plan proposed, so reading it
    # as "how this got built" would be wrong. It is kept for what it taught -
    # its header says what actually happened. Above the docs/plans/ catch-all
    # for the same prefix-order reason as completed/.
    ("docs/plans/retired/", "retired"),
    ("docs/plans/", "plan"),
    ("docs/history/", "history"),
    # A REPORT is a measurement, not a description: true of the tree it was
    # taken on and of no other, so it neither goes stale the way `docs/` does
    # nor proposes anything the way `docs/plans/` does. It has to sit ABOVE
    # the catch-all below, which is a prefix match in order - under it, every
    # report would file itself as maintained reference.
    ("docs/reports/", "report"),
    ("docs/", "reference"),
]


def doc_files():
    """[(path, kind)] for every docs/**.md, kind taken from the DIRECTORY.

    TRACKED files, deliberately: --check runs in every `make`, so listing the
    live directory means an untracked draft parked in docs/ fails every build -
    and regenerating writes the local-only name into INDEX.md, which then fails
    --check on every other machine. A walk is the fallback for a tree without
    git (a release tarball).

    The git pathspec `docs/*.md` matches at any depth - a pathspec wildcard is
    not stopped by a `/` - so the one glob still reaches all four directories.
    Do not "fix" it to `docs/**/*.md`, which git reads as a LITERAL `**`.

    **AND IT IS DE-DUPLICATED, because `ls-files` lists a CONFLICTED path once
    per stage.** During an unresolved merge git holds three entries for a file
    with a conflict in it - base, ours, theirs - and plain `ls-files` prints
    the name three times (verified: a two-line synthetic conflict returns
    `d/x.md` three times). Regenerating the index in that state wrote
    `WRITING-TESTS.md` three times into the list and 17 where the answer is
    15, and nothing caught it: `checkdocs` compares INDEX.md against what the
    tool produces, so a wrong answer generated and committed together AGREES.
    A set is the whole fix and it costs nothing in the ordinary case."""
    try:
        names = subprocess.check_output(
            ["git", "-C", ROOT, "ls-files", "docs/*.md"],
            text=True, stderr=subprocess.DEVNULL).split("\n")
        names = sorted({n for n in names if n})
    except (OSError, subprocess.CalledProcessError):
        names = []
    if not names:
        names = []
        for base, _dirs, files in os.walk(os.path.join(ROOT, "docs")):
            rel = os.path.relpath(base, ROOT).replace(os.sep, "/")
            names += ["%s/%s" % (rel, f) for f in files if f.endswith(".md")]
    out = []
    for n in sorted(names):
        if not n.endswith(".md") or n == "docs/INDEX.md":
            continue
        for prefix, kind in DOC_KINDS:
            if n.startswith(prefix):
                out.append((n, kind))
                break
    return out


def build():
    head = spec_headings()
    slots = api_slots()
    used = set()
    L = []
    w = L.append

    w("# What os8088 already does")
    w("")
    w("**Check here before designing something.** This index answers \"is there "
      "already a way to do X\" - the question that comes before \"how does X "
      "work\", which is SPEC.md's job. Every row points at the SPEC section that "
      "documents it and the API slot or include that provides it.")
    w("")
    w("Generated by `tools/os88index.py` from `apps/os88api.inc`, `SPEC.md`, the "
      "shared includes and the Makefile. Do not edit by hand - `--check` runs in "
      "the build and fails on a stale index.")
    w("")
    w("## By subject")
    w("")

    for title, secs, prefixes in GROUPS:
        w("### %s" % title)
        w("")
        cites = []
        for sec in secs:
            if sec in head:
                cites.append("[§%s %s](../SPEC.md#%s)"
                             % (sec, head[sec], anchor(sec, head[sec])))
        if cites:
            w("Read first: " + "; ".join(cites) + ".")
            w("")
        rows = []
        for name, slot, note in slots:
            if name in used:
                continue
            short = name[len("OSAPI_"):]
            if any(short.startswith(p) or short == p for p in prefixes):
                used.add(name)
                rows.append((name, slot, note))
        if rows:
            w("| slot | call | takes |")
            w("|---|---|---|")
            for name, slot, note in rows:
                w("| `%s` | `%s` | %s |" % (slot, name, trim(note)))
        else:
            w("*%s*" % GROUP_NOTES.get(
                title, "(no dedicated slots - see the sections above)"))
        w("")

    leftover = [n for (n, _s, _c) in slots if n not in used]
    if leftover:
        # A slot no group claims would be filed under a heading nobody reads,
        # which is the drift this index exists to prevent. Name it and stop.
        raise SystemExit("os88index: no GROUPS entry claims %s - add a prefix"
                         % ", ".join(leftover))

    w("## Shared includes")
    w("")
    w("A package `%include`s these itself; they are not kernel calls. Include "
      "them at the END of the package, before `OS88_BSS`.")
    w("")
    w("| include | SPEC | what it gives you |")
    w("|---|---|---|")
    for name, sec, blurb in INCLUDES:
        w("| `apps/%s` | §%s | %s |" % (name, sec, blurb))
    w("")

    w("## Packages, and what to read them for")
    w("")
    w("The tree's own worked examples. When a convention is unclear, the "
      "shortest package that uses it is usually the fastest answer. "
      "*ships* is **retired** for a package apps/RETIRED.txt retires "
      "(SPEC.md 20.16), and otherwise whether a shipped floppy carries it (the `make allapps` "
      "payload, SPEC.md 19.10, or the system disk's `SYSTEM/` and `STIKAPPS/`); "
      "a `no` is built by its own target only.")
    w("")
    w("| package | source | SPEC | ships |")
    w("|---|---|---|---|")
    specs = own_specs()
    for name, src, ships in packages():
        sec = ""
        # a mixed-case name as it is written first: teXT is not "text"
        for num, title in sorted(head.items(), key=lambda kv: (
                name != name.upper()
                and not re.search(r"\b%s\b" % re.escape(name), kv[1]), len(kv[0]))):
            if "." in num:
                continue
            if re.search(r"\b%s\b" % re.escape(name), title, re.I):
                sec = "§%s" % num
                break
        if not sec:
            # ...then a SUBSECTION, which is where a package that shares a
            # section with its toolchain lives (CWORD is SPEC.md 73.12).
            for num, title in sorted(head.items(),
                                     key=lambda kv: len(kv[0])):
                if "." not in num:
                    continue
                if re.search(r"\b%s\b" % re.escape(name), title, re.I):
                    sec = "§%s" % num
                    break
        if not sec:
            # ...and a package whose contract is a document of its own says
            # which one, rather than an empty cell (C64-SPEC, WEAVE-SPEC).
            for doc, title in sorted(specs.items()):
                if re.search(r"\b%s\b" % re.escape(name), title, re.I):
                    sec = "`docs/%s.md`" % doc
                    break
        w("| %s | `%s` | %s | %s |"
          % (name, src, sec,
             "**retired**" if ships == "retired" else "yes" if ships else "no"))
    w("")

    w("## SPEC.md sections")
    w("")
    w("| § | subject |")
    w("|---|---|")
    for num in sorted((n for n in head if "." not in n), key=int):
        w("| %s | %s |" % (num, head[num]))
    w("")

    w("## docs/")
    w("")
    w("**The DIRECTORY says what a document is, and the filename does not.** "
      "The documents below describe how the system works TODAY - "
      "instructions, contracts and maintained reference. Everything else "
      "under `docs/` is NOT where to learn how something works, and is "
      "deliberately not listed by name: `docs/plans/` is work proposed or "
      "half-done, `docs/plans/completed/` is how something got built (never "
      "what it does now), `docs/plans/retired/` is a plan closed without its "
      "route being taken, kept for its lesson, `docs/history/` is "
      "superseded, and `docs/reports/` is a dated MEASUREMENT of one tree. SPEC.md, the files below and the "
      "code are the authority.")
    w("")
    docs = doc_files()
    refs = [n for n, k in docs if k == "reference"]
    w("*How it works today - `docs/` (%d):* " % len(refs)
      + ", ".join("[%s](%s)" % ((n[len("docs/"):],) * 2) for n in refs))
    w("")
    counts = dict((k, sum(1 for _n, kk in docs if kk == k))
                  for k in ("plan", "completed", "retired", "history", "report"))
    w("*Not reference:* %(plan)d open plans in `docs/plans/`, %(completed)d "
      "design records in `docs/plans/completed/`, %(retired)d retired plans "
      "in `docs/plans/retired/`, %(history)d superseded "
      "files in `docs/history/`, %(report)d measurements in "
      "`docs/reports/`." % counts)
    w("")
    return "\n".join(L) + "\n"


def check_misfiled():
    """A plan or handoff filed as reference is a stale document dressed as a
    current one: the directory is what tells a reader not to trust it. So a
    file directly in `docs/` whose NAME says plan or handoff fails the build -
    it belongs in docs/plans/ (open) or docs/plans/completed/ (shipped)."""
    bad = [n for n, k in doc_files() if k == "reference"
           and re.search(r"PLAN|HANDOFF", os.path.basename(n))]
    for n in bad:
        print("os88index: %s is a plan filed as reference - git mv it to "
              "docs/plans/ (open) or docs/plans/completed/ (shipped)" % n)
    return not bad


def main():
    if not check_includes():          # a stale list is a stale index, and this
        return 1                      # one is hand-written, so it is checked
    if not check_misfiled():
        return 1
    text = build()
    if "--check" in sys.argv:
        try:
            with open(OUT, encoding="utf-8") as f:
                cur = f.read()
        except FileNotFoundError:
            cur = None
        if cur != text:
            print("os88index: docs/INDEX.md is stale - run tools/os88index.py")
            return 1
        print("os88index: docs/INDEX.md is current")
        return 0
    # newline="\n": the file is LF in the tree, and Windows would otherwise
    # rewrite it CRLF and show every line as changed.
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("os88index: wrote docs/INDEX.md (%d slots, %d packages)"
          % (len(api_slots()), len(packages())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
