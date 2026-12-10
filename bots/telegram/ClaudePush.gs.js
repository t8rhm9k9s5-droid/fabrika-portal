var CP_API_VERSION = '2026-10-21';
var CP_HOUR_LIMIT = 25;
var CP_BATCH_MAX = 60000;
var CP_EVENT_TEXT_MAX = 12000;
var CP_CTX_MAX = 6000;
var CP_CTX_LINES = 10;
var CP_FLUSH_MAX_RUNS = 5;
var CP_FLUSH_BUDGET_MS = 200000;
var CP_WEBHOOK_BUDGET_MS = 2500;
var CP_BUF_MAX_AGE_MS = 6 * 3600000;
var CP_MAX_TRIES = 6;
var CP_LOG_KEEP = 2000, CP_RUNS_KEEP = 500, CP_DEAD_KEEP = 500;
var CP_SEEN_TTL = 21600;
var CP_CLAIM_MS = 240000;
var CP_ALERT_TTL = 3600;
var CP_SRC = { tg: 1, max: 1, mail: 1, group: 1 };
var CP_SHEETS = {
  cp_buf: ['id', 't', 'src', 'who', 'chat', 'tries', 'not_before', 'ev'],
  cp_log: ['id', 't', 'src', 'status', 'info'],
  cp_runs: ['t', 'events', 'http', 'ms', 'info'],
  cp_dead: ['id', 't', 'src', 'who', 'chat', 'tries', 'why', 'ev']
};
var CP_SS_MEMO = null;
function cp_props_() { return PropertiesService.getScriptProperties(); }
function cp_prop_(k) { return String(cp_props_().getProperty(k) || '').trim(); }
function cp_mode_() { return cp_prop_('MODE') === 'google'; }
function cp_enabled() { return /^https:\/\//.test(cp_prop_('CLAUDE_FIRE_URL')) && cp_prop_('CLAUDE_FIRE_TOKEN').length > 0; }
function cp_botName_() {
  var n = cp_prop_('BOT_NAME'); if (n) return n;
  if (cp_prop_('TG_TOKEN')) return 'Telegram';
  if (cp_prop_('MAX_TOKEN')) return 'MAX';
  return 'бот';
}
function cp_sheetId_() {
  var id = cp_prop_('SVC_SHEET_ID'); if (id) return id;
  if (typeof SS_ID === 'string' && /^[\w-]{20,}$/.test(SS_ID)) return SS_ID;
  var lock = LockService.getScriptLock(), got = lock.tryLock(10000);
  try {
    id = cp_prop_('SVC_SHEET_ID'); if (id) return id;
    var ss = SpreadsheetApp.create('Фабрика — ' + cp_botName_() + ' — служебная');
    id = ss.getId(); cp_props_().setProperty('SVC_SHEET_ID', id);
    return id;
  } finally { if (got) lock.releaseLock(); }
}
function cp_ss_() { if (!CP_SS_MEMO) CP_SS_MEMO = SpreadsheetApp.openById(cp_sheetId_()); return CP_SS_MEMO; }
function cp_sheet_(name) {
  var ss = cp_ss_(), sh = ss.getSheetByName(name);
  if (!sh) { sh = ss.insertSheet(name); sh.appendRow(CP_SHEETS[name]); }
  else if (sh.getLastRow() === 0) sh.appendRow(CP_SHEETS[name]);
  return sh;
}
function cp_cell_(v) { v = v == null ? '' : v; if (typeof v === 'object' && !(v instanceof Date)) v = JSON.stringify(v); v = String(v); return v.length > 49000 ? v.slice(0, 49000) : v; }
function cp_mask_(s) {
  s = String(s == null ? '' : s);
  var tk = cp_prop_('CLAUDE_FIRE_TOKEN'), url = cp_prop_('CLAUDE_FIRE_URL');
  if (tk) s = s.split(tk).join('[токен]');
  if (url) s = s.split(url).join('[адрес]');
  return s
    .replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[почта]')
    .replace(/\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b/g, '[ip]')
    .replace(/(^|[^\d])(\+?\d[\d\s()\-]{8,}\d)(?!\d)/g, '$1[телефон]')
    .replace(/sk-ant-[\w-]+|trig_[\w-]+/g, '[токен]');
}
function cp_logRow_(id, src, status, info) {
  try {
    var sh = cp_sheet_('cp_log');
    sh.appendRow([cp_cell_(id), new Date(), cp_cell_(src), cp_cell_(status), cp_cell_(cp_mask_(info || '').slice(0, 300))]);
    var n = sh.getLastRow(); if (n > CP_LOG_KEEP + 200) sh.deleteRows(2, n - 1 - CP_LOG_KEEP);
  } catch (e) { console.log('cp_log: ' + (e && e.message || e)); }
}
function cp_runRow_(events, http, ms, info) {
  try {
    var sh = cp_sheet_('cp_runs');
    sh.appendRow([new Date(), Number(events) || 0, Number(http) || 0, Number(ms) || 0, cp_cell_(cp_mask_(info || '').slice(0, 300))]);
    var n = sh.getLastRow(); if (n > CP_RUNS_KEEP + 100) sh.deleteRows(2, n - 1 - CP_RUNS_KEEP);
  } catch (e) { console.log('cp_runs: ' + (e && e.message || e)); }
}
function cp_runsLastHour_(nowMs) {
  var sh = cp_sheet_('cp_runs'), n = sh.getLastRow(); if (n < 2) return 0;
  var from = Math.max(2, n - 199), V = sh.getRange(from, 1, n - from + 1, 3).getValues(), c = 0, lim = nowMs - 3600000;
  for (var i = 0; i < V.length; i++) { var t = V[i][0] instanceof Date ? V[i][0].getTime() : new Date(V[i][0]).getTime(); if (t >= lim && Number(V[i][2]) !== 0) c++; }
  return c;
}
function cp_backoffUntil_() { try { return Number(CacheService.getScriptCache().get('cp:backoff') || 0); } catch (e) { return 0; } }
function cp_backoff_(retryAfter, nowMs) {
  var sec = 120, v = String(retryAfter || '').trim();
  if (/^\d+$/.test(v)) sec = Number(v); else if (v) { var d = new Date(v).getTime(); if (!isNaN(d)) sec = Math.round((d - nowMs) / 1000); }
  sec = Math.max(30, Math.min(3600, sec || 120));
  try { CacheService.getScriptCache().put('cp:backoff', String(nowMs + sec * 1000), sec); } catch (e) { }
  return sec;
}
function cp_hourLimit_() { var n = Number(cp_prop_('CP_HOUR_LIMIT')); return n >= 1 && n <= 30 ? Math.floor(n) : CP_HOUR_LIMIT; }
function cp_canSend_(k, nowMs) { return cp_backoffUntil_() <= nowMs && cp_runsLastHour_(nowMs) + k <= cp_hourLimit_(); }
function cp_line_(s, max) { return String(s == null ? '' : s).replace(/[\r\n\t]+/g, ' ').trim().slice(0, max || 200); }
function cp_hash_(s) { return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, Utilities.newBlob(String(s)).getBytes()).slice(0, 8).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join(''); }
function cp_norm_(ev) {
  if (!ev || typeof ev !== 'object') return null;
  var src = cp_line_(ev.src, 10).toLowerCase(); if (!CP_SRC[src]) return null;
  var text = String(ev.text == null ? '' : ev.text).replace(/\r\n?/g, '\n').trim();
  var ctx = Array.isArray(ev.ctx) ? ev.ctx.filter(function (x) { return x != null && String(x).trim(); }).slice(-CP_CTX_LINES).map(function (x) { return cp_line_(x, 500); }) : [];
  if (!text && !ctx.length) return null;
  var who = cp_line_(ev.who), chat = cp_line_(ev.chat);
  var id = cp_line_(ev.id, 120) || ('h' + cp_hash_(src + '|' + who + '|' + chat + '|' + text));
  return { src: src, who: who, chat: chat, id: id, text: text.length > CP_EVENT_TEXT_MAX ? text.slice(0, CP_EVENT_TEXT_MAX) + '…' : text, ctx: ctx };
}
function cp_eventText_(e) {
  var body = e.text.split('\n').map(function (l) { return /^-{5,}\s*$/.test(l) ? '— — —' : /^FABRIKA-PUSH/.test(l) ? '·' + l : l; }).join('\n');
  if (e.ctx && e.ctx.length) {
    var c = '', i; for (i = 0; i < e.ctx.length && c.length < CP_CTX_MAX; i++) c += '• ' + e.ctx[i].replace(/^-{5,}\s*$/, '— — —') + '\n';
    body += (body ? '\n\n' : '') + '[контекст: последние сообщения]\n' + c.replace(/\n$/, '');
  }
  return 'src=' + e.src + '\nwho=' + e.who + '\nchat=' + e.chat + '\nid=' + e.id + '\n\n' + body;
}
function cp_batchText_(events) { return 'FABRIKA-PUSH v1\n' + events.map(cp_eventText_).join('\n-----\n'); }
function cp_send_(events) {
  var t0 = Date.now(), text = cp_batchText_(events);
  try {
    var r = fm_fetch_(cp_prop_('CLAUDE_FIRE_URL'), {
      method: 'post', contentType: 'application/json', muteHttpExceptions: true, followRedirects: false,
      headers: { Authorization: 'Bearer ' + cp_prop_('CLAUDE_FIRE_TOKEN'), 'anthropic-version': CP_API_VERSION },
      payload: JSON.stringify({ text: text })
    });
    var code = r.getResponseCode(), ms = Date.now() - t0, body = String(r.getContentText() || ''), info = '', ra = '';
    if (code >= 200 && code < 300) { try { info = 'session ' + (JSON.parse(body).claude_code_session_id || '?'); } catch (e1) { info = 'ok'; } }
    else {
      try { var j = JSON.parse(body); info = (j.error && (j.error.type + ': ' + j.error.message)) || body.slice(0, 200); } catch (e2) { info = body.slice(0, 200); }
      if (code === 429) { var H = r.getAllHeaders ? r.getAllHeaders() : (r.getHeaders ? r.getHeaders() : {}); for (var k in H) if (String(k).toLowerCase() === 'retry-after') ra = String(H[k]); }
    }
    return { ok: code >= 200 && code < 300, code: code, ms: ms, info: cp_mask_(info).slice(0, 200), retryAfter: ra };
  } catch (e) { return { ok: false, code: 0, ms: Date.now() - t0, info: cp_mask_(String(e && e.message || e)).slice(0, 200), retryAfter: '' }; }
}
function cp_seen_(id) {
  try { if (CacheService.getScriptCache().get('cp:id:' + id)) return true; } catch (e) { }
  var sh = cp_sheet_('cp_log'), n = sh.getLastRow(); if (n < 2) return false;
  var hits = sh.getRange(2, 1, n - 1, 1).createTextFinder(String(id)).matchEntireCell(true).findAll();
  for (var i = 0; i < hits.length; i++) if (String(sh.getRange(hits[i].getRow(), 4).getValue()) !== 'fail') return true;
  return false;
}
function cp_markSeen_(id) { try { CacheService.getScriptCache().put('cp:id:' + id, '1', CP_SEEN_TTL); } catch (e) { } }
function cp_findRow_(name, id) {
  var sh = cp_sheet_(name), n = sh.getLastRow(); if (n < 2) return 0;
  var f = sh.getRange(2, 1, n - 1, 1).createTextFinder(String(id)).matchEntireCell(true).findNext();
  return f ? f.getRow() : 0;
}
function cp_bufAdd_(e, nowMs, nb) {
  cp_sheet_('cp_buf').appendRow([cp_cell_(e.id), new Date(nowMs), e.src, cp_cell_(e.who), cp_cell_(e.chat), 0, nb || 0, cp_cell_(JSON.stringify(e))]);
  try { CacheService.getScriptCache().remove('cp:empty'); } catch (e0) { }
}
function cp_bufEmptyFlag_() { try { return CacheService.getScriptCache().get('cp:empty') === '1'; } catch (e) { return false; } }
function cp_bufEmptySet_() { try { CacheService.getScriptCache().put('cp:empty', '1', CP_SEEN_TTL); } catch (e) { } }
function cp_bufRead_() {
  var sh = cp_sheet_('cp_buf'), n = sh.getLastRow(), out = []; if (n < 2) return out;
  var V = sh.getRange(2, 1, n - 1, 8).getValues();
  for (var i = 0; i < V.length; i++) {
    var raw = String(V[i][7] || ''), ev = null; try { ev = JSON.parse(raw); } catch (e) { ev = null; }
    var t = V[i][1] instanceof Date ? V[i][1].getTime() : new Date(V[i][1]).getTime();
    out.push({ row: i + 2, id: String(V[i][0]), t: isNaN(t) ? 0 : t, src: String(V[i][2]), tries: Number(V[i][5]) || 0, nb: Number(V[i][6]) || 0, ev: ev && typeof ev === 'object' ? ev : null, raw: raw });
  }
  return out;
}
function cp_bufDel_(ids) {
  var sh = cp_sheet_('cp_buf');
  for (var i = 0; i < ids.length; i++) { var r = cp_findRow_('cp_buf', ids[i]); if (r > 1) sh.deleteRow(r); }
}
function cp_bufRetry_(items, nowMs, code) {
  var sh = cp_sheet_('cp_buf');
  for (var i = 0; i < items.length; i++) {
    var r = cp_findRow_('cp_buf', items[i].id); if (r < 2) continue;
    var tries = items[i].tries + 1, min = code >= 400 && code < 500 ? 30 : Math.min(60, Math.pow(2, tries));
    sh.getRange(r, 6, 1, 2).setValues([[tries, nowMs + min * 60000]]);
  }
}
function cp_bufDelRows_(rowsArr) {
  var sh = cp_sheet_('cp_buf'), R = rowsArr.slice().sort(function (a, b) { return b - a; });
  for (var i = 0; i < R.length; i++) if (R[i] > 1) sh.deleteRow(R[i]);
}
function cp_deadLetter_(items, nowMs) {
  var sh = cp_sheet_('cp_dead'), L = [];
  for (var i = 0; i < items.length; i++) {
    var x = items[i].x, raw = x.raw || (x.ev ? JSON.stringify(x.ev) : '');
    try { sh.appendRow([cp_cell_(x.id || '?'), new Date(x.t || nowMs), cp_cell_(x.src), cp_cell_(x.ev && x.ev.who), cp_cell_(x.ev && x.ev.chat), x.tries, cp_cell_(items[i].why), cp_cell_(raw)]); }
    catch (e) { console.log('cp_dead: ' + (e && e.message || e)); }
    cp_logRow_(x.id || '-', x.src, 'dead', items[i].why + ' — в cp_dead');
    L.push((x.src || '?') + ' ' + (x.id || '?') + ' (' + items[i].why + ')');
  }
  try { var n = sh.getLastRow(); if (n > CP_DEAD_KEEP + 100) sh.deleteRows(2, n - 1 - CP_DEAD_KEEP); } catch (e1) { }
  return '⚠️ Push к Claude (' + cp_botName_() + '): не доставлено ' + items.length + ' событий — лист cp_dead служебной таблицы: ' + L.slice(0, 5).join('; ') + (L.length > 5 ? ' …' : '') + '. Вернуть в очередь: cp_retryDead() в редакторе.';
}
function cp_alert_(text) {
  try { var c = CacheService.getScriptCache(); if (c.get('cp:alert') === '1') { console.log('cp_alert: отложено (не чаще раза в час)'); return false; } c.put('cp:alert', '1', CP_ALERT_TTL); } catch (e) { }
  text = cp_mask_(text);
  var fn = typeof ob_alert_ === 'function' ? ob_alert_ : null;
  if (fn) { try { fn(text); return true; } catch (e1) { console.log('cp_alert: функция проекта: ' + (e1 && e1.message || e1)); } }
  console.log(text);
  return false;
}
function cp_retryDead(id) { editorOnly_(); /* 10.12.2026 ревью TG-4: только из редактора */
  if (!cp_mode_()) return 0;
  var lock = LockService.getScriptLock(); if (!lock.tryLock(10000)) return 0;
  try {
    var sh = cp_sheet_('cp_dead'), n = sh.getLastRow(), k = 0; if (n < 2) return 0;
    var V = sh.getRange(2, 1, n - 1, 8).getValues();
    for (var i = V.length - 1; i >= 0; i--) {
      if (id && String(V[i][0]) !== String(id)) continue;
      var ev = null; try { ev = JSON.parse(String(V[i][7] || '')); } catch (e) { ev = null; }
      if (!ev || !ev.id) { continue; }
      cp_bufAdd_(ev, Date.now(), 0); sh.deleteRow(i + 2); k++;
      cp_logRow_(ev.id, ev.src, 'buf', 'возвращено из cp_dead вручную');
    }
    return k;
  } finally { lock.releaseLock(); }
}
function cp_push(ev, now) { gsrOnly_(); /* 10.12.2026 ревью TG-4: не со страницы (google.script.run) */
  if (!cp_mode_()) return false;
  var t0 = Date.now(), e = cp_norm_(ev);
  if (!e) { cp_logRow_('?', ev && ev.src, 'bad', 'нет текста или источника'); return false; }
  var lock = LockService.getScriptLock(), got = false;
  try { got = lock.tryLock(2000); } catch (e0) { got = false; }
  var on = cp_enabled(), direct = false;
  try {
    if (cp_seen_(e.id)) { cp_logRow_(e.id, e.src, 'dup', ''); return true; }
    direct = got && !!now && on && Date.now() - t0 <= CP_WEBHOOK_BUDGET_MS && cp_canSend_(1, t0);
    try { cp_bufAdd_(e, t0, direct ? t0 + 120000 : 0); }
    catch (e1) { cp_logRow_(e.id, e.src, 'fail', 'буфер не записан: ' + (e1 && e1.message || e1)); return false; }
    cp_markSeen_(e.id);
  } finally { if (got) lock.releaseLock(); }
  if (!on) { cp_logRow_(e.id, e.src, 'buf-off', 'push не настроен'); return false; }
  if (!direct) { cp_logRow_(e.id, e.src, 'buf', now ? (got ? 'лимит или время — через cp_flush' : 'замок занят — через cp_flush') : ''); return true; }
  try {
    var res = cp_send_([e]);
    cp_runRow_(1, res.code, res.ms, res.ok ? res.info : 'http ' + res.code + ' ' + res.info);
    if (res.ok) { cp_bufDel_([e.id]); cp_logRow_(e.id, e.src, 'sent', res.info); return true; }
    if (res.code === 429) cp_backoff_(res.retryAfter, Date.now());
    cp_bufRetry_([{ id: e.id, tries: 0 }], Date.now(), res.code === 429 ? 0 : res.code);
    cp_logRow_(e.id, e.src, res.code === 0 ? 'uncertain' : 'buf', res.code === 0 ? 'сеть: исход неизвестен, повтор по not_before (дубль Claude отсеет по id)' : 'сразу не ушло: http ' + res.code);
  } catch (e2) { cp_logRow_(e.id, e.src, 'err', 'после отправки: ' + (e2 && e2.message || e2)); }
  return true;
}
function cp_flush(budgetMs) { GSR_IN_ = true; /* 10.12.2026 ревью TG-4: вход таймера */
  if (!cp_mode_() || !cp_enabled()) return 0;
  if (cp_bufEmptyFlag_()) return 0;
  var budget = Number(budgetMs) > 0 ? Math.min(CP_FLUSH_BUDGET_MS, Number(budgetMs)) : CP_FLUSH_BUDGET_MS;
  var t0 = Date.now(), sent = 0, lock = LockService.getScriptLock();
  if (cp_backoffUntil_() > t0) return 0;
  if (!lock.tryLock(5000)) return 0;
  var batches = [], alert = '';
  try {
    var all = cp_bufRead_(), ready = [], dead = [], dupRows = [], seen = {}, i;
    if (!all.length) { cp_bufEmptySet_(); return 0; }
    all.sort(function (a, b) { return a.t - b.t; });
    for (i = 0; i < all.length; i++) {
      var x = all[i];
      if (!x.ev || !x.id) { dead.push({ x: x, why: 'битая строка' }); continue; }
      if (seen[x.id]) { dupRows.push(x.row); continue; }
      seen[x.id] = 1;
      if (t0 - x.t > CP_BUF_MAX_AGE_MS) { dead.push({ x: x, why: 'старше 6 ч' }); continue; }
      if (x.tries >= CP_MAX_TRIES) { dead.push({ x: x, why: 'попыток ' + x.tries }); continue; }
      if (x.nb > t0) continue;
      ready.push(x);
    }
    if (dead.length) alert = cp_deadLetter_(dead, t0);
    var del = dupRows.concat(dead.map(function (d) { return d.x.row; }));
    if (del.length) cp_bufDelRows_(del);
    while (ready.length && batches.length < CP_FLUSH_MAX_RUNS) {
      var batch = [], len = 'FABRIKA-PUSH v1\n'.length;
      while (ready.length) {
        var et = cp_eventText_(ready[0].ev), add = et.length + (batch.length ? 7 : 0);
        if (batch.length && len + add > CP_BATCH_MAX) break;
        batch.push(ready.shift()); len += add;
      }
      batches.push(batch);
    }
    if (batches.length) {
      var claim = {}; batches.forEach(function (b) { b.forEach(function (x) { claim[x.id] = 1; }); });
      var sh = cp_sheet_('cp_buf'), n = sh.getLastRow();
      if (n >= 2) { var V = sh.getRange(2, 1, n - 1, 7).getValues(), col = V.map(function (r) { return [claim[String(r[0])] ? t0 + CP_CLAIM_MS : r[6]]; }); sh.getRange(2, 7, n - 1, 1).setValues(col); }
    }
  } catch (e) { cp_logRow_('-', '-', 'err', 'cp_flush: ' + (e && e.message || e)); batches = []; }
  finally { lock.releaseLock(); }
  if (alert) cp_alert_(alert);
  var k = 0;
  while (k < batches.length && Date.now() - t0 < budget && cp_canSend_(1, Date.now())) {
    var B = batches[k], res = cp_send_(B.map(function (b) { return b.ev; })), now = Date.now(), okB = false;
    k++;
    cp_runRow_(B.length, res.code, res.ms, res.ok ? res.info : 'http ' + res.code + ' ' + res.info);
    if (!lock.tryLock(15000)) { cp_logRow_('-', B[0].src, 'err', 'cp_flush: замок занят после отправки (' + B.length + ' событий, http ' + res.code + ') — повтор после аренды'); break; }
    try {
      if (res.ok) { cp_bufDel_(B.map(function (b) { return b.id; })); B.forEach(function (b) { cp_logRow_(b.id, b.src, 'sent', res.info); }); sent++; okB = true; }
      else {
        if (res.code === 429) { cp_backoff_(res.retryAfter, now); cp_bufRetry_(B, now, 0); }
        else cp_bufRetry_(B, now, res.code);
        if (res.code === 0) cp_logRow_('-', B[0].src, 'uncertain', 'сеть: исход неизвестен, событий ' + B.length + ' (' + B.slice(0, 5).map(function (b) { return b.id; }).join(', ') + (B.length > 5 ? ' …' : '') + '), повтор по not_before');
      }
    } finally { lock.releaseLock(); }
    if (!okB) break;
  }
  if (k < batches.length) cp_release_(batches.slice(k));
  return sent;
}
function cp_release_(batches) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(15000)) return;
  try {
    var sh = cp_sheet_('cp_buf'), ids = {}; batches.forEach(function (b) { b.forEach(function (x) { ids[x.id] = x.nb || 0; }); });
    var n = sh.getLastRow(); if (n < 2) return;
    var V = sh.getRange(2, 1, n - 1, 7).getValues(), col = V.map(function (r) { var k = String(r[0]); return [ids.hasOwnProperty(k) ? ids[k] : r[6]]; });
    sh.getRange(2, 7, n - 1, 1).setValues(col);
  } catch (e) { console.log('cp_release: ' + (e && e.message || e)); }
  finally { lock.releaseLock(); }
}
var CP_FIRE_TOKEN_PASTE = '';
function cp_setupFire() { editorOnly_(); /* 10.12.2026 ревью TG-4: только из редактора */
  var p = PropertiesService.getScriptProperties();
  p.setProperty('CLAUDE_FIRE_URL', 'https://api.anthropic.REDACTED_B64_33');
  p.setProperty('CP_HOUR_LIMIT', '15');
  if (String(CP_FIRE_TOKEN_PASTE).trim()) p.setProperty('CLAUDE_FIRE_TOKEN', String(CP_FIRE_TOKEN_PASTE).trim());
  console.log('CLAUDE_FIRE_URL задан; CP_HOUR_LIMIT=15; ключ: ' + (p.getProperty('CLAUDE_FIRE_TOKEN') ? 'ЕСТЬ' : 'НЕТ — вставьте и запустите ещё раз') + '; MODE=' + p.getProperty('MODE') + '; push включён: ' + cp_enabled());
}
