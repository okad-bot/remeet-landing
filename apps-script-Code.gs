// ReMeet /proof backend: leads to the "Leads" sheet, photos to a private Drive folder.
var SHEET_NAME = 'Leads';
var ROOT_FOLDER_NAME = 'ReMeet proofs';
var HEADERS = ['Timestamp', 'ID', 'Name', 'Email', 'Who', 'When', 'Photos', 'Folder', 'Notes', 'Page',
  'utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'Status', 'Style', 'Format', 'Total', 'Title', 'Referrer', 'Landing', 'Reminders', 'Reminded', 'Album', 'Found', 'Paid at', 'Photo nudge', 'Bot?'];
var SITE = 'https://remeet.cc';

// --- Anti-bot ---
var BOT_EMAIL_PREFIXES = ['accounting', 'accountspayable', 'accounts', 'billing', 'invoice', 'invoices', 'payable', 'finance', 'ap@', 'ar@'];
function isBot(d) {
  if (d._hp) return 'honeypot';
  if (typeof d._elapsed === 'number' && d._elapsed < 3) return 'too fast (' + d._elapsed + 's)';
  var email = String(d.email || '').toLowerCase().trim();
  if (!email) return '';
  var local = email.split('@')[0] || '', domain = email.split('@')[1] || '';
  for (var i = 0; i < BOT_EMAIL_PREFIXES.length; i++) { if (local === BOT_EMAIL_PREFIXES[i] || local.indexOf(BOT_EMAIL_PREFIXES[i]) === 0) return 'corp prefix'; }
  if (domain === 'gmail.com' && (local.replace(/[^.]/g, '').length >= 3)) return 'gmail dots';
  if (!d.first_name && !d.who && !d.photos_count && !d.photos_link && !d.album) {
    if (/^(accounting|payable|billing|info|office|admin|contact|support|hello|sales|team)@/.test(email)) return 'generic + empty';
  }
  return '';
}

function noteSource(d) {
  if (d && d.id && (d.referrer || d.landing) && ['email', 'order', 'lead'].indexOf(d.action || 'lead') >= 0) {
    try { setFields(d.id, { Referrer: d.referrer || '', Landing: d.landing || '' }); } catch (e) {}
  }
}

function doPost(e) {
  var data;
  try { data = JSON.parse(e.postData.contents); } catch (err) { return out({ status: 'error', error: 'bad json' }); }
  TEST = !!data.test; if (TEST) data.notes = 'TEST ' + (data.notes || '');
  var botReason = isBot(data);
  if (botReason === 'honeypot') return out({ status: 'ok' });
  if (botReason) data._bot = botReason;
  try {
    if (data.action === 'free_spread') return out(freeSpread(data));
    if (data.action === 'photo') return out(savePhoto(data));
    if (data.action === 'email') { var r1 = saveEmail(data); noteSource(data); return out(r1); }
    if (data.action === 'preview') return out(savePreview(data));
    if (data.action === 'style') return out(setFields(data.id, { Style: data.style, Status: 'Picked style' }));
    if (data.action === 'order') { var r2 = saveOrder(data); noteSource(data); return out(r2); }
    if (data.action === 'paid') return out(markPaid(data));
    if (data.action === 'done') return out(markDone(data));
    var r3 = saveLead(data); noteSource(data); return out(r3);
  } catch (err) {
    return out({ status: 'error', error: String(err) });
  }
}

var TEST = false;

function doGet() { return out({ status: 'ok' }); }

function out(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

function rootFolder() {
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('ROOT_FOLDER_ID');
  if (id) { try { return DriveApp.getFolderById(id); } catch (e) {} }
  var f = DriveApp.createFolder(ROOT_FOLDER_NAME);
  props.setProperty('ROOT_FOLDER_ID', f.getId());
  return f;
}

function requestFolder(id, name) {
  var safeId = String(id || '').replace(/[^a-z0-9]/gi, '').slice(0, 20);
  if (!safeId) throw new Error('no id');
  var root = rootFolder();
  var it = root.searchFolders("title contains '" + safeId + "'");
  if (it.hasNext()) return it.next();
  var day = Utilities.formatDate(new Date(), 'Etc/UTC', 'yyyy-MM-dd');
  var safeName = String(name || 'client').replace(/[^\w\- ]/g, '').trim().slice(0, 30) || 'client';
  return root.createFolder(day + '_' + safeName + '_' + safeId);
}

function savePhoto(d) {
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  var folder;
  try { folder = requestFolder(d.id, d.first_name); } finally { lock.releaseLock(); }
  var bytes = Utilities.base64Decode(d.data);
  var name = String(d.name || 'photo.jpg').replace(/[\/\\]/g, '_').slice(0, 120);
  folder.createFile(Utilities.newBlob(bytes, d.type || 'image/jpeg', name));
  return { status: 'ok' };
}

function leadSheet() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = ss.getSheetByName(SHEET_NAME);
  if (!sheet) { sheet = ss.insertSheet(SHEET_NAME); }
  if (sheet.getLastRow() === 0) { sheet.appendRow(HEADERS); sheet.setFrozenRows(1); }
  else if (sheet.getLastColumn() < HEADERS.length) sheet.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]);
  return sheet;
}

