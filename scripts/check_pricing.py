#!/usr/bin/env python3
"""One check that fails when the site, llms.txt and the order form disagree.

They drifted once already: the tiers were raised to 50 / 120 / 250 pages, but
only the homepage pricing block and its Offer schema were updated. 111 of 261
pages and both llms files kept advertising the old 30 / 100 limits for weeks.
llms.txt is what ChatGPT, Perplexity and Claude quote, so the site was telling
customers -- through an LLM, in our own voice -- that they get 40% less than
they do.

Source of truth is the Product/Offer schema on the homepage, because that is
what Google reads and it is the one place that was kept correct.

Run it before any pricing PR:

  python3 scripts/check_pricing.py        # exit 1 on any disagreement
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def homepage_offers():
    """-> {price: page_limit} from the homepage Product schema."""
    t = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    out = {}
    for s in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
        for item in (lambda d: d if isinstance(d, list) else [d])(json.loads(s)):
            if item.get('@type') != 'Product':
                continue
            for o in item.get('offers', []):
                m = re.search(r'up to (\d+) pages', o.get('name', ''), re.I)
                if m:
                    out[o['price']] = int(m.group(1))
    return out


def llms_tiers(name):
    """-> {price: page_limit} from an llms file's Pricing section."""
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        return None
    s = open(path, encoding='utf-8').read()
    m = re.search(r'## Pricing\n(.*?)(?=\n## )', s, re.S)
    if not m:
        return None
    out = {}
    for line in m.group(1).split('\n'):
        pm = re.search(r'up to (\d+) pages.*?\$(\d+)', line)
        if pm:
            out[pm.group(2)] = int(pm.group(1))
    return out


COMPETITORS = (
    'artifact uprising', 'mimeo', 'apple', 'shutterfly', 'mixbook', 'chatbooks',
    'snapfish', 'blurb', 'google photos', 'printique', 'vistaprint', 'pastbook',
    'once upon', 'journi', 'motif', 'groovebook', 'popsa', 'cheerz',
)


# What we charge for layflat, as a fact rather than a guess: the print add-on
# and the total it produces on top of a PDF tier. Anything else next to the
# word "layflat" is somebody else's price or a different product.
LAYFLAT_ADDON = {'149', '249'}
LAYFLAT_TOTAL = {'178', '328'}


def layflat_report():
    """Our own layflat figures, and how many pages each is said to cover.

    The earlier version matched any price within 40 characters of the word
    "layflat" and called the result a disagreement. It was not one -- it mixed
    competitors' prices ($159 Artifact Uprising, $169.99 Mimeo, $15 Chatbooks
    or EU shipping) with our print add-on (then +$129 / +$199) and the total
    that add-on produces (then $158 / $278 -- the PDF tier plus it). Those
    numbers agree with each other; reporting them as a conflict sent a
    decision request that had no decision in it.

    What does disagree is the page count each total is quoted for.
    """
    import collections
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import fix_page_limits as F
    found = collections.Counter()
    unknown = collections.defaultdict(set)
    page_claims = collections.defaultdict(collections.Counter)
    # A price that belongs to layflat sits right next to the word, with no
    # other price in between.
    near = re.compile(r'(?:[Ll]ayflat[^$.!?]{0,30}?\$(\d+)|\$(\d+)[^$.!?]{0,30}?[Ll]ayflat)')
    for path in F.files():
        txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ',
                     open(path, encoding='utf-8').read())).replace('&nbsp;', ' ')
        for sm in re.finditer(r'[^.!?]*[Ll]ayflat[^.!?]*', txt):
            sent = sm.group(0)
            if any(c in sent.lower() for c in COMPETITORS):
                continue
            for m in near.finditer(sent):
                amount = m.group(1) or m.group(2)
                # "a 120-page hardcover is $198. Layflat is ..." -- the price
                # belongs to whatever product word sits between it and us.
                if re.search(r'hardcover|softcover|PDF|shipping|digital',
                             m.group(0), re.I):
                    continue
                found[amount] += 1
                if amount not in LAYFLAT_ADDON | LAYFLAT_TOTAL:
                    unknown[amount].add(os.path.relpath(path, ROOT))
            for m in re.finditer(r'\$(\d+)\D{0,20}?(?:up to\s*)?(\d{2,3})\s*pages', sent):
                if m.group(1) in LAYFLAT_TOTAL:
                    page_claims[m.group(1)][m.group(2)] += 1
    return found, unknown, page_claims


