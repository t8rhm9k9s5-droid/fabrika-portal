var MX_OWNER_CMD = /^\s*в\s+(?:группу\s+)?([^:\n]{3,60}?)\s*:\s*(\S[\s\S]*)$/i;
var MX_CMDS = [['start', 'Меню'], ['sklad', 'Склад сейчас'], ['vypusk', 'Выпуск за вчера'], ['dannye', 'Отчёты: что пришло'],
               ['docs', 'Инструкции и документы'], ['app', 'Приложение для Android'], ['help', 'Что умеет бот']];
function mx_mirrorOn() { return String(mx_set('mirror') || '') !== '0' && /^https:\/\/script\.google\.com\//.test(String(P_().getProperty('TG_APP_URL') || '')); }
function mx_dialog(u, m) {
  var type = String(u.update_type || ''), user = type === 'message_callback' ? ((u.callback || {}).user || {}) : type === 'bot_started' ? (u.user || {}) : ((m || {}).sender || {});
  var uid = Number(user.user_id || 0); if (!uid) return;
  try { CacheService.getScriptCache().put('mxin_' + uid, '1', 21600); } catch (xin) { }   // 10.12.2026 ревью TG-9: человек сам написал боту — 6 ч ответы через tgcall разрешены
  var text = type === 'message_created' ? mx_text(m) : '', own = mx_ownerUid(), p = P_();
  var mm = text.match(/^\/owner(?:@\S+)?\s+([A-Za-z0-9]{6,12})\s*$/);
  if (mm) {
    if (p.getProperty('OWNER_CODE')) { ownerBind_(uid, mm[1]); return; }
    mx_sendUser(uid, 'Код не выдан или уже использован. Код владельца создаёт Т. В. Сотрудник20 в редакторе скрипта (ownerCode).'); return;
  }
  if (own && uid === own && type === 'message_created') {
    var gm = text.match(MX_OWNER_CMD);
    if (gm && mx_ownerPost(uid, gm[1], gm[2])) return;
    var pm = text.match(/^\s*итоги\s+опроса(?:\s+(\S+))?\s*$/i);
    if (pm) return mx_ownerPoll(uid, pm[1] || '');
  }
  var cm = type === 'message_created' && text.match(/^\s*калькулятор\s*:?\s*(\d{6})\s*$/i);
  if (cm) { mx_calcClaim(uid, user, cm[1]); return; }
  var pc = type === 'message_created' && text.match(/^\s*портал\s*:?\s*(\d{3})\s?(\d{3})\s*$/i);
  if (pc) { mx_portalClaim(uid, user, pc[1] + pc[2]); return; }
  if (type === 'message_created' && typeof tm_remCtlDmAnswer_ === 'function' && tm_remCtlDmAnswer_(uid, String(user.name || ((user.first_name || '') + ' ' + (user.last_name || ''))).trim(), text, m)) return;
  if (type === 'message_created' && typeof tm_ctlDmAnswer_ === 'function' && tm_ctlDmAnswer_(uid, String(user.name || ((user.first_name || '') + ' ' + (user.last_name || ''))).trim(), text, m)) return;
  var pb = type === 'message_created' && text.match(/^\s*(\d{3})[\s-]?(\d{3})\s*$/);   // 10.12.2026 ревью P3-11: «голые» 6 цифр — после ответов на контрольные вопросы (ответ «250 000» больше не теряется)
  if (pb && mx_portalClaim(uid, user, pb[1] + pb[2], true) !== false) return;   // 10.12.2026 ревью P3-11 (max2): живого запроса входа с таким кодом нет — это не код, разбираем дальше (зеркало, личка)
  if (/^\/owner\b/.test(text)) { mx_sendUser(uid, own && own === uid ? 'Вы — владелец бота: пересылаю обращения к вам из групп.' : 'Код владельца выдаёт Т. В. Сотрудник20 (функция ownerCode в редакторе). Напишите: /owner 123456'); return; }
  var mirror = mx_mirrorOn();
  if (/^(\/|\/menu|\/commands|\/команды|меню|команды)$/i.test(text)) { mx_cmdMenu(uid); return; }
  if (mirror) {
    var tg = mx_toTg(u, m, user);
    if (tg) {
      var r = mx_tgCall({ op: 'maxupd', u: tg });
      if (!(r && r.ok)) { mx_log('tg', 'mirror_retry'); throw new Error('mirror_retry'); }
    }
    if (type === 'bot_started' || /^\/start\b/.test(text)) mx_cmdMenu(uid);
    return;
  }
  if (type === 'message_callback') { mx_answerCb((u.callback || {}).callback_id, 'Кнопки обрабатывает Telegram-скрипт — он сейчас недоступен.'); return; }
  if (type === 'bot_started' || /^\/start\b/.test(text)) { mx_cmdMenu(uid); return; }
  mx_dialogSelf(uid, user, text, m);
}
function mx_dialogSelf(uid, user, text, m) {
  if (!text) return;
  var name = mx_name(user);
  if (!mx_dmAllowed(uid)) {
    mx_log('dm', 'личное от неизвестного uid ' + uid + ' — только справка (допуск не подтверждён)');
    return mx_dialogGuest(uid, user, text, m);
  }
  if (!mx_isBanned(name) && typeof au_reclReply === 'function') {
    var det = mx_detect(text, mx_hasMedia(m));
    if (det.kind === 'recl') {
      try {
        var reply = au_reclReply({ group: '', cid: '', mid: String(((m || {}).body || {}).mid || ''), name: name, text: text, words: det.words, hasMedia: mx_hasMedia(m), sign: mx_signNow() });
        if (reply && ok_(mx_sendUser(uid, reply)[0])) {
          if (typeof au_reclWatchAdd === 'function') au_reclWatchAdd({ group: 'личные', cid: 'u' + uid, mid: String(((m || {}).body || {}).mid || ''), client: '', defect: det.words.join(' ').slice(0, 80), manager: name, t: Date.now() });
          mx_log('auto', 'рекламация в личке: ответ отправлен, наблюдение записано');
          if (mx_pushOn()) mx_pushOut({ src: 'max', who: name + ' (id ' + uid + ')', chat: String(uid), id: 'max:dm:' + String(((m || {}).body || {}).mid || Date.now()), text: 'Рекламация в личке (бот ответил: акт РК 01, сроки, ГК):\n' + text.slice(0, 3000) + (mx_attNote(m) ? '\n' + mx_attNote(m) : '') + '\n(ответ: op dm uid=' + uid + ')' }, false);
          return;
        }
      } catch (x) { mx_log('err', 'рекламация (личка): ' + mx_errText(x)); }
    }
  }
  if (mx_claudeMode(uid) && !mx_pushOn()) {                                        // 04.12: push выключен — в очередь mx_claude_q, Claude читает op 'cq'
    var qok = mx_claudeQ(uid, name, text + (mx_attNote(m) ? '\n' + mx_attNote(m) : ''), String(((m || {}).body || {}).mid || ''));
    mx_sendUser(uid, qok ? 'Принял — отвечает Claude, ответ придёт сюда.' : 'Не получилось передать — напишите, пожалуйста, ещё раз чуть позже.');
    mx_log('dm', 'режим Claude (очередь): ' + name + ' → ' + (qok ? 'ok' : 'нет')); return;
  }
  if (mx_claudeMode(uid) && mx_pushOn()) {                                         // 04.12.2026, Т. В.: режим Claude на срок — сразу к Claude, без базы/GPT
    var cmid = String(((m || {}).body || {}).mid || '');
    var cok = mx_pushOut({ src: 'max', who: name + ' (id ' + uid + ') [режим Claude]', chat: String(uid), id: 'max:dm:' + (cmid || Date.now()), text: text.slice(0, 3000) + (mx_attNote(m) ? '\n' + mx_attNote(m) : '') + '\n(ответ: op dm uid=' + uid + ')' }, true);
    mx_sendUser(uid, cok ? 'Принял — отвечает Claude, ответ придёт сюда.' : 'Не получилось передать — напишите, пожалуйста, ещё раз чуть позже.');
    mx_log('dm', 'режим Claude: ' + name + ' → push ' + (cok ? 'ok' : 'нет')); return;
  }
  if (typeof kb_find === 'function' && text.length >= 6 && !/^\//.test(text)) {
    try {
      var ka = null; try { ka = mx_tgCall({ op: 'maxkb', q: text.slice(0, 1500), n: name }); } catch (xk) { ka = null; }
      if (ka && ka.ok && ka.known && ka.text) { mx_sendUser(uid, '<b>По регламентам портала</b>\n' + h_(String(ka.text)) + '\n\n<i>Если не то — напишите подробнее.</i>'); mx_log('kb', 'личное: ответ GPT по базе'); return; }
      var fr = kb_find(text, 3) || [];
      if (fr.length) {
        mx_sendUser(uid, '<b>Из базы знаний</b>\n' + fr.map(function (f) { return '• <b>' + h_(String(f.title || '').slice(0, 120)) + '</b>\n' + h_(String(f.text || '').slice(0, 900)); }).join('\n\n') + '\n\n<i>Если нужен точный ответ — передам коллегам.</i>');
        mx_log('kb', 'личное: ответ из базы (' + fr.length + ')'); return;
      }
    } catch (x) { mx_log('err', 'kb_find: ' + mx_errText(x)); }
  }
  if (mx_pushOn()) {
    var mid = String(((m || {}).body || {}).mid || ''), now = uid === mx_ownerUid() || mx_isLeader(name, uid);
    var ok = mx_pushOut({ src: 'max', who: name + ' (id ' + uid + ')', chat: String(uid), id: 'max:dm:' + (mid || Date.now()), text: text.slice(0, 3000) + (mx_attNote(m) ? '\n' + mx_attNote(m) : '') + '\n(ответ: op dm uid=' + uid + ')' }, now);
    mx_sendUser(uid, ok ? 'Принял, передал — ответ придёт сюда.' : 'Не получилось передать сообщение — напишите, пожалуйста, ещё раз чуть позже или позвоните +7 000 000-00-09.');
    return;
  }
  mx_dialogGuest(uid, user, text, m);
}
function mx_dialogGuest(uid, user, text, m) {
  if (!mx_hello(uid)) return;
  var hc = mx_sendUser(uid, 'Здравствуйте! Это бот «Фабрикант».\n\nМебель для офиса и дома, цены и наличие: <a href="https://fabrikant.su">fabrikant.su</a>, +7 000 000-00-09.\nВаше сообщение мы получили — менеджер ответит в рабочее время.');
  if (ok_(hc[0]) && (mx_set('mail_types') || []).indexOf('dialog') >= 0)
    mx_commentMail({ chat: '', post: '', mid: '', sender: user, text: text, ts: (m || {}).timestamp || 0, url: '' }, 'question', '', 'личное сообщение боту — ответ справкой');
}
function mx_hello(uid) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(10000)) return false;
  try {
    var r = mx_findRow('mx_hello', String(uid), 1), now = Date.now();
    if (r && r.vals[1] instanceof Date && now - r.vals[1].getTime() < 12 * 3600e3) return false;
    if (r) mx_setObj('mx_hello', r.row, { t: new Date() }); else { mx_appendObj('mx_hello', { uid: String(uid), t: new Date() }); var sh = mx_sheet('mx_hello'); if (sh.getLastRow() > 3000) sh.deleteRows(2, 1000); }
    return true;
  } finally { lock.releaseLock(); }
}
function mx_cmdMenu(uid) {
  var L = [], B = [];
  MX_CMDS.forEach(function (c) { L.push('/' + c[0] + ' — ' + c[1]); if (c[0] !== 'start') B.push({ type: 'message', text: '/' + c[0] }); });
  var rows = []; for (var i = 0; i < B.length; i += 3) rows.push(B.slice(i, i + 3));
  return mx_sendUser(uid, '<b>Бот «Фабрикант» — команды</b>\n' + h_(L.join('\n')) + '\n\nНажмите кнопку ниже или просто напишите вопрос словами, например: «сколько на складе кресел Бун», «кто мастер 5 участка».\nЗаявка на ремонт, «камера не работает», документ — тоже сюда: бот спросит, что нужно.\nЭтот список — по слову «меню».',
    { attachments: [{ type: 'inline_keyboard', payload: { buttons: rows } }] });
}
function mx_ownerPost(uid, q, body) {
  var f = mx_findGroup(q); if (f === null) return false;
  if (f === 'many') { mx_sendUser(uid, 'Под «' + h_(q.trim()) + '» подходит несколько групп — напишите название точнее.'); return true; }
  var r = mx_sendChat(f[0], h_(body.trim())), ok = ok_(r[0]);
  mx_log('owner', 'публикация в группе ' + f[0] + ' «' + f[1] + '»: ' + (ok ? 'ok' : 'ошибка ' + r[0]));
  mx_sendUser(uid, ok ? '✅ Опубликовано в «' + h_(f[1]) + '».' : '❌ Не получилось опубликовать в «' + h_(f[1]) + '» (MAX ' + r[0] + '). Попробуйте ещё раз.');
  return true;
}
function mx_ownerPoll(uid, id) {
  if (id) { var p = mx_pollGet(id); mx_sendUser(uid, p ? mx_pollSummary(p) : 'Опрос «' + h_(id) + '» не найден. Напишите «Итоги опроса» — пришлю список.'); return; }
  var L = [], it = maxDir_('polls').getFiles(), n = 0;
  while (it.hasNext() && n < 60) { var f = it.next(); n++; try { var j = JSON.parse(f.getBlob().getDataAsString('UTF-8')); if (j && j.id) L.push(j); } catch (x) {} }
  L.sort(function (a, b) { return Number(b.created || 0) - Number(a.created || 0); });
  var out = L.slice(0, 10).map(function (j) { return '• ' + h_(j.id) + ' — «' + h_(j.title || '') + '», ' + h_(j.group || '') + ', до ' + mx_pollMsk(j.deadline); });
  mx_sendUser(uid, out.length ? '<b>Опросы</b>\n' + out.join('\n') + '\n\nИтоги: «Итоги опроса <i>id</i>».' : 'Опросов пока не было.');
}
function mx_fileId(tok, url, kind, name) {
  var id = 'max:' + sha256hex_(tok + '|' + url).slice(0, 24);
  try {
    var r = mx_findRow('mx_files', id, 1);
    if (r) mx_setObj('mx_files', r.row, { tok: tok, url: url, k: kind, n: name, t: new Date() });
    else { mx_appendObj('mx_files', { id: id, tok: tok, url: url, k: kind, n: name, t: new Date() }); var sh = mx_sheet('mx_files'); if (sh.getLastRow() > 1500) sh.deleteRows(2, 500); }
  } catch (x) { mx_log('err', 'файлы: ' + mx_errText(x)); }
  return id;
}
function mx_fileGet(id) { var r = mx_findRow('mx_files', String(id), 1); return r ? { tok: String(r.vals[1] || ''), url: String(r.vals[2] || ''), k: String(r.vals[3] || ''), n: String(r.vals[4] || '') } : null; }
function mx_toTg(u, m, user) {
  var type = String(u.update_type || ''), uid = Number(user.user_id || 0), id = MX_ID_BASE + uid;
  var from = { id: id, is_bot: false, first_name: String(user.first_name || user.name || ''), last_name: String(user.last_name || ''), username: String(user.username || '') };
  if (!from.first_name && !from.last_name) from.first_name = 'MAX ' + uid;
  var ts = Number(u.timestamp || Date.now()), b = (m || {}).body || {};
  var keyStr = [type, String(b.mid || ''), String((u.callback || {}).callback_id || ''), String(u.timestamp || ''), String((u.user || {}).user_id || '')].join(':');
  var md5 = Utilities.computeDigest(Utilities.DigestAlgorithm.MD5, keyStr, Utilities.Charset.UTF_8).slice(0, 2).map(function (x) { return ('0' + (x & 255).toString(16)).slice(-2); }).join('');
  var upd = { update_id: ts * 1000 + (parseInt(md5.slice(0, 3), 16) % 1000), via: 'max' };
  if (type === 'message_callback') {
    upd.callback_query = { id: 'max:' + String((u.callback || {}).callback_id || ''), data: String((u.callback || {}).payload || ''), from: from, message: { message_id: String(b.mid || ''), chat: { id: id, type: 'private' } } };
    return upd;
  }
  var msg = { message_id: String(b.mid || ('start' + ts)), date: Math.floor(ts / 1000), chat: { id: id, type: 'private' }, from: from };
  if (type === 'bot_started') { msg.text = '/start' + (u.payload ? ' ' + u.payload : ''); upd.message = msg; return upd; }
  var t = mx_text(m); if (t) msg.text = t;
  (b.attachments || []).forEach(function (a) {
    var p = a.payload || {}, tok = String(p.token || ''), url = String(p.url || ''); if (!tok && !url) return;
    if (a.type === 'image') { var pf = mx_fileId(tok, url, 'image', 'foto.jpg'); msg.photo = [{ file_id: pf }]; (msg.photo_all = msg.photo_all || []).push(pf); }
    else if (a.type === 'file') msg.document = { file_id: mx_fileId(tok, url, 'file', String(a.filename || 'file')), file_name: String(a.filename || 'file'), file_size: Number(a.size || 0) };
    else if (a.type === 'audio') msg.voice = { file_id: mx_fileId(tok, url, 'audio', 'voice.ogg'), duration: Number(p.duration || 0) };
  });
  if (msg.photo || msg.document) { if (t) { msg.caption = t; delete msg.text; } }
  else if (msg.voice) delete msg.text;
  else if (!t) return null;
  upd.message = msg; return upd;
}
var CALC_URL = 'https://script.google.com/macros/s/REDACTED_2/exec', CALC_KEY = 'REDACTED_HEX_14';
function mx_calcClaim(uid, user, code) {
  if (!mx_dmAllowed(uid)) {
    mx_log('dm', 'калькулятор: запрос от постороннего uid ' + uid + ' — не передан');
    mx_sendUser(uid, 'Доступ к калькулятору мебели — только для сотрудников «Фабриканта». Ваш MAX ID не найден в рабочих группах компании, поэтому запрос не передан. Если вы сотрудник — попросите руководителя добавить вас в рабочую группу MAX.');
    return;
  }
  var name = String(mx_name(user) || '').slice(0, 80), t = Math.floor(Date.now() / 1000), msg = 'max:' + t + ':' + code + ':' + uid + ':' + name;
  var sig = Utilities.computeHmacSha256Signature(Utilities.newBlob(msg).getBytes(), Utilities.newBlob(CALC_KEY).getBytes()).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('');
  var st = '';
  try {
    var r = fm_fetch_(CALC_URL + '?op=claim&code=' + code + '&uid=' + encodeURIComponent(uid) + '&name=' + encodeURIComponent(name) + '&t=' + t + '&sig=' + sig, { muteHttpExceptions: true, followRedirects: true });
    var j = JSON.parse(r.getContentText() || '{}'); st = j && j.r && j.r.st || (j && j.error) || '';
  } catch (x) { st = 'err'; mx_log('err', 'калькулятор: ' + mx_errText(x)); }
  mx_log('dm', 'калькулятор: запрос uid ' + uid + ' → ' + st);
  mx_sendUser(uid, st === 'sent' ? 'Запрос на доступ к калькулятору мебели передан Т. В. Сотрудник20. Как только он подтвердит — калькулятор откроется на вашем устройстве сам.'
    : st === 'nocode' ? 'Код не найден или устарел. Нажмите «Запросить доступ» в калькуляторе ещё раз и пришлите новый код.'
    : 'Не получилось передать запрос — попробуйте через пару минут.');
}
function mx_portalClaim(uid, user, code, bare) {
  if (!mx_dmAllowed(uid)) {
    mx_log('dm', 'портал: запрос входа от постороннего uid ' + uid + ' — не передан');
    mx_sendUser(uid, 'Вход на портал «Фабрика» — только для сотрудников «Фабриканта». Ваш MAX ID не найден в рабочих группах компании, поэтому запрос не передан. Если вы сотрудник — попросите руководителя добавить вас в рабочую группу MAX.');
    return;
  }
  var name = String(mx_name(user) || '').slice(0, 80), st = '';
  try { var r = mx_tgCall({ op: 'mxbot', code: String(code), uid: String(uid), name: name }); st = (r && r.st) || (r && r.error) || ''; }
  catch (x) { st = 'err'; mx_log('err', 'портал: ' + mx_errText(x)); }
  mx_log('dm', 'портал: запрос входа uid ' + uid + ' → ' + st);
  if (bare && st === 'nocode') return false;   // 10.12.2026 ревью P3-11: «голые» 6 цифр без живого запроса — не вход (ответ «250 000» на вопрос не теряется)
  if (st === 'sent') {
    var esc = function (s) { return String(s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); };
    if (!(r && r.notified)) try { var tr = mx_tgCall({ op: 'tgcall', meta: { mid: 'mxlogin:' + code }, method: 'sendMessage', params: { chat_id: 'owner', _now: true, parse_mode: 'HTML', disable_web_page_preview: true,
        text: '🔑 <b>' + esc(name || 'без имени') + '</b> просит вход на портал (MAX ID ' + esc(uid) + '). Бот проверил — это наш сотрудник.\n\nПодтвердить: откройте портал с иконки → оранжевая плашка «Ждут входа» сверху → «Пустить». Запрос живёт 2 часа.' }, meta: { mid: 'mxlogin:' + code } });
      if (!(tr && tr.ok)) mx_tgOwner('Вход на портал по MAX ID: <b>' + esc(name || 'без имени') + '</b> (MAX ID ' + esc(uid) + '). Подтвердить: портал → «Управление» → «Вход по MAX ID».', null, { id: 'mxlogin:' + code }); }
    catch (x2) { mx_log('err', 'портал: владельцу — ' + mx_errText(x2)); }
  }
  if (st === 'bound') { mx_sendUser(uid, 'Готово: MAX привязан к вашему входу на портал «Фабрика». Вернитесь в профиль портала — там появится отметка. На новом устройстве теперь можно входить кнопкой «Войти через MAX».'); return; }
  mx_sendUser(uid, st === 'sent' ? 'MAX ID подтверждён. Запрос на вход передан администратору портала. Вернитесь на страницу входа и не закрывайте её — портал откроется сам, как только администратор подтвердит.'
    : st === 'nocode' ? 'Код не найден или устарел. Нажмите «Войти через MAX» на странице входа (или «Привязать MAX» в профиле портала) ещё раз и пришлите новый код.' + (bare ? ' Если это код калькулятора — напишите «калькулятор КОД».' : '')
    : 'Не получилось передать запрос — попробуйте через пару минут.');
}

