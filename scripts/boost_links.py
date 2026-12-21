#!/usr/bin/env python3
"""Give the near-top pages the internal links they are missing.

GSC (28d to 2026-12-16) shows the pages that sit at position 7-10 are almost
all the ones nothing links to. Counting in-content links across all 262 pages:

  /amazon-photos-photo-book/              148 impressions, pos 9.9 ->  0 links
  /blog/how-long-to-make-photo-book/      265 impressions, pos 8.4 ->  1 link
  /blog/print-photos-at-home-guide/        24 impressions, pos 8.0 ->  1 link
  /blog/photo-book-styles/                 36 impressions, pos 13.7 -> 2 links
  /blog/photo-book-size-guide/             47 impressions, pos 9.1 ->  8 links

against /blog/photo-book-layout-tips/ with 29 links at position 7.9 and
/blog/best-ai-photo-book-makers-2026/ with 20 links at 8.9. Internal links are
the one ranking lever that does not depend on domain authority, and at DR 15
that matters more than usual.

Sources below were picked from pages that already discuss the target's topic
(>=3 mentions of its key phrases) and do not link to it yet, so each link is
contextual rather than decorative.

  python3 scripts/boost_links.py plan
  python3 scripts/boost_links.py apply
  python3 scripts/boost_links.py check
"""
import html
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEGIN = '<!-- remeet:boostlink -->'
END = '<!-- /remeet:boostlink -->'

# target -> (anchor text, [source slugs])
# Anchor text deliberately echoes the query the target already ranks for.
BOOST = {
    '/amazon-photos-photo-book/': (
        'Amazon Photos photo book: what it costs and how it works',
        ['blog/best-way-to-print-phone-photos',
         'blog/family-photo-organization-guide',
         'blog/photo-book-vs-digital-album']),
    '/blog/how-long-to-make-photo-book/': (
        'How long does it take to make a photo book?',
        ['blog/last-minute-photo-book-print-today',
         'blog/photo-book-comparison-guide-2026',
         'blog/shutterfly-vs-mixbook',
         'remeet-vs-shutterfly',
         'remeet-vs-apple-photo-books']),
    '/blog/print-photos-at-home-guide/': (
        'Printing photos at home: printers, paper and when it is worth it',
        ['blog/photo-gift-under-30',
         'blog/last-minute-printable-christmas-gift',
         'mini-photo-book']),
    '/blog/photo-book-styles/': (
        'Photo book styles: 7 types and how to choose one',
        ['blog/minimalist-travel-photo-book',
         'blog/photo-book-cover-ideas',
         'blog/photo-book-layout-tips',
         'blog/complete-guide-to-making-a-photo-book']),
    '/blog/photo-book-size-guide/': (
        'How big is an 8x8 or 10x10 photo book?',
        ['blog/8x8-photo-book',
         'blog/best-photo-book-paper-types']),
    # /design-service/ earns 26 impressions in 60 days, yet the site picks up
    # plenty of "which photo book service" queries -- they all land on blog
    # comparisons instead. These three rank for exactly that family (positions
    # 5.5 to 9.0) and carried no in-content link to the page that sells it.
    # 423 impressions in 60 days at position 13.3 and zero clicks, with only
    # three in-content links pointing at it -- the least-linked page of its
    # traffic class. These three are the pages that discuss Shutterfly most.
    # Девять лендингов-сирот: ни одной ссылки из текста других страниц, только
    # из подвала или ниоткуда. Та же болезнь, что была у карточек товара ниже.
    # Это не те 39 статей блога, которые связали 19 декабря в #182 -- те
    # связаны и держатся, среди этих девяти нет ни одной статьи.
    '/adoption-photo-book/': (
        'Adoption photo book: telling the story of how the family came together',
        ['blog/documenting-childhood',
         'blog/family-traditions-to-start']),
    '/dog-photo-book/': (
        "A photo book of your dog, designed for you",
        ['pet-photo-book',
         'blog/pet-memorial-ideas']),
    '/dropbox-photo-book/': (
        'Turn a Dropbox folder into a printed photo book',
        ['blog/how-to-organize-phone-photos',
         'blog/best-way-to-print-phone-photos']),
    '/facebook-photo-book/': (
        'Turn years of Facebook photos into one book',
        ['blog/photo-book-from-instagram',
         'blog/what-to-do-with-old-photos']),
    '/google-photos-baby-book/': (
        'Baby photo book from a Google Photos album: send a link, get a book',
        ['blog/babys-first-year-photo-book',
         'blog/google-photos-to-photo-book']),
    '/google-photos-travel-book/': (
        'Travel photo book from a Google Photos album',
        ['blog/vacation-photo-book-ideas',
         'blog/minimalist-travel-photo-book']),
    '/home-photo-book/': (
        'A photo book of the house before you move out',
        ['blog/what-to-do-with-old-photos',
         'blog/family-memory-keeping-guide']),
    '/new-baby-photo-book-ideas/': (
        'New baby photo book ideas for the first year',
        ['blog/new-parent-photo-book',
         'blog/babys-first-year-complete-guide']),
    '/school-photo-book/': (
        'Photo book for a school, daycare or club: the whole year in one book',
        ['blog/school-year-photo-book-teachers',
         'blog/back-to-school-memory-book']),
    # Четыре карточки товара ссылались только друг на друга: ни с главной, ни из
    # одной статьи на них не вело ничего. Google их и не обошёл -- инспекция
    # через GSC API: "URL is unknown to Google" для layflat-small, layflat-big и
    # hardcover-big. Единственный путь внутрь был через карту сайта, а
    # URL из карты без единой ссылки обходятся последними.
    '/photo-books/layflat-small/': (
        'Small layflat photo book, $178 with printing and shipping',
        ['blog/layflat-photo-book-guide',
         'blog/photo-book-cost']),
    '/photo-books/layflat-big/': (
        'Big layflat photo book, $328 with printing and shipping',
        ['blog/hardcover-printing-services',
         'blog/photo-book-printing-online']),
    '/photo-books/hardcover-small/': (
        'Small hardcover photo book, $98 with printing and shipping',
        ['blog/photo-book-size-guide',
         'blog/how-many-photos-for-photo-book']),
    '/photo-books/hardcover-big/': (
        'Big hardcover photo book, $198 with printing and shipping',
        ['blog/complete-guide-to-making-a-photo-book',
         'blog/best-photo-book-services-2026']),
    '/blog/shutterfly-alternatives/': (
        'Shutterfly alternatives: 8 competitors compared',
        ['blog/shutterfly-vs-mixbook',
         'remeet-vs-shutterfly',
         'blog/photo-book-comparison-guide-2026']),
    # 495 impressions, zero clicks, and "best photo book gift for grandparents"
    # sits at position 7.3 -- page one, no clicks. Eight inbound links.
    '/best-photo-book-for-grandparents/': (
        'The best photo book gift for grandparents',
        ['blog/gifts-for-grandparents-from-grandchildren',
         'blog/long-distance-grandparents',
         'blog/grandma-brag-book']),
    '/design-service/': (
        'Hire a designer to make the book for you, from $29',
        ['blog/cheapest-photo-book-service',
         'blog/easiest-photo-book-service',
         'blog/designer-vs-automatic-photo-book-apps']),
}