def main():
    truth = homepage_offers()
    problems = []
    print('source of truth — homepage Offer schema:')
    for price, pages in sorted(truth.items(), key=lambda kv: int(kv[0])):
        print(f'  ${price}  up to {pages} pages')
    if len(truth) < 3:
        problems.append(f'homepage schema lists only {len(truth)} PDF tiers, expected 3')

    for name in ('llms.txt', 'llms-full.txt'):
        got = llms_tiers(name)
        print(f'\n{name}:')
        if got is None:
            problems.append(f'{name} missing or has no Pricing section')
            print('  MISSING')
            continue
        for price, pages in sorted(truth.items(), key=lambda kv: int(kv[0])):
            if price not in got:
                problems.append(f'{name} never mentions the ${price} tier')
                print(f'  MISSING  ${price} (up to {pages} pages)')
            elif got[price] != pages:
                problems.append(
                    f'{name} says ${price} is up to {got[price]} pages, site says {pages}')
                print(f'  WRONG    ${price}: says {got[price]}, site says {pages}')
            else:
                print(f'  ok       ${price}  up to {pages} pages')

    # every other page on the site, via the page-limit auditor. Both shapes:
    # "up to 30 pages", and the ones that never say "up to" -- `$29 (30 pages)`,
    # `"Designed PDF - 30 pages"`, `a 100-page hardcover is $198`. The second
    # shape was missed on the first pass and hid 145 stale claims, including
    # the Offer schema on /design-service, so it is checked explicitly.
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import fix_page_limits as F
    stale = stale_bare = 0
    for p in F.files():
        text = open(p, encoding='utf-8').read()
        for m in F.LIMIT_RE.finditer(text):
            if F.resolve(text, m, fallback=False) is not None:
                stale += 1
        for m in F.BARE_RE.finditer(text):
            lo, hi = max(0, m.start() - 75), min(len(text), m.end() + 75)
            win = text[lo:hi]
            # Same call the fixer makes, so the two cannot disagree.
            if F.layflat_governs(win, lo, m):
                continue
            for a, b in F.PRICE_RE.findall(win):
                price = a or b
                if price in F.TIER and F.TIER[price] in F.STALE[m.group(1)]:
                    stale_bare += 1
                    break
    stale += stale_bare
    print(f'\npages quoting a stale limit next to one of our prices: {stale}'
          f' (of which without "up to": {stale_bare})')
    if stale:
        problems.append(f'{stale} stale page-limit claims in HTML '
                        f'(run scripts/fix_page_limits.py apply)')

    found, unknown, page_claims = layflat_report()
    print('\nlayflat, our own figures (competitors filtered out):')
    print('  ' + ', '.join(f'${a} x{n}' for a, n in found.most_common()))
    if unknown:
        print('  prices near the word that are not ours (competitors, examples, '
              'other products) — eyeball, do not fix blindly:')
        for amt, where in sorted(unknown.items(), key=lambda kv: -len(kv[1])):
            print(f'    ${amt:<5} on {len(where):>2} page(s)   e.g. {sorted(where)[0]}')
    mixed = {amt: c for amt, c in page_claims.items() if len(c) > 1}
    if mixed:
        print('\nNEEDS A DECISION — how many pages a layflat price covers:')
        for amt, c in sorted(mixed.items(), key=lambda kv: -sum(kv[1].values())):
            spread = ', '.join(f'{pg}pp x{n}' for pg, n in c.most_common())
            print(f'  ${amt:<5} quoted as {spread}')
        print('  Not failing the check: this is a production fact, not a typo.')

    print()
    if problems:
        print('DISAGREEMENTS:')
        for p in problems:
            print(f'  - {p}')
        return 1
    print('site, llms.txt and llms-full.txt agree.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
