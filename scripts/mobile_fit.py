#!/usr/bin/env python3
"""Keep the pages inside the width of a phone.

Two things pushed content off the right edge of a 390px screen:

1. Runs of &nbsp;  The typographic rule is "a line must not end on a short word", so
   the space after "to", "in", "a" is glued.  Somewhere that turned into gluing EVERY
   space, and a whole sentence became one unbreakable word.  /reviews/ had twenty of
   them, the worst 38 words long -- the quote simply ran off the screen.
2. Wide tables.  A seven-column comparison has no room on a phone.  pages.css handles
   .comparison-table and nothing else; blog/styles.css handles nothing at all.

Modes: plan | apply | check
"""
import glob, re, sys

RUN = re.compile(r'(?:[^\s<>&]+&nbsp;){3,}[^\s<>&]+')


def glue(text):
    """The &nbsp; rule as it is meant to be: after a short word, never twice running."""
    parts = text.split(' ')
    out, glued = parts[0], False
    for w in parts[1:]:
        tail = re.sub(r'\W+$', '', re.split(r'&nbsp;| ', out)[-1])
        if not glued and tail.isalpha() and len(tail) <= 3:
            out, glued = out + '&nbsp;' + w, True
        else:
            out, glued = out + ' ' + w, False
    return out


def unglue(page):
    return RUN.sub(lambda m: glue(m.group(0).replace('&nbsp;', ' ')), page)


CSS_OPEN, CSS_CLOSE = '/* remeet:table-mobile */', '/* /remeet:table-mobile */'
CSS = f"""{CSS_OPEN}
table{{width:100%;border-collapse:collapse;margin:20px 0;font-size:.9rem}}
@media(max-width:600px){{
  table{{display:block;overflow-x:auto;-webkit-overflow-scrolling:touch;font-size:.8rem}}
  table th,table td{{padding:9px 8px;min-width:96px}}
}}
{CSS_CLOSE}"""
CSS_BLOCK = re.compile(re.escape(CSS_OPEN) + r'.*?' + re.escape(CSS_CLOSE), re.S)
SHEETS = ['blog/styles.css', 'pages.css']


def styles(write):
    touched = []
    for path in SHEETS:
        css = open(path, encoding='utf-8').read()
        out = (CSS_BLOCK.sub(lambda _: CSS, css) if CSS_BLOCK.search(css)
               else css.rstrip('\n') + '\n' + CSS + '\n')
        if out != css:
            touched.append(path)
            if write:
                open(path, 'w', encoding='utf-8').write(out)
    return touched


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else 'plan'
    if mode not in ('plan', 'apply', 'check'):
        sys.exit(__doc__)
    changed = []
    for path in sorted(glob.glob('**/*.html', recursive=True)):
        page = open(path, encoding='utf-8').read()
        out = unglue(page)
        if out == page:
            continue
        changed.append((path, len(RUN.findall(page)),
                        max(len(m.split('&nbsp;')) for m in RUN.findall(page))))
        if mode == 'apply':
            open(path, 'w', encoding='utf-8').write(out)
    css = styles(mode == 'apply')

    if mode == 'check':
        for path, n, worst in changed:
            print(f'[nbsp] {path}: {n} run(s), the longest {worst} words that cannot wrap')
        for path in css:
            print(f'[css] {path}: no mobile rule for tables')
        print(f'{"FAIL" if changed or css else "OK"}: '
              f'{len(changed)} page(s) can overflow a phone, {len(css)} sheet(s) without the table rule')
        return 1 if (changed or css) else 0
    for path, n, worst in changed:
        print(f'[{"fix" if mode == "apply" else "plan"}] {path}: {n} run(s), longest {worst} words')
    for path in css:
        print(f'[css] {path}')
    print(f'{len(changed)} page(s), {len(css)} stylesheet(s) '
          f'{"rewritten" if mode == "apply" else "would change"}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
