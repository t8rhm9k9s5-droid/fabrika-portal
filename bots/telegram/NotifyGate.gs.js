var GATE_IN = null, GATE_BYPASS = false, GATE_CHATS = null, GATE_MAXK = null;
var GATE_SLOTS = [[10, 30, 'Утро'], [15, 0, 'День'], [19, 0, 'Вечер']];
var GATE_SEND = { sendMessage: 1, sendPhoto: 1, sendDocument: 1, sendMediaGroup: 1, copyMessage: 1, forwardMessage: 1 };
var GATE_MAX_WAIT = 30 * 60000, GATE_Q_BYTES = 60000;
function gateChats_() {
  if (GATE_CHATS) return GATE_CHATS;
  var out = {};
  try { uaOwnerChats_().forEach(function (c) { out[String(c)] = 1; }); } catch (e) { }
  try { var U = tgUsers_(); Object.keys(U).forEach(function (k) { if (U[k] && U[k].role === 'admin' && U[k].chat) out[String(U[k].chat)] = 1; }); } catch (e) { }
  try { if (typeof mir_tgChat_ === 'function' && mir_tgChat_()) out[String(mir_tgChat_())] = 1; } catch (e) { }
  GATE_CHATS = out; return out;
}
function gateHold_(method, p) {
  if (GATE_BYPASS || !GATE_SEND[method] || !p || p.chat_id === undefined || p.chat_id === null) return false;
  if (p._now) { delete p._now; return false; }
  if (p.reply_markup && p.reply_markup.force_reply) return false;   // 10.12.2026 ревью TG-8: «ответьте на это сообщение» — нужен настоящий id сразу, иначе ответ не с чем сопоставить
  if (props().getProperty('gate_off') === '1') return false;
  var ch = String(p.chat_id);
  if (!gateChats_()[ch]) return false;
  if (GATE_IN !== null && String(GATE_IN) === ch) return false;
  var txt = String(p.text || p.caption || '');
  if (/^\s*(🔐|🔑)/.test(txt)) return false;
  if (/^\s*🚨/.test(txt) || /СРОЧН/.test(txt.replace(/<[^>]+>/g, '').slice(0, 40))) return false;
  if (/сводк/i.test(txt.replace(/<[^>]+>/g, '').replace(/[<>]/g, '').slice(0, 120)) && gateInSlot_(90)) return false;
  var item = { t: Date.now(), m: method, p: p };
  if (/^💬\s*<b>MAX/.test(txt) && !(GATE_MAXK && GATE_MAXK.info)) { item.due = Date.now() + GATE_MAX_WAIT; if (GATE_MAXK && GATE_MAXK.cid) item.mk = GATE_MAXK; }
  return gatePush_(item);
}
function gateLock_(fn) {
  var lk = LockService.getScriptLock(), had = lk.hasLock();
  if (!had && !lk.tryLock(8000)) return null;
  try { return fn(); } finally { if (!had) lk.releaseLock(); }
}
function gatePush_(item) {
  var r = gateLock_(function () {
    var q = b2Get_('gate_q', []); if (!Array.isArray(q)) q = [];
    q.push(item);
    b2Set_('gate_q', keepBytes_(q, GATE_Q_BYTES));
    return true;
  });
  return r === true;
}
function gateInSlot_(win) {
  var s = gateMsk_(Date.now()), hm = Number(s.slice(9, 11)) * 60 + Number(s.slice(12, 14));
  return GATE_SLOTS.some(function (sl) { var at = sl[0] * 60 + sl[1]; return hm >= at && hm < at + win; });
}
function gateMsk_(t) { return Utilities.formatDate(new Date(t || Date.now()), 'Europe/Moscow', 'yyyyMMdd HH:mm'); }
function gateTick_() {
  if (props().getProperty('gate_off') === '1') { gateFlush_('без ворот'); return; }
  var now = Date.now(), s = gateMsk_(now), day = s.slice(0, 8), hm = Number(s.slice(9, 11)) * 60 + Number(s.slice(12, 14));
  gateFlyHeal_(now);
  var due = gateTake_(function (x) { return x.due && x.due <= now; });
  var ans = due.filter(gateAnswered_);   // аудит 10.12.2026: ответ уже пришёл, а снять из очереди не удалось (замок занят 8 с) или обращение было «в полёте» — ⏰ не шлём, снимаем, как maxownans
  if (ans.length) { due = due.filter(function (x) { return ans.indexOf(x) < 0; }); gateDone_([{ items: ans, res: { st: 'ok' } }], 'MAX: ответ уже был — без ⏰'); }
  if (due.length) gateDone_(due.map(function (x) {
    var p = JSON.parse(JSON.stringify(x.p)); p.text = '⏰ <b>В MAX ждёт вашего ответа</b> (больше 30 мин)\n' + String(p.text || '');
    return { items: [x], res: gateSend_(x.m, p) };
  }), 'MAX 30 мин');
  var rt = gateTake_(function (x) { return (x.tries && x.na && x.na <= now || /^\s*(🔐|🔑)/.test(String(x.p && x.p.text || ''))) && !(x.due && x.due > now); });
  if (rt.length) gateBatch_(rt, 'Повтор (не дошло раньше)');
  var last = props().getProperty('gate_last') || '';
  for (var i = GATE_SLOTS.length - 1; i >= 0; i--) {
    var sl = GATE_SLOTS[i], at = sl[0] * 60 + sl[1], key = day + '-' + at;
    var lp = String(last).split('-'), due = lp[0] !== day || !(Number(lp[1]) >= at);   // 05.12.2026 ревью №1: «…-900» < «…-1140» строкой = false — вечерний слот не срабатывал; день и минуты — отдельно
    if (hm >= at) { if (due) {
      var sx = sl[2] === 'День' ? gateSalesLine_() : '';
      props().setProperty('gate_last', key);
      if (sx) uaOwnerChats_().forEach(function (c) { gatePush_({ t: Date.now(), m: 'sendMessage', p: { chat_id: c, text: sx } }); });
      if (sl[2] === 'Вечер') gateArchive_(); else gateFlush_(sl[2] + ' ' + ('0' + sl[0]).slice(-2) + ':' + ('0' + sl[1]).slice(-2)); } break; }
  }
}
function gateAnswered_(x) {
  var mk = x && x.mk; if (!mk || !mk.cid) return false;
  try { var c = CacheService.getScriptCache(); if (mk.mid && c.get('oar' + mk.mid)) return true; var a = Number(c.get('oa' + mk.cid)) || 0; return !!a && Number(mk.ts) <= a; } catch (e) { return false; }
}
function gateSalesLine_() {
  try {
    var L = b2LiveLb_(), t = L && L.status && L.status.stoday, f = function (v) { return String(Math.round(Number(v) || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); };
    if (!t || String(t.d || '').replace(/-/g, '') !== gateMsk_(Date.now()).slice(0, 8) || t.qty == null || t.sum == null) return '';
    return '📈 Продано сегодня к ' + String(t.at || String(t.t || '').slice(11, 16)).replace(/[^\d:]/g, '') + ': ' + f(t.qty) + ' шт · ' + f(t.sum) + ' ₽ (1С, неполный день)';
  } catch (e) { return ''; }
}
var GATE_TRIES = 6, GATE_FLY_MAX = 20 * 60000;
function gateSend_(m, p) {
  GATE_BYPASS = true;
  try {
    var r = tgRaw_(m, p);
    if (r && r.ok) return { st: 'ok' };
    if (r && r.ok === false) {
      var c = Number(r.error_code) || 0, d = String(r.description || '');
      if (c === 400 && /parse entities/i.test(d) && p.parse_mode) { var p2 = JSON.parse(JSON.stringify(p)); delete p2.parse_mode; ['text', 'caption'].forEach(function (k) { if (p2[k]) p2[k] = String(p2[k]).replace(/<[^>]+>/g, ''); }); var r2 = tgRaw_(m, p2); if (r2 && r2.ok) return { st: 'ok' }; }
      if (c === 429 || c >= 500) return { st: 'retry', e: c + ' ' + d.slice(0, 100) };
      return { st: 'dead', e: c + ' ' + d.slice(0, 100) };
    }
    if (r === null && !tgToken_()) return { st: 'retry', e: 'нет токена' };
    return { st: 'unk', e: 'непонятный ответ Telegram' };
  } catch (e) {
    var msg = String(e && e.message || e);
    if (/too many times|Service invoked|Превышен|quota|Address unavailable|DNS|Timeout|за один запуск уже|лимит внешних запросов/i.test(msg)) return { st: 'retry', e: msg.slice(0, 100) };   // аудит 10.12.2026: защита FetchMeter (400 запросов за запуск) и таймаут — повтор, а не «исход неизвестен» навсегда
    return { st: 'unk', e: msg.slice(0, 100) };
  } finally { GATE_BYPASS = false; }
}
function gateTake_(pick) {
  return gateLock_(function () {
    var q = b2Get_('gate_q', []) || [], g = [], keep = [], now = Date.now();
    q.forEach(function (x) { (pick(x) && !(x.na && x.na > now) ? g : keep).push(x); });
    if (!g.length) return [];
    var fly = b2Get_('gate_fly', []) || []; g.forEach(function (x) { x.fly = now; fly.push(x); });
    b2Set_('gate_fly', fly); b2Set_('gate_q', keep);
    return g;
  }) || [];
}
function gateDone_(rows, label) {
  var n = { ok: 0, retry: 0, dead: 0, unk: 0 };
  gateLock_(function () {
    var fly = b2Get_('gate_fly', []) || [], q = b2Get_('gate_q', []) || [], dead = b2Get_('gate_dead', []) || [], unk = b2Get_('gate_unk', []) || [], now = Date.now();
    var key = function (x) { return [x.t, x.fly, x.m, String(x.p && x.p.chat_id), String(x.p && (x.p.text || x.p.caption) || '').length].join(':'); }, gone = {};
    rows.forEach(function (r) {
      r.items.forEach(function (x) {
        gone[key(x)] = 1; n[r.res.st]++;
        if (r.res.st === 'ok') return;
        var y = JSON.parse(JSON.stringify(x)); delete y.fly; y.e = r.res.e; y.tries = (y.tries || 0) + 1;
        if (r.res.st === 'retry' && y.tries < GATE_TRIES) { y.na = now + Math.min(60, 5 * y.tries) * 60000; q.push(y); }
        else if (r.res.st === 'unk') unk.push(y); else dead.push(y);
      });
    });
    b2Set_('gate_fly', fly.filter(function (x) { return !gone[key(x)]; }));
    var q2 = keepBytes_(q, GATE_Q_BYTES); if (q2.length < q.length) try { log_('ворота', 'очередь переполнена: отброшено ' + (q.length - q2.length) + ' старых'); } catch (e) { }
    b2Set_('gate_q', q2); b2Set_('gate_dead', keepBytes_(dead, 50000)); b2Set_('gate_unk', keepBytes_(unk, 50000));
  });
  try { log_('ворота', (label || 'сброс') + ': ушло ' + n.ok + (n.retry ? ', повторим ' + n.retry : '') + (n.dead ? ', не доставлено ' + n.dead : '') + (n.unk ? ', исход неизвестен ' + n.unk : '')); } catch (e) { }
  return n;
}
function gateFlyHeal_(now) {
  gateLock_(function () {
    var fly = b2Get_('gate_fly', []) || []; if (!fly.length) return;
    var old = fly.filter(function (x) { return now - (x.fly || 0) > GATE_FLY_MAX; }); if (!old.length) return;
    var unk = b2Get_('gate_unk', []) || []; old.forEach(function (x) { x.e = 'оборвалась отправка'; unk.push(x); });
    b2Set_('gate_unk', keepBytes_(unk, 50000)); b2Set_('gate_fly', fly.filter(function (x) { return now - (x.fly || 0) <= GATE_FLY_MAX; }));
    try { log_('ворота', 'оборванная отправка: ' + old.length + ' — в «исход неизвестен»'); } catch (e) { }
  });
}
function gateFlush_(label) {
  var now = Date.now();
  return gateBatch_(gateTake_(function (x) { return !(x.due && x.due > now); }), label);
}
function gateBatch_(go, label) {
  if (!go.length) return 0;
  var by = {}, rows = [];
  go.forEach(function (x) { var c = String(x.p.chat_id); (by[c] = by[c] || []).push(x); });
  Object.keys(by).forEach(function (c) {
    var plain = [], other = [];
    by[c].forEach(function (x) { (x.m === 'sendMessage' && !x.p.reply_markup ? plain : other).push(x); });
    if (plain.length) {
      var head = '🗂 <b>' + (label || 'Сообщения') + '</b> · ' + plain.length + ' ' + (plain.length === 1 ? 'сообщение' : plain.length < 5 ? 'сообщения' : 'сообщений');
      var parts = [], cur = { t: head, items: [] };
      plain.forEach(function (x) {
        var blk = '<i>' + gateMsk_(x.t).slice(9) + '</i> ' + String(x.p.text || '');
        if ((cur.t + '\n\n' + blk).length > 3900 && cur.items.length) { parts.push(cur); cur = { t: blk.slice(0, 3900), items: [x] }; } else { cur.t = (cur.t + '\n\n' + blk).slice(0, 4000); cur.items.push(x); }
      });
      parts.push(cur);
      parts.forEach(function (pt) { rows.push({ items: pt.items, res: gateSend_('sendMessage', { chat_id: Number(c) || c, text: pt.t, parse_mode: 'HTML', disable_web_page_preview: true }) }); });
    }
    other.forEach(function (x) { rows.push({ items: [x], res: gateSend_(x.m, x.p) }); });
  });
  return gateDone_(rows, label).ok;
}
function gateRep_(full) { var o = { last: props().getProperty('gate_last') || '' }; ['gate_q', 'gate_fly', 'gate_dead', 'gate_unk', 'gate_arch'].forEach(function (k) { var L = b2Get_(k, []) || []; o[k] = { n: L.length, items: L.slice(full ? -60 : -10).map(function (x) { return { t: gateMsk_(x.t), chat: String(x.p.chat_id).slice(-4), e: x.e || '', tries: x.tries || 0, txt: String(x.p.text || x.m).replace(/<[^>]+>/g, '').slice(0, full ? 600 : 60) }; }) }; }); return o; }
function gateNeedsAnswer_(t) {
  t = String(t || '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  if (!t) return false;
  if (t.indexOf('?') >= 0) return true;
  var low = t.toLowerCase();
  if (/(^|[^а-яё])(подскаж(и|ите)|уточните|сообщите|напишите|ответьте|прошу|просьба|просим|согласуйте|согласовать|подтвердите|подтвердить|разрешите|утвердите|утвердить|одобрите|решите|дайте|что делать|как быть|как поступить|нужно ли|надо ли|можно ли|стоит ли|будет ли|есть ли|жд[её]м? (ваш\S*|ответ\S*|решени\S*)|нуж(ен|но|на|ны) (ваш\S*|ответ\S*|решени\S*))(?![а-яё])/.test(low)) return true;
  return /(^|[.!…\n]\s*|,\s+)(когда|где|куда|кто|кому|какой|какая|какое|какие|сколько|почему|зачем)(?![а-яё])[^.!…]*$/.test(low) && low.length < 200 && /(^|[.!…\n]\s*)(когда|где|куда|кто|кому|какой|какая|какое|какие|сколько|почему|зачем)(?![а-яё])/.test(low);
}
function gateArchive_() {
  var go = gateTake_(function (x) { return !(x.due && x.due > Date.now()) && x.m === 'sendMessage' && !x.p.reply_markup; });
  if (go.length) gateLock_(function () {
    var arch = b2Get_('gate_arch', []) || [], fly = b2Get_('gate_fly', []) || [], k = {};
    go.forEach(function (x) { k[x.t + ':' + x.fly] = 1; var y = JSON.parse(JSON.stringify(x)); delete y.fly; arch.push(y); });
    b2Set_('gate_arch', keepBytes_(arch, 60000)); b2Set_('gate_fly', fly.filter(function (x) { return !k[x.t + ':' + x.fly]; }));
  });
  try { log_('ворота', 'Вечер 19:00: ' + go.length + ' сообщ. — в журнал, без пачки в Telegram'); } catch (e) { }
  return gateFlush_('Вечер 19:00');
}
