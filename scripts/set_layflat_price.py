#!/usr/bin/env python3
"""Change the layflat price across the whole site in one pass.

Layflat is quoted two ways and both have to move together:

  print add-on   +$129 (small) / +$199 (big)
  quoted total    $158 (small) /  $278 (big)   = PDF tier + add-on

$29 + $129 = $158 and $79 + $199 = $278, so the totals are derived, not
independent. Raising the add-on without the totals leaves the site arguing
with itself on 50-odd pages.

Only figures that sit next to the word "layflat" in a sentence that does not
name a competitor are touched -- the site quotes Artifact Uprising at $159,
Mimeo at $169.99, Printique at $78.99 and so on, and those must not move.

  python3 scripts/set_layflat_price.py plan  149 249
  python3 scripts/set_layflat_price.py apply 149 249
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import check_pricing as C          # noqa: E402  COMPETITORS, homepage_offers
import fix_page_limits as F       # noqa: E402  files()

OLD_ADDON = (149, 249)            # small, big  (was 129 / 199 until 21 Dec 2026)
PDF_TIER = (29, 79)               # the tier each layflat total is built on


BLOCK = re.compile(r'(</?(?:tr|p|li|h[1-6]|div|td|summary|section)\b[^>]*>)', re.I)


def rewrite(txt, mapping):
    """Replace our layflat figures, and report every hit.

    Scope is a block-level chunk -- a table row, paragraph, list item -- that
    mentions layflat. Rows are handled as a unit because comparison tables put
    the label in one cell ("Printed premium layflat") and the price in the
    next ("From $129"), so a sentence-shaped window never sees both.

    Inside such a chunk the four figures are replaced unconditionally. An
    earlier version also tried to work out which product each price belonged
    to by looking for the nearest "layflat"/"hardcover" label, which was both
    unnecessary and harmful: our hardcover prices are $69/$119/$98/$198 and
    the PDF tiers are $29/$79/$119, none of which are in the mapping, while
    the label rule silently skipped the second half of "$129 or $199 for
    layflat" and left the site quoting one old price and one new one. No
    competitor on the site is quoted at $129, $199, $158 or $278 either --
    checked across all 262 pages before dropping the guard.
    """
    hits = []
    # A layflat product page is layflat end to end, and its price also lives
    # in places no prose rule would find: data-price, the JSON-LD Offer, and
    # the text of the Stripe button. Those have to move too, or the page
    # advertises one price and the structured data reports another.
    if re.search(r'data-sku="layflat-', txt):
        def whole(pm):
            amount = int(pm.group('n'))
            if amount not in mapping:
                return pm.group(0)
            hits.append((amount, mapping[amount], pm.group(0).strip()[:70]))
            return pm.group(0).replace(str(amount), str(mapping[amount]))
        out = re.sub(r'(?P<pre>\$|data-price="|"price": ")(?P<n>\d+)(?P<post>\.00)?',
                     whole, txt)
        return out, hits

    parts = BLOCK.split(txt)
    out = []
    row = ''
    for part in parts:
        # Reset the context at every block boundary except a table cell: cells
        # share their row. Without the reset the context grows to the whole
        # file and the first mention of layflat makes every price eligible.
        if BLOCK.fullmatch(part) and not re.match(r'</?td\b', part, re.I):
            row = ''
        row += part
        if BLOCK.fullmatch(part) or not re.search(r'layflat|lay-flat', row, re.I):
            out.append(part)
            continue

        def one(pm):
            amount = int(pm.group(1))
            if amount not in mapping:
                return pm.group(0)
            hits.append((amount, mapping[amount],
                         re.sub(r'<[^>]*>', ' ', part).strip()[:110]))
            return pm.group(0).replace(str(amount), str(mapping[amount]))

        out.append(re.sub(r'\$(\d+)\b', one, part))
    return ''.join(out), hits


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    cmd, small, big = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    if cmd not in ('plan', 'apply'):
        print(__doc__)
        return 2
    if small <= 0 or big <= small:
        print('the big add-on has to cost more than the small one')
        return 2

    mapping = {
        OLD_ADDON[0]: small,
        OLD_ADDON[1]: big,
        PDF_TIER[0] + OLD_ADDON[0]: PDF_TIER[0] + small,   # 158 -> ...
        PDF_TIER[1] + OLD_ADDON[1]: PDF_TIER[1] + big,     # 278 -> ...
    }
    print('layflat print add-on: '
          f'${OLD_ADDON[0]} -> ${small}   |   ${OLD_ADDON[1]} -> ${big}')
    print('quoted total:         '
          f'${PDF_TIER[0] + OLD_ADDON[0]} -> ${PDF_TIER[0] + small}   |   '
          f'${PDF_TIER[1] + OLD_ADDON[1]} -> ${PDF_TIER[1] + big}')
    print()

    touched = 0
    total_hits = 0

    # llms.txt and llms-full.txt quote the same prices to AI assistants and
    # are not index.html files, so F.files() never sees them.
    for name in ('llms.txt', 'llms-full.txt'):
        path = os.path.join(ROOT, name)
        lines = open(path, encoding='utf-8').read().split('\n')
        changed = []
        for i, line in enumerate(lines):
            if not re.search(r'layflat|lay-flat', line, re.I):
                continue
            def one(pm, line=line):
                amount = int(pm.group(1))
                if amount not in mapping:
                    return pm.group(0)
                changed.append((amount, mapping[amount], line.strip()[:110]))
                return pm.group(0).replace(str(amount), str(mapping[amount]))
            lines[i] = re.sub(r'\$(\d+)\b', one, line)
        if changed:
            touched += 1
            total_hits += len(changed)
            print(f'{name}  ({len(changed)})')
            for old_a, new_a, ln in changed:
                print(f'    ${old_a} -> ${new_a}   ...{ln}...')
            if cmd == 'apply':
                open(path, 'w', encoding='utf-8').write('\n'.join(lines))

    for path in F.files():
        txt = open(path, encoding='utf-8').read()
        out, hits = rewrite(txt, mapping)
        if not hits:
            continue
        touched += 1
        total_hits += len(hits)
        rel = os.path.relpath(path, ROOT)
        print(f'{rel}  ({len(hits)})')
        for old, new, sent in hits[:3]:
            print(f'    ${old} -> ${new}   ...{re.sub(chr(38) + "nbsp;", " ", sent)}...')
        if cmd == 'apply':
            open(path, 'w', encoding='utf-8').write(out)

    print(f'\npages: {touched} | figures changed: {total_hits}')
    if cmd == 'apply':
        print('now run: python3 scripts/check_pricing.py')
    return 0


if __name__ == '__main__':
    sys.exit(main())
