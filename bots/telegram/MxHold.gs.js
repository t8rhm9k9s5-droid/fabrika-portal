// 10.12.2026 ревью (tg4, заключение контролёра ботов): три защиты бота Telegram.
// 1) «MAX 403» — бот MAX (v97) ночью (19:00–07:00) и по запрету отказывает в личном сообщении сотруднику. Отказ «тихие часы» —
//    сообщение ложится в очередь (свойства скрипта, как у шлюза NotifyGate) и уходит после 07:00 ближайшего рабочего дня; без дублей;
//    срок жизни 3 суток — потом запись в журнал g4_log и строка владельцу через шлюз. Отказ «запрет по списку», «руководству напоминаний нет»,
//    «нет допуска» — не повторяем, запись в журнал.
// 2) Руководству напоминаний нет (второй рубеж после робота): повторы/напоминания руководителям не уходят — строка владельцу в сводке.
//    Список — leaders.json из «Для ботов» (тот же, что у робота), плюс встроенный (как у бота MAX, с Сотрудник4) и настройка автономии.
// 3) Сторож таймеров: раз в сутки сверяет таймеры проекта (ScriptApp.getProjectTriggers) с разрешёнными обработчиками; чужой
//    или закрытый проверкой editorOnly_/gsrOnly_ обработчик падал бы каждый запуск — сообщает владельцу через шлюз.
var MXH_SEND = { sendMessage: 1, sendPhoto: 1, sendDocument: 1 }, MXH_KEEP = 3 * 864e5, MXH_BYTES = 60000, MXH_ITEM_MAX = 20000, MXH_TRIES = 6, MXH_FLY_MAX = 20 * 60000;
var MXH_FLUSHING = false;
function mxh_hash_(s) { s = String(s); var a = 5381, b = 52711; for (var i = 0; i < s.length; i++) { var c = s.charCodeAt(i); a = (a * 33) ^ c; b = (b * 31 + c) | 0; } return ((a >>> 0).toString(16) + (b >>> 0).toString(16)); }
function mxh_why_(j) {   // причина отказа бота MAX в личном словом: quiet | ban | leader | gate | ''
  if (!j || j.ok) return '';
  var d = String(j.description || j.error || '');
  if (j.reason && /^(quiet|ban|leader|gate)$/.test(String(j.reason))) return String(j.reason);
  if (j.quiet || /^MAX 403: нельзя лично: тихие часы/.test(d) || /^тихие часы 19:00/.test(d)) return 'quiet';
  if (!/^MAX 403: нельзя лично|^нельзя лично|лично бот не пишет/.test(d)) return '';
  return /запрет по списку|лично бот не пишет/.test(d) ? 'ban' : /руководств/.test(d) ? 'leader' : 'gate';
}
function mxh_clean_(d) {   // команда для очереди: без метки FX (_g4fx) — утром это новая отправка
  var o = JSON.parse(JSON.stringify(d || {}));
  if (o.params && o.params._g4fx) delete o.params._g4fx;
  return o;
}
function mxh_who_(d) { var p = d && d.params || {}; return String(d && d.op === 'dm' ? 'MAX ' + (d.uid || d.name || '') : 'чат ' + (p.chat_id || '')); }
// вызывается из g4_maxCmd_ для op tgcall (sendMessage/sendPhoto/sendDocument) и op dm; null — ответ MAX оставить как есть
function mxh_onRefuse_(d, j) {
  if (MXH_FLUSHING || !d || !j || j.ok) return null;
  var isSend = d.op === 'dm' || (d.op === 'tgcall' && MXH_SEND[String(d.method)]); if (!isSend) return null;
  var why = mxh_why_(j); if (!why) return null;
  var desc = String(j.description || j.error || '').slice(0, 160);
  if (why === 'quiet') {
    var h = mxh_hold_(mxh_clean_(d));
    if (h) return { ok: true, held: true, deferred: 'quiet', result: {} };   // как у шлюза (TG-8): id сообщения ещё нет
    try { g4_log_('mx403', 'тихие часы, отложить не удалось (очередь/размер) — ' + mxh_who_(d) + ': ' + desc); } catch (e) { }
    return null;
  }
  try { g4_log_('mx403', 'не отправлено и не повторяется (' + why + ') — ' + mxh_who_(d) + ': ' + desc); } catch (e2) { }
  var out = {}; for (var k in j) out[k] = j[k]; out.blocked = why; out.state = 'permanent';
  return out;
}
function mxh_hold_(d) {
  var s = JSON.stringify(d); if (s.length > MXH_ITEM_MAX) return false;   // большие вложения (b64) в свойства не кладём
  var k = mxh_hash_(s);
  var r = gateLock_(function () {
    var q = b2Get_('mxh_q', []); if (!Array.isArray(q)) q = [];
    if (q.some(function (x) { return x && x.k === k; })) return true;   // уже ждёт — без дублей
    var fly = b2Get_('mxh_fly', []) || []; if (fly.some(function (x) { return x && x.k === k; })) return true;
    q.push({ k: k, t: Date.now(), d: d });
    var q2 = keepBytes_(q, MXH_BYTES); if (q2.length < q.length) { try { g4_log_('mx403', 'очередь до утра переполнена: отброшено старых ' + (q.length - q2.length)); } catch (e) { } }
    b2Set_('mxh_q', q2);
    return q2.some(function (x) { return x && x.k === k; });
  });
  return r === true;
}
function mxh_expire_(now) {   // старше 3 суток — журнал и строка владельцу (через шлюз — в ближайшую сводку)
  var old = gateLock_(function () {
    var q = b2Get_('mxh_q', []) || [], keep = [], gone = [];
    q.forEach(function (x) { (x && now - (x.t || 0) > MXH_KEEP ? gone : keep).push(x); });
    if (gone.length) b2Set_('mxh_q', keep);
    return gone;
  }) || [];
  if (!old.length) return 0;
  var L = old.map(function (x) { return mxh_who_(x.d) + ' (с ' + b2Msk_(x.t, 'dd.MM HH:mm') + ')'; });
  try { g4_log_('mx403', 'просрочено 3 суток, не отправлено: ' + L.join('; ').slice(0, 450)); } catch (e) { }
  try { tgOwnerNote_('ℹ️ Не ушли в MAX за 3 суток (ночь/выходные, ждали утра рабочего дня): ' + old.length + '\n• ' + L.slice(0, 5).join('\n• ')); } catch (e2) { }
  return old.length;
}
function mxh_tick_(now) {
  now = now || Date.now();
  mxh_expire_(now);
  gateLock_(function () {   // оборванная отправка — «исход неизвестен», без повтора (без дублей)
    var fly = b2Get_('mxh_fly', []) || []; if (!fly.length) return;
    var old = fly.filter(function (x) { return now - (x.fly || 0) > MXH_FLY_MAX; }); if (!old.length) return;
    b2Set_('mxh_fly', fly.filter(function (x) { return now - (x.fly || 0) <= MXH_FLY_MAX; }));
    try { g4_log_('mx403', 'оборвалась утренняя отправка, исход неизвестен: ' + old.map(function (x) { return mxh_who_(x.d); }).join('; ').slice(0, 400)); } catch (e) { }
  });
  if (quietNow_() || !evWorkDay_(now)) return 0;   // после 07:00 ближайшего рабочего дня
  var go = gateLock_(function () {
    var q = b2Get_('mxh_q', []) || []; if (!q.length) return [];
    var g = [], keep = [];
    q.forEach(function (x) { (g.length < 10 && !(x.na && x.na > now) ? g : keep).push(x); });
    if (!g.length) return [];
    var fly = b2Get_('mxh_fly', []) || []; g.forEach(function (x) { x.fly = now; fly.push(x); });
    b2Set_('mxh_fly', fly); b2Set_('mxh_q', keep);
    return g;
  }) || [];
  if (!go.length) return 0;
  var back = [], sent = 0, drop = [];
  MXH_FLUSHING = true;
  try {
    go.forEach(function (x) {
      var j = null; try { j = g4_maxCmd_(x.d); } catch (e) { j = null; }
      var why = mxh_why_(j), y = JSON.parse(JSON.stringify(x)); delete y.fly;
      if (j && (j.ok || /уже отправлено/.test(String(j.error || '')))) { sent++; return; }
      if (why === 'quiet') { back.push(y); return; }
      if (why) { drop.push(mxh_who_(x.d) + ' — ' + why); return; }
      if (!j || j.state === 'retry' || Number(j.error_code) === 429 || Number(j.error_code) >= 500) {
        y.tries = (y.tries || 0) + 1; y.na = now + 10 * 60000 * y.tries;
        if (y.tries < MXH_TRIES) back.push(y); else drop.push(mxh_who_(x.d) + ' — MAX не ответил ' + y.tries + ' раз');
        return;
      }
      drop.push(mxh_who_(x.d) + ' — ' + String(j.description || j.error || j.state || 'отказ').slice(0, 100));   // исход неизвестен/отказ — без повтора
    });
  } finally { MXH_FLUSHING = false; }
  var keys = {}; go.forEach(function (x) { keys[x.k] = 1; });
  gateLock_(function () {
    var fly = b2Get_('mxh_fly', []) || [], q = b2Get_('mxh_q', []) || [];
    b2Set_('mxh_fly', fly.filter(function (x) { return !keys[x.k]; }));
    b2Set_('mxh_q', keepBytes_(back.concat(q), MXH_BYTES));
  });
  try { g4_log_('mx403', 'утро: ушло отложенных ' + sent + (back.length ? ', ждут ' + back.length : '') + (drop.length ? '; не отправлено: ' + drop.join('; ').slice(0, 350) : '')); } catch (e3) { }
  return sent;
}

