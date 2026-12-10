var KNOWN_GROUPS = { '-900000083': 'Коммерческий отдел', '-900000086': 'Производство' };
var HOOK_TYPES = ['message_created', 'message_callback', 'bot_started', 'bot_added', 'bot_removed', 'message_edited', 'message_removed',
                  'user_added', 'user_removed', 'chat_title_changed'];
function hexBytes_(h) { var b = []; for (var i = 0; i < h.length; i += 2) { var x = parseInt(h.substr(i, 2), 16); b.push(x > 127 ? x - 256 : x); } return b; }
function hex_(bytes) { return bytes.map(function (x) { return ('0' + (x & 255).toString(16)).slice(-2); }).join(''); }
function sha256hex_(s) { return hex_(Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, s, Utilities.Charset.UTF_8)); }
function hmacHex_(keyHex, msg) { return hex_(Utilities.computeHmacSha256Signature(Utilities.newBlob(msg).getBytes(), hexBytes_(keyHex))); }
function kcmd_() { var k = String(P_().getProperty('K_CMD') || '').trim().toLowerCase(); return /^[0-9a-f]{64}$/.test(k) ? k : ''; }
function json_(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
var PROP_MAX = 8000;
function u8len_(s) { s = String(s == null ? '' : s); var n = 0; for (var i = 0; i < s.length; i++) { var c = s.charCodeAt(i); if (c < 0x80) n++; else if (c < 0x800) n += 2; else if (c >= 0xd800 && c <= 0xdbff && i + 1 < s.length) { n += 4; i++; } else n += 3; } return n; }
function keepBytes_(arr, max) {
  arr = Array.isArray(arr) ? arr.slice() : []; max = max || PROP_MAX;
  var total = u8len_(JSON.stringify(arr)); if (total <= max) return arr;
  var sz = arr.map(function (x) { return u8len_(JSON.stringify(x)) + 1; });
  while (arr.length && total > max) { total -= sz.shift(); arr.shift(); }
  return arr;
}
function log_(s) {
  try {
    var p = P_(), a = []; try { a = JSON.parse(p.getProperty('log') || '[]'); } catch (e) {}
    a.push(Utilities.formatDate(new Date(), 'Europe/Moscow', 'dd.MM HH:mm:ss') + ' ' + mask_(s).slice(0, 300));
    p.setProperty('log', JSON.stringify(keepBytes_(a.slice(-60), PROP_MAX)));
  } catch (e2) { console.log('журнал не записан: ' + e2); }
}
function sendUser_(uid, text) { return api_('POST', '/messages', { user_id: uid }, { text: String(text).slice(0, 3990), format: 'html' }); }
function h_(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
function groups_() {
  var g = {}; try { g = JSON.parse(P_().getProperty('GROUPS') || '{}'); } catch (e) {}
  try { var C = chats_(); Object.keys(C).forEach(function (k) { if (!g[k]) g[k] = { title: C[k].title, type: C[k].type }; }); } catch (e) {}
  return g;
}
function saveGroup_(cid, title, type) {
  cid = String(cid || ''); if (!cid) return;
  var lock = LockService.getScriptLock(); try { lock.waitLock(5000); } catch (e) { return; }
  try {
    var g = {}; try { g = JSON.parse(P_().getProperty('GROUPS') || '{}'); } catch (e) {}
    var cur = g[cid] || {}; g[cid] = { title: String(title || cur.title || ('группа ' + cid)).slice(0, 80), type: String(type || cur.type || 'chat') };
    P_().setProperty('GROUPS', JSON.stringify(g));
  } finally { lock.releaseLock(); }
}
function learnChat_(cid) {
  var r = api_('GET', '/chats/' + encodeURIComponent(cid)), j = r[1] || {};
  if (ok_(r[0])) saveGroup_(cid, j.title, j.type);
  return ok_(r[0]);
}
function members_(cid) {
  var out = {}, marker = null;
  for (var n = 0; n < 10; n++) {
    var q = { count: 100 }; if (marker) q.marker = marker;
    var r = api_('GET', '/chats/' + encodeURIComponent(cid) + '/members', q); if (!ok_(r[0])) break;
    (r[1].members || []).forEach(function (m) { out[String(m.user_id)] = String(m.name || ((m.first_name || '') + ' ' + (m.last_name || '')).trim()); });
    marker = r[1].marker; if (!marker) break;
  }
  return out;
}
function doPost(e) {
  try {
    var rexControlBody = null;
    if (e && e.postData && typeof e.postData.contents === 'string') {
      try { rexControlBody = JSON.parse(e.postData.contents); } catch (ignoreRexControlJson) {}
    }
    if (rexControlBody && rexControlBody.op === 'rexctl') return json_(rexctl_handleEnvelope_(rexControlBody));
    return mx_doPost(e);
  } catch (x) { log_('doPost: ' + x); return json_({ ok: false, error: 'ошибка' }); }
}
function doGet(e) {if(e && e.parameter && e.parameter.page === 'owner-timers') return rcot_render_(); if(e && e.parameter && e.parameter.page === 'owner-control') return rcow_routeGet_(e);  if(e && e.parameter && e.parameter.page === 'rexapprove') return rxap_renderApproval_(); if(e && e.parameter && e.parameter.page === 'rexsetup') return rxa_renderSetup_(); return json_({ ok: true, bot: 'Фабрика — бот MAX' }); }
var WEBAPP_URL_FIXED = 'https://script.google.com/macros/s/REDACTED_3/exec';
function webappUrl_() {
  if (WEBAPP_URL_FIXED) return WEBAPP_URL_FIXED;
  var u = ''; try { u = ScriptApp.getService().getUrl() || ''; } catch (e) {}
  if (!u || /\/dev$/.test(u)) u = String(P_().getProperty('WEBAPP_URL') || u || '');
  return u;
}
function seedGroups() {
  Object.keys(KNOWN_GROUPS).forEach(function (cid) { var ok = learnChat_(cid); if (!ok) saveGroup_(cid, KNOWN_GROUPS[cid], 'chat'); console.log(cid + ': ' + (ok ? 'из MAX' : 'по справочнику')); });
  var G = groups_(); console.log('группы: ' + Object.keys(G).map(function (k) { return k + ' «' + G[k].title + '»'; }).join(' | '));
}
var OWNER_TTL = 15 * 6e4;
function ownerEq_(a, b) { a = String(a || '').toUpperCase(); b = String(b || '').toUpperCase(); var d = a.length ^ b.length; for (var i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0); return d === 0 && a.length > 0; }
function ownerBind_(uid, code) {
  var lk = LockService.getScriptLock(); if (!lk.tryLock(10000)) return true;
  try {
    var p = P_(), cur = Number(p.getProperty('OWNER_UID') || 0), want = p.getProperty('OWNER_CODE'), t0 = Number(p.getProperty('OWNER_CODE_T') || 0), tr = {};
    try { tr = JSON.parse(p.getProperty('OWNER_TRIES') || '{}') || {}; } catch (x) {}
    function kill(why) { p.deleteProperty('OWNER_CODE'); p.deleteProperty('OWNER_CODE_T'); p.deleteProperty('OWNER_TRIES'); log_('код владельца погашен: ' + why); }
    if (!want) { sendUser_(uid, 'Код не выдан или уже использован.'); return true; }
    if (!t0 || Date.now() - t0 > OWNER_TTL) { kill('просрочен'); sendUser_(uid, 'Код просрочен — попросите новый.'); return true; }
    var mine = Number(tr[uid] || 0), all = Number(tr._all || 0);
    if (mine >= 3 || all >= 10) { kill('много неверных попыток'); sendUser_(uid, 'Слишком много неверных попыток — код погашен.'); return true; }
    if (!ownerEq_(code, want)) {
      tr[uid] = mine + 1; tr._all = all + 1; p.setProperty('OWNER_TRIES', JSON.stringify(tr));
      if (tr[uid] >= 3 || tr._all >= 10) { kill('много неверных попыток'); sendUser_(uid, 'Слишком много неверных попыток — код погашен.'); }
      else sendUser_(uid, 'Неверный код.');
      return true;
    }
    if (cur && cur !== uid && p.getProperty('OWNER_REBIND') !== '1') {
      kill('попытка сменить владельца ' + cur + ' → ' + uid + ' без разрешения');
      sendUser_(uid, 'Владелец бота уже привязан. Смена — только с разрешения владельца.');
      sendUser_(cur, '⚠️ Кто-то ввёл верный код владельца бота (user_id ' + uid + '). Владелец не сменён, код погашен.');
      return true;
    }
    p.setProperty('OWNER_UID', String(uid)); p.deleteProperty('OWNER_REBIND'); kill('использован');
    log_('владелец привязан: ' + uid + (cur && cur !== uid ? ' (был ' + cur + ')' : ''));
    sendUser_(uid, '✅ Готово: вы — владелец бота в Google. Команда «В Производство: текст» публикует сообщение в группе сразу, без хостинга.');
    if (cur && cur !== uid) sendUser_(cur, 'Владелец бота сменён на user_id ' + uid + ' (по вашему разрешению).');
    return true;
  } finally { lk.releaseLock(); }
}
function ownerCode() { var A = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789', b = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, Utilities.getUuid() + ':' + Utilities.getUuid()), c = ''; for (var i = 0; i < 10; i++) c += A.charAt((b[i] & 255) % 32); var p = P_(); p.setProperty('OWNER_CODE', c); p.setProperty('OWNER_CODE_T', String(Date.now())); p.deleteProperty('OWNER_TRIES'); console.log('код владельца: ' + c); }
function hooks() {
  var r = api_('GET', '/subscriptions');
  console.log('подписки MAX: ' + r[0] + ' ' + (((r[1] || {}).subscriptions) || []).map(function (s) { return String(s.url || '').replace(/([?&]s=)[^&]+/, '$1***').replace(/\/macros\/s\/([^/]{6})[^/?]+/, '/macros/s/$1…'); }).join(' | '));
}
function connectWebhook() {
  var url = webappUrl_(); if (!url || /\/dev$/.test(url)) { console.log('нет адреса веб-приложения: сначала «Начать развертывание» → Новое развёртывание → Веб-приложение'); return; }
  if (!kcmd_()) { console.log('нет K_CMD в свойствах скрипта — без него события не дойдут до хостинга. Сначала впишите K_CMD.'); return; }
  var sec = P_().getProperty('HOOK_SECRET'); if (!sec) { sec = Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, ''); P_().setProperty('HOOK_SECRET', sec); }
  if (!Object.keys(groups_()).length) seedGroups();
  var cur = api_('GET', '/subscriptions'), old = (((cur[1] || {}).subscriptions) || []).map(function (s) { return String(s.url || ''); });
  var r = api_('POST', '/subscriptions', null, { url: url + '?s=' + sec, update_types: HOOK_TYPES });
  console.log('подписка на скрипт: ' + r[0] + ' ' + JSON.stringify(r[1]).slice(0, 160));
  if (!ok_(r[0]) || (r[1] && r[1].success === false)) { console.log('MAX не принял подписку — хостинг остаётся как был'); return; }
  old.filter(function (o) { return o.indexOf(url) !== 0; }).forEach(function (o) { var d = api_('DELETE', '/subscriptions', { url: o }); console.log('снят прежний адрес (хостинг): ' + d[0]); });
  log_('вебхук переключён на скрипт');
  hooks();
}
function disconnectWebhook() {
  var url = webappUrl_(), cur = api_('GET', '/subscriptions');
  (((cur[1] || {}).subscriptions) || []).map(function (s) { return String(s.url || ''); }).filter(function (o) { return url && o.indexOf(url) === 0; })
    .forEach(function (o) { var d = api_('DELETE', '/subscriptions', { url: o }); console.log('снята подписка скрипта: ' + d[0]); });
  log_('вебхук скрипта снят'); hooks();
}
