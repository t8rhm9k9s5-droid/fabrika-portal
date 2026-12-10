var MX_TTL = 120 * 60 * 1000, MX_MAX = 40;
// 10.12.2026 ревью NEW-3: анонимный «mxreq» без проверки MAX живёт MX_TTL_NEW (код шлют в бот за минуту-две), при переполнении списка
//   вытесняется самый старый непроверенный анонимный запрос — 20–40 подставных запросов больше не закрывают вход всем на 2 часа.
var MX_TTL_NEW = 15 * 60 * 1000;
function mxLive_(r, now) { var age = now - (Number(r.t) || 0); return age < (r.st === 'new' && r.kind !== 'bind' ? MX_TTL_NEW : MX_TTL); }
function mxRoom_(S) {
  if (S.L.length < MX_MAX) return true;
  var old = S.L.filter(function (r) { return r.st === 'new' && r.kind !== 'bind'; }).sort(function (a, b) { return (Number(a.t) || 0) - (Number(b.t) || 0); })[0];
  if (!old) return false;
  S.L = S.L.filter(function (r) { return r !== old; }); return true;
}
function mxSheet_() { var ss = db_(), sh = ss.getSheetByName('mx'); if (!sh) { sh = ss.insertSheet('mx'); sh.getRange(1, 1).setValue('запросы входа по MAX ID (служебное, не править)'); } return sh; }
function mxLoad_() {
  var sh = mxSheet_(), L = [], now = Date.now();
  try { L = JSON.parse(String(sh.getRange(2, 1).getValue() || '[]')); } catch (e) { L = []; }
  if (!Array.isArray(L)) L = [];
  return { sh: sh, L: L.filter(function (r) { return r && typeof r === 'object' && mxLive_(r, now); }) };
}
function mxSave_(S) { S.sh.getRange(2, 1).setValue(JSON.stringify(S.L)); }
function mxFind_(S, code) { for (var i = 0; i < S.L.length; i++) if (S.L[i].code === code) return S.L[i]; return null; }
function mxPost_(op, q) {
  if (op === 'mxreq') return q.bind ? mxBindReq_(q) : mxReq_(q);
  if (op === 'mxget') return mxGet_(q);
  if (op === 'mxreg') return mxReg_(q);
  if (op === 'mxkey') return mxKey_(q);
  var adm = tokUser_(q.tok, true);
  if (op === 'mxlist') return { ok: true, reqs: mxLoad_().L.filter(function (r) { return r.st === 'checked'; }).map(function (r) { return { code: r.code, name: r.name, uid: r.uid, t: r.t, pub: r.pub }; }) };
  if (op === 'mxgive') return mxGive_(adm, q);
  if (op === 'mxdeny') return withLock_(function () {
    var S = mxLoad_(), code = String(q.code || ''), r = mxFind_(S, code);
    if (r) { S.L = S.L.filter(function (x) { return x !== r; }); mxSave_(S); log_(adm.login, 'MAX ID: отклонил запрос входа ' + (r.name || '') + ' (MAX ID ' + (r.uid || '?') + ')'); }
    return { ok: true };
  });
  throw new Error('нет такой операции');
}
function mxReq_(q) {
  var ridh = String(q.ridh || ''), pub = String(q.pub || '');
  if (!/^[0-9a-f]{64}$/.test(ridh) || !B64_RE.test(pub) || pub.length < 80 || pub.length > 100) throw new Error('неверные данные');
  // 10.12.2026 ревью NEW-3 (tg2): общий лимит 30 за 10 мин закрывал вход всем — теперь лимит на устройство (ridh) 5 за 10 мин, общий 150 за 10 мин
  //   только как защита квоты; переполнение списка снимает mxRoom_ (вытесняет самый старый непроверенный).
  var c = CacheService.getScriptCache(), n = Number(c.get('mxrq') || 0), kd = 'mxrqd_' + ridh.slice(0, 24), nd = Number(c.get(kd) || 0);
  if (nd >= 5 || n >= 150) throw new Error('слишком много запросов — попробуйте через 10 минут');
  c.put('mxrq', String(n + 1), 600); c.put(kd, String(nd + 1), 600);
  return withLock_(function () {
    var S = mxLoad_(), code = '';
    if (!mxRoom_(S)) throw new Error('слишком много неподтверждённых запросов — попробуйте позже');
    for (var i = 0; i < 60 && !code; i++) { var b = rnd_(4), x = String((((b[0] & 255) * 16777216 + (b[1] & 255) * 65536 + (b[2] & 255) * 256 + (b[3] & 255)) % 900000) + 100000); if (!mxFind_(S, x)) code = x; }
    if (!code) throw new Error('не получилось выдать код — попробуйте ещё раз');
    S.L.push({ code: code, ridh: ridh, pub: pub, t: Date.now(), st: 'new', ua: String(q.ua || '').replace(/[<>\u0000-\u001f]/g, '').slice(0, 300) }); mxSave_(S);
    return { ok: true, code: code, ttl: Math.floor(MX_TTL_NEW / 1000) };
  });
}
function mxBindReq_(q) {
  var u = tokUser_(q.tok), ridh = String(q.ridh || '');
  if (!/^[0-9a-f]{64}$/.test(ridh)) throw new Error('неверные данные');
  var c = CacheService.getScriptCache(), n = Number(c.get('mxrqb') || 0);   // 10.12.2026 ревью NEW-3: отдельный счётчик для привязки по личному входу
  if (n >= 30) throw new Error('слишком много запросов — попробуйте через 10 минут');
  c.put('mxrqb', String(n + 1), 600);
  return withLock_(function () {
    var S = mxLoad_(), code = '';
    S.L = S.L.filter(function (r) { return !(r.kind === 'bind' && r.uidp === u.id); });
    if (!mxRoom_(S)) throw new Error('слишком много неподтверждённых запросов — попробуйте позже');
    for (var i = 0; i < 60 && !code; i++) { var b = rnd_(4), x = String((((b[0] & 255) * 16777216 + (b[1] & 255) * 65536 + (b[2] & 255) * 256 + (b[3] & 255)) % 900000) + 100000); if (!mxFind_(S, x)) code = x; }
    if (!code) throw new Error('не получилось выдать код — попробуйте ещё раз');
    S.L.push({ code: code, ridh: ridh, kind: 'bind', uidp: u.id, t: Date.now(), st: 'new', ua: String(q.ua || '').replace(/[<>\u0000-\u001f]/g, '').slice(0, 300) }); mxSave_(S);
    return { ok: true, code: code, kind: 'bind', ttl: Math.floor(MX_TTL / 1000), mx: u.mx ? { uid: String(u.mx), name: u.mxn || '' } : null };
  });
}
function mxBound_(uid) {
  var M = users_().map, best = null;
  for (var k in M) { var u = M[k]; if (u && String(u.mx || '') === String(uid) && (u.st === 'active' || u.st === 'pending') && (!best || (u.mxt || 0) > (best.mxt || 0))) best = u; }
  return best;
}
function mxBindDo_(S, r, uid, name) {
  var u = users_().map[r.uidp];
  if (!u || u.st !== 'active') { S.L = S.L.filter(function (x) { return x !== r; }); mxSave_(S); return { ok: true, st: 'nocode' }; }
  var M = users_().map, moved = [];
  for (var k in M) { var o = M[k]; if (o && o !== u && String(o.mx || '') === uid) { delete o.mx; delete o.mxn; delete o.mxt; saveUser_(o); moved.push(o.login); } }
  u.mx = uid; u.mxn = name || ''; u.mxt = Date.now(); saveUser_(u);
  r.st = 'bound'; r.uid = uid; r.name = name || ('MAX ID ' + uid); r.tc = Date.now(); mxSave_(S);
  log_('бот MAX', 'MAX ID ' + uid + ' (' + (name || 'без имени') + ') привязан к входу ' + u.login + (moved.length ? '; отвязан от ' + moved.join(', ') : ''));
  return { ok: true, st: 'bound', login: u.login };
}
function mxGet_(q) {
  var code = String(q.code || ''), rid = String(q.rid || '');
  if (!/^\d{6}$/.test(code) || !/^[0-9a-f]{32,64}$/.test(rid)) throw new Error('неверные данные');
  var r = mxFind_(mxLoad_(), code);
  if (!r || r.ridh !== hex_(sha256_(utf8_(rid)))) return { ok: true, st: 'none' };
  if (r.kind === 'bind') return { ok: true, st: r.st === 'bound' ? 'bound' : 'new', name: r.st === 'bound' ? r.name : '', uid: r.st === 'bound' ? r.uid : '' };
  if (r.st === 'given') return { ok: true, st: 'given', box: r.box };
  if (r.st === 'ok') {
    var M = mxM_(); if (!M) return { ok: true, st: 'checked', name: r.name };
    var h = Utilities.computeHmacSha256Signature(utf8_('fabrika-mx-m'), utf8_(rid)), x = [];
    for (var i = 0; i < 32; i++) x.push(((M[i] ^ h[i]) & 255));
    var login = r.login || ('max' + r.uid), id = mxId_(login), u = users_().map[id];
    return { ok: true, st: 'ok', m: x.map(function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join(''), login: login, name: (u && u.name) || r.name, id: id };
  }
  return { ok: true, st: r.st === 'checked' ? 'checked' : 'new', name: r.st === 'checked' ? r.name : '' };
}
function mxBot_(q) {
  var sg = g4_sigCheck_(q, ['mx', 'relay']);
  if (!sg.ok) return { ok: false, error: sg.error || 'нет доступа' };
  var d = sg.how === 'sig' ? sg.d : q, code = String(d.code || ''), uid = String(d.uid || ''), name = cleanName_(d.name, 80);
  if (!/^\d{6}$/.test(code) || !/^\d{1,17}$/.test(uid)) return { ok: true, st: 'nocode' };
  var cu = CacheService.getScriptCache(), ck = 'mxbt_' + uid, cn = Number(cu.get(ck) || 0);   // 10.12.2026 ревью NEW-4: подбор кодов с одного MAX ID — не больше 10 за 10 мин
  if (cn >= 10) return { ok: true, st: 'nocode' };
  cu.put(ck, String(cn + 1), 600);
  return withLock_(function () {
    var S = mxLoad_(), r = mxFind_(S, code);
    if (!r || r.st === 'given') return { ok: true, st: 'nocode' };
    if (r.kind !== 'bind' && r.st !== 'new') return String(r.uid) === uid ? { ok: true, st: 'sent', notified: true } : { ok: true, st: 'nocode' };   // 10.12.2026 ревью NEW-4: проверенный запрос не перезаписывается
    if (r.kind === 'bind') return r.st === 'bound' ? { ok: true, st: r.uid === uid ? 'bound' : 'nocode' } : mxBindDo_(S, r, uid, name);
    var bu = mxBound_(uid);
    if (bu && String(bu.id) !== String(GL_OWNER_ID)) r.login = bu.login; else delete r.login;
    r.st = 'checked'; r.uid = uid; r.name = name || ('MAX ID ' + uid); r.tc = Date.now(); mxSave_(S);
    log_('бот MAX', 'MAX ID: ' + r.name + ' (MAX ID ' + uid + ') просит вход на портал');
    var nt = false; try { nt = mxNotify_(r); } catch (e) { console.log('mxNotify: ' + e); }
    return { ok: true, st: 'sent', notified: nt };
  });
}
function mxM_() { var h = String(props().getProperty('MX_M') || ''); if (!/^[0-9a-f]{64}$/.test(h)) return null; var o = []; for (var i = 0; i < 64; i += 2) o.push(parseInt(h.substr(i, 2), 16)); return o; }
function mxId_(login) { return hex_(sha256_(utf8_('fabrika-login:' + String(login).trim().toLowerCase().replace(/ё/g, 'е').replace(/\s+/g, '')))).slice(0, 24); }
function mxKey_(q) {
  var sg = g4_sigCheck_(q, ['cm']); if (!sg.ok || sg.how !== 'sig') return { ok: false, error: 'нет доступа' };
  var m = String((sg.d || {}).m || ''); if (!/^[0-9a-f]{64}$/.test(m)) return { ok: false, error: 'неверный ключ' };
  props().setProperty('MX_M', m); log_('Claude', 'вход по MAX ID одной кнопкой: ключ для выдачи входа обновлён'); return { ok: true };
}
function mxDev_(ua) {
  ua = String(ua || ''); if (!ua) return 'устройство не определено';
  var os = /iPhone/.test(ua) ? 'iPhone' : /iPad/.test(ua) ? 'iPad' : /Android/.test(ua) ? 'Android' : /Windows/.test(ua) ? 'Windows' : /Mac OS X|Macintosh/.test(ua) ? 'Mac' : /Linux/.test(ua) ? 'Linux' : 'другое';
  var br = /YaBrowser/.test(ua) ? 'Яндекс Браузер' : /Edg\//.test(ua) ? 'Edge' : /MAX\//.test(ua) ? 'браузер MAX' : /Telegram/.test(ua) ? 'браузер Telegram' : /CriOS|Chrome\//.test(ua) ? 'Chrome' : /FxiOS|Firefox/.test(ua) ? 'Firefox' : /Safari/.test(ua) ? 'Safari' : '';
  return os + (br ? ', ' + br : '');
}
function mxEsc_(s) { return String(s == null ? '' : s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }
function mxNotify_(r) {
  if (!mxM_()) return false;
  var t = Utilities.formatDate(new Date(Number(r.t) || Date.now()), 'Europe/Moscow', 'HH:mm');
  var res = tg_('sendMessage', { chat_id: ITM_TO, _now: true, parse_mode: 'HTML', disable_web_page_preview: true,
    text: '🔑 <b>' + mxEsc_(r.name) + '</b> просит вход на портал\nMAX ID ' + mxEsc_(r.uid) + ' · ' + mxEsc_(mxDev_(r.ua)) + ' · запрос в ' + t + '\nБот проверил — это наш сотрудник.' + (r.login ? '\nMAX привязан к входу <b>' + mxEsc_(r.login) + '</b> — откроется он.' : ''),
    reply_markup: { inline_keyboard: [[{ text: '✅ Пустить', callback_data: 'mxok:' + r.code }, { text: '✖️ Отказать', callback_data: 'mxno:' + r.code }]] } });
  return !!(res && res.ok !== false);
}
function mxCb_(from, cb) {
  var m = /^mx(ok|no):(\d{6})$/.exec(String(cb.data || '')), chat = cb.message && cb.message.chat && cb.message.chat.id, mid = cb.message && cb.message.message_id;
  var ans = function (t) { try { tg_('answerCallbackQuery', { callback_query_id: cb.id, text: t }); } catch (e) { } };
  if (!m) return ans('?');
  if (String(from.id) !== String(ITM_TO)) return ans('Пускает только Т. В. Сотрудник20');
  if (!mxM_()) return ans('Одной кнопкой пока нельзя — подтвердите с плашки на портале');
  var yes = m[1] === 'ok', code = m[2], who = 'Т. В. (Telegram)';
  var res = withLock_(function () {
    var S = mxLoad_(), r = mxFind_(S, code);
    if (!r) return { t: 'Запрос уже истёк или обработан' };
    if (r.st === 'ok' || r.st === 'given') return { t: 'Уже пущен' };
    if (r.st !== 'checked') return { t: 'Сотрудник ещё не отправил код боту' };
    if (!yes) { S.L = S.L.filter(function (x) { return x !== r; }); mxSave_(S); log_(who, 'MAX ID: отказал во входе ' + (r.name || '') + ' (MAX ID ' + r.uid + ')'); return { t: 'Отказано', r: r, no: true }; }
    var u = users_().map[mxId_(r.login || ('max' + r.uid))];
    if (u && u.st !== 'active' && u.st !== 'pending') return { t: 'Вход этого сотрудника отключён в «Управлении»' };
    r.st = 'ok'; r.by = who; r.tk = Date.now(); mxSave_(S);
    log_(who, 'MAX ID: пустил ' + (r.name || '') + ' (MAX ID ' + r.uid + ')');
    return { t: 'Пущен', r: r };
  });
  ans(res.t);
  if (res.r && chat && mid) {
    try { tg_('editMessageText', { chat_id: chat, message_id: mid, parse_mode: 'HTML', text: (res.no ? '✖️ Отказано: <b>' : '✅ Пустили: <b>') + mxEsc_(res.r.name) + '</b> (MAX ID ' + mxEsc_(res.r.uid) + ', ' + mxEsc_(mxDev_(res.r.ua)) + ') · ' + Utilities.formatDate(new Date(), 'Europe/Moscow', 'HH:mm') + (res.no ? '' : '\nПортал откроется у сотрудника сам, если страница входа открыта.') }); } catch (e) { }
  }
}
function mxReg_(q) {
  var code = String(q.code || ''), rid = String(q.rid || '');
  if (!/^\d{6}$/.test(code) || !/^[0-9a-f]{32,64}$/.test(rid)) throw new Error('неверные данные');
  var c = creds_(q, ['salt', 'ver', 'slot', 'kr', 'seal', 'tokh']);
  return withLock_(function () {
    var S = mxLoad_(), r = mxFind_(S, code);
    if (!r || r.ridh !== hex_(sha256_(utf8_(rid))) || r.st !== 'ok') throw new Error('запрос не найден или не подтверждён — запросите вход ещё раз');
    var login = r.login || ('max' + r.uid);
    if (c.id !== mxId_(login) || String(c.id) === String(GL_OWNER_ID)) throw new Error('неверный логин');
    var U = users_(), u = U.map[c.id], isNew = !u;
    if (u && u.st !== 'active' && u.st !== 'pending') throw new Error('вход отключён администратором');
    if (!u) u = { id: c.id, login: login, name: r.name, role: 'user', g: [], t: Date.now(), by: r.by };
    u.st = 'active'; delete u.appr;
    ['salt', 'iter', 'ver', 'slot', 'kr', 'seal', 'tokh'].forEach(function (k) { u[k] = c[k]; });
    saveUser_(u); bumpRev_();
    S.L = S.L.filter(function (x) { return x !== r; }); mxSave_(S);
    log_(r.by || 'Т. В.', (isNew ? 'добавил ' : 'новый ключ для ') + login + ' (' + (r.name || '') + ') — вход по MAX ID одной кнопкой');
    return { ok: true, login: login };
  });
}
function mxGive_(adm, q) {
  var code = String(q.code || ''), box = String(q.box || ''), login = cleanName_(q.login, 40);
  if (!/^\d{6}$/.test(code) || !B64_RE.test(box) || box.length < 100 || box.length > 2000) throw new Error('неверные данные');
  return withLock_(function () {
    var S = mxLoad_(), r = mxFind_(S, code);
    if (!r || r.st !== 'checked') throw new Error('запрос не найден или устарел — попросите сотрудника запросить вход ещё раз');
    r.st = 'given'; r.box = box; r.by = adm.login; r.login = login; mxSave_(S);
    log_(adm.login, 'MAX ID: подтвердил вход ' + (r.name || '') + ' (MAX ID ' + r.uid + ', логин ' + login + ')');
    return { ok: true };
  });
}
