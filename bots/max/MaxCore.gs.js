var MX_OB_PAUSE = true;
var MX_TRIES = 5;
var MX_STALE_MS = 6 * 60000;
var MX_HOOK_BUDGET_MS = 8000;
var MX_GRP_FWD_HOUR = 20;
var MX_PRICE_HOUR = 6;
var MX_MAIL_PER_SENDER = 2;
var MX_ID_BASE = 7000000000000000;
var MX_SIGN = 'Т. В. Сотрудник20';
var MX_SIGN_BOT = 'Бот «Фабрика» (по правилам компании)';
var MX_MEM = {};
var MX_SHEETS = {
  mx_hist:      ['ts', 'cid', 'g', 'mid', 'uid', 'name', 'bot', 'text', 'rmid', 'ruid', 'rname', 'att', 'ment', 'k', 'fl'],
  mx_grp_owner: ['k', 'ts', 'cid', 'g', 'mid', 'uid', 'n', 'why', 'x'],
  mx_counters:  ['k', 'n', 't'],
  mx_hello:     ['uid', 't'],
  mx_files:     ['id', 'tok', 'url', 'k', 'n', 't'],
  mx_sent:      ['mid', 'text', 'format', 't'],
  mx_questions: ['cid', 'mid', 'ts', 'uid', 'name', 'text', 'status', 't'],
  mx_cmt_seen:  ['k', 't'],
  mx_dispute:   ['cid', 'uid', 't'],
  mx_price:     ['id', 'cid', 'g', 'mid', 'uid', 'name', 't'],
  mx_defer:     ['id', 'ts', 'cid', 'g', 'who', 'why', 'text', 'ctx', 't']
};
function mx_isGoogle() { return String(P_().getProperty('MODE') || '').trim().toLowerCase() === 'google'; }
function mx_doPost(e) {
  try {
    if (e && e.parameter && e.parameter.d && e.parameter.t) return json_(mx_cmd(e));
    var raw = (e && e.postData && e.postData.contents) || '', u = null;
    try { u = JSON.parse(raw); } catch (x) { u = null; }
    if (u && u.op === 'tgcall' && !u.update_type) return json_(mx_tgcallJson(u));
    return json_(mx_hook(e, raw, u));
  } catch (x) { mx_log('err', 'doPost: ' + mx_errText(x)); return json_({ ok: false, error: 'ошибка' }); }
}
function mx_hook(e, raw, u) {
  var sec = P_().getProperty('HOOK_SECRET');
  if (!sec || !e || !e.parameter || e.parameter.s !== sec) return { ok: false };
  if (!u || typeof u !== 'object' || !u.update_type) return { ok: true };
  var key = mx_updKey(u);
  if (mx_seenGet(key)) return { ok: true, dup: true };   // 04.12.2026: повтор вебхука — из кэша, без листа и замка
  if (findRow_('max_in', key)) { mx_seenPut(key); return { ok: true, dup: true }; }
  var r = inPut_(key, String(u.update_type), raw);
  if (!r.ok) { mx_log('err', 'очередь: не записано (' + r.err + ')'); return { ok: false, error: 'очередь' }; }
  mx_seenPut(key);
  if (r.dup) return { ok: true, dup: true };
  var t0 = Date.now(), n = mx_drain(MX_HOOK_BUDGET_MS, 3);
  if (Date.now() - t0 < MX_HOOK_BUDGET_MS / 2) mx_histFlush(MX_HOOK_BUDGET_MS / 2);
  return { ok: true, n: n };
}
function mx_updKey(u) {
  var m = u.message || {}, b = m.body || {}, cb = u.callback || {}, us = u.user || {};
  return 'e' + sha256hex_([String(u.update_type || ''), String(b.mid || ''), String(cb.callback_id || ''), String(u.timestamp || ''), String(us.user_id || '')].join(':')).slice(0, 40);
}
function mx_drain(budgetMs, batch) {
  var t0 = Date.now(), n = 0, timeUp = true, err = false;
  while (Date.now() - t0 < budgetMs) {
    var items = st_inClaim(Math.min(batch || 5, 3), MX_TRIES, MX_STALE_MS); if (!items.length) { timeUp = false; break; }
    items.forEach(function (it) {
      var raw = st_inBody(it.body); if (raw === null) { st_inFail(it.key, it.tries, 'тело события на Диске не найдено', true); return; }
      var u; try { u = JSON.parse(raw); } catch (x) { st_inFail(it.key, it.tries, 'не JSON', true); return; }
      try { mx_handle(u); st_inDone(it.key); n++; }
      catch (x) { mx_log('err', 'обработка ' + it.type + ': ' + mx_errText(x)); st_inFail(it.key, it.tries, mx_errText(x), it.tries >= MX_TRIES); if (it.tries < MX_TRIES) err = true; }
    });
  }
  mx_inDirty(timeUp, err);
  return n;
}
function mx_inDirty(timeUp, err) {
  try { var ca = CacheService.getScriptCache(); if (timeUp) ca.put('mx_in_dirty', '1', 21600); else ca.remove('mx_in_dirty'); if (err) ca.put('mx_in_retry', '1', (MX_TRIES + 2) * 60); } catch (x) { }
}
function mx_inDirtyGet() { try { var ca = CacheService.getScriptCache(); return !!(ca.get('mx_in_dirty') || ca.get('mx_in_retry')); } catch (x) { return true; } }
function mx_tick(budgetMs, batch) {
  var t0 = Date.now(), n = 0, left = function () { return budgetMs - (Date.now() - t0); };
  var full = new Date().getMinutes() % 5 === 0, ca0 = null; try { ca0 = CacheService.getScriptCache(); } catch (x) { }
  if (!full && ca0) { var lf = Number(ca0.get('mx_full_t') || 0); full = !lf || Date.now() - lf > 6 * 60000; }   // 10.12.2026: тик мог пропустить «круглую» минуту (один тик за раз)
  if (full && ca0) { try { ca0.put('mx_full_t', String(Date.now()), 3600); } catch (x) { } }
  if (full || mx_inDirtyGet()) { try { n = mx_drain(Math.max(5000, budgetMs * 0.6), batch || 10); } catch (x) { mx_log('err', 'очередь (триггер): ' + mx_errText(x)); mx_inDirty(true, true); } }
  if (full) {
    try { if (typeof mxd_tick === 'function') mxd_tick(); } catch (x) { mx_log('err', 'mx_direct: ' + mx_errText(x)); }
    try { mx_deferFlush(); } catch (x) { mx_log('err', 'отложенные: ' + mx_errText(x)); }
    try { mx_questionsTick(); } catch (x) { mx_log('err', 'вопросы: ' + mx_errText(x)); }
  }
  if (left() > 8000) { try { mx_histFlush(Math.min(left() - 3000, 30000)); } catch (x) { mx_log('err', 'история: ' + mx_errText(x)); } }
  if (!MX_OB_PAUSE && left() > 5000) { try { mx_obRun(Math.min(20000, left() - 2000)); } catch (x) { mx_log('err', 'outbox: ' + mx_errText(x)); } }
  if (new Date().getMinutes() % 30 === 7 && left() > 10000) { st_inTrim(3000); mx_countersTrim(); mx_histTrim(); st_inboxTrim(7); }
  return n;
}
function mx_outbox(key, kind, target, payload) {
  if (typeof ob_put !== 'function') { mx_log('err', 'outbox: нет модуля — потеряно ' + kind + ' ' + key); return false; }
  try { var r = ob_put(String(key).slice(0, 120), kind, String(target || ''), payload); if (r && r.ok) { mx_log('outbox', kind + ' ' + key + (r.dup ? ' (уже в очереди)' : ' — отложено')); return true; } mx_log('err', 'outbox: не записано ' + kind + ' ' + key); return false; }
  catch (x) { mx_log('err', 'outbox ' + kind + ' ' + key + ': ' + mx_errText(x)); return false; }
}
function mx_outboxUncertain(key, kind, target, payload, err) {
  if (!mx_outbox(key, kind, target, payload)) return false;
  try { if (typeof ob_mark === 'function') ob_mark(String(key).slice(0, 120), 'uncertain', null, String(err || 'исход неизвестен').slice(0, 200)); } catch (x) { mx_log('err', 'outbox uncertain ' + key + ': ' + mx_errText(x)); }
  return true;
}
function mx_obHandlers() {
  var mxRes = function (r) { if (ok_(r[0])) return { status: 'sent', result: { mid: String((((r[1] || {}).message || {}).body || {}).mid || '') } }; return { status: r[0] >= 400 && r[0] < 500 && r[0] !== 429 ? 'permanent' : 'retry', err: 'MAX ' + r[0] }; };
  return {
    mx_push: function (it) { var p = it.payload || {}; if (!mx_pushOn()) return { status: 'retry', err: 'push не настроен' }; return mx_push(p.ev || {}, !!p.now) ? { status: 'sent' } : { status: 'retry', err: 'cp_push отказал' }; },
    mx_tg:   function (it) {
      var pl = it.payload || {}, r = mx_tgCall(pl), st = mx_tgState(r), err = String((r && r.error) || '?').slice(0, 120);
      if (st === 'sent' && pl.op === 'maxown' && pl.cid && !(r && r.late)) { try { CacheService.getScriptCache().put('ownpend:' + pl.cid, '1', 21600); if (pl.mid) CacheService.getScriptCache().put('ownq:' + pl.mid, '1', 21600); } catch (x0) { } }   // 10.12.2026: обращение дошло из очереди позже — снова ждём ответ владельца
      if (st === 'sent') return { status: 'sent', result: r.result || true };
      if (st === 'uncertain' || st === 'permanent') return { status: st, err: err };
      return { status: 'retry', err: err };
    },
    mx_user: function (it) { var p = it.payload || {}; if (!p.uid) return { status: 'permanent', err: 'нет uid' }; return mxRes(mx_sendUser(Number(p.uid), String(p.text || ''), p.extra || {})); },
    mx_chat: function (it) { var p = it.payload || {}; if (!p.cid || !mx_groupGet(String(p.cid))) return { status: 'permanent', err: 'нет группы' }; return mxRes(mx_sendChat(String(p.cid), String(p.text || ''), p.extra || {})); }
  };
}
function mx_obRun(budgetMs) {
  if (typeof ob_runner !== 'function' || !mx_isGoogle()) return 0;
  var r = ob_runner(mx_obHandlers(), budgetMs); return typeof r === 'number' ? r : (r && r.n) || 0;
}
function mx_queueTick() {
  if (!mx_isGoogle()) return;
  // 10.12.2026 (аудит): триггер раз в минуту, а тик живёт до 4 мин — шло до 4 тиков сразу, все бились за общий замок
  // (очередь, история) — отсюда долгие ожидания у op post/dm. Теперь один тик за раз; события между тиками разбирает вебхук.
  var ca = CacheService.getScriptCache(); if (ca.get('mx_tick_run')) return;
  ca.put('mx_tick_run', String(Date.now()), 300);
  try { mx_tick(240000, 10); } finally { try { ca.remove('mx_tick_run'); } catch (x) { } }
}
function mx_setupTriggers() {
  if (!mx_isGoogle()) { console.log('MODE не google — триггер mx_queueTick не ставится'); return false; }
  mx_removeTriggers();
  ScriptApp.newTrigger('mx_queueTick').timeBased().everyMinutes(1).create();
  console.log('триггер mx_queueTick (раз в минуту) поставлен'); return true;
}
function mx_removeTriggers() {
  ScriptApp.getProjectTriggers().forEach(function (t) { if (t.getHandlerFunction() === 'mx_queueTick') ScriptApp.deleteTrigger(t); });
}
function mx_tmSendChat(cid, text, opt) {
  opt = opt || {}; var extra = { format: opt.html ? 'html' : '' };
  if (opt.reply) extra.link = { type: 'reply', mid: String(opt.reply) };
  var r = mx_sendChat(String(cid), text, extra);
  if (!ok_(r[0]) && opt.reply && r[0] === 400) { delete extra.link; r = mx_sendChat(String(cid), text, extra); }
  return mx_tmRes(r);
}
function mx_tmSendUser(uid, text, opt) { return mx_tmRes(mx_sendUser(Number(uid), text, { format: (opt || {}).html ? 'html' : '' })); }
function mx_tmRes(r) {
  var ok = ok_(r[0]);
  return { ok: ok, mid: ok ? String((((r[1] || {}).message || {}).body || {}).mid || '') : '', code: r[0], err: ok ? '' : 'MAX ' + r[0] + ': ' + String((r[1] || {}).message || (r[1] || {}).code || '').slice(0, 120) };
}
function mx_tmDelete(mid) { var r = mx_opDelete({ mids: [String(mid)] }); if (!r.ok) return { ok: false, err: r.error }; var x = (r.res || [])[0] || {}; return { ok: !!x.ok, err: x.why || '' }; }
function mx_tmMembers(cid) {
  try { var M = members_(String(cid)); return { ok: Object.keys(M).length > 0, members: M, err: Object.keys(M).length ? '' : 'список пуст или MAX не ответил' }; }
  catch (x) { return { ok: false, members: {}, err: mx_errText(x) }; }
}
function mx_tmQueue(limit, budgetMs) { if (!mx_isGoogle()) return { ok: false, err: 'MODE' }; var b = Number(budgetMs) > 0 ? Math.max(5000, Math.min(40000, Number(budgetMs))) : 40000; return { ok: true, n: mx_tick(b, Number(limit) || 20) }; }
function mx_handle(u) {
  var type = String(u.update_type || ''), m = u.message || null;
  if (type === 'message_callback' && String((u.callback || {}).payload || '').indexOf('poll:') === 0) return mx_pollAnswer(u);
  if (type === 'message_callback' && String((u.callback || {}).payload || '').indexOf('mt:') === 0 && typeof mt_cb_ === 'function') return mt_cb_(u);
  if (type === 'message_callback' && String((u.callback || {}).payload || '').indexOf('ob:') === 0 && typeof obh_cb_ === 'function') return obh_cb_(u);
  if (type === 'bot_added' || type === 'bot_removed') return mx_groupMembership(u);
  if (type === 'chat_title_changed') { if (u.chat_id) mx_groupSave(String(u.chat_id), { title: String(u.title || '') }); return; }
  if (type === 'message_edited' || type === 'message_removed') return mx_histEvent(u);
  if (type === 'user_added' || type === 'user_removed') return;
  var rc = (m || {}).recipient || {}, ct = String(rc.chat_type || '');
  if (type === 'message_created' && m && ct === 'chat' && typeof mx_groupVoice === 'function') { try { mx_groupVoice(m); } catch (x) { mx_log('stt', 'голосовое: ' + mx_errText(x)); } }
  if (type === 'message_created' && m && ct !== 'dialog') mx_histAdd(mx_normMsg(m, rc));
  var c = mx_asComment(u); if (c) return mx_comment(c);
  if (type === 'message_created' && m) {
    var s = m.sender || {};
    var me = mx_botUid();
    if (s.is_bot || (me && String(s.user_id || '') === me)) return;
    if (ct === 'dialog') return mx_dialog(u, m);
    if (ct === 'chat') {
      var sq = typeof mx_sttQuiet === 'function' && mx_sttQuiet(m);
      if (!sq && typeof obh_onGroup_ === 'function') { try { if (obh_onGroup_(m)) return; } catch (e) { mx_log('obhod', 'группа: ' + mx_errText(e)); } }
      if (typeof regor_onMessage_ === 'function') regor_onMessage_(m);
      if (!sq && typeof mt_onGroup_ === 'function') { try { mt_onGroup_(m); } catch (e) { mx_log('mt', 'группа: ' + mx_errText(e)); } }
      return mx_group(m, u);
    }
    return;
  }
  if (type === 'message_callback' || type === 'bot_started') return mx_dialog(u, m);
  mx_log('unknown', type);
}
function mx_log(k, msg) { try { logRow_('mx:' + k, mx_maskPhones(mask_(String(msg))).slice(0, 500)); } catch (x) { console.log('mx_log: ' + x); } }
function mx_errText(x) { return String(x && x.message || x).slice(0, 300); }
function mx_sheet(name) { return MX_SHEETS[name] ? st_sheetFor(name, MX_SHEETS[name]) : sheet_(name); }
function mx_findRow(name, key, col) {
  var sh = mx_sheet(name), n = Math.max(sh.getLastRow(), 1);
  var f = sh.getRange(1, col || 1, n, 1).createTextFinder(String(key)).matchEntireCell(true).findNext();
  if (!f || f.getRow() === 1) return null;
  var r = f.getRow(); return { row: r, vals: sh.getRange(r, 1, 1, sh.getLastColumn()).getValues()[0] };
}
function mx_appendObj(name, o) {
  var hdr = MX_SHEETS[name] || SHEETS[name]; mx_sheet(name).appendRow(hdr.map(function (k) { return cell_(o[k]); }));
}
function mx_rows(name, n) {
  var sh = mx_sheet(name), hdr = MX_SHEETS[name] || SHEETS[name], last = sh.getLastRow(); if (last < 2) return [];
  var from = n ? Math.max(2, last - n + 1) : 2, V = sh.getRange(from, 1, last - from + 1, hdr.length).getValues();
  return V.map(function (r, i) { var o = { _row: from + i }; hdr.forEach(function (k, j) { o[k] = r[j]; }); return o; });
}
function mx_setObj(name, row, o) {
  var sh = mx_sheet(name), hdr = MX_SHEETS[name] || SHEETS[name];
  Object.keys(o).forEach(function (k) { var c = hdr.indexOf(k); if (c >= 0) sh.getRange(row, c + 1).setValue(cell_(o[k])); });
}
function mx_defaults() {
  return {
    phrases: {
      question: ['Спасибо за вопрос! Передали его специалисту — ответим здесь или в личных сообщениях.', 'Хороший вопрос! Уже уточняем у коллег и скоро ответим.', 'Спасибо, что спросили! Подготовим ответ и вернёмся к вам в ближайшее время.'],
      price: ['Спасибо за интерес! Цены и наличие подскажет менеджер — напишите, пожалуйста, ваш город и количество, или позвоните +7 000 000-00-09.', 'Спасибо! Передали ваш запрос менеджеру — он свяжется с вами и рассчитает стоимость.', 'Спасибо за интерес к нашей мебели! Актуальные цены и условия пришлёт менеджер — оставьте, пожалуйста, контакт в личных сообщениях.'],
      complaint: ['Нам очень жаль, что так вышло. Передали ваше сообщение ответственным — разберёмся и ответим.', 'Спасибо, что сообщили. Уже передали руководителю — свяжемся с вами, чтобы всё решить.', 'Приносим извинения за неудобства. Ваш комментарий получен и передан в работу.'],
      praise: ['Спасибо за тёплые слова! Нам очень приятно.', 'Спасибо! Передадим команде — это лучшая мотивация.', 'Благодарим за отзыв! Рады, что вам понравилось.'],
      general: ['Спасибо за ваш комментарий!', 'Спасибо, что вы с нами!', 'Спасибо за обратную связь — мы всё читаем.']
    },
    marketing: ['user29@example.org', 'user28@example.org'],
    head: [],
    cc: [],
    mail_types: ['question', 'price', 'complaint'],
    mail_day_max: 40,
    comment_chats: [],
    staff_ids: [],
    dm_allow: [],
    owner_names: '(?<![А-Яа-яЁё])(Сотрудник33(а|у|ом|е)?(\\s+Отчество1(а|у|ем|е)?)?|Т\\.\\s?В\\.)(?![А-Яа-яЁё])|(?<![А-Яа-яЁёA-Za-z])ТВ(?![А-Яа-яЁёA-Za-z])',
    mirror: ''
  };
}
function mx_set(k) {
  if (!MX_MEM.set) {
    var d = mx_defaults(), s = null, ca = CacheService.getScriptCache();
    try { s = JSON.parse(ca.get('mx_set') || 'null'); } catch (x) { s = null; }
    if (!s) {
      s = {};
      try { mx_rows('settings').forEach(function (r) { if (r.k) s[String(r.k)] = r.v; }); } catch (x) { mx_log('err', 'настройки: ' + mx_errText(x)); }
      try { ca.put('mx_set', JSON.stringify(s), 120); } catch (x) {}
    }
    Object.keys(s).forEach(function (key) {
      var v = s[key];
      if (typeof d[key] !== 'string' && typeof v === 'string' && /^[\[{]/.test(v.trim())) { try { v = JSON.parse(v); } catch (x) {} }
      if (typeof d[key] === 'number') v = Number(v) || d[key];
      d[key] = v;
    });
    MX_MEM.set = d;
  }
  return MX_MEM.set[k];
}
function mx_setPut(k, v) {
  var s = typeof v === 'string' ? v : JSON.stringify(v), r = mx_findRow('settings', k, 1);
  if (r) mx_setObj('settings', r.row, { v: s }); else mx_appendObj('settings', { k: k, v: s });
  try { CacheService.getScriptCache().remove('mx_set'); } catch (x) {}
  MX_MEM.set = null;
}
function mx_count(key, limit, add) {
  add = add === undefined ? 1 : Number(add) || 0;
  var lock = LockService.getScriptLock(); if (!lock.tryLock(10000)) return false;
  try {
    var r = mx_findRow('mx_counters', key, 1), n = r ? Number(r.vals[1]) || 0 : 0;
    if (add < 0) { if (r) mx_setObj('mx_counters', r.row, { n: Math.max(0, n + add), t: new Date() }); return true; }
    if (n + add > limit) return false;
    if (r) mx_setObj('mx_counters', r.row, { n: n + add, t: new Date() }); else mx_appendObj('mx_counters', { k: key, n: add, t: new Date() });
    return true;
  } catch (x) { mx_log('err', 'счётчик ' + key + ': ' + mx_errText(x)); return false; }
  finally { lock.releaseLock(); }
}
function mx_countersTrim() {
  try {
    var sh = mx_sheet('mx_counters'), R = mx_rows('mx_counters'), lim = Date.now() - 2 * 864e5;
    for (var i = R.length - 1; i >= 0; i--) { var t = R[i].t instanceof Date ? R[i].t.getTime() : 0; if (t && t < lim) sh.deleteRow(R[i]._row); }
  } catch (x) { mx_log('err', 'счётчики (обрезка): ' + mx_errText(x)); }
}
function mx_msk(fmt, d) { return Utilities.formatDate(d || new Date(), 'Europe/Moscow', fmt); }
function mx_hourKey() { return mx_msk('yyyy-MM-dd-HH'); }
function mx_dayKey() { return mx_msk('yyyy-MM-dd'); }
function mx_tsText(ms) { return mx_msk('dd.MM.yyyy HH:mm', new Date(Number(ms) || Date.now())) + ' МСК'; }
function mx_quiet() {
  if (typeof au_isQuiet === 'function') { try { return !!au_isQuiet(Date.now()); } catch (x) { mx_log('err', 'au_isQuiet: ' + mx_errText(x)); } }
  var h = Number(mx_msk('H')); if (h >= 19 || h < 7) return true;
  if (typeof tm_isHoliday_ === 'function') { try { return !!tm_isHoliday_(mx_dayKey()); } catch (x) {} }
  return false;
}
function mx_signNow() {
  if (typeof au_sign === 'function') { try { return String(au_sign(Date.now()) || MX_SIGN); } catch (x) { mx_log('err', 'au_sign: ' + mx_errText(x)); } }
  return mx_quiet() ? MX_SIGN_BOT : MX_SIGN;
}
function mx_workTime() {
  if (mx_quiet()) return false;
  var u = Number(mx_msk('u')), h = Number(mx_msk('H'));
  return u <= 5 && h >= 8 && h < 19;
}
function mx_isLeader(name, uid) {
  if (typeof au_isLeader === 'function') { try { return !!(au_isLeader(name) || (uid && au_isLeader(String(uid)))); } catch (x) { mx_log('err', 'au_isLeader: ' + mx_errText(x)); } }
  var own = mx_ownerUid(); if (own && Number(uid) === own) return true;
  return /(^|\s)(Сотрудник33\s*М|Сотрудник33\s+Отчество1|Сотрудник20\S*\s+Т(?![а-яё])|Сотрудник13|Сотрудник89|Сотрудник7|Сотрудник28\S*\s+Сотрудник37|Сотрудник37\s+Отчество1|Сотрудник28\S*\s+В\.\s*В\.|Сотрудник12|Сотрудник8|Сотрудник20\s+А(ндрей|\.\s*А\.))/i.test(String(name || ''));
}
function mx_isBanned(name) { return /попов|джанов/i.test(String(name || '')); }
function mx_maskPhones(s) { return String(s == null ? '' : s).replace(/(\+7|\b8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}\b/g, '[тел.]'); }
function mx_text(m) { return String(((m || {}).body || {}).text || '').trim(); }
function mx_name(s) {
  s = s || {}; var n = String((s.first_name || '') + ' ' + (s.last_name || '')).trim() || String(s.name || '') || 'без имени';
  return n + (s.username ? ' (@' + s.username + ')' : '');
}
function mx_attNote(m) {
  var a = ((m || {}).body || {}).attachments || []; if (!a.length) return '';
  var N = { image: 'фото', video: 'видео', audio: 'аудио', file: 'файл', sticker: 'стикер', location: 'место', contact: 'контакт', share: 'ссылка' }, seen = {}, k = [];
  a.forEach(function (x) { var t = N[x.type] || String(x.type || ''); if (t && !seen[t]) { seen[t] = 1; k.push(t); } });
  return k.length ? '[' + k.join(', ') + ']' : '';
}
function mx_hasMedia(m) { return (((m || {}).body || {}).attachments || []).some(function (x) { return x.type === 'image' || x.type === 'video' || x.type === 'file'; }); }
function mx_normMsg(m, rc) {
  var s = m.sender || {}, b = m.body || {}, lk = m.link || {}, rc2 = rc || m.recipient || {};
  var o = { ts: Number(m.timestamp || 0), cid: String(rc2.chat_id || ''), mid: String(b.mid || ''), uid: s.user_id || null, name: mx_name(s).slice(0, 80), bot: !!s.is_bot,
            text: mx_maskPhones(String(b.text || '')).slice(0, 4000), rmid: lk.type === 'reply' ? String((lk.message || {}).mid || '') : '',
            ruid: lk.type === 'reply' && lk.sender ? (lk.sender.user_id || null) : null, rname: lk.type === 'reply' && lk.sender ? mx_name(lk.sender).slice(0, 80) : '',
            att: (b.attachments || []).map(function (a) { var p = a.payload || {}, o2 = { type: String(a.type || ''), url: String(p.url || ''), name: String(a.filename || p.filename || '') }; if (a.stt) o2.stt = String(a.stt); return o2; }),
            ment: (b.markup || []).filter(function (x) { return x.type === 'user_mention' && x.user_id; }).map(function (x) { return x.user_id; }) };
  if (lk.type === 'forward') {
    o.fwd = { from: mx_name(lk.sender || {}).slice(0, 80), text: String((lk.message || {}).text || '').slice(0, 500) };
    // 10.12.2026 (maxdocs-1012): вложения пересланного сообщения — в att с меткой fwd:1 (раньше терялись: «Погрузка» 10.12 08:48, фото документов с «КПП ворота»)
    ((lk.message || {}).attachments || []).forEach(function (a) { var p = (a && a.payload) || {}; if (!a || !a.type) return; o.att.push({ type: String(a.type), url: String(p.url || ''), name: String(a.filename || p.filename || ''), fwd: 1 }); });
  }
  // 29.11.2026 (агент boty): голосовое без расшифровки — строкой в историю группы (иначе в отчёте по группе его не видно)
  mx_voiceMark_(o);
  if (!o.text) { var vf = (b.attachments || []).filter(function (a) { return a && a.type === 'audio' && a.sttFail; })[0]; if (vf) { o.text = '🎤 Голосовое — не расшифровано (' + String(vf.sttFail).slice(0, 60) + ')'; o.att.forEach(function (x) { if (x.type === 'audio') x.stt = 'fail'; }); } }
  return o;
}
// 10.12.2026 (аудит): голосовые — явная метка voice:1; без расшифровки — voice_note (текста нет, бот его не читает). Текст не меняем: от него зависят проверки ответов.
function mx_voiceMark_(o) {
  var A = (o && o.att) || [], au = A.filter(function (a) { return a && a.type === 'audio'; });
  if (!au.length) return o;
  o.voice = 1; if (!String(o.text || '').trim() && !au.some(function (a) { return a.stt; })) o.voice_note = '🎤 голосовое — текста нет, бот голосовые не читает; прослушать в MAX';
  return o;
}
function mx_botUid() {
  if (MX_MEM.me !== undefined) return MX_MEM.me;
  var ca = CacheService.getScriptCache(), v = ca.get('mx_me');
  if (!v) { var r = api_('GET', '/me'); v = ok_(r[0]) ? String((r[1] || {}).user_id || '') : ''; if (v) ca.put('mx_me', v, 21600); }
  MX_MEM.me = v || ''; return MX_MEM.me;
}
function mx_ownerUid() { return Number(P_().getProperty('OWNER_UID') || 0); }
function mx_msgBody(text, extra) {
  var body = { text: String(text == null ? '' : text).slice(0, 3990), format: 'html' }; Object.keys(extra || {}).forEach(function (k) { body[k] = extra[k]; });
  if (!body.format) delete body.format;
  return body;
}
/* 04.12.2026 (дубли ответов, жалоба Т. В. 05.11): кэш принятых событий 10 мин; та же отправка (текст+вложения) тому же адресату за 60 с — пропуск. Метка — только после успешной отправки. */
var MX_SEEN_TTL = 600, MX_SEND_DUP_S = 60;
function mx_seenGet(key) { try { return !!CacheService.getScriptCache().get('mxseen:' + key); } catch (x) { return false; } }
function mx_seenPut(key) { try { CacheService.getScriptCache().put('mxseen:' + key, '1', MX_SEEN_TTL); } catch (x) { } }
function mx_sendKey(kind, id, text, extra) { var att = ''; try { att = (extra && extra.attachments) ? JSON.stringify(extra.attachments) : ''; } catch (x) { att = 'att'; } return 'mxs:' + kind + ':' + String(id) + ':' + sha256hex_(String(text == null ? '' : text) + '|' + att).slice(0, 32); }
function mx_sendWas(k) { try { return !!CacheService.getScriptCache().get(k); } catch (x) { return false; } }
function mx_sendMark(k) { try { CacheService.getScriptCache().put(k, '1', MX_SEND_DUP_S); } catch (x) { } }
function mx_sendChat(cid, text, extra) {
  var dk = mx_sendKey('c', cid, text, extra);
  if (mx_sendWas(dk)) { mx_log('dup', 'повтор отправки в чат ' + cid + ' за ' + MX_SEND_DUP_S + ' с — пропущен'); return [200, { dup: true }]; }
  var r = api_('POST', '/messages', { chat_id: cid }, mx_msgBody(text, extra));
  if (ok_(r[0])) { mx_sendMark(dk); try { var msg = (r[1] || {}).message; if (msg) mx_histAdd(mx_normMsg(msg, msg.recipient || { chat_id: cid, chat_type: 'chat' })); } catch (x) {} }
  return r;
}
function mx_sendUser(uid, text, extra) {
  var dk = mx_sendKey('u', uid, text, extra);
  if (mx_sendWas(dk)) { mx_log('dup', 'повтор отправки пользователю ' + uid + ' за ' + MX_SEND_DUP_S + ' с — пропущен'); return [200, { dup: true }]; }
  var r = api_('POST', '/messages', { user_id: uid }, mx_msgBody(text, extra));
  if (ok_(r[0])) mx_sendMark(dk);
  return r;
}
function mx_answerCb(cbid, text) { if (cbid) api_('POST', '/answers', { callback_id: cbid }, { notification: String(text).slice(0, 200) }); }
function mx_maxKey() {
  if (MX_MEM.maxKey !== undefined) return MX_MEM.maxKey;
  var k = kcmd_(); MX_MEM.maxKey = k ? hmacHex_(k, 'fabrika-max-v1') : ''; return MX_MEM.maxKey;
}
function mx_keyOk(given) { var mine = mx_maxKey(); return !!mine && typeof given === 'string' && sha256hex_(given) === sha256hex_(mine); }
function mx_tgCall(payload) {
  var url = String(P_().getProperty('TG_APP_URL') || '').trim(), key = mx_maxKey(), kc = kcmd_();
  if (!/^https:\/\/script\.google\.com\//.test(url)) return { ok: false, error: 'нет TG_APP_URL' };
  if (!key || !kc) return { ok: false, error: 'нет K_CMD' };
  if (payload && payload.op === 'tgcall') { payload.meta = payload.meta || {}; if (!payload.meta.mid) payload.meta.mid = 'mx' + sha256hex_(String(payload.method || '') + ':' + JSON.stringify(payload.params || {})).slice(0, 24); }
  var p = {}; Object.keys(payload || {}).forEach(function (k) { if (k !== 'key') p[k] = payload[k]; });
  var d = JSON.stringify(p), t = Math.floor(Date.now() / 1000);
  p.key = key; p.t = t; p.d = d; p.s = hmacHex_(kc, 'mx:' + t + ':' + sha256hex_(d));
  try {
    var r = (/^(tgcall|maxown|maxupd)$/.test(String((payload || {}).op || '')) ? mxSend_ : fm_fetch_)(url, { method: 'post', contentType: 'application/json', payload: JSON.stringify(p), muteHttpExceptions: true, followRedirects: true });   // 10.12.2026 ревью GAS-1: сообщения в Telegram — под меткой mxSend_ (FM_MUST)
    var txt = r.getContentText(), code = r.getResponseCode(), j = null; try { j = JSON.parse(txt); } catch (x) { j = null; }
    if (!j) return { ok: false, error: 'скрипт Telegram ответил не JSON (' + code + ')', code: code };
    if (j.code === undefined) j.code = code;
    return j;
  } catch (x) { return { ok: false, error: 'скрипт Telegram: ' + mx_errText(x).split(key).join('***'), code: 0 }; }
}
function mx_tgState(r) {
  if (!r) return 'retry';
  if (r.ok) return 'sent';
  var st = String(r.state || '');
  if (st === 'retry' || st === 'uncertain' || st === 'permanent' || st === 'sent') return st;
  if (/^(нет TG_APP_URL|нет K_CMD)/.test(String(r.error || ''))) return 'permanent';
  if (Number(r.code) === 409 || /^скрипт Telegram/.test(String(r.error || ''))) return 'retry';
  return 'unknown';
}
function mx_tgOwner(text, buttons, note) {
  note = note || {};
  var kb = (buttons || []).map(function (b) { return [{ text: String(b.label).slice(0, 60), callback_data: String(b.data).slice(0, 64) }]; });
  var params = { chat_id: 'owner', text: String(text).slice(0, 3900), parse_mode: 'HTML', disable_web_page_preview: true };
  if (kb.length) params.reply_markup = { inline_keyboard: kb };
  var opId = String(note.id || note.mid || ''), meta = {}; Object.keys(note).forEach(function (k) { meta[k] = note[k]; });
  if (opId) meta.mid = opId;
  var p1 = { op: 'tgcall', method: 'sendMessage', params: params, meta: meta }, r = mx_tgCall(p1), st = mx_tgState(r), key = 'tgowner:' + (opId || p1.meta.mid);
  if (st === 'sent') return true;
  if (st === 'retry') { mx_log('tg', 'владельцу в Telegram — повторим (' + String(r.error || r.code || '').slice(0, 100) + ')'); mx_outbox(key, 'mx_tg', 'owner', p1); return false; }
  if (st === 'uncertain') { mx_log('tg', 'владельцу в Telegram — исход неизвестен, повтора нет: ' + String(r.error || '').slice(0, 100)); mx_outboxUncertain(key, 'mx_tg', 'owner', p1, r.error); return false; }
  if (st === 'permanent') { mx_log('tg', 'владельцу в Telegram не доставлено (окончательно): ' + String(r.error || '').slice(0, 120)); return false; }
  var plain = String(text).replace(/<[^>]+>/g, '') + (kb.length ? '\n\nОтветить: ' + (buttons || []).map(function (b) { return '«' + b.label + '»'; }).join(' / ') + ' — напишите в бот.' : '');
  var p2 = { op: 'maxown', mid: String(opId || p1.meta.mid), ts: Date.now(), g: String(note.g || 'бот MAX'), n: 'бот', why: String(note.why || 'сообщение бота'), x: plain.slice(0, 3000), att: '' };
  var r2 = mx_tgCall(p2);
  if (!(r2 && r2.ok)) {
    mx_log('tg', 'владельцу в Telegram не доставлено: ' + String((r && r.error) || (r2 && r2.error) || '?').slice(0, 120));
    if (mx_tgState(r2) === 'uncertain') mx_outboxUncertain(key, 'mx_tg', 'owner', p2, r2.error); else mx_outbox(key, 'mx_tg', 'owner', p2);
  }
  return !!(r2 && r2.ok);
}
var MX_STAFF_TTL = 600;
function mx_dmAllowed(uid) {
  uid = String(Number(uid) || 0); if (uid === '0') return false;
  var own = mx_ownerUid(); if (own && uid === String(own)) return true;
  var allow = mx_set('dm_allow'); if (Array.isArray(allow) && allow.map(String).indexOf(uid) >= 0) return true;
  var S = mx_staff(false); if (S && S[uid]) return true;
  if (S && !MX_MEM.staffFresh) { S = mx_staff(true); if (S && S[uid]) return true; }
  return false;
}
function mx_staff(refresh) {
  var ca = null; try { ca = CacheService.getScriptCache(); } catch (x) { ca = null; }
  if (!refresh && ca) { try { var c = JSON.parse(ca.get('mx_staff') || 'null'); if (c && typeof c === 'object') return c; } catch (x) {} }
  var G = mx_groups(), S = {}, got = 0;
  Object.keys(G).forEach(function (cid) {
    if (!mx_groupOn(G[cid]) || G[cid].channel) return;
    try { var M = members_(cid); var ks = Object.keys(M); if (ks.length) { got++; ks.forEach(function (u) { if (!S[u] || S[u] === 1) S[u] = String(M[u] || '') || 1; }); } /* 10.12.2026 ревью: с именем — для проверки запрета по списку (mx_dmRules_) */ } catch (x) { mx_log('err', 'участники ' + cid + ': ' + mx_errText(x)); }
  });
  MX_MEM.staffFresh = true;
  if (!got) return null;
  if (ca) { try { ca.put('mx_staff', JSON.stringify(S), MX_STAFF_TTL); } catch (x) {} }
  return S;
}
function mx_pushOn() { return typeof cp_push === 'function' && typeof cp_enabled === 'function' && !!cp_enabled(); }
function mx_push(ev, now) {
  if (!mx_pushOn()) return false;
  try {
    ev.text = mx_maskPhones(ev.text).slice(0, 20000);
    if (ev.ctx) ev.ctx = ev.ctx.map(function (s) { return mx_maskPhones(s); });
    return !!cp_push(ev, !!now);
  } catch (x) { mx_log('err', 'push: ' + mx_errText(x)); return false; }
}
function mx_pushOut(ev, now) {
  if (!mx_pushOn()) return false;
  if (mx_push(ev, now)) return true;
  return mx_outbox('push:' + String(ev.id || ''), 'mx_push', String(ev.src || ''), { ev: ev, now: !!now });
}
function mx_deferAdd(ev) {
  try {
    if (mx_findRow('mx_defer', ev.id, 1)) return true;
    mx_appendObj('mx_defer', { id: ev.id, ts: Date.now(), cid: ev.chat, g: ev.g || '', who: ev.who, why: ev.why || '', text: ev.text.slice(0, 6000), ctx: JSON.stringify(ev.ctx || []).slice(0, 12000), t: new Date() });
    return true;
  } catch (x) { mx_log('err', 'отложенные (запись): ' + mx_errText(x)); return false; }
}
function mx_deferFlush() {
  if (mx_quiet() || !mx_pushOn()) return 0;
  var R = mx_rows('mx_defer'); if (!R.length) return 0;
  var sh = mx_sheet('mx_defer'), done = [];
  R.forEach(function (r) {
    var ctx = []; try { ctx = JSON.parse(r.ctx || '[]'); } catch (x) {}
    if (mx_pushOut({ src: 'group', who: String(r.who || ''), chat: String(r.cid), id: String(r.id), text: '[тихие часы — событие ' + mx_tsText(r.ts) + ']\n' + String(r.text || ''), ctx: ctx }, false)) done.push(r._row);
  });
  for (var i = done.length - 1; i >= 0; i--) sh.deleteRow(done[i]);
  if (done.length) mx_log('push', 'отложенных событий передано Claude: ' + done.length);
  return done.length;
}
