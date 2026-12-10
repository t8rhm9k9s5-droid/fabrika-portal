var TM_MAIL_LABEL = 'Фабрика — бот/Передано Claude';
var TM_ME2 = ['user4@example.org', 'user3@example.org'];
var TM_OWN_DOMAINS = ['fabrikant.su', 'fabrikant.pro', 'techfabrikant.ru'];
var TM_ROBOT_RE = /(^|[.@_-])(no-?reply|noreply|mailer-daemon|postmaster|notification|notify|robot|bot|daemon|support|news|info|sales|calendar|drive-shares|1c)([.@_-]|$)/i;
var TM_REPORT_SUBJ = /^\s*(?:(?:re|fw|fwd|отв|пересл)\s*:\s*)*(?:отч[её]т|выгрузк|остатки|реестр|план\b|справка|ведомость|сводка|1с|1c)/i;
var TM_FWD_SUBJ = /^\s*(?:(?:fw|fwd|пересл[а-яё]*|перес)\s*(?:\[\d+\])?\s*:)/i;
var TM_UA_OWNER = /(?<![А-Яа-яЁё])(Сотрудник33(а|у|ом|е)?(\s+Отчество1(а|у|ем|е)?)?|Т\.\s?В\.)(?![А-Яа-яЁё])|(?<![А-Яа-яЁёA-Za-z])ТВ(?![А-Яа-яЁёA-Za-z])/;
var TM_UA_ASK = /\?|(?<![а-яё])(прошу|просьба|просим|подскажите|подскажи|сообщите|согласуйте|согласовать|согласуете|направьте|предоставьте|пришлите|ответьте|уточните|нужно ли|можно ли|когда (будет|сможете|можно|планируете|ждать|ответите|дадите)|как быть|дайте|подтвердите|рассмотрите|ваше решение|ваше мнение|что делать|как поступить|разрешите|одобрите|утвердите|посмотрите)(?![а-яё])/i;
var TM_SUBJ_PFX = /^\s*((re|fw|fwd|отв|ответ|пересл|пересылка|ha)\s*(\[\d+\])?\s*:\s*)+/i;
function tm_addr_(s) { var m = /<([^<>\s]+@[^<>\s]+)>/.exec(String(s || '')); var a = m ? m[1] : (String(s || '').match(/[\w.+-]+@[\w-]+(\.[\w-]+)+/) || [''])[0]; return String(a).trim().toLowerCase(); }
function tm_addrs_(s) { var out = []; String(s || '').split(',').forEach(function (x) { var a = tm_addr_(x); if (a) out.push(a); }); return out; }
function tm_dom_(a) { a = String(a || ''); return a.indexOf('@') >= 0 ? a.split('@').pop().toLowerCase() : ''; }
function tm_ownDom_(a) { return TM_OWN_DOMAINS.indexOf(tm_dom_(a)) >= 0; }
function tm_headers_(raw) {
  var head = String(raw || '').split(/\r?\n\r?\n/)[0], lines = head.split(/\r?\n/), out = [];
  lines.forEach(function (ln) {
    if (/^[ \t]/.test(ln) && out.length) { out[out.length - 1].value += ' ' + ln.trim(); return; }
    var i = ln.indexOf(':'); if (i > 0) out.push({ name: ln.slice(0, i).trim().toLowerCase(), value: ln.slice(i + 1).trim() });
  });
  return out;
}
function tm_authentic_(raw, frm) {
  var ars = tm_headers_(raw).filter(function (h) { return h.name === 'authentication-results'; }).map(function (h) { return h.value; });
  var ar = ars[0], sid = ar ? String(ar).split(';')[0].trim().split(/\s+/)[0].toLowerCase() : '';
  if (!ar || sid !== 'mx.google.com') return { ok: false, why: 'нет отметки Google о проверке' };
  var a = ar.replace(/\s+/g, ' ').toLowerCase(), d = tm_dom_(frm), m;
  m = /dmarc=(\w+)[^;]*?header\.from=([\w.-]+)/.exec(a);
  if (m && m[1] === 'pass' && m[2] === d) return { ok: true, why: 'dmarc=pass' };
  var rx = /dkim=(\w+)[^;]*?header\.(?:i|d)=@?([\w.-]+)/g;
  while ((m = rx.exec(a)) !== null) if (m[1] === 'pass' && (m[2] === d || m[2].slice(-(d.length + 1)) === '.' + d)) return { ok: true, why: 'dkim=pass' };
  m = /spf=(\w+)[^;]*?smtp\.mailfrom=(?:[^@\s;]*@)?([\w.-]+)/.exec(a);
  if (m && m[1] === 'pass' && m[2] === d) return { ok: true, why: 'spf=pass' };
  return { ok: false, why: 'проверка не пройдена' };
}
function tm_mailBody_(plain) {
  var out = [], lines = String(plain || '').replace(/\r/g, '').split('\n');
  for (var i = 0; i < lines.length; i++) {
    var s = lines[i].trim();
    if (s.charAt(0) === '>') continue;
    if (/^(--|—|__)\s*$/.test(s) || /^(с уважением|с наилучшими|best regards|regards|спасибо[,!.]?\s*$)/i.test(s)) break;
    if (/^(-{2,}\s*(original|исходное|пересылаемое)|(on|в)\s.+(wrote|писал|пишет)\s*:\s*$|\d{1,2}[.\s].+\d{4}.*(писал|пишет|wrote)|от:\s|from:\s|отправлено (с|из)|sent from)/i.test(s)) break;
    out.push(s);
  }
  return out.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}
