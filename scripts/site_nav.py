#!/usr/bin/env python3
"""Give every page the same menu the homepage has.

A page outside the homepage used to offer two links: the wordmark and one more.  A
reader who arrived from Google on an article or a landing page had no way to reach
prices, books, reviews or the order button without going to the homepage first and
starting over.  237 pages, all of them entry points, all of them dead ends.

The markup is the homepage header's, with the in-page anchors rewritten to absolute
(#pricing on an article points at nothing; /#pricing points at the homepage).  It is
marker-wrapped so this script can regenerate it after the homepage menu changes.

Modes: plan | apply | check
"""
import glob, re, sys

OPEN, CLOSE = '<!-- remeet:nav -->', '<!-- /remeet:nav -->'
FLOWER = ('<svg class="remeet-flower" width="28" height="28" viewBox="0 0 32 32" fill="none" aria-hidden="true">'
          '<circle cx="16" cy="10" r="5" fill="#C9D2C6" opacity=".9"/>'
          '<circle cx="22" cy="14" r="5" fill="#C9D2C6" opacity=".75"/>'
          '<circle cx="20" cy="21" r="5" fill="#C9D2C6" opacity=".6"/>'
          '<circle cx="12" cy="21" r="5" fill="#C9D2C6" opacity=".75"/>'
          '<circle cx="10" cy="14" r="5" fill="#C9D2C6" opacity=".9"/>'
          '<circle cx="16" cy="16" r="3" fill="#d4a647"/></svg>')
LINKS = [('/#how', 'How it works'), ('/#books', 'Books'), ('/#pricing', 'Prices'),
         ('/reviews/', 'Reviews'), ('/blog/', 'Blog')]

NAV = (f'{OPEN}\n'
       '<header class="nav">\n'
       f'  <a class="brand" href="/" aria-label="ReMeet home">{FLOWER}<span><i>Re</i>Meet</span></a>\n'
       '  <nav class="nav-menu">\n'
       + ''.join(f'    <a class="hide-m" href="{href}">{label}</a>\n' for href, label in LINKS) +
       '    <a class="navcta" href="/#pricing">Order book</a>\n'
       '  </nav>\n'
       '</header>\n'
       f'{CLOSE}')

# the old header, in each of the shapes the pages actually use
OLD = re.compile(r'<(?P<t>header|nav) class="nav">\s*<a class="brand".*?</(?P=t)>', re.S)
BLOCK = re.compile(re.escape(OPEN) + r'.*?' + re.escape(CLOSE), re.S)

CSS_OPEN, CSS_CLOSE = '/* remeet:nav-menu */', '/* /remeet:nav-menu */'
CSS = f"""{CSS_OPEN}
.nav .brand{{display:inline-flex;align-items:center;gap:8px;font-size:30px}}
.remeet-flower{{flex-shrink:0}}
.nav-menu{{display:flex;align-items:center;gap:28px;font-size:15px}}
.nav-menu a{{color:var(--ink);text-decoration:none}}
.nav-menu a:hover{{color:var(--olive)}}
.navcta{{background:var(--ink);color:var(--cream)!important;text-decoration:none;font-weight:600;padding:10px 16px;white-space:nowrap}}
.navcta:hover{{background:var(--olive)}}
@media(max-width:820px){{.hide-m{{display:none!important}}.navcta{{padding:8px 12px!important;font-size:14px}}}}
{CSS_CLOSE}"""
CSS_BLOCK = re.compile(re.escape(CSS_OPEN) + r'.*?' + re.escape(CSS_CLOSE), re.S)
# every stylesheet these pages load, plus the one page that carries its CSS inline
SHEETS = ['blog/styles.css', 'pages.css']
INLINE = ['blog/what-we-handle/index.html']


def pages():
    """Every page that carries the shared header.  The homepage owns the original, and
    a redirect stub has no chrome at all; both stay out of it."""
    out = []
    for f in sorted(glob.glob('**/index.html', recursive=True)):
        if f == 'index.html':
            continue
        page = open(f, encoding='utf-8').read()
        if 'http-equiv="refresh"' in page:
            continue
        if OLD.search(page) or BLOCK.search(page):
            out.append(f)
    return out


def nav(page):
    """The page with the homepage menu in place of whatever header it had.  pages()
    only yields pages one of these two patterns matches."""
    rx = BLOCK if BLOCK.search(page) else OLD
    return rx.sub(lambda _: NAV, page, count=1)


def styles(write):
    """Make sure the rules the menu needs are in every sheet a blog page loads."""
    touched = []
    for path in SHEETS:
        css = open(path, encoding='utf-8').read()
        out = CSS_BLOCK.sub(lambda _: CSS, css) if CSS_BLOCK.search(css) else css.rstrip('\n') + '\n' + CSS + '\n'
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


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if mode not in ('plan', 'apply', 'check'):
        sys.exit(__doc__)
    changed = []
    for path in pages():
        page = open(path, encoding='utf-8').read()
        out = nav(page)
        if out == page:
            continue
        changed.append(path)
        if mode == 'apply':
            open(path, 'w', encoding='utf-8').write(out)
    css = styles(mode == 'apply')

    if mode == 'check':
        print(f'{"FAIL" if changed or css else "OK"}: '
              f'{len(changed)} page(s) and {len(css)} sheet(s) out of date')
        return 1 if (changed or css) else 0
    for path in changed:
        print(f'[{"fix" if mode == "apply" else "plan"}] {path}')
    for path in css:
        print(f'[css] {path}')
    print(f'{len(changed)} page(s), {len(css)} stylesheet(s) '
          f'{"rewritten" if mode == "apply" else "would change"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