// ---- 2) руководству напоминаний нет ----
var LD_DEF = [
  { fio: 'Сотрудник20 Сотрудник33 Отчество1', mail: ['user4@example.org', 'user3@example.org'], names: ['Сотрудник33 М', 'Сотрудник33 Сотрудник20', 'Сотрудник20 Сотрудник33', 'Сотрудник33 Отчество1'], owner: true },
  { fio: 'Сотрудник13 Сотрудник89 Отчество29', mail: ['user50@example.org'], names: ['Сотрудник89 Сотрудник13', 'Сотрудник13 Сотрудник89', 'Сотрудник89 Отчество29'], unique_surname: true },
  { fio: 'Сотрудник7 Сотрудник10 Отчество23', mail: ['user44@example.org'], names: ['Сотрудник10 Сотрудник7', 'Сотрудник7 Сотрудник10', 'Сотрудник10 Отчество23'], unique_surname: true },
  { fio: 'Сотрудник28 Сотрудник37 Отчество1', mail: ['user46@example.org'], names: ['Сотрудник37 Сотрудник28', 'Сотрудник28 Сотрудник37', 'Сотрудник37 Отчество1'] },
  { fio: 'Сотрудник12 Сотрудник54 Отчество14', mail: ['user23@example.org'], names: ['Сотрудник12 Ю. А.', 'Сотрудник54 Сотрудник12', 'Сотрудник12 Сотрудник54'], unique_surname: true },
  { fio: 'Сотрудник8 Сотрудник11 Отчество13', mail: ['user17@example.org'], names: ['Сотрудник11 Сотрудник8', 'Сотрудник8 Сотрудник11', 'Сотрудник8 К. В.'], unique_surname: true },
  { fio: 'Сотрудник4 Сотрудник10', mail: [], uids: ['900000093'], names: ['Сотрудник10 Сотрудник4', 'Сотрудник4 Сотрудник10', 'Сотрудник4 М.'], unique_surname: true },
  { fio: 'Сотрудник20 Сотрудник63 Отчество21', mail: ['user6@example.org'], names: ['Сотрудник20 А. А.', 'Сотрудник20 Сотрудник63', 'Сотрудник63 Сотрудник20'] }
];
var LD_REMIND = /^\s*⏰|напомина|повторно|срок ответа прош|без ответа|ответа (ещё |пока )?нет|ещё не ответил|жд[её]м (вашего )?ответ|не получил\S* ответ/i;
var LD_MEM = null;
function ld_n_(s) { return String(s == null ? '' : s).toLowerCase().replace(/ё/g, 'е').replace(/[^0-9a-zа-я]+/g, ' ').trim(); }
function ld_stem_(w) { w = ld_n_(w); if (/(ский|ская|цкий|цкая)$/.test(w)) return w.slice(0, -2); if (/(ова|ева|ина)$/.test(w)) return w.slice(0, -1); if (w.length > 5 && /[аяйь]$/.test(w)) return w.slice(0, -1); return w; }
function ld_list_() {   // leaders.json из «Для ботов» (робот) ∪ встроенный список; владелец — не руководство для этой проверки
  if (LD_MEM) return LD_MEM;
  var raw = [], seen = {};
  try { var J = typeof g4_bin_ === 'function' ? g4_bin_('leaders.json', 3600) : null; if (J && Array.isArray(J.people)) raw = J.people.slice(); } catch (e) { raw = []; }
  raw = raw.concat(LD_DEF);
  LD_MEM = raw.map(function (x) {
    var parts = ld_n_(x && x.fio).split(' ').filter(Boolean); if (parts.length < 2 || seen[parts.join(' ')]) return null; seen[parts.join(' ')] = 1;
    var mail = (x.mail || []).map(function (m) { return String(m).trim().toLowerCase(); });
    return { fio: String(x.fio), sur: ld_stem_(parts[0]), sur0: parts[0][0], first: parts[1], first_st: ld_stem_(parts[1]), pat: parts[2] || '', pat_st: ld_stem_(parts[2] || ''),
      mail: mail, uids: (x.uids || []).map(String), names: (x.names || []).map(ld_n_), unique: !!x.unique_surname, owner: !!x.owner || mail.indexOf('user4@example.org') >= 0 };
  }).filter(Boolean);
  return LD_MEM;
}
function ld_hit_(p, toks) {
  if (p.names.indexOf(toks.join(' ')) >= 0) return true;
  var words = toks.filter(function (t) { return t.length > 1; }), inits = toks.filter(function (t) { return t.length === 1; });
  var isSur = function (w) { return w.indexOf(p.sur) === 0; }, isFirst = function (w) { return w.indexOf(p.first_st) === 0; }, isPat = function (w) { return !!p.pat && w.indexOf(p.pat_st) === 0; };
  var hasSur = words.some(isSur), hasFirst = words.some(isFirst), hasPat = words.some(isPat), other = words.filter(function (w) { return !(isSur(w) || isFirst(w) || isPat(w)); });
  if (hasSur) { if (hasFirst) return true; if (inits.length) return inits[0] === p.first[0] && (inits.length < 2 || !p.pat || inits[1] === p.pat[0]); if (other.length) return false; return p.unique; }
  if (hasFirst && hasPat && !other.length) return true;
  if (hasFirst && inits.length && !other.length) return inits[0] === p.sur0;
  return false;
}
function ld_who_(name, uid, mail) {   // ФИО руководителя (не владельца) или ''
  var u = uid == null ? '' : String(uid), ml = String(mail || '').trim().toLowerCase(), toks = name ? ld_n_(name).split(' ').filter(Boolean) : [];
  var P = ld_list_();
  for (var i = 0; i < P.length; i++) {
    var p = P[i]; if (p.owner) continue;
    if ((u && p.uids.indexOf(u) >= 0) || (ml && p.mail.indexOf(ml) >= 0) || (toks.length && ld_hit_(p, toks))) return p.fio;
  }
  try { if (name && typeof au_isLeader === 'function' && au_isLeader(name) && !(P.some(function (p) { return p.owner && toks.length && ld_hit_(p, toks); }))) return String(name); } catch (e) { }
  return '';
}
function ld_chatWho_(chat) {   // руководитель по чату Telegram/MAX; чаты владельца и администраторов (шлюз) — не трогаем
  var c = String(chat == null ? '' : chat); if (!c) return '';
  try { if (typeof gateChats_ === 'function' && gateChats_()[c]) return ''; } catch (e) { }
  var U = {}; try { U = tgUsers_() || {}; } catch (e1) { U = {}; }
  var rec = U[c]; if (!rec) for (var k in U) if (U[k] && String(U[k].chat) === c) { rec = U[k]; break; }
  if (rec && String(rec.chat || c) === String((U[ITM_TO] || {}).chat)) return '';
  var uid = Number(c) >= MAX_BASE ? String(Number(c) - MAX_BASE) : '';
  return ld_who_(rec && rec.name || '', uid, rec && rec.mail || '');
}
// общий рубеж в tgRaw_: напоминание (⏰, «повторно», «без ответа»…) руководителю не уходит — строка владельцу в сводку (шлюз), запись в журнал
function ld_remindBlock_(method, p) {
  if (!MXH_SEND[method] || !p || p._remind === false) return null;
  var txt = String(p.text || p.caption || '').replace(/<[^>]+>/g, '');
  if (!(p._remind === true || LD_REMIND.test(txt.split('\n')[0].slice(0, 120)))) return null;   // только заголовок: цитата вопроса («…напоминаю…») первый вопрос не задевает
  var who = ld_chatWho_(p.chat_id); if (!who) return null;
  try { g4_log_('lead', 'напоминание руководителю не отправлено: ' + who + ' — ' + txt.replace(/\s+/g, ' ').slice(0, 200)); } catch (e) { }
  var ck = 'ldn_' + mxh_hash_(String(p.chat_id) + ':' + txt.slice(0, 300)), c = null;
  try { c = CacheService.getScriptCache(); } catch (e1) { c = null; }
  if (!c || !c.get(ck)) {
    if (c) try { c.put(ck, '1', 21600); } catch (e2) { }
    try { tgOwnerNote_('ℹ️ Руководству напоминаний нет — не отправил: ' + who + '\n«' + txt.replace(/\s+/g, ' ').slice(0, 300) + '»'); } catch (e3) { }
  }
  return { ok: true, held: true, skipped: 'leader', result: {} };
}

