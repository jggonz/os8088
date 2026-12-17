#!/usr/bin/env python3
"""w16app.py - bring one Windows 3.x program up on WIN16 (SPEC.md 124), the
way WordPerfect 5.2 for Windows was (PR #464, docs/plans/WIN16-WPWIN-PLAN.md).

The program is the USER'S OWN copy. Nothing this script reads or writes
enters the repository: the kit, the disk images and the screenshots all live
outside it (or under build-*/, which git ignores).

THE KIT (one directory per program, outside the repository):

    <kit>/tree/       the program's files, laid out as on C: (WPWIN/, WPC/ ...)
    <kit>/windows/    what the installer put in C:\\WINDOWS: its own .INI
                      files, the sections it added to WIN.INI, and SYSTEM/
                      for any library it copied there. WIN16 keeps this
                      directory at SYSTEM\\APPDATA\\WIN16 (SPEC.md 124.14, O5)

Commands (run from the os8088 worktree under test):

  refcheck IMG                  which Windows a reference disk holds, and
                                whether its install finished (WIN.COM, the
                                shell). Refuses a 3.0 or a broken 3.1 disk.
  harvest PRISTINE INSTALLED KIT
                                every file the program's installer added or
                                changed, read off two reference disks (the
                                same Windows before and after), into KIT
  lacks DIR...                  the imports the program's files name that
                                WIN16 does not export, file by file
  mkimg KIT OUT.img --start DIR\\PROG.EXE [--arm mega|big] [--geom C/H/S]
                                an os8088 hard disk: the arm's system, WIN16
                                and DOS.O88 in C:\\WIN16, the kit, and a
                                desktop autostart link to the program
  start IMG [--mb 16] [--cpu 486]   QEMU, headless, QMP + port E9 log
  key K...  | type TEXT          QEMU key names (spc, ret, alt-f, shift-a)
  typewait --region X0,Y0,X1,Y1 TEXT|@key[*n] ...
                                one key, then wait until that screen region
                                changes (a status bar's position field):
                                keys sent faster than the program takes
                                them are dropped (LESSONS: typing)
  mouse ARGS...                 tools/mouse.py with this run's socket and
                                the --screen you give (e.g. --screen 640x350)
  shot NAME [crop zoom]         RUN/shots/NAME.png via tools/shot.py
  hmp CMD | quit
  compose LEFT.png RIGHT.png OUT.png [--left L] [--right R]
                                the PR's side-by-side, labelled
  nedis FILE SEG [LO HI]        disassemble one NE segment, each relocation
                                named (a crash's SEG:OFF, an import's site)

Environment: W16RUN (default ./build-app) is this run's directory: q.sock,
q.pid, e9.log and shots/. Keep it short (a QMP socket path dies past ~104
bytes). Use one W16RUN per adapter build (build-app-ega, ...).
"""
import argparse
import configparser
import filecmp
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

ROOT = os.path.abspath(".")
RUN = os.path.abspath(os.environ.get("W16RUN", "build-app"))
SOCK = os.path.join(RUN, "q.sock")
PART = 32256                    # a reference disk's FAT16 partition: LBA 63
MTENV = dict(os.environ, MTOOLS_SKIP_CHECK="1", MTOOLS_NO_VFAT="1")
NAME_OK = re.compile(r"^[A-Z0-9_-]{1,8}(\.[A-Z0-9_-]{0,3})?$")
KEYS = {" ": "spc", "/": "slash", "\\": "backslash", ".": "dot",
        ":": "shift-semicolon", ";": "semicolon", "\n": "ret", "-": "minus",
        "=": "equal", ",": "comma", "'": "apostrophe", "!": "shift-1",
        "?": "shift-slash", "*": "shift-8", "(": "shift-9", ")": "shift-0",
        "_": "shift-minus", "+": "shift-equal", "\t": "tab"}


def die(msg):
    sys.exit("w16app: " + msg)


def need_tree():
    if not os.path.exists(os.path.join(ROOT, "apps", "win16", "w16api.inc")):
        die("run this from the root of the os8088 worktree under test")


# ---------------------------------------------------------------- reference

