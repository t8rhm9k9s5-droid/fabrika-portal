var CM_DAY_LIMIT = 25, CM_MAX_ATT = 20 * 1024 * 1024;   // аудит 10.12.2026: 25 писем/сутки (правило 09.12; было 80 — при квоте 1c@ 100 получателей)
var CM_RD_DAY = 150, CM_RD_HOUR = 40, CM_HV_STOP = 0.45, CM_MAIL_RESERVE = 15;   // аудит 10.12.2026: чтение через бота — потолок и на сервере (раньше только в mail1c.py; 08–09.12 — 132 % квоты Gmail)
function cm_rdGate_() {
  var p = props(), now = Date.now(), d = Utilities.formatDate(new Date(now), 'Europe/Moscow', 'yyyy-MM-dd'), h = Utilities.formatDate(new Date(now), 'Europe/Moscow', 'yyyy-MM-dd HH');
  try { if (typeof gm_24h_ === 'function' && typeof GM_LIMIT === 'number') { var hv = gm_24h_(gm_load_()).hv; if (hv >= GM_LIMIT * CM_HV_STOP) return 'квота Gmail 1c@ за 24 ч уже ' + Math.round(hv * 100 / GM_LIMIT) + ' % — чтение через бота стоит; массово — Composio'; } } catch (e) { }
  var lk = LockService.getScriptLock(), got = false; try { got = lk.tryLock(5000); } catch (e1) { got = false; }
  try {
    var c = pj_(p.getProperty('cm_rd'), null) || {}; if (c.d !== d) c = { d: d, n: 0 }; if (c.h !== h) { c.h = h; c.nh = 0; }
    if (c.n >= CM_RD_DAY) return 'лимит чтения через бота: ' + CM_RD_DAY + ' в сутки'; if (c.nh >= CM_RD_HOUR) return 'лимит чтения через бота: ' + CM_RD_HOUR + ' в час';
    c.n++; c.nh++; p.setProperty('cm_rd', JSON.stringify(c)); return '';
  } finally { if (got) lk.releaseLock(); }
}
var CM_EXTRA_DEF = ['user6@example.org', 'user5@example.org'];   // Т. В. 07.12.2026: презентации Сотрудник16 — на user5@example.org
var CM_BUH = /^(buh[a-z0-9._-]*|glav_buh|employee7)@fabrikant\.(su|pro)$/i;
var CM_UNTIL = { 'user43@example.org': '2026-11-30', 'user37@example.org': '2026-11-30' };
var CM_LEADERS = ['user50@example.org', 'user44@example.org', 'user46@example.org', 'user23@example.org', 'user17@example.org', 'user6@example.org'];
var CM_REMIND = /напомина|без\s+ответа|остал\S*\s+без\s+ответ|жд[её]м\s+(?:ваш\S*\s+)?ответ|не\s+получил\S*\s+ответ|подключ\S*\s+(?:\S+\s+){0,2}бот|подпиш\S*\s+(?:\S+\s+){0,2}бот|подписк\S*\s+на\s+бот/i;
function cm_why_(a, remind, day) {
  if (CM_BUH.test(a)) return 'бухгалтерии не пишем (слово Т. В. 28.11)';
  if (CM_UNTIL[a] && day <= CM_UNTIL[a]) return 'до 01.12 не пишем (слово Т. В. 28.11)';
  if (remind && CM_LEADERS.indexOf(a) >= 0) return 'руководству напоминаний нет (слово Т. В. 28.11)';
  return '';
}
function cm_list_(s) { return (String(s || '').match(/[^\s<>,;"']+@[^\s<>,;"']+/g) || []).map(function (a) { a = a.toLowerCase(); return a === 'user88@example.org' ? 'user17@example.org' : a; }).filter(function (a, i, A) { return A.indexOf(a) === i; }); }
function cm_post_(q) {
  var sg = g4_sigCheck_(q, ['cm']);
  if (!sg || !sg.ok || sg.how !== 'sig' || sg.prefix !== 'cm') return { ok: false, error: 'нет доступа' };
  var d = sg.d || {};
  if (/^mail(search|get|att)$/.test(String(q.op))) { var rg = cm_rdGate_(); if (rg) return { ok: false, error: rg }; }
  try {
    if (q.op === 'mailsearch') {
      var th = GM.search(String(d.q || ''), 0, Math.min(Math.max(Number(d.max) || 20, 1), 50));
      return { ok: true, threads: th.map(function (t) {
        var m = t.getMessages(), l = m[m.length - 1];
        return { id: t.getId(), n: t.getMessageCount(), last: l.getDate().toISOString(), subject: t.getFirstMessageSubject(), from: l.getFrom(), snippet: String(l.getPlainBody() || '').replace(/\s+/g, ' ').slice(0, 300) };
      }) };
    }
    if (q.op === 'mailget') {
      var t1 = GM.getThreadById(String(d.thread || '')); if (!t1) return { ok: false, error: 'нет треда' };
      return { ok: true, id: t1.getId(), subject: t1.getFirstMessageSubject(), messages: t1.getMessages().map(function (m) {
        return { id: m.getId(), date: m.getDate().toISOString(), from: m.getFrom(), to: m.getTo(), cc: m.getCc(), subject: m.getSubject(),
          text: String(m.getPlainBody() || '').slice(0, 20000),
          att: m.getAttachments({ includeInlineImages: false }).map(function (a, i) { return { i: i, name: a.getName(), size: a.getSize(), type: a.getContentType() }; }) };
      }) };
    }
    if (q.op === 'mailatt') {
      var m2 = GM.getMessageById(String(d.msg || '')); if (!m2) return { ok: false, error: 'нет письма' };
      var a2 = m2.getAttachments({ includeInlineImages: false })[Number(d.i) || 0]; if (!a2) return { ok: false, error: 'нет вложения' };
      if (a2.getSize() > CM_MAX_ATT) return { ok: false, error: 'вложение больше 20 МБ' };
      return { ok: true, name: a2.getName(), type: a2.getContentType(), b64: Utilities.base64Encode(a2.getBytes()) };
    }
    if (q.op === 'mailsend' || q.op === 'mailreply') return cm_send_(q.op, d);
  } catch (e) { return { ok: false, error: String(e && e.message || e).slice(0, 300) }; }
  return { ok: false, error: 'неизвестная команда' };
}
function cm_addrOk_(list) {
  var extra = (String(props().getProperty('CM_EXTRA') || '') + ',' + CM_EXTRA_DEF.join(',')).toLowerCase().split(',').map(function (x) { return x.trim(); }).filter(Boolean);
  var bad = [];
  String(list || '').split(',').map(function (x) { var m = x.match(/<([^>]+)>/); return (m ? m[1] : x).trim().toLowerCase(); }).filter(Boolean).forEach(function (a) {
    if (!/^[a-z0-9._%+-]+@(fabrikant\.su|techfabrikant\.ru)$/.test(a) && extra.indexOf(a) < 0) bad.push(a);
  });
  return bad;
}
function cm_noItm_(s) { return (String(s || '').match(/[^\s<>,;"']+@[^\s<>,;"']+/g) || []).filter(function (a) { return !/^user31@example\.org$/i.test(a); }).join(','); }
var CM_TV_BOX = ['user4@example.org', 'user3@example.org', 'user1@example.org'];
function cm_quietBlock_(op, d, nowMs) {
  if (typeof au_isQuiet !== 'function' || !au_isQuiet(nowMs)) return false;
  if (d.tv === 1 || d.tv === true || d.tv === '1') return false;
  if (op !== 'mailsend') return true;                                                  // ответ в треде: адресат — сотрудник/клиент, ночью тоже ждёт утра
  var rc = cm_list_([d.to, d.cc].filter(Boolean).join(','));
  return !rc.length || rc.some(function (a) { return CM_TV_BOX.indexOf(a) < 0; });
}
function cm_send_(op, d) {
  var p = props(), day = Utilities.formatDate(new Date(), 'Europe/Moscow', 'yyyy-MM-dd'), cnt = pj_(p.getProperty('cm_day'), null) || {};
  if (cnt.day !== day) cnt = { day: day, n: 0 };
  if (!d.draft && cnt.n >= CM_DAY_LIMIT) return { ok: false, error: 'лимит писем на сутки (' + CM_DAY_LIMIT + ')' };
  if (!d.draft) { try { var rcp = cm_list_([d.to, d.cc].filter(Boolean).join(',')).length || 1; if (MailApp.getRemainingDailyQuota() < rcp + CM_MAIL_RESERVE) return { ok: false, error: 'квота писем 1c@ почти выбрана — оставлен запас ' + CM_MAIL_RESERVE + ' для тревог ботов' }; } catch (eq) { } }
  if (/user31@example\.org/i.test(String(d.to || ''))) d.to = cm_noItm_(d.to);
  if (/user31@example\.org/i.test(String(d.cc || ''))) d.cc = cm_noItm_(d.cc);
  // 10.12.2026 решение Т. В. (опрос: «Да, кроме моих поручений»): с 19:00 до 07:00 МСК письма сотрудникам не уходят. Обход — прямое поручение Т. В. (tv:1);
  // черновики и письма только на ящики Т. В. / 1c@ — можно. Отказ мягкий: {ok:false, quiet:true} — вызывающий ставит отправку на утро.
  if (!d.draft && cm_quietBlock_(op, d, Date.now())) return { ok: false, quiet: true, error: 'тихие часы 19:00–07:00 МСК — письмо сотрудникам не отправлено; поставьте отправку на утро (после 07:00) или прямое поручение Т. В. (tv:1)' };
  var day2 = Utilities.formatDate(new Date(), 'Europe/Moscow', 'yyyy-MM-dd'), rem = CM_REMIND.test(String(d.subject || '') + ' ' + String(d.text || d.html || '').slice(0, 1500)), cutN = [];
  var why = function (a) { return d.owner_ok === true ? '' : cm_why_(a, rem, day2); };
  if (op === 'mailsend') {
    var to0 = cm_list_(d.to), badTo = to0.filter(why);
    if (badTo.length) return { ok: false, error: 'адресат исключён: ' + badTo.map(function (a) { return a + ' — ' + why(a); }).join('; ') };
    d.to = to0.join(',');
  }
  if (d.cc) d.cc = cm_list_(d.cc).filter(function (a) { if (why(a)) { cutN.push(a + ' — ' + why(a)); return false; } return op !== 'mailsend' || String(d.to).split(',').indexOf(a) < 0; }).join(',');
  var bad = cm_addrOk_([d.to, d.cc].filter(Boolean).join(','));
  if (bad.length) return { ok: false, error: 'адрес вне разрешённых: ' + bad.join(', ') };
  var opt = {}, atts = [];
  (d.att || []).forEach(function (a) { atts.push(a.drive ? DriveApp.getFileById(String(a.drive)).getBlob().setName(String(a.name || 'файл'))
    : Utilities.newBlob(Utilities.base64Decode(String(a.b64 || '')), String(a.type || 'application/octet-stream'), String(a.name || 'файл'))); });
  if (atts.length) opt.attachments = atts;
  if (d.cc) opt.cc = String(d.cc);
  if (d.html) opt.htmlBody = String(d.html);
  // 10.12.2026 решение Т. В. (опрос): письма из ящика 1c@ уходят ТОЛЬКО от 1c@ — псевдоним itm@ не подставляем
  opt.replyTo = 'user1@example.org';
  var text = String(d.text || (d.html ? String(d.html).replace(/<[^>]+>/g, ' ') : '')), res = { ok: true };
  if (cutN.length) res.cut = cutN;
  if (op === 'mailsend') {
    if (!d.to || !d.subject) return { ok: false, error: 'нет адресата или темы' };
    if (d.draft) { var df = GM.createDraft(String(d.to), String(d.subject), text, opt); res.draft = df.getId(); }
    else GM.sendEmail(String(d.to), String(d.subject), text, opt);
  } else {
    var t = GM.getThreadById(String(d.thread || '')); if (!t) return { ok: false, error: 'нет треда' };
    var ms = t.getMessages(), last = ms[ms.length - 1];
    var bad2 = cm_addrOk_(d.all ? [last.getFrom(), last.getTo(), last.getCc()].join(',') : last.getFrom());
    if (bad2.length) return { ok: false, error: 'адрес вне разрешённых: ' + bad2.join(', ') };
    var raw3 = d.all ? [last.getFrom(), last.getTo(), last.getCc()].join(',') : String(last.getFrom());
    if (/employee8\.user89@example\.org/i.test(raw3)) return { ok: false, error: 'Сотрудник8 — только user17@example.org (слово Т. В. 28.11): ответьте новым письмом на rkv@' };
    var bad3 = cm_list_(raw3).filter(function (a) { return a !== 'user1@example.org' && why(a); });
    if (bad3.length) return { ok: false, error: 'в ответе исключённый адресат: ' + bad3.map(function (a) { return a + ' — ' + why(a); }).join('; ') + '. Остальным — новым письмом (mailsend)' };
    if (/(^|[^a-z0-9._%+-])user31@example\.org/i.test(String(last.getFrom()) + ',' + String(last.getReplyTo ? last.getReplyTo() : ''))) return { ok: false, error: 'письмо от itm@ — ответ ушёл бы на itm@ (слово Т. В. 28.11: itm@ не ставим), ответьте новым письмом' };
    if (d.all && /user31@example\.org/i.test(String(last.getTo()) + ',' + String(last.getCc()))) {
      var fr = cm_noItm_(last.getFrom()).toLowerCase();
      var cc2 = cm_noItm_([last.getTo(), last.getCc(), d.cc].filter(Boolean).join(',')).split(',').filter(function (a, i, A) { a = a.toLowerCase(); return a && a !== fr && a !== 'user1@example.org' && A.map(function (x) { return x.toLowerCase(); }).indexOf(a) === i; });
      if (cc2.length) opt.cc = cc2.join(','); else delete opt.cc;
      d.all = false;
    }
    if (d.draft) { var dr = d.all ? last.createDraftReplyAll(text, opt) : last.createDraftReply(text, opt); res.draft = dr.getId(); }
    else if (d.all) last.replyAll(text, opt); else last.reply(text, opt);
  }
  if (!d.draft) { cnt.n++; p.setProperty('cm_day', JSON.stringify(cnt)); }
  try { g4_log_('cm', (d.draft ? 'черновик ' : '') + op + ' · ' + String(d.subject || (op === 'mailreply' ? 'ответ в тред' : '')).slice(0, 120) + ' · адресатов ' + String([d.to, d.cc].filter(Boolean).join(',')).split(',').length); } catch (e) { }
  return res;
}
