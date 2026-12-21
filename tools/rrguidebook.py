#!/usr/bin/env python3
"""rrguidebook.py - Regulus Run's DESIGN GUIDE: one self-contained HTML page
of the ships, weapons, utilities and parts, trade goods, factions and their
pilots, and today's perks - every word, number and picture READ OUT OF THE
GAME'S OWN SOURCES when it runs, so regenerating after a stat change is
the whole of updating it (the owner, 2026-12-09: "a .html guide to ships,
weapons, utilities, factions and their ships/pilots. Each showing their
art, stats/description").

    python3 tools/rrguidebook.py [--out FILE]      (make regulusguide:
                                                    build/regulus-guide.html)
    python3 tools/rrguidebook.py --check FILE      every table row on the page?

Host side, standard library only, nothing fetched and nothing written but
the one file. The page carries no external reference: CSS inline, every
picture a PNG data URI. Deterministic: the same tree gives the same bytes
(the only stamp is the commit it was built from).

WHERE EACH THING COMES FROM (nothing is retyped here):

  tools/rrship.py     CLASSES (the player hulls, their fits, holds, tanks),
                      WEAPONS, UTILITIES, PARTS, ITEMS, CATALOGUE (perks and
                      upgrades), PILOTS (the NEW RUN cards), ENEMY_FITS /
                      ENEMY_TIERS / ENEMY_UTIL, the shop rules (shop_weapons,
                      shop_utils, STN_NUM), the kill drop, and the station
                      detail panel's own words (UTIL_DESC, GOOD_DESC,
                      FX_WORDS, wstats, wdps) and INTENT
  tools/rrsim.py      ENEMY_SHIPS and SHIP_NAMES (every enemy and civil row),
                      enemy_tier (the danger tier's scaling)
  tools/rrfac.py      FACTIONS, relations, PILOTS, dock_faces, REHAIL
  tools/rrnav.py      LADDER (who intercepts in what), CIVIL_SHIPS, PARLEY
  tools/rrtext.py     scantext.txt's ship scans and the SHIPS topic's words
  tools/rrtalk.py     the factions' station hails and parleys (talks/)
  tools/rrface.py     the pilots' .face art and their comms lines
  tools/rrrender.py   the hulls drawn from their R3D models (models/*.rrm),
                      in the faction liveries (rrmodel.livery_map)
  tools/rrshipart.py  the hold outline the class's cells sit on
  tools/rricons.py    the item icons; tools/rrnrart.py NEW RUN's silhouettes
  tools/rrsite.py     the civil kill's standing (CIVK_REP)

Not the OS's guide pages (tools/os88guide.py, tools/guidelock.py): this is a
design reference for one game, built on demand and never shipped.
"""
import argparse
import base64
import html
import os
import re
import struct
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrsim as S          # noqa: E402
import rrship as SH        # noqa: E402
import rrfac as F          # noqa: E402
import rrface as FC        # noqa: E402
import rrtext as TX        # noqa: E402
import rrtalk as TK        # noqa: E402
import rrnav as NV         # noqa: E402
import rricons as IC       # noqa: E402
import rrnrart as NR       # noqa: E402
import rrrender as R       # noqa: E402
import rrtables as T       # noqa: E402
import rrsite as SITE      # noqa: E402
import rrshipart as SA     # noqa: E402

DEFAULT_OUT = os.path.join(ROOT, "build", "regulus-guide.html")
DASH = "-"                  # a fact the sources do not have
POSE_FRONT = (150, 14, 0)   # rrrender's contact sheet "3/4 front"
POSE_REAR = (-36, 26, 20)   # ...its "3/4 rear"
POSE_TOP = (0, 58, 0)       # rrshipart's TOP
RANGE = 2000                # half-metres: 1 km, where a ship is judged (rrprops.where)
REL_WORDS = {2: "allied", 1: "friendly", 0: "indifferent", -1: "rivals", -2: "war"}  # rrfac's comment
SLOT_WORDS = ("light", "heavy", "fast")     # rrnav LADDER's slots
BAND_WORDS = ("tiers 0-2", "tiers 3-4", "tiers 5-7")    # rrnav.LADDER_BANDS (3, 5)
THREATS = TX.THREATS


# =====================================================================
# pictures
# =====================================================================

def png_uri(rows, w, h):
    """rows: h byte strings of w RGB pixels -> a PNG data URI (zlib 9:
    deterministic)."""
    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(data).decode()


def img(uri, w, h, alt, cls="px"):
    return '<img class="%s" src="%s" width="%d" height="%d" alt="%s">' % (cls, uri, w, h, esc(alt))


def scaled(px, sx, sy):
    """px: rows of (r, g, b) -> (rows of bytes, w, h) at sx x sy."""
    rows = []
    for row in px:
        b = b"".join(bytes(c) * sx for c in row)
        rows.extend([b] * sy)
    return rows, len(px[0]) * sx, len(px) * sy


_RCACHE = {}


def render_hull(model, adapter, pose=POSE_FRONT, livery=0, r=RANGE):
    """A hull drawn by the game's reference rasteriser (rrrender, normative
    for R3D) at the adapter's own resolution, cropped to what it lit, at the
    adapter's pixel aspect (rrtables png_scale) -> an <img>."""
    key = (model, adapter, pose, livery, r)
    if key in _RCACHE:
        return _RCACHE[key]
    g = T.ADAPTERS[adapter]
    sc = {"objects": [{"model": R.model_name(model), "livery": livery, "level": 0,
                       "centre": (0, 0, r), "basis": R.euler_basis(*pose), "range": r}],
          "light": R.DEFAULT_LIGHT}
    fr = R.render(sc, g)
    b = R.bbox(fr) or (0, 0, fr.w, fr.h)
    pad = 3
    x0, y0 = max(0, b[0] - pad), max(0, b[1] - pad)
    x1, y1 = min(fr.w, b[2] + pad), min(fr.h, b[3] + pad)
    sx, sy = g["png_scale"]
    rows = R.frame_rows(fr, (x0, y0, x1 - x0, y1 - y0), (sx, sy))
    w, h = (x1 - x0) * sx, (y1 - y0) * sy
    out = img(png_uri(rows, w, h), w, h, "%s %s" % (R.model_name(model), adapter))
    _RCACHE[key] = out
    return out


def icon_img(name, scale=3, ink=(29, 29, 31), paper=(233, 231, 224)):
    """A 16 x 16 1-bit icon (rricons: the station's detail panel and NEW
    RUN's catalogue art) at an integer scale."""
    px = [[ink if b else paper for b in row] for row in IC.rows(name)]
    rows, w, h = scaled(px, scale, scale)
    return img(png_uri(rows, w, h), w, h, name, "px icon")


def bitmap_img(bm, scale, ink=(29, 29, 31), paper=(233, 231, 224), alt=""):
    px = [[ink if b else paper for b in row] for row in bm]
    rows, w, h = scaled(px, scale, scale)
    return img(png_uri(rows, w, h), w, h, alt, "px icon")


_FACES = None


def faces():
    global _FACES
    if _FACES is None:
        _FACES = FC.by_id()
    return _FACES


def portrait(pid, adp, frame="neutral", zoom=None):
    p = faces()[pid]
    zx, zy = zoom or FC.VIEWZOOM[FC.ADP[adp]["grid"]]
    rgb = FC.to_rgb(adp, FC.frame_pixels(p, adp, frame))
    rows, w, h = scaled(rgb, zx, zy)
    return img(png_uri(rows, w, h), w, h, "%s %s %s" % (F.PILOTS[pid]["name"], adp, frame))