function tm_label_(name) {
  var l = GM.getUserLabelByName(name); if (l) return l;
  var parts = String(name).split('/'), cur = '';
  for (var i = 0; i < parts.length; i++) { cur = cur ? cur + '/' + parts[i] : parts[i]; l = GM.getUserLabelByName(cur) || GM.createLabel(cur); }
  return l;
}
function tm_colSet_(name) {
  var sh = tm_sheet_(name), n = sh.getLastRow(), s = {}; if (n < 2) return s;
  sh.getRange(2, 1, n - 1, 1).getValues().forEach(function (r) { if (r[0] !== '') s[String(r[0])] = 1; });
  return s;
}
var TM_MAILCMD_FIRST_MS = 3600e3;
var TM_MAILCMD_LAG_MS = 180e3;
var TM_MAILCMD_PAGE = 50, TM_MAILCMD_MAX = 400;
var TM_MAILCMD_SPAN_MS = 7 * 864e5, TM_MAILCMD_HOLD_MS = 6 * 3600e3;
function tm_mailSearch_(q) {
  var all = [];
  for (var start = 0; start < TM_MAILCMD_MAX; start += TM_MAILCMD_PAGE) {
    var page = GM.search(q, start, TM_MAILCMD_PAGE) || []; all = all.concat(page);
    if (page.length < TM_MAILCMD_PAGE) return all;
  }
  return null;
}
function tm_mailCmd_(ctx) {
  if (typeof cp_push !== 'function') return 'нет cp_push';
  if (typeof cp_enabled === 'function' && !cp_enabled()) return 'push выключен';
  var allowed = {}; String(tm_cfgGet_('mail_cmd_from', tm_def_('mail_cmd_from'))).split(/[,\s;]+/).forEach(function (a) { a = a.trim().toLowerCase(); if (a) allowed[a] = 1; });
  if (!Object.keys(allowed).length) return 'нет списка отправителей';
  var anyFrom = {}; String(tm_cfgGet_('mail_cmd_any', tm_def_('mail_cmd_any'))).split(/[,\s;]+/).forEach(function (a) { a = a.trim().toLowerCase(); if (a) anyFrom[a] = 1; });
  var subjRe; try { subjRe = new RegExp(tm_cfgGet_('mail_cmd_subjects', tm_def_('mail_cmd_subjects')), 'i'); } catch (e) { subjRe = /Фабрика\s*:/i; }
  var st = tm_load_('mail_cmd.json', {}), now = ctx.msk.ms, wm = Number(st.wm) || (now - TM_MAILCMD_FIRST_MS), hold = st.hold || {};
  var ts0 = st.ts || {}, ts1 = {};
  var fromQ = '(' + Object.keys(allowed).map(function (a) { return 'from:' + a; }).join(' OR ') + ')';
  var res = { pushed: 0, rej: 0, skip: 0 }, done = null, sh = null, label = null, newWm = wm, stop = false, lo = wm - TM_MAILCMD_LAG_MS, span = TM_MAILCMD_SPAN_MS;
  var logRow = function (id, frm, subj, status) { done[id] = 1; sh.appendRow([id, new Date(), tm_cell_(tm_mailFromMask_(frm)), tm_cell_(String(subj).slice(0, 120)), tm_cell_(status)]); };
  for (var guard = 0; guard < 16 && !stop; guard++) {
    var hi = Math.min(lo + span, now + 60000);
    var threads = tm_mailSearch_('after:' + Math.floor(lo / 1000) + ' before:' + Math.ceil(hi / 1000) + ' ' + fromQ);
    if (threads === null) {
      if (span <= 15 * 60000) { res.err = 'слишком много писем в окне'; tm_alert_('mail_cmd_many', 'Писем от отправителей команд на 1c@ больше ' + TM_MAILCMD_MAX + ' за 15 минут — разбор писем-команд остановлен на ' + tm_msk_(lo).iso.replace('T', ' ') + ' МСК.'); break; }
      span = Math.floor(span / 2); continue;
    }
    var list = [];
    threads.forEach(function (th) {
      var tid = String(th.getId()), lm = th.getLastMessageDate().getTime(), tk = lm + ':' + th.getMessageCount(), o = ts1[tid] || ts0[tid];
      if (o && o[0] === tk && o[1] <= lo && lm < o[2]) { ts1[tid] = o; res.same = (res.same || 0) + 1; return; }
      ts1[tid] = [tk, lo, hi];
      th.getMessages().forEach(function (msg) {
        var t = msg.getDate().getTime(); if (t < lo || t >= hi) return;
        var frm = tm_addr_(msg.getFrom()); if (!allowed[frm]) return;
        list.push({ th: th, msg: msg, t: t, id: msg.getId(), frm: frm, tid: tid });
      });
    });
    list.sort(function (a, b) { return a.t - b.t || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0); });
    if (list.length && !done) { done = tm_colSet_('tm_mail_log'); sh = tm_sheet_('tm_mail_log'); }
    var pend = null, lastDone = null;
    for (var i = 0; i < list.length; i++) {
      var x = list[i];
      if (done[x.id]) { if (pend === null) lastDone = x.t; continue; }
      if (ctx.left() < 20000) { if (pend === null) pend = x.t; stop = true; for (var k2 = i; k2 < list.length; k2++) delete ts1[list[k2].tid]; break; }
      var r = tm_mailOne_(x, subjRe, anyFrom, logRow, res, hold, now);
      if (r === 'hold') { if (pend === null) pend = x.t; delete ts1[x.tid]; continue; }
      if (r === 'pushed') { try { if (!label) label = tm_label_(TM_MAIL_LABEL); x.th.addLabel(label); } catch (e2) { tm_log_('mail_cmd', 'ярлык: ' + tm_err_(e2)); } }
      if (pend === null) lastDone = x.t;
    }
    if (pend !== null) { newWm = pend; stop = true; }
    else if (hi <= now - TM_MAILCMD_LAG_MS) { newWm = Math.max(newWm, hi); lo = hi - TM_MAILCMD_LAG_MS; span = TM_MAILCMD_SPAN_MS; }
    else { if (lastDone !== null) newWm = Math.max(newWm, lastDone); stop = true; }
  }
  var hk = JSON.stringify(hold);
  if (newWm !== st.wm || hk !== JSON.stringify(st.hold || {}) || JSON.stringify(ts1) !== JSON.stringify(ts0)) { st.wm = newWm; st.hold = hold; st.ts = ts1; st.t = ctx.msk.iso; if (!tm_save_('mail_cmd.json', st)) res.err = 'водяной знак не записан'; }
  if (res.pushed) tm_log_('mail_cmd', 'передано Claude: ' + res.pushed);
  return res;
}
function tm_mailFromMask_(a) { var m = /^([^@\s])[^@\s]*@([\w.-]+)$/.exec(String(a || '').trim().toLowerCase()); return m ? m[1] + '***@' + m[2] : (a ? '[адрес]' : ''); }
function tm_mailOne_(x, subjRe, anyFrom, logRow, res, hold, now) {
  var msg = x.msg, id = x.id, frm = x.frm, subj = String(msg.getSubject() || '').replace(/\s+/g, ' ').trim();
  var isCmd = subjRe.test(subj) || (anyFrom[frm] && !TM_FWD_SUBJ.test(subj) && !TM_REPORT_SUBJ.test(subj));
  if (!isCmd) { logRow(id, frm, subj, 'skip: не команда'); res.skip++; return 'skip'; }
  var auth = tm_authentic_(msg.getRawContent(), frm);
  if (!auth.ok) {
    logRow(id, frm, subj, 'rej: ' + auth.why); res.rej++; tm_log_('mail_cmd', 'письмо отклонено: ' + auth.why);
    tm_alert_('mail_spoof', 'Письмо-команда на 1c@ с адреса из списка не прошло проверку подлинности (' + auth.why + ') и не передано Claude. Если письмо ваше — проверьте настройки почты отправителя (DKIM/SPF); если нет — кто-то подделывает адрес.');
    return 'rej';
  }
  var when = tm_msk_(msg.getDate()).iso, body = tm_mailBody_(msg.getPlainBody()), att = 0;
  try { att = msg.getAttachments().length; } catch (e1) { att = 0; }
  var text = 'Тема: ' + subj + '\nОт: ' + frm + '\nДата: ' + when + ' МСК' + (att ? '\nВложений: ' + att + ' (в письме в Gmail 1c@)' : '') + '\n\n' + (body || '(письмо без текста)');
  var ok = false;
  try { ok = !!cp_push({ src: 'mail', who: frm, chat: 'user1@example.org', id: 'mail:' + id, text: text.slice(0, 20000) }, true); }
  catch (e) { tm_log_('mail_cmd', 'cp_push: ' + tm_err_(e)); }
  if (!ok) {
    var h = hold[id] || (hold[id] = { t0: now, n: 0 }); h.n++; res.err = 'cp_push не принял';
    if (now - h.t0 < TM_MAILCMD_HOLD_MS) return 'hold';
    logRow(id, frm, subj, 'dead: cp_push не принял ' + h.n + ' раз за 6 ч'); delete hold[id];
    tm_alert_('mail_cmd_dead', 'Письмо-команду на 1c@ («' + subj.slice(0, 80) + '») 6 часов не удаётся передать Claude (cp_push) — оно снято с повтора и лежит в Gmail 1c@. Передайте вручную.');
    return 'dead';
  }
  delete hold[id];
  logRow(id, frm, subj, 'pushed: ' + auth.why); res.pushed++;
  return 'pushed';
}
function tm_workDays_(today, n) { var out = [today], d = today; while (out.length < n + 1) { d = tm_addDays_(d, -1); if (tm_workday_(d)) out.push(d); } return out; }
function tm_nsubj_(s) { return String(s || '').replace(TM_SUBJ_PFX, '').replace(/\s+/g, ' ').trim().toLowerCase(); }
function tm_qtext_(txt) {
  var t = String(txt || '').replace(/\s+/g, ' ').trim(), parts = t.split(/(?<=[.!?…])\s+/);
  var qs = parts.filter(function (p) { return TM_UA_ASK.test(p) && p.length > 6 && !/^(с уважением|best regards|спасибо)/i.test(p); });
  return tm_mask_(qs.length ? qs.slice(0, 4).join(' ') : t).slice(0, 300);
}
function tm_uaPerson_(org, frm, fname) {
  var o = org[String(frm || '').toLowerCase()];
  if (o) return { fio: o[0], role: o[1] || '', dep: o[2] || '', e: frm };
  return { fio: fname || frm, role: '', dep: tm_ownDom_(frm) ? '' : 'внешний адрес', e: frm, 'new': true };
}
function tm_uaMail_(ctx, days) {
  var since = days[days.length - 1], out = [], st = { threads: 0, msgs: 0, same: 0 }, seen = {};
  var q = '(to:' + TM_ITM + ' OR cc:' + TM_ITM + ') after:' + tm_addDays_(since, -1).replace(/-/g, '/') + ' -in:spam -in:trash';
  var C = tm_load_('unans_mail.json', {}) || {}, dk = days.join(','), c0 = C.days === dk && C.th ? C.th : {}, c1 = {};
  var threads = GM.search(q, 0, 60);
  for (var i = 0; i < threads.length; i++) {
    var th = threads[i], tid = String(th.getId()), tk = th.getLastMessageDate().getTime() + ':' + th.getMessageCount(), its;
    if (c0[tid] && c0[tid].k === tk) { its = c0[tid].o; st.same++; }
    else { if (ctx.left() <= 20000) continue; its = tm_uaThread_(th, days, st); }
    st.threads++; c1[tid] = { k: tk, o: its };
    its.forEach(function (x) { if (seen[x.key]) return; seen[x.key] = 1; var y = {}; Object.keys(x).forEach(function (f) { if (f !== 'key') y[f] = x[f]; }); out.push(y); });
  }
  var C1 = { days: dk, th: c1 }; if (JSON.stringify(C1) !== JSON.stringify(C)) tm_save_('unans_mail.json', C1);
  st.asked = out.length; st.open = out.length; st.mail = 'ok';
  return [st, out];
}
function tm_uaThread_(th, days, st) {
  var msgs = th.getMessages(), res = [];
  var mine = msgs.filter(function (m) { return TM_ME2.indexOf(tm_addr_(m.getFrom())) >= 0; }).map(function (m) { return m.getDate().getTime(); });
  for (var j = 0; j < msgs.length; j++) {
    var m = msgs[j], frm = tm_addr_(m.getFrom()); st.msgs++;
    if (TM_ME2.indexOf(frm) >= 0) continue;
    var t = m.getDate().getTime(), day = tm_dateOf_(t); if (days.indexOf(day) < 0) continue;
    var to = tm_addrs_(m.getTo()), cc = tm_addrs_(m.getCc()), direct = to.indexOf(TM_ITM) >= 0, copy = cc.indexOf(TM_ITM) >= 0;
    var subj = String(m.getSubject() || '').replace(/\s+/g, ' ').trim();
    if (!(direct || copy) || TM_ROBOT_RE.test(frm) || TM_REPORT_SUBJ.test(subj)) continue;
    var txt = tm_mailBody_(m.getPlainBody()).slice(0, 4000), fname = String(m.getFrom() || '').replace(/<.*$/, '').replace(/"/g, '').trim();
    if (!TM_UA_ASK.test(subj + '\n' + txt)) continue;
    var gm = /^\s*(?:(?:добрый день|доброе утро|добрый вечер|здравствуйте|приветствую)[,!.\s]+)?([А-ЯЁ][а-яё]+)\s*[,!]/i.exec(txt);
    if (!direct && gm && ['тимур', 'коллеги', 'уважаемые', 'уважаемый', 'все', 'добрый', 'здравствуйте', 'спасибо', 'прошу', 'просьба', 'просим'].indexOf(gm[1].toLowerCase()) < 0) continue;
    if (mine.some(function (x) { return x > t; })) continue;
    res.push({ key: frm + '|' + tm_nsubj_(subj), src: 'mail', t: tm_msk_(t).iso, day: day, f: frm, n: fname.slice(0, 80), s: subj.slice(0, 160), x: tm_qtext_(subj + '. ' + txt), d: direct });
  }
  return res;
}
function tm_uaMax_(days, komCid) {
  var owner = tm_ownerUid_(), lo = tm_dateMs_(days[days.length - 1]), out = [], n = 0, cids = tm_histGroups_();
  if (cids.indexOf(komCid) < 0 && tm_chatOk_(komCid)) cids.push(komCid);
  cids.forEach(function (cid) {
    var H = tm_hist_(cid), msgs = tm_histList_(H), by = {}; msgs.forEach(function (m) { by[m.mid] = m; });
    var own = owner;
    if (!own) { var cnt = {}; msgs.forEach(function (m) { if (!m.bot && m.uid && /^\s*Сотрудник33(\s|$)/.test(m.name || '')) cnt[m.uid] = (cnt[m.uid] || 0) + 1; }); var ks = Object.keys(cnt); if (ks.length) own = ks.sort(function (a, b) { return cnt[b] - cnt[a]; })[0]; }
    if (!own) return;
    var mine = msgs.filter(function (m) { return String(m.uid) === String(own) && m.ts >= lo; });
    msgs.forEach(function (m) {
      if (m.ts < lo || m.bot || String(m.uid) === String(own)) return;
      var day = tm_dateOf_(m.ts); if (days.indexOf(day) < 0) return;
      var txt = m.text || '', rto = by[m.rmid || ''];
      var why = (m.mentions || []).indexOf(String(own)) >= 0 ? 'упоминание' : (rto && String(rto.uid) === String(own)) ? 'ответ на его сообщение' : TM_UA_OWNER.test(txt) ? 'по имени' : '';
      if (!why || !TM_UA_ASK.test(txt)) return;
      n++;
      var first = (String(m.name || '').split(/\s+/)[0] || '');
      var burst = {}; msgs.forEach(function (x) { if (String(x.uid) === String(m.uid) && Math.abs(x.ts - m.ts) <= 180000) burst[x.mid] = 1; });
      var ans = mine.some(function (a) { return a.ts > m.ts - 1000 && (a.rmid === m.mid || burst[a.rmid] || (a.mentions || []).indexOf(String(m.uid)) >= 0 || (first && new RegExp('^\\s*' + tm_escRe_(first) + '(?![а-яё])', 'i').test(a.text || ''))); });
      if (!ans) out.push({ src: 'max', mid: m.mid, t: tm_msk_(m.ts).iso, day: day, n: String(m.name || 'без имени').slice(0, 80), g: H.title || tm_groupTitle_(cid), why: why, x: tm_mask_(tm_sq_(txt)).slice(0, 300) });
    });
  });
  return [{ asked: n, open: out.length }, out];
}
function tm_unans_(ctx) {
  var days = tm_workDays_(ctx.today, 2), org = tm_org_(), komCid = tm_komCid_(), ms, mq, xs, xq;
  try { var a = tm_uaMail_(ctx, days); ms = a[0]; mq = a[1]; } catch (e) { ms = { err: 'почта: ' + tm_err_(e) }; mq = []; }
  try { var b = tm_uaMax_(days, komCid); xs = b[0]; xq = b[1]; } catch (e2) { xs = { err: 'MAX: ' + tm_err_(e2) }; xq = []; }
  var items = [];
  mq.forEach(function (q) { var p = tm_uaPerson_(org, q.f, q.n); items.push({ src: 'mail', day: q.day, t: q.t, fio: p.fio, role: p.role, dep: p.dep, 'new': !!p['new'], s: q.s, x: q.x, d: q.d }); });
  var names = {}; Object.keys(org).forEach(function (e) { var v = org[e]; if (v && v[0]) { var k = v[0].split(/\s+/)[0].toLowerCase(); if (!names[k]) names[k] = v; } });
  xq.forEach(function (q) {
    var v = null; String(q.n).split(/\s+/).some(function (w) { if (names[w.toLowerCase()]) { v = names[w.toLowerCase()]; return true; } return false; });
    items.push({ src: 'max', day: q.day, t: q.t, fio: v ? v[0] : q.n, role: v ? v[1] || '' : '', dep: v ? v[2] || '' : '', 'new': !v, g: q.g, why: q.why, x: q.x });
  });
  items.sort(function (a, b) { return a.t < b.t ? -1 : 1; });
  var out = { v: 1, t: ctx.msk.iso, days: days, items: items, mail: ms, max: xs, not: 'личные переписки в Telegram и MAX ботам недоступны' };
  tm_publish_('ua.bin', out);
  if (tm_chatOk_(komCid)) try {
    var H = tm_hist_(komCid), msgs = tm_histList_(H), by = {}; msgs.forEach(function (m) { by[m.mid] = m; });
    var g = [];
    msgs.forEach(function (m) {
      var day = tm_dateOf_(m.ts); if (days.indexOf(day) < 0) return;
      var r = by[m.rmid || ''];
      g.push({ t: tm_msk_(m.ts).iso, mid: m.mid, n: String(m.name || '').slice(0, 60), b: !!m.bot, x: tm_mask_(tm_sq_(m.text)).slice(0, 700), r: r ? String(r.name || '').slice(0, 60) : '', rx: r ? tm_mask_(tm_sq_(r.text)).slice(0, 160) : '' });
    });
    tm_publish_('grp.bin', { v: 1, t: ctx.msk.iso, g: 'Коммерческий отдел', days: days, msgs: g.slice(-600) });
  } catch (e3) { tm_log_('grp', tm_err_(e3)); }
  tm_save_('unans.json', { t: ctx.msk.iso, mail: ms, max: xs, n: items.length });
  return { mail: ms.open, max: xs.open, n: items.length };
}
var TM_SALES_DEF = { on: true, from: '2026-10-31', hours: 4, second: 8, work: ['09:00', '18:00'], window_days: 21,
                     to: ['user9@example.org', 'user17@example.org', 'user23@example.org'], cc: [], leaders_too: false,
                     names: { 'user9@example.org': ['Сотрудник10 Отчество10', 'Сотрудник4 М. И.'], 'user17@example.org': ['Сотрудник11 Отчество13', 'Сотрудник8 К. В.'],
                              'user23@example.org': ['Сотрудник54 Отчество14', 'Сотрудник12 Ю. А.'] },
                     greet: '', owner: TM_ITM, digest_at: '08:50', digest_tg: true, skip_from: [], skip_domains: [] };
var TM_SALES_ROBOT_LOCAL = /^(1c|noreply|no-reply|no_reply|donotreply|do-not-reply|mailer-daemon|postmaster|notifications?|notify|robot|bounces?|news|newsletter|info-?mail)$/i;
var TM_SALES_ROBOT_DOM = /@(e|corp|id)\.mail\.ru$/i;
var TM_SALES_OFFER = /(?<![а-яё])(предлагаем|предлагает|предлагаю|предложить вам|приглашаем|портфолио|резюме|вебинар\S*|выставк\S*|рассылк\S*|отписаться|unsubscribe|наши услуги|наша компания (предлагает|оказывает|занимается)|услуги по|продвижени\S*|seo|раскрутк\S*|сотрудничеств\S* с вашей)/i;
var TM_SALES_NEED = /(?<![а-яё])(просим|прошу|просьба|нужн\S*|нужен|сч[её]т|кп|стоимост\S*|купить|покупк\S*|заказ\S*)(?![а-яё])/i;
function tm_salesCfg_() { var o = JSON.parse(JSON.stringify(TM_SALES_DEF)), over = tm_cfgJson_('sales', {}); if (over && typeof over === 'object') Object.keys(over).forEach(function (k) { o[k] = over[k]; }); return o; }
function tm_salesRobot_(a) { a = String(a || '').toLowerCase(); return TM_SALES_ROBOT_LOCAL.test(a.split('@')[0]) || TM_SALES_ROBOT_DOM.test(a); }
function tm_salesOffer_(s) { return TM_SALES_OFFER.test(String(s || '')) && !TM_SALES_NEED.test(String(s || '')); }
function tm_workMins_(t0, t1, cfg) {
  if (t1 <= t0) return 0;
  var a = tm_hmMin_(cfg.work[0], 9 * 60), b = tm_hmMin_(cfg.work[1], 18 * 60), total = 0, d = tm_dateOf_(t0), end = tm_dateOf_(t1);
  while (d <= end) {
    if (tm_workday_(d)) {
      var s = Math.max(t0, tm_dateMs_(d) + a * 60000), e = Math.min(t1, tm_dateMs_(d) + b * 60000);
      if (e > s) total += (e - s) / 60000;
    }
    d = tm_addDays_(d, 1);
  }
  return Math.round(total);
}
function tm_salesHrs_(w) { w = Math.round(w); var h = Math.floor(w / 60), mm = w % 60; return h ? h + ' ч' + (mm ? ' ' + mm + ' мин' : '') : mm + ' мин'; }
function tm_salesLine_(i, r, now, cfg) {
  var w = tm_workMins_(tm_isoMs_(r.t), now, cfg);
  return i + ') ' + r.n + (r.dom ? ' (' + r.dom + ')' : '') + ' — «' + String(r.s).replace(/^\s*\[\s*sales\s*\]\s*/i, '').slice(0, 90) + '» — пришло ' + tm_ddmm_(r.t) + ' в ' + r.t.slice(11, 16) +
         ', ждёт ' + tm_salesHrs_(w) + ' рабочего времени' + (r.fwd ? '; переслано коллегам — ответа клиенту с sales@ в копии пока не видно' : '') + '.' + (r.x ? '\n   «' + r.x + '»' : '');
}
function tm_salesThread_(thread, cfg, lo) {
  var req = {}, skipFrom = (cfg.skip_from || []).map(String), skipDom = (cfg.skip_domains || []).map(String);
  var msgs = thread.getMessages().map(function (m) {
    var frm = tm_addr_(m.getFrom());
    return { id: m.getId(), t: m.getDate().getTime(), frm: frm, fname: String(m.getFrom() || '').replace(/<.*$/, '').replace(/"/g, '').trim(), rc: tm_addrs_(m.getTo()).concat(tm_addrs_(m.getCc())), s: String(m.getSubject() || '').replace(/\s+/g, ' ').trim(), msg: m };
  }).sort(function (a, b) { return a.t - b.t; });
  var cur = null;
  msgs.forEach(function (m) {
    var ext = !tm_ownDom_(m.frm) && !tm_salesRobot_(m.frm) && skipFrom.indexOf(m.frm) < 0 && skipDom.indexOf(tm_dom_(m.frm)) < 0;
    if (ext) {
      if (tm_dateOf_(m.t) < lo) return;
      var txt = tm_mailBody_(m.msg.getPlainBody()).slice(0, 2000);
      if (!cur || cur.ans) {
        if (cur && cur.ans && !TM_UA_ASK.test(m.s + '\n' + txt)) return;
        if (tm_salesOffer_(m.s + '\n' + txt)) return;
        cur = req[m.id] = { t: tm_msk_(m.t).iso, n: (m.fname || m.frm.split('@')[0]).slice(0, 60), dom: tm_dom_(m.frm), s: m.s.slice(0, 160), x: tm_mask_(tm_sq_(txt)).slice(0, 160), ans: null, fwd: null, client: m.frm };
      }
      return;
    }
    if (!cur || cur.ans || !tm_ownDom_(m.frm)) return;
    var toClient = m.rc.indexOf(cur.client) >= 0 || m.rc.indexOf('user52@example.org') >= 0;
    if (toClient) cur.ans = { t: tm_msk_(m.t).iso, n: (m.fname || m.frm.split('@')[0]).slice(0, 60) };
    else cur.fwd = { t: tm_msk_(m.t).iso, n: (m.fname || m.frm.split('@')[0]).slice(0, 60) };
  });
  Object.keys(req).forEach(function (k) { delete req[k].client; });
  return req;
}
function tm_salesReq_(st, loIso) {
  var req = {};
  Object.keys(st.th || {}).forEach(function (k) { var R = st.th[k].req || {}; Object.keys(R).forEach(function (id) { if (R[id].t >= loIso) req[id] = R[id]; }); });
  return req;
}
function tm_salesScan_(ctx, cfg, st) {
  var from = tm_addDays_(ctx.today, -(Number(cfg.window_days) || 21)), lo = String(cfg.from || '2026-10-31');
  if (from < tm_addDays_(lo, -7)) from = tm_addDays_(lo, -7);
  if (!st.th || typeof st.th !== 'object') st.th = {};
  var loIso = from + 'T00:00';
  var full = st.full !== ctx.today || !st.scan_t, base = '(to:user52@example.org OR cc:user52@example.org OR subject:"[sales]") -in:spam -in:trash';
  var q = full ? base + ' after:' + from.replace(/-/g, '/') : base + ' after:' + Math.floor((tm_isoMs_(st.scan_t) - 15 * 60000) / 1000);
  var threads, seen = {}, n = 0, i = 0;
  try {
    threads = GM.search(q, 0, full ? 100 : 30);
    for (i = 0; i < threads.length && ctx.left() > 20000; i++) {
      var th = threads[i], tid = String(th.getId()), last = th.getLastMessageDate().getTime();
      seen[tid] = 1;
      if (!full && st.th[tid] && st.th[tid].t === last) continue;
      st.th[tid] = { t: last, req: tm_salesThread_(th, cfg, lo) }; n++;
    }
  } catch (e) {
    st.mail_err = tm_err_(e); st.mail_err_t = ctx.msk.iso; tm_log_('sales', 'почта 1c@: ' + st.mail_err);
    return { req: tm_salesReq_(st, loIso), ok: false, err: st.mail_err };
  }
  if (full && i >= threads.length) { Object.keys(st.th).forEach(function (k) { if (!seen[k]) delete st.th[k]; }); st.full = ctx.today; }
  st.scan_t = ctx.msk.iso; st.scan_n = n; delete st.mail_err; delete st.mail_err_t;
  return { req: tm_salesReq_(st, loIso), ok: true, err: '' };
}
function tm_salesGreet_(to, cfg) {
  var nm = cfg.names || {}, a = to.map(function (x) { return (nm[x] || [])[0] || ''; });
  if (!a.length || a.indexOf('') >= 0) return cfg.greet || 'Коллеги';
  return a.length === 1 ? a[0] : a.slice(0, -1).join(', ') + ' и ' + a[a.length - 1];
}
function tm_salesMail_(to, cc, subject, text) {
  to = to.filter(tm_mailOk_); cc = (cc || []).map(function (a) { return String(a || '').trim().toLowerCase(); }).filter(function (a) { return a && tm_mailOk_(a) && to.indexOf(a) < 0; });
  if (!to.length) return 'err: нет адресата';
  if (String(tm_cfgGet_('mail_on', '1')) !== '1') return 'dry';
  if (tm_quiet_(Date.now())) return 'quiet';
  try {
    if (MailApp.getRemainingDailyQuota() < 5) { tm_log_('mail', 'квота писем исчерпана'); return 'quota'; }
    var o = { to: to.join(','), replyTo: 'user1@example.org', name: 'Фабрикант — бот', subject: String(subject).slice(0, 200), body: String(text) };
    if (cc.length) o.cc = cc.join(',');
    MailApp.sendEmail(o);
    return 'ok';
  } catch (e) { tm_log_('mail', tm_err_(e)); return 'err: ' + tm_err_(e); }
}
function tm_salesRemText_(to, cfg, first, second, now) {
  var body = [], k = 0;
  if (first.length) {
    body.push(first.length === 1 && !second.length ? 'На user52@example.org пришло письмо клиента, где я пока не вижу нашего ответа. Посмотрите его, пожалуйста, когда будет минутка:' : 'На user52@example.org пришли письма клиентов, где я пока не вижу нашего ответа. Посмотрите их, пожалуйста, когда будет минутка:');
    body.push(''); first.forEach(function (x) { body.push(tm_salesLine_(++k, x[1], now, cfg)); });
  }
  if (second.length) {
    if (body.length) body.push('');
    body.push(first.length ? 'И ещё раз о письмах, про которые уже было напоминание, — ответа по ним пока тоже не видно:' : (second.length === 1 ? 'Напоминаю ещё раз о письме клиента на user52@example.org — ответа пока не видно:' : 'Напоминаю ещё раз об этих письмах клиентов на user52@example.org — ответа по ним пока не видно:'));
    body.push(''); second.forEach(function (x) { body.push(tm_salesLine_(++k, x[1], now, cfg)); });
  }
  return tm_salesGreet_(to, cfg) + ', добрый день!\n\n' + body.join('\n') +
         '\n\nЕсли ответ уже ушёл — всё хорошо: перешлите его, пожалуйста, на user52@example.org, тогда я его увижу и больше напоминать не буду. ' +
         'А в следующий раз достаточно поставить user52@example.org в копию ответа клиенту.\n\nСпасибо!\n— бот «Фабрикант» (контроль писем на sales@)';
}
function tm_salesDigestText_(ctx, cfg, req, st, scan, now, y, to, skipped) {
  var ks = Object.keys(req).sort(function (x, z) { return req[x].t < req[z].t ? -1 : 1; });
  var opn = ks.filter(function (m) { return !req[m].ans; }), newY = ks.filter(function (m) { return req[m].t.slice(0, 10) >= y && req[m].t.slice(0, 10) < ctx.today; });
  var ansY = ks.filter(function (m) { return req[m].ans && req[m].ans.t.slice(0, 10) >= y && req[m].ans.t.slice(0, 10) < ctx.today; });
  if (!opn.length && !newY.length && !ansY.length && scan.ok) return null;
  var h1 = (Number(cfg.hours) || 4) * 60, nm = cfg.names || {}, lines = ['Контроль sales@ на ' + tm_ddmm_(ctx.today) + ', ' + ctx.msk.hm, ''];
  if (!scan.ok) lines.push('Почта 1c@ сейчас не читается (' + String(scan.err || '').slice(0, 80) + ') — список по данным на ' + (st.scan_t ? tm_ddmm_(st.scan_t) + ' ' + st.scan_t.slice(11, 16) : '—') + '.', '');
  if (opn.length) {
    lines.push('Без ответа клиенту: ' + opn.length);
    opn.forEach(function (m, i) { var rs = st.rem[m] || []; lines.push(tm_salesLine_(i + 1, req[m], now, cfg).split('\n')[0] + (rs.length ? ' Напоминаний: ' + rs.length + ' (' + rs.map(function (x) { return tm_ddmm_(x) + ' ' + x.slice(11, 16); }).join(', ') + ').' : '')); });
  } else lines.push('Все запросы на sales@ отвечены.');
  lines.push('');
  var yy = 'Вчера (' + tm_ddmm_(y) + '): новых ' + newY.length + ', отвечено ' + ansY.length;
  if (ansY.length) {
    var ws = ansY.map(function (m) { return tm_workMins_(tm_isoMs_(req[m].t), tm_isoMs_(req[m].ans.t), cfg); }), late = ws.filter(function (w) { return w > h1; }).length;
    yy += ' — в среднем за ' + tm_salesHrs_(ws.reduce(function (s, w) { return s + w; }, 0) / ws.length) + ' рабочего времени' + (late ? '; дольше ' + (h1 / 60) + ' ч — ' + late : '');
  }
  lines.push(yy + '.');
  ansY.forEach(function (m) { var r = req[m]; lines.push('• ' + r.n + ' — «' + String(r.s).replace(/^\s*\[\s*sales\s*\]\s*/i, '').slice(0, 70) + '» — ответил(а) ' + r.ans.n + ' ' + tm_ddmm_(r.ans.t) + ' в ' + r.ans.t.slice(11, 16)); });
  var who = function (a) { return (nm[a] || [])[1] || a; };
  lines.push('', 'Напоминания (по одному письму на запрос: через ' + (h1 / 60) + ' рабочих часов, повтор раз в 2 рабочих дня, всего ' + TM_MAX_ASKS + '; 28.11 K10): ' + (to.length ? to.map(who).join(', ') : 'никому') +
             (skipped.length ? '; не пишем — ' + skipped.map(who).join(', ') + ' (в списке руководства, решение 03.11)' : '') + '.');
  return { text: lines.join('\n'), open: opn.length };
}
function tm_salesCtl_(ctx) {
  var cfg = tm_salesCfg_(); if (!cfg.on) return 'off';
  var a = tm_hmMin_(cfg.work[0], 9 * 60), b = tm_hmMin_(cfg.work[1], 18 * 60), tod = tm_minOf_(ctx.msk), st = tm_load_('sales_ctl.json', {}), res = {};
  if (!st.rem) st.rem = {}; if (!st.dg) st.dg = [];
  var inWork = ctx.workday && tod >= a && tod < b, at = tm_hmMin_(cfg.digest_at, 8 * 60 + 50);
  var dueDigest = ctx.workday && tod >= at && tod < 12 * 60 && st.dg.indexOf(ctx.today) < 0;
  if (!inWork && !dueDigest) return 'вне рабочего окна';
  var scan = tm_salesScan_(ctx, cfg, st), req = scan.req, now = ctx.msk.ms, leaders = tm_leaderMails_();
  var all = (cfg.to || []).map(function (x) { return String(x).trim().toLowerCase(); }).filter(Boolean);
  var to = all.filter(function (x) { return cfg.leaders_too || !leaders[x]; }), skipped = all.filter(function (x) { return to.indexOf(x) < 0; });
  if (!scan.ok) res.mail_err = scan.err;
  if (inWork && !ctx.quiet && scan.ok) {
    var h1 = (Number(cfg.hours) || 4) * 60, sentN = 0, errs1 = [];
    Object.keys(req).sort(function (x, y) { return req[x].t < req[y].t ? -1 : 1; }).forEach(function (mid) {
      var r = req[mid]; if (r.ans || sentN >= 5) return;
      var rs = st.rem[mid] || [], n = rs.length, lastD = n ? String(rs[n - 1]).slice(0, 10) : '';
      if (n >= TM_MAX_ASKS) return;
      if (n === 0 ? tm_workMins_(tm_isoMs_(r.t), now, cfg) < h1 : tm_wdBetween_(lastD, ctx.today) < TM_REP_WD) return;
      if (!to.length) { res.rem = 'нет адресатов (все — руководство)'; return; }
      var one = [[mid, r]], subj = n ? 'Письмо клиента на sales@ — напоминаю ещё раз' : 'Письмо клиента на sales@ — посмотрите, пожалуйста';
      var r1 = tm_salesMail_(to, cfg.cc || [], subj, tm_salesRemText_(to, cfg, n ? [] : one, n ? one : [], now));
      if (r1 === 'ok' || r1 === 'dry') { rs.push(ctx.msk.iso); st.rem[mid] = rs; sentN++; res.mail = r1; }
      else errs1.push(r1);
    });
    if (sentN) res.rem = sentN;
    if (errs1.length) res.err = errs1[0];
  }
  if (dueDigest) {
    var y = ctx.today; for (var k = 0; k < 15; k++) { y = tm_addDays_(y, -1); if (tm_workday_(y)) break; }
    var dg = tm_salesDigestText_(ctx, cfg, req, st, scan, now, y, to, skipped), done = true;
    if (dg) {
      var dsubj = 'sales@ на ' + tm_ddmm_(ctx.today) + ': без ответа — ' + dg.open, r2 = null;
      r2 = tm_obSend_('tm:sales_dg:' + ctx.today, 'tm_owner', 'owner', { text: dg.text, subj: dsubj, note: { why: 'сводка sales@', g: 'Контроль sales@', id: 'sales_dg_' + ctx.today } });
      done = !!(r2 && (r2.ok || r2.queued));
      if (done) res.digest = dg.open; else res.err = 'сводка не поставлена: ' + String((r2 && (r2.err || r2.status)) || '').slice(0, 80);
    }
    if (done) { st.dg.push(ctx.today); st.dg = st.dg.slice(-30); }
  }
  delete st.req;
  if (scan.ok) Object.keys(st.rem).forEach(function (k) { if (!req[k]) delete st.rem[k]; });
  st.open = Object.keys(req).filter(function (k) { return !req[k].ans; }).length; st.t = ctx.msk.iso;
  tm_save_('sales_ctl.json', st);
  res.open = st.open; res.req = Object.keys(req).length;
  return res;
}