def extract(img, dest):
    """the whole C: of a reference disk into dest"""
    os.makedirs(dest, exist_ok=True)
    r = subprocess.run(["mcopy", "-s", "-n", "-p", "-m", "-i",
                        "%s@@%d" % (img, PART), "::*", dest],
                       env=MTENV, capture_output=True, text=True)
    if r.returncode:
        die("mcopy could not read %s: %s" % (img, r.stderr.strip()[-300:]))


def find_ci(d, *parts):
    """a path under d, matched without regard to case"""
    for p in parts:
        if not os.path.isdir(d):
            return None
        hit = [x for x in os.listdir(d) if x.upper() == p.upper()]
        if not hit:
            return None
        d = os.path.join(d, hit[0])
    return d


def cmd_refcheck(a):
    with tempfile.TemporaryDirectory() as t:
        for f in ("WIN.COM", "SYSTEM.INI"):
            subprocess.run(["mcopy", "-n", "-i", "%s@@%d" % (a.img, PART),
                            "::/WINDOWS/" + f, t], env=MTENV,
                           capture_output=True)
        subprocess.run(["mcopy", "-n", "-i", "%s@@%d" % (a.img, PART),
                        "::/WINDOWS/SYSTEM/USER.EXE", t], env=MTENV,
                       capture_output=True)
        user = os.path.join(t, "USER.EXE")
        ver = None
        if os.path.exists(user):
            d = open(user, "rb").read()
            i = d.find(b"FileVersion\0")
            if i >= 0:
                j = i + len(b"FileVersion\0")
                while d[j] == 0:
                    j += 1
                ver = d[j:d.index(b"\0", j)].decode("latin-1").strip()
        shell = None
        si = os.path.join(t, "SYSTEM.INI")
        if os.path.exists(si):
            m = re.search(rb"(?im)^\s*shell\s*=\s*(\S+)", open(si, "rb").read())
            shell = m.group(1).decode().lower() if m else None
        wincom = os.path.exists(os.path.join(t, "WIN.COM"))
    print("USER.EXE FileVersion:", ver or "none (Windows 3.0 has no version resource)")
    print("WIN.COM:", "present" if wincom else "MISSING")
    print("SYSTEM.INI shell=", shell)
    bad = []
    if not ver or not ver.startswith("3.1"):
        bad.append("this is not Windows 3.1")
    if not wincom:
        bad.append("no WIN.COM: Setup did not finish")
    if shell != "progman.exe":
        bad.append("shell is not progman.exe: Setup did not finish")
    if bad:
        die("%s: %s" % (a.img, "; ".join(bad)))
    print("ok: a finished Windows 3.1 install")


def ini_sections(path):
    cp = configparser.RawConfigParser(strict=False, interpolation=None)
    cp.optionxform = str
    try:
        cp.read_string(open(path, "rb").read().decode("latin-1"))
    except configparser.Error:
        pass
    return cp


