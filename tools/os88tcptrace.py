#!/usr/bin/env python3
"""os88tcptrace: where a bulk TCP transfer's time went, read off a capture.

    python3 tools/os88tcptrace.py CAPTURE [--flow N] [--events N]

CAPTURE is a pcap or pcapng file taken on the OTHER end of an os8088
transfer - Wireshark's, or Windows' own `pktmon` (no install; see
docs/plans/ETHER-3COM-PLAN.md, "Throughput"). Standard library only, so it
runs on the Windows machine that took the capture as well as here.

It finds the TCP flow that carried the most payload, calls the side that
sent it the SENDER and the other the RECEIVER (os8088, for an upload to
FTPD), and splits the transfer into BURSTS - runs of data segments less than
--gap ms apart. For every gap between two bursts it says who was waiting:

    rcv   from the end of a burst to the receiver's packet that opened the
          window again: os8088 draining its ring (the poll, the package, the
          disk - SPEC.md 72.13)
    snd   from that packet to the next burst: the sender and the wire

and prints both in 55 ms ticks, because os8088 drains the ring from inside
socket verbs a worker issues once a tick (SPEC.md 72.13.3). Also the
segment sizes, every window the receiver advertised, the MSS each side
announced, retransmits and duplicate ACKs.
"""

import argparse
import collections
import struct
import sys

TICK_MS = 1000.0 / 18.2065


# --- reading the file ---------------------------------------------------------
def frames(path):
    """(seconds, linktype, bytes) for every packet in a pcap or pcapng."""
    with open(path, "rb") as f:
        data = f.read()
    magic = data[:4]
    if magic == b"\x0a\x0d\x0d\x0a":
        yield from _pcapng(data)
    elif magic in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4",
                   b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"):
        yield from _pcap(data)
    else:
        sys.exit("os88tcptrace: %s is neither pcap nor pcapng (an .etl from "
                 "pktmon wants `pktmon etl2pcap` first)" % path)


def _pcap(data):
    le = data[:4] in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1")
    e = "<" if le else ">"
    nano = data[:4] in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
    link = struct.unpack(e + "I", data[20:24])[0]
    off = 24
    while off + 16 <= len(data):
        s, us, cap, _ = struct.unpack(e + "IIII", data[off:off + 16])
        off += 16
        yield s + us / (1e9 if nano else 1e6), link, data[off:off + cap]
        off += cap


def _pcapng(data):
    off, e, ifs = 0, "<", []
    while off + 12 <= len(data):
        if data[off:off + 4] == b"\x0a\x0d\x0d\x0a":
            bom = data[off + 8:off + 12]
            e = "<" if bom == b"\x4d\x3c\x2b\x1a" else ">"
            ifs = []
        btype, blen = struct.unpack(e + "II", data[off:off + 8])
        if blen < 12:
            break
        body = data[off + 8:off + blen - 4]
        if btype == 1:                              # interface description
            link = struct.unpack(e + "H", body[:2])[0]
            res, o = 1e-6, 8
            while o + 4 <= len(body):
                code, ln = struct.unpack(e + "HH", body[o:o + 4])
                if code == 0:
                    break
                if code == 9 and ln >= 1:           # if_tsresol
                    v = body[o + 4]
                    res = 2.0 ** -(v & 0x7F) if v & 0x80 else 10.0 ** -v
                o += 4 + ((ln + 3) & ~3)
            ifs.append((link, res))
        elif btype == 6 and ifs:                    # enhanced packet
            iid, hi, lo, cap, _ = struct.unpack(e + "IIIII", body[:20])
            link, res = ifs[iid] if iid < len(ifs) else ifs[0]
            yield ((hi << 32) | lo) * res, link, body[20:20 + cap]
        elif btype == 3 and ifs:                    # simple packet
            yield 0.0, ifs[0][0], body[4:]
        off += blen


def ipv4(link, b):
    """The IPv4 packet inside a frame of this linktype, or None."""
    if link == 1:                                   # Ethernet, maybe tagged
        if len(b) < 14:
            return None
        t, o = struct.unpack(">H", b[12:14])[0], 14
        while t in (0x8100, 0x88A8) and len(b) >= o + 4:
            t, o = struct.unpack(">H", b[o + 2:o + 4])[0], o + 4
        return b[o:] if t == 0x0800 else None
    if link == 113:                                 # Linux cooked
        return b[16:] if b[14:16] == b"\x08\x00" else None
    if link in (101, 228, 12, 14):                  # raw IP
        return b if b[:1] and b[0] >> 4 == 4 else None
    if link == 0:                                   # BSD loopback
        return b[4:]
    return None


