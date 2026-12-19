#!/usr/bin/env python3
"""
Stop our own pages competing for the same query — without deleting anything.

37% of all impressions sit on queries where two or more remeet.cc pages show up
at once. Google then has to pick, and tends to rank none of them well.

Two tools, both non-destructive:

1. `rel=canonical` for genuine duplicates — two pages answering the same
   question with no distinct angle. The page stays live and readable; only the
   ranking signal merges into the stronger one. Picked so the page that loses
   its own listing is always the one with near-zero impressions.

2. Retitling + cross-links for pages that *do* have distinct intent
   (commercial landing vs how-to article vs comparison). Nothing merges; each
   page is simply pointed at the query it should own.

  python3 scripts/consolidate_clusters.py show
  python3 scripts/consolidate_clusters.py apply
"""
import os, re, sys, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://remeet.cc'

# from -> (to, why).  Only near-zero-traffic true duplicates.
CANONICAL = {
    'blog/icloud-link-photo-book': (
        '/blog/icloud-photos-to-photo-book/',
        '"iCloud Link vs Shared Album for a Photo Book" and "iCloud Photos to '
        'Photo Book: Link vs Shared Album" are the same article. 6 impressions '
        'vs 56; the fuller one keeps the listing.'),
    'blog/how-much-does-ai-photo-book-cost': (
        '/blog/photo-book-cost/',
        'Both answer "what does a photo book cost". 7 impressions vs 218.'),
    'blog/memorial-photo-book-ideas': (
        '/blog/memorial-photo-book/',
        'Both are "how to make a memorial photo book". This one has no '
        'impressions at all; the other has 140.'),
}

# slug -> (new title or None, new description or None, why)
RETARGET = {
    'google-photos-photo-book': (
        'Google Photos Photo Book, Designed For You | ReMeet',
        'Send a Google Photos album link and a designer builds the book: photos '
        'picked, pages laid out, proof in 48 hours. From $29.',
        'Commercial landing on 163 impressions at position 36.5, competing with '
        'the how-to article on the informational query. Pointed at buying '
        'intent instead.'),
    'blog/google-photos-photo-book-alternatives': (
        'Google Photos Photo Book Alternatives: 6 Services Compared (2026)',
        'Six alternatives to the Google Photos print store compared on design '
        'control, price and effort, and who each one suits.',
        'Owns "alternatives", which the main article should not chase.'),
    'icloud-photo-book': (
        'iCloud Photo Book, Designed For You | ReMeet',
        'Share an iCloud link and a designer turns your iPhone photos into a '
        'printed book. Full-size originals, no uploading, proof in 48 hours.',
        '589 impressions at position 65.8 with zero clicks. Separated from the '
        'how-to article so each chases a different intent.'),
    'blog/photo-book-gift-for-grandparents': (
        'Photo Book Gift for Grandparents: What to Put In It (2026)',
        'What to include in a photo book for grandparents, how many photos to '
        'use, and how to get one made without sorting them yourself.',
        'Keeps the gift query; the /best-photo-book-for-grandparents/ landing '
        'keeps the commercial one.'),
}

# page -> list of (href, anchor text) links to add at the end of the article
CROSSLINK = {
    'google-photos-photo-book': [
        ('/blog/google-photos-to-photo-book/', 'how to turn a Google Photos album into a book'),
    ],
    'blog/google-photos-photo-book-alternatives': [
        ('/blog/google-photos-to-photo-book/', 'Google photo books: how it works now'),
    ],
    'remeet-vs-google-photos': [
        ('/blog/google-photos-to-photo-book/', 'Google photo books: how it works now'),
    ],
    'blog/google-photos-photo-books-fujifilm': [
        ('/blog/google-photos-to-photo-book/', 'how to turn a Google Photos album into a book'),
    ],
    'icloud-photo-book': [
        ('/blog/icloud-photos-to-photo-book/', 'iCloud link vs shared album, and why it matters'),
    ],
    'remeet-vs-apple-photo-books': [
        ('/blog/icloud-photos-to-photo-book/', 'iCloud link vs shared album, and why it matters'),
    ],
    'best-photo-book-for-grandparents': [
        ('/blog/photo-book-gift-for-grandparents/', 'what to put in a photo book for grandparents'),
    ],
    'memorial-photo-book': [
        ('/blog/memorial-photo-book/', 'how to make a memorial photo book'),
    ],
}

