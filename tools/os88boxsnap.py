#!/usr/bin/env python3
"""Catch a hard freeze in a RUNNING 86Box in one file (docs/86BOX.md,
*Playing on Windows to catch a freeze*).

    os88boxsnap.py snapshot NAME [OUTDIR]      = os88box.py NAME snapshot [OUTDIR]
    os88boxsnap.py analyse FILE.tar.gz|DIR [--build DIR]

`snapshot` is for the moment the owner's machine has frozen and they are
looking at it: it asks the machine everything we would want and packs it
into OUTDIR/os88freeze-NAME-<time>.tar.gz. Nothing in it can make the
freeze go away before it is recorded - every read is a read, the machine is
HELD before anything that takes long, and the one thing that runs the CPU
(the single-step trace) comes after the memory dump. Every step is tried on
its own: a step that fails writes its error into `errors.txt` and the next
one still runs, because the file has to come back whatever state 86Box is in.

What the file holds:

    samples-running.json  CS:IP and flags read ~40 times over ~1 s while the
                          machine still ran: one place = halted or a tight
                          loop; a spread = it is running something
    ticks.json            the kernel's [ticks] and the BIOS tick (0:046C)
                          read 1 s apart while it ran: is IRQ0 being served
    regs.json             every register and FLAGS the moment it was held
                          (IF is bit 9) - automation's `regs`
    hw.json               both PICs (IMR, IRR, ISR, ICWs, OCW3), the PIT's
                          three channels, NMI - patch 09's `hw` verb, read
                          with none of the side effects a guest port read has
    mem.bin               conventional memory, 0 to 640K (or --mem-kb)
    screen.png / text.json  the frame the card drew; the text screen if any
    samples-held.json     CS:IP after each of 32 emulated milliseconds
    trace.json            up to 200 single steps through the GDB stub: the
                          exact instructions of the loop (a HLT never moves)
    faults.txt            the fault patch's log, resolved (os88box faults)
    run/                  the run's 86box.cfg, state.json, 86box.log,
                          stderr.log; the image hashes in images.json
    host.txt              the 86Box process as the host sees it, and its
                          threads' backtraces when the socket did not answer
    summary.txt           `analyse` run on the spot with this tree's build/

`analyse` re-runs the summary anywhere - here, on the owner's tarball, against
the build that made their disks. It resolves CS:IP against the kernel's map
(os88sym: `.text`, and `.cold` at the segment the machine slid it to), and
anything else by FINDING THE IMAGE in the dump: every `build/**/*.bin` is
looked for at every paragraph, so a package, a driver or a Regulus Run
module is named wherever its slot put it this time, and the IP becomes a
line of that image's nasm listing. The table of what was found where is in
the summary, so the bases are on record even when CS:IP is the kernel's.
"""
import glob
import hashlib
import io
import json
import os
import queue
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import os88box                                              # noqa: E402

MEM_KB = 640
FLAG_NAMES = ((0, "CF"), (2, "PF"), (4, "AF"), (6, "ZF"), (7, "SF"),
              (8, "TF"), (9, "IF"), (10, "DF"), (11, "OF"))


def flags_str(f):
    return " ".join(n for b, n in FLAG_NAMES if f >> b & 1) or "-"


# --- the connection ------------------------------------------------------------
class Conn(object):
    """The automation socket with a TIMEOUT on every reply: an 86Box whose
    emulation thread is itself stuck answers nothing, and a snapshot that
    blocked for ever there would bring back no file at all."""

    def __init__(self, name, timeout=20.0):
        self.box = os88box.Box(name)
        self.timeout = timeout
        last = None
        for _ in range(25):             # a connect straight after another
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)  # client
            s.settimeout(timeout)       # left is refused for a moment
            try:                        # (os88box._ready's note)
                s.connect(self.box.sock)
                break
            except OSError as e:
                last = e
                s.close()
                time.sleep(0.2)
        else:
            raise RuntimeError("cannot connect to %s: %s" % (self.box.sock, last))
        self.box._s, self.box._f = s, s.makefile("r")

    def cmd(self, line):
        try:
            return self.box.cmd(line)
        except socket.timeout:
            raise RuntimeError("86Box did not answer %r in %.0f s" % (line, self.timeout))
        except SystemExit as e:         # Box reports a refusal that way
            raise RuntimeError(str(e))

    def close(self):
        self.box.close()