def cmd_harvest(a):
    with tempfile.TemporaryDirectory() as t:
        before, after = os.path.join(t, "b"), os.path.join(t, "a")
        extract(a.pristine, before)
        extract(a.installed, after)
        added = []
        for dp, _, fns in os.walk(after):
            rel = os.path.relpath(dp, after)
            for f in fns:
                r = f if rel == "." else os.path.join(rel, f)
                old = os.path.join(before, r)
                if os.path.exists(old) and filecmp.cmp(old, os.path.join(after, r), shallow=False):
                    continue
                added.append(r)
        notes = []
        for r in sorted(added):
            parts = r.split(os.sep)
            src = os.path.join(after, r)
            up = [p.upper() for p in parts]
            if up[0] == "WINDOWS":
                if len(up) == 2 and up[1] == "WIN.INI":
                    old = ini_sections(os.path.join(before, r)) if os.path.exists(os.path.join(before, r)) else None
                    new = ini_sections(src)
                    keep = [s for s in new.sections()
                            if old is None or not old.has_section(s)
                            or dict(old.items(s)) != dict(new.items(s))]
                    if keep:
                        dst = os.path.join(a.kit, "windows", "WIN.INI")
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with open(dst, "w", newline="\r\n") as f:
                            for s in keep:
                                f.write("[%s]\n" % s)
                                for k, v in new.items(s):
                                    f.write("%s=%s\n" % (k, v))
                                f.write("\n")
                        notes.append("WIN.INI: sections %s -> windows/WIN.INI "
                                     "(check each: a changed Windows section such as "
                                     "[windows] or [fonts] is Windows', not the program's)"
                                     % ", ".join(keep))
                    continue
                if len(up) == 2 and up[1] in ("SYSTEM.INI", "PROGMAN.INI", "REG.DAT",
                                              "CONTROL.INI", "WIN386.SWP", "386SPART.PAR"):
                    notes.append("%s changed: Windows' own, not copied (read its diff "
                                 "if the program installed a driver there)" % r)
                    continue
                if up[-1].endswith(".GRP"):
                    notes.append("%s: a Program Manager group, not copied" % r)
                    continue
                dst = os.path.join(a.kit, "windows", *parts[1:])
            elif up[0] in ("DOS",) or (len(up) == 1 and up[0] in (
                    "AUTOEXEC.BAT", "CONFIG.SYS", "AUTOEXEC.BAK", "CONFIG.BAK")):
                notes.append("%s changed: DOS's, not copied" % r)
                continue
            else:
                dst = os.path.join(a.kit, "tree", *parts)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            print("+", r)
    for n in notes:
        print("note:", n)
    print("kit:", os.path.abspath(a.kit))


# ---------------------------------------------------------------- census

def cmd_lacks(a):
    need_tree()
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import w16reach
    import os88ne
    mods, rows = w16reach.provided()
    byname = {}                 # an import by NAME (GDI's SELECTOBJECT): its ordinal
    for m, tab in os88ne.load_specs().items():
        if isinstance(tab, dict):
            for o, n in tab.items():
                byname[(m.upper(), str(n[0] if isinstance(n, tuple) else n).upper())] = o
    up = {m.upper() for m in mods}
    miss, other, own = {}, {}, set()
    for d in a.dirs:
        for dp, _, fns in os.walk(d):
            own |= {os.path.splitext(f)[0].upper() for f in fns}
    for d in a.dirs:
        for dp, _, fns in os.walk(d):
            for f in sorted(fns):
                if not f.upper().endswith((".EXE", ".DLL", ".DRV", ".SCR", ".CPL")):
                    continue
                p = os.path.join(dp, f)
                x = w16reach.census(p)
                if not x:
                    continue
                for i in x["imports"]:
                    k = (i["module"].upper(), i["ordinal"])
                    if k[1] is None and i.get("name"):
                        k = (k[0], byname.get((k[0], i["name"].upper())))
                    if k[0] in up and k not in rows:
                        miss.setdefault((k[0], k[1], i.get("name")), set()).add(f)
                    elif k[0] not in up and k[0] not in own:
                        other.setdefault(k[0], set()).add(f)
    for (m, o, n), fs in sorted(miss.items(), key=lambda t: (t[0][0], t[0][1] or 0)):
        print("%-8s %4s %-28s %s" % (m, o, n or "", " ".join(sorted(fs))))
    print("%d imports of WIN16's modules that WIN16 does not export" % len(miss))
    for m, fs in sorted(other.items()):
        print("module %-10s not WIN16's: %s" % (m, " ".join(sorted(fs))))
    print("(the program's own libraries are not listed: WIN16 loads those from "
          "beside it. A module listed above is R4: no one provides it)")


# ---------------------------------------------------------------- the disk