/** 04.12.2026: режим Claude для человека — settings 'claude_mode' = {uid: срок_мс}; истёк — обычный режим. */
function mx_claudeMode(uid) {
  try { var cm = mx_set('claude_mode'); if (typeof cm === 'string') cm = JSON.parse(cm || '{}'); var until = Number((cm || {})[String(uid)] || 0); return until > Date.now(); } catch (x) { return false; }
}

/** 04.12.2026: очередь сообщений «режима Claude» (лист mx_claude_q: ts, uid, name, mid, text). */
function mx_claudeQ(uid, name, text, mid) {
  try { var sh = sheet_('mx_claude_q'); if (sh.getLastRow() < 1) sh.appendRow(['ts', 'uid', 'name', 'mid', 'text']);
    sh.appendRow([Date.now(), String(uid), String(name || ''), String(mid || ''), mx_maskPhones(String(text || '')).slice(0, 6000)]);   // 10.12.2026 ревью P4-4: телефоны — маской, как в журнале
    var n = sh.getLastRow() - 1, ts = n > 1 ? sh.getRange(2, 1, n, 1).getValues() : [], lim = Date.now() - 7 * 864e5, k = 0;   // и строки старше 7 дней — прочь
    while (k < ts.length - 1 && Number(ts[k][0]) < lim) k++;
    if (k) sh.deleteRows(2, k);
    return true; } catch (x) { mx_log('err', 'claude_q: ' + mx_errText(x)); return false; }
}
