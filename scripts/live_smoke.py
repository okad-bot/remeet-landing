#!/usr/bin/env python3
"""End-to-end check of the money path on the live site.

Three things can quietly break between a deploy and a customer's money
arriving, and none of them show up in the jsdom suites:

  1. the deploy never landed, so remeet.cc serves older files than the repo
  2. a Stripe payment link is archived, repriced, or redirects somewhere else
  3. an integration host stops being reachable from the internet

Number 3 is how the Stripe webhook went dark on 16 Dec 2026: okad.cc's
nameservers moved to Afternic parking, so /api/* answered 404 to everyone
while the service on the box kept running happily and systemd kept calling
it active. Checking the port, or even the service, would not have caught it.
The check has to come from outside. The integrations have since moved to
app.reelpilot.co, a hostname the box actually owns, but nothing about that
makes the check unnecessary: a cert that fails to renew or a DNS change does
the same damage to any host.

  python3 scripts/live_smoke.py              # read-only, safe to run on a cron
  python3 scripts/live_smoke.py --leads      # also send one test lead of each
                                             # kind and delete it again

--leads writes to the live Leads sheet with test=1, verifies each row landed
with the right Status and Notes, then deletes exactly those rows, re-reading
the id cell right before each delete so a real lead can never be hit.

Needs STRIPE_SECRET_KEY (from ~/.config/okad/telegram.env) for the link
checks and the gdrive3 refresh token for --leads. Each group is skipped,
loudly, when its credentials are missing. Exit code 1 if anything failed.
"""
import argparse
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = 'https://remeet.cc'
AWS_IP = '54.203.156.186'
SHEET = '1mJALLjzs8gEo_innXnnjlUkbnQ5eBKMbQCqTbu3pbWE'
LEADS_TAB = 'Leads'
TIMEOUT = 30

# Every inbound integration that lives behind app.reelpilot.co, with the status
# its handler answers a GET with. A GET is not a valid call on any of them, so
# the refusal is the proof: it has to come from the handler. Anything under
# /api/ that nginx does not route to a handler falls through to the reelfolio
# app, which answers 404 - so a 404 here means the request never reached the
# handler at all, which is exactly the failure of 16 Dec.
API_HOST = 'app.reelpilot.co'
API_PATHS = {
    '/api/remeet-webhook/': 405,
    '/api/remeet-form/submit': 501,
    '/api/canvas-form/submit': 501,
    '/api/outrank-webhook/': 200,
    '/api/unsubscribe/': 405,
}

results = []


def check(label, passed, detail=''):
    results.append((label, bool(passed)))
    print(('  PASS  ' if passed else '  FAIL  ') + label + (f'   <<< {detail}' if detail and not passed else
                                                           (f'   {detail}' if detail else '')))
    return bool(passed)


def note(text):
    print(f'  ....  {text}')