function rowById(sheet, id) {
  if (!id || sheet.getLastRow() < 2) return 0;
  var ids = sheet.getRange(2, 2, sheet.getLastRow() - 1, 1).getValues();
  for (var i = ids.length - 1; i >= 0; i--) { if (String(ids[i][0]) === String(id)) return i + 2; }
  return 0;
}

function rowValues(d, folderUrl, status) {
  return [new Date(), d.id || '', d.first_name || '', d.email || '', d.who || '', d.when || '',
    d.photos_count || d.photos_link || '', folderUrl || '', d.notes || '', d.page || '',
    d.utm_source || '', d.utm_medium || '', d.utm_campaign || '', d.utm_content || '', status];
}

// Step 1 of the form: email only. Saved right away, so dropped uploads still leave a contact.
function saveEmail(d) {
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sheet = leadSheet();
    var row = rowById(sheet, d.id);
    if (row) {
      if (sheet.getRange(row, 15).getValue() === 'Email only') sheet.getRange(row, 4).setValue(d.email || '');
    } else {
      sheet.appendRow(rowValues(d, '', 'Email only'));
      row = sheet.getLastRow();
    }
    if (d._bot) sheet.getRange(row, col('Bot?')).setValue(d._bot);
  } finally { lock.releaseLock(); }
  return { status: 'ok' };
}

function saveLead(d) {
  var folderUrl = '';
  if (d.id && !d._bot) { try { folderUrl = requestFolder(d.id, d.first_name).getUrl(); } catch (e) {} }
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sheet = leadSheet();
    var row = rowById(sheet, d.id);
    var vals = rowValues(d, folderUrl, d._bot ? 'Bot' : 'New');
    if (row) sheet.getRange(row, 1, 1, vals.length).setValues([vals]);
    else sheet.appendRow(vals);
    row = row || sheet.getLastRow();
    if (d._bot) sheet.getRange(row, col('Bot?')).setValue(d._bot);
  } finally { lock.releaseLock(); }
  if (!d._bot) {
    d.folder = folderUrl;
    try { sendTelegram(d); } catch (e) {}
  }
  return { status: 'ok' };
}

function sendTelegram(d, head) {
  var props = PropertiesService.getScriptProperties();
  var token = props.getProperty('TELEGRAM_BOT_TOKEN');
  var chatId = props.getProperty('TELEGRAM_CHAT_ID');
  if (!token || !chatId) return;
  var text = (TEST ? 'TEST · ' : '') + (head || 'New proof request') + '\n\n'
    + 'Name: ' + (d.first_name || '-') + '\n'
    + 'Email: ' + (d.email || '-') + '\n'
    + 'Who: ' + (d.who || '-') + '\n'
    + 'When: ' + (d.when || '-') + '\n'
    + 'Photos: ' + (d.photos_count || d.photos_link || '-') + '\n'
    + (d.folder ? 'Folder: ' + d.folder + '\n' : '')
    + (d.notes ? 'Notes: ' + d.notes + '\n' : '')
    + (d.referrer ? 'From: ' + d.referrer + (d.landing ? ' → ' + d.landing : '') + '\n' : '')
    + (d.utm_source ? '\nutm: ' + d.utm_source + ' / ' + (d.utm_medium || '') + ' / ' + (d.utm_campaign || '') : '');
  UrlFetchApp.fetch('https://api.telegram.org/bot' + token + '/sendMessage', {
    method: 'post', contentType: 'application/json', payload: JSON.stringify({ chat_id: chatId, text: text })
  });
}

