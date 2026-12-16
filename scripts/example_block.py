#!/usr/bin/env python3
"""
"Example of such a book" block — the bridge from a blog article to the book.

Inserts a real ReMeet spread + one-line caption + CTA into an article, as static
HTML (no client-side rendering: no CLS, works without JS, Google sees it).

Idempotent: every block is wrapped in HTML comment markers, so re-running
replaces the existing block instead of stacking a second one.

Usage
  python3 scripts/example_block.py list
  python3 scripts/example_block.py apply <slug> <topic> [--where mid,end] [--quiet]
  python3 scripts/example_block.py remove <slug>
  python3 scripts/example_block.py plan          # apply the agreed rollout set
  python3 scripts/example_block.py check         # report which articles carry a block
"""
import re, sys, os, html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Every image below is already published on remeet.cc, already 1200px wide and
# already under 200 KB. Captions describe what is actually on the spread —
# no page counts or photo counts that nobody has verified.
# `type` must be a key app.js TYPES knows (app.js:93), so /#start?type=... really
# pre-selects the occasion in the order form.
TOPICS = {
    'family-archive': dict(
        img='/assets/spread-family-archive.webp', w=1200, h=800, type='family-yearbook',
        alt='A spread from a family archive photo book: scanned black-and-white photos '
            'from the 1980s and 2000s with handwritten notes beside them',
        cap='A family archive book — old prints and scans, sorted and laid out as one story.'),
    'baby': dict(
        img='/assets/spread-eva-slow.webp', w=1200, h=600, type='baby',
        alt='A spread from a baby photo book: a chapter opener titled Slow September '
            'with phone photos of a mother holding her newborn',
        cap='A baby book — one chapter per month, built from ordinary phone photos.'),
    'love': dict(
        img='/assets/spread-love-story.webp', w=1200, h=800, type='love',
        alt='A spread from a love story photo book: a couple in a city street, '
            'with handwritten captions across the page',
        cap='A love story book — how it started, in one spread.'),
    'pregnancy': dict(
        img='/assets/spread-pregnancy.webp', w=1200, h=800, type='pregnancy',
        alt='A spread from a pregnancy photo book: black-and-white bump photos and '
            'an ultrasound scan, captioned by week',
        cap='A pregnancy book — nine months, from the first weeks to the last.'),
    'baby-shower': dict(
        img='/assets/spread-baby-shower.webp', w=1200, h=800, type='baby',
        alt='A spread from a baby shower photo book, with photos of the party '
            'and handwritten notes',
        cap='A baby shower book — the whole day, kept in one place.'),
    'styles': dict(
        img='/assets/spread-style-editorial.webp', w=1200, h=600, type='year',
        alt='A spread in the editorial photo book style: wide margins, one large photo '
            'and two smaller ones, with the real time printed under each photo',
        cap='The editorial style — calm margins, and the real time under every photo.'),
    'day-out': dict(
        img='/assets/example-garden-spread.jpg', w=1200, h=800, type='family-yearbook',
        alt='A spread from a photo book about one day: a garden in Porto, lunch on '
            'the table, and handwritten notes beside the photos',
        cap='One ordinary day, given a whole spread.'),
}

# Which article gets which spread. Chosen from Search Console (28 days to 2026-12-13),
# by impressions — not from the position column alone.
PLAN = [
    ('google-photos-to-photo-book',      'baby'),            # 1879 impressions — the biggest page on the site
    ('photo-book-size-guide',            'family-archive'),  # 513
    ('best-photo-book-paper-types',      'day-out'),         # 392
    ('shutterfly-alternatives',          'family-archive'),  # 358
    ('best-ai-photo-book-makers-2026',   'baby'),            # 308
    ('google-photos-photo-books-fujifilm','baby'),           # 281
    ('how-long-to-make-photo-book',      'family-archive'),  # 210
    ('photo-book-styles',                'styles'),          # 151
    ('photo-book-comparison-guide-2026', 'love'),            # 138
    ('photo-book-layout-tips',           'styles'),          # 74
]

# Shown in the /examples/ gallery only — not used as in-article blocks.
GALLERY_EXTRA = {
    'journal': dict(
        img='/assets/spread-style-journal.webp', w=1200, h=600, type='year',
        alt='A spread in the journal photo book style: dated entries and small photos '
            'laid out like a diary page',
        cap='The journal style — dated entries, like a diary you can hold.'),
    'playful': dict(
        img='/assets/spread-style-playful.webp', w=1200, h=600, type='baby',
        alt='A spread in the playful photo book style: bright colours, stickers and '
            'hand-drawn marks around the photos',
        cap='The playful style — colour, stickers and hand-drawn marks.'),
    'park': dict(
        img='/assets/example-park-spread.jpg', w=1200, h=800, type='family-yearbook',
        alt='A spread from a photo book about an afternoon in the park, with '
            'handwritten notes beside the photos',
        cap='An afternoon in the park, kept as a spread.'),
}

