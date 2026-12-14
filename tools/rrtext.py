#!/usr/bin/env python3
"""rrtext.py - Regulus Run's PANEL TEXT: apps/regulus/art/scantext.txt
converted into the TEXT part the spine reads into MODELS at the door
(REGULUS-SPEC 17.12, 17.13; Wave N6). Deterministic; standard
library only.

    python3 tools/rrtext.py --emit DIR      DIR/rrtext.bin (the part) and
                                            DIR/rrtext.inc (NAV's equates)
    python3 tools/rrtext.py --emit DIR --part text|topics   one half only
                                            (the Makefile's two rules)
    python3 tools/rrtext.py --selfcheck     parse, limits, pack, unpack, compare

THE PART (little-endian, offsets from its start; it lies at MODELS:0):

    0  'RRT', db 1          magic, version
    4  dw size
    6  db entries, db 0
    8  entries x (db kind, db id, dw offset)   the index, looked up by
                            (kind, id): TK_POI 1 (id: the POI's index in the
                            system record), TK_SHIP 2 (RRMDL_*), TK_HAIL 3 (a
                            station's hail: its POI), TK_PIRATE 4 (id 0)
    an ENTRY:
       db pic               RRSP_PIC: 0 nothing, 1 a model, 2 a planet, 3 a
                            portrait (NAV decides a scan's from the POI's kind
                            and the ship's model; a hail's is here)
       db picid             a portrait: the ART's side (0 own, 1 the target's)
       the TITLE, NUL-terminated
       fields: db key (TF_*), the value NUL-terminated (<= 40) ...; db 0
       the PARAGRAPH, NUL-terminated (<= 240)
       options: db 80h | n (1..4), the label NUL-terminated, db the OUTCOME
                (TO_*) ...; db 0

Nothing here is wrapped: the drawer wraps to its own box. RANGE, DANGER, HULL
and SHIELD are LIVE (NAV works them out where you are) and are dropped.

THE TOPICS (REGULUS-SPEC 19.11, Wave H3): every text beyond flight's is a
TOPIC part, one a subject, out of apps/regulus/art/topics/<name>.txt, read
by the spine at a door into MODELS' TOPIC WINDOW when a mode row names it
(19.13). Unlike the TEXT part a topic is WRAPPED HERE, on the host, to the
two widths its file names (a 40-cell card's box and Hercules' wider one):
a paragraph is stored once with a line-length list for each width.

    python3 tools/rrtext.py --emit DIR      also DIR/rrtopic<n>.bin (a part
                                            each, by id) and DIR/rrtopic.inc
    python3 tools/rrtext.py --topic NAME    a topic's entries, wrapped both ways

A TOPIC PART (little-endian, offsets from its start):

    0  'RRK', db 1          magic, version
    4  dw size
    6  db entries, db the topic's id (TOPICS: 1 TUTOR, 2 STORY, 3 SHIPS,
       4 STATION)
    8  db the NARROW width, db the WIDE width, dw 0
   12  entries x (db kind, db id, dw offset)   the index (kinds: TOPICS')
    an ENTRY:
       db pic, db picid     as the TEXT part's (3 a portrait, picid its side)
       the TITLE, NUL-terminated (<= 36)
       the SUB line, NUL-terminated (<= 36; may be empty)
       db paragraphs, then each: the text NUL-terminated (<= 400), db n and
          n x db a NARROW line's length, db m and m x db a WIDE line's.
          A line is the next `length` characters; one space after it, if
          there is one, is the break and is skipped. An empty paragraph is
          a blank line (one line of length 0 in each form)
       options: db 80h | n (1..4), the label NUL-terminated, db the OUTCOME
                (TOPIC_OUTCOMES) ...; db 0

{NAME} in a topic's text is a KEY's name out of keys(): THE ONE TABLE of
key names - the held keys read out of the spine's own rr_keys (a key moved
there moves here), the typed ones out of apps/regulus/rrkeys.inc, the
scancodes SHL, SCR and STN compare (REGULUS-SPEC 19.12.2) - so a typed key
moved there moves here too.
"""
import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrnav as N  # noqa: E402

TEXTFILE = os.path.join(ROOT, "apps", "regulus", "art", "scantext.txt")
MAGIC = b"RRT\x01"
TK_POI, TK_SHIP, TK_HAIL, TK_PIRATE, TK_TPL = 1, 2, 3, 4, 5   # 5: 18.9's
TK_POD = 6              # a CARGO POD's scan (RR_ABI 73, 19.10): id 0, one entry
TK_FIELD = 7            # a DEBRIS FIELD's scan (17.12.5): id 0, one entry
# field keys, in the order a panel shows them; LIVE ones NAV makes (the
# labels: rrtext.inc's nv_tlab, by key)
FIELDS = ["kind", "faction", "class", "pilot", "services", "weapons", "speed",
          "threat", "range", "danger", "hull", "shield",
          "orbit", "size", "leadsto", "transit", "planets",    # 13-17: 18.9's
          "cargo",                                              # 18: a pod's stacks
          "loads", "scrap",                                     # 19-20: a field's (17.12.5)
          "fuel"]               # 21: a station's FUEL (F1, rrgal.TF) - it was
                                # key 18, CARGO's, so every station's scan said
                                # CARGO JUMP + SUB (found on the map's short scan)
LABELS = ["KIND", "FACTION", "CLASS", "PILOT", "SERVICES", "WEAPONS", "SPEED",
          "THREAT", "RANGE", "DANGER", "HULL", "SHIELD",
          "ORBIT", "SIZE", "LEADS TO", "TRANSIT", "PLANETS", "CARGO",
          "LOADS", "SCRAP", "FUEL"]
LIVE = ("range", "danger", "hull", "shield", "cargo", "loads", "scrap")
# THE POD's scan (H6, REGULUS-SPEC 19.10): built in, not in scantext.txt (the
# prototype's file); its CARGO lines are LIVE - SCR makes one a stack
POD_ENTRY = dict(type="pod", name="CARGO POD", fields=[], opts=[], pilot=None,
                 para="A SEALED CARGO POD. FLY INTO IT SLOWLY TO TAKE IT INTO THE HOLD.")
# THE DEBRIS FIELD's scan (17.12.5): built in as the pod's; its LOADS and
# SCRAP are LIVE (SCR's nv_flive, rrship.field_scan)
FIELD_ENTRY = dict(type="field", name="DEBRIS", fields=[], opts=[], pilot=None,
                   para="THE WRECKAGE OF A SHIP. WHAT IS LEFT OF IT CAN BE SALVAGED FOR SCRAP.")
TF = {k: i + 1 for i, k in enumerate(FIELDS)}
OUTCOMES = ["CLOSE", "DOCK", "PAY"]
# THE HULLS WITH A SCAN (RR_ABI 102, REGULUS-SPEC 19.11.3; 19.11.4): EVERY
# row a spawn record can name - rrsim.SHIP_NAMES, the sixteen enemies and the
# six civil rows - by its MODEL (RRMDL_* 0-2, the PROPS ids 30-48). DERIVED
# from rrsim, so a row added there without its `ship` block fails selfcheck
# (and t_regulus_text): a hull met with no scan answers NO REPLY to S
SHIPS = {n.upper(): N.S.ENEMY_SHIPS[n]['model'] for n in N.S.SHIP_NAMES}
SHIP_ROW = {n.upper(): i for i, n in enumerate(N.S.SHIP_NAMES)}
SHIP_LIVE = ("faction", "pilot", "weapons", "threat")  # LIVE in a ship's
                                # scan (SCR's nv_live: 102 the faction, 19.11.4
                                # the rest); the block's lines are checked, not
                                # packed
THREATS = ("LOW", "MODERATE", "HIGH", "SEVERE")     # SCR's nv_s_low.. in order
CIVIL_THREAT = "NONE - CIVIL"   # (RR_ABI 116, 22.15.6) ...and nv_s_civ after them
PILOT_REMOTE = "REMOTE"         # a ship block's `pilot`: a DRONE (19.11.4)
LIVE_MAX = 128                  # SCR's nv_lvb: the live fields' bytes at most
PILOT_SIDE = {"VANCE": 0, "KRAG": 1}                    # the ART's sides
PIC_NONE, PIC_MODEL, PIC_PLANET, PIC_FACE = 0, 1, 2, 3
MAXVAL, MAXPARA, MAXOPT = 40, 240, 4
MAXSIZE = 3840          # MODELS' first bytes, the TEXT's: SIZED TO WHAT IT HOLDS
                        # (REGULUS-SPEC 11.6.4, 2.5; the size pass: 5,632 until,
                        # 1,792 of them never written). Everything above is laid
                        # from it - the ship scan's copy, NAV's expansion buffer,
                        # the topic window and NAV's save-under (rrnavp.inc
                        # NVP_SAVE: RRT_SHIPBUF + 1536) - so a TEXT that grows
                        # grows this, and rrabi.inc's RRP_OFF by the same
                        # (regulus.asm fails the assembly until it does)