function col(name) { return HEADERS.indexOf(name) + 1; }

// Update named columns on the lead's row (creates the row if missing).
function setFields(id, fields, d) {
  var lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    var sheet = leadSheet();
    var row = rowById(sheet, id);
    if (!row) { sheet.appendRow(rowValues(d || { id: id }, '', '')); row = sheet.getLastRow(); }
    for (var k in fields) { if (fields[k] !== undefined && fields[k] !== '') sheet.getRange(row, col(k)).setValue(fields[k]); }
    if (d && d.email && !sheet.getRange(row, col('Email')).getValue()) sheet.getRange(row, col('Email')).setValue(d.email);
  } finally { lock.releaseLock(); }
  return { status: 'ok' };
}

function esc(v) { return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
function okEmail(v) { return /^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]{2,}$/.test(String(v || '')); }
// Each kind of email goes to a lead once, and at most 200 a day in total.
function mayEmail(kind, id) {
  if (TEST) return false;
  var c = CacheService.getScriptCache(), key = kind + '_' + id, day = 'mail_' + Utilities.formatDate(new Date(), 'UTC', 'yyyyMMdd');
  if (c.get(key)) return false;
  var n = Number(c.get(day) || 0); if (n >= 200) return false;
  c.put(key, '1', 21600); c.put(day, String(n + 1), 86400);
  return true;
}

function saveOrder(d) {
  var manual = d.link === 'manual', custom = String(d.custom || '').slice(0, 1000);
  setFields(d.id, { Format: d.format, Total: d.total, Style: d.style, Status: manual ? 'ORDER: send payment link' : 'Checkout started', Notes: custom ? 'CUSTOM REQUEST: ' + custom : undefined,
    Name: d.names || undefined, Who: d.who || undefined, Album: d.photos_link || undefined }, d);
  if (d._bot) { try { setFields(d.id, { 'Bot?': d._bot }); } catch (e) {} }
  if (manual || custom) {
    try {
      d.notes = (manual ? 'Send a payment link: ' + d.format + ', $' + d.total + '\n' : '') + (custom ? 'Custom request: ' + custom : '');
      sendTelegram(d, manual ? 'ORDER, no Stripe link yet' : 'ORDER with a custom request');
    } catch (e) {}
  }
  return { status: 'ok' };
}

// Instant preview made in the browser: save the 6 spreads and email them to the client.
function savePreview(d) {
  var folder = requestFolder(d.id, d.first_name);
  var blobs = (d.images || []).slice(0, 8).map(function (im) {
    var b = Utilities.newBlob(Utilities.base64Decode(im.data), 'image/jpeg', String(im.name || 'spread.jpg').replace(/[\/\\]/g, '_'));
    folder.createFile(b.copyBlob().setName('PREVIEW_' + b.getName().replace(/\.jpg$/i, '') + '__' + String(im.style || '').replace(/[\/\\]/g, '_') + '.jpg'));
    return { blob: b, style: im.style || '' };
  });
  setFields(d.id, { Folder: folder.getUrl(), Photos: d.photos_count || '', Status: 'Saw preview' }, d);
  if (okEmail(d.email) && blobs.length && mayEmail('preview', d.id)) {
    var inline = {}, html = '<div style="font-family:Georgia,serif;color:#203027;max-width:620px">'
      + '<p style="font-size:17px">Hi! Here\'s your first page in ' + blobs.length + ' styles, as promised.</p>';
    blobs.forEach(function (x, i) {
      inline['s' + i] = x.blob;
      html += '<p style="margin:22px 0 6px;font-style:italic;font-size:18px">' + esc(x.style) + '</p><img src="cid:s' + i + '" style="width:100%;max-width:620px;border-radius:4px" />';
    });
    html += '<p style="font-size:17px;margin-top:26px">Want the whole book in one of these styles? <a href="' + orderLink(d.id, d.email, '') + '" style="color:#334639;font-weight:bold">Order your book here</a>, or just reply with the style name.</p>'
      + '<p style="font-size:17px">Questions? Just reply to this email.</p><p style="font-size:17px">Olga<br>ReMeet</p></div>';
    MailApp.sendEmail({ to: d.email, subject: 'Your first page, in ' + blobs.length + ' styles', htmlBody: html, inlineImages: inline, name: 'Olga from ReMeet', replyTo: 'olga@okad.agency' });
  }
  try { d.notes = 'Saw instant preview'; d.folder = folder.getUrl(); sendTelegram(d, 'Preview seen'); } catch (e) {}
  return { status: 'ok' };
}

