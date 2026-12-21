#!/usr/bin/env python3
"""Keep remeet.cc sitemaps honest.

Two jobs:

1. `touch` — set <lastmod> to a date for the URLs matching given page paths
   (e.g. blog/foo/index.html -> https://remeet.cc/blog/foo/).
2. `reindex` — rewrite sitemap.xml so each child's <lastmod> equals the newest
   <lastmod> found *inside* that child file.

Job 2 is the important one: Google reads sitemap.xml first. If the index claims
a child is older than it really is, Google concludes nothing changed there and
skips re-downloading it. That is how a freshly updated sitemap-blog.xml can sit
unread for days.

Usage:
  python3 scripts/sync_sitemaps.py reindex
  python3 scripts/sync_sitemaps.py touch 2026-12-19 blog/foo/index.html ...
  python3 scripts/sync_sitemaps.py touch 2026-12-19 --git-changed
  python3 scripts/sync_sitemaps.py check
"""
import re
import subprocess
import sys
from datetime import date, timezone, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://remeet.cc'
INDEX = ROOT / 'sitemap.xml'
LASTMOD_RE = re.compile(r'<lastmod>(\d{4}-\d{2}-\d{2})')


def children():
    """Child sitemap files listed in the index, in order."""
    text = INDEX.read_text()
    out = []
    for loc in re.findall(r'<loc>([^<]+)</loc>', text):
        name = loc.rsplit('/', 1)[-1]
        out.append((loc, ROOT / name))
    return out


def newest_inside(path):
    if not path.exists():
        return None
    dates = LASTMOD_RE.findall(path.read_text())
    return max(dates) if dates else None


def url_for(page_path):
    """blog/foo/index.html -> https://remeet.cc/blog/foo/ ; index.html -> /"""
    p = str(page_path).strip()
    p = p[:-len('index.html')] if p.endswith('index.html') else p
    p = p.strip('/')
    return f'{SITE}/{p}/' if p else f'{SITE}/'


def touch(day, pages):
    """Set <lastmod> = day for every sitemap entry matching these pages."""
    wanted = {url_for(p) for p in pages}
    hit, miss = set(), set(wanted)
    for _, path in children():
        if not path.exists():
            continue
        text = original = path.read_text()
        for url in wanted:
            pattern = re.compile(
                rf'(<loc>{re.escape(url)}</loc>\s*<lastmod>)(\d{{4}}-\d{{2}}-\d{{2}})')
            text, n = pattern.subn(rf'\g<1>{day}', text)
            if n:
                hit.add(url)
                miss.discard(url)
        if text != original:
            path.write_text(text)
            print(f'  touched {path.name}')
    for url in sorted(hit):
        print(f'  ok    {url} -> {day}')
    for url in sorted(miss):
        print(f'  MISS  {url} (not in any sitemap)')
    return not miss


def reindex():
    """Make the index agree with its children."""
    text = original = INDEX.read_text()
    for loc, path in children():
        newest = newest_inside(path)
        if newest is None:
            print(f'  skip  {path.name} (missing or has no lastmod)')
            continue
        pattern = re.compile(
            rf'(<loc>{re.escape(loc)}</loc>\s*</?\w*>?\s*<lastmod>)(\d{{4}}-\d{{2}}-\d{{2}})')
        m = pattern.search(text)
        if not m:
            pattern = re.compile(
                rf'(<loc>{re.escape(loc)}</loc>.*?<lastmod>)(\d{{4}}-\d{{2}}-\d{{2}})',
                re.S)
            m = pattern.search(text)
        if not m:
            print(f'  MISS  {path.name} (no <lastmod> next to its <loc>)')
            continue
        was = m.group(2)
        if was == newest:
            print(f'  same  {path.name}  {newest}')
            continue
        text = text[:m.start(2)] + newest + text[m.end(2):]
        print(f'  fixed {path.name}  {was} -> {newest}')
    if text != original:
        INDEX.write_text(text)
        print('sitemap.xml updated')
    else:
        print('sitemap.xml already in sync')
    return True


def noindex_pages():
    """Pages that carry a robots noindex, as site URLs."""
    out = set()
    for f in ROOT.rglob('index.html'):
        if 'noindex' in f.read_text(errors='ignore'):
            out.add(url_for(str(f.relative_to(ROOT))))
    return out


def audit_noindex():
    """A noindex URL must not be in a sitemap.

    A sitemap says "crawl this, it matters"; noindex says "do not keep it".
    Submitting both spends crawl budget on pages we have decided not to rank,
    and on a domain Google crawls sparingly that budget is the scarce thing.
    """
    listed = set()
    for _, path in children():
        if path.exists():
            listed |= set(re.findall(r'<loc>([^<]+)</loc>', path.read_text()))
    bad = sorted(listed & noindex_pages())
    if bad:
        print(f'  [PROBLEM] {len(bad)} noindex URL(s) listed in a sitemap:')
        for u in bad:
            print(f'            {u}')
    else:
        print('  [OK] no noindex URL is listed in a sitemap')
    return not bad


def check():
    ok = audit_noindex()
    for loc, path in children():
        newest = newest_inside(path)
        m = re.search(
            rf'<loc>{re.escape(loc)}</loc>.*?<lastmod>(\d{{4}}-\d{{2}}-\d{{2}})',
            INDEX.read_text(), re.S)
        claimed = m.group(1) if m else None
        state = 'OK' if claimed == newest else 'STALE'
        if state == 'STALE':
            ok = False
        print(f'  [{state}] {path.name}: index says {claimed}, newest inside is {newest}')
    return ok


def git_changed():
    """HTML pages changed vs origin/main, as page paths."""
    out = subprocess.run(
        ['git', 'diff', '--name-only', 'origin/main...HEAD'],
        cwd=ROOT, capture_output=True, text=True).stdout
    out += subprocess.run(
        ['git', 'diff', '--name-only', 'HEAD'],
        cwd=ROOT, capture_output=True, text=True).stdout
    pages = {p for p in out.split() if p.endswith('.html')}
    return sorted(pages)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'reindex':
        sys.exit(0 if reindex() else 1)
    if cmd == 'check':
        sys.exit(0 if check() else 1)
    if cmd == 'touch':
        day = sys.argv[2] if len(sys.argv) > 2 else date.today().isoformat()
        rest = sys.argv[3:]
        pages = git_changed() if '--git-changed' in rest else rest
        if not pages:
            print('nothing to touch')
            sys.exit(0)
        print(f'{len(pages)} page(s)')
        ok = touch(day, pages)
        reindex()
        sys.exit(0 if ok else 1)
    print(__doc__)
    sys.exit(2)
