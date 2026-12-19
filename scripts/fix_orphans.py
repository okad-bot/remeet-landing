#!/usr/bin/env python3
"""
Give every blog article a link from /blog/.

39 articles had none. An article that only exists in the sitemap has one
discovery path, and on a three-month-old domain with a thin crawl budget that
path is not reliable: 13 of 18 silent articles sampled came back from the URL
Inspection API as "URL is unknown to Google, crawl = never".

Idempotent: an article already linked from /blog/ is skipped, so re-running
adds nothing.

  python3 scripts/fix_orphans.py check
  python3 scripts/fix_orphans.py apply
"""
import os, re, sys, glob, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX = os.path.join(ROOT, 'blog', 'index.html')

# slug -> (section id, cover class, icon)
PLACEMENT = {
    # Gifts
    'anniversary-photo-book-gift':          ('gifts', 'gifts', '💍'),
    'christmas-grandparent-photo-book':     ('gifts', 'gifts', '👵'),
    'grandma-brag-book':                    ('gifts', 'gifts', '👜'),
    'holiday-photo-book-ideas':             ('gifts', 'gifts', '🎄'),
    'last-minute-printable-christmas-gift': ('gifts', 'gifts', '🎅'),
    'milestone-birthday-photo-book':        ('gifts', 'gifts', '🎂'),
    'photo-gift-under-30':                  ('gifts', 'gifts', '💝'),
    'retirement-photo-book':                ('gifts', 'gifts', '🏅'),
    'stocking-stuffer-photo-gift':          ('gifts', 'gifts', '🧦'),
    'honeymoon-photo-book':                 ('gifts', 'gifts', '🌴'),
    # Baby & Kids
    'first-birthday-photo-book':            ('baby-kids', 'baby', '🎂'),
    'new-parent-photo-book':                ('baby-kids', 'baby', '🤱'),
    'daycare-memory-book':                  ('baby-kids', 'baby', '🧸'),
    # Family Life
    'memorial-photo-book-ideas':            ('family', 'family', '🕯️'),
    'your-year-in-photos-book':             ('family', 'family', '📅'),
    'school-year-photo-book-teachers':      ('family', 'family', '🍎'),
    # Photo Books & Comparisons
    'best-photo-book-apps-iphone-2026':     ('photo-books', 'compare', '📱'),
    'how-many-photos-for-photo-book':       ('photo-books', 'photo', '🔢'),
    'how-much-does-ai-photo-book-cost':     ('photo-books', 'photo', '💰'),
    'icloud-link-photo-book':               ('photo-books', 'photo', '☁️'),
    'icloud-photos-to-photo-book':          ('photo-books', 'photo', '🍏'),
    'photo-book-refund-revisions':          ('photo-books', 'photo', '🔄'),
    'photo-book-series':                    ('photo-books', 'photo', '📚'),
    'photo-book-shipping-canada-europe':    ('photo-books', 'photo', '📦'),
    'photo-book-vs-digital-album':          ('photo-books', 'compare', '⚖️'),
    'photo-book-with-handwritten-notes':    ('photo-books', 'photo', '✍️'),
    'minimalist-travel-photo-book':         ('photo-books', 'photo', '🏖️'),
    'how-ai-selects-your-best-photos':      ('photo-books', 'photo', '🤖'),
    'what-we-handle':                       ('photo-books', 'photo', '📋'),
    '5-ways-to-make-a-mini-photo-book':     ('photo-books', 'photo', '📘'),
    'diy-photo-book-tonight':               ('photo-books', 'photo', '🔨'),
    'how-to-make-a-mini-zine-from-one-sheet': ('photo-books', 'photo', '📄'),
    # Photo Tips & Organization
    'how-to-choose-photos-for-book':        ('tips', 'tips', '🔍'),
    # Teams, Schools & Nonprofits (new section — these six form a real cluster
    # and had nowhere sensible to live)
    'church-event-photo-book':              ('organizations', 'family', '⛪'),
    'corporate-event-photo-book':           ('organizations', 'family', '💼'),
    'fundraiser-photo-book':                ('organizations', 'family', '🤝'),
    'nonprofit-event-photo-book':           ('organizations', 'family', '🎗️'),
    'nonprofit-season-photo-book':          ('organizations', 'family', '📆'),
    'sports-season-photo-book':             ('organizations', 'family', '🏆'),
}