function orderLink(id, email, plan) {
  return SITE + '/first_page/?step=2&id=' + encodeURIComponent(id || '') + '&e=' + encodeURIComponent(email || '') + (plan === 'pdf' || plan === 'small' ? '&plan=' + plan : '');
}

// ---------- Reminders for people who saw their preview but didn't pay.
// Run setupReminders() once from the editor: it checks every 15 minutes.
var REMIND_STATUSES = ['Saw preview', 'Picked style', 'Checkout started', 'ORDER: send payment link'];
var XMAS_DEADLINE = new Date('2026-12-01T23:59:00Z');

function setupReminders() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'remindAbandoned') ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('remindAbandoned').timeBased().everyMinutes(15).create();
}

function previewImage(folderUrl, style) {
  try {
    var id = (String(folderUrl).match(/folders\/([\w-]+)/) || [])[1]; if (!id) return null;
    var it = DriveApp.getFolderById(id).getFiles(), first = null;
    while (it.hasNext()) {
      var f = it.next(), n = f.getName();
      if (n.indexOf('PREVIEW_') !== 0) continue;
      if (!first) first = f;
      if (style && n.toLowerCase().indexOf('__' + String(style).toLowerCase()) >= 0) return f.getBlob();
    }
    return first ? first.getBlob() : null;
  } catch (e) { return null; }
}

function remindAbandoned() {
  var sheet = leadSheet(), lastRow = sheet.getLastRow(); if (lastRow < 2) return;
  var vals = sheet.getRange(2, 1, lastRow - 1, HEADERS.length).getValues(), now = new Date();
  for (var i = 0; i < vals.length; i++) {
    var r = vals[i], row = i + 2, get = function (name) { return r[col(name) - 1]; };
    var email = get('Email'), status = get('Status'), created = new Date(get('Timestamp')), id = get('ID');
    if (!okEmail(email) || isNaN(created)) continue;
    if (get('Bot?')) continue;
    if (status === 'Bot') continue;
    // Paid but no photos after 48 hours: one nudge.
    if ((status === 'PAID, waiting for photos' || status === 'PAID, photos later by email') && !get('Photo nudge') && get('Paid at') && (now - new Date(get('Paid at'))) / 3600000 >= 48) {
      if (mayEmail('nudge', id)) { sendPhotoNudge(id, email); sheet.getRange(row, col('Photo nudge')).setValue(now); }
      continue;
    }
    if (REMIND_STATUSES.indexOf(status) < 0) continue;
    // Only remind leads who took an action (picked style, saw preview, started checkout).
    // "Email only" leads with no further action get no reminders.
    if (status === 'Email only') continue;
    var n = Number(get('Reminders') || 0), age = (now - created) / 3600000;
    if (age > 24 * 7) continue;
    var due = (n === 0 && age >= 1) || (n === 1 && age >= 24);
    if (!due || !mayEmail('remind' + n, id)) continue;
    sendReminder(n, id, email, get('Style'), get('Folder'), get('Format'));
    sheet.getRange(row, col('Reminders')).setValue(n + 1);
    sheet.getRange(row, col('Reminded')).setValue(now);
  }
}

var REAL_SPREADS = ['travel_book_1', 'love_book_2', 'birthday_book_3'];

