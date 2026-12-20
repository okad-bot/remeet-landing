#!/usr/bin/env python3
"""Add FAQPage JSON-LD to pages that show a visible FAQ but carry no markup for it.

Google and the AI assistants both read FAQPage: Google for the rich result, the
assistants because a Q/A pair is the cheapest thing in the world for them to quote.
Three pages on remeet.cc answered real questions in plain HTML and told no machine
about it.  Two of them (/design-service, /your-year-in-photos) are exactly where
ChatGPT already sends people.

The answers are NOT rewritten.  The schema repeats, verbatim, what a human reads on
the page -- that is the only form of this markup Google accepts.

Modes: plan | apply | check
"""
import glob, html, json, re, sys

MARK = '<!-- remeet:faqschema -->'

# <h3>Q</h3> <p>A</p><p>A2</p>
H3 = re.compile(r'<h3[^>]*>(?P<q>.*?)</h3>\s*(?P<a>(?:<p[^>]*>.*?</p>\s*)+)', re.S)
# <p><strong>Q</strong><br>A</p>
PS = re.compile(r'<p[^>]*>\s*<strong>(?P<q>.*?)</strong>\s*<br\s*/?>(?P<a>.*?)</p>', re.S)


def text(frag):
    """Visible text of an HTML fragment, with entities resolved and runs collapsed."""
    t = re.sub(r'<[^>]+>', ' ', frag)
    t = html.unescape(t).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', t).strip()


def faq_region(page):
    """Everything from the FAQ heading to the next </div> that closes its section."""
    m = re.search(r'<h2[^>]*>\s*(?:Frequently asked questions|FAQ)\b', page, re.I)
    if not m:
        return None
    rest = page[m.end():]
    # stop at the next h2 so a later section's h3s are not swept in
    nxt = re.search(r'<h2[^>]*>', rest)
    return rest[:nxt.start()] if nxt else rest


def pairs(page):
    region = faq_region(page)
    if region is None:
        return []
    out = []
    for rx in (H3, PS):
        for m in rx.finditer(region):
            q, a = text(m.group('q')), text(m.group('a'))
            if q and a and q.endswith('?'):
                out.append((q, a))
        if out:
            break
    return out


def block(qa):
    doc = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in qa
        ],
    }
    body = json.dumps(doc, indent=2, ensure_ascii=False)
    return f'{MARK}\n<script type="application/ld+json">\n{body}\n</script>\n'


def insert(page, snippet):
    """Put it with the other JSON-LD: right before </head>."""
    i = page.lower().rfind('</head>')
    if i == -1:
        return None
    return page[:i] + snippet + page[i:]


def targets():
    for f in sorted(set(glob.glob('**/index.html', recursive=True))):
        page = open(f).read()
        if MARK in page or '"FAQPage"' in page:
            continue
        qa = pairs(page)
        if qa:
            yield f, page, qa


def main(mode):
    found = list(targets())
    if mode == 'check':
        if found:
            print(f'FAIL: {len(found)} page(s) show an FAQ with no FAQPage markup')
            for f, _, qa in found:
                print(f'  {f} ({len(qa)} Q)')
            return 1
        print('OK: every visible FAQ is marked up')
        return 0

    for f, page, qa in found:
        print(f'\n{f}  ({len(qa)} questions)')
        for q, a in qa:
            print(f'  Q: {q}')
            print(f'  A: {a[:110]}{"..." if len(a) > 110 else ""}')
        if mode == 'apply':
            new = insert(page, block(qa))
            if new is None:
                print('  SKIP: no </head>')
                continue
            open(f, 'w').write(new)
            print('  -> FAQPage added')
    print(f'\n{len(found)} page(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'plan'))