SHIPBUF = MAXSIZE       # MODELS: where a ship's scan is copied out of the
SHIPROOM = 1344         # store (RR_ABI 102, 19.11.3), up to the expander's buffer
EXPBUF = SHIPBUF + SHIPROOM     # MODELS: where a generated POI's entry is
                                # expanded (192 bytes, to NVP_SAVE)

# --- THE TOPICS (REGULUS-SPEC 19.11) ----------------------------------------
TOPICDIR = os.path.join(ROOT, "apps", "regulus", "art", "topics")
SPINE = os.path.join(ROOT, "apps", "regulus", "regulus.asm")
KEYSINC = os.path.join(ROOT, "apps", "regulus", "rrkeys.inc")
TOPIC_MAGIC = b"RRK\x01"
TOPIC_HEAD = 12
TOPICS = {"TUTOR": (1, ["PAGE"]), "STORY": (2, ["NODE"]),  # NODE: rrtalk.py's          # id, kinds
          "SHIPS": (3, ["STORE", "CLASS", "PILOT", "PERKS", "SEED",
                        "SCAN"]),       # SCAN: a hull's scan, the TEXT part's
                                        # entry form (RR_ABI 102, 19.11.3)
          "STATION": (4, ["GREET", "STUB"]),
          "HAILS": (5, ["NODE"]), "PARLEY": (6, ["NODE"]),
          "SIDE": (7, ["NODE"])}        # (28.11.12, 28.12.6) the back rooms,
                                        # CUSTOMS, the settlements (HAILS full)     # NODE: rrtalk.py's (REGULUS-SPEC 21.3:
                                        # the stations' hails; the parleys -
                                        # two topics, one outgrew 8704 bytes)
TALK_TOPICS = ("STORY", "HAILS", "PARLEY", "SIDE")      # the topics whose entries are talks' NODES
TOPIC_ORDER = sorted(TOPICS, key=lambda t: TOPICS[t][0])           # the parts'
TOPIC_OUTCOMES = ["CLOSE", "NEXT"]
TOPIC_WIN = MAXSIZE + 512   # MODELS: the window's first byte (the console form's
TOPIC_MAX = 8704        # save-under's region): a topic's bytes at most - the
TOPIC_ROOM = TOPIC_MAX  # window, to RRP_OFF (13,056; 14,848 until the size pass: REGULUS-SPEC 11.6.4, RR_ABI
                        # 120; it was 16,384 less op_into's 1,536 of room, when
                        # a topic was read into the window as a part)
# THE PACKED STORE (REGULUS-SPEC 19.11.5, RR_ABI 119): every topic is kept in
# the store as an 'RRZ' record - its 'RRK' bytes LZB-packed - and unpacked
# into the window at its open; UNPACKED are the topics read BY ENTRY out of
# the store (RRSV_TENTRY: SHIPS, SCR's scans), kept whole
UNPACKED = ()           # ("SHIPS" until the size pass: its SCANs are ENTRY_PACKED)
# THE ENTRY TABLE (19.11.5.2, the size pass): a topic whose KIND is read BY
# ENTRY (RRSV_TENTRY: SHIPS' SCANs, SCR's scans) keeps that kind out of its
# window form and stores each such entry PACKED in a table after its record,
# THE TEXT the dictionary - unpacked into MODELS at RRT_SHIPBUF, the TEXT's
# end, the one place a caller asks for one
ENTRY_PACKED = {"SHIPS": "SCAN"}
RRZ_MAGIC = b"RRZ\x01"
RRZ_HEAD = 12           # 'RRZ',1, dw record (its entry table too), db codec, db
                        # id, dw raw size, dw the stream's bytes (the size pass)
RRZ_LZB = 2             # the codec byte: os88lz's LZB (rr_unlzb, rrunpk.inc) WITH
                        # THE TEXT AS ITS DICTIONARY (19.11.5.1, the size pass;
                        # 1 until, a stream of its own): the window is unpacked
                        # at RRK_WIN with the TEXT below it in MODELS, so a
                        # match may reach back into the TEXT - never into the
                        # bytes between its end and the window (the scan
                        # buffer's: pack_record proves it, two fillers)
MAXTITLE, MAXPTEXT = 36, 400
NR_LINES = 3            # the NEW RUN pages' body lines (SHIPS: rrtitle.newrun_rows)

# THE KEYS: a key's name is its set-1 scancode's - a held key's read out of
# rr_keys (RRKEY scancode, RRIN_bit; a pair of bits reads 'A AND Z', two
# keys on one bit 'CTRL OR X'), a typed key's out of rrkeys.inc (RRKY_<NAME>
# equ scancode; RRKY_<NAME>_2 a second key, 'F1/H') - REGULUS-SPEC 19.12.2
SCAN_NAME = {0x50: "DOWN", 0x48: "UP", 0x4B: "LEFT", 0x4D: "RIGHT", 0x39: "SPACE",
             0x1D: "CTRL", 0x0F: "TAB", 0x1C: "ENTER", 0x01: "ESC"}
SCAN_NAME.update({0x10 + i: c for i, c in enumerate("QWERTYUIOP")})
SCAN_NAME.update({0x1E + i: c for i, c in enumerate("ASDFGHJKL")})
SCAN_NAME.update({0x2C + i: c for i, c in enumerate("ZXCVBNM")})
SCAN_NAME.update({0x02 + i: c for i, c in enumerate("1234567890")})
SCAN_NAME.update({0x3B + i: "F%d" % (i + 1) for i in range(10)})
HELD = {"PITCH": ("PITCH_DN", "PITCH_UP"), "YAW": ("YAW_L", "YAW_R"),
        "ROLL": ("ROLL_L", "ROLL_R"), "THRUST": ("THR_UP", "THR_DN"),
        "FIRE1": ("FIRE1",), "FIRE2": ("FIRE2",), "NEXT": ("NEXT",),
        "FLARE": ("FLARE",), "NAV": ("NAV",), "JUMP": ("JUMP",), "ACT": ("ACT",),
        "BURN": ("BURN",)}
# the typed keys the code does not compare out of rrkeys.inc (Esc is every
# screen's grammar; Shift+F10 the spine's own, never queued)
FIXED = {"QUIT": "ESC", "DEBUG": "SHIFT+F10"}
# THE THROTTLE'S TWO SETTINGS (19.12.1): held keys in no input bit, read out
# of the spine's RRK_STOP and RRK_FULL lines as rr_keys is
SETTINGS = {"STOP": "RRK_STOP", "FULL": "RRK_FULL"}


def spine_keys(path=SPINE):
    """rr_keys as the spine assembles it: [(scancode, RRIN name)]"""
    out = []
    for line in open(path):
        m = re.match(r"\s*RRKEY\s+(0x[0-9A-Fa-f]+|\d+)\s*,\s*RRIN_(\w+)", line)
        if m:
            out.append((int(m.group(1), 0), m.group(2)))
    return out


def typed_keys(path=KEYSINC):
    """rrkeys.inc as the modules assemble it: {NAME: [scancode, ...]} - a
    command's keys in order, RRKY_<NAME>_2 the second"""
    out = {}
    for line in open(path):
        m = re.match(r"\s*RRKY_([A-Z0-9]+)(_2)?\s+equ\s+([0-9A-Fa-f]+)h\b", line)
        if m:
            out.setdefault(m.group(1), []).append(int(m.group(3), 16))
    return out


def typed():
    """{NAME: the words a topic shows for a typed key}: 'F1/H' for two"""
    out = {k: "/".join(SCAN_NAME[sc] for sc in scs) for k, scs in typed_keys().items()}
    out.update(FIXED)
    return out