function sendReminder(n, id, email, style, folderUrl, format) {
  var plan = format === 'pdf' ? 'pdf' : (format === 'small' ? 'small' : '');
  var link = orderLink(id, email, plan), xmas = new Date() < XMAS_DEADLINE;
  var price = plan === 'pdf' ? 'Your big book, up to 100 pages, is $79.' : (plan === 'small' ? 'Your small book, up to 30 pages, is $29.' : 'A small book up to 30 pages is $29, a big one up to 100 pages is $79.');
  var btn = '<p><a href="' + link + '" style="display:inline-block;background:#334639;color:#fff;text-decoration:none;padding:12px 22px;border-radius:6px;font-family:Arial,sans-serif;font-size:15px;font-weight:bold">';
  var html = '<div style="font-family:Georgia,serif;color:#203027;font-size:17px;max-width:600px">', inline = {};
  if (n === 0) {
    var img = folderUrl ? previewImage(folderUrl, style && style.indexOf('occasion:') < 0 ? style : '') : null;
    if (img) {
      html += '<p>Hi! Here\'s the page I made from your photos.</p>';
      inline.p = img; html += '<img src="cid:p" style="width:100%;max-width:600px;border-radius:4px" />';
    } else {
      html += '<p>Hi! Your book is one step away. Here\'s what a few of my books look like inside:</p>';
      REAL_SPREADS.forEach(function (k) { html += '<img src="' + SITE + '/assets/books/' + k + '.jpg" style="width:100%;max-width:600px;border-radius:4px;margin:6px 0" />'; });
    }
    html += '<p>' + price + ' I pick the best photos and design every page by hand, with 2 rounds of edits.</p>'
      + btn + 'Start my book</a></p>'
      + '<p>Don\'t love the first draft? Full refund, before any edits.</p>'
      + '<p>Olga<br>ReMeet</p></div>';
    MailApp.sendEmail({ to: email, subject: 'Your book is one step away', htmlBody: html, inlineImages: inline, name: 'Olga from ReMeet', replyTo: 'olga@okad.agency' });
  } else {
    html += '<p>Hi! Just a quick note about your book.</p>'
      + (xmas ? '<p>To have it before Christmas, order by December 1.</p>' : '')
      + btn + 'Finish my order</a></p>'
      + '<p>Not sure about something? Just reply with your question, I read every email.</p><p>Olga<br>ReMeet</p></div>';
    MailApp.sendEmail({ to: email, subject: 'Still thinking about your book?', htmlBody: html, name: 'Olga from ReMeet', replyTo: 'olga@okad.agency' });
  }
}

function sendPhotoNudge(id, email) {
  var link = SITE + '/first_page/paid/?id=' + encodeURIComponent(id) + '&e=' + encodeURIComponent(email);
  MailApp.sendEmail({ to: email, subject: 'Your photos for the book', name: 'Olga from ReMeet', replyTo: 'olga@okad.agency',
    htmlBody: '<div style="font-family:Georgia,serif;color:#203027;font-size:17px;max-width:600px">'
      + '<p>Hi! I\'m ready to start your book as soon as your photos are in.</p>'
      + '<p>Just reply to this email with a link to your album (Google Photos, iCloud or Google Drive) or a zip. Or <a href="' + link + '" style="color:#334639;font-weight:bold">paste the link here</a>.</p>'
      + (new Date() < XMAS_DEADLINE ? '<p>For Christmas delivery, send them by December 1.</p>' : '')
      + '<p>Olga<br>ReMeet</p></div>' });
}

function markPaid(d) {
  setFields(d.id, { Status: 'PAID, waiting for photos', Total: d.total, Format: d.format, Style: d.style, 'Paid at': new Date() }, d);
  if (okEmail(d.email) && mayEmail('paid', d.id)) {
    var link = SITE + '/first_page/paid/?id=' + encodeURIComponent(d.id) + '&e=' + encodeURIComponent(d.email);
    MailApp.sendEmail({ to: d.email, subject: 'Your ReMeet book: add your photos', name: 'Olga from ReMeet', replyTo: 'olga@okad.agency',
      htmlBody: '<div style="font-family:Georgia,serif;color:#203027;font-size:17px;max-width:600px">'
        + '<p>Hi! Thank you for your order.</p>'
        + '<p>Now send me your photos. All of them is fine, I\'ll pick the best. Just reply to this email with a link to your album (Google Photos, iCloud or Google Drive) or a zip. Or paste the link here:</p>'
        + '<p><a href="' + link + '" style="color:#334639;font-weight:bold">Send my album link</a></p>'
        + '<p>Once your photos are in, your first draft comes to this email within 48 hours or less. Two rounds of edits are included.</p>'
        + (new Date() < XMAS_DEADLINE ? '<p>For Christmas delivery, send your photos by December 1.</p>' : '')
        + '<p>Olga<br>ReMeet</p></div>' });
  }
  try { sendTelegram(d, 'PAID $' + (d.total || '')); } catch (e) {}
  return { status: 'ok' };
}