def get(url, method='GET', data=None, headers=None, timeout=TIMEOUT):
    req = urllib.request.Request(url, data=data, method=method,
                                 headers=headers or {'User-Agent': 'remeet-live-smoke'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return f'error: {type(e).__name__}: {e}', b''


def load_env_file(path):
    out = {}
    p = pathlib.Path(path).expanduser()
    if p.exists():
        for line in p.read_text().splitlines():
            m = re.match(r'\s*([A-Z_][A-Z0-9_]*)=(.*)', line)
            if m:
                out[m.group(1)] = m.group(2).strip().strip('"\'')
    return out


# ---------------------------------------------------------------- 1. deploy

def check_deploy():
    print('\n=== 1. the deploy actually landed ===')
    for name in ('index.html', 'home2.js', 'order.js'):
        local = (ROOT / name)
        if not local.exists():
            check(f'{name} exists in the repo', False)
            continue
        status, body = get(f'{SITE}/{name}' if name != 'index.html' else f'{SITE}/')
        want = local.read_bytes()
        check(f'{name} served and byte-identical to the repo',
              status == 200 and body == want,
              f'http={status} live={len(body)}B repo={len(want)}B')
    # the cache tag must move with the file, or returning visitors keep the old JS
    html = (ROOT / 'index.html').read_text(errors='ignore')
    tags = re.findall(r'(?:home2|order)\.js\?v=([0-9a-z]+)', html)
    check('home2.js and order.js are requested with a cache version', len(tags) >= 2, tags)


# ---------------------------------------------------------------- 2. Stripe

def stripe_links():
    """The 12 payment links the homepage actually uses, from home2.js."""
    js = (ROOT / 'home2.js').read_text(errors='ignore')
    block = re.search(r'links:\s*\{(.*?)\n\s*\}', js, re.S)
    if not block:
        return {}
    return dict(re.findall(r"(\w+):\s*'(https://buy\.stripe\.com/[A-Za-z0-9]+)'", block.group(1)))


def expected_totals():
    js = (ROOT / 'home2.js').read_text(errors='ignore')
    m = re.search(r'prices:\s*\{([^}]*)\}', js)
    p = dict((k, int(v)) for k, v in re.findall(r'(\w+):\s*(\d+)', m.group(1))) if m else {}
    out = {}
    for base in ('small', 'pdf', 'huge'):
        if base not in p:
            continue
        for picks in (0, 1):
            for fx in (0, 1):
                key = base + ('_picks' if picks else '') + ('_fx' if fx else '')
                out[key] = p[base] + picks * p.get('picks', 0) + fx * p.get('fx', 0)
    return out


def check_stripe(key):
    print('\n=== 2. Stripe payment links ===')
    links, totals = stripe_links(), expected_totals()
    check('home2.js carries all 12 combinations', len(links) == 12, sorted(links))
    if not key:
        note('STRIPE_SECRET_KEY not set, skipping the live price check')
        return
    def api(path, **q):
        url = 'https://api.stripe.com/v1/' + path + ('?' + urllib.parse.urlencode(q) if q else '')
        status, body = get(url, headers={'Authorization': 'Bearer ' + key,
                                         'User-Agent': 'remeet-live-smoke'}, timeout=60)
        return json.loads(body or b'{}')
    by_url = {}
    more, start = True, None
    while more:
        page = api('payment_links', limit=100, **({'starting_after': start} if start else {}))
        for pl in page['data']:
            by_url[pl['url']] = pl
        more, start = page.get('has_more'), page['data'][-1]['id'] if page['data'] else None
    for key_name in sorted(links):
        url, want = links[key_name], totals.get(key_name)
        pl = by_url.get(url)
        if not pl:
            check(f'{key_name}: link exists on the Stripe account', False, url)
            continue
        li = api(f"payment_links/{pl['id']}/line_items", limit=10)['data']
        amount = sum((x['amount_total'] or 0) for x in li) / 100
        redirect = ((pl.get('after_completion') or {}).get('redirect') or {}).get('url', '')
        ok = (pl['active'] and want is not None and abs(amount - want) < 0.005
              and pl['currency'] == 'usd' and redirect.startswith(SITE))
        check(f'{key_name}: ${want} active, in usd, redirects to the site', ok,
              f"stripe=${amount:.2f} {pl['currency']} active={pl['active']} redirect={redirect}")


def check_stripe_webhook(key):
    print('\n=== 3. the Stripe webhook can actually be delivered ===')
    if not key:
        note('STRIPE_SECRET_KEY not set, skipping')
        return
    status, body = get('https://api.stripe.com/v1/webhook_endpoints?limit=20',
                       headers={'Authorization': 'Bearer ' + key, 'User-Agent': 'remeet-live-smoke'})
    data = json.loads(body or b'{}').get('data', [])
    enabled = [e for e in data if e.get('status') == 'enabled']
    check('exactly one webhook endpoint is enabled in Stripe', len(enabled) == 1,
          [(e['status'], e['url']) for e in data])
    for e in enabled:
        # A GET is not a valid webhook call, so the handler will refuse it. What
        # matters is that the refusal comes from the handler and not a 404 from
        # whatever else might be answering for that hostname now.
        st, _ = get(e['url'])
        check(f"the enabled endpoint is reachable: {e['url']}",
              isinstance(st, int) and st != 404,
              f'GET -> {st} (404 means nothing is routing this path to the box)')


# --------------------------------------------------- 4. integration routing

def check_api_host():
    print(f'\n=== 4. the integrations on {API_HOST} ===')
    try:
        ips = sorted({ai[4][0] for ai in socket.getaddrinfo(API_HOST, 443, proto=socket.IPPROTO_TCP)})
    except Exception as e:
        check(f'{API_HOST} resolves', False, str(e)[:120])
        return
    check(f'{API_HOST} still points at the box that serves /api', AWS_IP in ips,
          f'resolves to {ips}')
    for path, want in API_PATHS.items():
        st, _ = get(f'https://{API_HOST}' + path)
        check(f'{path} reaches the handler', st == want,
              f'GET -> {st}, expected {want} (404 means nothing is routing this path to the box)')


# ----------------------------------------------------------- 5. leads

def sheets_token():
    base = pathlib.Path.home() / '.config/gdrive3/accounts/olga@okad.agency'
    sec, tok = base / 'secret.json', base / 'tokens.json'
    if not (sec.exists() and tok.exists()):
        return None
    s = json.loads(sec.read_text()); s = s.get('installed', s)
    t = json.loads(tok.read_text())
    d = urllib.parse.urlencode({'client_id': s['client_id'], 'client_secret': s['client_secret'],
                                'refresh_token': t['refresh_token'], 'grant_type': 'refresh_token'}).encode()
    status, body = get('https://oauth2.googleapis.com/token', method='POST', data=d,
                       headers={'Content-Type': 'application/x-www-form-urlencoded'})
    return json.loads(body or b'{}').get('access_token')


def sheet_call(token, method, path, body=None):
    status, raw = get('https://sheets.googleapis.com/v4/spreadsheets/' + path, method=method,
                      data=json.dumps(body).encode() if body is not None else None,
                      headers={'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'},
                      timeout=60)
    return json.loads(raw or b'{}')


def endpoint():
    js = (ROOT / 'order.js').read_text(errors='ignore')
    m = re.search(r"endpoint:\s*'([^']+)'", js)
    return m.group(1) if m else None


LEAD_CASES = [
    ('order, checkout started', 'Checkout started', '',
     dict(action='order', format='huge+I-pick-photos+photo-fixes', total=158, link='stripe',
          picks=1, fx=1, style='', custom='')),
    ('free spread, inline form', 'FREE SPREAD: send within 24h', '',
     dict(action='free_spread', source='free_spread', notes='')),
    ('free spread, desktop popup', 'FREE SPREAD: send within 24h', 'from the exit popup',
     dict(action='free_spread', source='popup', notes='from the exit popup')),
    ('free spread, phone popup', 'FREE SPREAD: send within 24h', 'from the phone popup',
     dict(action='free_spread', source='popup', notes='from the phone popup')),
]


def check_leads():
    print('\n=== 5. leads reach the sheet (writes, then cleans up) ===')
    ep = endpoint()
    if not check('the lead endpoint is configured in order.js', bool(ep)):
        return
    token = sheets_token()
    if not token:
        note('no gdrive3 refresh token, cannot verify or clean up: not sending anything')
        return

    stamp = str(int(time.time()))
    sent = []
    for i, (label, want_status, want_notes, extra) in enumerate(LEAD_CASES):
        p = dict(album='', who='', page=f'{SITE}/', test=1,
                 utm_source='', utm_medium='', utm_campaign='', utm_content='')
        p.update(extra)
        p['id'] = f'smoke{stamp}-{i}'
        p.setdefault('email', f'smoke-{i}@example.com')
        st, body = get(ep, method='POST', data=json.dumps(p).encode(),
                       headers={'Content-Type': 'text/plain;charset=utf-8'}, timeout=60)
        text = (body or b'').decode('utf-8', 'replace')
        if check(f'{label}: accepted by the endpoint', st == 200 and '"ok"' in text, f'http={st} {text[:70]}'):
            sent.append((p['id'], label, want_status, want_notes))

    if not sent:
        return
    rows = sheet_call(token, 'GET', f'{SHEET}/values/{LEADS_TAB}!A1:ZZ').get('values', [])
    if not rows:
        check('the Leads sheet can be read back', False)
        return
    hdr = rows[0]
    col = lambda r, name: r[hdr.index(name)] if name in hdr and len(r) > hdr.index(name) else ''
    placed = {}
    for n, r in enumerate(rows[1:], start=2):
        if len(r) > 1 and r[1] in {s[0] for s in sent}:
            placed[r[1]] = (n, r)
    for lead_id, label, want_status, want_notes in sent:
        if lead_id not in placed:
            check(f'{label}: row landed in the sheet', False, lead_id)
            continue
        n, r = placed[lead_id]
        status_ok = col(r, 'Status') == want_status
        notes_ok = want_notes in col(r, 'Notes')
        check(f'{label}: row {n} has the right Status and Notes', status_ok and notes_ok,
              f"Status={col(r,'Status')!r} Notes={col(r,'Notes')!r}")

    # delete only our rows, bottom-up, re-reading each id cell first
    gid = next(s['properties']['sheetId'] for s in
               sheet_call(token, 'GET', f'{SHEET}?fields=sheets.properties')['sheets']
               if s['properties']['title'] == LEADS_TAB)
    reqs, safe = [], True
    for lead_id, (n, _r) in sorted(placed.items(), key=lambda kv: -kv[1][0]):
        cur = sheet_call(token, 'GET', f'{SHEET}/values/{LEADS_TAB}!B{n}').get('values', [['']])[0][0]
        if cur != lead_id:
            safe = False
            check(f'row {n} still holds the test id before deleting', False, f'holds {cur!r}')
            continue
        reqs.append({'deleteDimension': {'range': {'sheetId': gid, 'dimension': 'ROWS',
                                                   'startIndex': n - 1, 'endIndex': n}}})
    if reqs:
        sheet_call(token, 'POST', f'{SHEET}:batchUpdate', {'requests': reqs})
    after = sheet_call(token, 'GET', f'{SHEET}/values/{LEADS_TAB}!A1:ZZ').get('values', [])
    left = [r[1] for r in after[1:] if len(r) > 1 and str(r[1]).startswith(f'smoke{stamp}')]
    check('every test row was removed again', safe and not left, left)
    note(f'{len(after) - 1} real lead rows in the sheet')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--leads', action='store_true',
                    help='also send a test lead of each kind and delete it again')
    args = ap.parse_args()

    key = os.environ.get('STRIPE_SECRET_KEY') or \
        load_env_file('~/.config/okad/telegram.env').get('STRIPE_SECRET_KEY')

    check_deploy()
    check_stripe(key)
    check_stripe_webhook(key)
    check_api_host()
    if args.leads:
        check_leads()
    else:
        print('\n=== 5. leads ===')
        note('skipped: pass --leads to send a test lead of each kind and delete it again')

    passed = sum(1 for _, p in results if p)
    failed = len(results) - passed
    print(f'\n==== {passed} passed, {failed} failed ====')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
