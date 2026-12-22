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


def loose(txt):
    """For comparison only: a link inside a sentence ("an <a>iCloud link</a>, a ...")
    leaves a space before the comma once the tags are gone.  That is the extractor's
    artefact, not a difference in the text."""
    return re.sub(r'\s+([,.;:!?)])', r'\1', re.sub(r'([(])\s+', r'\1', txt.lower()))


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
    visible = loose(text(BLOCK.sub(' ', page) if regenerate else page))
    return [(q, a) for q, a in faq_schema(page) if loose(q) not in visible]


def disagrees(page):
    """Schema answers a reader cannot find on the page.  Google's rule for FAQPage
    is that the markup repeats visible text; this is the half ghosts() misses."""
    visible = loose(text(page))
    return [q for q, a in faq_schema(page) if loose(a) not in visible]


def retypeset(page, qa):
    """Apply the dash fix inside the JSON-LD too, so the two copies still agree."""
    for _, a in qa:
        fixed = dashes(a)
        if fixed != a:
            page = page.replace(a, fixed)
    return page


HEADING = re.compile(r'<h2[^>]*>\s*(?:Frequently asked questions|FAQ)\b', re.I)


def rows(qa, indent):
    return '\n'.join(
        indent + '<details><summary>' + html.escape(dashes(q), quote=False) +
        '</summary><p>' + html.escape(dashes(a), quote=False) + '</p></details>'
        for q, a in qa)


def section(qa):
    """A whole FAQ section, for a page that has none."""
    return (f'{OPEN}\n'
            '  <section class="section" style="padding:0 24px 24px;max-width:720px;margin:0 auto">\n'
            '    <h2>Frequently asked questions</h2>\n'
            '    <div class="faq-list">\n'
            f'{rows(qa, "      ")}\n'
            '    </div>\n'
            '  </section>\n'
            f'{CLOSE}\n')


def append(page, qa):
    """A page that already shows an FAQ gets the missing questions added to it, not a
    second section with a second heading."""
    page = BLOCK.sub('', page)                 # drop the previous round's rows first
    head = HEADING.search(page)
    if not head:
        return None
    region = page[head.end():]
    stop = re.search(r'<h2[^>]*>', region)
    last = None
    for m in re.finditer(r'</details>', region[:stop.start() if stop else len(region)]):
        last = m
    at = head.end() + (last.end() if last else region.index('>') + 1)
    return page[:at] + f'\n{OPEN}\n' + rows(qa, '      ') + f'\n{CLOSE}' + page[at:]


def place(page, block):
    """After the article, before whatever closing section follows it."""
    if BLOCK.search(page):
        return BLOCK.sub(lambda _: block, page, count=1)
    end = page.find('</article>')
    if end != -1:
        nxt = re.compile(r'\n\s*<(?:div|section|aside)\b').search(page, end)
        at = nxt.start() + 1 if nxt else end + len('</article>')
    else:
        # no <article>: fall back to the footer, the badge strip, or the end of the body
        tail = re.search(r'\n\s*<footer\b', page) or \
               re.search(r'\n\s*<div class="featured-on"', page) or \
               re.search(r'\n?\s*</body>', page)
        if not tail:
            return None
        at = tail.start() + 1
    return page[:at] + block + page[at:]


CSS_OPEN, CSS_CLOSE = '/* remeet:faq-list */', '/* /remeet:faq-list */'
CSS = f"""{CSS_OPEN}
.faq-list details{{border-bottom:1px solid var(--line);padding:18px 0}}
.faq-list summary{{cursor:pointer;list-style:none;font-family:"Instrument Serif",Georgia,serif;font-size:1.22rem}}
.faq-list summary::-webkit-details-marker{{display:none}}
.faq-list summary:after{{content:"+";float:right}}
.faq-list details[open] summary:after{{content:"\u2013"}}
.faq-list p{{color:#687068}}
@media(max-width:700px){{.faq-list summary{{font-size:1.05rem}}}}
{CSS_CLOSE}"""
CSS_BLOCK = re.compile(re.escape(CSS_OPEN) + r'.*?' + re.escape(CSS_CLOSE), re.S)
# the sheets these pages load.  .faq-list is styled in the root styles.css, which none
# of them load -- without this the questions render as bare browser <details>.
SHEETS = ['blog/styles.css', 'pages.css']
INLINE = ['blog/what-we-handle/index.html']


def styles(write):
    """Put the FAQ rules in every sheet a page with a visible FAQ loads."""
    touched = []
    for path in SHEETS:
        css = open(path, encoding='utf-8').read()
        out = (CSS_BLOCK.sub(lambda _: CSS, css) if CSS_BLOCK.search(css)
               else css.rstrip('\n') + '\n' + CSS + '\n')
        if out != css:
            touched.append(path)
            if write:
                open(path, 'w', encoding='utf-8').write(out)
    for path in INLINE:                       # its stylesheet is a <style> tag
        page = open(path, encoding='utf-8').read()
        if CSS_BLOCK.search(page):
            out = CSS_BLOCK.sub(lambda _: CSS, page)
        else:
            i = page.find('</style>')
            out = page[:i] + CSS + '\n' + page[i:] if i != -1 else page
        if out != page:
            touched.append(path + ' (inline)')
            if write:
                open(path, 'w', encoding='utf-8').write(out)
    return touched


def files(argv):
    return argv or sorted(glob.glob('**/index.html', recursive=True))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if mode not in ('plan', 'apply', 'check'):
        sys.exit(__doc__)
    pages, changed, stale = files(sys.argv[2:]), 0, []
    css = styles(mode == 'apply')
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
        fixed = retypeset(page, missing)
        out = append(fixed, missing) if HEADING.search(BLOCK.sub(' ', fixed)) \
            else place(fixed, section(missing))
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
        for path in css:
            print(f'[css] {path}: FAQ styling missing')
        print(f'{"FAIL" if stale or css else "OK"}: '
              f'{len(stale)} page(s) where markup and page disagree, '
              f'{len(css)} sheet(s) without the FAQ styling')
        return 1 if (stale or css) else 0
    for path in css:
        print(f'[css] {path}')
    print(f'{changed} page(s), {len(css)} stylesheet(s) '
          f'{"rewritten" if mode == "apply" else "would change"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
