var SEC_PARTS = { ko: 'Коммерческий отдел: люди, функционал, зоны', org: 'Оргструктура компании', kos: 'Коммерческий отдел: функционал и блок-схема', sim: 'СИМ-карты МТС', strat: 'Стратегия цен 2027 — только администраторам' };
// 05.12.2026, Т. В. (опрос): «звонки МТС (номера, ФИО), цены и комиссии Ozon, суммы ущерба и тексты писем офисов — закрыть ключом владельца».
//   Робот (live.py SEC_SPLIT) кладёт закрытые поля в st/<имя>_k.bin (ключ владельца), звонки — st/calls.bin целиком (с именами из справочника номеров).
//   Эти части страница спрашивает ТИХО (ask 0): без доступа — просто нет полей; запрос владельцу — только по кнопке человека (ask 1).
SEC_PARTS.ov_oz = 'Цены и комиссии Ozon'; SEC_PARTS.ov_ozd = 'Финансы Ozon по дням'; SEC_PARTS.ov_recl = 'Суммы ущерба по рекламациям';
SEC_PARTS.ov_sales = 'Тексты писем офисов продаж'; SEC_PARTS.calls = 'Звонки МТС';
var SEC_ST = { ov_oz: 'oz_k.bin', ov_ozd: 'ozd_k.bin', ov_recl: 'recl_k.bin', ov_sales: 'sales_k.bin', calls: 'calls.bin' };
var SEC_QUIET = { ov_oz: 1, ov_ozd: 1, ov_recl: 1, ov_sales: 1, calls: 1 };
var SEC_RATE = 30;
var SEC_FILE = { ko: 'REDACTED_HEX_11', org: 'REDACTED_HEX_12', kos: 'REDACTED_HEX_13', sim: 'REDACTED_HEX_14', strat: 'REDACTED_HEX_15' };
function secBin_(part) {
  var c = CacheService.getScriptCache(), k = 'secb_' + part, s = c.get(k); if (s) { try { return JSON.parse(s); } catch (e) {} }
  var url = SEC_ST[part] ? SITE + 'st/' + SEC_ST[part] : SITE + 'k/' + SEC_FILE[part] + '.bin';   // 05.12.2026: части робота — st/
  var r = fm_fetch_(url + '?nc=' + Date.now(), { muteHttpExceptions: true, followRedirects: true });
  if (r.getResponseCode() !== 200) return null;
  var txt = b2Open_(r.getContentText(), b2OwnerKey_(), Date.now() + 25000); cachePut_(c, k, txt, SEC_ST[part] ? 120 : 300); return JSON.parse(txt);
}
function secPortal_(q) {
  var u = tokUser_(q.tok);
  if (String(q.part || '') === 'tvt') return tvtGate_(u);   // 29.11.2026: «Поручения и вопросы» — без списка sec_acl: каждый видит только своё
  if (String(q.part || '') === 'strat' && u.role !== 'admin' && u.id !== GL_OWNER_ID) return { ok: true, sec: true, access: false, part: 'strat', why: 'Документ видят только администраторы портала.' };
  var quiet = SEC_QUIET[String(q.part || '')] && Number(q.ask) !== 1;   // 05.12.2026: тихие части — без запроса владельцу
  if (quiet && u.id !== GL_OWNER_ID) { var qe = glAcl_('sec_acl').filter(function (x) { return x.id === u.id; })[0]; if (!(qe && u.tokh && qe.tokh === u.tokh)) return { ok: true, sec: true, access: false, quiet: true }; }
  if (quiet && u.id === GL_OWNER_ID && (!u.tokh || props().getProperty('gl_pin') !== u.tokh)) return { ok: true, sec: true, access: false, quiet: true, pin: 'need' };
  if (u.id !== GL_OWNER_ID) { var ga = secAclGate_(u); if (ga) return ga; }
  var c = CacheService.getScriptCache(), rk = 'secr_' + u.id, n = Number(c.get(rk) || 0);
  if (n >= SEC_RATE) throw new Error('Слишком часто — подождите минуту.');
  c.put(rk, String(n + 1), 60);
  if (u.id === GL_OWNER_ID && (!u.tokh || props().getProperty('gl_pin') !== u.tokh)) return glAsk_(u);
  var part = String(q.part || '');
  if (!SEC_PARTS.hasOwnProperty(part)) return { ok: true, sec: true, parts: SEC_PARTS };
  var G = null, err = '';
  try { G = secBin_(part); } catch (e) { err = String(e && e.message || e).slice(0, 120); }
  if (!G) return { ok: true, sec: true, none: true, part: part, why: err ? 'Файл раздела не открылся: ' + err : 'Раздел ещё не выложен на хостинг.' };
  if (part === 'org' && G && G.dl && u.role !== 'admin' && u.id !== GL_OWNER_ID) delete G.dl;   // 10.12.2026 ревью P4-14: ключи «Выгрузить актуальную структуру» — только владельцу и администраторам (как «Стратегия»)
  log_(u.login, 'закрытый раздел: ' + part);
  return { ok: true, sec: true, part: part, data: G };
}
function secAclGate_(u) {
  var e = glAcl_('sec_acl').filter(function (x) { return x.id === u.id; })[0];
  if (e && u.tokh && e.tokh === u.tokh) return null;
  var c = CacheService.getScriptCache(), tk = 'secqu_' + u.id;
  if (c.get(tk)) return { ok: true, sec: true, access: false, req: 'again' };
  var chats = uaOwnerChats_();
  if (!chats.length) return { ok: true, sec: true, access: false, req: 'fail', why: 'Владелец сейчас недоступен в Telegram-боте — попробуйте позже.' };
  var rid = Utilities.getUuid().replace(/-/g, '').slice(0, 16);
  c.put('glq_' + rid, JSON.stringify({ k: 's', id: u.id, tokh: u.tokh, name: cleanName_(u.name, 60), login: cleanName_(u.login, 30) }), 21600);
  var t = '🔐 <b>' + h_(u.name) + '</b> (личный вход «' + h_(u.login) + '») просит доступ к закрытым разделам портала: «Структура», «СИМ-карты», звонки МТС, цены и комиссии Ozon, суммы ущерба по рекламациям, тексты писем офисов.' +
    (e ? '\n<i>Доступ у него был, но вход сменился (новый пароль или новая запись) — спрашиваю заново.</i>' : '') + '\nУбрать доступ потом — /transport_dostup.';
  var sent = glAskOwner_(chats, t, rid);
  if (sent) c.put(tk, rid, 21600);
  log_(u.login, 'структура: запрос доступа владельцу' + (sent ? '' : ' не отправлен'));
  return sent ? { ok: true, sec: true, access: false, req: 'sent' } : { ok: true, sec: true, access: false, req: 'fail', why: 'Не удалось отправить запрос владельцу — попробуйте через минуту.' };
}
function secAccOk_(chat, R, c) {
  var u = users_().map[R.id];
  if (!u || u.st !== 'active' || !u.tokh || u.tokh !== R.tokh) return tgMsg_(chat, 'Вход этого человека уже сменился или отключён — пусть откроет раздел «Структура» и попросит ещё раз.');
  var a = glAcl_('sec_acl').filter(function (y) { return y.id !== R.id; });
  a.push({ id: R.id, tokh: R.tokh, name: cleanName_(u.name, 40), login: cleanName_(u.login, 24), t: Date.now(), by: 'владелец' });
  if (!glAclSave_('sec_acl', a)) return tgMsg_(chat, 'Список доступа переполнен — уберите кого-то: /transport_dostup');
  c.remove('secqu_' + R.id); log_('владелец', 'структура: открыл доступ на портале ' + u.login);
  return tgMsg_(chat, '✅ Доступ к закрытым разделам («Структура», «СИМ-карты», звонки МТС, цены Ozon, суммы ущерба, письма офисов) открыт: <b>' + h_(u.name) + '</b> (вход «' + h_(u.login) + '»). Он увидит их, нажав «Проверить» на странице.\nУбрать — /transport_dostup');
}

