#!/usr/bin/env python3
"""Strip the Christmas deadline messaging from the site.

The dates are all in the past. A site that still says "Order by Dec 1 for
Christmas delivery" in late December reads as abandoned, and the claim is
simply false -- we cannot deliver by a date that has gone.

This removes URGENCY only. It deliberately does NOT touch:
  - the seven Christmas articles and landing pages (they rank, and they are
    worth the same again next November),
  - the footer "Occasions" nav link to /christmas-photo-book/,
  - the word Christmas where it describes an occasion rather than a deadline
    ("a photo book gift for Christmas and birthdays").

FAQ entries are removed from the visible HTML and from the FAQPage JSON-LD
together, because Google requires the two to match.

Modes: plan | apply | check
"""
import difflib
import glob, html, json, re, sys

# --- things that are removed whole -------------------------------------------

BANNER = re.compile(r'\s*<div class="xmas-bar">.*?</div>', re.S)

# a <div class="section"> whose heading is "Get it before Christmas"
GET_IT = re.compile(
    r'\s*<div class="section">\s*<h2>Get it(?:&nbsp;| )before Christmas</h2>.*?</div>', re.S)

# the "Christmas deadlines for 2026" heading, its intro and its table
DEADLINE_TABLE = re.compile(
    r'\s*<h2>Christmas deadlines[^<]*</h2>.*?</table>\s*(?:<p>Missed the print deadline.*?</p>)?', re.S)

# a standalone paragraph that is nothing but the deadline notice
DEADLINE_P = re.compile(
    r'\s*<p>\s*(?:<strong>)?\s*Christmas 2026:.*?</p>', re.S)

TOO_LATE_BLOCK = re.compile(
    r'\s*<div[^>]*>\s*Too late for Christmas\?.*?</div>', re.S)

WHOLE = [('баннер «Order by Dec 1»', BANNER),
         ('секция «Get it before Christmas»', GET_IT),
         ('таблица рождественских дедлайнов', DEADLINE_TABLE),
         ('абзац «Christmas 2026: Order by…»', DEADLINE_P),
         ('блок «Too late for Christmas?»', TOO_LATE_BLOCK)]

# --- FAQ pairs ---------------------------------------------------------------
#
# Two different problems, two different fixes.
#
# 1. The question itself is about the deadline ("When is the last day to order
#    for Christmas?"). The whole pair goes.
# 2. The question is evergreen ("How long does shipping take to Canada?") but
#    its answer ends with a stale Christmas date. Only that sentence goes --
#    deleting the FAQ would throw away a useful answer.
#
# Either way the visible HTML and the FAQPage JSON-LD are changed together,
# because Google requires them to match.

# A question is dropped only when the question ITSELF is about the Christmas
# cut-off. "When should I order for Father's Day?" stays -- Olga asked to drop
# Christmas, not every seasonal FAQ on the site.
QUESTION_STALE = re.compile(
    r'(christmas|december\s*\d|xmas)', re.I)
QUESTION_IS_TIMING = re.compile(
    r'(deadline|last day|latest I can|when should I order|how late|'
    r'(get|arrive|order|deliver).{0,30}\b(by|before|in time)\b)', re.I)

# one sentence promising a date that has passed
SENTENCE_STALE = re.compile(
    r'[^.!?]*\b(?:order(?:ed)? by|by)\s+(?:december|dec\.?)\s*\d{1,2}[^.!?]*[.!?]\s*'
    r'|[^.!?]*\bbefore christmas\b[^.!?]*[.!?]\s*'
    r'|[^.!?]*\bin time for christmas\b[^.!?]*[.!?]\s*'
    r'|[^.!?]*\bchristmas 2026\b[^.!?]*[.!?]\s*', re.I)


def norm(s):
    """Visible text of a fragment: entities resolved, nbsp and runs collapsed."""
    s = re.sub(r'<[^>]+>', ' ', s)
    s = html.unescape(s).replace('\xa0', ' ')
    s = s.replace('\u2019', "'").replace('\u2018', "'")
    return re.sub(r'\s+', ' ', s).strip()


def same_question(a, b):
    """Exact on visible text, else a close match.

    The schema and the page have drifted apart on some pages -- the markup says
    "Can a printed photo book arrive by Christmas in Canada?" where the page
    says "Can a printed book ...". That is a pre-existing mismatch, not a reason
    to leave a false date live.
    """
    a, b = norm(a), norm(b)
    if a == b:
        return 'exact'
    if difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= 0.85:
        return 'fuzzy'
    return None


def scrub_answer(text):
    """Drop stale sentences from an answer; return None if nothing is left."""
    out = SENTENCE_STALE.sub('', text).strip()
    return out if len(out) >= 20 else None