function markDone(d) {
  var later = !!Number(d.photos_later);
  setFields(d.id, { Status: later ? 'PAID, photos later by email' : 'PHOTOS IN: design the book', Who: d.who, Title: d.title, Notes: d.notes, Photos: d.photos_count || undefined, Album: d.photos_link || undefined, Found: d.found || undefined }, d);
  var paidMailSent = !!CacheService.getScriptCache().get('paid_' + d.id);
  if (okEmail(d.email) && !(later && paidMailSent) && mayEmail(later ? 'welcome' : 'done', d.id)) {
    var body = later
      ? '<p>Hi! I\'m Olga, I\'ll be designing your book.</p>'
        + '<p>When you\'re ready, just reply to this email with a link to your album (Google Photos, iCloud or Google Drive) or attach a zip. All of them is fine, I pick the best.</p>'
        + '<p>Your first draft comes within 48 hours or less after that. Two rounds of edits are included.</p>'
        + (new Date() < XMAS_DEADLINE ? '<p>For Christmas delivery, send them by December 1.</p>' : '')
      : '<p>Hi! I got your album link.</p>'
        + '<p>Your first draft comes to this email within 48 hours or less. Look through it and reply with any changes, two rounds of edits are included. Nothing prints until you approve it.</p>'
        + '<p>Forgot some photos? Just reply with them or another link.</p>';
    MailApp.sendEmail({ to: d.email, subject: later ? 'Your ReMeet book: send me your photos anytime' : 'Got your photos', name: 'Olga from ReMeet', replyTo: 'olga@okad.agency',
      htmlBody: '<div style="font-family:Georgia,serif;color:#203027;font-size:17px;max-width:600px">' + body + '<p>Olga<br>ReMeet</p></div>' });
  }
  try { d.notes = (d.title ? 'Title: ' + d.title + '\n' : '') + (d.photos_link ? 'Album: ' + d.photos_link + '\n' : '') + (d.found ? 'Found me via: ' + d.found + '\n' : '') + (d.notes || ''); sendTelegram(d, later ? 'Paid, photos LATER by email' : 'Album link in, ready to design'); } catch (e) {}
  return { status: 'ok' };
}

// Free first spread: email + album link from the homepage. Olga sends the spread within 24 hours.
function freeSpread(d) {
  if (d._bot) {
    setFields(d.id, { Status: 'Bot', 'Bot?': d._bot, Album: d.album, Who: d.who || undefined, Page: d.page }, d);
    return { status: 'ok' };
  }
  setFields(d.id, { Status: 'FREE SPREAD: send within 24h', Album: d.album, Who: d.who || undefined, Page: d.page }, d);
  noteSource(d);
  try { d.photos_link = d.album; sendTelegram(d, 'FREE SPREAD request (send within 24h)'); } catch (e) {}
  return { status: 'ok' };
}

// Run once from the editor to grant Drive + Sheets access.
function setup() { rootFolder(); SpreadsheetApp.getActiveSpreadsheet(); }

// One-time: mark existing bot rows in the sheet. Run manually from the editor.
function markExistingBots() {
  var sheet = leadSheet(), lastRow = sheet.getLastRow(); if (lastRow < 2) return;
  var vals = sheet.getRange(2, 1, lastRow - 1, HEADERS.length).getValues();
  var botCol = col('Bot?'), count = 0;
  for (var i = 0; i < vals.length; i++) {
    var r = vals[i], email = String(r[col('Email') - 1] || '').toLowerCase().trim();
    if (!email || r[botCol - 1]) continue;
    var local = email.split('@')[0] || '', domain = email.split('@')[1] || '';
    var reason = '';
    for (var j = 0; j < BOT_EMAIL_PREFIXES.length; j++) { if (local === BOT_EMAIL_PREFIXES[j] || local.indexOf(BOT_EMAIL_PREFIXES[j]) === 0) { reason = 'corp prefix'; break; } }
    if (!reason && domain === 'gmail.com' && (local.replace(/[^.]/g, '').length >= 3)) reason = 'gmail dots';
    if (!reason) {
      var name = r[col('Name') - 1], who = r[col('Who') - 1], photos = r[col('Photos') - 1], album = r[col('Album') - 1];
      if (!name && !who && !photos && !album && /^(accounting|payable|billing|info|office|admin|contact|support|hello|sales|team)@/.test(email)) reason = 'generic + empty';
    }
    if (reason) {
      sheet.getRange(i + 2, botCol).setValue(reason);
      if (!r[col('Status') - 1] || r[col('Status') - 1] === 'Email only' || r[col('Status') - 1] === 'New') {
        sheet.getRange(i + 2, col('Status')).setValue('Bot');
      }
      count++;
    }
  }
  Logger.log('Marked ' + count + ' rows as bot');
}