Seg = collections.namedtuple(
    "Seg", "t src dst sport dport seq ack flags win data mss")


def segments(path):
    out, seen = [], set()
    for t, link, b in frames(path):
        ip = ipv4(link, b)
        if not ip or len(ip) < 20 or ip[9] != 6:
            continue
        ihl = (ip[0] & 15) * 4
        tot = struct.unpack(">H", ip[2:4])[0] or len(ip)
        tcp = ip[ihl:tot]               # possibly SNAPPED (pktmon keeps 128
                                        # bytes): the length is the header's
        if len(tcp) < 20:
            continue
        sport, dport, seq, ack, offf, flags, win = struct.unpack(
            ">HHIIBBH", tcp[:16])
        thl = (offf >> 4) * 4
        mss = None
        o = 20
        while o < thl:
            k = tcp[o]
            if k == 0:
                break
            if k == 1:
                o += 1
                continue
            if o + 1 >= len(tcp):
                break
            ln = tcp[o + 1]
            if k == 2 and ln == 4:
                mss = struct.unpack(">H", tcp[o + 2:o + 4])[0]
            o += max(ln, 2)
        # tot 0 is a LARGE SEND OFFLOAD packet, captured (pktmon, --comp nics)
        # before the card cut it into segments: its size is unknown here and
        # is taken from the next sequence number in its flow below (-1)
        lso = struct.unpack(">H", ip[2:4])[0] == 0
        s = Seg(t, ip[12:16], ip[16:20], sport, dport, seq, ack, flags, win,
                -1 if lso else max(tot - ihl - thl, 0), mss)
        # pktmon records one packet at several points of the stack: the same
        # segment twice within a millisecond is one segment
        key = (s.src, s.dst, sport, dport, seq, ack, flags, win, s.data)
        if key in seen and out and t - out[-1].t < 0.001:
            continue
        seen.add(key)
        if len(seen) > 64:
            seen = {key}
        out.append(s)
    out.sort(key=lambda s: s.t)
    nxt = {}
    for i in range(len(out) - 1, -1, -1):          # an LSO packet's size is
        s = out[i]                                  # the distance to the next
        k = (s.src, s.dst, s.sport, s.dport)        # new sequence number
        if s.data == -1:
            d = (nxt.get(k, s.seq) - s.seq) & 0xFFFFFFFF
            out[i] = s._replace(data=d if 0 < d < 0x10000 else 0)
        if out[i].data > 0 and not (k in nxt and (
                (nxt[k] - s.seq) & 0xFFFFFFFF) > 0x7FFFFFFF):
            nxt[k] = s.seq
    return out


def ipstr(a):
    return ".".join(str(x) for x in a)