def hold_outline(cname, mask):
    """The class's hull outline with its cells framed (rrshipart's hold
    picture, the art the hold masks were proved on), CGA/VGA's grid area at
    its own (5, 6) aspect."""
    cls = next((c for c in SA.CLASSES if c[0] == cname), None)
    if cls is None:
        return ""
    cells = [(b % SH.LAT_W, b // SH.LAT_W) for b in range(SH.CELLS) if mask >> b & 1]
    try:
        rows, w, h = SA.hold_picture(cls, "planar16", cells)
    except Exception:           # a mask no layout proves: no picture
        return ""
    return img(png_uri(rows, w, h), w, h, cname + " hold outline")


# =====================================================================
# text helpers
# =====================================================================

def esc(s):
    return html.escape(str(s), quote=True)


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


def aid(kind, name):
    return "%s-%s" % (kind, slug(name))


def link(kind, name, text=None):
    return '<a href="#%s">%s</a>' % (aid(kind, name), esc(text if text is not None else name))


def kv_table(rows, cls="kv"):
    out = ['<table class="%s">' % cls]
    for k, v in rows:
        out.append("<tr><th>%s</th><td>%s</td></tr>" % (esc(k), v if isinstance(v, Raw) else esc(v)))
    out.append("</table>")
    return "".join(out)


class Raw(str):
    """Already-HTML text (kv_table does not escape it)."""


def grid_table(head, rows, cls="grid"):
    out = ['<table class="%s"><thead><tr>' % cls]
    out += ["<th>%s</th>" % esc(h) for h in head]
    out.append("</tr></thead><tbody>")
    for r in rows:
        out.append("<tr>" + "".join("<td>%s</td>" % (c if isinstance(c, Raw) else esc(c)) for c in r) + "</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def gametext(s):
    return '<p class="game">%s</p>' % esc(s)


def tenths(v):
    return "%d.%d" % (v // 10, v % 10)


def talk_text(b):
    """A talk's stored bytes with its tokens spelled as the source does."""
    inv = {v: k for k, v in TK.TOKSRC.items()}
    out = []
    for c in b:
        if c in inv:
            out.append(inv[c])
        elif c == TK.T_SVC:
            out.append("[SERVICES]")
        else:
            out.append(chr(c))
    return "".join(out)


# =====================================================================
# the facts, gathered once
# =====================================================================

def model_row():
    """model id -> enemy/civil row (rrsim.SHIP_NAMES' index)"""
    return {S.ENEMY_SHIPS[n]["model"]: i for i, n in enumerate(S.SHIP_NAMES)}


def scans():
    return {e["name"]: e for e in TX.ship_entries()}


def topic_ships():
    t = TX.load_topic("SHIPS")
    return {(e["kname"], e["id"]): e for e in t["entries"] if "kname" in e}


def weapon_name(wid):
    return SH.WEAPONS[wid]["name"] if 0 < wid < SH.W_N else DASH


def ladder_of_row():
    """row -> [(faction, band, slot, livery)] every LADDER cell naming it"""
    out = {}
    for f, bands in NV.LADDER.items():
        for b, cells in enumerate(bands):
            for s, pair in enumerate(cells):
                for v in sorted(set(pair)):
                    out.setdefault(v & 0x7F, []).append((f, b, s, bool(v & S.SPAWN_LIV)))
    return out


def civil_of_row():
    """row -> [(faction, fights, livery)] (rrnav.CIVIL_SHIPS)"""
    out = {}
    for f, hs in NV.CIVIL_SHIPS.items():
        for h in sorted(set(hs)):
            nm = h.split()[0]
            out.setdefault(S.SHIP_NAMES.index(nm.rstrip("+")), []).append(
                (f, h.endswith(" F"), nm.endswith("+")))
    return out


def weapon_sources():
    """wid -> dict(start=[class], enemies=[(row, from tier)], drop=[...])"""
    src = {w: dict(start=[], enemies=[]) for w in range(1, SH.W_N)}
    for c in SH.CLASSES:
        for f in c["fit"]:
            if f and f[0]:
                src[f[0]]["start"].append(c["name"])
        for u in c["util"]:
            if u and SH.UTILITIES[u]["weapon"]:
                src[SH.UTILITIES[u]["weapon"]]["start"].append(c["name"] + " (its " + SH.UTILITIES[u]["name"] + ")")
    for e in range(len(S.SHIP_NAMES)):
        seen = {}
        for t in range(SH.TIER_MAX + 1):
            for wid, _o, _r in SH.enemy_fit(e, t):
                seen.setdefault(wid, t)
        for wid, t in seen.items():
            src[wid]["enemies"].append((e, t))
    return src


def shop_tier_w(wid):
    for t in range(SH.TIER_MAX + 1):
        if wid in SH.shop_weapons(t):
            return t
    return None


def shop_tier_u(uid):
    for t in range(SH.TIER_MAX + 1):
        if uid in SH.shop_utils(t):
            return t
    return None


def rr_abi():
    try:
        m = re.search(r"^RR_ABI\s+equ\s+(\d+)", open(os.path.join(ROOT, "apps", "regulus", "rrabi.inc")).read(), re.M)
        return m.group(1) if m else DASH
    except OSError:
        return DASH


def commit():
    try:
        h = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], capture_output=True, text=True,
                           check=True).stdout.strip()
        d = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True).stdout.strip()
        return h + (" (with uncommitted changes)" if d else "")
    except Exception:
        return "unknown"


# =====================================================================
# the sections
# =====================================================================

def weapon_line(rec):
    """an engine record's numbers, as the station panel converts them"""
    k = rec["kind"] & S.WK_MASK
    kind = {S.WK_BEAM: "beam", S.WK_BOLT: "bolt", S.WK_MSL: "missile"}.get(k, "none")
    rate = 364 // rec["cool"] if rec["cool"] else 0
    return "%s: dmg %d, cool %d (%s/s), energy %d, range %d, speed %d%s" % (
        kind, rec["dmg"], rec["cool"], tenths(rate), rec["energy"], rec["range"], rec["speed"],
        (", rack %d" % rec["ammo"]) if rec.get("ammo") else "")


def split_words(split):
    if not split:
        return "x1 vs shields, x1 vs hull (split 0)"
    s, h = 8 + S._snib(split >> 4), 8 + S._snib(split & 15)
    return "x%d/8 vs shields, x%d/8 vs hull (split %02Xh)" % (s, h, split)


def class_card(k, sc, top, lrow, crow, hide):
    c = SH.CLASSES[k]
    name = c["name"]
    if ("ship", name) in hide:
        return ""
    t = top.get(("CLASS", k), {})
    out = ['<section class="entry" id="%s">' % aid("ship", name)]
    sil = bitmap_img(NR.ship_bitmap(k), 3, alt=name + " silhouette")
    out.append('<h3>%s <span class="sil">%s</span> <span class="tag">%s</span></h3>'
               % (esc(name), sil, esc(c["role"])))
    if t:
        out.append('<p class="sub">%s</p>' % esc(t.get("sub") or DASH))
        for p in t.get("paras", []):
            if p:
                out.append(gametext(p))
    out.append(gametext(SH.INTENT[k]) if k < len(SH.INTENT) else "")
    out.append('<div class="art">')
    out.append('<figure>%s<figcaption>VGA, 3/4 front, 1 km</figcaption></figure>' % render_hull(c["model"], "planar16"))
    out.append('<figure>%s<figcaption>VGA, 3/4 rear</figcaption></figure>' % render_hull(c["model"], "planar16", POSE_REAR))
    out.append("</div>")
    out.append('<details><summary>CGA and Hercules</summary><div class="art">'
               '<figure>%s<figcaption>CGA</figcaption></figure><figure>%s<figcaption>Hercules</figcaption>'
               '</figure></div></details>' % (render_hull(c["model"], "cga"), render_hull(c["model"], "herc")))
    # the stats
    d = SH.derive_fields(k)
    bars = SH.bars(k)
    hull_row = crow.get(c["model"])
    stats = [
        ("unlock (CROWNS)", c["unlock"] or "free (starter)"),
        ("hull_max", c["hull_max"]), ("shield_max", c["shield_max"]), ("shield_delay (ticks)", c["shield_delay"]),
        ("armour", c["armour"]), ("plant", c["plant"]), ("energy_max", c["energy_max"]),
        ("speed_max", "%d (%d M/S)" % (c["speed_max"], (c["speed_max"] * 7 // 400) * 5)),
        ("rev_max", c["rev_max"]), ("accel", c["accel"]),
        ("turn_rate / turn_k", "%d / %d" % (c["turn_rate"], c["turn_k"])),
        ("drive (jump spool)", c["drive"]), ("mass (t)", c["mass"]),
        ("hit_radius / bump", "%d / %d" % (c["hit_radius"], c["bump"])),
        ("flares", c["flares"]), ("dmg_bonus (/256)", c["dmg_bonus"]),
        ("jump tank / subspace tank", "%d / %d units" % (c["jtank"], c["stank"])),
        ("mounts", ", ".join("%s %s" % (SH.PS_NAMES[n], SH.SZ_NAMES[s]) for n, s in enumerate(c["mounts"]))),
        ("utility slots", c["uslots"]),
        ("large hull (THISTLE)", "yes" if c["large"] else "no"),
        ("sensor (extra lanes)", c["sensor"]), ("salvage (/256)", c["salvage"]),
        ("PANNIER cells", bin(SH.PANNIER_PMASK[k]).count("1")),     # (19.4.1)
    ]
    out.append('<div class="cols"><div>')
    out.append("<h4>Stats (rrship.CLASSES)</h4>" + kv_table(stats))
    out.append("</div><div>")
    bl = ("SPEED", "TURN", "SHIELD", "HULL", "ARMOUR", "POWER", "DRIVE", "HOLD")
    out.append("<h4>Ship-select bars (rrship.bars, 0-8)</h4>")
    out.append('<table class="bars">' + "".join(
        '<tr><th>%s</th><td><span class="bar" style="width:%dpx"></span> %d</td></tr>' % (n, v * 12, v)
        for n, v in zip(bl, bars)) + "</table>")
    # default loadout
    out.append("<h4>Default loadout</h4>")
    rows = []
    for n, f in enumerate(c["fit"]):
        if f is None or not f[0]:
            rows.append((SH.PS_NAMES[n] + " (" + SH.SZ_NAMES[c["mounts"][n]] + ")", "empty", DASH, DASH))
            continue
        wid, ups, rack = f
        tag = SH._ups_tag(ups)
        w = d["w"][n]
        rk = SH.WEAPONS[wid]["rack"] if rack is None else rack
        rows.append((SH.PS_NAMES[n] + " (" + SH.SZ_NAMES[c["mounts"][n]] + ")",
                     Raw(link("weapon", SH.WEAPONS[wid]["name"]) + (" " + esc(tag) if tag else "")),
                     "dmg %d, cool %d, range %d" % (w["dmg"], w["cool"], w["range"]),
                     ("%d + reserve %d" % (rk, SH.reserve(wid, ups, rk))) if rk else "energy"))
    for u_i, u in enumerate(c["util"][:c["uslots"]]):
        rows.append(("UTILITY %d" % (u_i + 1), Raw(link("util", SH.UTILITIES[u]["name"])) if u else "empty",
                     DASH, DASH))
    out.append(grid_table(("slot", "fitted", "as derived (derive_fields)", "rounds"), rows))
    out.append("</div></div>")
    # the hold
    pop = bin(c["mask"]).count("1")
    out.append("<h4>Hold: %d cells on the 8 x 4 lattice (mask %08Xh)</h4>" % (pop, c["mask"]))
    out.append('<div class="art">')
    out.append(hold_grid(c["mask"]))
    ho = hold_outline(name, c["mask"])
    if ho:
        out.append('<details><summary>hold outline (VGA grid area, as the station draws it)</summary>%s</details>' % ho)
    out.append("</div>")
    # who flies it
    fly = []
    if hull_row is not None:
        fly.append("Its hull flies as the enemy row " + link("hull", S.SHIP_NAMES[hull_row]) + ".")
    out.append("<h4>Who flies it</h4><p>The player. %s</p>" % " ".join(fly))
    out.append("</section>")
    return "".join(out)


def hold_grid(mask, extra=0):
    cells = []
    for r in range(SH.LAT_H):
        for c in range(SH.LAT_W):
            on = mask >> (r * SH.LAT_W + c) & 1
            cells.append('<span class="cell%s"></span>' % (" on" if on else ""))
    return '<div class="hold">%s</div>' % "".join(cells)


def hull_card(e, sc, lrow, crow_civ, hide):
    name = S.SHIP_NAMES[e]
    if ("hull", name) in hide:
        return ""
    d = S.ENEMY_SHIPS[name]
    civil = e >= S.CIVIL_FIRST
    blk = sc.get(name.upper())
    f = dict(blk["fields"]) if blk else {}
    lv = blk.get("live", {}) if blk else {}
    out = ['<section class="entry" id="%s">' % aid("hull", name)]
    out.append('<h3>%s <span class="tag">%s</span> <span class="tag">row %d, model %d</span></h3>'
               % (esc(name.upper()), "CIVIL" if civil else "ENEMY", e, d["model"]))
    player = [c["name"] for c in SH.CLASSES if c["model"] == d["model"]]
    if player:
        out.append("<p>The hull of the player class %s.</p>" % ", ".join(link("ship", p) for p in player))
    out.append('<p class="sub">%s</p>' % esc(f.get("class", DASH)))
    out.append(gametext(blk["para"]) if blk and blk["para"] else "<p>Scan text: %s</p>" % DASH)
    out.append('<div class="art"><figure>%s<figcaption>VGA, as authored, 1 km</figcaption></figure>'
               '<figure>%s<figcaption>VGA, 3/4 rear</figcaption></figure></div>'
               % (render_hull(d["model"], "planar16"), render_hull(d["model"], "planar16", POSE_REAR)))
    out.append('<details><summary>CGA and Hercules</summary><div class="art">'
               '<figure>%s<figcaption>CGA</figcaption></figure><figure>%s<figcaption>Hercules</figcaption>'
               '</figure></div></details>' % (render_hull(d["model"], "cga"), render_hull(d["model"], "herc")))
    thr = TX.threat_bands(blk) if blk else None
    stats = [
        ("hull_max / shield_max", "%d / %d" % (d["hull_max"], d["shield_max"])),
        ("shield_delay", d["shield_delay"]), ("armour", d.get("armour", 0)), ("plant", d["plant"]),
        ("energy_max", d["energy_max"]),
        ("speed_max", "%d (%s)" % (d["speed_max"], TX.ship_speed(e))),
        ("rev_max / accel", "%d / %d" % (d["rev_max"], d["accel"])),
        ("turn_rate / turn_k / duty", "%d / %d / %02Xh" % (d["turn_rate"], d["turn_k"], d.get("turn_duty", 0))),
        ("hit_radius / bump", "%d / %d" % (d["hit_radius"], d["bump"])),
        ("flares", d["flares"]),
        ("AI profile", "%d (the %s's)" % (d["profile"], S.SHIP_NAMES[d["profile"]])),
        ("scantext faction (live in game)", f.get("faction", DASH) if not lv.get("faction") else lv["faction"]),
        ("scan: pilot", lv.get("pilot", DASH)),
        ("threat by band (0-2, 3-4, 5-7)", ", ".join(THREATS[t] for t in thr) if thr else DASH),
    ]
    if civil:
        stats[-1] = ("threat", TX.CIVIL_THREAT)
    out.append('<div class="cols"><div><h4>Stats at tier 0 (rrsim.ENEMY_SHIPS)</h4>' + kv_table(stats) + "</div><div>")
    # mounts at tier 0 and the tier swaps
    rows = []
    for n, (wid, _o, _rk) in enumerate(SH.ENEMY_FITS[e]):
        rec = SH.enemy_rec(e, n)
        rows.append((SH.PS_NAMES[n], Raw(link("weapon", SH.WEAPONS[wid]["name"])), weapon_line(rec)))
    out.append("<h4>Mounts at tier 0 (rrship.ENEMY_FITS, tuned)</h4>"
               + grid_table(("mount", "weapon", "engine record"), rows))
    if SH.ENEMY_TIERS[e]:
        rows = []
        for t, n, (wid, o, rk) in SH.ENEMY_TIERS[e]:
            rows.append(("tier %d+" % t, SH.PS_NAMES[n], Raw(link("weapon", SH.WEAPONS[wid]["name"])),
                         weapon_line(SH.weapon_rec(wid, over=o, rack=rk))))
        out.append("<h4>Replaced from a danger tier (ENEMY_TIERS)</h4>"
                   + grid_table(("from", "mount", "weapon", "engine record"), rows))
    if e in SH.ENEMY_UTIL:
        t, k = SH.ENEMY_UTIL[e]
        un = next((u["name"] for u in SH.UTILITIES[1:] if u["tick"] == k), str(k))
        out.append("<p>Active utility from tier %d: %s (ENEMY_UTIL).</p>" % (t, link("util", un)))
    # the tier scaling
    rows = []
    for t in range(SH.TIER_MAX + 1):
        q = S.enemy_tier(d, t)
        dm = S.enemy_tier(dict(d, w=SH.enemy_trecs(e, t)), t)["w"]
        # (RR_SIMVER 74, REGULUS-SPEC 26.16: the tier scales each HIT, the
        # 1/64ths carried - a mount's damage a hit on the average, rrsim.tier_hit)
        rows.append((t, q["hull_max"], q["shield_max"], q["armour"],
                     " / ".join("%.2f" % (w["dmg"] * S.TIER_SCALE[t][2] / 64.0) for w in dm)))
    out.append("<details><summary>By danger tier (rrsim.enemy_tier, tier_hit)</summary>"
               + grid_table(("tier", "hull", "shield", "armour", "mount damage a hit"), rows)
               + "</details>")
    out.append("</div></div>")
    # who flies it
    fl = []
    for f_, b, s, liv in lrow.get(e, []):
        fl.append("%s, %s slot, %s%s" % (link("faction", F.FACTIONS[f_]["word"], F.FACTIONS[f_]["name"]),
                                         SLOT_WORDS[s], BAND_WORDS[b], " (in its livery)" if liv else ""))
    for f_, fights, liv in crow_civ.get(e, []):
        fl.append("%s civil ship%s%s" % (link("faction", F.FACTIONS[f_]["word"], F.FACTIONS[f_]["name"]),
                                          " (fights back)" if fights else " (flees)", " (in its livery)" if liv else ""))
    out.append("<h4>Who flies it (rrnav.LADDER, CIVIL_SHIPS)</h4>")
    out.append("<ul>%s</ul>" % "".join("<li>%s</li>" % x for x in fl) if fl else "<p>%s - no ladder cell or civil "
               "table names it.</p>" % DASH)
    out.append("</section>")
    return "".join(out)


def ships_section(hide):
    sc = scans()
    top = topic_ships()
    lrow = ladder_of_row()
    crow = model_row()
    civ = civil_of_row()
    out = ['<h2 id="ships">1. Ships</h2>']
    out.append("<p>Every hull is drawn by the game's own reference rasteriser (tools/rrrender.py, "
               "normative for R3D) from its model source, at the adapter's resolution and pixel aspect. "
               "Speeds in M/S are the scan's rule (speed_max x 7 / 400, to 5).</p>")
    out.append('<h3 class="group" id="ships-player">1.1 Player classes (%d)</h3>' % SH.CLASS_N)
    for k in range(SH.CLASS_N):
        out.append(class_card(k, sc, top, lrow, crow, hide))
    out.append('<h3 class="group" id="ships-enemy">1.2 Enemy and civil hulls (%d)</h3>' % len(S.SHIP_NAMES))
    out.append("<p>Rows 0-%d are enemies, %d up civil traffic (rrsim.SHIP_NAMES). The tier rule: hull and "
               "shield v + (v x tier) / 8, mount damage d + (d x tier) / 16, armour + 8 a tier.</p>"
               % (S.ENEMY_N - 1, S.CIVIL_FIRST))
    for e in range(len(S.SHIP_NAMES)):
        out.append(hull_card(e, sc, lrow, civ, hide))
    return "".join(out)


def weapon_card(wid, src, hide):
    r = SH.WEAPONS[wid]
    if ("weapon", r["name"]) in hide:
        return ""
    rec = r["rec"]
    fx = (rec["kind"] & S.WK_FXMASK) >> S.WK_FXSH
    fxw = SH.FX_WORDS.get((r["form"] == SH.WT_MSL, fx), "")
    out = ['<section class="entry" id="%s">' % aid("weapon", r["name"])]
    iname = IC.ORDER[IC.ICON_WFORM + r["form"]]
    out.append('<h3>%s %s <span class="tag">%s</span> <span class="tag">%s %s</span></h3>'
               % (icon_img(iname), esc(r["name"]), esc(r["label"]), SH.WT_NAMES[r["form"]],
                  SH.SZ_NAMES[r["size"]]))
    if fxw:
        out.append(gametext(fxw))
    flags = [n for b, n in ((SH.WF_GAUGE, "GAUGE (at most one fitted)"), (SH.WF_RARE, "RARE (never sold)"),
                            (SH.WF_LOOT, "LOOT (never in a shop)"), (SH.WF_LARGE, "LARGE hulls only"))
             if r["flags"] & b]
    if r["form"] == SH.WT_AUTO:
        flags.append("AUTO: no mount takes it; it is the " + link("util", "THISTLE") + " utility's")
    if flags:
        out.append('<p class="note">%s</p>' % "; ".join(flags))
    rows = []
    if r["form"] != SH.WT_AUTO:
        dmg, rt, rg, sp, en = SH.wstats(wid)
        rows += [("damage", dmg), ("rate", tenths(rt) + " /s"), ("DPS", tenths(SH.wdps(wid))),
                 ("range", tenths(rg) + " km"), ("speed", ("%d m/s" % sp) if sp else "instant hit"),
                 ("energy a shot", en or "none")]
    rows += [("record: dmg / cool / energy", "%d / %d / %d" % (rec["dmg"], rec["cool"], rec["energy"])),
             ("record: range / speed / life", "%d / %d / %d" % (rec["range"], rec["speed"], rec["life"])),
             ("record: lead / area / pierce", "%d / %d / %d" % (rec["lead"], rec["area"], rec["pierce"])),
             ("split", split_words(rec["split"])),
             ("rack / reserve racks", ("%d / %d (reserve %d rounds)" % (r["rack"], r["racks"], SH.reserve(wid)))
              if r["rack"] else "on energy"),
             ("round price (CR)", r["rnd"] or DASH),
             ("mass in the hold (t)", r["mass"]), ("base value (CR)", r["value"] or DASH),
             ("shop tier", r["tier"])]
    out.append('<div class="cols"><div><h4>Stats (rrship.WEAPONS)</h4>' + kv_table(rows) + "</div><div>")
    ups = [SH.UP_NAMES[u] for u in range(1, len(SH.UP_NAMES)) if SH.up_fits(wid, u)]
    out.append("<h4>Upgrades it takes</h4><p>%s</p>" % (esc(", ".join(ups)) if ups else DASH))
    s = src[wid]
    got = []
    st = shop_tier_w(wid)
    if st is not None:
        got.append("Sold: in the shop pool of stations of danger tier %d and up." % st)
    elif r["form"] == SH.WT_AUTO:
        got.append("Not sold as a weapon.")
    else:
        got.append("Not sold.")
    if s["start"]:
        got.append("Start loadout: " + ", ".join(link("ship", x.split(" ")[0], x) for x in s["start"]) + ".")
    if s["enemies"]:
        got.append("Flown by enemies (a kill may drop it): " + ", ".join(
            "%s%s" % (link("hull", S.SHIP_NAMES[e]), (" from tier %d" % t) if t else "") for e, t in s["enemies"]) + ".")
    if wid == SH.W_SCEPTRE:
        got.append("Any kill at tier %d or more: 1 in 32 (rrship.kill_drop)." % SH.SCEPTRE_TIER)
    if wid in SH.RARE_DROP:             # (19.10.3.3, RR_SIMVER 85) rare loot
        got.append("RARE LOOT: any kill at tier %d or more, 1 in %d (rrship.kill_drop, 19.10.3.3)."
                   % (SH.RARE_TIER, 32 * (SH.RARE_MASK + 1) * len(SH.RARE_DROP)))
    if wid == SH.W_LODESTONE:
        got.append("No reserve: its rack takes a round back at each jump between systems (12.7.11.2).")
    if not st and not s["start"] and not s["enemies"] and wid != SH.W_SCEPTRE and wid not in SH.RARE_DROP:
        got.append("No shop, loadout or drop in today's tables gives it.")
    out.append("<h4>Where it comes from</h4>" + "".join("<p>%s</p>" % g for g in got))
    out.append("</div></div></section>")
    return "".join(out)


def weapons_section(hide):
    src = weapon_sources()
    out = ['<h2 id="weapons">2. Weapons (%d)</h2>' % (SH.W_N - 1)]
    out.append("<p>The station panel's numbers (rrship.wstats, wdps): a tick is 1/36.4 s, a range unit "
               "128 hu, a hu half a metre. The description line is the panel's own word for the weapon's "
               "effect (FX_WORDS); the game has no other weapon text. A station asks base value x its "
               "tier's level (%s%%) +- %d%%; it pays %d%% of its own price.</p>"
               % ("-".join(str(v) for v in (SH.STN_NUM["level"][0], SH.STN_NUM["level"][-1])),
                  SH.STN_NUM["vary"], SH.STN_NUM["sell"]))
    rows = []
    for wid in range(1, SH.W_N):
        r = SH.WEAPONS[wid]
        if ("weapon", r["name"]) in hide:
            continue
        if r["form"] != SH.WT_AUTO:
            dmg, rt, rg, sp, en = SH.wstats(wid)
            rows.append((Raw(link("weapon", r["name"])), SH.WT_NAMES[r["form"]], SH.SZ_NAMES[r["size"]], dmg,
                         tenths(rt), tenths(SH.wdps(wid)), tenths(rg), sp or "hit", en or "-",
                         r["rack"] or "-", r["mass"], r["value"] or "-"))
        else:
            rows.append((Raw(link("weapon", r["name"])), "AUTO", SH.SZ_NAMES[r["size"]]) + (DASH,) * 7
                        + (r["mass"], r["value"]))
    out.append(grid_table(("weapon", "form", "size", "dmg", "rate/s", "DPS", "km", "m/s", "nrg", "rack", "t",
                           "CR"), rows, "grid compact"))
    for wid in range(1, SH.W_N):
        out.append(weapon_card(wid, src, hide))
    return "".join(out)


def util_card(uid, hide):
    u = SH.UTILITIES[uid]
    if ("util", u["name"]) in hide:
        return ""
    it = SH.util_item(uid)
    out = ['<section class="entry" id="%s">' % aid("util", u["name"])]
    out.append('<h3>%s %s <span class="tag">%s</span> <span class="tag">%s %s</span></h3>'
               % (icon_img(IC.ORDER[SH.ITEMS[it]["glyph"]]), esc(u["name"]), esc(u["label"]),
                  SH.UM_NAMES[u["mode"]], SH.SZ_NAMES[u["size"]]))
    d = SH.UTIL_DESC.get(uid)
    if d:
        out.append(gametext(" / ".join(x for x in d if x)))
    notes = [n for b, n in ((SH.UF_LARGE, "LARGE hulls only"), (SH.UF_LATER, "LATER: not sold"),
                            (SH.UF_ONCE, "ONCE: spent by its use"), (SH.UF_LOOT, "LOOT: never in a shop"))
             if u["flags"] & b]
    if notes:
        out.append('<p class="note">%s</p>' % "; ".join(notes))
    rows = [("mode", SH.UM_NAMES[u["mode"]]), ("tick kind", u["tick"] or "none (a derive or out-of-tick term)"),
            ("terms", ", ".join("%s %s" % (k, v) for k, v in sorted(u["terms"].items())) or DASH),
            ("mass (t)", u["mass"]), ("base value (CR)", u["value"]), ("shop tier", u["tier"])]
    if u["weapon"]:
        rows.append(("its weapon", Raw(link("weapon", SH.WEAPONS[u["weapon"]]["name"]))))
    out.append('<div class="cols"><div><h4>Stats (rrship.UTILITIES)</h4>' + kv_table(rows) + "</div><div>")
    got = []
    st = shop_tier_u(uid)
    got.append("Sold: in the shop pool of stations of danger tier %d and up." % st if st is not None else "Not sold.")
    stock = [c["name"] for c in SH.CLASSES if uid in c["util"]]
    if stock:
        got.append("Stock on: " + ", ".join(link("ship", n) for n in stock) + ".")
    perks = [e["name"] for e in SH.CATALOGUE if e["kind"] == SH.CK_PERK and e["op"] == SH.OP_UTIL and e["arg"] == uid]
    if perks:
        got.append("Perk: " + ", ".join(link("perk", p) for p in perks) + ".")
    pil = [p["name"] for p in SH.PILOTS if p["op"] == SH.OP_UTIL and p["arg"] == uid]
    if pil:
        got.append("Pilot's start: " + ", ".join(link("pilot", F.PILOTS[F.pilot_id(p)]["face"], p) for p in pil) + ".")
    en = [S.SHIP_NAMES[e] for e, (t, k) in sorted(SH.ENEMY_UTIL.items()) if k and k == u["tick"]]
    if en:
        got.append("Enemies carry it, and a kill may drop it (rrship.kill_things, 19.10.3.1): "
                   + ", ".join(link("hull", n) for n in en) + ".")
    if st is None and not stock and not perks and not pil and not en:
        got.append("No shop, stock, perk, pilot or drop in today's tables gives it.")
    out.append("<h4>Where it comes from</h4>" + "".join("<p>%s</p>" % g for g in got))
    out.append("</div></div></section>")
    return "".join(out)


def utils_section(hide):
    out = ['<h2 id="utilities">3. Utilities and parts</h2>']
    out.append('<h3 class="group" id="utils">3.1 Utilities (%d)</h3>' % (SH.U_N - 1))
    out.append("<p>The description is the station detail panel's (rrship.UTIL_DESC). A utility sits in a "
               "utility slot and has no upgrades.</p>")
    rows = []
    for uid in range(1, SH.U_N):
        u = SH.UTILITIES[uid]
        if ("util", u["name"]) in hide:
            continue
        flags = "/".join(n for b, n in ((SH.UF_LARGE, "LARGE"), (SH.UF_LATER, "LATER"), (SH.UF_ONCE, "ONCE"),
                                        (SH.UF_LOOT, "LOOT")) if u["flags"] & b)
        rows.append((Raw(link("util", u["name"])), SH.UM_NAMES[u["mode"]], SH.SZ_NAMES[u["size"]], u["mass"],
                     u["value"], u["tier"], flags or ""))
    out.append(grid_table(("utility", "mode", "size", "t", "CR", "tier", "flags"), rows, "grid compact"))
    for uid in range(1, SH.U_N):
        out.append(util_card(uid, hide))
    out.append('<h3 class="group" id="parts">3.2 Parts (%d)</h3>' % (SH.PART_N - 1))
    out.append("<p>A part fills one of the PLANT, DRIVE, ARMOUR and SHIELD slots (rrship.PARTS); 0 is the "
               "class's stock. No station stocks parts (rrship.station_rec: goods, weapons, utilities); "
               "talks give and sell them, and a station's OUTFIT FITS one from the hold into its own slot "
               "(REGULUS-SPEC 19.18.5.1), the part it replaces to the hold. "
               "The game has no description text for parts.</p>")
    rows = []
    for pid in range(1, SH.PART_N):
        p = SH.PARTS[pid]
        if ("part", p["name"]) in hide:
            continue
        it = SH.ITEMS[SH.part_item(pid)]
        eff = ", ".join("%s %s" % (k, v) for k, v in sorted(p.items()) if k not in ("name", "slot", "mass", "value"))
        rows.append((Raw('<span id="%s">%s %s</span>' % (aid("part", p["name"]), icon_img("part", 2), esc(p["name"]))),
                     it["label"], SH.PS_NAMES[p["slot"]], eff, p["mass"], p["value"]))
    out.append(grid_table(("part", "label", "slot", "effect", "t", "CR"), rows))
    return "".join(out)


def items_section(hide):
    out = ['<h2 id="items">5. Trade goods and cargo</h2>']
    out.append("<p>rrship.ITEMS' goods and cargo (weapons, utilities and parts are items too, above). A TRADE "
               "GOOD is an item with ITF_GOODS (a flag: what a talk's takecargo takes). The line is the station "
               "panel's (GOOD_DESC; the five goods more say, docked, MADE HERE or WANTED HERE). Markets stock %s, "
               "each by a draw (STN_NUM goods %d/256); a kill's pod holds one of KILL_ITEMS (%s) when it drops no "
               "weapon - a CIVIL ship's one of CIVIL_KILL_ITEMS (%s), %d unit(s) more, and its faction's "
               "standing %d less - enough kills and its stations bar you (REGULUS-SPEC 22.15.8). The five goods more (REGULUS-SPEC 19.18.16) are priced %d%% under the level where a "
               "station makes one and %d%% over it where one is wanted.</p>"
               % (", ".join(SH.ITEMS[i]["name"] for i in SH.MKT_GOODS), SH.STN_NUM["goods"],
                  ", ".join(SH.ITEMS[i]["name"] for i in SH.KILL_ITEMS),
                  ", ".join(SH.ITEMS[i]["name"] for i in SH.CIVIL_KILL_ITEMS), SH.CIVIL_MORE,
                  SITE.CIVK_REP, SH.STN_NUM["g2bias"],
                  SH.STN_NUM["g2bias"]))
    import rrgal as G_
    kinds = {G_.M_STATION: "HIGHDOCK", G_.M_HUB: "trade hubs", G_.M_SPINDLE: "ports",
             G_.M_REFINERY: "works", G_.M_BASTION: "forts"}

    def where(ws):
        return ", ".join(kinds[SH._GM[w]] if isinstance(w, str) else F.FACTIONS[w]["word"] for w in ws)
    g2 = {it: (where(m), where(w)) for it, m, w in SH.STN_GOODS2}
    rows = []
    for i in range(1, SH.ITEM_N):
        it = SH.ITEMS[i]
        if it["flags"] & (SH.ITF_PART | SH.ITF_WEAPON | SH.ITF_UTIL):
            continue
        if ("item", it["name"]) in hide:
            continue
        kw = next((t for f_, t in SH.GOOD_WORD if it["flags"] & f_), "TRADE GOOD")
        rows.append((Raw('<span id="%s">%s %s</span>' % (aid("item", it["name"]), icon_img(IC.ORDER[it["glyph"]], 2),
                                                         esc(it["name"]))),
                     it["label"], kw if SH.is_goods(i) or kw != "TRADE GOOD" else "CARGO",
                     SH.GOOD_DESC.get(i, "docked: MADE HERE / WANTED HERE" if i in g2 else DASH), it["mass"], it["stack"], it["value"] or DASH,
                     "yes" if i in SH.MKT_GOODS else "no", g2.get(i, (DASH, DASH))[0], g2.get(i, (DASH, DASH))[1]))
    out.append(grid_table(("item", "label", "kind", "panel line", "t a unit", "stack", "base CR", "market",
                           "made at (cheap)", "wanted at (dear)"), rows))
    return "".join(out)


def relation_matrix():
    fs = list(range(1, F.F_N))
    out = ['<table class="rel"><thead><tr><th></th>']
    out += ['<th>%s</th>' % esc(F.FACTIONS[f]["word"]) for f in fs]
    out.append("</tr></thead><tbody>")
    for a in fs:
        out.append('<tr><th>%s</th>' % esc(F.FACTIONS[a]["word"]))
        for b in fs:
            v = F.relation(a, b)
            out.append('<td class="r%s">%s</td>' % (str(v).replace("-", "m"), "-" if a == b else esc(REL_WORDS[v])))
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def pilot_card(pid, hide):
    p = F.PILOTS[pid]
    if ("pilot", p["face"]) in hide:
        return ""
    player = pid >= F.P_PLAYER0
    out = ['<div class="pilot" id="%s">' % aid("pilot", p["face"])]
    out.append('<div class="faces"><figure>%s<figcaption>VGA / EGA</figcaption></figure>'
               '<div class="mono"><figure>%s<figcaption>CGA</figcaption></figure>'
               '<figure>%s<figcaption>Hercules</figcaption></figure></div></div>'
               % (portrait(pid, "p16", zoom=(10, 12)), portrait(pid, "cga"), portrait(pid, "herc", zoom=(2, 3))))
    out.append('<div class="pinfo"><h4>%s <span class="tag">%s</span> <span class="tag">id %d</span></h4>'
               % (esc(p["name"]), "player pilot" if player else "enemy pilot", pid))
    if player:
        card = SH.PILOTS[pid - F.P_PLAYER0]
        eff = {SH.OP_NONE: DASH, SH.OP_CREDITS: "+%d credits" % card["arg"],
               SH.OP_JTANK: "jump tank level %d" % card["arg"],
               SH.OP_UTIL: "starts with " + link("util", SH.UTILITIES[card["arg"]]["name"]) if card["op"] == SH.OP_UTIL
               else "", SH.OP_PSLOT: "perk slots %d" % card["arg"], SH.OP_CLASS: "class %d" % card["arg"],
               SH.OP_CHART: "the ORG's map: every system one lane on charted (its facts and markets, 25.2.1)"}
        rows = [("card title", card["title"]), ("starting difference", Raw(eff.get(card["op"], DASH))),
                ("background", SH.BACKGROUNDS[card["bg"]]["name"] if card["bg"] is not None else DASH),
                ("unlock", "met in a run (META bg_unlocked)")]
        out.append(kv_table(rows))
        if card["story"]:
            out.append(gametext(" ".join(card["story"])))
    lines = FC.comms().get(FC.voice_of(pid), [])
    if lines:
        out.append("<details open><summary>comms lines (%d, art/comms.txt)</summary>" % len(lines))
        out.append(grid_table(("trigger", "line"), [(t, s) for t, s in lines], "grid compact"))
        out.append("</details>")
    else:
        out.append("<p>comms lines: %s</p>" % DASH)
    out.append("<details><summary>all eight frames (VGA)</summary><div class=\"frames\">%s</div></details>"
               % "".join("<figure>%s<figcaption>%s</figcaption></figure>" % (portrait(pid, "p16", f, (3, 4)), f)
                         for f in FC.FRAMES))
    out.append("</div></div>")
    return "".join(out)


def faction_card(f, hide):
    fa = F.FACTIONS[f]
    if ("faction", fa["word"]) in hide:
        return ""
    out = ['<section class="entry" id="%s">' % aid("faction", fa["word"])]
    out.append('<h3>%s <span class="tag">%s</span> <span class="tag">id %d</span></h3>'
               % (esc(fa["name"]), esc(fa["word"]), f))
    talks = {t["name"]: t for t in TK.load()}
    st = talks.get(fa["stn"]) if fa["stn"] else None
    if st:
        hails = [n for n in st["nodes"] if n["name"].startswith("HAIL")]
        out.append("<h4>Station hails (talks, %s)</h4>" % esc(fa["stn"]))
        for n in hails:
            out.append('<p class="game"><b>%s</b> %s</p>' % (esc(n["name"]), esc(" / ".join(
                talk_text(pp) for pp in n["paras"] if pp))))
    out.append("<h4>Re-hail (rrfac.REHAIL)</h4>" + gametext(F.REHAIL.get(f, DASH)))
    par = talks.get(fa["par"]) if fa["par"] else None
    if par and par["nodes"]:
        n0 = par["nodes"][0]
        out.append("<h4>Parley opener (%s, node %s)</h4>" % (esc(fa["par"]), esc(n0["name"])) + gametext(
            " / ".join(talk_text(pp) for pp in n0["paras"] if pp)))
    rows = [("station talk / parley talk", "%s / %s" % (fa["stn"] or DASH, fa["par"] or DASH)),
            ("station model", fa["station"] and R.model_name(fa["station"]) or "by the station's word"),
            ("civil traffic", "yes" if fa["civil"] else "no"),
            ("parleys", "light and fast interceptors, about %d in 256 (rrnav.PARLEY)" % NV.PARLEY_ODDS
             if f in NV.PARLEY else "no")]
    out.append(kv_table(rows))
    # the ships
    out.append("<h4>Interceptors (rrnav.LADDER: slot x tier band, two candidates each)</h4>")
    rows = []
    for b in range(3):
        cells = []
        for s in range(3):
            cells.append(Raw(", ".join(
                link("hull", S.SHIP_NAMES[v & 0x7F]) + ("<sup>L</sup>" if v & S.SPAWN_LIV else "")
                for v in NV.LADDER[f][b][s])))
        rows.append((BAND_WORDS[b],) + tuple(cells))
    out.append(grid_table(("band",) + SLOT_WORDS, rows) + '<p class="note"><sup>L</sup> flown in the faction\'s '
               "livery.</p>")
    hs = sorted({v for b in NV.LADDER[f] for c in b for v in c}, key=lambda v: (v & 0x7F, v))
    civ = []
    for h in NV.CIVIL_SHIPS.get(f, ()):
        nm = h.split()[0]
        v = S.SHIP_NAMES.index(nm.rstrip("+")) | (S.SPAWN_LIV if nm.endswith("+") else 0)
        if v not in civ:
            civ.append(v)
    out.append('<div class="art">')
    for v in hs:
        e = v & 0x7F
        out.append("<figure>%s<figcaption>%s%s</figcaption></figure>" % (
            render_hull(S.ENEMY_SHIPS[S.SHIP_NAMES[e]]["model"], "planar16", livery=f if v & S.SPAWN_LIV else 0, r=6000),
            link("hull", S.SHIP_NAMES[e], S.SHIP_NAMES[e].upper()), " (livery)" if v & S.SPAWN_LIV else ""))
    out.append("</div>")
    out.append("<h4>Civil ships (rrnav.CIVIL_SHIPS)</h4><p>%s</p>" % ", ".join(
        "%s%s%s" % (link("hull", S.SHIP_NAMES[v & 0x7F]), " (livery)" if v & S.SPAWN_LIV else "",
                    " (fights back)" if any(h.split()[0].rstrip("+") == S.SHIP_NAMES[v & 0x7F] and h.endswith(" F")
                                            for h in NV.CIVIL_SHIPS[f]) else "") for v in civ))
    # pilots
    dock = F.dock_faces(f)
    out.append("<h4>Pilots</h4><p>Dockmasters at its stations show: %s (rrfac.dock_faces).</p>" % (
        ", ".join(link("pilot", F.PILOTS[i]["face"], F.PILOTS[i]["name"]) for i in dock) or DASH))
    for pid in range(1, F.P_N + 1):
        if F.PILOTS[pid]["fac"] == f:
            out.append(pilot_card(pid, hide))
    out.append("</section>")
    return "".join(out)


def factions_section(hide):
    out = ['<h2 id="factions">4. Factions (%d) and pilots (%d)</h2>' % (F.F_N - 1, F.P_N)]
    out.append("<p>The game has no blurb for a faction: what it says of itself is its station hails, its "
               "re-hail and its parley (shown). Relations (rrfac, nothing reads them yet):</p>")
    out.append(relation_matrix())
    for f in range(1, F.F_N):
        out.append(faction_card(f, hide))
    rest = [pid for pid in range(1, F.P_N + 1) if not 0 < F.PILOTS[pid]["fac"] < F.F_N]
    if rest:
        out.append('<section class="entry" id="faction-none"><h3>No faction</h3>')
        for pid in rest:
            out.append(pilot_card(pid, hide))
        out.append("</section>")
    return "".join(out)


def perks_section(hide):
    out = ['<h2 id="perks">6. Perks and upgrades <span class="tag proto">PROTOTYPE</span></h2>']
    out.append("<p>The Crown Exchange's catalogue as it is today (rrship.CATALOGUE): every name, price and "
               "effect but the classes' unlock prices is a placeholder in the source.</p>")
    for kind, title in ((SH.CK_SHIP, "Ships"), (SH.CK_PERK, "Perks"), (SH.CK_UPG, "Upgrades")):
        rows = []
        for i in SH.cat_page(kind):
            e = SH.CATALOGUE[i]
            if ("perk", e["name"]) in hide:
                continue
            ic = icon_img(e["icon"], 2) if e["icon"] in NR.ICONS else ""
            if kind == SH.CK_SHIP:
                ic = bitmap_img(NR.ship_bitmap(e["arg"]), 2, alt=e["name"])
            nm = link("ship", e["name"]) if kind == SH.CK_SHIP else esc(e["name"])
            rows.append((Raw('<span id="%s">%s %s</span>' % (aid("perk", e["name"]), ic, nm)), e["price"],
                         Raw(esc(SH.OP_NAMES[e["op"]]) + " " + (link("util", SH.UTILITIES[e["arg"]]["name"])
                                                               if e["op"] == SH.OP_UTIL else esc(e["arg"]))),
                         e["pre"] or "", " ".join(x for x in e["desc"] if x) or DASH))
        out.append("<h3 class=\"group\">%s</h3>" % title + grid_table(
            ("entry", "CROWNS", "effect (op arg)", "needs", "text"), rows))
    return "".join(out)


CSS = """
:root{--ink:#1d1d1f;--mute:#5d5d66;--line:#d6d3ca;--paper:#f7f6f2;--card:#fff;--acc:#2b4f7a;--dark:#24242b}
*{box-sizing:border-box}
body{margin:0;font:15px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--ink);background:var(--paper)}
nav{position:fixed;top:0;left:0;bottom:0;width:230px;overflow-y:auto;padding:16px 12px;border-right:1px solid var(--line);background:#efede7;font-size:13px}
nav a{display:block;color:var(--ink);text-decoration:none;padding:1px 4px;border-radius:3px}
nav a:hover{background:#e0ddd4}
nav .l1{font-weight:600;margin-top:10px}
nav .l2{padding-left:14px;color:var(--mute)}
main{margin-left:230px;padding:24px 32px 60px;max-width:1240px}
h1{margin:0 0 4px;font-size:26px}
h2{margin:40px 0 12px;padding-top:8px;border-top:2px solid var(--acc);font-size:22px}
h3{margin:0 0 6px;font-size:18px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
h3.group{margin:28px 0 10px;color:var(--acc)}
h4{margin:14px 0 6px;font-size:14px;color:var(--acc)}
a{color:var(--acc)}
.entry{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:14px 16px;margin:14px 0;scroll-margin-top:12px}
.pilot{display:flex;gap:16px;border-top:1px solid var(--line);padding-top:12px;margin-top:12px;scroll-margin-top:12px}
.tag{font-size:12px;font-weight:500;color:var(--mute);border:1px solid var(--line);border-radius:3px;padding:0 5px}
.tag.proto{color:#8a4b00;border-color:#d9b27c}
.sub{margin:0 0 4px;color:var(--mute);font-size:13px;letter-spacing:.03em}
p.game{font-family:ui-monospace,"Cascadia Mono",Menlo,monospace;font-size:13px;background:#f1efe8;border-left:3px solid var(--line);padding:4px 8px;margin:4px 0}
.note{font-size:13px;color:#7a3e00}
.art{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end;margin:8px 0}
figure{margin:0;display:inline-flex;flex-direction:column;align-items:flex-start;gap:2px}
figcaption{font-size:11px;color:var(--mute)}
img.px{image-rendering:pixelated;image-rendering:crisp-edges;display:block;max-width:none}
.art img.px,.faces img.px{background:#000;border:1px solid var(--dark)}
img.icon{display:inline-block;vertical-align:middle;border:1px solid var(--line)}
.sil img.icon{border:0}
details{margin:6px 0}
summary{cursor:pointer;font-size:13px;color:var(--acc)}
.cols{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.3fr);gap:20px}
table{border-collapse:collapse;font-size:13px}
table.kv th{text-align:left;font-weight:500;color:var(--mute);padding:2px 12px 2px 0;vertical-align:top;white-space:nowrap}
table.kv td{padding:2px 0;font-variant-numeric:tabular-nums}
table.grid{width:100%;margin:6px 0}
table.grid th{text-align:left;border-bottom:1px solid var(--ink);padding:3px 8px 3px 0;font-weight:600}
table.grid td{border-bottom:1px solid var(--line);padding:3px 8px 3px 0;vertical-align:top;font-variant-numeric:tabular-nums}
table.compact td,table.compact th{padding-right:6px}
table.bars th{text-align:left;font-weight:500;color:var(--mute);padding-right:8px;font-size:12px}
.bar{display:inline-block;height:9px;background:var(--acc);vertical-align:middle}
.hold{display:grid;grid-template-columns:repeat(8,26px);grid-auto-rows:20px;gap:2px;padding:4px;background:var(--dark);border-radius:3px;width:max-content}
.hold .cell{background:#3a3a44}
.hold .cell.on{background:#8fb3d9;outline:1px solid #e6eef7}
table.rel td,table.rel th{border:1px solid var(--line);padding:4px 8px;text-align:center}
table.rel thead th,table.rel tbody th{background:#efede7;font-weight:600}
td.r2{background:#cfe3cf}td.r1{background:#e3efe0}td.r0{background:#f4f3ee}td.rm1{background:#f3e2cf}td.rm2{background:#ecc7c2}
.faces{display:flex;gap:8px;align-items:flex-start}
.faces .mono{display:flex;flex-direction:column;gap:8px}
.pinfo{flex:1;min-width:0}
.frames{display:flex;gap:6px;flex-wrap:wrap}
footer{margin-top:40px;padding-top:10px;border-top:1px solid var(--line);color:var(--mute);font-size:12px}
.lede{color:var(--mute);margin:0 0 16px}
@media (max-width:900px){nav{display:none}main{margin-left:0}.cols{grid-template-columns:1fr}}
"""


def toc(hide):
    t = ['<nav><b>Regulus Run guide</b>']
    t.append('<a class="l1" href="#ships">1. Ships</a><a class="l2" href="#ships-player">Player classes</a>')
    for c in SH.CLASSES:
        t.append('<a class="l2" href="#%s">&nbsp;&nbsp;%s</a>' % (aid("ship", c["name"]), esc(c["name"])))
    t.append('<a class="l2" href="#ships-enemy">Enemy and civil hulls</a>')
    for n in S.SHIP_NAMES:
        t.append('<a class="l2" href="#%s">&nbsp;&nbsp;%s</a>' % (aid("hull", n), esc(n.upper())))
    t.append('<a class="l1" href="#weapons">2. Weapons</a>')
    for w in SH.WEAPONS[1:]:
        t.append('<a class="l2" href="#%s">%s</a>' % (aid("weapon", w["name"]), esc(w["name"])))
    t.append('<a class="l1" href="#utilities">3. Utilities and parts</a>')
    for u in SH.UTILITIES[1:]:
        t.append('<a class="l2" href="#%s">%s</a>' % (aid("util", u["name"]), esc(u["name"])))
    t.append('<a class="l2" href="#parts">Parts</a>')
    t.append('<a class="l1" href="#factions">4. Factions and pilots</a>')
    for f in F.FACTIONS[1:]:
        t.append('<a class="l2" href="#%s">%s</a>' % (aid("faction", f["word"]), esc(f["name"])))
    t.append('<a class="l1" href="#items">5. Trade goods</a>')
    t.append('<a class="l1" href="#perks">6. Perks (prototype)</a>')
    t.append("</nav>")
    return "".join(t)


def build(hide=()):
    """The page, as one string. `hide`: (kind, name) entries left out - the
    unit row's red arm, never the page's own use."""
    hide = set(hide)
    c = commit()
    body = [
        "<h1>Regulus Run - ships, arms and factions</h1>",
        '<p class="lede">A design reference generated from the game\'s own tables, text and art. Every number '
        "is the source's at the commit below; most are marked PROPOSED for balance there. A '-' is a fact the "
        "sources do not have.</p>",
        ships_section(hide), weapons_section(hide), utils_section(hide), factions_section(hide),
        items_section(hide), perks_section(hide),
        "<footer>Generated from commit %s - RR_ABI %s, RR_SIMVER %d. generated by tools/rrguidebook.py - do not "
        "edit.</footer>" % (esc(c), esc(rr_abi()), S.RR_SIMVER),
    ]
    return ("<!DOCTYPE html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<meta name=\"generator\" content=\"tools/rrguidebook.py\">"
            "<title>Regulus Run guide</title><style>%s</style></head><body>%s<main>%s</main></body></html>\n"
            % (CSS, toc(hide), "".join(body)))


# =====================================================================
# the check: every source row on the page
# =====================================================================

def expected():
    """(kind, name) of every row the page must carry, read from the tables
    themselves."""
    out = [("ship", c["name"]) for c in SH.CLASSES]
    out += [("hull", n) for n in S.SHIP_NAMES]
    out += [("weapon", w["name"]) for w in SH.WEAPONS[1:]]
    out += [("util", u["name"]) for u in SH.UTILITIES[1:]]
    out += [("part", p["name"]) for p in SH.PARTS[1:]]
    out += [("faction", f["word"]) for f in F.FACTIONS[1:]]
    out += [("pilot", p["face"]) for p in F.PILOTS[1:]]
    out += [("item", it["name"]) for it in SH.ITEMS[1:]
            if not it["flags"] & (SH.ITF_PART | SH.ITF_WEAPON | SH.ITF_UTIL)]
    out += [("perk", e["name"]) for e in SH.CATALOGUE]
    return out


def missing(page):
    """[(kind, name)] of expected() rows with no anchor on the page"""
    ids = set(re.findall(r'\sid="([^"]+)"', page))
    return [(k, n) for k, n in expected() if aid(k, n) not in ids]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--check", metavar="FILE", help="report table rows the page lacks")
    a = ap.parse_args()
    if a.check:
        miss = missing(open(a.check, encoding="utf-8").read())
        for k, n in miss:
            print("missing: %s %s" % (k, n))
        print("%d of %d rows on the page" % (len(expected()) - len(miss), len(expected())))
        return 1 if miss else 0
    page = build()
    miss = missing(page)
    if miss:
        raise SystemExit("rrguidebook: the page lacks %s" % ", ".join("%s %s" % m for m in miss))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print("rrguidebook: %s, %d bytes, %d rows" % (a.out, len(page.encode()), len(expected())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
