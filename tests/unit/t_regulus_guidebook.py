#!/usr/bin/env python3
"""t_regulus_guidebook - Regulus Run's design guide (tools/rrguidebook.py,
`make regulusguide`) cannot silently fall behind the game's tables.

Host only, sources only (nothing under build/ is read or written):

  * the generator runs and its page names EVERY row of the tables it is
    about - each player class, each enemy and civil hull (rrsim.SHIP_NAMES),
    weapon, utility, part, faction, pilot, trade good and catalogue entry -
    the list read HERE from rrship/rrsim/rrfac, not from the generator, and
    each row's anchor AND its name both on the page;
  * the page is self-contained: no external src/href (only data: URIs and
    in-page anchors), and every in-page link resolves to an id;
  * it is deterministic: two builds, the same bytes;
  * RED ARMS: a page built with one weapon, one pilot and one enemy hull
    hidden is caught naming each; a page with a link to nowhere is caught.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from harness import check, eq, done                         # noqa: E402
import rrguidebook as G                                     # noqa: E402
import rrship as SH                                         # noqa: E402
import rrsim as S                                           # noqa: E402
import rrfac as F                                           # noqa: E402


def rows():
    """(anchor, name) of every row the page must carry, from the tables."""
    out = [("ship-" + G.slug(c["name"]), c["name"]) for c in SH.CLASSES]
    out += [("hull-" + G.slug(n), n.upper()) for n in S.SHIP_NAMES]
    out += [("weapon-" + G.slug(w["name"]), w["name"]) for w in SH.WEAPONS if w]
    out += [("util-" + G.slug(u["name"]), u["name"]) for u in SH.UTILITIES if u]
    out += [("part-" + G.slug(p["name"]), p["name"]) for p in SH.PARTS if p]
    out += [("faction-" + G.slug(f["word"]), f["name"]) for f in F.FACTIONS[1:]]
    out += [("pilot-" + G.slug(p["face"]), p["name"]) for p in F.PILOTS if p]
    out += [("item-" + G.slug(i["name"]), i["name"]) for i in SH.ITEMS
            if i and not i["flags"] & (SH.ITF_PART | SH.ITF_WEAPON | SH.ITF_UTIL)]
    out += [("perk-" + G.slug(e["name"]), e["name"]) for e in SH.CATALOGUE]
    return out


def lacks(page):
    ids = set(re.findall(r'\sid="([^"]+)"', page))
    return [(a, n) for a, n in rows() if a not in ids or n not in page]


def dangling(page):
    ids = set(re.findall(r'\sid="([^"]+)"', page))
    return sorted({h for h in re.findall(r'href="#([^"]*)"', page) if h not in ids})


def external(page):
    return [u for u in re.findall(r'(?:src|href)="([^"#][^"]*)"', page) if not u.startswith("data:")]


page = G.build()
miss = lacks(page)
check(not miss, "every table row is on the page", got=miss[:8])
eq(G.missing(page), [], "the generator's own check agrees")
check(len(rows()) >= 120, "the tables are as large as expected", got=len(rows()))
check(not dangling(page), "every in-page link has its anchor", got=dangling(page)[:8])
check(not external(page), "nothing on the page is fetched", got=external(page)[:4])
check("RR_ABI" in page and "do not edit" in page, "the footer names its sources")
eq(G.build(), page, "two builds, the same bytes")

# red arms
w, p, h = SH.WEAPONS[SH.W_PALL]["name"], F.PILOTS[F.pilot_id("QUOTA")]["face"], "talon"
red = G.build(hide={("weapon", w), ("pilot", p), ("hull", h)})
got = [a for a, _ in lacks(red)]
eq(sorted(got), sorted(["weapon-" + G.slug(w), "pilot-" + p, "hull-talon"]), "a hidden row is caught")
check(dangling(page + '<a href="#weapon-nonesuch">x</a>') == ["weapon-nonesuch"], "a link to nowhere is caught")
done("t_regulus_guidebook")
