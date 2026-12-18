#!/usr/bin/env python3
"""rrfactionart.py - Regulus Run's FACTION SHIP PROTOTYPES: the hulls of
apps/regulus/models/proto/, proved, costed and pictured beside the existing
ships (docs/plans/completed/REGULUS-FACTION-SHIPS.md).

    python3 tools/rrfactionart.py --selfcheck          proofs, limits, guest slot, cost bar
    python3 tools/rrfactionart.py report [NAME ...]    counts, bytes, cost (rrshipart's table)
    python3 tools/rrfactionart.py lineup --out DIR     a line-up a adapter: new and existing at 1 km
    python3 tools/rrfactionart.py sheets --out DIR [NAME ...]   rrprops' contact sheets (3 adapters)
    python3 tools/rrfactionart.py turn --out DIR [NAME ...]     rrprops' turntables (3 adapters)
    python3 tools/rrfactionart.py turnaround --out DIR [NAME ...]  rrshipart's turnaround sheet
    python3 tools/rrfactionart.py packed               what the PROPS part would grow by, packed
    python3 tools/rrfactionart.py liveries --out DIR [NAME ...]  each hull in every livery
                                                       (REGULUS-SPEC 11.6.3), a sheet an adapter

Host side, standard library only. PROMOTED (2026-12-08, REGULUS-SPEC
11.6.2): eleven of the twelve now live in models/ships/ and are props 38-48;
`wasp` alone stays in proto/, not wired. What follows was true of all twelve
before the promotion and is still true of proto/: proto/ is outside models/ (held equal to RRMDL_*), outside models/props/
(packed whole by `rrmodel.py props`) and outside models/ships/ (whose
files PROP_IDS names one by one), so `make regulus` and its gates never
see these files. The models are drawn and costed by exactly the tools the
shipped hulls were (rrrender through rrprops' counting wrapper, the props'
rule `19k + faces x 5k + rows x 430` at 1 km over 48 poses); this script
only teaches those tools where proto/ is.

The bar a prototype is held to (REGULUS-PROPS 1, the brief): every level
inside rrmodel's limits (24/12/6 faces, 20 vertices, 4 hulls, 32 edges),
proved (cull, separation, draw order), the blob inside R3D's 1,024-byte
guest slot, and at 1 km its mean AND worst at or under the built-in
gunship's (the Brick, the dearest built-in ship) on every adapter.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rrmodel as RM      # noqa: E402
import rrprops as P       # noqa: E402
import rrshipart as S     # noqa: E402

PROTO_DIR = os.path.join(S.MODELS, "proto")
ADS = ("cga", "herc", "planar16")
ADNAME = {"cga": "CGA", "herc": "HERC", "planar16": "VGA"}

# the prototypes, in the plan's order: (model, faction slot, role)
PROTOS = [
    ("bigbox",  "THE ORG",    "heavy: the flying outlet"),
    ("dropvan", "THE ORG",    "civil: delivery van"),
    ("prowler", "THE FEDS",   "interceptor: light bar"),
    ("warden",  "THE FEDS",   "heavy: saucer and nacelles"),
    ("jalopy",  "SCALLYWAGS", "smuggler: kit-bashed disc"),
    ("mattock", "GORSE CO",   "civil: mining tug"),
    ("skip",    "GORSE CO",   "civil: ore hauler"),
    ("jerrycan", "GORSE CO",   "civil: fuel tanker"),
    ("liner",   "MERIDIAN",   "civil: cruise liner"),
    ("bulker",  "MERIDIAN",   "civil: bulk trader"),
    ("talon",   "THE KLANG",  "warrior: bird of prey"),
    ("wasp",    "SLOT 6B",    "drone mother"),
]
NAMES = [p[0] for p in PROTOS]
EXISTING = ["fighter", "gunship", "raider", "cutter", "picket", "frigate"]
BAR = "gunship"           # the dearest built-in ship: the cost bar


def _path_of(name, _orig=S.path_of):
    p = os.path.join(PROTO_DIR, name + ".rrm")
    return p if os.path.exists(p) else _orig(name)


S.path_of = _path_of      # rrshipart (and so rrprops' cache) now finds proto/
S.ROLE.update({n: "%s - %s" % (s, r) for n, s, r in PROTOS})
for _n in EXISTING:
    S.ROLE.setdefault(_n, "EXISTING")


def model(name):
    return S.model(name)


def check(names):
    fails = []
    bar = S.costs(BAR)
    for n in names:
        try:
            model(n)
        except RM.ModelError as e:
            fails.append("%s: REFUSED %s" % (n, e))
            continue
        lv, rad, nb = S.counts(n)
        if nb > RM.PROP_GUEST:
            fails.append("%s: %d bytes, over R3D's %d-byte guest slot" % (n, nb, RM.PROP_GUEST))
        if lv[0]["faces"] > S.NEAR_FACES or lv[0]["edges"] > S.NEAR_EDGES:
            print("rrfactionart: note %s: near %d faces / %d edges, over the flyable classes' "
                  "%d / %d (inside rrmodel's limits)" % (n, lv[0]["faces"], lv[0]["edges"],
                                                         S.NEAR_FACES, S.NEAR_EDGES))
        c = S.costs(n)
        for ad in ADS:
            if c[ad][0] > bar[ad][0] or c[ad][1] > bar[ad][1]:
                fails.append("%s: %s %d/%dk over the %s's %d/%dk" % (
                    n, ADNAME[ad], c[ad][0] / 1000, c[ad][1] / 1000, BAR,
                    bar[ad][0] / 1000, bar[ad][1] / 1000))
    return fails


def lineup(names, adapter, out, r=2000):
    """One adapter: a row a hull (new first, then the existing six), the
    near level at 1 km in four poses, labelled with its faction slot."""
    poses = [("3/4 FRONT", 150, 14, 0), ("SIDE", 64, 6, 0), ("REAR 3/4", -36, 26, 20),
             ("TOP", 0, 58, 0)]
    cw, ch = (112, 64) if adapter == "herc" else (64, 44)
    tiles = {}
    for n in names:
        model(n)
        for pz in poses:
            fr, _, _ = P.draw(n, adapter, r, pz[1], pz[2], pz[3], 0)
            tiles[(n, pz[0])] = S._crop(fr, cw, ch, 2, adapter)
    tw = max(t[1] for t in tiles.values())
    th = max(t[2] for t in tiles.values())
    gap, left, top = 3, 250, 40
    W = left + len(poses) * (tw + gap) + 8
    H = top + len(names) * (th + gap) + 12
    cv = P.blank(W, H, S.BG)
    P.text(cv, 4, 4, "%s  AT 1 KM  NEAR LEVEL  NEW HULLS THEN EXISTING" % ADNAME[adapter], 2,
           (255, 220, 120))
    for pi, pz in enumerate(poses):
        P.text(cv, left + pi * (tw + gap), 22, pz[0], 2)
    slot = {n: s for n, s, _ in PROTOS}
    for i, n in enumerate(names):
        y = top + i * (th + gap) + (12 if n in EXISTING else 0)
        if n == EXISTING[0] and i:
            P.text(cv, 4, y - 11, "EXISTING", 2, (255, 220, 120))
        P.text(cv, 4, y + th // 2 - 12, n, 3)
        P.text(cv, 4, y + th // 2 + 6, slot.get(n, "BUILT IN" if n in ("fighter", "gunship", "raider")
                                                else "SHIPS ART"), 2, (160, 200, 255))
        for pi, pz in enumerate(poses):
            rows, w, h = tiles[(n, pz[0])]
            P.paste(cv, rows, left + pi * (tw + gap), y)
    p = os.path.join(out, "lineup_%s.png" % ADNAME[adapter].lower())
    P.write_png(p, W, H, [bytes(rw) for rw in cv])
    return p


def liveries(names, adapter, out, r=2000):
    """REGULUS-SPEC 11.6.3: a row a hull, a column a livery (0 as authored,
    then rrmodel.LIVERY_FACTIONS'), the near level at 1 km, one pose - the
    picture of what r3_gload's material map makes of each hull."""
    import rrrender as R
    cols = [0] + list(range(1, len(RM.LIVERY_FACTIONS) + 1))
    cw, ch = (112, 64) if adapter == "herc" else (64, 44)
    tiles = {}
    for n in names:
        for k in cols:
            sc = {"objects": [{"model": n, "livery": k, "level": 0, "centre": (0, 0, r),
                               "basis": R.euler_basis(150, 14, 0), "range": r}],
                  "light": R.DEFAULT_LIGHT}
            tiles[(n, k)] = S._crop(R.render(sc, adapter), cw, ch, 2, adapter)
    tw = max(t[1] for t in tiles.values())
    th = max(t[2] for t in tiles.values())
    gap, left, top = 3, 120, 40
    W = left + len(cols) * (tw + gap) + 8
    H = top + len(names) * (th + gap) + 8
    cv = P.blank(W, H, S.BG)
    P.text(cv, 4, 4, "%s  LIVERIES  AT 1 KM" % ADNAME[adapter], 2, (255, 220, 120))
    for ci, k in enumerate(cols):
        P.text(cv, left + ci * (tw + gap), 22, "AUTHORED" if not k else
               RM.LIVERY_FACTIONS[k - 1][:10], 2)
    for i, n in enumerate(names):
        y = top + i * (th + gap)
        P.text(cv, 4, y + th // 2 - 6, n, 3)
        for ci, k in enumerate(cols):
            rows, w, h = tiles[(n, k)]
            P.paste(cv, rows, left + ci * (tw + gap), y)
    p = os.path.join(out, "liveries_%s.png" % ADNAME[adapter].lower())
    P.write_png(p, W, H, [bytes(rw) for rw in cv])
    return p


def packed():
    """The PROPS part as `rrmodel.py props` builds it, and the same part with
    the prototypes NOT yet in it (since 11.6.2, `wasp`) appended, each packed
    as the Makefile packs the part (PKGZ's lz4, tools/os88lz.py if present)."""
    part, info = RM.props_part(bumps={i: RM.prop_bump(20) for i in RM.PROP_IDS})
    left = [n for n in NAMES if n not in RM.PROP_IDS.values()]
    extra = b"".join(RM.model_bytes(model(n)) for n in left)
    grown = part + extra + b"\0" * (RM.PROP_ROW * len(left))
    out = ["PROPS part today: %d bytes raw (%d models)" % (len(part), len(info)),
           "prototypes: %d bytes of blobs + %d of directory rows = %d raw"
           % (len(extra), RM.PROP_ROW * len(left), len(extra) + RM.PROP_ROW * len(left))]
    try:
        import os88lz as LZ
        a, b = len(LZ.lz4_compress(part)), len(LZ.lz4_compress(grown))
        out.append("packed (os88lz): %d -> %d bytes, +%d" % (a, b, b - a))
    except Exception as e:      # noqa: BLE001 - a missing packer is reported, not fatal
        out.append("packed: no packer (%s)" % e)
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selfcheck", action="store_true")
    ap.add_argument("cmd", nargs="?", choices=("report", "lineup", "sheets", "turn",
                                               "turnaround", "packed", "liveries"))
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default=".")
    ap.add_argument("--adapter", action="append")
    a = ap.parse_args()
    names = a.names or NAMES
    ads = a.adapter or list(ADS)
    if a.selfcheck:
        f = check(names)
        for x in f:
            print("rrfactionart: FAIL", x)
        if f:
            return 1
        print("rrfactionart: selfcheck ok (%d prototypes proved, in the guest slot, at or under "
              "the %s's cost on 3 adapters)" % (len(names), BAR))
        return 0
    if a.cmd in ("lineup", "sheets", "turn", "turnaround", "liveries"):
        os.makedirs(a.out, exist_ok=True)
    if a.cmd == "report":
        print(S.report(names if a.names else NAMES + EXISTING))
    elif a.cmd == "lineup":
        for ad in ads:
            print("wrote", lineup((a.names or NAMES) + EXISTING, ad, a.out))
    elif a.cmd in ("sheets", "turn"):
        for n in names:
            model(n)
            for ad in ads:
                print("wrote", (P.sheet if a.cmd == "sheets" else P.turn)(n, ad, a.out))
    elif a.cmd == "turnaround":
        for n in names:
            print("wrote", S.turnaround(n, a.out, ads))
    elif a.cmd == "liveries":
        for ad in ads:
            print("wrote", liveries(a.names or ["fighter", "gunship", "raider", "cutter",
                                                 "picket", "frigate", "wren", "atlas",
                                                 "prowler", "bigbox", "talon"], ad, a.out))
    elif a.cmd == "packed":
        print(packed())
    return 0


if __name__ == "__main__":
    sys.exit(main())
