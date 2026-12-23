"""Event Horizon's finale, the Singularity (FLIPPER-SPEC 94), staged: what
ffstage.py plays in the guest and the model together, and ffgaps.py counts. Run in
the models' process: nothing of tools/ is imported here."""
TABLE = "eh"

# The autoplayer's games that, between them, meet every argument of EV_FINALE at
# each card's rate (sim/make_trace.py's staging and its assertion)
GAMES = {"vga": ((6, (4, 6, 7, 8)), (21, (4, 5, 8))), "cga": ((17, (4, 5, 7, 8)), (7, (4, 6, 8))), "herc": ((10, (4, 5, 6, 7, 8)),)}


def stages(D):
    M, K, T = D.mod, D.base.K, D.base.T
    hole = (T["hole"]["x"], T["hole"]["y"])
    drop = lambda i: ((T["drops"][i]["rect"][2] + 6) * 256, int((T["drops"][i]["rect"][1] + 5) * 307.2))   # noqa: E731
    wire = [(x * 256, T["ramp"]["end_y"] - d * 256) for d in (1, 4) for x in range(10, 79)]
    met = lambda S: {e & 255 for e in S.ev if e >> 8 == M.EV_FINALE}                    # noqa: E731

    for seed, need in GAMES[D.card]:
        D.stage("the Singularity played through, game %d" % seed)
        S = D.put()
        S.reset()
        A = D.ck.Auto(S, seed=seed)
        D.run(5 * K["RATE"], A.keys)
        D.ck.stage_finale(S, mode=2, mode_t=900, save_t=300, hole_lit=1, drops=0x41)
        D.open()
        got = set()
        for _ in range(300 * K["RATE"]):
            D.step(A.keys())
            got |= met(S)
            if not S.fin and 0 in got:
                break
        assert set(need) <= got, "game %d's finale no longer meets %s: look for another seed" % (seed, sorted(set(need) - got))
        D.run(60, A.keys)

    D.stage("the third lock in Time Dilation: doubled as ever, and the mode ends")
    D.put(lock_lit=1, locks=2, mode=1, mode_t=600, hole_lit=1, next_mode=2, save_t=500, skill_t=90, saved=1, score=9000)
    D.aim("HOLE", at=hole)
    D.until("FINALE", K["HOLE_HOLD"] + K["FIN_T"] + 60, then=200)

    D.stage("Time Dilation: a ball to the right of the slow zone")   # (a ball served after the third lock met it, once)
    z = T["slow_zone"]
    D.put(mode=1, mode_t=600, x=z[2] + 8 * 256, y=z[1] + 8 * 256)
    D.run(12)

    D.stage("each jackpot with the hole at its most, and the hole's pay")
    base = dict(fin=2, fin_s0=1000, fin_v=60000, locks=1, score=200000, kickback=0)
    D.put(**base)
    D.aim("RAMP_DONE", at=wire, level=1, ds=(0,), speeds=(1.0,))
    D.run(60)
    for side in (0, 1):
        S = D.put(**dict(base, fin_v=50000))
        S.orb_side, S.orb_t, S.last_orbit = side, S.t - 100, 1 - side
        D.aim("ARCH", 1 - side, at="ARCH_TOP", ds=(6, 12, 18), speeds=(2.5,))
        D.run(60)
    D.put(**dict(base, drops=0x04))
    D.aim("DROP", at=drop(2))
    D.run(K["DROP_RESET"] + 60)
    D.put(**base)
    D.aim("HOLE", at=hole)
    D.until("FINALE", 40)                                # (8)
    D.until("FINALE", K["HOLE_HOLD"] + K["FIN_T"] + 40, then=60)

    D.stage("a tilt: no pay from the hole, and the next probe has its flippers")
    S = D.put(**dict(base, tilted=1, tilt_m=300))
    D.aim("HOLE", at=hole)
    D.until("FINALE", K["HOLE_HOLD"] + K["FIN_T"] + 60, M.K_LEFT)
    D.until("FINALE", K["HOLE_HOLD"] + K["FIN_T"] + 60, M.K_LEFT, then=60)
    D.put(**dict(base, fin=3, locks=0, tilted=1, tilt_m=300))
    D.aim("DRAIN", at="DRAIN")
    D.until("SERVE", K["FIN_TOT"] + 60, then=20)

    D.stage("a probe that is not the last is lost, in a tilt and not")
    for f, over in ((1, {}), (2, dict(tilted=1, tilt_m=200))):
        D.put(**dict(base, fin=f, locks=3 - f, save_t=0, **over))
        D.aim("DRAIN", at="DRAIN")
        D.until("DRAIN", 40)
        D.until("FINALE", K["FIN_T"] + 40, M.K_RIGHT, then=60)

    D.stage("the total: a key too soon, and one in time")
    S = D.put(**dict(base, fin=3, locks=0, spin_v=[400, 0]))
    D.aim("DRAIN", at="DRAIN")
    D.until("FINALE", 40)
    D.run(60, [M.K_LEFT, M.K_LEFT, 0, 0])
    D.run(K["FIN_TOT"] - K["BONUS_T"] + K["BONUS_MIN"] - 60)
    D.until("SERVE", 40, [M.K_PLUNGE, 0], then=20)
    D.put(**dict(base, fin=3, locks=0))
    D.aim("HOLE", at=hole)
    D.until("SERVE", K["HOLE_HOLD"] + K["FIN_TOT"] + 60, [M.K_LEFT, 0], then=20)
