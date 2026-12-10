var OBH_PROP = 'OBHOD_MARKS', OBH_FILE = 'obhod.json', OBH_MAX_MIN = 60, OBH_KEEP_MS = 3 * 864e5, OBH_MAX_N = 60;
var OBH_RX_START = /^\s*(обход\s+(начал[аи]?|начат|начинаю|начинаем|пош[её]л|пошла|пошли|старт)|(начал[аи]?|начинаю|начинаем|пош[её]л|пошла|пошли)\s+(на\s+)?обход)(?![а-яё])/i;
var OBH_RX_END = /^\s*(обход\s+(закончил[аи]?|окончил[аи]?|окончен|закончен|завершил[аи]?|заверш[её]н|конец)|(закончил[аи]?|окончил[аи]?|завершил[аи]?)\s+обход)(?![а-яё])/i;
var OBH_RX_ASK = /^\s*обход\s*[?!.]?\s*$/i;
function obh_cid_() { return String(P_().getProperty('OBHOD_CID') || ''); }
function obh_iso_(ms) { return Utilities.formatDate(new Date(ms), 'Europe/Moscow', "yyyy-MM-dd'T'HH:mm:ss"); }
function obh_hm_(ms) { return Utilities.formatDate(new Date(ms), 'Europe/Moscow', 'HH:mm'); }
function obh_who_(user) { return mx_name(user).replace(/\s*\(@[^)]*\)$/, '').slice(0, 40); }
function obh_load_() {
  var a; try { a = JSON.parse(P_().getProperty(OBH_PROP) || '[]'); } catch (x) { a = []; }
  var edge = Date.now() - OBH_KEEP_MS;
  return (Array.isArray(a) ? a : []).filter(function (m) { return m && m.ms > edge; });
}
function obh_open_(marks, nowMs) {
  var cur = null;
  marks.forEach(function (m) {
    if (cur && m.ms > cur.ms + OBH_MAX_MIN * 6e4) cur = null;
    if (m.a === 'start') { if (!cur) cur = m; } else cur = null;
  });
  return cur && nowMs < cur.ms + OBH_MAX_MIN * 6e4 ? cur : null;
}
function obh_mark_(a, ms, who, src) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(10000)) return { res: 'lock' };
  try {
    var M = obh_load_(), op = obh_open_(M, ms);
    if (a === 'start' && op) return { res: 'already', open: op };
    if (a === 'end' && !op) return { res: 'notopen' };
    var mk = { a: a, ms: ms, t: obh_iso_(ms), who: who, src: src };
    M.push(mk); M = M.slice(-OBH_MAX_N);
    P_().setProperty(OBH_PROP, JSON.stringify(M));
    var ok = typeof bf_write === 'function' && bf_write(OBH_FILE, JSON.stringify({ v: 1, t: obh_iso_(Date.now()),
      marks: M.map(function (m) { return { a: m.a, t: m.t, who: m.who, src: m.src }; }) }));
    if (!ok) mx_log('obhod', 'obhod.json не записан в «От ботов» — робот возьмёт график обходов');
    mx_log('obhod', (a === 'start' ? 'начал ' : 'закончил ') + mk.t + ' — ' + who + ' (' + src + ')');
    return { res: 'ok', open: a === 'start' ? mk : null, mark: mk, prev: op };
  } finally { lock.releaseLock(); }
}
function obh_kb_(a) { return { attachments: [{ type: 'inline_keyboard', payload: { buttons: [[{ type: 'callback', text: a === 'start' ? '🚶 Обход начал' : '✅ Обход закончил', payload: 'ob:' + a }]] } }] }; }
function obh_say_(r, a, who) {
  if (r.res === 'lock') return { t: 'Не получилось записать отметку — повторите через минуту.', kb: a };
  if (r.res === 'already') return { t: 'Обход уже идёт с ' + obh_hm_(r.open.ms) + ' (' + h_(r.open.who) + '). Закончите — нажмите кнопку или напишите «обход закончил».', kb: 'end' };
  if (r.res === 'notopen') return { t: 'Сейчас обход не отмечен — отметка «закончил» не нужна. Камеры на охране.', kb: 'start' };
  if (a === 'start') return { t: '🚶 Обход начат в ' + obh_hm_(r.mark.ms) + ' — ' + h_(who) + '. Камеры по маршруту (периметр, ворота, проходная) не тревожат до отметки «обход закончил», но не дольше ' + OBH_MAX_MIN + ' мин.', kb: 'end' };
  var min = r.prev ? Math.round((r.mark.ms - r.prev.ms) / 6e4) : 0;
  return { t: '✅ Обход закончен в ' + obh_hm_(r.mark.ms) + (min ? ' (' + min + ' мин)' : '') + ' — ' + h_(who) + '. Камеры снова на охране.', kb: 'start' };
}
function obh_onGroup_(m) {
  var cid = String(((m || {}).recipient || {}).chat_id || ''), oc = obh_cid_();
  if (!oc || cid !== oc) return false;
  var text = mx_text(m); if (!text || text.length > 80) return false;
  var a = OBH_RX_START.test(text) ? 'start' : OBH_RX_END.test(text) ? 'end' : OBH_RX_ASK.test(text) ? 'ask' : '';
  if (!a) return false;
  var mid = String(((m || {}).body || {}).mid || ''), rep = mid ? { type: 'reply', mid: mid } : null, ex;
  if (a === 'ask') {
    var op = obh_open_(obh_load_(), Date.now());
    ex = obh_kb_(op ? 'end' : 'start'); if (rep) ex.link = rep;
    mx_sendChat(cid, op ? 'Идёт обход с ' + obh_hm_(op.ms) + ' (' + h_(op.who) + ').' : 'Сейчас обход не отмечен. Начинаете — нажмите кнопку.', ex);
    return true;
  }
  var who = obh_who_((m || {}).sender), r = obh_mark_(a, Number(m.timestamp || Date.now()), who, 'max');
  if (r.res !== 'lock') return true;
  var s = obh_say_(r, a, who); ex = obh_kb_(s.kb); if (rep) ex.link = rep;
  mx_sendChat(cid, s.t, ex);
  return true;
}
function obh_cb_(u) {
  var cb = u.callback || {}, cbid = String(cb.callback_id || ''), a = String(cb.payload || '').slice(3);
  var cid = String((((u.message || {}).recipient) || {}).chat_id || '');
  if (!obh_cid_() || cid !== obh_cid_() || (a !== 'start' && a !== 'end')) return mx_answerCb(cbid, 'Кнопка не для этой группы.');
  var who = obh_who_(cb.user), r = obh_mark_(a, Number(cb.timestamp || u.timestamp || Date.now()), who, 'btn'), s = obh_say_(r, a, who);
  if (r.res !== 'ok') return mx_answerCb(cbid, s.t.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'));
  mx_answerCb(cbid, a === 'start' ? 'Обход начат' : 'Обход закончен');
}
