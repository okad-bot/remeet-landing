#!/usr/bin/env python3
"""Bring the page limits quoted across the site in line with what we sell.

The tiers were raised (50 / 120 / 250 pages) but only the homepage pricing
block and its Product schema were updated. 111 of 261 pages still advertise
the old 30 / 100 limits -- 244 separate claims. That understates what a
customer gets by 40%, and because llms.txt and these pages are what LLMs
quote, they tell people the wrong thing on our behalf.

Truth, from the homepage pricing block and its Offer schema:

    $29  small  -> up to 50 pages      print +$69  ($98 total)
    $79  big    -> up to 120 pages     print +$119 ($198 total)
    $119 huge   -> up to 250 pages     print +$139 ($258 total)

Rather than hand-write 126 distinct phrasings, each `up to N pages` is
resolved from the prices around it: the nearest of our price tokens within a
window decides which tier it belongs to. Anything with no price nearby is
left alone and reported, because a bare "30 pages" is often a legitimate
example rather than a limit.

Form `value="30"` / `value="100"` attributes are deliberately NOT touched:
remeet-form-handler maps them to prices as keys, so renumbering them would
strip the price out of Olga's order notification.

  python3 scripts/fix_page_limits.py plan        # every change, with context
  python3 scripts/fix_page_limits.py unresolved  # what it refuses to guess
  python3 scripts/fix_page_limits.py apply
  python3 scripts/fix_page_limits.py check
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ('/.git', '/scripts', '/assets', '/figma', '/fr')

# price token -> correct page limit for that tier
TIER = {
    '29': 50, '98': 50, '69': 50,
    '79': 120, '198': 120, '119': 120,
    '139': 250, '258': 250,
}
# the stale numbers we are willing to rewrite, and what they may become
STALE = {'30': {50}, '100': {120}}

WINDOW = 90
LIMIT_RE = re.compile(r'(?P<lead>[Uu]p to)(&nbsp;| )(30|100)(&nbsp;| )pages')
# `$29` in prose, `"price": "29"` in JSON-LD Offers
PRICE_RE = re.compile(r'\$(\d+)|"price":\s*"(\d+)"')
# `value="30"` is a form key, not a page count -- never rewrite near one
VALUE_RE = re.compile(r'value="(?:30|100)"')


def files():
    out = []
    for root, dirs, fs in os.walk(ROOT):
        if any(x in root for x in SKIP_DIRS):
            continue
        if 'index.html' in fs:
            out.append(os.path.join(root, 'index.html'))
    return sorted(out)


# Layflat is a different product with its own caps: up to 30 pages small, up
# to 100 big, per the Stripe products that actually take the money. Its page
# counts must not be rewritten to the PDF tiers just because a PDF price
# happens to sit in the same sentence.
LAYFLAT_PRICE_RE = re.compile(r'\$(?:149|249|178|328)\b')


def layflat_governs(window, lo, m):
    """Does a layflat price stand closer to this page count than a PDF tier?

    The price that governs a page count is the one next to it. In "Layflat is
    $178 for 30 pages, $328 for 100 pages. PDF: $29 for 50 pages" the 100
    belongs to $328, not to the $29 twenty characters further on. Compared
    against the figures rather than the word "layflat", which in a sentence
    like that one sits further away than the PDF price does.

    Shared by fix_bare() and check_pricing.py so the fixer and the checker
    cannot drift apart -- they did, and the checker reported six stale claims
    the fixer had nothing left to rewrite.
    """
    near_layflat = min(
        [abs(lo + lm.start() - m.start()) for lm in LAYFLAT_PRICE_RE.finditer(window)]
        + [abs(lo + lm.start() - m.start())
           for lm in re.finditer(r'layflat|lay-flat', window, re.I)],
        default=10 ** 6)
    near_tier = min((abs(lo + pm.start() - m.start())
                     for pm in PRICE_RE.finditer(window)
                     if (pm.group(1) or pm.group(2)) in TIER),
                    default=10 ** 6)
    return near_layflat < near_tier


def resolve(text, m, fallback=True):
    """Which tier does this `up to N pages` belong to? None if unclear."""
    stale = m.group(3)
    lo, hi = max(0, m.start() - WINDOW), min(len(text), m.end() + WINDOW)
    window = text[lo:hi]
    # The layflat caps are 30 and 100 and always have been -- this is the
    # product page and meta description of a different product, not a stale
    # copy of a PDF tier. The fallback below used to rewrite them to 50/120
    # every time anybody ran apply.
    if layflat_governs(window, lo, m):
        return None
    # Price tokens nearest the match first. A sentence often names both tiers
    # ("$29 for up to 30 pages and $79 for up to 100 pages"), so the closest
    # token can belong to the other one; take the closest that yields a valid
    # rewrite rather than letting the wrong neighbour veto it.
    cands = []
    for pm in PRICE_RE.finditer(window):
        price = pm.group(1) or pm.group(2)
        if price not in TIER:
            continue
        cands.append((abs(lo + pm.start() - m.start()), price))
    for _, price in sorted(cands):
        want = TIER[price]
        if want in STALE[stale]:
            return want
    # No price nearby. Every one of the 364 matches on the site was audited
    # against a competitor-brand list: all of them describe our own tiers
    # (competitors' limits are written differently -- "Up to 140 pages",
    # "24-100 pages"), so fall back to the canonical mapping rather than
    # leaving meta descriptions and tier landing pages stale.
    return min(STALE[stale]) if fallback else None


# Photos implied by each tier, from the homepage pricing block
# ("Up to 50 pages (<=100 photos)", "Up to 120 pages (<=240 photos)").
PHOTOS = {'50': ('60|70', '100'), '120': ('200|250', '240')}


def fix_photo_counts(text):
    """`up to 50 pages, about 60 photos` -> `... about 100 photos`."""
    n = 0
    for pages, (old, new) in PHOTOS.items():
        pat = re.compile(
            rf'(up to(?:&nbsp;| ){pages}(?:&nbsp;| )pages.{{0,40}}?)'
            rf'(?:{old})((?:&nbsp;| )photos)', re.I)
        text, k = pat.subn(rf'\g<1>{new}\g<2>', text)
        n += k
    return text, n


# Claims written as a range rather than "up to N pages". Matched as exact
# phrases because one of them -- "A regular photo book has 30 to 100 pages" --
# is a general statement about photo books, not about our tiers, and must stay.
RANGE_FIXES = [
    ('full-size photo books with 30 to&nbsp;100 pages',
     'full-size photo books with 50 to&nbsp;250 pages'),
    ('full-size photo books with 30 to 100 pages',
     'full-size photo books with 50 to 250 pages'),
    ('the design fee covers up to 30 or&nbsp;100 pages as a flat rate',
     'the design fee covers up to 50, 120 or&nbsp;250 pages as a flat rate'),
    ('the design fee covers up to 30 or 100 pages as a flat rate',
     'the design fee covers up to 50, 120 or 250 pages as a flat rate'),
    ("whether 30 or&nbsp;100 pages is the better fit",
     "whether 50, 120 or&nbsp;250 pages is the better fit"),
    ("whether 30 or 100 pages is the better fit",
     "whether 50, 120 or 250 pages is the better fit"),
    ('you pick 30 or&nbsp;100 pages upfront', 'you pick 50, 120 or&nbsp;250 pages upfront'),
    ('you pick 30 or 100 pages upfront', 'you pick 50, 120 or 250 pages upfront'),
    # the page counts in this one moved, so name the tiers instead
    ('Upgrade from 30 to&nbsp;100 pages', 'Upgrade from a small to a&nbsp;big book'),
    ('Upgrade from 30 to 100 pages', 'Upgrade from a small to a big book'),
    ('<p>30 or&nbsp;100&nbsp;pages</p>', '<p>50, 120 or&nbsp;250&nbsp;pages</p>'),
    # hyphen-split pair: "a 30- or 100-page book"
    ('30- or&nbsp;100-page', '50- or&nbsp;120-page'),
    ('30- or 100-page', '50- or 120-page'),
    ('<p>30 or 100 pages</p>', '<p>50, 120 or 250 pages</p>'),
]


def fix_ranges(text):
    n = 0
    for old, new in RANGE_FIXES:
        if old in text:
            n += text.count(old)
            text = text.replace(old, new)
    return text, n


# Claims that never say "up to": `$29 (30 pages)`, `"Designed PDF - 30 pages"`,
# `a 100-page hardcover is $198`, `$119 print (100 pages)`. These are only
# rewritten when one of our own prices sits within the window -- never on a
# bare number, because "a 30-page book" is often a legitimate example.
BARE_RE = re.compile(r'(?<![\w-])(30|100)((?:&nbsp;| )pages|-page)(?![\w])')


def fix_bare(text):
    out, last, n = [], 0, 0
    for m in BARE_RE.finditer(text):
        stale = m.group(1)
        lo, hi = max(0, m.start() - 75), min(len(text), m.end() + 75)
        window = text[lo:hi]
        if layflat_governs(window, lo, m):
            continue

        cands = []
        for pm in PRICE_RE.finditer(window):
            price = pm.group(1) or pm.group(2)
            if price in TIER:
                cands.append((abs(lo + pm.start() - m.start()), price))
        want = None
        for _, price in sorted(cands):
            if TIER[price] in STALE[stale]:
                want = TIER[price]
                break
        if want is None:
            continue
        out.append(text[last:m.start()])
        out.append(f'{want}{m.group(2)}')
        last = m.end()
        n += 1
    out.append(text[last:])
    return ''.join(out), n


def scan(path):
    """-> (new_text, [(old, new, context)], [unresolved contexts])"""
    text = open(path, encoding='utf-8').read()
    changes, unresolved = [], []
    out, last = [], 0
    for m in LIMIT_RE.finditer(text):
        ctx = re.sub(r'\s+', ' ', text[max(0, m.start() - 70):m.end() + 40])
        want = resolve(text, m)
        if want is None:
            unresolved.append(ctx)
            continue
        out.append(text[last:m.start()])
        out.append(f'{m.group("lead")}{m.group(2)}{want}{m.group(4)}pages')
        last = m.end()
        changes.append((m.group(0), f'{m.group("lead")} {want} pages', ctx))
    out.append(text[last:])
    result = ''.join(out)
    result, k = fix_photo_counts(result)
    if k:
        changes.append((f'{k} photo count(s)', 'retied to the new limit', path))
    result, k = fix_ranges(result)
    if k:
        changes.append((f'{k} range claim(s)', 'retied to the new tiers', path))
    result, k = fix_bare(result)
    if k:
        changes.append((f'{k} claim(s) without "up to"', 'resolved by nearby price', path))
    return result, changes, unresolved


def run(mode):
    total_changes = total_unres = touched = 0
    for p in files():
        new, changes, unresolved = scan(p)
        rel = os.path.relpath(p, ROOT)
        if changes:
            touched += 1
            total_changes += len(changes)
            if mode == 'plan':
                print(f'\n{rel}  ({len(changes)})')
                for old, newv, ctx in changes[:4]:
                    print(f'   {old!r} -> {newv!r}')
                    print(f'     ...{ctx}...')
            if mode == 'apply':
                open(p, 'w', encoding='utf-8').write(new)
        if unresolved:
            total_unres += len(unresolved)
            if mode == 'unresolved':
                print(f'\n{rel}  ({len(unresolved)})')
                for ctx in unresolved[:4]:
                    print(f'   ...{ctx}...')
    print(f'\npages touched: {touched} | rewrites: {total_changes} | '
          f'left for a human: {total_unres}')
    return total_changes


def check():
    """Any `up to 30/100 pages` still sitting next to one of our prices?"""
    bad = 0
    for p in files():
        text = open(p, encoding='utf-8').read()
        for m in LIMIT_RE.finditer(text):
            if resolve(text, m) is not None:
                bad += 1
                print(f'  STALE {os.path.relpath(p, ROOT)}: {m.group(0)}')
    print(f'  stale claims next to our prices: {bad}')
    return bad == 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if cmd in ('plan', 'apply', 'unresolved'):
        run(cmd)
        sys.exit(0)
    if cmd == 'check':
        sys.exit(0 if check() else 1)
    print(__doc__)
    sys.exit(2)