def cmd_mkimg(a):
    need_tree()
    B = os.path.abspath(a.build)
    if a.arm == "mega":
        K = os.path.join(B, "megak")
        sysimg, boot, kern = (os.path.join(B, "mega.img"), os.path.join(K, "boothd.bin"),
                              os.path.join(K, "kernel.sys"))
        w16, dos = os.path.join(K, "apps", "win16.o88"), os.path.join(K, "kdos", "DOS.O88")
    else:
        sysimg, boot, kern = (os.path.join(B, "os8088.img"), os.path.join(B, "boothd.bin"),
                              os.path.join(B, "kernel.sys"))
        w16, dos = os.path.join(B, "win16.o88"), os.path.join(B, "win16", "DOS.O88")
    for p in (sysimg, boot, kern, w16, dos, os.path.join(B, "mbr.bin")):
        if not os.path.exists(p):
            die("%s is missing: build the arm first (`make %s`, and `make %s`)"
                % (p, "mega" if a.arm == "mega" else "",
                   "build/win16/DOS.O88" if a.arm == "big" else "mega"))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    t = tempfile.mkdtemp()
    try:
        sysd = os.path.join(t, "sys")
        os.makedirs(sysd)
        subprocess.run(["mcopy", "-s", "-n", "-i", sysimg, "::*", sysd], env=MTENV,
                       check=True, capture_output=True)
        args, late = [], []

        def add(dosdir, host):
            """os88disk takes A-Z 0-9 _ - 8.3 names only; DOS allows more
            ({ } ~ ! ...), so those go on with mcopy afterwards"""
            name = os.path.basename(host).upper()
            dirs = [x for x in dosdir.split("/") if x]
            if (NAME_OK.match(name) and all(NAME_OK.match(x) for x in dirs)
                    and os.path.getsize(host)):     # ...and refuses an empty file
                args.append(host if not dirs else "/".join(dirs) + ":" + host)
            else:
                late.append(("/".join(dirs), host))

        for dp, _, fns in os.walk(sysd):
            rel = os.path.relpath(dp, sysd)
            for f in sorted(fns):
                if rel == "." and f.upper() in ("KERNEL.SYS", "ASSOC.DAT"):
                    continue
                add("" if rel == "." else rel.replace(os.sep, "/").upper(), os.path.join(dp, f))
        for sub, dosroot in (("tree", ""), ("windows", "SYSTEM/APPDATA/WIN16")):
            top = os.path.join(a.kit, sub)
            for dp, _, fns in os.walk(top):
                rel = os.path.relpath(dp, top)
                d = dosroot if rel == "." else "/".join(
                    x for x in (dosroot, rel.replace(os.sep, "/").upper()) if x)
                for f in sorted(fns):
                    add(d, os.path.join(dp, f))
        lnk = os.path.join(t, "START.LNK")
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88lnk.py"), lnk,
                        a.start, "--vol", "C", "--kind", "document"], check=True)
        args += ["AUTOSTRT:" + lnk, "WIN16:" + w16, "WIN16:" + dos]
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "os88disk.py"),
                            "-o", a.out, "--hdd", "--mbr", os.path.join(B, "mbr.bin"),
                            "--boot", boot, "--kernel", kern, "--geometry", a.geom,
                            "--folder", "SYSTEM/APPDATA/WIN16"] + args,
                           capture_output=True, text=True)
        if r.returncode:
            die("os88disk refused: " + (r.stderr or r.stdout)[-1500:])
        for d, host in late:
            if d:
                cur = ""
                for x in d.split("/"):
                    cur += "/" + x
                    subprocess.run(["mmd", "-i", "%s@@%d" % (a.out, PART), "::" + cur],
                                   env=MTENV, capture_output=True)
            subprocess.run(["mcopy", "-o", "-i", "%s@@%d" % (a.out, PART), host,
                            "::/%s/%s" % (d, os.path.basename(host).upper()) if d
                            else "::/" + os.path.basename(host).upper()],
                           env=MTENV, check=True)
        print("wrote %s (%d files, %d added by mcopy), autostart %s"
              % (a.out, len(args), len(late), a.start))
    finally:
        shutil.rmtree(t)


# ---------------------------------------------------------------- QEMU

def qmp(cmds):
    s = socket.socket(socket.AF_UNIX)
    s.connect(SOCK)
    f = s.makefile("rw")
    f.readline()
    out = []
    for obj in [{"execute": "qmp_capabilities"}] + cmds:
        f.write(json.dumps(obj) + "\n")
        f.flush()
        while True:
            m = json.loads(f.readline())
            if "return" in m or "error" in m:
                out.append(m)
                break
        if "sendkey" in obj.get("arguments", {}).get("command-line", ""):
            time.sleep(0.1)
    s.close()             # QMP serves one client: never hold the socket open
    return out[1:]


def hmp(line):
    return qmp([{"execute": "human-monitor-command", "arguments": {"command-line": line}}])[0]


