#!/usr/bin/env python3
"""rrtext.py - Regulus Run's PANEL TEXT: apps/regulus/art/scantext.txt
converted into the TEXT part the spine reads into MODELS at the door
(REGULUS-SPEC 17.12, 17.13; Wave N6). Deterministic; standard
library only.

    python3 tools/rrtext.py --emit DIR      DIR/rrtext.bin (the part) and
                                            DIR/rrtext.inc (NAV's equates)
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
there moves here), the typed ones listed in TYPED until the keyboard
rework gives them a table of their own.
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
SHIPS = {"FIGHTER": 0, "GUNSHIP": 1, "RAIDER": 2,     # RRMDL_*, and (RR_ABI
         "CUTTER": 35, "PICKET": 36, "FRIGATE": 37,     # 47) the enemy hulls'
         "BIGBOX": 38, "PROWLER": 39, "WARDEN": 40,     # PROPS ids; (RR_ABI
         "JALOPY": 41, "TALON": 42, "DROPVAN": 43,      # 102) the faction
         "MATTOCK": 44, "SKIP": 45, "JERRYCAN": 46,     # hulls'. Their scans
         "LINER": 47, "BULKER": 48}                     # are SHIPS' SCAN
                                                        # entries, not the
                                                        # TEXT part's (19.11.3)
SHIP_LIVE = ("faction",)        # (RR_ABI 102) a ship's FACTION is LIVE - the
                                # one flying it (SCR's nv_live); the block's
                                # line is the prototype's
PILOT_SIDE = {"VANCE": 0, "KRAG": 1}                    # the ART's sides
PIC_NONE, PIC_MODEL, PIC_PLANET, PIC_FACE = 0, 1, 2, 3
MAXVAL, MAXPARA, MAXOPT = 40, 240, 4
MAXSIZE = 7168 - 1536   # MODELS' first 7KB (6 until RR_ABI 58) less the loader's room (rr_artld;
                        # regulus.asm RR_TEXT_MAX); the console form's
                        # save-under lies above it (rrnavp.inc NVP_SAVE), and
                        # NAV's expansion buffer (18.9) in the loader's room's
                        # last 192 bytes, free once the door has read the part
EXPBUF = 7168 - 192     # MODELS: where a generated POI's entry is expanded
SHIPBUF = MAXSIZE       # MODELS: where a ship's scan is copied out of the
SHIPROOM = EXPBUF - SHIPBUF     # store (RR_ABI 102, 19.11.3): the loader's
                                # room up to the expander's buffer

# --- THE TOPICS (REGULUS-SPEC 19.11) ----------------------------------------
TOPICDIR = os.path.join(ROOT, "apps", "regulus", "art", "topics")
SPINE = os.path.join(ROOT, "apps", "regulus", "regulus.asm")
TOPIC_MAGIC = b"RRK\x01"
TOPIC_HEAD = 12
TOPICS = {"TUTOR": (1, ["PAGE"]), "STORY": (2, ["NODE"]),  # NODE: rrtalk.py's          # id, kinds
          "SHIPS": (3, ["STORE", "CLASS", "PILOT", "PERKS", "SEED",
                        "SCAN"]),       # SCAN: a hull's scan, the TEXT part's
                                        # entry form (RR_ABI 102, 19.11.3)
          "STATION": (4, ["GREET", "STUB"]),
          "HAILS": (5, ["NODE"]), "PARLEY": (6, ["NODE"])}     # NODE: rrtalk.py's (REGULUS-SPEC 21.3:
                                        # the stations' hails; the parleys -
                                        # two topics, one outgrew 8704 bytes)
TALK_TOPICS = ("STORY", "HAILS", "PARLEY")      # the topics whose entries are talks' NODES
TOPIC_ORDER = sorted(TOPICS, key=lambda t: TOPICS[t][0])           # the parts'
TOPIC_OUTCOMES = ["CLOSE", "NEXT"]
TOPIC_WIN = 6144        # MODELS: the window's first byte (the console form's
TOPIC_ROOM = 16384 - TOPIC_WIN  # save-under's region, up to the PROPS)
TOPIC_MAX = TOPIC_ROOM - 1536   # op_into's room: a part's length + 1,536
MAXTITLE, MAXPTEXT = 36, 400
NR_LINES = 3            # the NEW RUN pages' body lines (SHIPS: rrtitle.newrun_rows)

# THE KEYS: a held key's name is its scancode's, read out of rr_keys (RRKEY
# scancode, RRIN_bit); a pair of bits reads 'A AND Z', two keys on one bit
# 'CTRL OR X'. The typed keys have no table on the guest yet (17.5, 19.12)
SCAN_NAME = {0x50: "DOWN", 0x48: "UP", 0x4B: "LEFT", 0x4D: "RIGHT", 0x10: "Q",
             0x12: "E", 0x1E: "A", 0x2C: "Z", 0x39: "SPACE", 0x1D: "CTRL",
             0x2D: "X", 0x0F: "TAB", 0x21: "F", 0x31: "N", 0x24: "J",
             0x1C: "ENTER", 0x30: "B"}
HELD = {"PITCH": ("PITCH_DN", "PITCH_UP"), "YAW": ("YAW_L", "YAW_R"),
        "ROLL": ("ROLL_L", "ROLL_R"), "THRUST": ("THR_UP", "THR_DN"),
        "FIRE1": ("FIRE1",), "FIRE2": ("FIRE2",), "NEXT": ("NEXT",),
        "FLARE": ("FLARE",), "NAV": ("NAV",), "JUMP": ("JUMP",), "ACT": ("ACT",),
        "BURN": ("BURN",)}
TYPED = {"MAP": "M", "SCAN": "S", "HAIL": "C", "ROUTE": "P", "HOLD": "I",
         "HELP": "H", "TALK": "T", "SAVE": "F10", "QUIT": "ESC", "DEBUG": "SHIFT+F10",
         "SALVAGE": "R",        # (RR_ABI 96: rrship.SALV_KEY, 12.10.10)
         "GALAXY": "G"}         # (18.19: the galaxy map, in a run)


def spine_keys(path=SPINE):
    """rr_keys as the spine assembles it: [(scancode, RRIN name)]"""
    out = []
    for line in open(path):
        m = re.match(r"\s*RRKEY\s+(0x[0-9A-Fa-f]+|\d+)\s*,\s*RRIN_(\w+)", line)
        if m:
            out.append((int(m.group(1), 0), m.group(2)))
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
    out.update(TYPED)
    out.update({k + "/": v for k, v in TYPED.items()})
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
                       paras=[""], opts=[], pic=PIC_NONE, picid=0, lists={}, forced={})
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


def topic_entry(e, widths):
    if "raw" in e:                      # (a conversation's NODE: rrtalk's)
        return e["raw"]
    b = bytearray([e["pic"], e["picid"]]) + e["title"].encode() + b"\0" + e["sub"].encode() + b"\0"
    b.append(len(e["paras"]))
    for k, p in enumerate(e["paras"]):
        b += p.encode() + b"\0"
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
        paras = []
        for _ in range(npara):
            text, at = z(at)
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
        ents[(kind, i)] = dict(pic=pic, picid=picid, title=title, sub=sub, paras=paras, opts=opts)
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


def store_offsets():
    """THE TOPIC STORE's layout (19.11.2): {id: offset, '_end': its bytes}"""
    out, at = {}, 0
    for name in TOPIC_ORDER:
        out[TOPICS[name][0]] = at
        at += (len(topic_bytes(name)) + 15) & ~15
    out["_end"] = at
    return out