def plan_faq(page):
    """Decide, per question, whether to drop the pair or scrub its answer."""
    drop, scrub = [], {}
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        try:
            doc = json.loads(m.group(1))
        except Exception:
            continue
        stack = [doc]
        while stack:
            n = stack.pop()
            if isinstance(n, dict):
                if n.get('@type') == 'FAQPage' and isinstance(n.get('mainEntity'), list):
                    for q in n['mainEntity']:
                        name = q.get('name', '')
                        ans = (q.get('acceptedAnswer') or {}).get('text', '')
                        if QUESTION_STALE.search(name) and QUESTION_IS_TIMING.search(name):
                            drop.append(name)
                        elif SENTENCE_STALE.search(ans):
                            new = scrub_answer(ans)
                            if new and new != ans:
                                scrub[name] = (ans, new)
                stack.extend(n.values())
            elif isinstance(n, list):
                stack.extend(n)
    return drop, scrub


def apply_jsonld(page, drop, scrub):
    def fix(m):
        try:
            doc = json.loads(m.group(1))
        except Exception:
            return m.group(0)
        hit = [False]

        def walk(n):
            if isinstance(n, dict):
                if n.get('@type') == 'FAQPage' and isinstance(n.get('mainEntity'), list):
                    keep = []
                    for q in n['mainEntity']:
                        name = q.get('name', '')
                        if name in drop:
                            hit[0] = True
                            continue
                        if name in scrub:
                            q['acceptedAnswer']['text'] = scrub[name][1]
                            hit[0] = True
                        keep.append(q)
                    n['mainEntity'] = keep
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)

        walk(doc)
        if not hit[0]:
            return m.group(0)
        return ('<script type="application/ld+json">\n'
                + json.dumps(doc, indent=2, ensure_ascii=False) + '\n</script>')

    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', fix, page, flags=re.S)


def apply_html(page, drop, scrub):
    """Match headings by their visible text, not by raw bytes."""
    done_drop, done_scrub = [], []

    # shape A: <h3>Q</h3> followed by one or more <p>
    def pairs_h3(p):
        for m in re.finditer(r'<h3[^>]*>(.*?)</h3>((?:\s*<p[^>]*>.*?</p>)+)', p, re.S):
            yield m

    for want in list(drop):
        for m in pairs_h3(page):
            if same_question(m.group(1), want):
                page = page[:m.start()].rstrip() + '\n' + page[m.end():]
                done_drop.append(want)
                break
    for want, (old, new) in scrub.items():
        for m in pairs_h3(page):
            if not same_question(m.group(1), want):
                continue
            body = m.group(2)
            fixed = SENTENCE_STALE.sub('', body)
            fixed = re.sub(r'<p[^>]*>\s*</p>', '', fixed)
            if fixed != body:
                page = page[:m.start(2)] + fixed + page[m.end(2):]
                done_scrub.append(want)
            break

    # shape C: <details><summary>Q</summary> body </details>
    def pairs_det(p):
        return re.finditer(r'<details[^>]*>\s*<summary[^>]*>(.*?)</summary>(.*?)</details>', p, re.S)

    for want in list(drop):
        if want in done_drop:
            continue
        for m in pairs_det(page):
            if same_question(m.group(1), want):
                page = page[:m.start()].rstrip() + '\n' + page[m.end():]
                done_drop.append(want)
                break
    for want, (old_a, new_a) in scrub.items():
        if want in done_scrub:
            continue
        for m in pairs_det(page):
            if not same_question(m.group(1), want):
                continue
            body = m.group(2)
            fixed = SENTENCE_STALE.sub('', body)
            fixed = re.sub(r'<p[^>]*>\s*</p>', '', fixed)
            if fixed != body:
                page = page[:m.start(2)] + fixed + page[m.end(2):]
                done_scrub.append(want)
            break

    # shape B: <p><strong>Q</strong><br>A</p>
    for want in list(drop):
        if want in done_drop:
            continue
        for m in re.finditer(r'<p[^>]*>\s*<strong>(.*?)</strong>.*?</p>', page, re.S):
            if same_question(m.group(1), want):
                page = page[:m.start()].rstrip() + '\n' + page[m.end():]
                done_drop.append(want)
                break
    return page, done_drop, done_scrub


# --- stale sentences anywhere else: prose, meta descriptions, JSON-LD text ----

# &nbsp; is a space to a reader, so the sentence matcher has to see it that way
NBSP = r'(?:&nbsp;|\s)'
PROSE_STALE = re.compile(
    r'[^.!?<>]*?\bOrder(?:ed)?' + NBSP + r'+by' + NBSP + r'+(?:December|Dec\.?)' + NBSP + r'*\d{1,2}\b[^.!?<>]*[.!?]'
    # "Christmas 2026" only counts when the sentence is about ordering -- the
    # same words appear in a dedication example ("For Grandma, ... Christmas 2026")
    r'|[^.!?<>]*?\bChristmas' + NBSP + r'*2026[:,]?[^.!?<>]*?\border[^.!?<>]*[.!?]'
    r'|[^.!?<>]*?\bfor' + NBSP + r'+Christmas' + NBSP + r'+delivery\b[^.!?<>]*[.!?]?',
    re.I)


