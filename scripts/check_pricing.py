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


def layflat_disagreement():
    """What do we say a layflat book costs?

    Narrow on purpose. A generic "same product, two prices" scan is mostly
    noise -- "$69 / $119" is just the small and big hardcover upgrade in one
    sentence. But the layflat figure itself genuinely disagrees across the
    site, and no page is obviously right, so it is reported rather than
    guessed at.
    """
    import collections
    sys.path.insert(0, os.path.join(ROOT, 'scripts'))
    import fix_page_limits as F
    amounts = collections.Counter()
    pages = collections.defaultdict(set)
    for p in F.files():
        txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ',
                     open(p, encoding='utf-8').read())).replace('&nbsp;', ' ')
        for m in re.finditer(r'[Ll]ayflat\D{0,40}?\$(\d+)', txt):
            amounts[m.group(1)] += 1
            pages[m.group(1)].add(os.path.relpath(p, ROOT))
    return amounts, pages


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

    amounts, pages = layflat_disagreement()
    if len(amounts) > 1:
        print('\nNEEDS A DECISION — the layflat price disagrees across pages:')
        for amt, n in amounts.most_common(6):
            sample = sorted(pages[amt])[0]
            print(f'  ${amt:<5} on {n:>3} pages   e.g. {sample}')
        print('  Not failing the check: nobody here knows which figure is right.')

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
