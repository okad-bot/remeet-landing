#!/usr/bin/env python3
"""Show on the page the FAQ questions that only exist in the FAQPage markup.

226 questions across 79 pages are answered in JSON-LD and nowhere a human can read
them.  Google's own rule for FAQPage is that the markup must repeat what is visible
on the page; markup-only Q/A is at best ignored and at worst a reason to distrust
the rest of the page.  The assistants have the same problem from the other side --
they quote text, and there is no text.

This script is the mirror image of add_faq_schema.py (visible FAQ -> markup).  It
copies the answers VERBATIM out of the schema; nothing is rewritten, so the visible
text and the markup agree by construction.

Modes: plan | apply | check   (both take page paths; no paths = every page)
"""
import glob, html, json, re, sys

OPEN, CLOSE = '<!-- remeet:faq-visible -->', '<!-- /remeet:faq-visible -->'
BLOCK = re.compile(re.escape(OPEN) + r'.*?' + re.escape(CLOSE) + r'\n?', re.S)


def text(frag):
    """Visible text of an HTML fragment, entities resolved, runs collapsed."""
    t = re.sub(r'<(script|style)\b[^>]*>.*?</\1>', ' ', frag, flags=re.S | re.I)
    t = re.sub(r'<[^>]+>', ' ', t)
    t = html.unescape(t).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def faq_schema(page):
    """[(question, answer)] out of every FAQPage block on the page."""
    out = []
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            data = json.loads(m)
        except json.JSONDecodeError:
            continue
        for obj in (data if isinstance(data, list) else [data]):
            if not isinstance(obj, dict) or obj.get('@type') != 'FAQPage':
                continue
            for q in obj.get('mainEntity', []):
                name = (q.get('name') or '').strip()
                ans = ((q.get('acceptedAnswer') or {}).get('text') or '').strip()
                if name and ans:
                    out.append((name, ans))
    return out


def dashes(txt):
    """ " - " is a hyphen doing an em dash's job.  Both copies get the same fix, so
    the visible text and the markup stay identical character for character."""
    return txt.replace(' - ', ' \u2014 ')


def ghosts(page, regenerate=False):
    """Schema questions whose text a reader cannot find on the page.  When a block is
    about to be regenerated its own text does not count as visible."""
    visible = text(BLOCK.sub(' ', page) if regenerate else page).lower()
    return [(q, a) for q, a in faq_schema(page) if q.lower() not in visible]


def disagrees(page):
    """Schema answers a reader cannot find on the page.  Google's rule for FAQPage
    is that the markup repeats visible text; this is the half ghosts() misses."""
    visible = text(page).lower()
    return [q for q, a in faq_schema(page) if a.lower() not in visible]


def retypeset(page, qa):
    """Apply the dash fix inside the JSON-LD too, so the two copies still agree."""
    for _, a in qa:
        fixed = dashes(a)
        if fixed != a:
            page = page.replace(a, fixed)
    return page


def section(qa):
    rows = '\n'.join(
        '      <details><summary>' + html.escape(dashes(q), quote=False) +
        '</summary><p>' + html.escape(dashes(a), quote=False) + '</p></details>'
        for q, a in qa)
    return (f'{OPEN}\n'
            '  <section class="section" style="padding:0 24px 24px;max-width:720px;margin:0 auto">\n'
            '    <h2>Frequently asked questions</h2>\n'
            '    <div class="faq-list">\n'
            f'{rows}\n'
            '    </div>\n'
            '  </section>\n'
            f'{CLOSE}\n')


def place(page, block):
    """After the article, before whatever closing section follows it."""
    if BLOCK.search(page):
        return BLOCK.sub(lambda _: block, page, count=1)
    end = page.find('</article>')
    if end != -1:
        nxt = re.compile(r'\n\s*<(?:div|section|aside)\b').search(page, end)
        at = nxt.start() + 1 if nxt else end + len('</article>')
    else:
        foot = re.search(r'\n\s*<footer\b', page)
        if not foot:
            return None
        at = foot.start() + 1
    return page[:at] + block + page[at:]


def files(argv):
    return argv or sorted(glob.glob('**/index.html', recursive=True))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if mode not in ('plan', 'apply', 'check'):
        sys.exit(__doc__)
    pages, changed, stale = files(sys.argv[2:]), 0, []
    for path in pages:
        page = open(path, encoding='utf-8').read()
        missing = ghosts(page, regenerate=mode != 'check')
        if mode == 'check':
            off = disagrees(page)
            if missing or off:
                stale.append((path, len(missing), len(off)))
            continue
        if not missing:
            continue
        block = section(missing)
        out = place(retypeset(page, missing), block)
        if out is None:
            print(f'[skip] {path}: nowhere to put it')
            continue
        if out == page:                      # block already there and up to date
            continue
        changed += 1
        print(f'[{"fix" if mode == "apply" else "plan"}] {path}: {len(missing)} question(s)')
        for q, _ in missing:
            print(f'        {q}')
        if mode == 'apply':
            open(path, 'w', encoding='utf-8').write(out)
    if mode == 'check':
        for path, n, off in stale:
            if n:
                print(f'[stale] {path}: {n} FAQ question(s) only in the markup')
            if off:
                print(f'[drift] {path}: {off} FAQ answer(s) differ from the visible text')
        print(f'{"FAIL" if stale else "OK"}: '
              f'{len(stale)} page(s) where markup and page disagree')
        return 1 if stale else 0
    print(f'{changed} page(s) {"rewritten" if mode == "apply" else "would change"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
