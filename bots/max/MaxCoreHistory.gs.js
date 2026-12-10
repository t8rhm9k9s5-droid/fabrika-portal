var MX_HIST_DIR = 'история';
var MX_NEW_FILE = 'новое.bin';
var MX_NEW_HOURS = 48;
function mx_histAdd(rec) {
  try {
    if (!rec || !rec.cid) return false;
    if (rec.mid && mx_rows('mx_hist', 300).some(function (r) { return String(r.mid) === rec.mid && String(r.k || '') === String(rec.k || ''); })) return false;
    var g = mx_groupGet(rec.cid);
    mx_appendObj('mx_hist', { ts: rec.ts || Date.now(), cid: rec.cid, g: (g && g.title) || rec.g || '', mid: rec.mid || '', uid: rec.uid || '', name: rec.name || '', bot: rec.bot ? 1 : 0,
                              text: rec.text || '', rmid: rec.rmid || '', ruid: rec.ruid || '', rname: rec.rname || '', att: JSON.stringify(rec.att || []), ment: JSON.stringify(rec.ment || []),
                              k: rec.k || (rec.fwd ? JSON.stringify({ fwd: rec.fwd }) : ''), fl: '' });
    try { CacheService.getScriptCache().put('mx_hist_dirty', '1', 21600); } catch (x) {}
    return true;
  } catch (x) { mx_log('err', 'история (буфер): ' + mx_errText(x)); return false; }
}
function mx_histEvent(u) {
  var type = String(u.update_type || '');
  if (type === 'message_edited' && u.message) { var r = mx_normMsg(u.message, u.message.recipient); if (String((u.message.recipient || {}).chat_type) === 'dialog') return; r.k = 'edit'; mx_histAdd(r); return; }
  if (type === 'message_removed') mx_histAdd({ ts: Number(u.timestamp || Date.now()), cid: String(u.chat_id || ''), mid: String(u.message_id || ''), uid: u.user_id || '', name: '', text: '', k: 'del' });
}
function mx_histRecent(cid, n) {
  var R = mx_rows('mx_hist', 600).filter(function (r) { return String(r.cid) === String(cid) && !r.k; });
  R.sort(function (a, b) { return Number(a.ts) - Number(b.ts); });
  return R.slice(-(n || 10));
}
function mx_histObj(r) {
  var o = { ts: Number(r.ts) || 0, cid: String(r.cid), g: String(r.g || ''), mid: String(r.mid || ''), uid: r.uid === '' ? null : Number(r.uid) || String(r.uid), name: String(r.name || ''), bot: mx_bool(r.bot) || r.bot === 1,
            text: String(r.text || ''), rmid: String(r.rmid || ''), ruid: r.ruid === '' ? null : Number(r.ruid) || String(r.ruid), rname: String(r.rname || ''), att: [], ment: [] };
  try { o.att = JSON.parse(r.att || '[]'); } catch (x) {}
  try { o.ment = JSON.parse(r.ment || '[]'); } catch (x) {}
  var k = String(r.k || '');
  if (k === 'edit' || k === 'del') o.k = k; else if (k.charAt(0) === '{') { try { o.fwd = JSON.parse(k).fwd; } catch (x) {} }
  return mx_voiceMark_(o);
}
function mx_histSafeName(s) { return String(s || '').replace(/[\\/:*?"<>|]+/g, '-').replace(/\s+/g, ' ').trim().slice(0, 80); }
function mx_histFlush(budgetMs) {
  var key = kcmdBytes_(); if (!key) return 0;
  var ca = CacheService.getScriptCache();
  if (!ca.get('mx_hist_dirty') && new Date().getMinutes() % 10 !== 3) return 0;
  // 10.12.2026 (аудит): общий замок скрипта больше НЕ держится всё время записи на Диск (было — десятки секунд,
  // из-за этого op post/dm получали «не удалось зарезервировать id»). Один писатель — по метке в кэше, замок только на её установку.
  if (!mx_histRunTake_(budgetMs)) return 0;
  var t0 = Date.now(), done = 0;
  try {
    var sh = mx_sheet('mx_hist'), R = mx_rows('mx_hist'), todo = R.filter(function (r) { return !mx_bool(r.fl) && r.fl !== 1; });
    if (!todo.length) { ca.remove('mx_hist_dirty'); return 0; }
    var by = {};
    todo.forEach(function (r) {
      var cid = String(r.cid), ym = mx_msk('yyyy-MM', new Date(Number(r.ts) || Date.now())), k = cid + '|' + ym;
      (by[k] = by[k] || { cid: cid, ym: ym, g: String(r.g || ''), rows: [] }).rows.push(r);
    });
    var flRows = [];
    Object.keys(by).forEach(function (k) {
      if (Date.now() - t0 > budgetMs) return;
      var b = by[k], name = mx_histSafeName(b.g || mx_groupTitle(b.cid)) || ('группа ' + b.cid);
      var dir = folder_(BOT_DIR + '/' + MAX_DIR + '/' + MX_HIST_DIR + '/' + name), fn = b.ym + '.bin';
      var lines = b.rows.sort(function (a, c) { return Number(a.ts) - Number(c.ts); }).map(function (r) { return JSON.stringify(mx_histObj(r)); }).join('\n');
      var pack = st_t14seal(key, lines), it = dir.getFilesByName(fn);
      if (it.hasNext()) { var f = it.next(), cur = f.getBlob().getDataAsString('UTF-8'); f.setContent(cur + (cur && !/\n$/.test(cur) ? '\n' : '') + pack + '\n'); }
      else dir.createFile(fn, pack + '\n', 'text/plain');
      b.rows.forEach(function (r) { flRows.push(r._row); });
      done += b.rows.length;
    });
    if (flRows.length) {
      var col = MX_SHEETS.mx_hist.indexOf('fl') + 1, lo = Math.min.apply(null, flRows), hi = Math.max.apply(null, flRows);
      var V = sh.getRange(lo, col, hi - lo + 1, 1).getValues(), set = {}; flRows.forEach(function (r) { set[r] = 1; });
      for (var i = 0; i < V.length; i++) if (set[lo + i]) V[i][0] = 1;
      sh.getRange(lo, col, hi - lo + 1, 1).setValues(V);
      mx_histNew(key, R);
    }
    if (done === todo.length) ca.remove('mx_hist_dirty');
    return done;
  } catch (x) { mx_log('err', 'история (Диск): ' + mx_errText(x)); return done; }
  finally { mx_histRunDrop_(); }
}
function mx_histRunTake_(budgetMs) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(3000)) return false;
  try {
    var ca = CacheService.getScriptCache(); if (ca.get('mx_hist_run')) return false;
    ca.put('mx_hist_run', String(Date.now()), Math.min(360, Math.ceil((Number(budgetMs) || 0) / 1000) + 90)); return true;
  } catch (x) { return false; }
  finally { lock.releaseLock(); }
}
function mx_histRunDrop_() { try { CacheService.getScriptCache().remove('mx_hist_run'); } catch (x) { } }
function mx_histNew(key, rows) {
  var lim = Date.now() - MX_NEW_HOURS * 3600e3, L = (rows || mx_rows('mx_hist')).filter(function (r) { return Number(r.ts) >= lim; });
  L.sort(function (a, b) { return Number(a.ts) - Number(b.ts); });
  var pack = st_t14seal(key, L.map(function (r) { return JSON.stringify(mx_histObj(r)); }).join('\n'));
  var dir = maxDir_(), it = dir.getFilesByName(MX_NEW_FILE);
  if (it.hasNext()) it.next().setContent(pack); else dir.createFile(MX_NEW_FILE, pack, 'text/plain');
}
function mx_histTrim() {
  if (!mx_histRunTake_(60000)) return;                                                  // 10.12.2026: не удалять строки, пока запись истории помечает их по номерам
  try {
    var sh = mx_sheet('mx_hist'), n = sh.getLastRow(); if (n < 4000) return;
    var lim = Date.now() - 3 * 864e5, V = sh.getRange(2, 1, Math.min(n - 1, 1500), MX_SHEETS.mx_hist.length).getValues(), k = 0, iTs = 0, iFl = MX_SHEETS.mx_hist.indexOf('fl');
    while (k < V.length && Number(V[k][iTs]) < lim && (V[k][iFl] === 1 || V[k][iFl] === '1')) k++;
    if (k > 0) sh.deleteRows(2, k);
  } catch (x) { mx_log('err', 'история (обрезка): ' + mx_errText(x)); }
  finally { mx_histRunDrop_(); }
}
function mx_histRead(cid, since, n, info) {
  var all = mx_rows('mx_hist'), lim = Math.min(Number(n) || 100, 300), s0 = Number(since) || 0, oldest = 0;
  all.forEach(function (r) { var t = Number(r.ts) || 0; if (t && (!oldest || t < oldest)) oldest = t; });
  var R = all.filter(function (r) { return String(r.cid) === String(cid) && Number(r.ts) > s0; });
  R.sort(function (a, b) { return Number(a.ts) - Number(b.ts); });
  var out = R.slice(0, lim);
  if (info) {                                                                            // 10.12.2026: явные границы — раньше лишнее и старое пропадало молча
    info.oldest = oldest; info.more = R.length > lim; info.next = out.length ? Number(out[out.length - 1].ts) || 0 : 0;
    info.partial = !!(oldest && s0 && s0 < oldest - 60000);
    var nt = [];
    if (info.more) nt.push('сообщений больше ' + lim + ' — запросите ещё раз с since=next_since');
    if (info.partial) nt.push('в оперативной истории сообщения только с ' + mx_msk('dd.MM HH:mm', new Date(oldest)) + ' МСК — более ранние в архиве на Диске (история/<группа>/<месяц>.bin), op hist их не отдаёт');
    info.note = nt.join('; ');
  }
  return out.map(mx_histObj);
}
