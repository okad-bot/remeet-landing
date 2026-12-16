#!/usr/bin/env python3
"""
Title / description / freshness-date rewrites for the near-top pages.

Every target below was picked from Search Console (28 days ending 2026-12-13)
by impressions and by the queries the page actually shows for — not from the
average-position column, which mixes queries together.

Idempotent: re-running writes the same values.
  python3 scripts/seo_meta.py apply
  python3 scripts/seo_meta.py show
"""
import re, os, sys, html, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = '2026-12-16'
VISIBLE_DATE = 'Updated December 2026'

# slug -> (title, description, why)
CHANGES = {
    'google-photos-to-photo-book': (
        'Google Photo Books: How to Turn a Google Photos Album Into a Book (2026)',
        "Google's photo book store moved to Fujifilm in 2026. Here's how to turn a "
        'Google Photos album into a printed book: share a link, draft in 48 hours.',
        'Head query "google photo books" — 349 impressions at position 10.4, 0 clicks. '
        'The exact phrase was missing from the title.'),
    'google-photos-photo-books-fujifilm': (
        'What Happened to Google Photo Books? Fujifilm Took Over (2026)',
        'Google handed its photo book store to Fujifilm in August 2026. What changed, '
        'what you can still order from a Google Photos album, and the alternatives.',
        'Ranks 6.0 for "what happened to google photo books". Retargeted to its own '
        'query so it stops competing with the main page for "google photo books".'),
    'photo-book-size-guide': (
        None,  # title already matches the query cluster
        '8x8 is a square book you can hold in one hand, 10x10 is coffee-table size, '
        '11x14 is a portrait album. Real dimensions, page counts and what fits what.',
        'Queries are dimension questions ("8x8 photo book actual size", "how big is a '
        '10x10 book"). The description now answers them in the snippet.'),
    'best-photo-book-paper-types': (
        None,
        'Matte hides fingerprints, glossy makes colours pop, lustre sits between the '
        'two. Which paper type and finish suits your photos, plus paper weight.',
        'Best visible query is "what paper types and finishes are available for photo '
        'books" at position 7.9. ReMeet paper specs deliberately not claimed.'),
    'shutterfly-alternatives': (
        'Shutterfly Alternatives: 7 Competitors Compared (2026)',
        'Seven Shutterfly competitors compared on design, price and effort: Mixbook, '
        'Artifact Uprising, Chatbooks, Snapfish and more, and who each one is best for.',
        'Ranks for "shutterfly competitors" (37.7) and "better than shutterfly" (10.7); '
        '"competitors" was missing from the title entirely.'),
    'photo-book-styles': (
        'Photo Book Styles: 7 Types and How to Choose One (2026)',
        'Minimalist, magazine, scrapbook, classic, modern, editorial, documentary: what '
        'each photo book style looks like and which one fits your photos.',
        'Also ranks for "photo book themes" and "types of photo books" — "types" now '
        'in the title.'),
    # best-ai-photo-book-makers-2026 is intentionally absent: it is the only page
    # earning clicks (10 of the site's 24). Only its freshness date is touched.
}

DATE_ONLY = ['best-ai-photo-book-makers-2026']


def esc(s):
    return html.escape(s, quote=True)


def patch(slug, title, desc):
    p = os.path.join(ROOT, 'blog', slug, 'index.html')
    src = open(p, encoding='utf-8').read()
    before = src

    if title:
        src = re.sub(r'<title>.*?</title>', lambda m: f'<title>{esc(title)}</title>', src, count=1, flags=re.S)
        src = re.sub(r'(<meta property="og:title" content=")[^"]*(")',
                     lambda m: m.group(1) + esc(title) + m.group(2), src)
        src = re.sub(r'(<meta name="twitter:title" content=")[^"]*(")',
                     lambda m: m.group(1) + esc(title) + m.group(2), src)
        src = re.sub(r'("headline"\s*:\s*")(?:[^"\\]|\\.)*(")',
                     lambda m: m.group(1) + esc(title) + m.group(2), src, count=1)
    if desc:
        for pat in (r'(<meta name="description" content=")[^"]*(")',
                    r'(<meta property="og:description" content=")[^"]*(")',
                    r'(<meta name="twitter:description" content=")[^"]*(")'):
            src = re.sub(pat, lambda m: m.group(1) + esc(desc) + m.group(2), src)

    # freshness: visible date + schema dateModified
    src = re.sub(r'(<div class="article-meta">)[^<&]*(?=&middot;|<)',
                 lambda m: m.group(1) + VISIBLE_DATE + ' ', src, count=1)
    if '"dateModified"' in src:
        src = re.sub(r'("dateModified"\s*:\s*")[^"]*(")',
                     lambda m: m.group(1) + TODAY + m.group(2), src)
    else:
        src = re.sub(r'("datePublished"\s*:\s*"[^"]*")',
                     lambda m: m.group(1) + f',"dateModified":"{TODAY}"', src, count=1)

    if src != before:
        open(p, 'w', encoding='utf-8').write(src)
    return src != before


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'show'
    if cmd == 'apply':
        for slug, (t, d, why) in CHANGES.items():
            ch = patch(slug, t, d)
            print(f'{"changed" if ch else "same   "}  {slug}')
            print(f'           why: {why}')
        for slug in DATE_ONLY:
            print(f'{"changed" if patch(slug, None, None) else "same   "}  {slug} (date only)')
    else:
        for slug, (t, d, why) in CHANGES.items():
            print(f'--- {slug}')
            print(f'  title: {t or "(unchanged)"}')
            print(f'  desc : {d}  [{len(d)} chars]')
            print(f'  why  : {why}')


if __name__ == '__main__':
    main()