def keyname(ch):
    if ch in KEYS:
        return KEYS[ch]
    return "shift-" + ch.lower() if ch.isupper() else ch


def keylist(items):
    keys = []
    for it in items:
        if it.startswith("@"):
            k, _, n = it[1:].partition("*")
            keys += [k] * int(n or 1)
        else:
            keys += [keyname(c) for c in it.replace("\\n", "\n")]
    return keys


def cmd_start(a):
    os.makedirs(os.path.join(RUN, "shots"), exist_ok=True)
    if os.path.exists(os.path.join(RUN, "q.pid")):
        pid = open(os.path.join(RUN, "q.pid")).read().strip()
        if pid and subprocess.run(["kill", "-0", pid], capture_output=True).returncode == 0:
            die("a QEMU (pid %s) already runs for %s: `quit` it first" % (pid, RUN))
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    subprocess.run(["qemu-system-i386", "-M", "pc", "-m", str(a.mb), "-cpu", a.cpu,
                    "-drive", "file=%s,format=raw,if=ide,index=0" % os.path.abspath(a.img),
                    "-boot", "c", "-vga", "std", "-display", "none",
                    "-debugcon", "file:" + os.path.join(RUN, "e9.log"),
                    "-qmp", "unix:%s,server,nowait" % SOCK,
                    "-pidfile", os.path.join(RUN, "q.pid"), "-daemonize"], check=True)
    print("started; QMP", SOCK)


def cmd_key(a):
    qmp([{"execute": "human-monitor-command", "arguments": {"command-line": "sendkey " + k}}
         for k in a.keys])


def cmd_type(a):
    cmd_key(argparse.Namespace(keys=keylist([" ".join(a.text)])))


def screen_hash(region):
    p = os.path.join(RUN, "fb.ppm")
    qmp([{"execute": "screendump", "arguments": {"filename": p}}])
    d = open(p, "rb").read()
    hdr = d.split(b"\n", 3)
    w, h = map(int, hdr[1].split())
    px = hdr[3]
    x0, y0, x1, y1 = region
    return hashlib.md5(b"".join(px[(y * w + x0) * 3:(y * w + x1) * 3]
                                for y in range(y0, min(y1, h)))).hexdigest()


def cmd_typewait(a):
    region = [int(x) for x in a.region.split(",")]
    miss = 0
    keys = keylist(a.items)
    for k in keys:
        h0 = screen_hash(region)
        hmp("sendkey " + k)
        t = time.time()
        while screen_hash(region) == h0:
            if time.time() - t > a.wait:
                miss += 1
                print("no change after", k, flush=True)
                break
            time.sleep(0.25)
        time.sleep(0.3)
    print("sent %d keys, %d with no change" % (len(keys), miss))


def cmd_mouse(a):
    sys.exit(subprocess.run([sys.executable, os.path.join(ROOT, "tools", "mouse.py")]
                            + a.pre + [SOCK] + a.rest).returncode)


def cmd_shot(a):
    out = os.path.join(RUN, "shots", a.name + ".png")
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "shot.py"), SOCK, out] + a.extra,
                   check=True, stdout=subprocess.DEVNULL)
    print(out)


def cmd_hmp(a):
    print(hmp(" ".join(a.cmd)))


def cmd_quit(a):
    try:
        hmp("quit")
    except OSError:
        pass


# ---------------------------------------------------------------- evidence

def cmd_compose(a):
    from PIL import Image, ImageDraw
    L, R = Image.open(a.left_png).convert("RGB"), Image.open(a.right_png).convert("RGB")
    c = Image.new("RGB", (L.width + 8 + R.width, max(L.height, R.height) + 18), (255, 255, 255))
    d = ImageDraw.Draw(c)
    d.text((4, 3), a.left, fill=(0, 0, 0))
    d.text((L.width + 12, 3), a.right, fill=(0, 0, 0))
    c.paste(L, (0, 18))
    c.paste(R, (L.width + 8, 18))
    c.save(a.out)
    print(a.out)


