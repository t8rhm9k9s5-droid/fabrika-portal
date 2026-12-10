var MXD_FILE = 'mx_direct.json', MXD_PROP = 'MXD_STATE', MXD_MAX_TRIES = 3, MXD_PER_TICK = 12;
var MXD_OBH_FILE = 'obhod_dm.json';
var MXD_PS = '\n\nP. S. Такие сообщения удобнее получать в MAX: подключите бота «Фабрикант» по ссылке https://max.ru/example1 (кнопка «Начать») — '
  + 'тогда они будут приходить сообщением бота, а не письмом.';
var MXD_ALLOW = ['900000078', '900000079', 'дарья сотрудник10'];
function mxd_tick() {
  if (typeof bf_json !== 'function' || typeof mx_opDm !== 'function') return 'нет модулей';
  var now = new Date(), h = Number(Utilities.formatDate(now, 'Europe/Moscow', 'H'));
  var dirOk = h >= 7 && h < 19, obOk = h >= 8 && h < 20;
  if (!dirOk && !obOk) return 'вне окна';
  var list = null; if (dirOk) try { list = bf_json(MXD_FILE); } catch (x) { mx_log('err', 'mx_direct: файл не читается: ' + mx_errText(x)); list = null; }
  if (!Array.isArray(list)) list = [];
  if (obOk) try { var ob = bf_json(MXD_OBH_FILE); if (Array.isArray(ob)) list = list.concat(ob); } catch (x) { mx_log('err', 'mx_direct: ' + MXD_OBH_FILE + ' не читается: ' + mx_errText(x)); }
  if (!list.length) return 'пусто';
  var P = PropertiesService.getScriptProperties(), st = {};
  try { st = JSON.parse(P.getProperty(MXD_PROP) || '{}') || {}; } catch (x) { st = {}; }
  var D = st.direct || (st.direct = {}), sent = 0, changed = false, members = null;
  for (var i = 0; i < list.length && sent < MXD_PER_TICK; i++) {
    var x = list[i]; if (!x || !x.id || !x.text || !x.at) continue;
    if (x.collect || x.to === 'owner' || (!x.uid && !x.name)) continue;
    var rec = D[x.id]; if (rec && (rec.st === 'sent' || rec.st === 'dup' || rec.st === 'mail' || (rec.st === 'blocked' && !/^не утверждён/.test(String(rec.err || ''))) || (rec.n || 0) >= MXD_MAX_TRIES)) continue;
    var at = new Date(String(x.at) + ':00+03:00'); if (isNaN(at.getTime())) continue;
    if (now < at || now - at > 10 * 3600 * 1000) continue;
    if (typeof tm_banned_ === 'function' && tm_banned_({ ban: [] }, mxd_iso_(now).slice(0, 10), x.mail, String(x.name || x.label || ''))) {
      D[x.id] = { t: mxd_iso_(now), st: 'blocked', who: String(x.label || x.name || ''), err: 'бухгалтерия или запрет до 01.12 — не пишем (слово Т. В. 28.11)' }; changed = true; continue;
    }
    var uid = Number(x.uid) || 0, who = String(x.label || x.name || '');
    if (!uid) {
      if (!members) members = mxd_members_();
      var want = mxd_norm_(x.name).split(/\s+/).filter(Boolean), hit = [];
      Object.keys(members).forEach(function (u) { var nm = mxd_norm_(members[u]); if (want.length && want.every(function (w) { return (' ' + nm + ' ').indexOf(' ' + w + ' ') >= 0 || nm.split(/\s+/).indexOf(w) >= 0; })) hit.push(u); });
      if (hit.length !== 1) { D[x.id] = mxd_mailOr_(x, now, rec, { t: mxd_iso_(now), st: 'blocked', who: who, err: hit.length ? 'несколько людей с таким именем' : 'нет среди участников групп бота' }); changed = true; continue; }
      uid = Number(hit[0]); who = members[hit[0]] || who;
    }
    mxd_allowOwner_(uid, who);
    var why = mxd_gateQuiet_(uid, who);
    if (why) { D[x.id] = mxd_mailOr_(x, now, rec, { t: mxd_iso_(now), st: 'blocked', uid: uid, who: who, err: why }); changed = true; continue; }
    var r; try { r = mx_opDm({ id: 'mxd-' + x.id, uid: uid, text: String(x.text) }); } catch (e) { r = { ok: false, error: mx_errText(e) }; }
    var n = ((rec && rec.n) || 0) + 1;
    if (r && r.ok) { D[x.id] = { t: mxd_iso_(now), st: 'sent', uid: uid, who: who }; sent++; }
    else if (r && /уже отправлено/.test(String(r.error || ''))) D[x.id] = { t: mxd_iso_(now), st: 'dup', uid: uid, who: who };
    else {
      D[x.id] = { t: mxd_iso_(now), st: 'err', n: n, uid: uid, who: who, err: String((r && r.error) || 'нет ответа').slice(0, 160) };
      if (n >= MXD_MAX_TRIES) D[x.id] = mxd_mailOr_(x, now, null, D[x.id]);
    }
    changed = true;
  }
  if (changed) {
    var keep = {}, ids = {}; list.forEach(function (x) { if (x && x.id) ids[x.id] = 1; });
    Object.keys(D).forEach(function (k) { if (ids[k] || !dirOk || !obOk) keep[k] = D[k]; });
    try { P.setProperty(MXD_PROP, JSON.stringify(st)); } catch (e) { mx_log('err', 'mx_direct: состояние не сохранено: ' + mx_errText(e)); }
    try { if (typeof bf_write === 'function') bf_write(MXD_FILE, JSON.stringify(st)); } catch (e) { mx_log('err', 'mx_direct: «От ботов» не записан: ' + mx_errText(e)); }
  }
  if (sent) mx_log('dm', 'mx_direct: отправлено личных ' + sent);
  return 'ok ' + sent;
}
function mxd_mailOr_(x, now, rec, bl) {
  if (!x.mail || typeof mx_mail !== 'function') return bl;
  var html = h_(String(x.text) + MXD_PS).replace(/\n/g, '<br>');
  if (mx_mail([String(x.mail)], [], String(x.subj || 'Фабрика — сообщение').slice(0, 160), html)) return { t: mxd_iso_(now), st: 'mail', uid: bl.uid, who: bl.who, err: bl.err };
  var n = Math.max((rec && rec.n) || 0, bl.n || 0) + 1;
  return { t: mxd_iso_(now), st: 'err', n: n, uid: bl.uid, who: bl.who, err: 'письмо не ушло; ' + String(bl.err || '').slice(0, 120) };
}
function mxd_allowOwner_(uid, who) {
  var u = String(uid), nm = mxd_norm_(who);
  var hit = MXD_ALLOW.some(function (a) { return a === u || (isNaN(Number(a)) && nm && nm.indexOf(a) >= 0); });
  if (!hit) return;
  var allow = mx_set('dm_allow'); allow = Array.isArray(allow) ? allow.map(String) : [];
  if (allow.indexOf(u) >= 0) return;
  allow.push(u); mx_setPut('dm_allow', allow);
  try { MX_MEM.set = null; CacheService.getScriptCache().remove('mx_set'); } catch (e) {}
  mx_log('admin', 'dm_allow: + ' + (who || u) + ' (решение Т. В. 20.11)');
}
function mxd_members_() {
  var G = mx_groups(), out = {};
  Object.keys(G).forEach(function (c) {
    if (G[c].channel || (typeof mx_groupOn === 'function' && !mx_groupOn(G[c]))) return;
    try { var M = members_(c); Object.keys(M).forEach(function (u) { if (!out[u]) out[u] = M[u]; }); } catch (e) { mx_log('err', 'mx_direct: участники ' + c + ': ' + mx_errText(e)); }
  });
  return out;
}
function mxd_gateQuiet_(uid, who) {
  uid = String(Number(uid) || 0); if (uid === '0') return 'нет получателя';
  if (mx_isBanned(who)) return 'этому человеку бот лично не пишет (правило 04.11)';
  var own = mx_ownerUid(); if (own && uid === String(own)) return 'владельцу — только Telegram';
  var allow = mx_set('dm_allow'); if (Array.isArray(allow) && allow.map(String).indexOf(uid) >= 0) return null;
  var S = mx_staff(false); if (S === null) return 'MAX не отдал список участников';
  var inG = !!S[uid]; if (!inG) { S = mx_staff(true) || {}; inG = !!S[uid]; }
  var appr = mx_set('dm_appr'), ok2 = Array.isArray(appr) && appr.map(String).indexOf(uid) >= 0;
  if (inG && ok2) return null;
  return !inG ? 'не состоит ни в одной рабочей группе бота' : 'не утверждён в боте (допуск даёт Т. В. или А. В.)';
}
function mxd_norm_(s) { return String(s || '').toLowerCase().replace(/ё/g, 'е').replace(/[^a-zа-я0-9\s]/g, ' ').replace(/\s+/g, ' ').trim(); }
function mxd_iso_(d) { return Utilities.formatDate(d, 'Europe/Moscow', "yyyy-MM-dd'T'HH:mm"); }