# --- the GDB stub ---------------------------------------------------------------
class Gdb(object):
    """The remote protocol, as little as a trace needs: `s`, `c`, `m`, `D`.
    tools/os88box86api.py's Gdb is the long account of why `go` fences."""

    def __init__(self, port):
        self.s = socket.create_connection(("127.0.0.1", port), timeout=10)
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.s.settimeout(None)
        self.stops, self.replies = queue.Queue(), queue.Queue()
        self.wlock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()
        self.s.sendall(b"+")

    def _reader(self):
        buf = b""
        try:
            while True:
                d = self.s.recv(65536)
                if not d:
                    return
                buf += d
                while buf:
                    if buf[:1] != b"$":
                        buf = buf[1:]
                        continue
                    i = buf.find(b"#")
                    if i < 0 or len(buf) < i + 3:
                        break
                    body, buf = buf[1:i].decode("latin-1"), buf[i + 3:]
                    with self.wlock:
                        self.s.sendall(b"+")
                    (self.stops if body[:1] in ("T", "S") else self.replies).put(body)
        except OSError:
            return

    def send(self, body):
        pkt = "$%s#%02x" % (body, sum(body.encode("latin-1")) & 0xFF)
        with self.wlock:
            self.s.sendall(pkt.encode("latin-1"))

    def go(self, verb):
        self.send(verb)
        self.send("m0,1")               # the fence: the stub has taken VERB
        self.replies.get(timeout=15)

    def close(self):
        try:
            self.send("D")
            time.sleep(0.05)
            self.s.close()
        except OSError:
            pass


# --- snapshot -------------------------------------------------------------------
def _host_view(pid, backtrace):
    out = []
    try:
        out.append(open("/proc/%d/status" % pid).read())
    except OSError as e:
        out.append("no /proc/%d: %s" % (pid, e))
    out.append(subprocess.run(["ps", "-L", "-o", "pid,lwp,stat,pcpu,wchan:24,comm", "-p",
                               str(pid)], capture_output=True, text=True).stdout)
    if backtrace and shutil.which("gdb"):
        r = subprocess.run(["timeout", "60", "gdb", "-q", "-batch", "-p", str(pid),
                            "-ex", "thread apply all bt 25"],
                           capture_output=True, text=True)
        out.append("--- gdb -p %d (thread apply all bt) ---\n%s%s" % (pid, r.stdout, r.stderr))
        if "ptrace" in r.stderr:
            out.append("(ptrace refused: run the snapshot again with sudo for the backtraces)")
    return "\n".join(out)


