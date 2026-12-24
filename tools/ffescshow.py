#!/usr/bin/env python3
"""ESCAPEMENT's SHOW for its table file: the displays' pages and clips, the bank and the
songs, attract, the help pages (docs/FLIPPER-SPEC.md 115, 116).

    from ffescshow import ...               tools/ffesc.py puts these in fftable's place
    python3 tools/ffescshow.py --selfcheck  the pages against eclips.py's own drawing of
                                            them, the sizes, and that no song can be
                                            played in a fitting it has not got
    python3 tools/ffescshow.py --report     what each part takes

Where each thing comes from (under docs/plans/floppy-flipper/esc/):
  the pages, the clips  clips/escenes.json, clips/*.json (clips/ECLIPS.md)
  the sound             music/emusic.py, bank.bmb, *.bmu, sfx.map (music/EMUSIC.md)
  attract               eshow.py (ATTRACT.md)
  the help pages        ehelp.py
The numbers all of them go by are apps/flipper/ffescb.inc's.
"""
import copy
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
DIR = ROOT / "docs/plans/floppy-flipper/esc"
_M = {}


def numbers():
    """ffescb.inc's names -> their numbers, and "FFWP_ORDER", the pages' names in order."""
    if "n" not in _M:
        out, order = {}, []
        for line in (ROOT / "apps/flipper/ffescb.inc").read_text().splitlines():
            code = line.split(";", 1)[0]
            m = re.match(r"^(\w+)\s+equ\s+(.+)", code)
            if m:
                e = re.sub(r"\b0([0-9A-Fa-f]+)h\b", r"0x\1", m.group(2).strip())
                try:
                    out[m.group(1)] = eval(e, {}, dict(out))      # noqa: S307
                except (NameError, SyntaxError):
                    pass
            m = re.match(r"^\s+FFWP\s+([\w, ]+)$", code)
            if m:
                order += m.group(1).lower().replace(" ", "").split(",")
        out.update({"FFWP_" + n.upper(): i for i, n in enumerate(order)}, FFWP_ORDER=order)
        _M["n"] = out
    return _M["n"]


N = numbers()
PAGE_ORDER = N["FFWP_ORDER"]
PAGE_VALUES = {k[5:]: v for k, v in N.items() if k.startswith("FFWV_")}


def module(name, path):
    """A module of the design's, by its path (each loads its own neighbours)."""
    if name not in _M:
        spec = importlib.util.spec_from_file_location(name, DIR / path)
        _M[name] = m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    return _M[name]


# --------------------------------------------------------------------------
# the displays
# --------------------------------------------------------------------------
CLIPS = ["stopped", "wound", "run", "lid", "back", "midnight", "runs", "missed", "tilt", "gameover"]    # FFZC_* less one


def scenes():
    return json.loads((DIR / "clips/escenes.json").read_text())


def widest():
    """escenes.json's own, and what the engine has more: a game may be of five balls."""
    w = {k: v for k, v in scenes()["widest"].items()}
    w.update(BALLS=1, J0=1, J1=1, J2=1, J3=1, J4=1)
    w["newhigh", "SCORE"] = 9                      # (inside its frame)
    return w


def words(page, e):
    """BALL n OF 3: how many balls a game has is the player's option."""
    return e["s"].replace("OF 3", "OF {BALLS}") if page == "hold" else None


def pages_blob():
    import ffpages
    w = widest()
    unknown = set(scenes()["values"]) ^ (set(PAGE_VALUES) - {"BALLS"})
    if unknown:
        raise SystemExit("ffescshow: ffescb.inc's FFWV_* and escenes.json's values differ in %s" % sorted(unknown))
    return ffpages.pack(scenes(), PAGE_ORDER, PAGE_VALUES, w, constant=("BALLS",), rename=words)


def clip_blob(card=None):
    import ffdmd
    blob, clips = ffdmd.build([DIR / "clips" / (n + ".json") for n in CLIPS], quiet=True)
    assert all(m["fps"] == 12 for m, _, _ in clips)
    a = _M["A"]
    if [a["FFZC_" + n.upper()] for n in CLIPS] != list(range(1, len(CLIPS) + 1)):
        raise SystemExit("ffescshow: the clips are not in FFZC_*'s order")
    assert struct.unpack_from("<H", blob, 4)[0] == len(blob)
    return blob + pages_blob()                     # (ffpages.inc finds them by the clips' own length)