def scrub_prose(page):
    """Remove sentences that promise a date that has gone, wherever they sit."""
    hits = []

    def cut(text):
        out = PROSE_STALE.sub('', text)
        out = re.sub(r'\s{2,}', ' ', out).strip()
        return out

    # 1. visible <p> and <li>
    def fix_tag(m):
        inner = m.group(2)
        if not PROSE_STALE.search(inner):
            return m.group(0)
        new_inner = cut(inner)
        plain = re.sub(r'<[^>]+>', '', new_inner).replace('&nbsp;', ' ').strip()
        for g in PROSE_STALE.findall(inner):
            pass
        for mm in PROSE_STALE.finditer(inner):
            hits.append(re.sub(r'<[^>]+>', '', mm.group(0))[:95])
        if len(plain) < 12:
            return ''  # the whole paragraph was the notice
        return m.group(1) + new_inner + m.group(3)

    page = re.sub(r'(<(?:p|li)\b[^>]*>)(.*?)(</(?:p|li)>)', fix_tag, page, flags=re.S)

    # 2. meta descriptions
    def fix_meta(m):
        val = m.group(2)
        if not PROSE_STALE.search(val):
            return m.group(0)
        for mm in PROSE_STALE.finditer(val):
            hits.append('meta: ' + mm.group(0)[:85])
        return m.group(1) + cut(val) + m.group(3)

    page = re.sub(r'(<meta[^>]*?content=")([^"]*)(")', fix_meta, page)

    # 3. description strings inside JSON-LD
    def fix_ld(m):
        try:
            doc = json.loads(m.group(1))
        except Exception:
            return m.group(0)
        touched = [False]

        def walk(n):
            if isinstance(n, dict):
                for k, v in list(n.items()):
                    if isinstance(v, str) and PROSE_STALE.search(v):
                        n[k] = cut(v)
                        touched[0] = True
                        for mm in PROSE_STALE.finditer(v):
                            hits.append(f'json-ld {k}: ' + mm.group(0)[:80])
                    else:
                        walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)

        walk(doc)
        if not touched[0]:
            return m.group(0)
        return ('<script type="application/ld+json">\n'
                + json.dumps(doc, indent=2, ensure_ascii=False) + '\n</script>')

    page = re.sub(r'<script type="application/ld\+json">(.*?)</script>', fix_ld, page, flags=re.S)
    return page, hits


def process(path, apply_it):
    page = open(path, encoding='utf-8').read()
    orig = page
    notes = []
    for label, rx in WHOLE:
        page, n = rx.subn('', page)
        if n:
            notes.append(f'{label} ×{n}')
    drop, scrub = plan_faq(page)
    if drop or scrub:
        page = apply_jsonld(page, drop, scrub)
        page, done_drop, done_scrub = apply_html(page, drop, scrub)
        missed = [q for q in drop if q not in done_drop] + \
                 [q for q in scrub if q not in done_scrub]
        visible = norm(re.sub(r'<script.*?</script>', '', page, flags=re.S))
        hard, schema_only = [], []
        for q in missed:
            # was this question ever on the page, or does it live only in markup?
            probe = ' '.join(norm(q).split()[-4:])
            (schema_only if probe.lower() not in visible.lower() else hard).append(q)
        if hard:
            # schema and page must never disagree: refuse rather than half-do it
            return ['ПРОПУСК: виден на странице, но не найден — '
                    + '; '.join(m[:70] for m in hard)]
        for q in schema_only:
            notes.append(f'FAQ был ТОЛЬКО в разметке, на странице его нет: {q[:70]}')
        for q in done_drop:
            notes.append(f'FAQ удалён целиком: {q[:80]}')
        for q in done_scrub:
            notes.append(f'FAQ — вычищена фраза с датой: {q[:80]}')
    page, prose = scrub_prose(page)
    for t in prose:
        notes.append(f'фраза с датой убрана: {re.sub(chr(92)+"s+", " ", t).strip()}')
    if page == orig:
        return None
    # never ship broken JSON-LD
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
        json.loads(m.group(1))
    if apply_it:
        open(path, 'w', encoding='utf-8').write(page)
    return notes


def main(mode):
    files = sorted(glob.glob('**/index.html', recursive=True))
    touched = 0
    for f in files:
        notes = process(f, apply_it=(mode == 'apply'))
        if notes:
            touched += 1
            print(f'\n{f}')
            for n in notes:
                print(f'  - {n}')
    print(f'\nстраниц затронуто: {touched}')
    if mode == 'check':
        left = [f for f in files
                if re.search(r'Order by[^<]{0,40}(Dec|December)|Christmas 2026:|xmas-bar|'
                             r'Too late for Christmas|Christmas deadlines', open(f).read(), re.I)]
        if left:
            print('ОСТАЛОСЬ:', *left, sep='\n  ')
            return 1
        print('OK: дедлайнов про Рождество не осталось')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'plan'))