def snapshot(name, outdir=".", mem_kb=MEM_KB, trace_n=200, release=True, quiet=False):
    """Record everything about instance NAME into one .tar.gz in OUTDIR and
    answer its path. See the module note for what is in it."""
    say = (lambda *a: None) if quiet else (lambda *a: print("os88box snapshot:", *a, flush=True))
    st = os88box.state(name)
    if not st:
        raise SystemExit("os88box: no instance named %r (os88box.py list)" % name)
    run = os.path.join(os88box.RUNS, name)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    base = "os88freeze-%s-%s" % (name, stamp)
    tmp = tempfile.mkdtemp(prefix="os88snap-")
    d = os.path.join(tmp, base)
    os.makedirs(os.path.join(d, "run"))
    errors = []

    def put(fn, data):
        mode = "wb" if isinstance(data, (bytes, bytearray)) else "w"
        with open(os.path.join(d, fn), mode) as f:
            f.write(data if mode == "wb" else (data if isinstance(data, str)
                                               else json.dumps(data, indent=1)))

    def step(what, fn):
        try:
            return fn()
        except Exception as e:          # record, and go on to the next
            errors.append("%s: %s: %s" % (what, type(e).__name__, e))
            say("  (%s failed: %s)" % (what, e))
            return None

    meta = {"name": name, "stamp": stamp, "host_time": time.time(), "state": st,
            "tool": "os88boxsnap", "mem_kb": mem_kb}
    say("recording %s ..." % name)
    c = step("connect", lambda: Conn(name))
    answered = c is not None
    kmap = st.get("map")

    def ksym(s):
        if not kmap or not os.path.isfile(kmap):
            raise RuntimeError("no kernel map")
        a = os88box.map_index(kmap).get(s)
        if a is None:
            raise RuntimeError("%s not in %s" % (s, kmap))
        return 0x600 + a

    if c:
        status = step("status", lambda: c.cmd("status"))
        answered = status is not None
        meta["status"] = status
        if answered:
            meta["info"] = step("info", lambda: c.cmd("info"))
            held0 = bool(status.get("held"))
            meta["was_held"] = held0

            def mem16(a):
                b = bytes.fromhex(c.cmd("memr 0x%X 2" % a)["data"])
                return b[0] | b[1] << 8

            def running_samples():
                out = []
                for _ in range(40):
                    r = c.cmd("regs")
                    out.append({"ms": r.get("ms"), "cs": r["cs"], "ip": r["eip"] & 0xFFFF,
                                "flags": r["eflags"] & 0xFFFF, "ss": r["ss"],
                                "sp": r["esp"] & 0xFFFF})
                    time.sleep(0.025)
                return out

            def ticks():
                addrs = {"bios_046C": 0x46C}
                try:
                    addrs["kernel_ticks"] = ksym("ticks")
                except RuntimeError as e:
                    errors.append("ticks: %s" % e)
                a = {k: mem16(v) for k, v in addrs.items()}
                ms0 = c.cmd("status")["ms"]
                if held0:
                    c.cmd("step 1000")
                else:
                    time.sleep(1.0)
                b = {k: mem16(v) for k, v in addrs.items()}
                ms1 = c.cmd("status")["ms"]
                return {"addr": addrs, "first": a, "second": b,
                        "emulated_ms_between": ms1 - ms0,
                        "moved": {k: a[k] != b[k] for k in a}}
            say("sampling CS:IP while it runs (1 s) ...")
            if not held0:
                put("samples-running.json", step("running samples", running_samples) or [])
            put("ticks.json", step("ticks", ticks) or {})
            step("hold", lambda: c.cmd("hold"))
            put("regs.json", step("regs", lambda: c.cmd("regs")) or {})
            put("hw.json", step("hw (PIC/PIT: needs patch 09)", lambda: c.cmd("hw")) or {})

            def dump():
                out = bytearray()
                for a in range(0, mem_kb * 1024, 0x10000):
                    n = min(0x10000, mem_kb * 1024 - a)
                    out += bytes.fromhex(c.cmd("memr 0x%X %d" % (a, n))["data"])
                return bytes(out)
            say("dumping %dK of memory ..." % mem_kb)
            m = step("memory", dump)
            if m:
                put("mem.bin", m)
            step("screenshot", lambda: c.cmd("screenshot %s" % os.path.join(d, "screen.png")))
            try:                        # (a graphics mode has none:
                put("text.json", c.cmd("text"))     # not a failure)
            except RuntimeError as e:
                meta["text"] = str(e)

            def held_samples():
                out = []
                for _ in range(32):
                    r = c.cmd("step 1")
                    r = c.cmd("regs")
                    out.append({"ms": r.get("ms"), "cs": r["cs"], "ip": r["eip"] & 0xFFFF,
                                "flags": r["eflags"] & 0xFFFF})
                return out
            put("samples-held.json", step("held samples", held_samples) or [])
            say("single-stepping up to %d instructions ..." % trace_n)
            put("trace.json", step("trace", lambda: trace(c, st.get("gdb"), trace_n)) or [])
            if release and not held0:
                step("release", lambda: c.cmd("release"))
        c.close()

    def faults():
        buf = io.StringIO()
        old, sys.stdout = sys.stdout, buf
        try:
            os88box.faults(name, True, kmap if kmap and os.path.isfile(kmap) else None)
        finally:
            sys.stdout = old
        return buf.getvalue()
    put("faults.txt", step("faults", faults) or "")
    for f in ("86box.cfg", "state.json", "86box.log", "stderr.log"):
        if os.path.isfile(os.path.join(run, f)):
            shutil.copyfile(os.path.join(run, f), os.path.join(d, "run", f))

    def images():
        out = {}
        for fl in ((meta.get("info") or {}).get("floppy") or []):
            p = fl.get("file")
            if p and os.path.isfile(p):
                out["fdd%d" % fl["drive"]] = {"file": p, "sha1": hashlib.sha1(
                    open(p, "rb").read()).hexdigest()}
        return out
    put("images.json", step("images", images) or {})
    put("host.txt", step("host", lambda: _host_view(st["pid"], not answered)) or "")
    meta["errors"] = errors
    put("meta.json", meta)
    put("errors.txt", "\n".join(errors) + ("\n" if errors else ""))
    say("summarising ...")
    s = step("summary", lambda: summarise(d))
    put("summary.txt", s or "summary failed:\n" + "\n".join(errors))
    os.makedirs(outdir, exist_ok=True)
    out = os.path.abspath(os.path.join(outdir, base + ".tar.gz"))
    with tarfile.open(out, "w:gz") as tf:
        tf.add(d, arcname=base)
    shutil.rmtree(tmp, ignore_errors=True)
    if not quiet:
        print(s or "")
        print("os88box snapshot: wrote %s (%d KB)%s" % (
            out, os.path.getsize(out) // 1024,
            "" if not errors else " - %d step(s) failed, see errors.txt" % len(errors)))
    return out