NEW_SECTION = ('organizations', 'Teams, Schools &amp; Nonprofits')


def meta(slug):
    p = os.path.join(ROOT, 'blog', slug, 'index.html')
    src = open(p, encoding='utf-8').read()
    t = re.search(r'<title>([^<]*)', src)
    d = re.search(r'<meta name="description" content="([^"]*)', src)
    dt = re.search(r'<div class="article-meta">([^<&]*)', src)
    title = html.unescape(t.group(1) if t else slug).replace(' | ReMeet', '').strip()
    desc = html.unescape(d.group(1) if d else '').strip()
    date = (dt.group(1) if dt else '').replace('Updated', '').strip(' ·')
    if not date:
        date = 'December 2026'
    # the existing cards truncate the blurb at ~100 chars, no ellipsis
    return title, desc[:100], date


def card(slug, cover, icon):
    title, desc, date = meta(slug)
    return (f'      <a class="blog-card" href="/blog/{slug}/">\n'
            f'        <div class="cover cover-{cover}">\n'
            f'          <span class="cover-icon">{icon}</span>\n'
            f'        </div>\n'
            f'        <div class="card-body">\n'
            f'          <h3>{html.escape(title)}</h3>\n'
            f'          <p>{html.escape(desc)}</p>\n'
            f'          <div class="date">{html.escape(date)}</div>\n'
            f'        </div>\n'
            f'      </a>\n')


def orphans():
    idx = open(INDEX, encoding='utf-8').read()
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html'))):
        s = os.path.basename(os.path.dirname(p))
        if f'/blog/{s}/' not in idx:
            out.append(s)
    return out


def apply():
    idx = open(INDEX, encoding='utf-8').read()
    todo = [s for s in orphans()]
    unplaced = [s for s in todo if s not in PLACEMENT]
    if unplaced:
        print('NOT PLACED (add to PLACEMENT):', unplaced)

    # create the new section once, before the Photo Tips section
    sid, stitle = NEW_SECTION
    if any(PLACEMENT.get(s, ('',))[0] == sid for s in todo) and f'id="{sid}"' not in idx:
        m = re.search(r'(\n    <h2 class="blog-section-title" id="tips">)', idx)
        assert m, 'cannot find the tips section to insert before'
        block = (f'\n    <h2 class="blog-section-title" id="{sid}">{stitle}</h2>\n'
                 f'    <div class="blog-grid">\n\n    </div>\n')
        idx = idx[:m.start(1)] + block + idx[m.start(1):]

        # and a link in the section nav, or the new section is unreachable
        nav = '      <a href="#tips" class="blog-nav-link">\U0001F4F1 Photo Tips</a>'
        if nav in idx and 'href="#organizations"' not in idx:
            idx = idx.replace(
                nav, '      <a href="#organizations" class="blog-nav-link">'
                     '\U0001F91D Teams &amp; Nonprofits</a>\n' + nav, 1)

    added = 0
    for slug in todo:
        if slug not in PLACEMENT:
            continue
        sec, cover, icon = PLACEMENT[slug]
        # insert at the end of that section's grid
        m = re.search(r'<h2 class="blog-section-title" id="' + re.escape(sec)
                      + r'">.*?<div class="blog-grid">(.*?)\n    </div>', idx, re.S)
        if not m:
            print('section not found:', sec, 'for', slug)
            continue
        end = m.end(1)
        idx = idx[:end] + '\n' + card(slug, cover, icon) + idx[end:]
        added += 1

    open(INDEX, 'w', encoding='utf-8').write(idx)
    return added


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'apply':
        n = apply()
        print(f'added {n} cards')
        left = orphans()
        print(f'orphans left: {len(left)}', left or '')
    else:
        o = orphans()
        print(f'orphans: {len(o)}')
        for s in o:
            print('  ', s, '->', PLACEMENT.get(s, 'UNPLACED'))
