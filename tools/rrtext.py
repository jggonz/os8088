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
"""
import argparse
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rrnav as N  # noqa: E402

TEXTFILE = os.path.join(ROOT, "apps", "regulus", "art", "scantext.txt")
MAGIC = b"RRT\x01"
TK_POI, TK_SHIP, TK_HAIL, TK_PIRATE, TK_TPL = 1, 2, 3, 4, 5   # 5: 18.9's
# field keys, in the order a panel shows them; LIVE ones NAV makes (the
# labels: rrtext.inc's nv_tlab, by key)
FIELDS = ["kind", "faction", "class", "pilot", "services", "weapons", "speed",
          "threat", "range", "danger", "hull", "shield",
          "orbit", "size", "leadsto", "transit", "planets"]    # 13-17: 18.9's
LABELS = ["KIND", "FACTION", "CLASS", "PILOT", "SERVICES", "WEAPONS", "SPEED",
          "THREAT", "RANGE", "DANGER", "HULL", "SHIELD",
          "ORBIT", "SIZE", "LEADS TO", "TRANSIT", "PLANETS"]
LIVE = ("range", "danger", "hull", "shield")
TF = {k: i + 1 for i, k in enumerate(FIELDS)}
OUTCOMES = ["CLOSE", "DOCK", "PAY"]
SHIPS = {"FIGHTER": 0, "GUNSHIP": 1, "RAIDER": 2,     # RRMDL_*, and (RR_ABI
         "CUTTER": 35, "PICKET": 36, "FRIGATE": 37}     # 47) the enemy hulls'
                                                        # PROPS ids
PILOT_SIDE = {"VANCE": 0, "KRAG": 1}                    # the ART's sides
PIC_NONE, PIC_MODEL, PIC_PLANET, PIC_FACE = 0, 1, 2, 3
MAXVAL, MAXPARA, MAXOPT = 40, 240, 4
MAXSIZE = 7168 - 1536   # MODELS' first 7KB (6 until RR_ABI 47) less the loader's room (rr_artld;
                        # regulus.asm RR_TEXT_MAX); the console form's
                        # save-under lies above it (rrnavp.inc NVP_SAVE), and
                        # NAV's expansion buffer (18.9) in the loader's room's
                        # last 192 bytes, free once the door has read the part
EXPBUF = 7168 - 192     # MODELS: where a generated POI's entry is expanded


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
            if key not in LIVE:
                cur["fields"].append((key, val))
    return out


def ident(e, sy=N.KESTREL):
    names = [p["name"] for p in sy["pois"]]
    if e["type"] == "scan":
        return TK_POI, names.index(e["name"])
    if e["type"] == "ship":
        return TK_SHIP, SHIPS[e["name"]]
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
    idx = [(ident(e), entry(e)) for e in entries if ident(e) is not None]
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

    def z(at):
        e = b.index(0, at)
        return b[at:e].decode(), e + 1
    for k in range(n):
        kind, i, off = struct.unpack_from("<BBH", b, 8 + 4 * k)
        if kind == TK_TPL:
            continue                    # (templates: rrgal.expand reads them)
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
        out[(kind, i)] = dict(pic=pic, picid=picid, title=title, fields=fields, para=para, opts=opts)
    return out


def emit(outdir):
    os.makedirs(outdir, exist_ok=True)
    b = pack(load())
    open(os.path.join(outdir, "rrtext.bin"), "wb").write(b)
    L = ["; rrtext.inc - GENERATED by tools/rrtext.py --emit. REGULUS-SPEC 17.12.",
         "RRT_TK_POI equ %d" % TK_POI, "RRT_TK_SHIP equ %d" % TK_SHIP,
         "RRT_TK_HAIL equ %d" % TK_HAIL, "RRT_TK_PIRATE equ %d" % TK_PIRATE,
         "RRT_SIZE equ %d" % len(b), "RRT_MAX equ %d" % MAXSIZE]
    import rrgal                        # THE EXPANDER's (REGULUS-SPEC 18.9)
    L += ["RRT_TK_TPL equ %d" % TK_TPL, "RRT_TPL_HAIL equ %d" % rrgal.TPL_HAIL_ID,
          "RRT_EXPBUF equ %d" % EXPBUF, "RRT_SECS_NONE equ %d" % rrgal.SECS_NONE,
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
    assert {i for (k, i) in u if k == TK_SHIP} == set(SHIPS.values())
    assert (TK_PIRATE, 0) in u
    print("rrtext selfcheck: %d entries, %d bytes (of %d), every POI and ship class" % (n, len(b), MAXSIZE))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", metavar="DIR")
    ap.add_argument("--selfcheck", action="store_true")
    a = ap.parse_args()
    if a.selfcheck:
        selfcheck()
    if a.emit:
        print("rrtext: %d bytes -> %s" % (emit(a.emit), a.emit))


if __name__ == "__main__":
    main()