// ---- 3) сторож таймеров ----
// Обработчики, которые сами ставят GSR_IN_ (входы бота): только их таймерам можно доверять — остальные служебные функции закрыты editorOnly_/gsrOnly_.
var TRG_OK = ['poll', 'cp_flush', 'g4_hbCheck', 'g4_trkReport'];
function trg_check_() {   // [{h, why}] — таймеры проекта, которых нет среди разрешённых
  var G = typeof globalThis !== 'undefined' ? globalThis : this, out = [];
  ScriptApp.getProjectTriggers().forEach(function (t) {
    var h = String(t.getHandlerFunction() || ''); if (TRG_OK.indexOf(h) >= 0) return;
    var f = G[h], src = typeof f === 'function' ? String(f) : '';
    var why = !f ? 'такой функции в коде нет' : /^function[^{]*\{\s*(editorOnly_|gsrOnly_)\(\)/.test(src) ? 'закрыта проверкой «только из редактора» — по таймеру будет падать каждый запуск' : 'не из списка таймеров кода (поставлен вручную?)';
    out.push({ h: h, why: why });
  });
  return out;
}
function trg_watch_(now) {   // раз в сутки; владельцу — когда список изменился или раз в 7 дней, пока не исправлено
  now = now || Date.now();
  var p = props(), day = b2Msk_(now, 'yyyy-MM-dd'); if (p.getProperty('trg_chk_day') === day) return null;
  p.setProperty('trg_chk_day', day);
  var L = []; try { L = trg_check_(); } catch (e) { try { g4_log_('trg', 'проверка таймеров не удалась: ' + String(e && e.message || e).slice(0, 200)); } catch (e0) { } return null; }
  var sig = L.map(function (x) { return x.h + ':' + x.why; }).sort().join('|'), was = pj_(p.getProperty('trg_bad'), null) || {};
  if (!L.length) { if (was.sig) p.deleteProperty('trg_bad'); return L; }
  try { g4_log_('trg', 'таймеры вне списка: ' + sig.slice(0, 450)); } catch (e1) { }
  if (was.sig !== sig || now - (Number(was.t) || 0) > 7 * 864e5) {
    tgOwnerNote_('⚠️ Таймеры бота Telegram вне списка (' + L.length + '):\n• ' + L.map(function (x) { return x.h + ' — ' + x.why; }).join('\n• ') + '\nЧто сделать: в редакторе проекта удалить этот таймер или попросить Claude добавить обработчик в разрешённые.');
    p.setProperty('trg_bad', JSON.stringify({ sig: sig, t: now }));
  }
  return L;
}
