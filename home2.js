/* Homepage (Dec 2026 redesign): order form, free spreads form.
   Uses /order.js (REMEET_ORDER) only for post(), newId() and analytics helpers.
   Homepage prices and Stripe links live HERE, so the other pages that use order.js
   (first_page, proof, SEO pages) keep their own prices (+$25 photo pick) untouched. */
(function () {
  var O = window.REMEET_ORDER;
  var form = document.getElementById('bookForm');
  var payBtn = document.getElementById('payBtn');
  if (!form || !payBtn || !O) return;

  var HOME = {
    prices: { small: 29, pdf: 79, huge: 119, picks: 29, fx: 10 },
    names: { small: 'Small book', pdf: 'Big book', huge: 'Huge album' },
    /* One Stripe Payment Link per combination: format [+picks] [+fx].
       Every link: after payment redirect to https://remeet.cc/first_page/paid/
       All 12 combinations have a link, so every order goes straight to Stripe.
       The empty-link fallback below is kept only as a safety net: if a link is
       ever removed, the order is still saved to the sheet and the client sees
       "I'll email you a payment link within the hour". */
    links: {
      small: 'https://buy.stripe.com/28E5kDcnseUZc9h5Nd8k80Y',          // $29
      pdf: 'https://buy.stripe.com/00waEX9bgdQV8X50sT8k80Z',            // $79
      huge: 'https://buy.stripe.com/cNifZhevAeUZ0qz2B18k81l',             // $119
      small_picks: 'https://buy.stripe.com/eVq9AT87cbIN2yH1wX8k81m',      // $58  (the old $54 link is for +$25, do not reuse)
      pdf_picks: 'https://buy.stripe.com/28EcN5afk7sx4GPb7x8k81n',        // $108 (the old $104 link is for +$25, do not reuse)
      huge_picks: 'https://buy.stripe.com/4gM8wPfzEaEJehp3F58k81o',       // $148
      small_fx: 'https://buy.stripe.com/9B67sL4V0dQV5KTb7x8k81p',         // $39
      pdf_fx: 'https://buy.stripe.com/14A28r9bgeUZgpx1wX8k81q',           // $89
      huge_fx: 'https://buy.stripe.com/4gMcN5bjo0053CL6Rh8k81r',          // $129
      small_picks_fx: 'https://buy.stripe.com/eVqeVdevA28d0qz5Nd8k81s',   // $68
      pdf_picks_fx: 'https://buy.stripe.com/fZu5kD4V03ch4GP8Zp8k81t',     // $118
      huge_picks_fx: 'https://buy.stripe.com/3cI6oH87c1494GPcbB8k81u'     // $158
    }
  };

  // UTM for the whole visit, same keys as /first_page (sessionStorage remeet_utm_*), sent with every order and lead
  var UTM = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content'];
  function ss(k, v) { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch (e) { return null; } }
  var q = new URLSearchParams(location.search);
  UTM.forEach(function (k) { if (q.get(k)) ss('remeet_' + k, q.get(k)); });
  function withUtm(o) { UTM.forEach(function (k) { o[k] = ss('remeet_' + k) || ''; }); return o; }

  var picks = document.getElementById('o2picks');
  var fx = document.getElementById('o2fx');
  var fmt = function () { var r = form.querySelector('input[name="format"]:checked'); return r ? r.value : 'small'; };
  var key = function () { return fmt() + (picks && picks.checked ? '_picks' : '') + (fx && fx.checked ? '_fx' : ''); };
  var total = function () {
    return HOME.prices[fmt()] + (picks && picks.checked ? HOME.prices.picks : 0) + (fx && fx.checked ? HOME.prices.fx : 0);
  };
  function update() {
    form.querySelectorAll('.o2-opt').forEach(function (l) { l.classList.toggle('sel', l.querySelector('input').checked); });
    payBtn.innerHTML = 'Pay $' + total() + ' &rarr;';
  }

  // remember the form, so after coming back from Stripe everything is still filled in
  function save() {
    try { localStorage.setItem('remeet_form', JSON.stringify({ email: form.email.value, format: fmt(), picks: !!(picks && picks.checked), fx: !!(fx && fx.checked) })); } catch (e) {}
  }
  try {
    var s = JSON.parse(localStorage.getItem('remeet_form') || 'null');
    if (s) {
      if (s.email) form.email.value = s.email;
      var r = form.querySelector('input[name="format"][value="' + s.format + '"]'); if (r) r.checked = true;
      if (picks && s.picks) picks.checked = true;
      if (fx && s.fx) fx.checked = true;
    }
  } catch (e) {}

  // links from occasion pages: /#start?type=travel opens the form; the occasion goes with the order
  var TYPE = '';
  var m = location.hash.match(/^#start\?type=([\w-]+)/);
  if (m) {
    TYPE = m[1].replace(/-/g, ' ');
    var go = function () { var p = document.getElementById('pricing'); if (p) p.scrollIntoView(); };
    go(); setTimeout(go, 400);
  }

  form.addEventListener('change', function () { update(); save(); });
  form.addEventListener('input', save);

  function err(input, text) {
    var e = form.querySelector('.o2-err'); if (e) e.remove();
    if (!text) return;
    e = document.createElement('p'); e.className = 'o2-err'; e.textContent = text;
    input.insertAdjacentElement('afterend', e); input.focus();
  }

  form.addEventListener('submit', function (ev) {
    ev.preventDefault();
    var email = form.email.value.trim();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { err(form.email, 'Please add your email, I send your book there.'); return; }
    err(form.email, '');
    if (form.website && form.website.value) return;
    save();
    var k = key(), t = total(), f = fmt(), id = O.newId();
    var pk = !!(picks && picks.checked), fk = !!(fx && fx.checked);
    var link = HOME.links[k] || '';
    try {
      localStorage.setItem('remeet_order_total', String(t));
      localStorage.setItem('remeet_order', JSON.stringify({ id: id, email: email, format: f, picks: pk, fx: fk, copies: 1, style: '', total: t }));
    } catch (e) {}
    if (window.fbq) fbq('track', 'InitiateCheckout', { value: t, currency: 'USD', content_name: k });
    if (window.clarity) { clarity('set', 'lead', id); clarity('event', 'checkout_started'); }
    if (window.ga4) window.ga4('begin_checkout', { currency: 'USD', value: t, items: [{ item_id: k, item_name: HOME.names[f] + (pk ? ' + photo pick' : '') + (fk ? ' + bigger photo fixes' : ''), price: t, quantity: 1 }] });
    O.post(withUtm({ action: 'order', id: id, email: email, format: f + (pk ? '+I-pick-photos' : '') + (fk ? '+photo-fixes' : ''), picks: pk ? 1 : 0, fx: fk ? 1 : 0, total: t, style: '', who: TYPE, custom: '', page: location.href, link: link ? 'stripe' : 'manual' })).catch(function () {});
    payBtn.disabled = true;
    if (!link) {
      payBtn.hidden = true;
      var fb = document.getElementById('payFallback'); if (fb) fb.hidden = false;
      return;
    }
    payBtn.textContent = 'Redirecting...';
    location.href = link + '?client_reference_id=' + encodeURIComponent(id) + '&prefilled_email=' + encodeURIComponent(email);
  });
  window.addEventListener('pageshow', function (e) { if (e.persisted) { payBtn.disabled = false; update(); } });
  update();

  /* Free spread: email only (album link optional, may be absent). Same sheet action (free_spread); album '' means Olga writes and asks for photos. */
  var ff = document.getElementById('freeForm');
  if (ff) {
    if (!ff.email.value && form.email.value) ff.email.value = form.email.value;
    ff.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var btn = ff.querySelector('button[type="submit"]'), done = ff.querySelector('.o2-free-done');
      var email = ff.email.value.trim(), album = ff.album ? ff.album.value.trim() : '';
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { ff.email.focus(); return; }
      if (ff.website && ff.website.value) return;
      btn.disabled = true; btn.textContent = 'Sending...';
      var ok = function () {
        btn.hidden = true; done.hidden = false;
        try { localStorage.setItem('remeet_lead', '1'); } catch (e) {}
        if (window.fbq) fbq('track', 'Lead', { content_name: 'free_spread' });
        if (window.clarity) clarity('event', 'free_spread');
        if (window.ga4) window.ga4('generate_lead', { currency: 'USD', value: 0, lead_source: 'free_spread' });
      };
      O.post(withUtm({ action: 'free_spread', id: O.newId(), email: email, album: album, who: TYPE, page: location.href })).then(ok).catch(function () {
        btn.disabled = false; btn.textContent = 'Get my free spread';
        done.hidden = false; done.innerHTML = 'Something didn\'t go through. Email me at <a href="mailto:olga@okad.agency">olga@okad.agency</a>.';
      });
    });
  }

  /* Book cards: preselect the occasion and send the same event as the live site. */
  document.querySelectorAll('a.bkc[data-book], .htypes a[data-book]').forEach(function (a) {
    a.addEventListener('click', function () {
      TYPE = a.getAttribute('data-book');
      if (window.clarity) clarity('event', 'order_clicked');
      if (window.ga4) window.ga4('order_clicked', { link_text: 'book card' });
    });
  });

  /* "Try it yourself on 6 photos": pick photos right here and continue on /proof, like the old homepage upload. */
  var tryLink = document.getElementById('tryLink'), upInput = document.getElementById('upFiles');
  if (tryLink && upInput) {
    tryLink.addEventListener('click', function (e) { e.preventDefault(); upInput.click(); });
    document.querySelectorAll('[data-try6]').forEach(function (b) { b.addEventListener('click', function (e) { e.preventDefault(); if (window.clarity) clarity('event', 'try6_banner_clicked'); upInput.click(); }); });
    upInput.addEventListener('change', function () {
      var files = Array.prototype.filter.call(upInput.files || [], function (f) { return /^image\//.test(f.type) || /\.(jpe?g|png|heic|heif|webp)$/i.test(f.name); }).slice(0, 10);
      if (!files.length) return;
      if (window.fbq) fbq('trackCustom', 'UploadStarted', { content_name: 'home' });
      if (window.ga4) window.ga4('upload_started', { content_name: 'home' });
      var note = document.getElementById('upNote'); if (note) note.textContent = 'Opening your preview…'; document.querySelectorAll('.t6note').forEach(function (n) { n.hidden = false; n.textContent = 'Opening your preview…'; });
      var go = function () { location.href = '/proof/?from=home#s2'; };
      try {
        var req = indexedDB.open('remeet', 1);
        req.onupgradeneeded = function () { req.result.createObjectStore('handoff'); };
        req.onsuccess = function () {
          var tx = req.result.transaction('handoff', 'readwrite');
          tx.objectStore('handoff').put(files.map(function (f) { return { name: f.name, type: f.type, blob: f }; }), 'files');
          tx.oncomplete = function () { setTimeout(go, 700); };
          tx.onerror = go;
        };
        req.onerror = go;
      } catch (err) { go(); }
    });
  }


  /* Free-spread popup. Desktop: a dialog when the mouse leaves the top of the window (going to
     close the tab), after 3 seconds. Phones have no exit intent, so there it is a bottom sheet,
     shown once the page is 45% read and at least 5 seconds in.
     Never for anyone who clicked Order, started typing in either form, or already left an email.
     At most once every three days. */
  (function () {
    var LS = window.localStorage, GAP = 3 * 864e5, shown = false, busy = false, t0 = Date.now();
    function get(k) { try { return LS.getItem(k); } catch (e) { return null; } }
    function set(k, v) { try { LS.setItem(k, v); } catch (e) {} }
    if (get('remeet_lead')) return;
    var last = +get('remeet_pop_seen') || 0;
    if (Date.now() - last < GAP) return;
    function stop() { busy = true; }
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a,button');
      if (!a) return;
      var h = a.getAttribute('href') || '';
      if (/#(pricing|bookForm|start)/.test(h) || a.classList.contains('bkc') || a.classList.contains('navcta') || a.id === 'payBtn') stop();
    }, true);
    form.addEventListener('input', stop);
    var ffb = document.getElementById('freeForm'); if (ffb) { ffb.addEventListener('input', stop); ffb.addEventListener('submit', stop); }

    var desk = window.matchMedia('(hover: hover) and (pointer: fine)').matches && window.innerWidth > 820;
    var css = '.rmpop{position:fixed;z-index:1000;background:#FBFAF7;color:#16201A;box-shadow:0 24px 60px -20px rgba(0,0,0,.5);font-family:"Instrument Sans",system-ui,sans-serif}.rmpop *{font-family:inherit}.rmpop h3 i{font-family:"Instrument Serif",Georgia,serif!important}' +
      '.rmpop-d{left:50%;top:50%;transform:translate(-50%,-50%);width:min(560px,92vw);padding:34px 34px 28px}' +
      '.rmpop-m{left:10px;right:10px;bottom:10px;padding:20px 18px 16px}' +
      '.rmpop-bg{position:fixed;inset:0;z-index:999;background:rgba(22,32,26,.45)}' +
      '.rmpop h3{margin:0;font-size:30px;line-height:1.05;font-weight:600;letter-spacing:-.02em}.rmpop h3 i{font-family:"Instrument Serif",serif;font-weight:400}' +
      '.rmpop-m h3{font-size:22px;padding-right:28px}' +
      '.rmpop p{margin:10px 0 0;font-size:15px;line-height:1.45;color:#3A443D}' +
      '.rmpop form{display:flex;gap:8px;margin-top:16px}.rmpop-m form{flex-direction:column}' +
      '.rmpop input[type=email]{flex:1;min-width:0;font:inherit;font-size:16px;padding:13px 14px;border:1px solid #B9B3A6;background:#fff}' +
      '.rmpop button[type=submit]{font:inherit;font-weight:600;font-size:15px;padding:13px 18px;border:0;background:#16201A;color:#FBFAF7;cursor:pointer;white-space:nowrap}' +
      '.rmpop small{display:block;margin-top:8px;font-size:13px;color:#5A645D}' +
      '.rmpop .x{position:absolute;top:10px;right:10px;width:36px;height:36px;border:0;background:none;font-size:24px;line-height:1;color:#5A645D;cursor:pointer}';
    function close(bg, box) { if (bg) bg.remove(); box.remove(); document.removeEventListener('keydown', esc); }
    var esc;
    function show(kind) {
      if (shown || busy || get('remeet_lead')) return;
      shown = true; set('remeet_pop_seen', String(Date.now()));
      var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
      var bg = null; if (kind === 'd') { bg = document.createElement('div'); bg.className = 'rmpop-bg'; document.body.appendChild(bg); }
      var box = document.createElement('div'); box.className = 'rmpop rmpop-' + kind; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Get a free spread');
      box.innerHTML = '<button type="button" class="x" aria-label="Close">×</button>' +
        '<h3>Not sure yet? <i>Get a free spread first.</i></h3>' +
        "<p>Leave your email. I'll write to you, you send me a few photos, and I'll design a spread from them. Free, within 48 hours.</p>" +
        '<form novalidate><input type="email" name="email" autocomplete="email" placeholder="Your email" aria-label="Your email">' +
        '<input type="text" name="website" tabindex="-1" autocomplete="off" aria-hidden="true" style="position:absolute;left:-9999px;width:0;height:0">' +
        '<button type="submit">Get my free spread</button></form><small>One email from me, no newsletter.</small>';
      document.body.appendChild(box);
      esc = function (e) { if (e.key === 'Escape') close(bg, box); };
      document.addEventListener('keydown', esc);
      box.querySelector('.x').addEventListener('click', function () { close(bg, box); });
      if (bg) bg.addEventListener('click', function () { close(bg, box); });
      if (window.clarity) clarity('event', 'popup_shown');
      if (window.ga4) window.ga4('popup_shown', { popup: 'free_spread', device: kind });
      var pf = box.querySelector('form'), b = pf.querySelector('button');
      pf.addEventListener('submit', function (ev) {
        ev.preventDefault();
        var email = pf.email.value.trim();
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { pf.email.focus(); return; }
        if (pf.website.value) return;
        b.disabled = true; b.textContent = 'Sending...';
        var ok = function () {
          set('remeet_lead', '1');
          box.setAttribute('data-done', '1');
          box.querySelector('small').remove(); pf.outerHTML = "<p><b>Got it, thank you.</b> I'll write to you soon to ask for a few photos.</p>";
          if (window.fbq) fbq('track', 'Lead', { content_name: 'free_spread_popup' });
          if (window.clarity) clarity('event', 'free_spread');
          if (window.ga4) window.ga4('generate_lead', { currency: 'USD', value: 0, lead_source: 'free_spread_popup', device: kind });
          setTimeout(function () { close(bg, box); }, 3500);
        };
        O.post(withUtm({ action: 'free_spread', id: O.newId(), email: email, album: '', who: TYPE,
          page: location.href, source: 'popup',
          notes: kind === 'm' ? 'from the phone popup' : 'from the exit popup' })).then(ok).catch(function () {
          b.disabled = false; b.textContent = 'Get my free spread';
          box.querySelector('small').innerHTML = 'Something didn\'t go through. Email me at <a href="mailto:olga@okad.agency">olga@okad.agency</a>.';
        });
      });
      if (kind === 'd') setTimeout(function () { pf.email.focus(); }, 50);
      return { el: box, close: function () { close(bg, box); } };
    }
    /* True while either form is on screen. The sheet must never sit on top of a form:
       if one is in view it waits, and if one scrolls into view while the sheet is open
       the sheet gets out of the way. This is what lets the cursor-in-a-field rule be lenient:
       on a phone the sheet is never on the form in the first place. */
    function formInView() {
      var ids = ['bookForm', 'freeForm'], vh = window.innerHeight || 0;
      for (var i = 0; i < ids.length; i++) {
        var el = document.getElementById(ids[i]);
        if (!el || !el.getBoundingClientRect) continue;
        var r = el.getBoundingClientRect();
        if (r.bottom > 0 && r.top < vh) return true;
      }
      return false;
    }
    if (desk) {
      document.addEventListener('mouseout', function (e) {
        if (e.relatedTarget || e.clientY > 0 || Date.now() - t0 < 3000) return;
        show('d');
      });
    } else {
      var sheet = null;
      var onScroll = function () {
        if (sheet) {
          if (!sheet.el.getAttribute('data-done') && formInView()) { sheet.close(); sheet = null; }
          return;
        }
        if (shown || busy || Date.now() - t0 < 5000) return;
        var doc = document.documentElement;
        var max = (doc.scrollHeight || 0) - (window.innerHeight || 0);
        if (max <= 0) return;
        if ((window.scrollY || window.pageYOffset || doc.scrollTop || 0) / max < 0.45) return;
        if (formInView()) return;
        sheet = show('m');
      };
      window.addEventListener('scroll', onScroll, { passive: true });
    }
  })();


  /* Email links copy the address instead of opening a mail app; a short note confirms it. */
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="mailto:"]');
    if (!a || !navigator.clipboard) return;
    var addr = decodeURIComponent(a.getAttribute('href').slice(7).split('?')[0]);
    e.preventDefault();
    navigator.clipboard.writeText(addr).then(function () {
      var n = document.getElementById('rmcopy');
      if (!n) {
        n = document.createElement('div'); n.id = 'rmcopy'; n.setAttribute('role', 'status');
        n.style.cssText = 'position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:1001;background:#16201A;color:#FBFAF7;font:500 15px/1.3 "Instrument Sans",system-ui,sans-serif;padding:12px 16px;box-shadow:0 10px 30px -10px rgba(0,0,0,.5);transition:opacity .3s';
        document.body.appendChild(n);
      }
      n.textContent = 'Email copied: ' + addr; n.style.opacity = '1';
      clearTimeout(n._t); n._t = setTimeout(function () { n.style.opacity = '0'; }, 2200);
      if (window.clarity) clarity('event', 'email_copied');
    }).catch(function () { location.href = a.href; });
  });

  // footer: sections open on desktop, folded on phones
  if (window.innerWidth > 820) document.querySelectorAll('details.footer-col').forEach(function (d) { d.open = true; });

  /* "printing prices" link in the form: open the collapsed Questions block and that answer first */
  document.querySelectorAll('a[href="#faq-print"]').forEach(function (a) {
    a.addEventListener('click', function () {
      var d = document.getElementById('faq-print'); if (!d) return;
      d.open = true; for (var p = d.parentElement; p; p = p.parentElement) if (p.tagName === 'DETAILS') p.open = true;
    });
  });
})();