// REDACTED_B64_2 Портал: «Поручения и вопросы» (29.11.2026, решение Т. В., опрос ~19:20 МСК)
// «Вынести в Поручения всё, что лежит у Claude в файлах: поручения Т. В., решения из опросов, вопросы сотрудникам и кто не ответил,
//   запланированные отправки и планы. Видно руководителям: каждому — его строки, администраторам — всё».
// Список собирает Claude (fabrika/tools/tv_tasks.py) в каждом окне и кладёт запечатанным ключом владельца на Диск 1c@
//   («Фабрика — Claude (основная копия)»/tvt.bin, op dput «Выкладки»). Страница присылает личный вход (op 'sec', part 'tvt'):
//   администратор (роль admin, владелец после «Да, это я», А. В. Сотрудник13 и А. В. Сотрудник20 по ФИО/MAX ID) — все строки;
//   любой другой подтверждённый личный вход — только строки scope 'lead', где он ответственный или руководитель ответственного
//   (P — люди из штатной структуры: фамилия, имя, отчество, MAX ID; сопоставление как в калькуляторе: логин max<ID> или ФИО учётной записи).
//   Чужих строк и таблицы людей не руководителю не отдаём. Кэш — 5 минут кусками (CacheService, кусок < 100 КБ).
var TVT_FILE = 'REDACTED_ID_10';   // свойство TVT_FILE — замена без выкладки
var TVT_ADM = [{ f: 'мирова', i: 'анжелика', o: 'викторовна', mx: [] }, { f: 'сотрудник7', i: 'александр', o: 'викторович', mx: ['900000069'] }];
function tvtLoad_() {
  var c = CacheService.getScriptCache(), m = Number(c.get('tvt_m') || 0);
  if (m > 0 && m < 40) {
    var ks = []; for (var i = 0; i < m; i++) ks.push('tvt_' + i);
    var g = c.getAll(ks), s = '';
    for (var j = 0; j < m; j++) { if (g['tvt_' + j] == null) { s = ''; break; } s += g['tvt_' + j]; }
    if (s) { try { return JSON.parse(s); } catch (e) { } }
  }
  var id = String(props().getProperty('TVT_FILE') || TVT_FILE);
  var raw = b2Open_(DriveApp.getFileById(id).getBlob().getDataAsString('UTF-8'), b2OwnerKey_(), Date.now() + 20000);
  var D = JSON.parse(raw), parts = {}, k = 0;
  for (var p = 0; p < raw.length; p += 40000) parts['tvt_' + (k++)] = raw.slice(p, p + 40000);
  try { c.putAll(parts, 300); c.put('tvt_m', String(k), 300); } catch (e2) { }
  return D;
}
function tvtWho_(u) {
  var lg = String(u.login || '').toLowerCase(), ws = String(u.name || '').toLowerCase().replace(/ё/g, 'е').split(/[^a-zа-я0-9]+/).filter(Boolean);
  var has = function (x) { return !!x && ws.indexOf(x) >= 0; };
  return function (x) {
    if ((x.mx || []).some(function (id) { return id && lg === 'max' + id; })) return true;
    return !!x.f && has(x.f) && (has(x.i) || (has(String(x.i || '').charAt(0)) && has(String(x.o || '').charAt(0))));
  };
}
function tvtGate_(u) {
  var c = CacheService.getScriptCache(), rk = 'secr_' + u.id, n = Number(c.get(rk) || 0);
  if (n >= SEC_RATE) throw new Error('Слишком часто — подождите минуту.');
  c.put(rk, String(n + 1), 60);
  if (u.id === GL_OWNER_ID && (!u.tokh || props().getProperty('gl_pin') !== u.tokh)) return glAsk_(u);
  var D = null, err = '';
  try { D = tvtLoad_(); } catch (e) { err = String(e && e.message || e).slice(0, 120); }
  if (!D || !D.rows) return { ok: true, sec: true, none: true, part: 'tvt', why: err ? 'Список не открылся: ' + err : 'Список ещё не выложен.' };
  var is = tvtWho_(u), adm = u.role === 'admin' || u.id === GL_OWNER_ID || TVT_ADM.some(is);
  if (adm) { log_(u.login, 'поручения: все строки'); return { ok: true, sec: true, part: 'tvt', scope: 'all', data: { v: D.v, t: D.t, st: D.st, kind: D.kind, note: D.note, rows: D.rows } }; }
  var mine = []; (D.P || []).forEach(function (x, i) { if (is(x)) mine.push(i); });
  var rows = !mine.length ? [] : D.rows.filter(function (r) { return r.scope === 'lead' && (r.p || []).some(function (i) { return mine.indexOf(i) >= 0; }); })
    .map(function (r) { var o = {}; Object.keys(r).forEach(function (k) { if (k !== 'p' && k !== 'src') o[k] = r[k]; }); return o; });
  log_(u.login, 'поручения: свои строки ' + rows.length);
  return { ok: true, sec: true, part: 'tvt', scope: 'own', known: mine.length > 0, data: { v: D.v, t: D.t, st: D.st, kind: D.kind, rows: rows } };
}