def desc_chunk(card, cov=0):
    """fftable's, BUT FOR THE CAMERA'S LAST LINE: it is one that has the lower display whole in view, with
    its frame. On a CGA the table's own foot (a view of 192 lines) cut the score in two where it is read
    most, over the flippers. The table's last lines, under the drain, are then out of every view: 16 of the
    CGA's, 8 of the VGA's (FLIPPER-SPEC 115.1)."""
    a = _M["A"]
    b = bytearray(_M["desc_chunk"](card, cov))
    v = lambda n: struct.unpack_from("<H", b, a[n])[0]            # noqa: E731
    line = struct.unpack_from("<H", b, a["FFP_DISP"] + 6)[0] - v("FFP_ART")
    struct.pack_into("<H", b, a["FFP_MAXLINE"], min(v("FFP_MAXLINE"), line // v("FFP_ROWL") * v("FFP_ROWL")))
    return bytes(b)


# --------------------------------------------------------------------------
# the sound
# --------------------------------------------------------------------------
OWNFX = ("KEY_LEFT", "KEY_RIGHT", "KEY_UP", "KEY_LEFT_TOP", "KEY_RIGHT_CLAW", "WINDING", "RAIL_JOINT", "FIRST_LAUNCH")
OWN_AT = dict(FFZE_TOP="KEY_LEFT_TOP", FFZE_CLAW="KEY_RIGHT_CLAW", FFZE_WIND="WINDING", FFZE_JOINT="RAIL_JOINT",
              FFZE_STOPPED="FIRST_LAUNCH")


def music():
    """-> (emusic.py, its bank, its songs, the bank's part, {song: its part}), THE FITTED SONGS WITH
    FFZM_NFIT ORDER TABLES EACH: one that has fewer goes on with its last, so that no value [fs_fit]
    is ever given is past a song's tables. `fits`: how many each has here."""
    if "music" not in _M:
        k = module("emusic", "music/emusic.py")
        bank, songs, snd, parts = k.load()
        nfit, fits = N["FFZM_NFIT"], {}
        for i, s in enumerate(songs):
            if len(s.orders) > 1:
                s = songs[i] = copy.copy(s)
                s.orders = s.orders + [s.orders[-1]] * (nfit - len(s.orders))
                parts[s.id] = k.build_song(s, bank)
            fits[s.id] = len(s.orders)
        if set(fits.values()) - {1, nfit}:
            raise SystemExit("ffescshow: a song has %s fittings, and the engine asks for %d" % (fits, nfit))
        for n, v in fits.items():                  # (...and it is so in the bytes)
            p = parts[n]
            if bool(p[11] & k.FLAG_FIT) != (v > 1):
                raise SystemExit("ffescshow: %s's flag does not say its fittings" % n)
        names = [s.id for s in songs]
        for name, song in dict(CLOCK="clock", MIDNIGHT="midnight", ATTRACT="eattract", BEST="sbest", BACK0="sback0").items():
            if N["FFZM_" + name] != names.index(song):
                raise SystemExit("ffescshow: FFZM_%s is not %s's number" % (name, song))
        if names[:3] != ["clock", "king", "green"] or names[N["FFZM_BACK0"]:][:3] != ["sback0", "sback1", "sback2"]:
            raise SystemExit("ffescshow: PICK's songs, or their ways back, do not run on")
        _M["music"] = k, bank, songs, snd, parts
        _M["fits"] = fits
    return _M["music"]


def sound():
    """What fftable.sound() returns, of esc/music: its bank and every song of it behind the first
    collision map, each on a paragraph; the events' effects and stings (FLIPPER-SPEC 115.2)."""
    k, bank, songs, snd, parts = music()
    a = _M["A"]
    names = [s.id for s in songs]
    assert len(names) <= a["FFU_MAXSONG"] and len(names) <= a["FFUC_STOP"]
    base = 160 * 320                               # (640 lines: FLIPPER-SPEC 110)
    rider, where = bytearray(), []
    for blob in [snd] + [parts[n] for n in names]:
        rider += bytes(-len(rider) % 16)
        where.append(((base + len(rider)) // 16, (len(blob) + 15) // 16))
        rider += blob
    if base + len(rider) > 0xFB00:                 # (fftable.grouped: a chunk and its read in a segment)
        raise SystemExit("ffescshow: the music is %d bytes; there is room for %d behind the map" % (len(rider), 0xFB00 - base))
    last, fxn = a["FFEV_LAST"], list(bank.sfx)
    evm, sfx, own = bytearray(b"\xff\xff" * (last + 1)), bytearray(b"\xff\x00" * (last + 1)), {}
    here = {"stop", "song", "under", "cut", "-"}   # (ffescs.inc ffzs_event does these)
    for name, no, fx, fam, prio, mus in k.load_map(bank):
        p = prio or (bank.sfx[fx].prio if fx else 0)
        assert 0 <= p <= 7, "a priority is three bits (ffabi.inc, FFE_FRAME)"
        if fam is not None and fx:                 # NAME<k>+: the first one's number less k; and one priority for all
            n, base_ = k.FAMILY[name], re.sub(r"\d+$", "", fx)
            run = [base_ + str(fam + i) for i in range(n)]
            if [fxn.index(r) for r in run] != list(range(fxn.index(fx), fxn.index(fx) + n)) or \
                    len({bank.sfx[r].prio for r in run}) != 1:
                raise SystemExit("ffescshow: %s's effects do not run on, or are not of one priority" % name)
            pair = bytes([fxn.index(fx) - fam, 0x80 | p])
        else:
            pair = bytes([fxn.index(fx), p]) if fx else b"\xff\x00"
        if no is None:
            own[name] = pair
            continue
        sfx[2 * no:2 * no + 2] = pair
        for w in mus.split(","):
            verb, _, song = w.partition("=")
            if verb == "sting" and not song.endswith("+"):
                evm[2 * no] = names.index(song)
            elif verb not in here and verb != "sting":
                raise SystemExit("ffescshow: sfx.map's %s says %r" % (name, w))
    if set(own) != set(OWNFX) or any(OWNFX[N[c]] != n for c, n in OWN_AT.items()):
        raise SystemExit("ffescshow: sfx.map's rows with no event are %s; ffescb.inc's FFZE_* are not they" % sorted(own))
    sfx += b"".join(own[n] for n in OWNFX)
    mus = struct.pack("<HHHHHHHH", *where[0], len(songs), N["FFZM_CLOCK"], a["FFU_SONG"] + 4 * len(songs), 0, N["FFZM_ATTRACT"], 0)
    mus += b"".join(struct.pack("<HH", *w) for w in where[1:]) + bytes(evm)
    return bytes(rider), mus, bytes(sfx), []


# --------------------------------------------------------------------------
# attract, and the help pages
# --------------------------------------------------------------------------
def attract_chunk():
    """FFC_ATTRACT (esc/eshow.py: its lamps' groups; its pages are pages like the others)."""
    if not (DIR / "eshow.py").exists():
        return None
    return module("eshow", "eshow.py").chunk()


def help_words():
    """The help pages (esc/ehelp.py)."""
    if not (DIR / "ehelp.py").exists():
        return None
    return module("ehelp", "ehelp.py").chunk()


def use(a):
    """The table's half of ffabi.inc, from tools/ffesc.py -> what stands in fftable's place."""
    import fftable
    _M["A"] = a
    _M.setdefault("desc_chunk", fftable.desc_chunk)
    return dict(desc_chunk=desc_chunk, clip_blob=clip_blob, sound=sound, attract_chunk=attract_chunk, help_words=help_words)


def alone():
    """(run by itself: the table's half of ffabi.inc as tools/ffesc.py hands it over)"""
    import fftable
    use(fftable.abi("ffesca.inc"))


def selfcheck():
    import ffpages
    e = module("eclips", "clips/eclips.py")
    blob = pages_blob()
    name = {v: k for k, v in PAGE_VALUES.items()}
    n = 0
    for i, pn in enumerate(PAGE_ORDER):
        p = next(q for q in scenes()["pages"] if q["name"] == pn)
        for lit in (True, False):
            ex = dict(p["example"], BALLS=3)
            want = [[int(v) for v in row] for row in e.page_dots(p, lit, **p["example"])]
            if ffpages.draw(blob, i, lambda k: ex[name[k]], lit) != want:
                raise SystemExit("ffescshow: %s (lit %d) is not eclips.py's" % (pn, lit))
            n += 1
    rider, _, _, _ = sound()
    print("ffescshow: %d pages in %d bytes, %d drawings as eclips.py's; every fitted song has %d order tables; the sound %d bytes"
          % (len(PAGE_ORDER), len(blob), n, N["FFZM_NFIT"], len(rider)))


if __name__ == "__main__":
    alone()
    if "--selfcheck" in sys.argv:
        selfcheck()
    elif "--report" in sys.argv:
        k, bank, songs, snd, parts = music()
        print("clips and pages %d (pages %d); bank %d; songs %s" % (
            len(clip_blob()), len(pages_blob()), len(snd), {s.id: len(parts[s.id]) for s in songs}))
        print("attract %d, help %d" % (len(attract_chunk() or b""), len(help_words() or b"")))