def cmd_nedis(a):
    need_tree()
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import os88ne
    specs = os88ne.load_specs()
    ne = os88ne.NE(open(a.file, "rb").read())
    s = ne.segs[a.seg - 1]
    lo = int(a.lo, 16) if a.lo else 0
    hi = int(a.hi, 16) if a.hi else len(s.data)

    def nm(tgt):
        if tgt[0] == "import":
            m, o = tgt[1], tgt[2]
            sp = specs.get(m.upper())
            n = sp.get(o) if isinstance(o, int) and isinstance(sp, dict) else None
            n = n[0] if isinstance(n, tuple) else n
            return "%s.%s%s" % (m, o, (" " + str(n)) if n else "")
        if tgt[0] == "internal":
            return "seg%d:%04x" % (tgt[1], tgt[2])
        return str(tgt)
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(s.data)
    out = subprocess.run(["ndisasm", "-b16", "-o", "0", f.name],
                         capture_output=True, text=True).stdout
    os.unlink(f.name)
    for line in out.splitlines():
        m = re.match(r"([0-9A-F]{8})\s+([0-9A-F]+)\s+(.*)", line)
        if not m:
            continue
        ad, ln = int(m.group(1), 16), len(m.group(2)) // 2
        if ad < lo or ad > hi:
            continue
        notes = [nm(s.site[x][1]) for x in range(ad, ad + ln) if x in s.site]
        print("%04x  %-20s %s%s" % (ad, m.group(2), m.group(3),
                                    ("   ; " + ", ".join(notes)) if notes else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("refcheck"); p.add_argument("img"); p.set_defaults(f=cmd_refcheck)
    p = sp.add_parser("harvest"); p.add_argument("pristine"); p.add_argument("installed")
    p.add_argument("kit"); p.set_defaults(f=cmd_harvest)
    p = sp.add_parser("lacks"); p.add_argument("dirs", nargs="+"); p.set_defaults(f=cmd_lacks)
    p = sp.add_parser("mkimg"); p.add_argument("kit"); p.add_argument("out")
    p.add_argument("--start", required=True, help=r"the program, as DIR\PROG.EXE on C:")
    p.add_argument("--arm", choices=("mega", "big"), default="mega")
    p.add_argument("--build", default="build")
    p.add_argument("--geom", default="130/16/63")
    p.set_defaults(f=cmd_mkimg)
    p = sp.add_parser("start"); p.add_argument("img"); p.add_argument("--mb", type=int, default=16)
    p.add_argument("--cpu", default="486"); p.set_defaults(f=cmd_start)
    p = sp.add_parser("key"); p.add_argument("keys", nargs="+"); p.set_defaults(f=cmd_key)
    p = sp.add_parser("type"); p.add_argument("text", nargs="+"); p.set_defaults(f=cmd_type)
    p = sp.add_parser("typewait"); p.add_argument("--region", required=True)
    p.add_argument("--wait", type=float, default=20.0)
    p.add_argument("items", nargs="+"); p.set_defaults(f=cmd_typewait)
    p = sp.add_parser("shot"); p.add_argument("name"); p.add_argument("extra", nargs="*")
    p.set_defaults(f=cmd_shot)
    p = sp.add_parser("hmp"); p.add_argument("cmd", nargs="+"); p.set_defaults(f=cmd_hmp)
    p = sp.add_parser("quit"); p.set_defaults(f=cmd_quit)
    p = sp.add_parser("compose"); p.add_argument("left_png"); p.add_argument("right_png")
    p.add_argument("out"); p.add_argument("--left", default="Windows 3.1 (real, QEMU)")
    p.add_argument("--right", default="os8088 WIN16 (QEMU)"); p.set_defaults(f=cmd_compose)
    p = sp.add_parser("nedis"); p.add_argument("file"); p.add_argument("seg", type=int)
    p.add_argument("lo", nargs="?"); p.add_argument("hi", nargs="?"); p.set_defaults(f=cmd_nedis)
    if len(sys.argv) > 1 and sys.argv[1] == "mouse":     # pass mouse.py's own arguments through
        pre, rest = [], sys.argv[2:]
        if rest[:1] == ["--screen"]:
            pre, rest = rest[:2], rest[2:]
        return cmd_mouse(argparse.Namespace(pre=pre, rest=rest))
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
