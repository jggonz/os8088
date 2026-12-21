#!/usr/bin/env python3
"""MartyPC bench: decode real payloads with kernel/lz.inc's LZ4 and LZB arms
and the proof's LZSA1/LZSA2 arms, on a 4.77MHz 5150 (GLaBIOS, DRAM refresh
programmed by the BIOS), counting guest cycles between bench_go and
bench_done. Every output is read back and compared byte for byte.

usage: mbench.py JOBS.pk OUT.json
JOBS.pk: list of dicts {name, fmt (0..3), stream (bytes, T word first, maybe
the E8 escape), data (expected bytes)}
"""
import sys, os, json, pickle, re, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "wt", "tools"))
import os88marty

HSEG, PSEG, OSEG = 0x1000, 0x2000, 0x5000


def syms(nm="bench"):
    s = {}
    for ln in open(os.path.join(HERE, "asm", nm + ".map")):
        m = re.match(r"\s+([0-9A-F]+)\s+([0-9A-F]+)\s+(\S+)$", ln)
        if m:
            s[m.group(3)] = int(m.group(1), 16)
    return s


def bootimg():
    p = os.path.join(HERE, "boot.img")
    if not os.path.exists(p):
        b = bytearray(368640)
        # boot sector: sti; jmp $ - the BIOS has POSTed and is idle
        b[0:3] = bytes([0xFB, 0xEB, 0xFE])
        b[510], b[511] = 0x55, 0xAA
        open(p, "wb").write(b)
    return p


def main():
    jobs = pickle.load(open(sys.argv[1], "rb"))
    outp = sys.argv[2]
    S = syms(os.environ.get("BENCH", "bench"))
    code = open(os.path.join(HERE, "asm", os.environ.get("BENCH", "bench") + ".bin"), "rb").read()
    res = []
    m = os88marty.launch(bootimg(), machine="os8088_5150_cga_gla", boot=4.0,
                         label="lzsa-bench")
    try:
        m.pause()
        st = m.status()
        print("booted:", st.get("cs"), st.get("ip"), st.get("cycles"), flush=True)
        m.write(HSEG << 4, code)
        base = HSEG << 4
        for j in jobs:
            z, d, fmt = j["stream"], j["data"], j["fmt"]
            assert len(z) <= 0x30000 and len(d) <= 0x50000
            for o in range(0, len(z), 0x8000):
                m.write((PSEG << 4) + o, z[o:o + 0x8000])
            # poison the output
            m.write(OSEG << 4, b"\xAA" * min(len(d) + 16, 0x50000))
            prm = bytes([fmt, len(z) >> 16]) + (len(z) & 0xFFFF).to_bytes(2, "little") \
                + (len(d) & 0xFFFF).to_bytes(2, "little") + (len(d) >> 16).to_bytes(2, "little") \
                + OSEG.to_bytes(2, "little") + (0).to_bytes(2, "little") \
                + PSEG.to_bytes(2, "little") + (0x5555).to_bytes(2, "little")
            m.write(base + S["p_fmt"], prm)
            m.breakpoints([{"type": "exec", "addr": base + S["bench_go"]},
                           {"type": "exec", "addr": base + S["bench_done"]}])
            m.cmd(cmd="park", cs=HSEG, ip=0)
            mark = m.go()
            r = m.wait_stop(60, since=mark)
            c0 = m.status()["cycles"]
            ip0 = m.status()["ip"]
            mark = m.go()
            r2 = m.wait_stop(600, since=mark)
            st = m.status()
            c1 = st["cycles"]
            assert ip0 == S["bench_go"] and st["ip"] == S["bench_done"], (ip0, st)
            # let the result store run
            m.breakpoints([{"type": "exec", "addr": base + S["bench_hang"]}])
            mark = m.go()
            m.wait_stop(10, since=mark)
            pr = m.read(base + S["p_res"], 2)
            ok_cf = pr == b"\0\0"
            out = m.read(OSEG << 4, len(d))
            ok = ok_cf and out == d
            cyc = c1 - c0
            rec = dict(name=j["name"], fmt=fmt, n=len(d), z=len(z),
                       cycles=cyc, cpb=cyc / max(1, len(d)), ok=ok, cf_ok=ok_cf)
            print(json.dumps(rec), flush=True)
            res.append(rec)
            json.dump(res, open(outp, "w"), indent=1)
    finally:
        m.close()


main()
