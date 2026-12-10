var SS_ID = 'REDACTED_ID_5';
var BOT_DIR = 'Фабрика — боты', MAX_DIR = 'MAX', MOVE_PARENT = 'Фабрика — портал';
var SHEETS = {
  max_in:   ['key', 't', 'type', 'status', 'tries', 'err', 'done_t', 'body'],
  post_ids: ['id', 't', 'status', 'cid', 'title', 'mid', 'err'],
  groups:   ['cid', 'title', 'on', 'appr', 'channel', 't0', 't'],
  settings: ['k', 'v'],
  log:      ['t', 'k', 'msg']
};
function ss_() { return SpreadsheetApp.openById(st_ssId()); }
function st_ssId() { var v = String(PropertiesService.getScriptProperties().getProperty('SVC_SHEET_ID') || '').trim(); return /^[\w-]{20,}$/.test(v) ? v : SS_ID; }
function sheet_(name) {
  var s = ss_(), sh = s.getSheetByName(name);
  if (!sh) { sh = s.insertSheet(name); if (SHEETS[name]) sh.appendRow(SHEETS[name]); }
  return sh;
}
function cell_(v) { v = v == null ? '' : v; if (v instanceof Date) return v; if (typeof v === 'object') v = JSON.stringify(v); v = String(v); return v.length > 49000 ? v.slice(0, 49000) : v; }
function findRow_(name, key) {
  var sh = sheet_(name), f = sh.getRange(1, 1, Math.max(sh.getLastRow(), 1), 1).createTextFinder(String(key)).matchEntireCell(true).findNext();
  if (!f || f.getRow() === 1) return null;
  var r = f.getRow(); return { row: r, vals: sh.getRange(r, 1, 1, sh.getLastColumn()).getValues()[0] };
}
function setCols_(name, row, obj) {
  var sh = sheet_(name), hdr = SHEETS[name];
  Object.keys(obj).forEach(function (k) { var c = hdr.indexOf(k); if (c >= 0) sh.getRange(row, c + 1).setValue(cell_(obj[k])); });
}
function logRow_(k, msg) {
  try {
    var sh = sheet_('log'); sh.appendRow([new Date(), cell_(k), cell_(String(msg).slice(0, 500))]);
    if (sh.getLastRow() > 2200) sh.deleteRows(2, 200);
  } catch (e) { console.log('log: ' + e + ' · ' + k + ' ' + msg); }
}
function inPut_(key, type, body) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(20000)) return { ok: false, err: 'замок' };
  try {
    if (findRow_('max_in', key)) return { ok: true, dup: true };
    var b = String(body == null ? '' : body);
    if (b.length > ST_CELL_MAX) { var ref = st_bodyStore(key, b); if (!ref) return { ok: false, err: 'тело ' + b.length + ' знаков не сохранено на Диске' }; b = ref; }
    sheet_('max_in').appendRow([cell_(key), new Date(), cell_(type), 'new', 0, '', '', b]);
    return { ok: true, dup: false };
  } catch (e) { return { ok: false, err: String(e) }; }
  finally { lock.releaseLock(); }
}
function st_inScan(test, limit) {
  var sh = sheet_('max_in'), n = sh.getLastRow(), out = []; if (n < 2) return out;
  var V = sh.getRange(2, 4, n - 1, 4).getValues();
  for (var i = 0; i < V.length && out.length < (limit || 20); i++) {
    var took = V[i][3] instanceof Date ? V[i][3].getTime() : (Date.parse(String(V[i][3] || '').replace(/"/g, '')) || 0);
    if (test(String(V[i][0]), Number(V[i][1]) || 0, took, i + 2)) out.push(i + 2);
  }
  return out;
}
// 10.12.2026 (аудит): резерв id — свой короткий замок (замок пользователя), а не общий замок скрипта.
// Общий замок держат минутный тик, очередь событий и запись истории на Диск (десятки секунд) — отсюда
// «не удалось зарезервировать id (замок/таблица)» 2–5 раз подряд. Повтор внутри бота — postReserveRetry_.
var ST_RES_INFO = null;
function postReserve_(id, cid, title) {
  ST_RES_INFO = null;
  var lock = LockService.getUserLock(), got = false; try { got = lock.tryLock(8000); } catch (e0) { got = false; }
  if (!got) { ST_RES_INFO = { why: 'замок' }; return 'err'; }
  try {
    var r = findRow_('post_ids', id);
    if (r && (r.vals[2] === 'sent' || r.vals[2] === 'pending')) { ST_RES_INFO = { st: String(r.vals[2]), t: r.vals[1] instanceof Date ? r.vals[1].getTime() : 0, mid: String(r.vals[5] || '') }; return 'dup'; }
    if (r) { setCols_('post_ids', r.row, { t: new Date(), status: 'pending', cid: cid, title: title, err: '' }); return 'ok'; }
    sheet_('post_ids').appendRow([cell_(id), new Date(), 'pending', cell_(cid), cell_(title), '', '']);
    return 'ok';
  } catch (e) { ST_RES_INFO = { why: 'таблица: ' + String(e).slice(0, 120) }; return 'err'; }
  finally { lock.releaseLock(); }
}
function postReserveRetry_(id, cid, title) {
  var rs = 'err';
  for (var i = 0; i < 3; i++) { rs = postReserve_(id, cid, title); if (rs !== 'err') return rs; if (i < 2) Utilities.sleep(1500 * (i + 1)); }
  logRow_('err', 'post_ids: резерв ' + id + ' не удался после 3 попыток (' + ((ST_RES_INFO || {}).why || '?') + ')');
  return rs;
}
function postDupErr_(extra) {                                                          // 'dup': «отправлено» или «начато и не подтверждено» — это разные случаи
  var o = extra || {}, I = ST_RES_INFO || {};
  if (I.st === 'pending') { o.ok = false; o.pending = true; o.error = 'отправка с этим id начата ' + (I.t ? Utilities.formatDate(new Date(I.t), 'Europe/Moscow', 'dd.MM HH:mm:ss') : '') + ' и не подтверждена — проверьте группу/личку (hist), прежде чем слать с новым id'; return o; }
  o.ok = false; o.error = 'уже отправлено (id)'; if (I.mid) o.mid = I.mid; return o;
}
function postMark_(id, status, mid, err) {                                             // 10.12.2026: ошибка таблицы после отправки не должна превращать «ушло» в «ошибка»
  for (var i = 0; i < 2; i++) {
    try { var r = findRow_('post_ids', id); if (!r) return false; setCols_('post_ids', r.row, { status: status, mid: mid || '', err: err || '' }); return true; }
    catch (e) { if (i) { try { logRow_('err', 'post_ids: метка ' + id + ' (' + status + '): ' + e); } catch (x) { } return false; } Utilities.sleep(1000); }
  }
  return false;
}
function folder_(path) {
  var f = DriveApp.getRootFolder();
  String(path).split('/').filter(String).forEach(function (n) { var it = f.getFoldersByName(n); f = it.hasNext() ? it.next() : f.createFolder(n); });
  return f;
}
function maxDir_(sub) { return folder_(BOT_DIR + '/' + MAX_DIR + (sub ? '/' + sub : '')); }
function jget_(sub, name, def) {
  var it = maxDir_(sub).getFilesByName(name); if (!it.hasNext()) return def;
  try { return JSON.parse(it.next().getBlob().getDataAsString('UTF-8')); } catch (e) { logRow_('err', 'файл ' + sub + '/' + name + ': ' + e); return def; }
}
function jput_(sub, name, obj) {
  try {
    var d = maxDir_(sub), s = JSON.stringify(obj), it = d.getFilesByName(name);
    if (it.hasNext()) it.next().setContent(s); else d.createFile(name, s, 'application/json');
    return true;
  } catch (e) { logRow_('err', 'запись ' + sub + '/' + name + ': ' + e); return false; }
}
function jrmw_(sub, name, def, fn) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(20000)) return false;
  try { var cur = jget_(sub, name, def), nw = fn(cur); if (nw === null || nw === undefined) return cur; return jput_(sub, name, nw) ? nw : false; }
  finally { lock.releaseLock(); }
}
function kcmdBytes_() {
  var k = String(PropertiesService.getScriptProperties().getProperty('K_CMD') || '').trim().toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(k)) return null;
  var b = []; for (var i = 0; i < 64; i += 2) { var x = parseInt(k.substr(i, 2), 16); b.push(x > 127 ? x - 256 : x); } return b;
}
function int4_(i) { return [(i >>> 24) & 255, (i >>> 16) & 255, (i >>> 8) & 255, i & 255].map(function (x) { return x > 127 ? x - 256 : x; }); }
function t14open_(key, s) {
  s = String(s || ''); if (s.indexOf('T14B1.') !== 0) return null;
  var raw = Utilities.base64Decode(s.slice(6)), nonce = raw.slice(0, 16), tag = raw.slice(16, 48), ct = raw.slice(48);
  var mac = Utilities.computeHmacSha256Signature(nonce.concat(ct), key);
  var diff = 0; for (var i = 0; i < 32; i++) diff |= (mac[i] ^ tag[i]); if (diff) return null;
  var out = new Array(ct.length), blk = null;
  for (var j = 0; j < ct.length; j++) {
    if ((j & 31) === 0) blk = Utilities.computeHmacSha256Signature(nonce.concat(int4_(j >>> 5)), key);
    out[j] = ((ct[j] ^ blk[j & 31]) << 24) >> 24;
  }
  return Utilities.newBlob(out).getDataAsString('UTF-8');
}
function moveImport_(id) {
  var key = kcmdBytes_(); if (!key) return { ok: false, err: 'нет K_CMD в свойствах скрипта' };
  var src = folder_(MOVE_PARENT + '/Перенос MAX ' + id), mi = src.getFilesByName('manifest.bin');
  if (!mi.hasNext()) return { ok: false, err: 'копия ещё не готова (нет manifest.bin)' };
  var man = JSON.parse(t14open_(key, mi.next().getBlob().getDataAsString()) || 'null'); if (!man) return { ok: false, err: 'manifest не открылся (ключ?)' };
  var st = jget_('move', '_import.json', { done: {} }), t0 = Date.now(), bad = [];
  var same = function (f) { var d = st.done[f.name]; return !!d && (f.sha ? d.sha === f.sha : d.id === id); };
  man.files.forEach(function (f) {
    if (f.skipped || same(f) || Date.now() - t0 > 240000) return;
    var it = src.getFilesByName(f.name.replace(/\//g, '__') + '.bin'); if (!it.hasNext()) { bad.push(f.name + ': нет файла'); return; }
    var txt = t14open_(key, it.next().getBlob().getDataAsString()); if (txt === null) { bad.push(f.name + ': подпись'); return; }
    var h = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, Utilities.newBlob(txt).getBytes()).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
    if (f.sha && h !== f.sha) { bad.push(f.name + ': sha'); return; }
    var d = maxDir_('move'), nm = f.name.replace(/\//g, '__'), ex = d.getFilesByName(nm);
    if (ex.hasNext()) ex.next().setContent(txt); else d.createFile(nm, txt, 'application/json');
    st.done[f.name] = { sha: h, t: new Date().toISOString(), id: id };
  });
  jput_('move', '_import.json', st);
  var left = man.files.filter(function (f) { return !f.skipped && !same(f); }).length;
  logRow_('move', 'перенос ' + id + ': готово ' + Object.keys(st.done).length + ', осталось ' + left + (bad.length ? ', ошибки: ' + bad.join('; ') : ''));
  return { ok: !bad.length, done: Object.keys(st.done).length, left: left, bad: bad };
}
function st_randBytes16() {
  var h = (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, '').slice(0, 32), b = [];
  for (var i = 0; i < 32; i += 2) { var x = parseInt(h.substr(i, 2), 16); b.push(x > 127 ? x - 256 : x); }
  return b;
}
function st_t14seal(key, data) {
  var raw = typeof data === 'string' ? Utilities.newBlob(data).getBytes() : (data || []);
  var nonce = st_randBytes16(), ct = new Array(raw.length), blk = null;
  for (var j = 0; j < raw.length; j++) {
    if ((j & 31) === 0) blk = Utilities.computeHmacSha256Signature(nonce.concat(int4_(j >>> 5)), key);
    ct[j] = ((raw[j] ^ blk[j & 31]) << 24) >> 24;
  }
  var tag = Utilities.computeHmacSha256Signature(nonce.concat(ct), key);
  return 'T14B1.' + Utilities.base64Encode(nonce.concat(tag).concat(ct));
}
function st_t14openAll(key, text) {
  var out = [];
  String(text || '').split(/\r?\n/).forEach(function (line) {
    line = line.trim(); if (!line) return;
    out.push(line.indexOf('T14B1.') === 0 ? t14open_(key, line) : null);
  });
  return out;
}
function st_sheetFor(name, hdr) {
  var s = ss_(), sh = s.getSheetByName(name);
  if (!sh) { sh = s.insertSheet(name); if (hdr && hdr.length) sh.appendRow(hdr); }
  return sh;
}
var ST_RETRY_MS = 45000;
var ST_CELL_MAX = 49000;
function st_inClaim(limit, tries, staleMs) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(15000)) return [];
  try {
    var sh = sheet_('max_in'), now = Date.now(), max = tries || 5, stale = staleMs || 360000, dead = [];
    var rows = st_inScan(function (st, tr, took, row) {
      if (st === 'new') return true;
      if (st === 'fail') return tr < max && (!took || now - took >= ST_RETRY_MS);
      if (st === 'work' && (!took || now - took > stale)) { if (tr < max) return true; dead.push(row); }
      return false;
    }, limit || 5), out = [];
    dead.forEach(function (r) { setCols_('max_in', r, { status: 'dead', err: 'uncertain: выполнение оборвано на попытке ' + max + ' (лимит времени?) — исход неизвестен' }); });
    if (dead.length) logRow_('err', 'очередь: ' + dead.length + ' событий закрыто как dead (uncertain) — обрыв на последней попытке');
    rows.forEach(function (r) {
      var v = sh.getRange(r, 1, 1, 8).getValues()[0], tr = (Number(v[4]) || 0) + 1;
      out.push({ row: r, key: String(v[0]), type: String(v[2]), tries: tr, body: String(v[7]) });
      setCols_('max_in', r, { status: 'work', tries: tr, done_t: new Date() });
    });
    return out;
  } catch (e) { logRow_('err', 'очередь (claim): ' + e); return []; }
  finally { lock.releaseLock(); }
}
function st_inMark(key, patch) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(15000)) { logRow_('err', 'очередь: нет замка для отметки ' + key); return false; }
  try { var r = findRow_('max_in', key); if (!r) { logRow_('err', 'очередь: нет строки ' + key + ' для отметки'); return false; } setCols_('max_in', r.row, patch); return true; }
  catch (e) { logRow_('err', 'очередь (отметка ' + key + '): ' + e); return false; }
  finally { lock.releaseLock(); }
}
function st_inDone(key) { return st_inMark(key, { status: 'done', done_t: new Date() }); }
function st_inFail(key, tries, err, final) { return st_inMark(key, { status: final ? 'dead' : 'fail', tries: tries, err: String(err).slice(0, 300) }); }
function st_inBody(body) {
  body = String(body == null ? '' : body);
  if (body.indexOf('file:') !== 0) return body;
  try { var it = maxDir_('inbox').getFilesByName(body.slice(5) + '.json'); return it.hasNext() ? it.next().getBlob().getDataAsString('UTF-8') : null; }
  catch (e) { logRow_('err', 'очередь: тело ' + body + ': ' + e); return null; }
}
function st_bodyStore(key, text) {
  try {
    var d = maxDir_('inbox'), nm = String(key) + '.json', it = d.getFilesByName(nm);
    if (it.hasNext()) it.next().setContent(text); else d.createFile(nm, text, 'application/json');
    return 'file:' + key;
  } catch (e) { logRow_('err', 'очередь: тело ' + key + ' на Диск: ' + e); return null; }
}
function st_inboxTrim(days) {
  return 0;
  var n = 0;
  try {
    var it = maxDir_('inbox').getFiles(), lim = Date.now() - (days || 7) * 864e5;
    while (it.hasNext()) { var f = it.next(); if (f.getLastUpdated().getTime() < lim) { f.setTrashed(true); n++; } }
  } catch (e) { logRow_('err', 'очередь (inbox): ' + e); }
  return n;
}
function st_inTrim(maxRows) {
  return 0;
  var lock = LockService.getScriptLock(); if (!lock.tryLock(5000)) return 0;
  try {
    var sh = sheet_('max_in'), n = sh.getLastRow(); if (n <= (maxRows || 3000)) return 0;
    var V = sh.getRange(2, 4, Math.min(n - 1, 1000), 1).getValues(), k = 0;
    while (k < V.length && (V[k][0] === 'done' || V[k][0] === 'dead')) k++;
    if (k > 0) sh.deleteRows(2, k);
    return k;
  } catch (e) { logRow_('err', 'очередь (trim): ' + e); return 0; }
  finally { lock.releaseLock(); }
}
function st_moveText(name) {
  var it = maxDir_('move').getFilesByName(String(name).replace(/\//g, '__'));
  return it.hasNext() ? it.next().getBlob().getDataAsString('UTF-8') : null;
}