def emit_topics(outdir):
    L = ["; rrtopic.inc - GENERATED by tools/rrtext.py --emit. REGULUS-SPEC 19.11.",
         "RRK_N equ %d" % len(TOPICS), "RRK_WIN equ %d" % TOPIC_WIN,
         "RRK_ROOM equ %d" % TOPIC_ROOM, "RRK_MAX equ %d" % TOPIC_MAX,
         "RRK_HEAD equ %d" % TOPIC_HEAD]
    sizes, at = [], 0
    for name in TOPIC_ORDER:
        tid, kinds = TOPICS[name]
        b = topic_bytes(name)
        open(os.path.join(outdir, "rrtopic%d.bin" % tid), "wb").write(b)
        t = unpack_topic(b)
        L += ["RRK_%s equ %d" % (name, tid), "RRK_%s_SIZE equ %d" % (name, len(b)),
              "RRK_%s_WN equ %d" % (name, t["widths"][0]), "RRK_%s_WW equ %d" % (name, t["widths"][1])]
        L += ["RRK_%s_%s equ %d" % (name, k, j + 1) for j, k in enumerate(kinds)]
        L.append("RRK_T%d_OFF equ %d" % (tid, at))      # its place in THE STORE
        at += (len(b) + 15) & ~15                        # (19.11.2), paragraphs
        sizes.append(len(b))
    L.append("RRK_STORE equ %d" % at)
    L += ["RRK_O_%s equ %d" % (k, i) for i, k in enumerate(TOPIC_OUTCOMES)]
    import rrtalk                                        # THE CONVERSATIONS'
    L += rrtalk.emit_inc()                               # (REGULUS-SPEC 20)
    open(os.path.join(outdir, "rrtalkd.inc"), "w").write("\n".join(rrtalk.emit_data()) + "\n")
    L.append("RRK_NRL equ %d" % NR_LINES)
    open(os.path.join(outdir, "rrtopic.inc"), "w").write("\n".join(L) + "\n")
    return sizes