# --- the analysis ------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("capture")
    ap.add_argument("--flow", type=int, default=0,
                    help="analyse the Nth largest flow (0 = the largest)")
    ap.add_argument("--gap", type=float, default=5.0,
                    help="ms between segments that ends a burst (5)")
    ap.add_argument("--events", type=int, default=40,
                    help="bursts to print one by one (40)")
    a = ap.parse_args()

    segs = segments(a.capture)
    if not segs:
        sys.exit("os88tcptrace: no IPv4 TCP in %s" % a.capture)
    flows = collections.Counter()
    for s in segs:
        flows[(s.src, s.sport, s.dst, s.dport)] += s.data
    ranked = flows.most_common()
    if a.flow >= len(ranked) or ranked[a.flow][1] == 0:
        sys.exit("os88tcptrace: no flow %d with data" % a.flow)
    (sa, sp, ra, rp), total = ranked[a.flow]
    fwd = [s for s in segs if (s.src, s.sport, s.dst, s.dport) == (sa, sp, ra, rp)]
    rev = [s for s in segs if (s.src, s.sport, s.dst, s.dport) == (ra, rp, sa, sp)]
    both = sorted(fwd + rev, key=lambda s: s.t)

    print("flow      %s:%d -> %s:%d, %d payload bytes (sender -> receiver)"
          % (ipstr(sa), sp, ipstr(ra), rp, total))
    for who, side in (("sender", fwd), ("receiver", rev)):
        syn = [s for s in side if s.flags & 0x02]
        if syn:
            print("%-9s SYN mss %s, window %d"
                  % (who, syn[0].mss, syn[0].win))
    data = [s for s in fwd if s.data]
    t0, t1 = data[0].t, data[-1].t
    span = max(t1 - t0, 1e-9)
    print("data      %d segments in %.3f s: %.1f KB/s"
          % (len(data), span, total / 1024.0 / span))
    sizes = collections.Counter(s.data for s in data)
    print("sizes     " + ", ".join("%d x%d" % kv for kv in sizes.most_common(6)))

    # retransmits and duplicate ACKs
    hi, rtx, rtxb = None, 0, 0
    for s in data:
        end = (s.seq + s.data) & 0xFFFFFFFF
        if hi is not None and ((end - hi) & 0xFFFFFFFF) > 0x7FFFFFFF or end == hi:
            rtx += 1
            rtxb += s.data
        else:
            hi = end
    acks = [s for s in rev if s.flags & 0x10 and not s.data]
    dup = sum(1 for p, q in zip(acks, acks[1:])
              if p.ack == q.ack and p.win == q.win)
    zero = sum(1 for s in acks if s.win == 0)
    print("loss      %d retransmitted segments (%d bytes), %d duplicate ACKs, "
          "%d zero windows" % (rtx, rtxb, dup, zero))
    wins = collections.Counter(s.win for s in rev if s.t >= t0)
    print("windows   receiver advertised: " + ", ".join(
        "%d x%d" % kv for kv in wins.most_common(8)))

    # bursts
    bursts = []
    for s in data:
        if bursts and (s.t - bursts[-1][-1].t) * 1000 < a.gap:
            bursts[-1].append(s)
        else:
            bursts.append([s])
    rows = []
    for prev, cur in zip(bursts, bursts[1:]):
        end, start = prev[-1].t, cur[0].t
        # the receiver's last packet before the burst: what let it go
        opener = None
        for s in rev:
            if s.t > start:
                break
            if s.t >= end:
                opener = s
        last_ack = None
        for s in rev:
            if s.t > end + a.gap / 1000.0:
                break
            last_ack = s
        rcv = ((opener.t if opener else start) - end) * 1000
        snd = (start - (opener.t if opener else start)) * 1000
        rows.append((prev, cur, end, start, opener, last_ack, rcv, snd))

    print("bursts    %d; bytes per burst: mean %.0f, most common %s"
          % (len(bursts), total / float(len(bursts)), ", ".join(
              "%d x%d" % kv for kv in collections.Counter(
                  sum(s.data for s in b) for b in bursts).most_common(4))))
    if rows:
        rcvs = sorted(r[6] for r in rows)
        snds = sorted(r[7] for r in rows)
        per = sorted((r[3] - r[2]) * 1000 for r in rows)

        def q(v, f):
            return v[min(len(v) - 1, int(f * len(v)))]
        print("gap       median %.1f ms (%.2f ticks), p90 %.1f ms; waiting on "
              "the receiver %.1f ms median, on the sender %.1f ms median"
              % (q(per, .5), q(per, .5) / TICK_MS, q(per, .9),
                 q(rcvs, .5), q(snds, .5)))
        hist = collections.Counter(int(r[6] / TICK_MS + 0.5) for r in rows)
        print("rcv wait  in ticks: " + ", ".join(
            "%d: %d" % (k, hist[k]) for k in sorted(hist)))
        busy = sum(r[6] for r in rows)
        idle = sum(r[7] for r in rows)
        print("share     of %.2f s between bursts: receiver %.0f%%, sender "
              "%.0f%%" % ((busy + idle) / 1000, 100 * busy / max(busy + idle, 1e-9),
                          100 * idle / max(busy + idle, 1e-9)))

    print("\n  burst  at ms   segs  bytes  win-after  rcv-wait  opener(win)  snd-wait")
    for i, (prev, cur, end, start, op, la, rcv, snd) in enumerate(rows[:a.events]):
        print("  %5d %8.1f %5d %6d %10s %9.1f %12s %9.1f"
              % (i, (prev[0].t - t0) * 1000, len(prev),
                 sum(s.data for s in prev),
                 la.win if la else "-", rcv,
                 "%d" % op.win if op else "-", snd))


if __name__ == "__main__":
    main()