def path_for(slug):
    p = os.path.join(ROOT, slug, 'index.html')
    return p if os.path.exists(p) else None


def by_source():
    """Invert BOOST: source slug -> [(href, anchor), ...]"""
    out = {}
    for href, (anchor, sources) in BOOST.items():
        for s in sources:
            out.setdefault(s, []).append((href, anchor))
    return out


def in_content(page):
    """The page minus its header, nav and footer -- where a real link counts."""
    for pat in (r'<header.*?</header>', r'<nav.*?</nav>', r'<footer.*?</footer>'):
        page = re.sub(pat, '', page, flags=re.S)
    return page


def apply_to(slug, links, dry=False):
    p = path_for(slug)
    if not p:
        return 'missing'
    s = open(p, encoding='utf-8').read()
    s = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\s*', '', s, flags=re.S)
    # Skip a link only if the body already has it. Checking the whole file would
    # skip every target the site footer links to -- /design-service/ among them.
    links = [(h, a) for h, a in links if f'href="{h}"' not in in_content(s)]
    if not links:
        return 'already linked'
    items = ''.join(f'<li><a href="{h}">{html.escape(a)}</a></li>' for h, a in links)
    block = (f'\n    {BEGIN}\n'
             f'    <div class="crosslink-note"><p>Related:</p>\n'
             f'    <ul class="crosslink-list">{items}</ul></div>\n    {END}\n')
    # Articles end with a CTA box inside <article>; landing pages have neither.
    pos = None
    for pat in (r'\n\s*<div class="cta-box"', r'\n\s*</article>', r'\n\s*<footer'):
        m = re.search(pat, s)
        if m:
            pos = m.start()
            break
    if pos is None:
        return 'no insertion point'
    if not dry:
        open(p, 'w', encoding='utf-8').write(s[:pos] + block + s[pos:])
    return f'{len(links)} link(s)'


def run(dry):
    ok = True
    for slug, links in sorted(by_source().items()):
        r = apply_to(slug, links, dry=dry)
        bad = r in ('missing', 'no insertion point')
        ok = ok and not bad
        print(f'  {"FAIL " if bad else "ok   "} {slug:52} {r}')
    return ok


def check():
    """Recount in-content inbound links for every target."""
    files = []
    for root, dirs, fs in os.walk(ROOT):
        if any(x in root for x in ('/.git', '/scripts', '/assets', '/figma')):
            continue
        if 'index.html' in fs:
            files.append(os.path.join(root, 'index.html'))
    ok = True
    for href in BOOST:
        n = 0
        for f in files:
            t = open(f, encoding='utf-8').read()
            body = re.sub(r'<footer.*?</footer>|<header.*?</header>', '', t, flags=re.S)
            if f'href="{href}"' in body:
                n += 1
        print(f'  {href:48} {n:>3} in-content links')
        if n == 0:
            ok = False
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if cmd == 'plan':
        sys.exit(0 if run(dry=True) else 1)
    if cmd == 'apply':
        sys.exit(0 if run(dry=False) else 1)
    if cmd == 'check':
        sys.exit(0 if check() else 1)
    print(__doc__)
    sys.exit(2)