def topic_selfcheck():
    K = keys()
    assert sorted(spine_keys()) and all(sc in SCAN_NAME for sc, _ in spine_keys()), \
        "rr_keys names a scancode SCAN_NAME has not got"
    assert set(b for v in HELD.values() for b in v) <= {b for _, b in spine_keys()}, \
        "HELD names a bit rr_keys has not got"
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
        assert (3, bg) in ships
    assert K["THRUST"] == "A AND Z" and K["FIRE2"] == "CTRL OR X"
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
            if key not in LIVE and not (cur["type"] == "ship" and key in SHIP_LIVE):
                cur["fields"].append((key, val))
    return out


def ident(e, sy=N.KESTREL):
    names = [p["name"] for p in sy["pois"]]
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
    for k in range(0, len(sf), 12):
        L.append("    db " + ", ".join(str(b) for b in sf[k:k + 12]))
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
        assert len(entry(e)) + 48 <= 496, "%s: over the panel record's 496" % e["name"]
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
    assert pois == set(range(len(N.KESTREL["pois"]))), "a POI of KESTREL has no scan"
    assert not [i for (k, i) in u if k == TK_SHIP], "a ship's scan in the TEXT part (19.11.3)"
    sc = unpack_topic(topic_bytes("SHIPS"))["entries"]        # ...SHIPS' SCANs
    sk = TOPICS["SHIPS"][1].index("SCAN") + 1
    assert sorted(i for (k, i) in sc if k == sk) == sorted(SHIPS.values()), "a hull with no scan"
    for e in ship_entries():
        g = sc[(sk, SHIPS[e["name"]])]
        assert g["title"] == e["name"] and g["para"] == e["para"] and g["fields"] == sorted(
            e["fields"], key=lambda kv: FIELDS.index(kv[0])), e["name"]
        assert "faction" not in dict(g["fields"]), "%s: FACTION is live" % e["name"]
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
        print("rrtext: %d bytes -> %s" % (emit(a.emit), a.emit))
        print("rrtext: topics %s bytes -> %s" % (emit_topics(a.emit), a.emit))


if __name__ == "__main__":
    main()
