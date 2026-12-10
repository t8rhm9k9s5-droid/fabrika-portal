// Сборка без комментариев (29.11.2026, deploy_slim.py; код тот же — сверено деревом разбора). Полный текст с комментариями — версия v80 этого проекта.
var API = ['https://platform-api2.max.ru', 'https://platform-api.max.ru'];
function P_() { return PropertiesService.getScriptProperties(); }
function tok_() { var t = P_().getProperty('MAX_TOKEN'); if (!t) throw new Error('нет MAX_TOKEN в свойствах скрипта'); return String(t).trim(); }
function mask_(s) { var t = P_().getProperty('MAX_TOKEN'); s = String(s == null ? '' : s); return t ? s.split(String(t).trim()).join('***') : s; }
function api_(method, path, query, body) {
  var q = query ? '?' + Object.keys(query).map(function (k) { return encodeURIComponent(k) + '=' + encodeURIComponent(query[k]); }).join('&') : '';
  var opt = { method: method.toLowerCase(), muteHttpExceptions: true, headers: { Authorization: tok_(), Accept: 'application/json' } };
  if (body != null) { opt.contentType = 'application/json'; opt.payload = JSON.stringify(body); }
  var last = [0, { message: 'нет связи' }];
  for (var i = 0; i < API.length; i++) {
    try {
      var r = (opt.method === 'post' && /^\/messages\b/.test(path) ? mxSend_ : fm_fetch_)(API[i] + path + q, opt), c = r.getResponseCode(), j = {};   // 10.12.2026 ревью GAS-1: отправка — под меткой mxSend_ (FM_MUST), предел 400 за запуск её не режет
      try { j = JSON.parse(r.getContentText()); } catch (e) { j = { raw: r.getContentText().slice(0, 200) }; }
      if (c === 404 && i < API.length - 1) { last = [c, j]; continue; }
      return [c, j];
    } catch (e) {   // 10.12.2026 ревью (tg4): после исключения отправка могла уже дойти (таймаут после приёма) — повтор на втором адресе только для GET
      var em = mask_(e && e.message || e);   //   или когда достоверно не ушло (нет связи/адреса до отправки); иначе «исход неизвестен» без повтора — без дублей
      if (/внешних запросов|за один запуск/.test(em)) return [0, { message: em, notSent: true }];
      last = [0, { message: em, notSent: true }];
      if (opt.method === 'get' || /Address unavailable|DNS|Unknown ?host|unable to resolve|ENOTFOUND|ECONNREFUSED|[Cc]onnection refused|Не удалось найти адрес|Адрес недоступен/.test(em)) continue;
      return [0, { message: 'исход неизвестен: ' + em, uncertain: true }];
    }
  }
  return last;
}
function ok_(c) { return c >= 200 && c < 300; }
function chats_(fresh) {
  var ca = CacheService.getScriptCache(), s = !fresh && ca.get('chats');
  if (s) return JSON.parse(s);
  var out = {}, marker = null;
  for (var n = 0; n < 5; n++) {
    var q = { count: 100 }; if (marker) q.marker = marker;
    var r = api_('GET', '/chats', q); if (!ok_(r[0])) break;
    (r[1].chats || []).forEach(function (c) { out[String(c.chat_id)] = { title: String(c.title || ''), type: String(c.type || ''), members: c.participants_count || null }; });
    marker = r[1].marker; if (!marker) break;
  }
  ca.put('chats', JSON.stringify(out), 600);
  return out;
}
function mxSend_(url, opt) { return fm_fetch_(url, opt); }   // 10.12.2026 ревью GAS-1: метка счётчика для отправок сообщений (FM_MUST)