def trace(c, port, n):
    """N instructions through the GDB stub, the machine HELD: each a `s`, then
    automation `step 1` until the stub reports the stop. A step that does not
    move CS:IP (a HLT: 86Box's timers run on the CPU's cycles, so a HLT
    stepped an instruction at a time never sees its interrupt) is recorded
    as it is; twelve of those in a row end the trace."""
    if not port:
        raise RuntimeError("no GDB port in state.json")
    g = Gdb(port)
    out, still = [], 0
    try:
        g.go("c")                       # connecting stopped it; held, so
        for _ in range(n):              # nothing ran in between
            g.go("s")
            got = None
            for _ in range(200):
                r = c.cmd("step 1")
                try:
                    got = g.stops.get(timeout=5 if r.get("stopped") == "debugger" else 0.004)
                    break
                except queue.Empty:
                    continue
            r = c.cmd("regs")
            cs, ip = r["cs"], r["eip"] & 0xFFFF
            code = c.cmd("memr 0x%X 6" % (cs * 16 + ip))["data"]
            e = {"cs": cs, "ip": ip, "bytes": code, "flags": r["eflags"] & 0xFFFF,
                 "ax": r["eax"] & 0xFFFF, "cx": r["ecx"] & 0xFFFF, "stop": got}
            moved = not out or (out[-1]["cs"], out[-1]["ip"]) != (cs, ip)
            out.append(e)
            still = 0 if moved else still + 1
            if still >= 12:
                break
        g.go("c")
    finally:
        g.close()
    return out


