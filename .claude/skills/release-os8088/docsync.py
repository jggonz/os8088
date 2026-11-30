#!/usr/bin/env python3
"""Bring the website's Docs section (os8088.com/docs/) up to the release build.

    python3 .claude/skills/release-os8088/docsync.py --web "$WEB_REPO"          # report
    python3 .claude/skills/release-os8088/docsync.py --web "$WEB_REPO" --write  # apply
    ... --write --take CTRL_DRV,WIN16_O88   # carry these even though the web edited them

Run from the OS repo, after step 2's builds and `make budget-check` (which
leaves build/smallk/). The Docs section carries three kinds of content, and
this treats each the way it can honestly be treated:

  MEASURED -- regenerated here, with nothing left to judgement.
    * The disk guide's inventory (public/guide/disk-guide.json): every path,
      size, attribute, free-cluster count and embedded README of every image
      it lists, read off build/ by the WEB repo's own
      tools/sync_disk_guide.py, then re-checked with its --check.
    * The memory model's kernel figures (public/js/memory-map.js `builds`),
      from tools/kernsize.py --json --strict on kern_big and kern_small --
      the same recipe the page's caption names.
    * The two captions that quote the snapshot the above came from
      (the disk guide's "N images built from source commit X (build N)" and
      the memory model's "Layout measured from source commit X").

  CHECKED PROSE -- an article whose caption says "Checked against source
    commit X". Its caption is bumped ONLY when no commit since X touched a
    file the article links to; otherwise it is left alone and listed, because
    moving it would claim a review nobody did.

  CARRIED -- the guide's manuals and one-line file entries are written in
    THIS repo (tools/guide/manuals/*.md, tools/guide/entries.toml) and
    published as rendered copies inside disk-guide.json. Each is compared
    with its web copy: one missing on the web is added, one whose web copy
    is a render of an OLDER version of the OS file is replaced, and one
    whose web copy matches no OS version at all was edited on the web side
    and is never overwritten -- it is listed, as DRIFT (carry the web edit
    back into the OS file) or, when the OS file also changed since the
    guide's snapshot, as a CONFLICT to merge by hand. A manual or entry for
    a file on no listed disk is skipped. A manual naming a screenshot the
    web does not have is listed with the shot ids to capture.

  PROSE -- every other article. Listed with the commits since the snapshot
    that touched the source files it links to (each article's GitHub links
    ARE its source map), so a person reads those and nothing else.

It also lists what only a person can supply: files new to an image that the
guide has no manual or entry for, release images (mkzip.py's ITEMS) the guide
does not list at all, image names the Docs prose quotes that no longer exist,
and GitHub links to OS files that have gone.

It refuses the inventory when an image the guide lists is not built -- the
guide's caption claims ALL of them came from one commit, so a partial sync is
a false caption. Build the missing disks, or ship the release with the guide
on the previous snapshot and say so in the PR body.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

OS_REPO = Path(__file__).resolve().parents[3]
SKILL = Path(__file__).resolve().parent
GH = r'https://github\.com/jggonz/os8088/'
# Files nearly every commit touches. An article linking one is not flagged
# for it -- it would be flagged every release and the list would stop being
# read. Step 4a's read of the whole release log is what covers them.
HUBS = {'Makefile', 'SPEC.md', 'README.md', 'kernel/kernel.asm', 'docs/INDEX.md'}


def git(*args):
    return subprocess.run(['git', '-C', str(OS_REPO), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def kernsize(build, *defines):
    out = subprocess.run([sys.executable, 'tools/kernsize.py', '--json', '--strict',
                          '--build', build, '--ico', build, *defines],
                         cwd=OS_REPO, check=True, capture_output=True, text=True).stdout
    k = json.loads(out)
    # vgacode is kern_big's VGA-only code rung (SPEC.md 2.10.9), between LOW
    # and COLD; without a VGA the cold code slides over it at boot, which the
    # page's model shows by dropping the rung.
    return {'image': k['imgpara'], 'cold': k['coldpara'], 'fat': k['fatpara'],
            'low': k['lowpara'], 'vga': k['vgabufpara'],
            'vgacode': (k.get('vga', 0) + 15) // 16}


def articles(html):
    """(id, start, end, body) for each Docs article, in page order."""
    return [(m.group(1), m.start(), m.end(), m.group(0)) for m in
            re.finditer(r'<article\b[^>]*\bid="([^"]+)".*?</article>', html, re.S)]


def sources(body):
    return sorted(set(re.findall(GH + r'(?:blob|tree)/main/([^"#?]+)', body)))


def commits_touching(old, paths):
    paths = [p for p in paths if p not in HUBS]
    if not paths:
        return []
    log = git('log', '--oneline', '--no-merges', f'{old}..HEAD', '--', *paths)
    return log.splitlines() if log else []


def pin_review(manuals, old, new, apply):
    """Manuals link their sources at a pinned commit. Move a manual's pin to
    `new` when nothing it links to changed; return the ones that did."""
    review = {}
    for key, manual in manuals.items():
        html = manual.get('html', '')
        paths = sorted(set(re.findall(GH + rf'(?:blob|tree)/{old}/([^"#?]+)', html)))
        if not paths or old == new:
            continue
        hits = commits_touching(old, paths)
        if hits:
            review[key] = hits
        elif apply:
            manual['html'] = re.sub(GH + rf'(blob|tree)/{old}/',
                                    rf'https://github.com/jggonz/os8088/\1/{new}/', html)
    return review


def guide_shots(web):
    """{shot id: (url, w, h)} for the screenshots the web guide already has."""
    import struct
    out = {}
    d = web / 'public/guide/shots'
    for p in sorted(d.glob('*.png')) if d.is_dir() else []:
        with open(p, 'rb') as f:
            w, h = struct.unpack('>II', f.read(24)[16:24])
        out[p.stem] = ('/guide/shots/' + p.name, w, h)
    return out


def carry_text(guide, web, old, apply, take=()):
    """Bring the OS-authored manuals and entries into `guide` (see CARRIED in
    the docstring). Returns (added, updated, drift, conflict, skipped, pending,
    webonly), each a sorted list of keys (pending: (key, [shot ids]))."""
    import tomllib
    sys.path.insert(0, str(OS_REPO / 'tools'))
    import os88guide
    sys.path.pop(0)
    shots = guide_shots(web)
    on_disk, bare = set(), set()     # bare: shown with no description of its own
    for disk in guide['disks']:
        for row in disk.get('tree', []):
            name = row[0].rstrip('/').split('/')[-1] + ('/' if row[0].endswith('/') else '')
            on_disk.add(name)
            # row[3] describes a file by WHERE it is, and so does a CP/M user
            # area (A/0/...), which tools/os88guide.py describes from its own table
            if len(row) <= 3 and not re.search(r'(^|/)[A-P]/\d+/', row[0]):
                bare.add(name)
    manual_keys = {n.rstrip('/').replace('.', '_') for n in on_disk} | \
                  {n.rstrip('/') for n in on_disk}

    def render(text):
        title = re.search(r'^#\s+(.*)$', text, re.M)
        return {'title': title.group(1) if title else None,
                'html': os88guide.md(re.sub(r'^#\s+.*\n', '', text, count=1), shots)}

    def history(rel):
        """Every committed version of an OS file, newest first."""
        out = []
        for h in git('log', '--format=%h', '--', rel).split():
            try:
                out.append(git('show', f'{h}:{rel}'))
            except subprocess.CalledProcessError:
                pass
        return out

    def changed_since(rel):
        return bool(git('log', '--format=%h', f'{old}..HEAD', '--', rel))

    added, updated, drift, conflict, skipped, pending = [], [], [], [], [], []

    def decide(key, cur, web_val, older_vals, os_moved, store):
        if web_val == cur:
            return
        if web_val is None:
            added.append(key)
        elif key in take or any(v == web_val for v in older_vals()):
            updated.append(key)
        else:
            (conflict if os_moved() else drift).append(key)
            return
        if apply:
            store(cur)

    mdir = OS_REPO / 'tools/guide/manuals'
    for p in sorted(mdir.glob('*.md')):
        key = p.stem.upper()
        if key not in manual_keys:
            skipped.append(key)
            continue
        rel = str(p.relative_to(OS_REPO))
        cur = render(p.read_text(encoding='utf-8'))
        if cur['title'] is None:
            cur['title'] = key
        web_val = guide['manuals'].get(key)
        if web_val is not None:
            web_val = {'title': web_val.get('title'), 'html': web_val.get('html')}

        def older(rel=rel):
            for text in history(rel):
                v = render(text)
                yield {'title': v['title'] or key, 'html': v['html']}
        decide(key, cur, web_val, older, lambda rel=rel: changed_since(rel),
               lambda v, key=key: guide['manuals'].__setitem__(key, v))
        if 'shot pending' in cur['html'] and (key in added or key in updated):
            pending.append((key, sorted(set(re.findall(
                r'shot pending.*?<code>([^<]+)</code>', cur['html'], re.S)))))

    rel = 'tools/guide/entries.toml'
    entries = tomllib.loads((OS_REPO / rel).read_text(encoding='utf-8'))
    try:                    # one file holds every entry: judge each by its own value
        at_old = tomllib.loads(git('show', f'{old}:{rel}'))
    except subprocess.CalledProcessError:
        at_old = {}
    old_tables = None
    for name, cur in entries.items():
        if name not in on_disk:
            skipped.append(name)
            continue

        def older():
            nonlocal old_tables
            if old_tables is None:
                old_tables = [tomllib.loads(t) for t in history(rel)]
            return (t.get(name) for t in old_tables)
        decide(name, cur, guide['entries'].get(name), older,
               lambda name=name, cur=cur: at_old.get(name) != cur,
               lambda v, name=name: guide['entries'].__setitem__(name, v))
    # The other direction: text the web guide has for a file on a listed disk
    # that tools/guide/ has none for. guidelock counts each as owed.
    os_manuals = {p.stem.upper() for p in mdir.glob('*.md')}
    bare_keys = {n.rstrip('/').replace('.', '_') for n in bare} | {n.rstrip('/') for n in bare}
    webonly = sorted([k for k in guide['manuals'] if k in bare_keys and k not in os_manuals] +
                     [k for k in guide['entries'] if k in bare and k not in entries])
    return (sorted(added), sorted(updated), sorted(drift), sorted(conflict),
            sorted(skipped), pending, webonly)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--web', type=Path, required=True, help='the os8088-web checkout')
    ap.add_argument('--write', action='store_true', help='apply; the default only reports')
    ap.add_argument('--take', default='', metavar='KEY,...',
                    help='carry these manuals/entries even though the web copy was edited '
                         '(after the web edit has been merged into the OS file by hand)')
    args = ap.parse_args()
    web = args.web.resolve()
    take = {k for k in args.take.split(',') if k}
    guide_path = web / 'public/guide/disk-guide.json'
    docs_path = web / 'site/docs.html'
    mem_path = web / 'public/js/memory-map.js'
    for p in (guide_path, docs_path, mem_path, web / 'tools/sync_disk_guide.py'):
        if not p.is_file():
            sys.exit(f'docsync: {p} is missing -- has the Docs section moved? '
                     'Update this script before releasing.')

    guide = json.loads(guide_path.read_text())
    old = guide['build']['commit']
    new = git('rev-parse', '--short=8', 'HEAD')
    count = re.search(r'%define BUILD_NUM (\d+)',
                      (OS_REPO / 'build/buildnum.inc').read_text()).group(1)
    try:
        git('cat-file', '-e', f'{old}^{{commit}}')
    except subprocess.CalledProcessError:
        sys.exit(f'docsync: the Docs snapshot commit {old} is not in this clone. '
                 'A shallow clone answers ancestry wrongly (docs/UPSTREAM.md Rule 0): '
                 '`git fetch --unshallow` and run again.')
    print(f'Docs snapshot {old} (build {guide["build"]["count"]}) -> {new} (build {count})')
    dirty = [l for l in git('status', '--porcelain', '--untracked-files=no').splitlines()
             if not l.split(None, 1)[-1].startswith('vm/')]   # 86Box rewrites its own configs
    if dirty:
        print('  WARNING: the OS checkout has uncommitted changes; the figures will '
              f'not be the ones commit {new} builds.')

    html = docs_path.read_text()
    mem = mem_path.read_text()
    attention = []

    # --- MEASURED 1: the disk guide inventory -------------------------------
    missing = [d['file'] for d in guide['disks'] if not (OS_REPO / 'build' / d['file']).is_file()]
    inventory_ok = not missing
    if missing:
        attention.append('Disk guide NOT synced -- these listed images are not built: '
                         + ', '.join(missing) + '. Build them (step 2) or leave the '
                         'guide on its previous snapshot and say so in the PR body.')
    else:
        sys.path.insert(0, str(web / 'tools'))
        import sync_disk_guide
        result, report = sync_disk_guide.derive(guide, OS_REPO)
        sys.path.pop(0)
        changed = [r for r in report if r['added'] or r['removed'] or r['changed']]
        print(f'\nDisk guide: {len(report)} images read, {len(changed)} with changes')
        for r in changed:
            print(f'  {r["image"]}: +{len(r["added"])} -{len(r["removed"])} ~{r["changed"]}')
        import tomllib       # what tools/guide/ is about to carry counts as described
        manuals = set(result['manuals']) | {p.stem.upper() for p in
                                            (OS_REPO / 'tools/guide/manuals').glob('*.md')}
        entries = set(result['entries']) | set(tomllib.loads(
            (OS_REPO / 'tools/guide/entries.toml').read_text(encoding='utf-8')))
        undescribed = set()
        for disk in result['disks']:
            rows = {row[0]: row for row in disk['tree']}
            for r in report:
                if r['image'] != disk['file']:
                    continue
                for path in r['added']:
                    name = path.rstrip('/').split('/')[-1] + ('/' if path.endswith('/') else '')
                    key = name.rstrip('/').replace('.', '_')
                    if len(rows[path]) > 3 or key in manuals or name in manuals or name in entries:
                        continue
                    undescribed.add(name)
        if undescribed:
            attention.append('New on a disk with no manual or entry in the guide (add one to '
                             'disk-guide.json `manuals`/`entries`, matching the house style): '
                             + ', '.join(sorted(undescribed)))
    listed = {d['file'] for d in guide['disks']}
    mkzip = (SKILL / 'mkzip.py').read_text()
    shipped = set(re.findall(r'"([\w.-]+\.(?:img|iso|VHD))"', mkzip))
    for lst in re.findall(r'"@([\w.-]+\.list)"', mkzip):    # a set: its list names the disks
        lp = OS_REPO / 'build' / lst
        if lp.is_file():
            shipped |= {Path(l.strip()).name for l in lp.read_text().splitlines() if l.strip()}
        else:
            attention.append(f'build/{lst} is not built, so its set was not checked against '
                             'the guide: build it (step 2) or check the set by hand.')
    unlisted = sorted(shipped - listed)
    if unlisted:
        attention.append('Release images the guide does not list at all (add a `disks` '
                         'entry, and a `sets` / `diskpages` entry if it is a new set): '
                         + ', '.join(unlisted))

    # --- CARRIED: the manuals and entries this repo writes -----------------
    added, updated, drift, conflict, skipped, pending, webonly = carry_text(
        json.loads(json.dumps(result if inventory_ok else guide)), web, old, apply=False,
        take=take)
    print(f'\nGuide text from tools/guide/: {len(added)} to add, {len(updated)} to update')
    for label, keys in (('add', added), ('update', updated)):
        if keys:
            print(f'  {label}: ' + ', '.join(keys))
    if conflict:
        attention.append('Guide text changed on BOTH sides since ' + old + ' (merge the web '
                         'edit into the OS file, then run again with --take KEY,...): '
                         + ', '.join(conflict))
    if drift:
        attention.append('Guide text edited on the web and not in tools/guide/ (left as the '
                         'web has it; carry the edit back into the OS file): ' + ', '.join(drift))
    if webonly:
        attention.append('Guide text only the web has (copy it into tools/guide/ -- a manual '
                         'as Markdown, an entry as a table in entries.toml -- and stamp it with '
                         'tools/guidelock.py): ' + ', '.join(webonly))
    for key, ids in pending:
        attention.append(f'Manual {key} names screenshots the web guide lacks (capture with '
                         'tools/guide/capture/run.py into public/guide/shots/): ' + ', '.join(ids))
    if skipped:
        print('  skipped, on no listed disk: ' + ', '.join(skipped))

    # --- CHECKED PROSE 1: the guide's manuals pin their source links --------
    pinned = pin_review(guide['manuals'], old, new, apply=False)
    if pinned:
        print(f'\nDisk guide manuals whose pinned sources changed since {old} '
              '(pin left on it; review the manual, then bump its links):')
        for key, hits in pinned.items():
            print(f'  {key}')
            for c in hits:
                print(f'      {c}')

    # --- MEASURED 2: the memory model ---------------------------------------
    builds = {'big': kernsize('build'), 'small': kernsize('build/smallk', '-DKERN_SMALL')}
    for name, b in builds.items():
        line = f'{name}: {{ ' + ', '.join(f'{k}: {v}' for k, v in b.items()) + ' }'
        mem, n = re.subn(rf'\b{name}: \{{[^}}]*\}}', line, mem, count=1)
        if not n:
            sys.exit(f'docsync: no `{name}: {{...}}` in memory-map.js -- update this script.')
        print(f'{chr(10) if name == "big" else ""}Memory model {name:5}: ' + line.split(': ', 1)[1])
    mem = re.sub(r'Source snapshot [0-9a-f]+\.', f'Source snapshot {new}.', mem)

    # --- captions and prose, article by article -----------------------------
    out, at = [], 0
    print(f'\nArticles whose linked sources changed since {old}:')
    quiet = True
    for aid, start, end, body in articles(html):
        out.append(html[at:start])
        at = end
        srcs = sources(body)
        gone = [p for p in srcs if not (OS_REPO / p).exists()]
        if gone:
            attention.append(f'#{aid} links to OS files that no longer exist: ' + ', '.join(gone))
        if aid == 'disk-guide' and inventory_ok:
            body = re.sub(r'read from \d+ images built from source commit [0-9a-f]+ \(build \d+\)',
                          f'read from {len(guide["disks"])} images built from source commit '
                          f'{new} (build {count})', body)
        elif aid == 'memory':
            body = body.replace(f'commit/{old}">{old}</a>', f'commit/{new}">{new}</a>')
        hits = commits_touching(old, srcs)
        checked = 'Checked against source commit' in body
        if checked and not hits:
            body = body.replace(f'commit/{old}">{old}</a>', f'commit/{new}">{new}</a>')
        if hits and aid not in ('disk-guide', 'memory'):
            quiet = False
            tag = ('CHECKED -- caption left on ' + old + '; review, then bump it'
                   if checked else 'prose')
            print(f'  #{aid} ({tag})')
            for c in hits:
                print(f'      {c}')
        out.append(body)
    out.append(html[at:])
    html = ''.join(out)
    if quiet:
        print('  (none)')

    known = {d['file'] for d in guide['disks']} | set(
        re.findall(r'"([\w.-]+\.(?:img|iso|VHD))"', (SKILL / 'mkzip.py').read_text()))
    quoted = set(re.findall(r'\b([\w-]+\.(?:img|iso))\b', html)) - set(
        re.findall(r'-o build/([\w-]+\.(?:img|iso))', html))   # one the reader makes
    makefile = (OS_REPO / 'Makefile').read_text()   # an on-demand target counts
    stale = sorted(n for n in quoted - known if n not in makefile)
    if stale:
        attention.append('Image names the Docs prose quotes that no release image or '
                         'Makefile target produces: ' + ', '.join(stale))

    if attention:
        print('\nNeeds a person:')
        for a in attention:
            print('  - ' + a)

    if not args.write:
        print('\nReport only. Run again with --write to apply the measured changes.')
        return 0
    if inventory_ok:
        sync = [sys.executable, 'tools/sync_disk_guide.py', '--source', str(OS_REPO)]
        subprocess.run(sync + ['--write'], cwd=web, check=True)
        synced = json.loads(guide_path.read_text())
        pin_review(synced['manuals'], old, new, apply=True)
        carry_text(synced, web, old, apply=True, take=take)
        guide_path.write_text(json.dumps(synced, ensure_ascii=False, separators=(',', ':')) + '\n')
        subprocess.run(sync + ['--check'], cwd=web, check=True)
    mem_path.write_text(mem)
    docs_path.write_text(html)
    print('\nWritten. Now review the articles listed above, then rebuild the site '
          '(tools/build.py) and run tools/linkcheck.py.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
