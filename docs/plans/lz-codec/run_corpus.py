import sys, os, pickle, time
sys.path.insert(0, '.')
import lzsa, os88lz, stats
from multiprocessing import Pool

def fmts(u):
    """the candidate encoders for one stream: name -> fn(bytes)->stream"""
    deep = u.get("deep") or 0
    c3 = {}
    def cands3(x):
        k = id(x)
        if k not in c3: c3.clear(); c3[k] = lzsa.frontier_all(x, 3, 256)
        return c3[k]
    class L2lam(lzsa.L2): tok_bits = 8 + 8
    return {
        "lz4": lambda x: os88lz.compress(x, 0, tight=True),
        "lz4l1": lambda x: lzsa.lz4_compress_lam(x, tight=True, lam=1.0),
        "lzb": lambda x: os88lz.compress(x, 1, deep=deep),
        "s1": lambda x: lzsa.lzsa1_compress(x, cands3(x)),
        "s1l05": lambda x: lzsa.lzsa1_compress(x, cands3(x), lam=0.5),
        "s1l1": lambda x: lzsa.lzsa1_compress(x, cands3(x), lam=1.0),
        "s2": lambda x: lzsa.lzsa2_compress(x),
        "lzt": lambda x: lzsa.lzt_compress(x, cands3(x)),
    }
DEC = {"lz4": lambda z, n: os88lz.lz4_decompress(z, n), "lz4l1": lambda z, n: os88lz.lz4_decompress(z, n),
       "lzb": lambda z, n: os88lz.lzb_decompress(z, n),
       "s1": lzsa.lzsa1_decompress, "s1l05": lzsa.lzsa1_decompress, "s1l1": lzsa.lzsa1_decompress,
       "s2": lzsa.lzsa2_decompress, "lzt": lzsa.lzt_decompress}
SK = {"lz4": "lz4", "lz4l1": "lz4", "lzb": "lzb", "s1": "s1", "s1l05": "s1", "s1l1": "s1", "s2": "s2", "lzt": "lzt"}

def work(u):
    t0 = time.time()
    data = u["data"]
    if u["prefix"]:
        data = data[u["prefix"]:]        # the kernel's dictionary block: no dictionary for anyone
    code = bool(u["filt"]) or u["caller"] == "os88kz.py"
    r = {"key": u["key"], "n": len(data), "shipped": len(u["out"]), "fmt": u["fmt"]}
    for name, fn in fmts(u).items():
        z, filt = lzsa.with_filter(fn, data, code=code)
        back = lzsa.unfilter(DEC[name], z, len(data))
        assert back == data, (name, u["key"])
        r[name] = len(z)
        r[name + "_st"] = stats.stats_of(SK[name], z, len(data))
    r["secs"] = time.time() - t0
    return r

if __name__ == "__main__":
    c = pickle.load(open("corpus.pk", "rb"))
    us = sorted(c["streams"], key=lambda u: -len(u["data"]))
    out = {}
    if os.path.exists("results.pk"):
        out = pickle.load(open("results.pk", "rb"))
    todo = [u for u in us if u["key"] not in out]
    with Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 3) as p:
        for r in p.imap_unordered(work, todo):
            out[r["key"]] = r
            pickle.dump(out, open("results.pk", "wb"))
            print(len(out), r["n"], r["shipped"], r["lz4"], r["s1"], r["s2"], r["lzb"], "%.0fs" % r["secs"], flush=True)