MARK_BEGIN = '<!-- remeet:crosslink -->'
MARK_END = '<!-- /remeet:crosslink -->'


def path_for(slug):
    p = os.path.join(ROOT, slug, 'index.html')
    if not os.path.exists(p):
        raise SystemExit(f'no such page: {slug}')
    return p


def set_canonical(slug, target):
    p = path_for(slug)
    s = open(p, encoding='utf-8').read()
    want = f'{BASE}{target}'
    new = re.sub(r'(<link rel="canonical" href=")[^"]*(")',
                 lambda m: m.group(1) + want + m.group(2), s, count=1)
    if new == s and 'rel="canonical"' not in s:
        new = s.replace('</head>', f'<link rel="canonical" href="{want}" />\n</head>', 1)
    changed = new != s
    if changed:
        open(p, 'w', encoding='utf-8').write(new)
    return changed


def retarget(slug, title, desc):
    p = path_for(slug)
    s = open(p, encoding='utf-8').read()
    before = s
    if title:
        e = html.escape(title, quote=True)
        s = re.sub(r'<title>.*?</title>', lambda m: f'<title>{e}</title>', s, count=1, flags=re.S)
        for pat in (r'(<meta property="og:title" content=")[^"]*(")',
                    r'(<meta name="twitter:title" content=")[^"]*(")'):
            s = re.sub(pat, lambda m: m.group(1) + e + m.group(2), s)
        s = re.sub(r'("headline"\s*:\s*")(?:[^"\\]|\\.)*(")',
                   lambda m: m.group(1) + e + m.group(2), s, count=1)
    if desc:
        e = html.escape(desc, quote=True)
        for pat in (r'(<meta name="description" content=")[^"]*(")',
                    r'(<meta property="og:description" content=")[^"]*(")',
                    r'(<meta name="twitter:description" content=")[^"]*(")'):
            s = re.sub(pat, lambda m: m.group(1) + e + m.group(2), s)
    if s != before:
        open(p, 'w', encoding='utf-8').write(s)
    return s != before


def crosslink(slug, links):
    p = path_for(slug)
    s = open(p, encoding='utf-8').read()
    s = re.sub(re.escape(MARK_BEGIN) + r'.*?' + re.escape(MARK_END), '', s, flags=re.S)
    items = ''.join(f'<li><a href="{h}">{html.escape(a)}</a></li>' for h, a in links)
    # <ul> may not live inside <p>
    block = (f'\n    {MARK_BEGIN}\n'
             f'    <div class="crosslink-note"><p>Also worth reading:</p>\n'
             f'    <ul class="crosslink-list">{items}</ul></div>\n    {MARK_END}\n')
    # Articles end with a CTA box inside <article>; landing pages have neither
    # and end with the footer. Try each in turn.
    pos = None
    for pat in (r'\n\s*<div class="cta-box"', r'\n\s*</article>', r'\n\s*<footer'):
        m = re.search(pat, s)
        if m:
            pos = m.start()
            break
    if pos is None:
        return False
    s = s[:pos] + block + s[pos:]
    open(p, 'w', encoding='utf-8').write(s)
    return True


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'show'
    if cmd != 'apply':
        print('CANONICAL (page stays live, ranking signal merges):')
        for a, (b, why) in CANONICAL.items():
            print(f'  /{a}/  ->  {b}\n      {why}')
        print('\nRETARGET (distinct intent, nothing merges):')
        for a, (t, d, why) in RETARGET.items():
            print(f'  /{a}/\n      {t}\n      {why}')
        print('\nCROSS-LINKS:', sum(len(v) for v in CROSSLINK.values()),
              'links across', len(CROSSLINK), 'pages')
        return
    for a, (b, _) in CANONICAL.items():
        print('canonical', 'ok ' if set_canonical(a, b) else 'same', f'/{a}/ -> {b}')
    for a, (t, d, _) in RETARGET.items():
        print('retarget ', 'ok ' if retarget(a, t, d) else 'same', f'/{a}/')
    for a, links in CROSSLINK.items():
        print('crosslink', 'ok ' if crosslink(a, links) else 'FAIL', f'/{a}/')


if __name__ == '__main__':
    main()