GALLERY_ORDER = ['family-archive', 'baby', 'love', 'pregnancy', 'styles',
                 'journal', 'playful', 'day-out', 'park', 'baby-shower']

GAL_BEGIN = '<!-- remeet:examples-gallery -->'
GAL_END = '<!-- /remeet:examples-gallery -->'


def build_gallery():
    all_t = dict(TOPICS, **GALLERY_EXTRA)
    cards = []
    for k in GALLERY_ORDER:
        t = all_t[k]
        cards.append(
            f'      <figure class="spread-card">\n'
            f'        <img src="{t["img"]}" width="{t["w"]}" height="{t["h"]}" loading="lazy" '
            f'decoding="async" alt="{html.escape(t["alt"], quote=True)}">\n'
            f'        <figcaption>{t["cap"]} '
            f'<a href="/#start?type={t["type"]}" data-ex-topic="{k}" data-ex-slot="examples">'
            f'Make one like this &rarr;</a></figcaption>\n'
            f'      </figure>')
    return (GAL_BEGIN + '\n'
            '    <h2 class="spreads-title">Spreads from real books</h2>\n'
            '    <p class="spreads-note">Every spread below is from a book that was '
            'actually made and printed. No templates and no stock photos &mdash; '
            'this is what the pages look like.</p>\n'
            '    <div class="spreads-grid">\n' + '\n'.join(cards) + '\n'
            '    </div>\n'
            '    ' + GAL_END)


def write_gallery():
    p = os.path.join(ROOT, 'examples', 'index.html')
    src = open(p, encoding='utf-8').read()
    gal = build_gallery()
    if GAL_BEGIN in src:
        src = re.sub(re.escape(GAL_BEGIN) + r'.*?' + re.escape(GAL_END), lambda m: gal, src, flags=re.S)
    else:
        m = re.search(r'(\n\s*</div>\s*\n\s*<footer)', src)
        if not m:
            raise SystemExit('examples: no insertion point')
        src = src[:m.start(1)] + '\n\n    ' + gal + src[m.start(1):]
    if 'spreads-grid{' not in src:
        css = (
            '    .spreads-title{font-family:"Instrument Serif",Georgia,serif;font-size:1.6rem;'
            'margin:56px 0 8px;text-align:center}\n'
            '    .spreads-note{max-width:620px;margin:0 auto 28px;text-align:center;'
            'color:#5f665f;font-size:1rem;line-height:1.6}\n'
            '    .spreads-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));'
            'gap:28px;max-width:1100px;margin:0 auto}\n'
            '    .spread-card{margin:0;background:var(--cream);border:1px solid rgba(215,200,182,.5);'
            'border-radius:12px;overflow:hidden}\n'
            '    .spread-card img{width:100%;height:auto;display:block;background:#fff}\n'
            '    .spread-card figcaption{padding:16px 20px 20px;font-size:.95rem;line-height:1.5;'
            'color:#5f665f}\n'
            '    .spread-card figcaption a{display:inline-block;margin-top:6px;color:var(--olive,#334639);'
            'font-weight:600;text-decoration:none;border-bottom:1px solid rgba(51,70,57,.3)}\n'
            '    .spread-card figcaption a:hover{border-bottom-color:currentColor}\n')
        src = src.replace('  </style>', css + '  </style>', 1)
    if '__exBlock' not in src:
        src = src.replace('</body>', TRACKER + '\n</body>', 1)
    open(p, 'w', encoding='utf-8').write(src)
    return p

# 83 articles already carry a real spread (<figure class="spread-example">) with the
# caption "A real ReMeet spread. See more examples." — the picture half of the brief
# was already built. What was missing is the CTA and the tracking, so rather than
# inserting a second spread next to the existing one, the existing figure is upgraded
# in place. Image -> (topic for GA4, type= for the order form).
SPREAD_MAP = {
    '/assets/spread-style-editorial.webp': ('styles', 'year'),
    '/assets/spread-style-journal.webp': ('journal', 'year'),
    '/assets/spread-family-archive.webp': ('family-archive', 'family-yearbook'),
    '/assets/books/eva_baby_book_3.jpg': ('baby', 'baby'),
    '/assets/book/sep_days.webp': ('calendar-year', 'year'),
    '/assets/book/oct_story_time.webp': ('grandparents', 'grandparents'),
    '/assets/books/bestie_magazine_3.jpg': ('friends', 'gift'),
    '/assets/example-garden-spread.jpg': ('day-out', 'family-yearbook'),
    '/assets/books/love_book_3.jpg': ('love', 'love'),
    '/assets/books/birthday_book_3.jpg': ('birthday', 'birthday'),
    '/assets/books/travel_book_3.jpg': ('travel', 'travel'),
}

