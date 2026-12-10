var FM_LIMIT = 20000;
var FM_SHARE = 0.45;
var FM_SOFT = ['fiDrainFast_', 'fiDrain_', 'fdArchiveCompleted_', 'collectPilotReviewToday', 'processMaxRequest_', 'getVerifiedBot_', 'b2Wx_', 'b2WxAlerts_', 'b2Owm_', 'b2Yx_', 'b2Gm_', 'b2Gmc_', 'b2News_', 'jAiRaw_', 'cg_post_', 'cg_img_', 'sg_ai_', 'sg_img_', 'rexgiMaxCoverage', 'rpfin_http_'];
var FM_MEM_ = null;
var FM_FLUSH = 1;
function fm_day_() { return Utilities.formatDate(new Date(), 'America/Los_Angeles', 'yyyy-MM-dd'); }
function fm_label_() {
  try {
    var st = String(new Error().stack || '').split('\n');
    for (var i = 1; i < st.length; i++) { var m = st[i].match(/at\s+([A-Za-z0-9_$]+)/); if (m && m[1].indexOf('fm_') !== 0) return m[1].slice(0, 40); }
  } catch (e) { }
  return '?';
}
function fm_load_() {
  var p = PropertiesService.getScriptProperties(), d = fm_day_(), o = null;
  try { o = JSON.parse(p.getProperty('fm_cnt') || 'null'); } catch (e) { o = null; }
  if (!o || o.d !== d) o = { d: d, n: 0, by: {}, al: 0, h: (o && o.h) || {} };
  return o;
}
function fm_save_(mem) {
  if (!mem || !mem.n) return null;
  var lock = LockService.getUserLock(), got = false, o = null;
  try { got = lock.tryLock(3000); } catch (e) { got = false; }
  if (!got) return null;
  try {
    o = fm_load_(); o.n += mem.n;
    var hk = Utilities.formatDate(new Date(), 'Europe/Moscow', 'yyyy-MM-dd HH'); o.h = o.h || {}; o.h[hk] = (o.h[hk] || 0) + mem.n; Object.keys(o.h).sort().slice(0, -26).forEach(function (k) { delete o.h[k]; });
    for (var k in mem.by) o.by[k] = (o.by[k] || 0) + mem.by[k];
    var keys = Object.keys(o.by); if (keys.length > 60) { keys.sort(function (a, b) { return o.by[b] - o.by[a]; }); var rest = 0; keys.slice(50).forEach(function (x) { rest += o.by[x]; delete o.by[x]; }); o.by['прочие'] = (o.by['прочие'] || 0) + rest; }
    var cap = FM_LIMIT * FM_SHARE, lvl = o.n >= cap * 0.8 ? 2 : (o.n >= cap * 0.5 ? 1 : 0);
    if (lvl > (o.al || 0)) { o.al = lvl; try { fm_alert_(o, lvl); } catch (e2) { } }
    PropertiesService.getScriptProperties().setProperty('fm_cnt', JSON.stringify(o));
    try { fm_mailHour_(o); } catch (e4) { fm_err_('mail', e4); }
    try { fm_share_(o); } catch (e5) { fm_err_('share', e5); }
    mem.n = 0; mem.by = {};
  } catch (e) { fm_err_('save', e); } finally { if (got) { try { lock.releaseLock(); } catch (e3) { } } }
  return o;
}
function fm_note_(label, n) {
  try {
    if (!FM_MEM_) FM_MEM_ = { n: 0, by: {}, t: Date.now(), tot: null };
    FM_MEM_.n += n; FM_MEM_.run = (FM_MEM_.run || 0) + n; FM_MEM_.by[label] = (FM_MEM_.by[label] || 0) + n;
    if (FM_MEM_.n >= FM_FLUSH || Date.now() - FM_MEM_.t > 20000) { var o = fm_save_(FM_MEM_); FM_MEM_.t = Date.now(); if (o) FM_MEM_.tot = o.n; }
  } catch (e) { }
}
var FM_HARD = { 'Фабрикант AI': 4000 };
function fm_gate_(label) {
  var hard = FM_HARD[fm_proj_()];
  if (hard && FM_MUST.indexOf(label) < 0) { var t0 = null; try { t0 = FM_MEM_ && FM_MEM_.tot != null ? FM_MEM_.tot + FM_MEM_.n : fm_load_().n; } catch (e) { t0 = null; }
    if (t0 != null && t0 >= hard) throw new Error('суточный потолок внешних запросов проекта (' + hard + ') исчерпан — «' + label + '» до сброса не выполняется'); }
  if (FM_SOFT.indexOf(label) < 0) return;
  var tot = null;
  try { if (FM_MEM_ && FM_MEM_.tot != null) tot = FM_MEM_.tot + FM_MEM_.n; else { var c = CacheService.getScriptCache(), s = c.get('fm_tot'); if (s == null) { s = String(fm_load_().n); c.put('fm_tot', s, 120); } tot = Number(s); } } catch (e) { tot = null; }
  if (tot != null && tot >= FM_LIMIT * FM_SHARE * 0.92) throw new Error('лимит внешних запросов на сегодня почти исчерпан — «' + label + '» отложен до сброса (около 11:00 МСК)');
}
// 10.12.2026 ревью GAS-1 (Telegram): метка — функция, которая сама зовёт fm_fetch_; документы владельцу (cd_send_) и сообщения через бот MAX (g4_maxCmd_) — обязательные.
var FM_RUN_MAX = 400, FM_MUST = ['tgSend_', 'b2Send_', 'sendAll_', 'fqSend_', 'mxSend_', 'mxSendText_', 'send_', 'sendMessage_', 'mail_send_', 'cd_send_', 'g4_maxCmd_'];
function fm_run_(label) { if (FM_MEM_ && FM_MEM_.run >= FM_RUN_MAX && FM_MUST.indexOf(label) < 0) throw new Error('за один запуск уже ' + FM_MEM_.run + ' внешних запросов — «' + label + '» остановлен до следующего запуска (защита от зацикливания)'); }
function fm_fetch_(url, params) { var l = fm_label_(); fm_gate_(l); fm_run_(l); fm_note_(l, 1); return params === undefined ? UrlFetchApp.fetch(url) : UrlFetchApp.fetch(url, params); }
function fm_fetchAll_(reqs) { var l = fm_label_(); fm_gate_(l); fm_run_(l); fm_note_(l, (reqs && reqs.length) || 0); return UrlFetchApp.fetchAll(reqs); }
function fm_top_(o, n) { return Object.keys(o.by).sort(function (a, b) { return o.by[b] - o.by[a]; }).slice(0, n || 5).map(function (k) { return k + ' — ' + o.by[k]; }); }
function fm_alert_(o, lvl) {
  var text = 'Фабрика: внешние запросы скрипта за сутки — ' + o.n + ' (' + (lvl === 2 ? '80' : '50') + ' % доли этого проекта, лимит аккаунта 1c@ общий на все скрипты).\nБольше всего: ' + fm_top_(o, 3).join('; ') +
    (lvl === 2 ? '.\nПри 92 % необязательные запросы (погода, новости, ИИ-подсказки) остановятся до сброса около 11:00 МСК.' : '.');
  if (typeof g4_alertOwner_ === 'function') return g4_alertOwner_('Фабрика: расход внешних запросов', text);
  if (typeof tm_alert_ === 'function') return tm_alert_('urlfetch', text);
  console.log('FM_ALERT ' + text);
}
function fm_proj_() { return typeof fqProcessRequest_ === 'function' ? 'Фабрикант AI' : typeof tm_alert_ === 'function' ? 'бот MAX' : typeof g4_alertOwner_ === 'function' ? 'Telegram-бот' : ScriptApp.getScriptId().slice(0, 8); }
function fm_mailHour_(o) {
  return;
  var p = PropertiesService.getScriptProperties(), h = Utilities.formatDate(new Date(), 'Europe/Moscow', 'yyyy-MM-dd HH'), last = JSON.parse(p.getProperty('fm_mail') || 'null');
  if (last && last.h === h) return;
  p.setProperty('fm_mail', JSON.stringify({ h: h, n: o.n, by: o.by }));
  if (!last) return;
  var dn = o.d === last.d || last.n <= o.n ? o.n - last.n : o.n, dby = {};
  Object.keys(o.by).forEach(function (k) { var x = o.by[k] - ((last.by || {})[k] || 0); if (x > 0) dby[k] = x; });
  var top = Object.keys(dby).sort(function (a, b) { return dby[b] - dby[a]; }).slice(0, 20).map(function (k) { return k + ' — ' + dby[k]; });
  MailApp.sendEmail('user1@example.org', 'FetchMeter ' + fm_proj_() + ': ' + dn + ' за час, ' + o.n + ' за сутки (' + h + ' МСК)',
    'Проект: ' + fm_proj_() + '\nЧас до ' + h + ':00 МСК: ' + dn + ' запросов UrlFetch (считаются и неудачные попытки)\nСутки (' + o.d + ', Лос-Анджелес): ' + o.n + '\n\nЗа час по функциям:\n' + top.join('\n') + '\n\nЗа сутки:\n' + fm_top_(o, 20).join('\n'));
}
var FM_SS_NAME = 'FetchMeter — счётчик 1c@', FM_LEVELS = [0.3, 0.5, 0.7, 0.9];
function fm_24h_(o) { var now = Date.now(), n = 0; Object.keys(o.h || {}).forEach(function (k) { var t = Date.parse(k.replace(' ', 'T') + ':00:00+03:00'); if (now - t < 24 * 36e5) n += o.h[k]; }); return n; }
function fm_ss_() {
  var p = PropertiesService.getScriptProperties(), id = p.getProperty('fm_ss');
  if (id) { try { return SpreadsheetApp.openById(id); } catch (e) { p.deleteProperty('fm_ss'); } }
  if (typeof DriveApp === 'undefined') return null;
  var it = DriveApp.getFilesByName(FM_SS_NAME), ss = null;
  if (it.hasNext()) ss = SpreadsheetApp.openById(it.next().getId());
  else if (fm_proj_() === 'Telegram-бот') { ss = SpreadsheetApp.create(FM_SS_NAME); ss.getSheets()[0].setName('cnt').appendRow(['проект', 'за 24 ч', 'за сутки (LA)', 'обновлено', 'больше всего']); }
  if (ss) p.setProperty('fm_ss', ss.getId());
  return ss;
}
function fm_share_(o) {
  var c = CacheService.getScriptCache(); if (c.get('fm_sh')) return; c.put('fm_sh', '1', 120);
  var ss = fm_ss_(); if (!ss) return;
  var sh = ss.getSheetByName('cnt') || ss.insertSheet('cnt'), me = fm_proj_(), n24 = fm_24h_(o), now = new Date();
  var rows = sh.getDataRange().getValues(), at = -1;
  for (var i = 1; i < rows.length; i++) if (rows[i][0] === me) at = i;
  var row = [me, n24, o.n, now, fm_top_(o, 5).join('; ')];
  if (at < 0) { sh.appendRow(row); rows.push(row); } else { sh.getRange(at + 1, 1, 1, 5).setValues([row]); rows[at] = row; }
  if (me !== 'Telegram-бот') return;
  var tot = 0, parts = [];
  for (var j = 1; j < rows.length; j++) { var age = now - new Date(rows[j][3]); if (rows[j][0] && age < 3 * 36e5) { tot += Number(rows[j][1]) || 0; parts.push(rows[j][0] + ' — ' + rows[j][1] + ' (' + rows[j][4] + ')'); } }
  var share = tot / FM_LIMIT, lvl = 0; FM_LEVELS.forEach(function (x, k) { if (share >= x) lvl = k + 1; });
  var p = PropertiesService.getScriptProperties(), st = JSON.parse(p.getProperty('fm_lvl') || '{"l":0,"t":0}');
  if (lvl < st.l && Date.now() - st.t > 6 * 36e5) st = { l: lvl, t: Date.now() };
  if (lvl <= st.l) { p.setProperty('fm_lvl', JSON.stringify(st)); return; }
  p.setProperty('fm_lvl', JSON.stringify({ l: lvl, t: Date.now() }));
  var mark = lvl >= 2 ? '🔴' : '🟡', pct = Math.round(share * 100);
  var text = mark + ' Лимит внешних запросов 1c@: ' + pct + ' % за 24 ч (' + tot + ' из ' + FM_LIMIT + ').\n' + parts.join('\n') +
    (lvl >= 2 ? '\nКрасная граница 50 %: разбираем причину сейчас.' : '\nЖёлтая граница 30 %: смотрим, что растёт.');
  try { MailApp.sendEmail('user1@example.org', 'FetchMeter ТРЕВОГА ' + pct + ' %', text); } catch (e) { }
  try { if (typeof tgOwnerNote_ === 'function') tgOwnerNote_(text); } catch (e2) { console.log('FM_ALERT ' + text); }
}
function fm_err_(where, e) { try { var c = CacheService.getScriptCache(), a = JSON.parse(c.get('fm_err') || '[]'); a.unshift(new Date().toISOString().slice(11, 19) + ' ' + where + ': ' + String((e && e.message) || e).slice(0, 200)); c.put('fm_err', JSON.stringify(a.slice(0, 8)), 21600); } catch (x) { } }
function fm_post_(q) {
  var sg = typeof g4_sigCheck_ === 'function' ? g4_sigCheck_(q, ['cm']) : null;
  if (!sg || !sg.ok || sg.how !== 'sig' || sg.prefix !== 'cm') return { ok: false, error: 'нет доступа' };
  var p = PropertiesService.getScriptProperties(), all = {}, size = 0;
  try { all = p.getProperties(); Object.keys(all).forEach(function (k) { size += k.length + String(all[k]).length; }); } catch (e) { size = -1; }
  var o = fm_load_();
  return { ok: true, proj: fm_proj_(), day: o.d, total: o.n, h24: fm_24h_(o), hours: o.h || {}, top: fm_top_(o, 30), mail: (p.getProperty('fm_mail') || '').slice(0, 60),
    ss: p.getProperty('fm_ss') || '', lvl: p.getProperty('fm_lvl') || '', props_bytes: size, props_n: Object.keys(all).length, errors: JSON.parse(CacheService.getScriptCache().get('fm_err') || '[]'),
    shared: (function () { try { var ss = fm_ss_(); if (!ss) return null; var sh = ss.getSheetByName('cnt'); return sh ? sh.getDataRange().getValues().map(function (r) { return r.map(String); }) : null; } catch (e) { return String(e).slice(0, 120); } })(),
    mail_left: (function () { try { return MailApp.getRemainingDailyQuota(); } catch (e) { return String(e).slice(0, 80); } })(),
    gm: (function () { try { return typeof gm_rep_ === 'function' ? gm_rep_() : null; } catch (e) { return String(e).slice(0, 120); } })() };
}