def spine_settings(path=SPINE):
    """the spine's RRK_* settings keys: {RRK name: scancode}"""
    out = {}
    for line in open(path):
        m = re.match(r"\s*(RRK_\w+)\s+equ\s+(0x[0-9A-Fa-f]+|\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2), 0)
    return out


def keys():
    """{NAME: the words a topic shows for it}"""
    by = {}
    for sc, bit in spine_keys():
        by.setdefault(bit, []).append(SCAN_NAME[sc])
    out = {}
    for name, bits in HELD.items():
        if len(bits) == 2:
            out[name] = "%s AND %s" % (by[bits[0]][0], by[bits[1]][0])
            out[name + "/"] = "%s/%s" % (by[bits[0]][0], by[bits[1]][0])
        else:
            out[name] = " OR ".join(by[bits[0]])
            out[name + "/"] = "/".join(by[bits[0]])
    sk = spine_settings()
    for name, rrk in SETTINGS.items():
        out[name] = out[name + "/"] = SCAN_NAME[sk[rrk]]
    t = typed()
    out.update(t)
    out.update({k + "/": v for k, v in t.items()})
    return out


def wrap(text, width):
    """-> the line lengths: greedy at spaces; a word past the width is split"""
    if not text:
        return [0]
    out, pos, n = [], 0, len(text)
    while pos < n:
        if n - pos <= width:
            out.append(n - pos)
            break
        cut = text.rfind(" ", pos, pos + width + 1)
        if cut <= pos:
            out.append(width)
            pos += width
        else:
            out.append(cut - pos)
            pos = cut + 1
    return out


def lines_of(text, lens):
    """the lines a length list makes of a paragraph (the guest's walk)"""
    out, pos = [], 0
    for k in lens:
        out.append(text[pos:pos + k])
        pos += k
        if pos < len(text) and text[pos] == " ":
            pos += 1
    assert pos == len(text), "a length list that does not cover its paragraph"
    return out


def load_topic(name):
    path = os.path.join(TOPICDIR, name.lower() + ".txt")
    kinds = TOPICS[name][1]
    K = keys()
    t = dict(name=name, widths=None, entries=[])
    cur = None
    for n, raw in enumerate(open(path), 1):
        line = raw.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        key, _, val = line.partition(" ")
        val = val.strip()

        def bad(why):
            raise SystemExit("%s:%d: %s" % (path, n, why))
        if key == "topic":
            if val != name:
                bad("the file is topic %s" % name)
            continue
        if key == "width":
            t["widths"] = tuple(int(v) for v in val.split())
            if len(t["widths"]) != 2 or not all(16 <= w <= 90 for w in t["widths"]):
                bad("width NARROW WIDE, each 16..90")
            continue
        if key == "entry":
            kn, _, i = val.partition(" ")
            if kn not in kinds:
                bad("topic %s has no kind %r (%s)" % (name, kn, ", ".join(kinds)))
            cur = dict(kind=kinds.index(kn) + 1, kname=kn, id=int(i), title="", sub="",
                       paras=[""], opts=[], pic=PIC_NONE, picid=0, lists={}, forced={},
                       keys={})
            if not 0 <= cur["id"] < 256:
                bad("an id is a byte")
            if any((e["kind"], e["id"]) == (cur["kind"], cur["id"]) for e in t["entries"]):
                bad("entry %s %s twice" % (kn, i))
            t["entries"].append(cur)
            continue
        if cur is None:
            bad("a key outside an entry")
        for k, v in K.items():
            val = val.replace("{%s}" % k, v)
        if "{" in val or "}" in val:
            bad("a {KEY} that keys() has not got: %r" % val)
        chk = val.replace("|", " ") if key == "ctl" else val     # (a list's bar)
        if key != "pic" and [c for c in chk if not 32 <= ord(c) < 96]:
            bad("a character with no glyph in %r" % val)
        if key in ("title", "sub"):
            if len(val) > MAXTITLE:
                bad("a %s past %d" % (key, MAXTITLE))
            cur[key] = val
        elif key == "text":
            if len(cur["paras"]) - 1 in cur["lists"]:
                bad("text in a list's paragraph (a list is a paragraph of its own: para)")
            cur["paras"][-1] = (cur["paras"][-1] + " " + val).strip()
            if len(cur["paras"][-1]) > MAXPTEXT:
                bad("a paragraph past %d" % MAXPTEXT)
        elif key == "ctl":              # A CONTROLS LIST's line: KEYS | WHAT
            ks, _, what = val.partition("|")    # (a paragraph of its own, one
            ks, what = ks.strip(), what.strip()  # line an item, the keys'
            if not ks or not what:              # column aligned: list_lines)
                bad("ctl KEYS | WHAT")
            if cur["paras"][-1] and len(cur["paras"]) - 1 not in cur["lists"]:
                bad("a list after text in one paragraph (para between them)")
            cur["lists"].setdefault(len(cur["paras"]) - 1, []).append((ks, what))
        elif key == "para":
            cur["paras"].append("")
        elif key == "pic":
            kind, _, side = val.partition(" ")
            if kind != "face" or side not in ("0", "1"):
                bad("pic face 0|1")
            cur["pic"], cur["picid"] = PIC_FACE, int(side)
        elif key == "option":
            lab, _, oc = val.partition("->")
            lab, oc = lab.strip(), oc.strip()
            if oc not in TOPIC_OUTCOMES or not lab or len(lab) > 20:
                bad("an option is LABEL -> %s" % "|".join(TOPIC_OUTCOMES))
            cur["opts"].append((lab, TOPIC_OUTCOMES.index(oc)))
            if len(cur["opts"]) > MAXOPT:
                bad("more than %d options" % MAXOPT)
        else:
            bad("no key %r" % key)
    if t["widths"] is None:
        raise SystemExit("%s: no width line" % path)
    if name in TALK_TOPICS:             # THE CONVERSATIONS (REGULUS-SPEC 20):
        import rrtalk                   # every NODE, out of art/talks/, wrapped
        if t["widths"] != rrtalk.WIDTHS:    # to the talk page's text column
            raise SystemExit("%s: width %d %d (the talk page's column)" % ((path,) + rrtalk.WIDTHS))
        assert rrtalk.TOPIC_IDS[name] == TOPICS[name][0]
        t["entries"] += rrtalk.entries(topic=name)
    if name == "SHIPS":                 # THE SHIPS' SCANS (RR_ABI 102, 19.11.3):
        sk = kinds.index("SCAN") + 1    # scantext.txt's ship blocks, in the
        for e in ship_entries():        # TEXT part's entry form
            t["entries"].append(dict(kind=sk, kname="SCAN", id=SHIPS[e["name"]],
                                     title=e["name"], raw=entry(e), scan=e))
    for e in t["entries"]:
        for k, items in e.get("lists", {}).items():
            lines = list_lines(items)
            if max(len(x) for x in lines) > t["widths"][0]:
                raise SystemExit("%s: entry %s %d: a controls list wider than %d: %r"
                                 % (path, e["kname"], e["id"], t["widths"][0], lines))
            e["paras"][k] = " ".join(lines)
            e["forced"][k] = [len(x) for x in lines]
            e["keys"][k] = list_keys(items)
            if len(e["paras"][k]) > MAXPTEXT:
                raise SystemExit("%s: entry %s %d: a list past %d" % (path, e["kname"], e["id"], MAXPTEXT))
    for e in t["entries"]:
        if not e["title"] and "raw" not in e:
            raise SystemExit("%s: entry %s %d has no title" % (path, e["kname"], e["id"]))
    return t


def list_lines(items):
    """A CONTROLS LIST (`ctl KEYS | WHAT`): one line an item, the keys' column
    as wide as the widest keys and two blanks. It is stored as a paragraph
    whose line lengths are the items' (both forms: a list does not rewrap),
    so the guest's walk - a line, then one blank skipped - draws it as it
    draws any paragraph, the gaps inside a line kept"""
    kw = max(len(k) for k, _ in items) + 2
    return [k.ljust(kw) + w for k, w in items]


def list_keys(items):
    """-> the cells of a list's paragraph that are KEYS (19.13.1, the
    owner's colour for control lists): every non-blank character of an
    item's keys, at its place in " ".join(list_lines(items)); stored with
    bit 7 set, drawn in the label role"""
    kw = max(len(k) for k, _ in items) + 2
    out, at = set(), 0
    for ks, w in items:
        out |= {at + i for i, c in enumerate(ks) if c != " "}
        at += kw + len(w) + 1
    return out


def para_bytes(p, keys):
    b = bytearray(p.encode())
    for i in keys:
        assert 32 < b[i] < 96, "a key cell outside the glyph set"
        b[i] |= 0x80
    return bytes(b)


def topic_entry(e, widths):
    if "raw" in e:                      # (a conversation's NODE: rrtalk's)
        return e["raw"]
    b = bytearray([e["pic"], e["picid"]]) + e["title"].encode() + b"\0" + e["sub"].encode() + b"\0"
    b.append(len(e["paras"]))
    for k, p in enumerate(e["paras"]):
        b += para_bytes(p, e.get("keys", {}).get(k, ())) + b"\0"
        for w in widths:
            ls = e.get("forced", {}).get(k) or wrap(p, w)
            assert len(ls) < 256 and all(k <= w for k in ls)
            b.append(len(ls))
            b += bytes(ls)
    for k, (lab, oc) in enumerate(e["opts"]):
        b += bytes([0x80 | (k + 1)]) + lab.encode() + b"\0" + bytes([oc])
    return bytes(b + b"\0")


def pack_topic(t):
    ents = sorted(t["entries"], key=lambda e: (e["kind"], e["id"]))
    head = TOPIC_HEAD + 4 * len(ents)
    body, rows = bytearray(), bytearray()
    for e in ents:
        rows += struct.pack("<BBH", e["kind"], e["id"], head + len(body))
        body += topic_entry(e, t["widths"])
    size = head + len(body)
    out = (TOPIC_MAGIC + struct.pack("<HBBBBH", size, len(ents), TOPICS[t["name"]][0],
                                     t["widths"][0], t["widths"][1], 0) + bytes(rows) + bytes(body))
    assert len(out) == size
    if size > TOPIC_MAX:
        raise SystemExit("rrtext: topic %s is %d bytes, over the window's %d" % (t["name"], size, TOPIC_MAX))
    return out


def unpack_topic(b):
    """THE REFERENCE READER (the guest's walk): -> dict(id, widths, entries
    {(kind, id): dict(pic, picid, title, sub, paras [(text, narrow lines,
    wide lines)], opts)})"""
    assert b[:4] == TOPIC_MAGIC
    size, n, tid, wn, ww = struct.unpack_from("<HBBBB", b, 4)
    assert size == len(b)
    ents = {}

    def z(at):
        e = b.index(0, at)
        return b[at:e].decode(), e + 1
    for k in range(n):
        kind, i, off = struct.unpack_from("<BBH", b, TOPIC_HEAD + 4 * k)
        if tid == TOPICS["SHIPS"][0] and kind == TOPICS["SHIPS"][1].index("SCAN") + 1:
            ents[(kind, i)] = read_entry(b, off)       # (a scan: 17.12's form)
            continue
        pic, picid = b[off], b[off + 1]
        title, at = z(off + 2)
        sub, at = z(at)
        npara = b[at]
        at += 1
        paras, keys = [], []
        for _ in range(npara):
            e0 = b.index(0, at)                     # (bit 7: a KEY cell)
            raw = b[at:e0]
            keys.append({i for i, c in enumerate(raw) if c & 0x80})
            text, at = bytes(c & 0x7F for c in raw).decode(), e0 + 1
            forms = []
            for _w in (wn, ww):
                cnt = b[at]
                forms.append(lines_of(text, list(b[at + 1:at + 1 + cnt])))
                at += 1 + cnt
            paras.append((text, forms[0], forms[1]))
        opts = []
        if tid in [TOPICS[x][0] for x in TALK_TOPICS]:   # a NODE's choices: rrtalk.read_node's
            import rrtalk
            nd = rrtalk.read_node(b, off)
            opts = [(lab.decode("latin-1"), nxt) for lab, _, nxt in nd["choices"]]
            ents[(kind, i)] = dict(pic=pic, picid=picid, title=title, sub=sub, paras=paras,
                                   opts=opts, node=nd)
            continue
        while b[at]:
            lab, at2 = z(at + 1)
            opts.append((lab, b[at2]))
            at = at2 + 1
        ents[(kind, i)] = dict(pic=pic, picid=picid, title=title, sub=sub, paras=paras, opts=opts,
                               keys=keys)
    return dict(id=tid, widths=(wn, ww), entries=ents)


def topic_bytes(name):
    return pack_topic(load_topic(name))


def topic_page(name, kind, i, form=0):
    """THE REFERENCE PAGE: (title, sub, lines) of an entry in a form (0 the
    narrow, 1 the wide) - what a guest page draws, line for line"""
    t = unpack_topic(topic_bytes(name))
    e = t["entries"][(TOPICS[name][1].index(kind) + 1, i)]
    out = []
    for p in e["paras"]:
        out += p[1 + form]
    return e["title"], e["sub"], out


_TEXT = []


def text_part():
    """THE TEXT part's bytes (what the door puts at MODELS' 0)"""
    if not _TEXT:
        _TEXT.append(pack(load()))
    return _TEXT[0]


# THE LINE LISTS LEFT OUT (REGULUS-SPEC 19.11.7, the disk pass of 2026-12-13,
# RR_ABI 185): a topic whose every entry is the paragraph form may be STORED
# without its paragraphs' two line lists - near-random bytes a packer gets
# nothing from - its head's flag byte saying so (RRKH_LISTS), and the spine
# makes them again as it opens the topic (rr_kfix, rr_kexp, rr_kwrap). What the
# window holds is the whole form, byte for byte: no reader changed.
RRKH_FLAGS = 10         # the head's flag byte (its last word's low byte)
RRKH_LISTS = 1          # the line lists are left out: made at the open
STRIPPED = ("STORY", "SHIPS", "STATION", "HAILS", "PARLEY", "SIDE")   # the store's
#                         topics kept so: all but TUTOR, whose control lists
#                         do not rewrap (strip_lists refuses it)


def _tokw():
    """the cells of a token byte 1..n (rrtalk.TOKW; the rest 1): rr_ktokw"""
    import rrtalk
    n = max(rrtalk.TOKW)
    return [rrtalk.TOKW.get(c, 1) for c in range(1, n + 1)]


def strip_lists(b):
    """A whole 'RRK' image -> the STORED form: every paragraph's two line
    lists out, the rows' offsets the stored image's, RRKH_LISTS set. Refuses
    an image the guest's wrap would not make again byte for byte."""
    size, n = struct.unpack_from("<HB", b, 4)
    assert b[:4] == TOPIC_MAGIC and size == len(b) and not b[RRKH_FLAGS]
    rows = [struct.unpack_from("<BBH", b, TOPIC_HEAD + 4 * k) for k in range(n)]
    head = TOPIC_HEAD + 4 * n
    body, out_rows = bytearray(), bytearray()
    for k, (kd, ii, off) in enumerate(rows):
        end = rows[k + 1][2] if k + 1 < n else size
        out_rows += struct.pack("<BBH", kd, ii, head + len(body))
        at = b.index(0, b.index(0, off + 2) + 1) + 1    # pic, picid, title, sub
        npara = b[at]
        body += b[off:at + 1]
        at += 1
        for _ in range(npara):
            e = b.index(0, at) + 1
            body += b[at:e]
            at = e
            for _w in (0, 1):
                at += 1 + b[at]
        assert at <= end
        body += b[at:end]
    out = bytearray(b[:TOPIC_HEAD]) + out_rows + body
    struct.pack_into("<H", out, 4, len(out))
    out[RRKH_FLAGS] = RRKH_LISTS
    out = bytes(out)
    if expand_lists(out) != b:
        raise SystemExit("rrtext: a topic's line lists are not the guest wrap's (a forced list, "
                         "a key cell or a split token): it cannot be stored without them")
    return out


def guest_wrap(mem, dx, width, di, tokw):
    """rr_kwrap (apps/regulus/regulus.asm), STATEMENT FOR STATEMENT: the
    NUL-ended text at DX wrapped to `width` cells - greedy at blanks, a word
    past the width split, a token at its widest - its line list (db count,
    db a line's bytes each) written at DI -> DI past it"""
    bx = di
    mem[bx] = 0
    di += 1
    while True:
        si, bp, cl = dx, 0, 0
        while True:
            if cl > width:                  # .cut
                if bp:
                    si = bp - 1             # (the blank: the line ends before it)
                else:
                    si -= 1                 # (the split: the cells are the width there)
                    bp = si
                break
            al = mem[si]
            si += 1
            if al == 0:                     # .end: the rest fits
                si -= 1
                bp = si
                break
            ch = 1
            if al <= len(tokw):
                ch = tokw[al - 1]
            elif al == 32 and cl:
                bp = si
            cl += ch
        mem[di] = (si - dx) & 0xFF
        di += 1
        mem[bx] += 1
        dx = bp
        if mem[bp] == 0:
            return di


def expand_lists(b):
    """rr_kexp MODELLED: a stored image (RRKH_LISTS) -> the whole 'RRK' image
    the window holds. An image without the flag is itself."""
    if not b[RRKH_FLAGS] & RRKH_LISTS:
        return bytes(b)
    tokw = _tokw()
    n = b[6]
    mem = bytearray(0x10000)
    win, src = 0x1000, 0x8000
    mem[src:src + len(b)] = b
    si, di = src, win
    cx = 4 * n + TOPIC_HEAD
    mem[di:di + cx] = mem[si:si + cx]
    si += cx
    di += cx
    mem[win + RRKH_FLAGS] = 0
    bx = win + TOPIC_HEAD

    def z():
        nonlocal si, di
        while True:
            al = mem[si]
            mem[di] = al
            si += 1
            di += 1
            if not al:
                return
    for k in range(n, 0, -1):
        struct.pack_into("<H", mem, bx + 2, di - win)
        end = struct.unpack_from("<H", mem, win + 4 if k == 1 else bx + 6)[0] + src
        mem[di:di + 2] = mem[si:si + 2]
        si += 2
        di += 2
        z()
        z()
        npara = mem[si]
        mem[di] = npara
        si += 1
        di += 1
        for _ in range(npara):
            dx = di
            z()
            di = guest_wrap(mem, dx, mem[win + 8], di, tokw)
            di = guest_wrap(mem, dx, mem[win + 9], di, tokw)
        cx = end - si
        mem[di:di + cx] = mem[si:si + cx]
        si += cx
        di += cx
        bx += 4
    struct.pack_into("<H", mem, win + 4, di - win)
    return bytes(mem[win:di])


def window_bytes(name):
    """The topic as rr_tpcopy puts it in the window: its 'RRK' bytes, less an
    ENTRY_PACKED kind's entries (19.11.5.2)"""
    if name not in ENTRY_PACKED:
        return topic_bytes(name)
    t = load_topic(name)
    k = TOPICS[name][1].index(ENTRY_PACKED[name]) + 1
    t["entries"] = [e for e in t["entries"] if e["kind"] != k]
    return pack_topic(t)


def topic_entry_bytes(b, kind, i):
    """An entry's bytes out of a topic's 'RRK' bytes (to the next row's
    offset, the last to the topic's size) - what RRSV_TENTRY hands out"""
    size, n = struct.unpack_from("<HB", b, 4)
    rows = [struct.unpack_from("<BBH", b, TOPIC_HEAD + 4 * k) for k in range(n)]
    for k, (kd, ii, off) in enumerate(rows):
        if (kd, ii) == (kind, i):
            return b[off:rows[k + 1][2] if k + 1 < n else size]
    return None


def shipbuf_prefix(fill=0):
    """MODELS below RRT_SHIPBUF as RRSV_TENTRY's rr_unlzb finds it: the TEXT,
    then SHIPBUF - its size bytes nobody may count on"""
    t = text_part()
    return t + bytes([fill]) * (SHIPBUF - len(t))


def pack_proved(raw, pre):
    """An LZB stream of RAW with PRE(fill) as its dictionary, proved to read
    nothing of PRE's filler (three fillers, the same bytes out) - else a
    stream of its own"""
    import os88lz
    for f in (0x00, 0xFF, 0x2E):
        z = os88lz.compress(raw, os88lz.LZB, prefix=pre(f))
        if all(os88lz.decompress(z, os88lz.LZB, len(raw), prefix=pre(g)) == raw
               for g in (0x00, 0xFF, 0x5A, f)):
            break
    else:
        z = os88lz.compress(raw, os88lz.LZB)
    assert os88lz.decompress(z, os88lz.LZB, len(raw), prefix=pre(0xA5)) == raw
    return z


def entry_table(name):
    """An ENTRY_PACKED topic's entry table (19.11.5.2): 'RE', n, 0, dw its
    bytes; n rows of (db kind, db id, dw the body's offset from the table);
    each body dw the entry's bytes, then its LZB stream (shipbuf_prefix)"""
    b = topic_bytes(name)
    k = TOPICS[name][1].index(ENTRY_PACKED[name]) + 1
    size, n = struct.unpack_from("<HB", b, 4)
    ids = [ii for kd, ii, _o in (struct.unpack_from("<BBH", b, TOPIC_HEAD + 4 * j)
                                 for j in range(n)) if kd == k]
    head = 6 + 4 * len(ids)
    rows, body = bytearray(), bytearray()
    for ii in ids:
        e = topic_entry_bytes(b, k, ii)
        rows += struct.pack("<BBH", k, ii, head + len(body))
        body += struct.pack("<H", len(e)) + pack_proved(e, shipbuf_prefix)
    return b"RE" + bytes([len(ids), 0]) + struct.pack("<H", head + len(body)) + bytes(rows) + bytes(body)


def stored_entry(sb, kind, i):
    """THE REFERENCE RRSV_TENTRY over a store's record: the entry's bytes,
    or None"""
    import os88lz
    if sb[:4] != RRZ_MAGIC:
        return None
    t = RRZ_HEAD + struct.unpack_from("<H", sb, 10)[0]
    if sb[t:t + 2] != b"RE":
        return None
    n, size = sb[t + 2], struct.unpack_from("<H", sb, t + 4)[0]
    for j in range(n):
        kd, ii, off = struct.unpack_from("<BBH", sb, t + 6 + 4 * j)
        if (kd, ii) == (kind, i):
            end = struct.unpack_from("<H", sb, t + 6 + 4 * j + 6)[0] if j + 1 < n else size
            ln = struct.unpack_from("<H", sb, t + off)[0]
            return os88lz.decompress(bytes(sb[t + off + 2:t + end]), os88lz.LZB, ln,
                                     prefix=shipbuf_prefix())
    return None


def window_prefix(fill=0):
    """MODELS below the topic window as rr_tpcopy's rr_unlzb finds it: the
    TEXT, then TOPIC_WIN - MAXSIZE bytes nobody may count on (`fill`)"""
    t = text_part()
    return t + bytes([fill]) * (TOPIC_WIN - len(t))


def pack_record(name, raw=None):
    """A topic's 'RRZ' record (19.11.5): its 'RRK' bytes LZB-packed, THE
    TEXT its dictionary (19.11.5.1) - proved to read nothing between the
    TEXT's end and the window: unpacked over two fillers, both the same"""
    raw = window_bytes(name) if raw is None else raw
    if name in STRIPPED:                # (19.11.7: without its line lists)
        raw = strip_lists(raw)
    z = pack_proved(raw, window_prefix)
    tab = entry_table(name) if name in ENTRY_PACKED else b""
    size = RRZ_HEAD + len(z) + len(tab)
    assert size < 0x10000
    rec = RRZ_MAGIC + struct.pack("<HBBHH", size, RRZ_LZB, TOPICS[name][0], len(raw),
                                  len(z)) + z + tab
    if tab:                             # (every entry back out, the reference way)
        b = topic_bytes(name)
        k = TOPICS[name][1].index(ENTRY_PACKED[name]) + 1
        for j in range(b[6]):
            kd, ii, _o = struct.unpack_from("<BBH", b, TOPIC_HEAD + 4 * j)
            if kd == k:
                assert stored_entry(rec, kd, ii) == topic_entry_bytes(b, kd, ii), (name, ii)
    return rec


def stored_bytes(name):
    """What THE STORE holds of a topic: its record, or its bytes UNPACKED"""
    return topic_bytes(name) if name in UNPACKED else pack_record(name)


def unpack_record(b):
    """A store's record -> the topic's 'RRK' bytes (the reference unpack)"""
    import os88lz
    if b[:4] == TOPIC_MAGIC:
        return bytes(b)
    assert b[:4] == RRZ_MAGIC and b[6] == RRZ_LZB
    size, _c, _i, raw, zn = struct.unpack_from("<HBBHH", b, 4)
    return expand_lists(os88lz.decompress(bytes(b[RRZ_HEAD:RRZ_HEAD + zn]), os88lz.LZB, raw,
                                          prefix=window_prefix()))


def store_offsets():
    """THE TOPIC STORE's layout (19.11.2, 19.11.5): {id: offset, '_end': its
    bytes} - each topic's STORED bytes (its record) on a paragraph"""
    out, at = {}, 0
    for name in TOPIC_ORDER:
        out[TOPICS[name][0]] = at
        at += (len(stored_bytes(name)) + 15) & ~15
    out["_end"] = at
    return out


def emit_topics(outdir):
    L = ["; rrtopic.inc - GENERATED by tools/rrtext.py --emit. REGULUS-SPEC 19.11.",
         "RRK_N equ %d" % len(TOPICS), "RRK_WIN equ %d" % TOPIC_WIN,
         "RRK_ROOM equ %d" % TOPIC_ROOM, "RRK_MAX equ %d" % TOPIC_MAX,
         "RRK_HEAD equ %d" % TOPIC_HEAD, "RRZ_HEAD equ %d" % RRZ_HEAD,
         "RRKH_FLAGS equ %d" % RRKH_FLAGS, "RRKH_LISTS equ %d" % RRKH_LISTS,
         "RRK_TOKN equ %d" % len(_tokw()),              # (19.11.7: the wrap's tokens)
         "%macro RR_KTOKW 0", "    db " + ", ".join(str(x) for x in _tokw()), "%endmacro"]
    sizes, at, parts = [], 0, []
    for name in TOPIC_ORDER:
        tid, kinds = TOPICS[name]
        b = topic_bytes(name)
        parts.append(("rrtopic%d.bin" % tid, b))        # the topic (its tests')
        sb = stored_bytes(name)
        parts.append(("rrtops%d.bin" % tid, sb))        # ...what the store holds
        t = unpack_topic(b)
        L += ["RRK_%s equ %d" % (name, tid), "RRK_%s_SIZE equ %d" % (name, len(b)),
              "RRK_%s_WN equ %d" % (name, t["widths"][0]), "RRK_%s_WW equ %d" % (name, t["widths"][1]),
              "RRK_%s_STORED equ %d" % (name, len(sb))]
        L += ["RRK_%s_%s equ %d" % (name, k, j + 1) for j, k in enumerate(kinds)]
        L.append("RRK_T%d_OFF equ %d" % (tid, at))      # its place in THE STORE
        at += (len(sb) + 15) & ~15                       # (19.11.2), paragraphs
        sizes.append(len(b))
    L.append("RRK_STORE equ %d" % at)
    L += ["RRK_O_%s equ %d" % (k, i) for i, k in enumerate(TOPIC_OUTCOMES)]
    import rrtalk                                        # THE CONVERSATIONS'
    L += rrtalk.emit_inc()                               # (REGULUS-SPEC 20)
    L.append("RRK_NRL equ %d" % NR_LINES)
    # rrtopic.inc FIRST: it is the Makefile's one real target of this set and
    # the parts and rrtalkd.inc an empty rule on it, so they must be newer
    open(os.path.join(outdir, "rrtopic.inc"), "w").write("\n".join(L) + "\n")
    for fn, b in parts:
        open(os.path.join(outdir, fn), "wb").write(b)
    open(os.path.join(outdir, "rrtalkd.inc"), "w").write("\n".join(rrtalk.emit_data()) + "\n")
    return sizes


def topic_selfcheck():
    K = keys()
    assert sorted(spine_keys()) and all(sc in SCAN_NAME for sc, _ in spine_keys()), \
        "rr_keys names a scancode SCAN_NAME has not got"
    assert set(b for v in HELD.values() for b in v) <= {b for _, b in spine_keys()}, \
        "HELD names a bit rr_keys has not got"
    tk = typed_keys()                                  # rrkeys.inc: every
    assert tk and all(sc in SCAN_NAME for v in tk.values() for sc in v), \
        "rrkeys.inc names a scancode SCAN_NAME has not got"   # key named, and
    assert not set(tk) & (set(HELD) | set(SETTINGS) | set(FIXED)), \
        "a typed key's name is a held key's"           # no name twice
    for w in (16, 30, 36, 70, 90):                     # the wrap's own laws
        for text in ("", "A", "A B", "ABCDEFGHIJKLMNOPQRSTUVWXYZ" * 4, "WORD " * 40):
            ls = wrap(text.strip(), w)
            assert lines_of(text.strip(), ls) and all(k <= w for k in ls)
            if " " in text.strip() and max(len(x) for x in text.split()) <= w:
                assert " ".join(lines_of(text.strip(), ls)) == text.strip()
    total = 0
    for name in TOPIC_ORDER:
        t = load_topic(name)
        b = pack_topic(t)
        u = unpack_topic(b)
        assert u["id"] == TOPICS[name][0] and u["widths"] == t["widths"]
        for e in t["entries"]:
            if "raw" in e:                             # (rrtalk --check's)
                continue
            g = u["entries"][(e["kind"], e["id"])]
            assert g["title"] == e["title"] and g["sub"] == e["sub"], (name, e["kname"], e["id"])
            assert [p[0] for p in g["paras"]] == e["paras"]
            assert g["keys"] == [set(e["keys"].get(k, ())) for k in range(len(e["paras"]))]
            for k, items in e["lists"].items():     # (a list's lines start
                for ln, (ks, _w) in zip(lines_of(e["paras"][k], e["forced"][k]),
                                        items):     # with their items' keys)
                    assert ln.startswith(ks)
            assert [o for o, _ in g["opts"]] == [o for o, _ in e["opts"]]
            for p in g["paras"]:
                for f in (1, 2):
                    assert all(len(x) <= t["widths"][f - 1] for x in p[f])
                    assert " ".join(x for x in p[f]) == p[0], (name, e["id"])
        for g in u["entries"].values():         # (every token compiled: the
            assert "{" not in g["title"] + g.get("para", "") + "".join(p[0] for p in g.get("paras", ())), name
            # texts only - the index's offsets are binary, and one is 7Bh)
        if name == "STORY":
            import rrtalk
            rrtalk.check(quiet=True)
        total += len(b)
    import rrship
    ships = unpack_topic(topic_bytes("SHIPS"))["entries"]
    for c, nm in enumerate(rrship.CLASS_NAMES):        # every class has its page
        assert ships[(2, c)]["title"] == nm, nm
    assert (3, 0) in ships and (1, 0) in ships and (4, 0) in ships and (5, 0) in ships
    import rrgal                                       # the generator's field
    for k, v in rrgal.TF.items():                      # keys are these labels'
        assert FIELDS[v - 1] == {"cls": "class"}.get(k, k), ("rrgal.TF", k, v)
    tut = unpack_topic(topic_bytes("TUTOR"))["entries"]
    assert sorted(tut) == [(1, i) for i in range(8)], "eight tutorial pages (H7's six, SCANNING, THE GALAXY)"
    for (_k, i), e in tut.items():                     # every page's body inside
        for f, form in ((1, "lo"), (2, "herc")):       # the view under its title
            n = sum(len(p[f]) for p in e["paras"]) + len(e["paras"]) - 1     # (+ blanks)
            assert n <= rrship.PAGE_BODY[form], ("TUTOR page %d: %d rows, the %s view has %d"
                                                 % (i, n, form, rrship.PAGE_BODY[form]))
    import rrtalk
    for bg in range(rrship.BG_N):                     # every background talks
        assert (1, rrtalk.START("STORY%d" % bg)) in unpack_topic(topic_bytes("STORY"))["entries"]
        assert bg == 0 or rrship.PILOTS[bg]["story"], bg     # (25.2) NEW RUN's brief: the
    assert (3, 0) in ships                           # card's own, VANCE's this page
    assert K["THRUST"] == "W AND S" and K["FIRE2"] == "CTRL" and (K["STOP"], K["FULL"]) == ("A", "D")
    sh = unpack_topic(topic_bytes("SHIPS"))                # the NEW RUN pages'
    for (k, i), e in sh["entries"].items():                # limits (15.10)
        if k == TOPICS["SHIPS"][1].index("SCAN") + 1:
            continue                                       # (a scan: not a page)
        assert 6 + 1 + sh["widths"][1] <= 64, "SHL's line: the portrait, a blank, the wide line"
        head = 11 if k == 1 else len(e["title"])          # (STORE: the coin and
        assert head + 2 + len(e["sub"]) <= sh["widths"][0], ("SHIPS", k, i)  # 7 digits)
        assert sum(len(p[1]) for p in e["paras"]) <= NR_LINES, ("SHIPS: past 3 lines", k, i)
    return total


def load(path=TEXTFILE):
    out, cur = [], None
    for n, raw in enumerate(open(path), 1):
        line = raw.rstrip("\n")
        if not line.strip() or line.startswith("#"):
            continue
        key, _, val = line.partition(" ")
        val = val.strip()
        if key in ("scan", "ship", "comm"):
            cur = dict(type=key, name=val, fields=[], para="", opts=[], pilot=None, src=n)
            out.append(cur)
            continue
        if cur is None:
            raise SystemExit("%s:%d: a key outside a block" % (path, n))
        bad = [c for c in val if not 32 <= ord(c) < 96]
        if bad:
            raise SystemExit("%s:%d: %r has no glyph" % (path, n, bad[0]))
        if key in ("desc", "say"):
            cur["para"] = (cur["para"] + " " + val).strip()
            if len(cur["para"]) > MAXPARA:
                raise SystemExit("%s:%d: the paragraph passes %d" % (path, n, MAXPARA))
        elif key == "option":
            lab, _, oc = val.partition("->")
            lab, oc = lab.strip(), oc.strip()
            if oc not in OUTCOMES or not lab or len(lab) > 20:
                raise SystemExit("%s:%d: an option is LABEL -> %s" % (path, n, "|".join(OUTCOMES)))
            cur["opts"].append((lab, OUTCOMES.index(oc)))
            if len(cur["opts"]) > MAXOPT:
                raise SystemExit("%s:%d: more than %d options" % (path, n, MAXOPT))
        elif key == "from":
            cur["from"] = val
        else:
            if len(val) > MAXVAL:
                raise SystemExit("%s:%d: a value passes %d" % (path, n, MAXVAL))
            if key == "pilot" and cur["type"] == "comm":
                cur["pilot"] = val
                continue
            if key not in TF:
                raise SystemExit("%s:%d: no field %r" % (path, n, key))
            if cur["type"] == "ship" and key in SHIP_LIVE:
                cur.setdefault("live", {})[key] = val       # (checked, not packed)
            elif key not in LIVE:
                cur["fields"].append((key, val))
    return out


PROTO_ONLY = {p["name"] for p in N.KESTREL["pois"]}    # the prototype's (18.26)


def ident(e, sy=None):
    """A block's key in the TEXT part, or None. A POI's scan and a station's
    hail are THE REGULUS BODY's by record index (REGULUS-SPEC 18.26.3);
    KESTREL's, the prototype's fixture, are not packed."""
    names = [p["name"] for p in (sy or N.REGULUS_BODY)["pois"]]
    if e["type"] in ("scan", "comm") and e["name"].endswith("_HAIL") or e["type"] == "scan":
        nm = e["name"][:-5] if e["type"] == "comm" else e["name"]
        if nm not in names and nm in PROTO_ONLY:
            return None
    if e["type"] == "scan":
        return TK_POI, names.index(e["name"])
    if e["type"] == "ship":
        return TK_SHIP, SHIPS[e["name"]]
    if e["type"] == "pod":
        return TK_POD, 0
    if e["type"] == "field":
        return TK_FIELD, 0
    if e["name"] == "KRAG_HAIL":
        return TK_PIRATE, 0
    if e["name"].endswith("_HAIL"):
        return TK_HAIL, names.index(e["name"][:-5])
    return None


def entry(e):
    pic, picid = PIC_NONE, 0
    title = e["name"]
    if e["type"] == "comm":
        title = e.get("from", e["name"])
        if e["pilot"] in PILOT_SIDE:
            pic, picid = PIC_FACE, PILOT_SIDE[e["pilot"]]
        else:
            pic = PIC_MODEL
    b = bytearray([pic, picid]) + title.encode() + b"\0"
    for k, v in sorted(e["fields"], key=lambda kv: FIELDS.index(kv[0])):
        b += bytes([TF[k]]) + v.encode() + b"\0"
    b += b"\0" + e["para"].encode() + b"\0"
    for k, (lab, oc) in enumerate(e["opts"]):
        b += bytes([0x80 | (k + 1)]) + lab.encode() + b"\0" + bytes([oc])
    return bytes(b + b"\0")


def pack(entries, templates=True):
    """The part: the authored entries, then (REGULUS-SPEC 18.9, G3) the
    generator's templates and word lists, rrgal.template_rows, as they are"""
    idx = [(ident(e), entry(e)) for e in list(entries) + [POD_ENTRY, FIELD_ENTRY]
           if ident(e) is not None and e["type"] != "ship"]    # (ships: SHIPS' SCAN)
    if templates:
        import rrgal
        idx += [((k, i), b) for k, i, b in rrgal.template_rows()]
    head = 8 + 4 * len(idx)
    body, rows = bytearray(), bytearray()
    for (k, i), b in idx:
        rows += struct.pack("<BBH", k, i, head + len(body))
        body += b
    size = head + len(body)
    out = MAGIC + struct.pack("<HBB", size, len(idx), 0) + bytes(rows) + bytes(body)
    assert len(out) == size
    if size > MAXSIZE:
        raise SystemExit("rrtext: the text is %d bytes, over MODELS' %d" % (size, MAXSIZE))
    return out


def unpack(b):
    """-> {(kind, id): dict(pic, picid, title, fields, para, opts)}"""
    assert b[:4] == MAGIC
    size, n = struct.unpack_from("<HB", b, 4)
    assert size == len(b)
    out = {}
    for k in range(n):
        kind, i, off = struct.unpack_from("<BBH", b, 8 + 4 * k)
        if kind == TK_TPL:
            continue                    # (templates: rrgal.expand reads them)
        out[(kind, i)] = read_entry(b, off)
    return out


def read_entry(b, off):
    """An ENTRY in the TEXT part's form at b[off:] (17.12; SHIPS' SCAN, 19.11.3)
    -> dict(pic, picid, title, fields, para, opts, end)"""
    def z(at):
        e = b.index(0, at)
        return b[at:e].decode(), e + 1
    pic, picid = b[off], b[off + 1]
    title, at = z(off + 2)
    fields = []
    while b[at]:
        key = b[at]
        v, at = z(at + 1)
        fields.append((FIELDS[key - 1], v))
    para, at = z(at + 1)
    opts = []
    while b[at]:
        lab, at2 = z(at + 1)
        opts.append((lab, b[at2]))
        at = at2 + 1
    return dict(pic=pic, picid=picid, title=title, fields=fields, para=para, opts=opts, end=at + 1)


def ship_entries():
    """scantext.txt's ship blocks (their scans: SHIPS' SCAN, 19.11.3)"""
    return [e for e in load() if e["type"] == "ship"]


# --- A SHIP SCAN'S LIVE LINES (REGULUS-SPEC 19.11.4): SCR's nv_live --------
def ship_speed(row):
    """the SPEED line a hull's block must carry: speed_max x 0.0875 (7/80),
    down to a multiple of 5 (REGULUS-FACTION-SHIPS 6's rule)"""
    return "%d M/S" % ((N.S.ENEMY_SHIPS[N.S.SHIP_NAMES[row]]["speed_max"] * 7 // 400) * 5)


def threat_bands(e):
    """a hull's THREAT by the ladder's tier band (rrnav.LADDER_BANDS: 0-2,
    3-4, 5-7) -> its levels, THREATS' index: the block's line at band 0, a
    step up a band (SEVERE at most) - a CIVIL row stays where it is"""
    t = THREATS.index(e["live"]["threat"])
    if SHIP_ROW[e["name"]] >= N.S.CIVIL_FIRST:
        return (t, t, t)
    return (t, min(3, t + 1), min(3, t + 2))


def thr_row():
    """nv_sthr: a byte a hull - its three bands' levels, 2 bits each (band 0
    the low bits) - by THR_INDEX of its model"""
    by = {SHIPS[e["name"]]: threat_bands(e) for e in ship_entries()}
    out = []
    for m in THR_MODELS:
        a, b, c = by[m]
        out.append(a | b << 2 | c << 4)
    return out


THR_MODELS = [0, 1, 2] + list(range(30, 49))        # the models in nv_sthr's order


def thr_index(model):
    """nv_sthr's index of a model (SCR: under 30 itself, else less 27), None
    for a model with no row"""
    i = model if model < 30 else model - 27
    return i if 0 <= i < len(THR_MODELS) and THR_MODELS[i] == model else None


def drone_model():
    """the model of the one hull whose block says `pilot REMOTE` (RRT_DRONE;
    0FFh none)"""
    d = [SHIPS[e["name"]] for e in ship_entries() if e.get("live", {}).get("pilot") == PILOT_REMOTE]
    assert len(d) <= 1, "SCR's nv_spil tests ONE drone model (RRT_DRONE): make it a list"
    return d[0] if d else 0xFF


def weapons_line(kinds, rounds, flares):
    """the WEAPONS value from the block: each mount's word by its engine
    kind (a beam, a GUN - a beam on rounds -, a BOLT GUN, n MISSILE(S) by its
    rounds left; an empty mount nothing), then n FLARE(S) left (none: no
    word), joined by ', '; '' when there is nothing at all"""
    out = []
    for k, n in zip(kinds, rounds):
        w = k & N.S.WK_MASK
        if w == N.S.WK_BEAM:
            out.append("GUN" if k & N.S.WK_GUN else "BEAM")
        elif w == N.S.WK_BOLT:
            out.append("BOLT GUN")
        elif w == N.S.WK_MSL:
            out.append("%d MISSILE%s" % (n, "" if n == 1 else "S"))
    if flares:
        out.append("%d FLARE%s" % (flares, "" if flares == 1 else "S"))
    return ", ".join(out)


def ship_live(model, enemy=True, elivery=0, epilot=0, etier=0, kinds=(0, 0), rounds=(0, 0), flares=0,
              civil=False, hull=(0, 0), shield=(0, 0)):
    """THE LIVE FIELDS of a ship's scan (SCR's nv_live, out of contact: HULL
    and SHIELD are the contact's own) as the guest writes them into nv_lvb:
    FACTION (102: rrnav.scan_faction), PILOT (the name of the pilot id, an
    id past the table its first - VID's and the portrait's rule -, 0 no line;
    the drone hull's `<NAME> (REMOTE)`), WEAPONS (weapons_line), THREAT (the
    hull's level at its tier's band). No enemy: none. (RR_ABI 116,
    REGULUS-SPEC 22.15.6) A CIVIL ship (`civil`, unprovoked): HULL and
    SHIELD too (`hull`, `shield`: value, max - out of contact it is the
    scan's only), and THREAT `NONE - CIVIL` whatever the hull"""
    if not enemy:
        return b""
    out = bytearray()
    f = N.scan_faction(elivery, epilot)
    if f:
        out += bytes([TF["faction"]]) + N.FACTIONS[f].encode() + b"\0"
    if epilot:
        names = [N._F.PILOTS[i]["name"] for i in range(1, N._F.P_N + 1)]
        nm = names[epilot - 1 if epilot - 1 < len(names) else 0]
        if model == drone_model():
            nm += " (REMOTE)"
        out += bytes([TF["pilot"]]) + nm.encode() + b"\0"
    if civil:
        for k, (v, m) in (("hull", hull), ("shield", shield)):
            out += bytes([TF[k]]) + ("%d/%d" % (v, m)).encode() + b"\0"
    w = weapons_line(kinds, rounds, flares)
    if w:
        out += bytes([TF["weapons"]]) + w.encode() + b"\0"
    i = thr_index(model)
    if civil:
        out += bytes([TF["threat"]]) + CIVIL_THREAT.encode() + b"\0"
    elif i is not None:
        band = N.ladder_band(etier)      # (26.18: the END tier S, 8, is late)
        out += bytes([TF["threat"]]) + THREATS[thr_row()[i] >> (2 * band) & 3].encode() + b"\0"
    assert len(out) <= LIVE_MAX
    return bytes(out)


def ship_tier0(name):
    """(kinds, rounds, flares) of a row at tier 0 with full racks - what its
    block's `weapons` line must read"""
    import rrship
    row = SHIP_ROW[name]
    recs = rrship.enemy_trecs(row, 0)
    return ([r["kind"] for r in recs], [r["ammo"] for r in recs],
            N.S.ENEMY_SHIPS[N.S.SHIP_NAMES[row]]["flares"])


def ship_facts():
    """-> what a ship block says that its row's table does not (19.11.4):
    the title's row, CLASS's first word, SPEED, WEAPONS at tier 0, THREAT a
    word, PILOT only REMOTE; and every row a spawn record can name with a
    block (the MUST)"""
    bad = []
    es = ship_entries()
    names = [e["name"] for e in es]
    for n in SHIPS:
        if n not in names:
            bad.append("%s (model %d) can spawn and has no scan" % (n, SHIPS[n]))
    for e in es:
        nm = e["name"]
        if nm not in SHIPS:
            bad.append("%s: no such row in rrsim.SHIP_NAMES" % nm)
            continue
        f, lv = dict(e["fields"]), e.get("live", {})
        if not f.get("class", "").startswith(nm + ", "):
            bad.append("%s: CLASS %r is not the hull's" % (nm, f.get("class")))
        if f.get("speed") != ship_speed(SHIP_ROW[nm]):
            bad.append("%s: SPEED %r, the table says %r" % (nm, f.get("speed"), ship_speed(SHIP_ROW[nm])))
        if lv.get("weapons") != weapons_line(*ship_tier0(nm)):
            bad.append("%s: WEAPONS %r, at tier 0 it carries %r" % (nm, lv.get("weapons"),
                                                                   weapons_line(*ship_tier0(nm))))
        if lv.get("threat") not in THREATS:
            bad.append("%s: THREAT %r is no level" % (nm, lv.get("threat")))
        if lv.get("pilot", PILOT_REMOTE) != PILOT_REMOTE:
            bad.append("%s: PILOT %r - the pilot is live; a block says REMOTE or nothing" % (nm, lv["pilot"]))
    return bad


def emit(outdir):
    os.makedirs(outdir, exist_ok=True)
    b = pack(load())
    open(os.path.join(outdir, "rrtext.bin"), "wb").write(b)
    L = ["; rrtext.inc - GENERATED by tools/rrtext.py --emit. REGULUS-SPEC 17.12.",
         "RRT_TK_POI equ %d" % TK_POI, "RRT_TK_SHIP equ %d" % TK_SHIP,
         "RRT_TK_HAIL equ %d" % TK_HAIL, "RRT_TK_PIRATE equ %d" % TK_PIRATE,
         "RRT_TK_POD equ %d" % TK_POD, "RRT_TK_FIELD equ %d" % TK_FIELD,
         "RRT_SIZE equ %d" % len(b), "RRT_MAX equ %d" % MAXSIZE]
    import rrgal                        # THE EXPANDER's (REGULUS-SPEC 18.9)
    L += ["RRT_TK_TPL equ %d" % TK_TPL, "RRT_TPL_HAIL equ %d" % rrgal.TPL_HAIL_ID,
          "RRT_EXPBUF equ %d" % EXPBUF, "RRT_SECS_NONE equ %d" % rrgal.SECS_NONE,
          "RRT_SHIPBUF equ %d" % SHIPBUF, "RRT_SHIPROOM equ %d" % SHIPROOM,
          "RRT_DRONE equ %d" % drone_model(), "RRT_NTHR equ %d" % len(THR_MODELS),
          "RRT_THRHI equ %d" % THR_MODELS[3], "RRT_THRSUB equ %d" % (THR_MODELS[3] - 3),
          "RRT_LIVEMAX equ %d" % LIVE_MAX,
          "RRT_NHUE equ %d" % len(rrgal.HUES), "RRT_NBAND equ %d" % len(rrgal.BANDS),
          "RRT_NSUB equ %d" % len(rrgal.SUBS)]
    assert len(rrgal.HUES) == len(rrgal.CLASSES)
    L.append("nv_xband:                   ; rrgal.BANDS widened by BAND_SLACK: lo, hi")
    for lo, hi in rrgal.BANDS:
        L.append("    dw %d, %d" % (lo - rrgal.BAND_SLACK, hi + rrgal.BAND_SLACK))
    for i, k in enumerate(FIELDS):
        L.append("RRT_F_%s equ %d" % (k.upper(), i + 1))
    for i, k in enumerate(OUTCOMES):
        L.append("RRT_O_%s equ %d" % (k, i))
    import rrpanel
    L.append("nv_sfont:                   ; the cockpit's small font (rrpanel.SFONT)")
    sf = rrpanel.sfont_bytes()
    assert len(sf) == 66 * 3
    r = N.GDOT_ROWS                     # (17.12.1.4) glyph 66: the centred dot
    sf += bytes(((r[0] << 4) | r[1], (r[2] << 4) | r[3], (r[4] << 4) | r[5]))
    for k in range(0, len(sf), 12):
        L.append("    db " + ", ".join(str(b) for b in sf[k:k + 12]))
    L.append("NV_GDOT equ %d                ; nv_gput's code for it (rrnav.VIS_DOT)" % N.VIS_DOT)
    L.append("NV_GDOTG equ 66               ; its glyph: the small font's, nv_gdot8")
    L.append("nv_gdot8:                   ; the dot on Hercules' 8 x 8 (rrnav.GDOT8)")
    L.append("    db " + ", ".join("%d" % b for b in N.GDOT8))
    assert THR_MODELS[:3] == [0, 1, 2] and THR_MODELS[3:] == list(range(THR_MODELS[3], THR_MODELS[3] + len(THR_MODELS) - 3))
    L.append("nv_sthr:                    ; a hull's THREAT by tier band, 2 bits a band (19.11.4)")
    L.append("    db " + ", ".join("%d" % b for b in thr_row()))
    L.append("nv_tlab:")
    for lab in LABELS:
        L.append("    db '%s', 0" % lab)
    open(os.path.join(outdir, "rrtext.inc"), "w").write("\n".join(L) + "\n")
    return len(b)


def selfcheck():
    es = load()
    b = pack(es)
    u = unpack(b)
    n = 0
    for e in es:
        key = ident(e)
        if key is None:
            continue
        n += 1
        assert len(entry(e)) + LIVE_MAX <= 496, "%s: over the panel record's 496" % e["name"]
        if e["type"] == "ship":
            assert key not in u, "%s: a ship's scan in the TEXT part" % e["name"]
            assert len(entry(e)) <= SHIPROOM and not [k for k, _ in e["fields"] if k in SHIP_LIVE]
            continue
        g = u[key]
        assert g["para"] == e["para"] and len(g["fields"]) == len(e["fields"]), e["name"]
        assert [o for o, _ in g["opts"]] == [o for o, _ in e["opts"]], e["name"]
    import rrgal
    for k, i, t in rrgal.template_rows():          # the templates, as packed
        at = next(struct.unpack_from("<H", b, 8 + 4 * j + 2)[0] for j in range(b[6])
                  if b[8 + 4 * j:10 + 4 * j] == bytes([k, i]))
        assert b[at:at + len(t)] == t, (k, i)
    pois = {i for (k, i) in u if k == TK_POI}
    assert pois == set(range(N.REG_N)), "a POI of the REGULUS body has no scan (18.26.3)"
    assert not [i for (k, i) in u if k == TK_SHIP], "a ship's scan in the TEXT part (19.11.3)"
    sc = unpack_topic(topic_bytes("SHIPS"))["entries"]        # ...SHIPS' SCANs
    sk = TOPICS["SHIPS"][1].index("SCAN") + 1
    assert sorted(i for (k, i) in sc if k == sk) == sorted(SHIPS.values()), "a hull with no scan"
    for e in ship_entries():
        g = sc[(sk, SHIPS[e["name"]])]
        assert g["title"] == e["name"] and g["para"] == e["para"] and g["fields"] == sorted(
            e["fields"], key=lambda kv: FIELDS.index(kv[0])), e["name"]
        assert "faction" not in dict(g["fields"]), "%s: FACTION is live" % e["name"]
    bad = ship_facts()                  # (19.11.4) the blocks against rrsim's table
    assert not bad, "; ".join(bad)
    for e in ship_entries():
        assert not [k for k, _ in sc[(sk, SHIPS[e["name"]])]["fields"] if k in SHIP_LIVE], e["name"]
    assert (TK_PIRATE, 0) in u
    assert u[(TK_POD, 0)]["title"] == "CARGO POD" and not u[(TK_POD, 0)]["fields"]
    assert u[(TK_FIELD, 0)]["title"] == "DEBRIS" and not u[(TK_FIELD, 0)]["fields"]
    print("rrtext selfcheck: %d entries, %d bytes (of %d), every POI and ship class" % (n, len(b), MAXSIZE))
    tot = topic_selfcheck()
    print("rrtext selfcheck: %d topics, %d bytes unpacked (each under %d), every class, "
          "page and background" % (len(TOPICS), tot, TOPIC_MAX))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", metavar="DIR")
    # which half --emit writes: the Makefile has ONE rule per half, so that
    # under -j no file is ever written by two recipes at once (the race that
    # truncated rrtopic.inc while rrshl.bin assembled: RRTK_RATE undefined)
    ap.add_argument("--part", choices=("text", "topics", "all"), default="all")
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("--topic", metavar="NAME")
    a = ap.parse_args()
    if a.topic:
        t = unpack_topic(topic_bytes(a.topic))
        for (k, i), e in sorted(t["entries"].items()):
            for form in (0, 1):
                print("== %s %d (%d wide) %s / %s" % (TOPICS[a.topic][1][k - 1], i,
                                                     t["widths"][form], e["title"], e["sub"]))
                for p in e["paras"]:
                    for x in p[1 + form]:
                        print("   |%s|" % x)
            for lab, oc in e["opts"]:
                print("   > %s -> %s" % (lab, TOPIC_OUTCOMES[oc]))
    if a.selfcheck:
        selfcheck()
    if a.emit:
        if a.part != "topics":
            print("rrtext: %d bytes -> %s" % (emit(a.emit), a.emit))
        if a.part != "text":
            print("rrtext: topics %s bytes -> %s" % (emit_topics(a.emit), a.emit))


if __name__ == "__main__":
    main()