# --- analysis -------------------------------------------------------------------
class Listing(object):
    """A nasm listing as offset -> (label, source line), for the lines that
    EMIT bytes. Its offsets are the image's own (org 0 packages and modules)."""

    def __init__(self, path):
        self.path = path
        self.rows = []                  # (offset, end, label, source)
        label = ""
        for line in open(path, errors="replace"):
            if len(line) < 16 or not line[:6].strip().isdigit() or line[6] != " ":
                continue
            addr = line[7:15]
            try:                        # (a label alone on its line has no
                off = int(addr, 16)     # address: it is still the label of
            except ValueError:          # the rows after it)
                off = None
            hexf = "".join(ch for ch in line[16:34].strip() if ch not in "[]()")
            src = line[36:].rstrip("\n")
            if src.startswith("<"):
                src = src.split(">", 1)[-1][1:]
            w = src.split(";", 1)[0].strip()
            if w and not w.startswith(("%", ".")) and ":" in w.split()[0]:
                lab = w.split()[0].split(":")[0]
                if lab and (lab[0].isalpha() or lab[0] == "_"):
                    label = lab
            elif w.startswith(".") and ":" in w.split()[0]:
                label = label.split(".")[0] + w.split()[0].split(":")[0]
            if off is not None and hexf and not hexf.startswith("<") and all(ch in "0123456789ABCDEF" for ch in hexf):
                self.rows.append((off, off + len(hexf) // 2, label, src.strip()))
        self.rows.sort()

    def find(self, off):
        import bisect
        i = bisect.bisect_right(self.rows, (off, 1 << 30)) - 1
        while i >= 0:
            a, e, lab, src = self.rows[i]
            if a <= off < e:
                return lab, src, off - a
            if e <= off:
                return lab, "(between lines: %s)" % src, None
            i -= 1
        return None


class Images(object):
    """Where each build/**/*.bin sits in a memory dump: every paragraph is
    looked up by three 32-byte windows of each image, and a hit is kept when
    at least 60% of the image's first 8KB agree (code agrees; data and patched
    sites do not)."""

    def __init__(self, mem, build):
        self.mem, self.build = mem, build
        self.hits = []                  # (base, bin, ratio, length)
        bins = [p for p in glob.glob(os.path.join(build, "**", "*.bin"), recursive=True)
                if "/86box/" not in p and os.path.getsize(p) >= 128
                and os.path.basename(p) not in ("kernel.bin",)]
        sig = {}
        for p in bins:
            b = open(p, "rb").read()
            for w in (0, 64, 512):
                k = b[w:w + 32]
                if len(k) == 32 and len(set(k)) > 4:
                    sig.setdefault((w, k), []).append((p, b))
        seen = set()
        for para in range(len(mem) // 16):
            at = para * 16
            for w in (0, 64, 512):
                for p, b in sig.get((w, mem[at + w:at + w + 32]), ()):
                    if (at, p) in seen:
                        continue
                    seen.add((at, p))
                    n = min(len(b), 8192, len(mem) - at)
                    same = sum(1 for i in range(n) if mem[at + i] == b[i])
                    if same >= 0.6 * n:
                        self.hits.append((at, p, same / float(n), len(b)))
        self.hits.sort()
        self._lst = {}

    def at(self, lin):
        """The hit that contains LIN, preferring the highest base."""
        inside = [h for h in self.hits if h[0] <= lin < h[0] + h[3]]
        return max(inside, key=lambda h: (h[0], h[2])) if inside else None

    def listing(self, binpath):
        lst = os.path.splitext(binpath)[0] + ".lst"
        if lst not in self._lst:
            self._lst[lst] = Listing(lst) if os.path.isfile(lst) else None
        return self._lst[lst]


class Kernel(object):
    """The kernel's symbols for this build: os88sym when the tree's map
    matches build/kernel.bin, else the plain nasm map (.text only)."""

    def __init__(self, build, mem):
        self.build, self.mem, self.note = build, mem, []
        self.tabs, self.equ, self.lin = {}, {}, {}
        self.coldseg = None
        try:
            os.environ.setdefault("OS88_BUILD", build)
            import os88sym
            off, sect, self.equ = (os88sym.syms(), os88sym.sections(), os88sym.equates())
            for n, o in off.items():
                self.tabs.setdefault(sect[n], []).append((o, n))
                try:
                    self.lin[n] = os88sym.linear(n)
                except Exception:
                    pass
            self.kbin = os88sym.kernel_image()
            self.text0 = self.equ.get("start:.text")
        except Exception as e:
            self.note.append("os88sym unavailable (%s); .text from %s/kernel.map only"
                             % (str(e).splitlines()[0][:120], build))
            mp = os.path.join(build, "kernel.map")
            if os.path.isfile(mp):
                for sec, rows in os88box.load_map(mp).items():
                    self.tabs[sec] = [(a, n) for a, n in rows]
                    if sec in (".text", ".bss"):
                        for a, n in rows:
                            self.lin[n] = 0x600 + a
            self.kbin = os.path.join(build, "kernel.bin")
            self.text0 = None
        for v in self.tabs.values():
            v.sort()
        if "api_coldseg" in self.lin and mem:
            a = self.lin["api_coldseg"]
            self.coldseg = mem[a] | mem[a + 1] << 8

    def word(self, n):
        a = self.lin.get(n)
        if a is None or a + 2 > len(self.mem):
            return None
        return self.mem[a] | self.mem[a + 1] << 8

    def resolve(self, sec, off):
        best = None
        for a, n in self.tabs.get(sec, ()):
            if a > off:
                break
            best = (a, n)
        return "%s+%X" % (best[1], off - best[0]) if best else None

    def identity(self):
        """What share of the running .text is this build's kernel.bin."""
        if self.text0 is None or not os.path.isfile(self.kbin) or not self.mem:
            return None
        img = open(self.kbin, "rb").read()
        top = max((a for a, _ in self.tabs.get(".text", ())), default=0)
        n = min(top, len(img) - self.text0, len(self.mem) - 0x600)
        if n <= 0:
            return None
        same = sum(1 for i in range(n) if self.mem[0x600 + i] == img[self.text0 + i])
        return same / float(n), n


def where(cs, ip, k, imgs):
    """One CS:IP as words."""
    lin = (cs * 16 + ip) & 0xFFFFF
    if cs == 0x60:
        r = k.resolve(".text", ip)
        return "kernel .text %s" % (r or "?")
    if k.coldseg and cs == k.coldseg:
        return "kernel .cold %s" % (k.resolve(".cold", ip) or "?")
    if cs >= 0xF000:
        return "BIOS ROM"
    if cs >= 0xC000:
        return "option ROM (video/disk BIOS)"
    h = imgs.at(lin) if imgs else None
    if h:
        at, p, r, n = h
        off = lin - at
        lst = imgs.listing(p)
        line = lst.find(off) if lst else None
        txt = "%s @ %05X (seg %04X) +%04X" % (os.path.basename(p), at, at >> 4, off)
        if line:
            lab, src, into = line
            txt += "  %s: %s%s" % (lab, src, "   [IP is %d byte(s) INTO this instruction]"
                                   % into if into else "")
        return txt
    return "unknown (linear %05X: in no image this build has)" % lin


def stack_scan(mem, regs, k, imgs, nbytes=256, most=14):
    """Words on the stack that look like RETURN ADDRESSES: a far pair whose
    segment is the kernel's or a found image's base (an IRET frame when the
    word after looks like FLAGS), or a near one into CS's own code with a
    CALL just before it. Heuristic, and said to be: a stale word that
    happens to fit reads the same as a live one."""
    segs = {0x60}
    if k.coldseg:
        segs.add(k.coldseg)
    if imgs:
        segs.update(at >> 4 for at, _p, _r, _n in imgs.hits if not at & 15)
    cs = regs["cs"]
    sp = regs["ss"] * 16 + (regs["esp"] & 0xFFFF)
    w = lambda a: mem[a] | mem[a + 1] << 8 if a + 1 < len(mem) else None
    out = []
    for i in range(0, nbytes, 2):
        a = sp + i
        off, seg, fl = w(a), w(a + 2), w(a + 4)
        if off is None:
            break
        if seg in segs and seg != 0:
            r = where(seg, off, k, imgs)
            if "unknown" not in r:
                iret = fl is not None and (fl & 0x002A) == 0x0002   # FLAGS' fixed bits
                out.append("SP+%02X far %s %04X:%04X  %s" % (
                    i, "IRET?" if iret else "ret  ", seg, off, r))
                continue
        c = cs * 16 + off
        if 3 <= off and c < len(mem) and (mem[c - 3] == 0xE8 or (
                mem[c - 2] == 0xFF and (mem[c - 1] >> 3) & 7 == 2)):
            r = where(cs, off, k, imgs)
            if "unknown" not in r:
                out.append("SP+%02X near ret %04X:%04X  %s" % (i, cs, off, r))
        if len(out) >= most:
            break
    if out:
        out.insert(0, "plausible return addresses on the stack (heuristic):")
    return out


def summarise(d, build=None):
    """The human-readable account of a snapshot directory D."""
    build = os.path.abspath(build or os.path.join(ROOT, "build"))
    rd = lambda f, dflt=None: (json.load(open(os.path.join(d, f)))
                               if os.path.isfile(os.path.join(d, f)) else dflt)
    meta, regs, hw = rd("meta.json", {}), rd("regs.json", {}), rd("hw.json", {})
    memp = os.path.join(d, "mem.bin")
    mem = open(memp, "rb").read() if os.path.isfile(memp) else b""
    k = Kernel(build, mem)
    imgs = Images(mem, build) if mem else None
    o = []
    say = o.append
    say("os8088 freeze snapshot: %s  (%s)" % (meta.get("name"), meta.get("stamp")))
    info = meta.get("info") or {}
    say("machine: %s, %s, %s KB, video %s, sound %s" % (
        info.get("machine_name"), info.get("cpu"), info.get("mem_kb"), info.get("video"),
        info.get("sound")))
    say("emulated ms %s, frames %s, resets hard %s soft %s" % (
        (meta.get("status") or {}).get("ms"), (meta.get("status") or {}).get("frames"),
        info.get("hard_resets"), info.get("soft_resets")))
    if not meta.get("status"):
        say("86BOX ITSELF DID NOT ANSWER: the EMULATOR is stuck, not (only) the guest - "
            "host.txt has its threads")
    say("build analysed against: %s" % build)
    for n in k.note:
        say("  NOTE " + n)
    ident = k.identity()
    if ident:
        say("kernel identity: %.1f%% of %d .text bytes match this build's kernel.bin%s" % (
            ident[0] * 100, ident[1], "" if ident[0] > 0.9 else
            "  <-- NOT THIS BUILD: resolve against the build that made the disks"))
    say("")
    if regs:
        f = regs["eflags"] & 0xFFFF
        cs, ip = regs["cs"], regs["eip"] & 0xFFFF
        say("CPU when held:  CS:IP %04X:%04X  = %s" % (cs, ip, where(cs, ip, k, imgs)))
        say("  FLAGS %04X [%s]   %s" % (f, flags_str(f), "INTERRUPTS ON (IF=1)" if f & 0x200
                                        else "INTERRUPTS OFF (IF=0)"))
        say("  AX %04X BX %04X CX %04X DX %04X SI %04X DI %04X BP %04X SP %04X" % tuple(
            regs["e" + r] & 0xFFFF for r in ("ax", "bx", "cx", "dx", "si", "di", "bp", "sp")))
        say("  CS %04X DS %04X ES %04X SS %04X" % (cs, regs["ds"], regs["es"], regs["ss"]))
        if mem:
            a = cs * 16 + ip
            say("  code at CS:IP: %s%s" % (mem[a:a + 12].hex(" "), "   (F4 = HLT)"
                                            if mem[a:a + 1] == b"\xf4" else
                                            "   (the byte BEFORE is F4, HLT: 86Box's IP "
                                            "is past a HLT while it waits)"
                                            if mem[a - 1:a] == b"\xf4" else ""))
            s = regs["ss"] * 16 + (regs["esp"] & 0xFFFF)
            words = [mem[s + i] | mem[s + i + 1] << 8 for i in range(0, 64, 2) if s + i + 1 < len(mem)]
            say("  stack SS:SP: " + " ".join("%04X" % w for w in words[:16]))
            say("               " + " ".join("%04X" % w for w in words[16:]))
            for line in stack_scan(mem, regs, k, imgs):
                say("  " + line)
    say("")
    for nm in ("samples-running.json", "samples-held.json"):
        sm = rd(nm, [])
        if sm:
            hist = {}
            for e in sm:
                key = (e["cs"], e["ip"])
                hist[key] = hist.get(key, 0) + 1
            say("%s: %d samples, %d distinct CS:IP, IF=1 in %d" % (
                nm, len(sm), len(hist), sum(1 for e in sm if e["flags"] & 0x200)))
            for (cs, ip), n in sorted(hist.items(), key=lambda x: -x[1])[:8]:
                say("  %3d x %04X:%04X  %s" % (n, cs, ip, where(cs, ip, k, imgs)))
    tr = rd("trace.json", [])
    if tr:
        pts = []
        for e in tr:
            if not pts or pts[-1] != (e["cs"], e["ip"]):
                pts.append((e["cs"], e["ip"]))
        uniq = sorted(set(pts))
        say("single-step trace: %d steps, %d distinct CS:IP%s" % (
            len(tr), len(uniq), "  (NO PROGRESS: halted, or a jump to itself)"
            if len(uniq) == 1 else ""))
        for cs, ip in uniq[:24]:
            b = next(e["bytes"] for e in tr if (e["cs"], e["ip"]) == (cs, ip))
            say("  %04X:%04X  %-14s %s" % (cs, ip, b[:12], where(cs, ip, k, imgs)))
    say("")
    tk = rd("ticks.json", {})
    if tk.get("first"):
        say("timer over %s emulated ms: %s" % (tk.get("emulated_ms_between"), ", ".join(
            "%s %04X->%04X %s" % (n, tk["first"][n], tk["second"][n],
                                  "MOVING" if tk["moved"][n] else "STOPPED")
            for n in tk["first"])))
    if hw.get("pic1"):
        for p in ("pic1", "pic2"):
            q = hw[p]
            say("%s: IMR %02X (masked: %s)  IRR %02X  ISR %02X  ICW1 %02X ICW4 %02X OCW3 %02X" % (
                p.upper(), q["imr"], ",".join(str(i) for i in range(8) if q["imr"] >> i & 1)
                or "none", q["irr"], q["isr"], q["icw1"], q["icw4"], q["ocw3"]))
        say("  IRQ0: %s, %s, %s" % (
            "MASKED" if hw["pic1"]["imr"] & 1 else "unmasked",
            "IN SERVICE (no EOI yet)" if hw["pic1"]["isr"] & 1 else "not in service",
            "requested" if hw["pic1"]["irr"] & 1 else "not requested"))
        say("  NMI %s mask %s; PIT: %s" % (hw.get("nmi"), hw.get("nmi_mask"), "; ".join(
            "ch%d mode %s reload %s count %s out %s" % (i, c.get("mode"), c.get("reload"),
                                                        c.get("count"), c.get("out"))
            for i, c in enumerate(hw.get("pit") or []) if c)))
    elif os.path.isfile(os.path.join(d, "hw.json")):
        say("PIC/PIT: not read (an 86Box without patch 09 - rebuild with os88box.py build)")
    say("")
    if mem and k.lin:
        say("kernel state:")
        for n in ("ticks", "sch_cur", "spl_live", "mem_base", "mem_top"):
            v = k.word(n)
            if v is not None:
                say("  [%s] = %04X" % (n, v))
        a = k.lin.get("inst_tab")
        if a:
            say("instances (inst_tab):")
            for i in range(k.equ.get("INST_MAX", 12)):
                r = mem[a + 32 * i:a + 32 * i + 32]
                if len(r) < 32 or r[0] == 0:
                    continue
                nm = r[12:28].split(b"\0")[0].decode("latin-1")
                say("  slot %2d state %d kind %02X task %3d base %04X size %5d  %s" % (
                    i, r[0], r[2], r[3], r[6] | r[7] << 8, r[8] | r[9] << 8, nm))
        try:
            import heapmap

            class _Q(object):
                def read(self, lin, n):
                    return mem[lin:lin + n]
            syms = {n: k.lin[n] for n in ("mem_base", "mem_top", "spl_live", "mem_tab")}
            hm = heapmap.Map(_Q(), syms)
            say("heap claims (mem_tab):")
            for cl in hm.claims:
                say("  " + repr(cl))
        except Exception as e:
            say("  (heap map not read: %s)" % e)
    if imgs:
        say("images found in memory (build/**/*.bin, by content):")
        for at, p, r, n in imgs.hits:
            say("  %05X seg %04X  %-14s %6d bytes  %3.0f%% same" % (
                at, at >> 4, os.path.basename(p), n, r * 100))
    fl = os.path.join(d, "faults.txt")
    if os.path.isfile(fl) and open(fl).read().strip():
        say("")
        say("fault log (os88box faults --all):")
        o.extend("  " + x for x in open(fl).read().splitlines()[-20:])
    er = meta.get("errors") or []
    if er:
        say("")
        say("steps that failed:")
        o.extend("  " + x for x in er)
    return "\n".join(o) + "\n"


def analyse(path, build=None):
    if os.path.isdir(path):
        return summarise(path, build)
    tmp = tempfile.mkdtemp(prefix="os88snap-")
    try:
        with tarfile.open(path) as tf:
            for m in tf.getmembers():   # our own format: plain files only
                if not (m.isfile() or m.isdir()) or m.name.startswith("/") or ".." in m.name:
                    raise SystemExit("os88boxsnap: %s is not a snapshot" % path)
            tf.extractall(tmp)
        sub = [os.path.join(tmp, x) for x in os.listdir(tmp)]
        return summarise(sub[0] if len(sub) == 1 else tmp, build)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="os88boxsnap.py", description=__doc__.split("\n\n")[0])
    sp = ap.add_subparsers(dest="verb", required=True)
    s = sp.add_parser("snapshot")
    s.add_argument("name")
    s.add_argument("outdir", nargs="?", default=".")
    s.add_argument("--mem-kb", type=int, default=MEM_KB)
    s.add_argument("--trace", type=int, default=200)
    s.add_argument("--keep-held", action="store_true",
                   help="leave the machine held afterwards (default: let it run again)")
    a = sp.add_parser("analyse")
    a.add_argument("path")
    a.add_argument("--build", help="the build directory that made the disks (default build/)")
    o = ap.parse_args(argv)
    if o.verb == "snapshot":
        snapshot(o.name, o.outdir, o.mem_kb, o.trace, not o.keep_held)
    else:
        sys.stdout.write(analyse(o.path, o.build))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
