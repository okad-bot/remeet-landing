#!/usr/bin/env python3
"""Add a visible "quick answer" block to pages that own a cluster of
question-shaped queries sitting just off the top of page 1.

Why this and not more title tweaks: GSC (28d to 2026-12-16) shows these pages
already rank 6-10 for the exact wording people type, and titles/H1s already
match. What is missing is a passage Google can lift. For "how big is a 10x10
book" the competition is not strong -- it is a factual question nobody answers
in one line. A direct answer plus a units table is the standard way to take
that, and unlike link building it does not depend on DR.

Each block is wrapped in markers so it can be regenerated or removed.

Usage:
  python3 scripts/direct_answers.py plan
  python3 scripts/direct_answers.py apply
  python3 scripts/direct_answers.py remove
  python3 scripts/direct_answers.py check
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OPEN = '<!-- remeet:quick-answer -->'
CLOSE = '<!-- /remeet:quick-answer -->'

SIZE_ROWS = [
    ('5x5',    '12.7 &times; 12.7 cm',  '25.4 cm', 'Mini book, stocking-filler size'),
    ('6x6',    '15.2 &times; 15.2 cm',  '30.5 cm', 'Mini book, still readable'),
    ('8x8',    '20.3 &times; 20.3 cm',  '40.6 cm', 'About a side plate'),
    ('8x10',   '20.3 &times; 25.4 cm',  '40.6 cm', 'Portrait, close to a hardback novel'),
    ('10x10',  '25.4 &times; 25.4 cm',  '50.8 cm', 'About a dinner plate'),
    ('11x8.5', '27.9 &times; 21.6 cm',  '55.9 cm', 'Almost exactly A4, landscape'),
    ('11x14',  '27.9 &times; 35.6 cm',  '55.9 cm', 'Bigger than A4, smaller than A3'),
    ('12x12',  '30.5 &times; 30.5 cm',  '61.0 cm', 'About a vinyl record sleeve'),
]


def size_table():
    head = ('<thead><tr><th>Size (inches)</th><th>Closed</th>'
            '<th>Open spread, wide</th><th>Roughly the size of</th></tr></thead>')
    body = ''.join(
        f'<tr><td><strong>{a}</strong></td><td>{b}</td><td>{c}</td><td>{d}</td></tr>'
        for a, b, c, d in SIZE_ROWS)
    return f'<table>{head}<tbody>{body}</tbody></table>'


BLOCKS = {
    'blog/photo-book-size-guide': {
        'why': 'how big is a 10x10 book (15 imp, pos 8.2-9.6), 8x8 vs 10x10 '
               'photo book (9, pos 6.2), how big is 8x8 photo book (5, pos 10.0), '
               '10x10 book size (12, pos 9.0-11.1)',
        'html': f'''<div class="quick-answer">
      <h2>How big is an&nbsp;8x8 or&nbsp;10x10 photo book?</h2>
      <p><strong>An&nbsp;8x8 photo book measures 8 by&nbsp;8&nbsp;inches &mdash; 20.3 &times; 20.3&nbsp;cm &mdash; when closed, and&nbsp;40.6&nbsp;cm across when open. A&nbsp;10x10 book is&nbsp;10 by&nbsp;10&nbsp;inches, 25.4 &times; 25.4&nbsp;cm closed and&nbsp;50.8&nbsp;cm across open.</strong> Photo book sizes are&nbsp;always given for&nbsp;the&nbsp;closed book, so&nbsp;a&nbsp;spread is&nbsp;twice as&nbsp;wide as&nbsp;the&nbsp;number suggests.</p>
      {size_table()}
      <p><strong>8x8 vs&nbsp;10x10:</strong> the&nbsp;10x10 has 56% more page area, which is&nbsp;the&nbsp;difference between two photos per&nbsp;page and&nbsp;four. Pick 8x8 if&nbsp;the&nbsp;book is&nbsp;a&nbsp;gift someone will hold and&nbsp;hand around, or&nbsp;if&nbsp;most of&nbsp;your&nbsp;photos are&nbsp;portraits. Pick 10x10 if&nbsp;it&nbsp;will sit on&nbsp;a&nbsp;coffee table, if&nbsp;you&nbsp;have wide landscape shots, or&nbsp;if&nbsp;you&nbsp;want several photos per&nbsp;spread without them getting small.</p>
    </div>''',
    },
    'blog/best-photo-book-paper-types': {
        'why': 'luster print vs glossy (4 imp), lustre or glossy (4), '
               'difference between lustre and glossy (1), best paper weight '
               'for photo book (10) -- the page compares all three finishes '
               'but never answers the two-way question in one line',
        'html': '''<div class="quick-answer">
      <h2>Lustre or&nbsp;glossy: which should you&nbsp;pick?</h2>
      <p><strong>Pick lustre (spelled "luster" in&nbsp;the&nbsp;US, sold as&nbsp;"satin" or&nbsp;"silk" by&nbsp;some printers) for&nbsp;almost any photo book with&nbsp;people in&nbsp;it. Pick glossy only when colour punch matters more than glare.</strong> Lustre has a&nbsp;fine sheen that holds colour nearly as&nbsp;well as&nbsp;glossy, but&nbsp;scatters light instead of&nbsp;mirroring it, so&nbsp;faces stay readable under&nbsp;a&nbsp;lamp and&nbsp;fingerprints do&nbsp;not show.</p>
      <p>Glossy is&nbsp;the&nbsp;brighter of&nbsp;the&nbsp;two on&nbsp;a&nbsp;screenshot and&nbsp;the&nbsp;harder of&nbsp;the&nbsp;two to&nbsp;actually look at. In&nbsp;a&nbsp;book &mdash; held at&nbsp;an&nbsp;angle, under&nbsp;a&nbsp;ceiling light, pages facing each other &mdash; it&nbsp;throws reflections across half a&nbsp;spread, and&nbsp;every page you&nbsp;turn keeps the&nbsp;print of&nbsp;your&nbsp;thumb. It&nbsp;earns its place on&nbsp;saturated travel and&nbsp;event photos, and&nbsp;on&nbsp;covers.</p>
      <p>The&nbsp;short version: <strong>portraits, weddings, babies, family years &rarr;&nbsp;lustre. Landscapes, diving, fireworks, anything where the&nbsp;colour is&nbsp;the&nbsp;subject &rarr;&nbsp;glossy. Text-heavy or&nbsp;black-and-white &rarr;&nbsp;matte.</strong></p>
    </div>''',
    },
    'blog/shutterfly-alternatives': {
        'why': 'better than shutterfly (8 imp, pos 13.0), alternatives to '
               'shutterfly photo book (4, pos 11.2), like shutterfly (2, '
               'pos 22) -- 423 impressions, zero clicks: the page makes the '
               'reader scroll a table before it commits to an answer',
        'html': '''<div class="quick-answer">
      <h2>What is&nbsp;the&nbsp;best Shutterfly alternative?</h2>
      <p><strong>It&nbsp;depends on&nbsp;which part of&nbsp;Shutterfly you&nbsp;are leaving.</strong> If&nbsp;it&nbsp;is&nbsp;the&nbsp;dated templates, <strong>Mixbook</strong> has the&nbsp;best editor of&nbsp;the&nbsp;mainstream services. If&nbsp;it&nbsp;is&nbsp;the&nbsp;price, <strong>Snapfish</strong> is&nbsp;the&nbsp;same kind of&nbsp;product for&nbsp;less. If&nbsp;it&nbsp;is&nbsp;the&nbsp;print quality, <strong>Artifact Uprising</strong> is&nbsp;the&nbsp;step up. If&nbsp;it&nbsp;is&nbsp;the&nbsp;three to&nbsp;five hours the&nbsp;book takes, no&nbsp;editor fixes that &mdash; a&nbsp;done-for-you service like <a href="/design-service/">ReMeet</a> does.</p>
      <p>That last one is&nbsp;worth saying plainly, because it&nbsp;is&nbsp;the&nbsp;reason most abandoned photo books get abandoned. Switching editors changes how pleasant the&nbsp;evening is; it&nbsp;does not change that you&nbsp;still have to&nbsp;spend it&nbsp;choosing and&nbsp;cropping two hundred photos.</p>
    </div>''',
    },
    'blog/google-photos-to-photo-book': {
        'why': 'google photobook prices + google photo books price (19 imp, '
               'pos 6.8-7.7), how to order a photo book from google photos '
               '(12, pos 9.8), google photos book print (12, pos 9.3), '
               'photo book from google photos album (13, pos 8.0)',
        'html': '''<div class="quick-answer">
      <h2>How to&nbsp;order a&nbsp;photo book from&nbsp;Google Photos</h2>
      <p><strong>Open Google Photos, choose the&nbsp;album, then use the&nbsp;built-in print store to&nbsp;pick a&nbsp;size and&nbsp;drag your&nbsp;photos into&nbsp;a&nbsp;template.</strong> Google no&nbsp;longer prints the&nbsp;books itself &mdash; the&nbsp;store is&nbsp;run by&nbsp;Fujifilm. Prices are&nbsp;quoted per&nbsp;size and&nbsp;page count rather than as&nbsp;one flat figure, so&nbsp;the&nbsp;total depends on&nbsp;how long your&nbsp;book is; the&nbsp;store shows the&nbsp;current price once you&nbsp;pick a&nbsp;format.</p>
      <p>The&nbsp;part that catches people out is&nbsp;not the&nbsp;ordering, it&nbsp;is&nbsp;the&nbsp;two to&nbsp;six hours of&nbsp;choosing and&nbsp;arranging photos before it. If&nbsp;you&nbsp;would rather skip that, you&nbsp;can send the&nbsp;same album as&nbsp;a&nbsp;share link and&nbsp;have the&nbsp;book designed for&nbsp;you &mdash; $29 for&nbsp;a&nbsp;50-page book, $79 for&nbsp;120&nbsp;pages, printing optional afterwards.</p>
    </div>''',
    },
}

CSS = '''
/* remeet:quick-answer */
.article .quick-answer{background:#F7F4EE;border-left:3px solid #C9A227;border-radius:4px;padding:20px 22px 4px;margin:28px 0}
.article .quick-answer h2{margin-top:0;font-size:1.25rem}
.article .quick-answer table{font-size:.85rem}
.article .quick-answer th{text-align:left}
'''


def path_for(slug):
    return ROOT / slug / 'index.html'


def strip_block(text):
    return re.sub(re.escape(OPEN) + r'.*?' + re.escape(CLOSE) + r'\s*', '', text, flags=re.S)


def insert_after_intro(text, block):
    """Put the block right before the first <h2> of the article body."""
    m = re.search(r'\n(\s*)<h2[\s>]', text)
    if not m:
        return None
    indent = m.group(1)
    payload = f'\n{indent}{OPEN}\n{indent}{block}\n{indent}{CLOSE}\n'
    return text[:m.start()] + payload + text[m.start():]


def apply(dry=False):
    ok = True
    for slug, spec in BLOCKS.items():
        p = path_for(slug)
        if not p.exists():
            print(f'  MISS  {slug} (no such page)')
            ok = False
            continue
        text = strip_block(p.read_text())
        out = insert_after_intro(text, spec['html'])
        if out is None:
            print(f'  FAIL  {slug} (no <h2> to anchor to)')
            ok = False
            continue
        print(f'  {"plan " if dry else "ok   "} {slug}')
        print(f'        targets: {spec["why"]}')
        if not dry:
            p.write_text(out)
    if not dry:
        css = ROOT / 'blog' / 'styles.css'
        s = css.read_text()
        if 'remeet:quick-answer' not in s:
            css.write_text(s.rstrip() + '\n' + CSS)
            print('  css   blog/styles.css')
        else:
            print('  css   already present')
    return ok


def remove():
    for slug in BLOCKS:
        p = path_for(slug)
        if not p.exists():
            continue
        text = p.read_text()
        out = strip_block(text)
        if out != text:
            p.write_text(out)
            print(f'  removed from {slug}')


def check():
    ok = True
    for slug in BLOCKS:
        p = path_for(slug)
        t = p.read_text() if p.exists() else ''
        n = t.count(OPEN)
        state = 'OK' if n == 1 else f'PROBLEM ({n} blocks)'
        if n != 1:
            ok = False
        print(f'  [{state}] {slug}')
    return ok


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if cmd == 'plan':
        sys.exit(0 if apply(dry=True) else 1)
    if cmd == 'apply':
        sys.exit(0 if apply() else 1)
    if cmd == 'remove':
        remove(); sys.exit(0)
    if cmd == 'check':
        sys.exit(0 if check() else 1)
    print(__doc__); sys.exit(2)
