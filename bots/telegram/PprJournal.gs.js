var PPR_HEAD = ['t', 'id', 'дата', 'месяц плана', 'оборудование', 'вид работ', 'пункты графика', 'исполнитель', 'доливки', 'pH', 'примечание', 'внёс', 'логин', 'uid', 'удалено', 'кто удалил'];
var PPR_UNDO_H = 48, PPR_MAX_ROWS = 4000;
function pprBook_() { var id = props().getProperty('PPR_SHEET_ID'); return id ? SpreadsheetApp.openById(id) : db_(); }
function pprSheet_() {
  var ss = pprBook_(), sh = ss.getSheetByName('ppr'); if (sh) return sh;
  var l = LockService.getScriptLock(); l.waitLock(20000);
  try { sh = ss.getSheetByName('ppr'); if (!sh) { sh = ss.insertSheet('ppr'); sh.appendRow(PPR_HEAD); sh.setFrozenRows(1); } return sh; } finally { l.releaseLock(); }
}
function pprCell_(s, n) { s = String(s == null ? '' : s).replace(/[\u0000-\u0008\u000b-\u001f]/g, '').replace(/[ \t]+/g, ' ').trim().slice(0, n || 200); return /^[=+\-@]/.test(s) ? "'" + s : s; }
function pprCan_(u) {
  if (u.role === 'admin') return true;
  var g = u.g || []; if (g.indexOf('super') >= 0 || g.indexOf('admin') >= 0 || g.indexOf('prod') >= 0) return true;
  var w = String(props().getProperty('PPR_WRITERS') || '').toLowerCase().split(/\s*,\s*/);
  return !!u.login && w.indexOf(String(u.login).toLowerCase()) >= 0;
}
function pprDay_(s) {
  var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || '')); if (!m) return null;
  var d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], 9)); return d.getUTCMonth() === +m[2] - 1 ? d : null;
}
function pprPost_(op, q) {
  var u = tokUser_(q.tok);
  if (op === 'pprlist') return pprList_(u, q);
  if (op === 'ppradd') { if (!pprCan_(u)) throw new Error('вносить записи в журнал ППР могут служба главного механика и администраторы — попросите администратора дать доступ «Производство»'); return pprAdd_(u, q); }
  if (op === 'pprdel') return pprDel_(u, q);
  throw new Error('нет такой операции');
}
function pprAdd_(u, q) {
  var d = pprDay_(q.d), now = Date.now();
  if (!d) throw new Error('укажите дату работ');
  if (d.getTime() > now + 36 * 36e5) throw new Error('дата работ ещё не наступила');
  if (d.getTime() < now - 400 * 864e5) throw new Error('дата работ слишком давняя');
  var pm = String(q.pm || String(q.d).slice(0, 7)); if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(pm)) throw new Error('неверный месяц плана');
  var eq = pprCell_(q.eq, 240), w = pprCell_(q.w, 600), who = pprCell_(q.who, 120);
  var k = (Array.isArray(q.k) ? q.k : []).map(String).filter(function (x) { return /^[0-9a-z]{3,12}$/.test(x); }).slice(0, 60);
  if (!eq) throw new Error('выберите оборудование или объект');
  if (!w && !k.length) throw new Error('опишите, какие работы сделаны');
  if (!who) throw new Error('укажите исполнителя');
  var top = (Array.isArray(q.top) ? q.top : []).slice(0, 10).map(function (x) { x = Array.isArray(x) ? x : []; var a = pprCell_(x[0], 80).replace(/^'/, ''), b = pprCell_(x[1], 40).replace(/^'/, ''); return a || b ? (a || '?') + (b ? ' — ' + b : '') : ''; }).filter(Boolean).join('; ');
  var ph = '';
  if (q.ph !== '' && q.ph != null) { ph = Number(String(q.ph).replace(',', '.')); if (!isFinite(ph) || ph < 0 || ph > 14) throw new Error('pH — число от 0 до 14'); ph = Math.round(ph * 100) / 100; }
  var id = hex_(rnd_(6)), row = [new Date(now), id, q.d, pm, eq, w, k.join(','), who, pprCell_(top, 400), ph, pprCell_(q.n, 600), pprCell_(u.name, 80), pprCell_(u.login, 40), u.id, '', ''];
  var l = LockService.getScriptLock(); l.waitLock(20000);
  try {
    var sh = pprSheet_(), at = sh.getLastRow() + 1;
    sh.getRange(at, 3, 1, 2).setNumberFormat('@'); sh.getRange(at, 1, 1, row.length).setValues([row]);
  } finally { l.releaseLock(); }
  log_(u.login, 'журнал ППР: запись ' + id + ' — ' + eq);
  return { ok: true, id: id, t: now };
}
function pprList_(u, q) {
  var y = String(q.y || ''); if (y && !/^\d{4}$/.test(y)) throw new Error('неверный год');
  var sh = pprSheet_(), n = sh.getLastRow(), take = Math.min(Math.max(n - 1, 0), PPR_MAX_ROWS), out = [], adm = u.role === 'admin';
  var v = take ? sh.getRange(n - take + 1, 1, take, PPR_HEAD.length).getDisplayValues() : [], raw = take ? sh.getRange(n - take + 1, 1, take, 1).getValues() : [];
  v.forEach(function (r, i) {
    if (!r[1] || r[14]) return;
    var d = String(r[2]).replace(/^'/, ''), pm = String(r[3]).replace(/^'/, '');
    if (y && pm.slice(0, 4) !== y && d.slice(0, 4) !== y) return;
    var t = raw[i][0] instanceof Date ? raw[i][0].getTime() : 0;
    out.push({ id: r[1], d: d, pm: pm, eq: r[4], w: r[5], k: r[6] ? r[6].split(',') : [], who: r[7], top: r[8], ph: (r[9] === '' || r[9] == null) ? '' : String(r[9]).replace(',', '.'), n: r[10], by: r[11], t: t,
      del: adm || (String(r[13]) === String(u.id) && Date.now() - t < PPR_UNDO_H * 36e5) });
  });
  return { ok: true, now: Date.now(), can: pprCan_(u), me: u.name || '', rows: out };
}
function pprDel_(u, q) {
  var id = String(q.id || ''); if (!/^[0-9a-f]{12}$/.test(id)) throw new Error('нет такой записи');
  var l = LockService.getScriptLock(); l.waitLock(20000);
  try {
    var sh = pprSheet_(), n = sh.getLastRow(); if (n < 2) throw new Error('нет такой записи');
    var v = sh.getRange(2, 1, n - 1, 15).getValues();
    for (var i = v.length - 1; i >= 0; i--) if (String(v[i][1]) === id) {
      if (v[i][14]) return { ok: true };
      var t = v[i][0] instanceof Date ? v[i][0].getTime() : 0;
      if (u.role !== 'admin' && (String(v[i][13]) !== String(u.id) || Date.now() - t > PPR_UNDO_H * 36e5)) throw new Error('удалить можно только свою запись в течение ' + PPR_UNDO_H + ' ч — или попросите администратора');
      sh.getRange(i + 2, 15, 1, 2).setValues([[new Date(), pprCell_(u.name || u.login, 80)]]);
      log_(u.login, 'журнал ППР: удалил запись ' + id);
      return { ok: true };
    }
  } finally { l.releaseLock(); }
  throw new Error('нет такой записи');
}
