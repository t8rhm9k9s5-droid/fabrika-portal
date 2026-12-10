var GM_LIMIT = 20000;
var GM_MAIL_LIMIT = 100;
var GM_LEVELS = [0.3, 0.5], GM_FLUSH_N = 100, GM_FLUSH_MS = 20000, GM_SHEET = 'gm';
var GM_HEAVY = { search: 1, getInboxThreads: 1, getStarredThreads: 1, getSpamThreads: 1, getTrashThreads: 1, getThreads: 1, getThreadById: 1,
  getMessageById: 1, getMessagesForThreads: 1, getMessages: 1, getRawContent: 1, getPlainBody: 1, getBody: 1, getAttachments: 1,
  addLabel: 1, removeLabel: 1, markRead: 1, markUnread: 1, moveToArchive: 1, moveToInbox: 1, moveToTrash: 1, refresh: 1, star: 1, unstar: 1,
  getUserLabelByName: 1, getUserLabels: 1, createLabel: 1, getAliases: 1, sendEmail: 1, createDraft: 1, reply: 1, replyAll: 1, forward: 1,
  createDraftReply: 1, createDraftReplyAll: 1, send: 1, update: 1, getDrafts: 1 };
var GM_MEM_ = null, GM_RAW_ = typeof WeakMap === 'function' ? new WeakMap() : null;
var GM_CLS_ = /^Gmail(App|Thread|Message|Label|Draft)$/;
var GM_SKIP_ = { get: 1, Object: 1, Proxy: 1, Array: 1, eval: 1, anonymous: 1, Function: 1 };
function gm_src_() {
  try { var st = String(new Error().stack || '').split('\n');
    for (var i = 1; i < st.length; i++) { var m = st[i].match(/at\s+(?:Object\.)?([A-Za-z0-9_$]+)\s+\(/); if (m && m[1].indexOf('gm_') !== 0 && !GM_SKIP_[m[1]]) return m[1].slice(0, 40); }
  } catch (e) { }
  return '?';
}
function gm_note_(method) {
  try {
    if (!GM_MEM_) GM_MEM_ = { all: 0, hv: 0, by: {}, t: Date.now() };
    GM_MEM_.all++;
    if (GM_HEAVY[method]) { GM_MEM_.hv++; var s = gm_src_() + '.' + method; GM_MEM_.by[s] = (GM_MEM_.by[s] || 0) + 1; }
    if (GM_MEM_.all >= GM_FLUSH_N || Date.now() - GM_MEM_.t > GM_FLUSH_MS) gm_flush_();
  } catch (e) { }
}
function gm_unwrap_(a) { if (Array.isArray(a)) return a.map(gm_unwrap_); return (a && typeof a === 'object' && GM_RAW_ && GM_RAW_.has(a)) ? GM_RAW_.get(a) : a; }
function gm_wrap_(obj) {
  if (Array.isArray(obj)) return obj.map(gm_wrap_);
  if (!obj || typeof obj !== 'object' || !GM_RAW_ || typeof Proxy !== 'function') return obj;
  var cls = ''; try { cls = String(obj); } catch (e) { return obj; }
  if (!GM_CLS_.test(cls)) return obj;
  var px = new Proxy(obj, { get: function (t, p) {
    var v = t[p]; if (typeof v !== 'function') return v;
    return function () {
      var args = Array.prototype.map.call(arguments, gm_unwrap_);
      gm_note_(String(p));
      try { return gm_wrap_(v.apply(t, args)); } catch (e) { gm_hitCheck_(e); throw e; }
    };
  } });
  GM_RAW_.set(px, obj); return px;
}
var GM = gm_wrap_(GmailApp);
function gm_hk_(t) { return Utilities.formatDate(t || new Date(), 'Europe/Moscow', 'yyyy-MM-dd HH'); }
function gm_load_() { var o = null; try { o = JSON.parse(PropertiesService.getScriptProperties().getProperty('gm_cnt') || 'null'); } catch (e) { o = null; } return o && o.h ? o : { h: {}, by: {}, d: '' }; }
function gm_24h_(o) { var now = Date.now(), r = { all: 0, hv: 0 }; Object.keys(o.h || {}).forEach(function (k) { var t = Date.parse(k.replace(' ', 'T') + ':00:00+03:00'); if (now - t < 24 * 36e5) { r.all += o.h[k][0]; r.hv += o.h[k][1]; } }); return r; }
function gm_flush_() {
  var mem = GM_MEM_; if (!mem || !mem.all) return null;
  var lock = LockService.getUserLock(), got = false;
  try { got = lock.tryLock(3000); } catch (e) { got = false; }
  if (!got) return null;
  try {
    var o = gm_load_(), hk = gm_hk_(), day = hk.slice(0, 10);
    var cur = o.h[hk] || [0, 0]; o.h[hk] = [cur[0] + mem.all, cur[1] + mem.hv];
    Object.keys(o.h).sort().slice(0, -26).forEach(function (k) { delete o.h[k]; });
    if (o.d !== day) { o.d = day; o.by = {}; }
    for (var k in mem.by) o.by[k] = (o.by[k] || 0) + mem.by[k];
    var ks = Object.keys(o.by); if (ks.length > 60) { ks.sort(function (a, b) { return o.by[b] - o.by[a]; }); var rest = 0; ks.slice(50).forEach(function (x) { rest += o.by[x]; delete o.by[x]; }); o.by['прочие'] = (o.by['прочие'] || 0) + rest; }
    PropertiesService.getScriptProperties().setProperty('gm_cnt', JSON.stringify(o));
    GM_MEM_ = { all: 0, hv: 0, by: {}, t: Date.now() };
    try { gm_share_(o); } catch (e2) { console.log('gm share: ' + e2); }
    return o;
  } catch (e) { console.log('gm flush: ' + e); return null; } finally { try { lock.releaseLock(); } catch (e3) { } }
}
function gm_top_(o, n) { return Object.keys(o.by || {}).sort(function (a, b) { return o.by[b] - o.by[a]; }).slice(0, n || 5).map(function (k) { return k + ' — ' + o.by[k]; }); }
function gm_proj_() { return typeof fm_proj_ === 'function' ? fm_proj_() : ScriptApp.getScriptId().slice(0, 8); }
function gm_mailUsed_() { try { return Math.max(0, GM_MAIL_LIMIT - MailApp.getRemainingDailyQuota()); } catch (e) { return -1; } }
function gm_share_(o) {
  var c = CacheService.getScriptCache(); if (c.get('gm_sh')) return; c.put('gm_sh', '1', 120);
  var ss = typeof fm_ss_ === 'function' ? fm_ss_() : null; if (!ss) return;
  var sh = ss.getSheetByName(GM_SHEET) || ss.insertSheet(GM_SHEET), me = gm_proj_(), s24 = gm_24h_(o), now = new Date();
  var rows = sh.getDataRange().getValues(), at = -1;
  if (!rows.length || rows[0][0] !== 'проект') { sh.getRange(1, 1, 1, 6).setValues([['проект', 'тяжёлые за 24 ч', 'все за 24 ч', 'обновлено', 'больше всего', 'MailApp получателей']]); rows = sh.getDataRange().getValues(); }
  for (var i = 1; i < rows.length; i++) if (rows[i][0] === me) at = i;
  var row = [me, s24.hv, s24.all, now, gm_top_(o, 5).join('; '), gm_mailUsed_()];
  if (at < 0) { sh.appendRow(row); rows.push(row); } else { sh.getRange(at + 1, 1, 1, 6).setValues([row]); rows[at] = row; }
  if (me !== 'Telegram-бот') return;
  var hv = 0, all = 0, parts = [], mail = row[5];
  for (var j = 1; j < rows.length; j++) { if (rows[j][0] && now - new Date(rows[j][3]) < 3 * 36e5) { hv += Number(rows[j][1]) || 0; all += Number(rows[j][2]) || 0; parts.push(rows[j][0] + ' — ' + rows[j][1] + ' (' + rows[j][4] + ')'); } }
  gm_level_('gm_lvl', hv / GM_LIMIT, function (pct, red) {
    return (red ? '🔴' : '🟡') + ' Квота Gmail 1c@: ' + pct + ' % за 24 ч (тяжёлых ' + hv + ' из ' + GM_LIMIT + ', всех вызовов ' + all + ').\n' + parts.join('\n') +
      (red ? '\nКрасная граница 50 %: разбираем причину сейчас.' : '\nЖёлтая граница 30 %: смотрим, что растёт.');
  });
  if (mail >= 0) gm_level_('gm_mlvl', mail / GM_MAIL_LIMIT, function (pct, red) {
    return (red ? '🔴' : '🟡') + ' Письма MailApp 1c@: ' + pct + ' % суточной квоты (' + mail + ' из ' + GM_MAIL_LIMIT + ' получателей).';
  });
}
function gm_level_(key, share, textFn) {
  var hit = -1; GM_LEVELS.forEach(function (x, k) { if (share >= x) hit = k; });
  if (hit < 0) return false;
  var p = PropertiesService.getScriptProperties(), day = gm_hk_().slice(0, 10), st = {};
  try { st = JSON.parse(p.getProperty(key) || '{}') || {}; } catch (e) { st = {}; }
  if (st['p' + Math.round(GM_LEVELS[hit] * 100)] === day) return false;
  for (var k = 0; k <= hit; k++) st['p' + Math.round(GM_LEVELS[k] * 100)] = day;
  p.setProperty(key, JSON.stringify(st));
  gm_alert_(textFn(Math.round(share * 100), hit >= 1));
  return true;
}
function gm_alert_(text) {
  if (typeof tgOwnerNote_ === 'function') { try { if (tgOwnerNote_(text)) return true; } catch (e) { } }
  if (typeof mx_tgOwner === 'function') { try { if (mx_tgOwner(String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'), [], { why: 'квота Gmail' })) return true; } catch (e2) { } }
  console.log('GM_ALERT ' + text);
  return false;
}
function gm_hitCheck_(e) {
  try {
    if (!/too many times|слишком много раз/i.test(String(e && e.message || e))) return;
    var p = PropertiesService.getScriptProperties(), last = JSON.parse(p.getProperty('gm_hit') || 'null');
    if (last && String(last.t || '').slice(0, 10) === gm_hk_().slice(0, 10)) return;
    var s24 = gm_24h_(gm_load_());
    p.setProperty('gm_hit', JSON.stringify({ ms: Date.now(), t: gm_hk_(), all24: s24.all, hv24: s24.hv, err: String(e && e.message || e).slice(0, 160) }));
    gm_alert_('🔴 Квота Gmail 1c@ исчерпана (' + gm_proj_() + '): «' + String(e && e.message || e).slice(0, 120) + '». Счётчик за 24 ч: тяжёлых ' + s24.hv + ', всех ' + s24.all + ' (этого проекта).');
  } catch (x) { }
}
function gm_rep_() {
  var o = gm_load_(), s24 = gm_24h_(o), p = PropertiesService.getScriptProperties();
  return { limit: GM_LIMIT, h24: s24, hours: o.h, top: gm_top_(o, 20), hit: JSON.parse(p.getProperty('gm_hit') || 'null'), lvl: p.getProperty('gm_lvl') || '', mail_used: gm_mailUsed_() };
}