CAP_RE = re.compile(
    r'(<figure class="spread-example">\s*<img src="([^"]+)"[^>]*>\s*<figcaption>)'
    r'(.*?)(</figcaption>)', re.S)


def upgrade_spreads():
    """Add the CTA + tracking to every spread figure the articles already have."""
    import glob
    touched, unmapped = 0, set()
    for f in sorted(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html'))):
        src = open(f, encoding='utf-8').read()
        if 'class="spread-example"' not in src:
            continue
        changed = False

        def sub(m):
            nonlocal changed, unmapped
            img = m.group(2)
            if img not in SPREAD_MAP:
                unmapped.add(img)
                return m.group(0)
            topic, typ = SPREAD_MAP[img]
            cta = (f'<a class="spread-example__cta" href="/#start?type={typ}" '
                   f'data-ex-topic="{topic}" data-ex-slot="inline">Make a book like this &rarr;</a>')
            inner = m.group(3)
            inner = re.sub(r'\s*<a class="spread-example__cta".*?</a>', '', inner, flags=re.S)
            if cta in inner:
                return m.group(0)
            changed = True
            # CTA first, then the quieter "See more examples" link that is already there.
            inner = re.sub(r'(A real ReMeet spread\.)', r'\1 ' + cta.replace('\\', '\\\\'), inner, count=1)
            return m.group(1) + inner + m.group(4)

        new = CAP_RE.sub(sub, src)
        if changed:
            if '__exBlock' not in new:
                new = new.replace('</body>', TRACKER + '\n</body>', 1)
            open(f, 'w', encoding='utf-8').write(new)
            touched += 1
    return touched, unmapped

BEGIN = '<!-- remeet:example-block:{slug} -->'
END = '<!-- /remeet:example-block -->'

TRACKER = """<script>
if(!window.__exBlock){window.__exBlock=1;document.addEventListener('click',function(e){
var a=e.target.closest&&e.target.closest('.ex-block a[data-ex-topic]');if(!a)return;
if(typeof gtag==='function'){gtag('event','example_block_click',{topic:a.getAttribute('data-ex-topic'),
page:location.pathname,slot:a.getAttribute('data-ex-slot')||''});}},true);}
</script>"""


def render(topic, slot, quiet=False):
    t = TOPICS[topic]
    cls = 'ex-block ex-block--quiet' if quiet else 'ex-block'
    cta = 'See an example memory book' if quiet else 'Make a book like this &rarr;'
    return (
        f'{BEGIN.format(slug=topic)}\n'
        f'    <aside class="{cls}">\n'
        f'      <a class="ex-block__fig" href="/#start?type={t["type"]}" '
        f'data-ex-topic="{topic}" data-ex-slot="{slot}" tabindex="-1">'
        f'<img src="{t["img"]}" width="{t["w"]}" height="{t["h"]}" loading="lazy" '
        f'decoding="async" alt="{html.escape(t["alt"], quote=True)}"></a>\n'
        f'      <div class="ex-block__body">\n'
        f'        <p class="ex-block__cap">{t["cap"]}</p>\n'
        f'        <a class="ex-block__cta" href="/#start?type={t["type"]}" '
        f'data-ex-topic="{topic}" data-ex-slot="{slot}">{cta}</a>'
        f'<a class="ex-block__more" href="/examples/" data-ex-topic="{topic}" '
        f'data-ex-slot="{slot}-more">See more examples</a>\n'
        f'      </div>\n'
        f'    </aside>\n'
        f'    {END}'
    )


def path_for(slug):
    for p in (os.path.join(ROOT, 'blog', slug, 'index.html'),
              os.path.join(ROOT, slug, 'index.html')):
        if os.path.exists(p):
            return p
    raise SystemExit(f'no such article: {slug}')


def strip_blocks(src):
    src = re.sub(r'\n?\s*<!-- remeet:example-block:[\w-]+ -->.*?<!-- /remeet:example-block -->',
                 '', src, flags=re.S)
    src = re.sub(r'\n?\s*<script>\s*\nif\(!window\.__exBlock\).*?</script>', '', src, flags=re.S)
    return src


def container(src, slug):
    """Return (start, end) of the region a block may be inserted into.

    The blog uses four article templates. In `article.article` the body lives
    inside the <article>; in `page-hero`/`section`/`blog-article` the <article>
    holds only the h1 and the short answer, and the body follows it in a
    sibling container. Either way the block must land inside a width-constrained
    container, never between them, or it renders full-bleed.
    """
    m = re.search(r'<article class="article">(.*?)</article>', src, re.S)
    if m:
        return m.span(1)
    m = re.search(r'</article>', src)
    if not m:
        raise SystemExit(f'{slug}: no <article> at all')
    start = m.end()
    foot = re.search(r'\n\s*<footer', src[start:])
    end = start + (foot.start() if foot else len(src) - start)
    return start, end


def apply(slug, topic, where=('mid', 'end'), quiet=False):
    p = path_for(slug)
    src = strip_blocks(open(p, encoding='utf-8').read())
    cs, ce = container(src, slug)
    body = src[cs:ce]

    # Everything from the FAQ heading onwards is tail matter (FAQ, Related,
    # Keep reading) — blocks go before it, never inside it.
    tail = len(body)
    for pat in (r'<h2[^>]*>\s*Frequently asked questions',
                r'<h2[^>]*>\s*Related\b',
                r'<h2[^>]*>\s*Keep reading'):
        t = re.search(pat, body, re.I)
        if t:
            tail = min(tail, t.start())
    main_body = body[:tail]

    inserts = []

    if 'mid' in where:
        # Before the <h2> nearest to 40% of the body text. <h2> is always a
        # top-level child here, so the block can never land inside a figure,
        # a grid or a table.
        heads = [h.start() for h in re.finditer(r'\n\s*<h2[ >]', main_body)]
        if heads:
            total = len(re.sub(r'<[^>]+>', '', main_body))
            target = 0.40 * total
            best = min(heads, key=lambda h: abs(len(re.sub(r'<[^>]+>', '', main_body[:h])) - target))
            inserts.append((cs + best, '\n\n    ' + render(topic, 'mid', quiet)))

    if 'end' in where:
        # End of the article, before the price CTA and before the FAQ:
        # proof first, offer second.
        ctas = list(re.finditer(r'\n\s*<div class="cta-box"', main_body))
        pos = ctas[-1].start() if ctas else len(main_body.rstrip())
        inserts.append((cs + pos, '\n\n    ' + render(topic, 'end', quiet)))

    for pos, frag in sorted(inserts, reverse=True):
        src = src[:pos] + frag + src[pos:]

    src = src.replace('</body>', TRACKER + '\n</body>', 1)
    open(p, 'w', encoding='utf-8').write(src)
    return p


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == 'list':
        for k, v in TOPICS.items():
            print(f'{k:16} {v["img"]:42} type={v["type"]}')
    elif cmd == 'plan':
        for slug, topic in PLAN:
            # 83 articles already show a spread (upgraded in place by `upgrade`).
            # On those, only the end-of-article block is added, so a reader never
            # meets two spreads in one article.
            has = 'class="spread-example"' in open(path_for(slug), encoding='utf-8').read()
            where = ('end',) if has else ('mid', 'end')
            print('ok  ', apply(slug, topic, where).replace(ROOT + '/', ''),
                  f'[{topic}] slots={",".join(where)}')
    elif cmd == 'apply':
        slug, topic = sys.argv[2], sys.argv[3]
        where = ('end',) if '--end-only' in sys.argv else ('mid', 'end')
        print('ok  ', apply(slug, topic, where, '--quiet' in sys.argv))
    elif cmd == 'remove':
        p = path_for(sys.argv[2])
        open(p, 'w', encoding='utf-8').write(strip_blocks(open(p, encoding='utf-8').read()))
        print('removed', p)
    elif cmd == 'upgrade':
        n, un = upgrade_spreads()
        print(f'upgraded {n} articles')
        if un: print('UNMAPPED images:', un)
    elif cmd == 'examples':
        print('ok  ', write_gallery())
    elif cmd == 'check':
        import glob
        n = 0
        for p in sorted(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html'))):
            c = open(p, encoding='utf-8').read().count('<!-- remeet:example-block:')
            if c:
                n += 1
                print(f'{c} block(s)  {os.path.basename(os.path.dirname(p))}')
        print(f'-- {n} articles carry a block')
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
