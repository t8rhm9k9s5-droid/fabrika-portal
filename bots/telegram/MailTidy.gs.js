var MT_EVERY_MIN = 15, MT_AGE_MIN = 30, MT_STALE_H = 24, MT_MAX = 80, MT_BUDGET_MS = 50000;
var MT_ME = 'user1@example.org', MT_COPY = /user31@example\.org|user32@example\.org/i;
var MT_TASK = /портал|в\s+раздел|загрузи|загрузить|выложи|на\s+сайт|добав\S*\s.{0,40}(раздел|портал|сайт)|claude|клод/i;
var MT_BOT_SUBJ = /^\s*фабрика\s*:\s*(команда|голос|промт|документ|заявка|вопрос|правка|событие)/i;
var MT_SVC_FROM = /(^|[.@])(no-?reply|noreply|mailer-daemon|postmaster)[^@]*@|@(accounts\.)?google\.com$|@googlemail\.com$/i;
var MT_ECON = /^(econom(-\d+)?|peo)@fabrikant\.su$/i, MT_PROD = /^(imm|pdo|industry)@fabrikant\.su$/i;
function mt_addr_(s) { return (String(s || '').match(/[\w.+-]+@[\w.-]+/) || [''])[0].toLowerCase(); }
function mt_lab_(cache, name) { if (!cache[name]) cache[name] = GM.getUserLabelByName(name) || GM.createLabel(name); return cache[name]; }
function mt_msk_(f, t) { return Utilities.formatDate(new Date(t || Date.now()), 'Europe/Moscow', f); }
function mt_itmFolder_(fr) {
  var dm = fr.replace(/^[^@]*/, '');
  try {
    var sk = (typeof ITM_SKIP === 'object' && ITM_SKIP) ? (ITM_SKIP[fr] || ITM_SKIP[dm]) : null;
    if (sk) return String(sk[0] || '');
    var mp = (typeof ITM_MAP === 'object' && ITM_MAP) ? (ITM_MAP[fr] || ITM_MAP[dm]) : '';
    return String(mp || '');
  } catch (e) { return ''; }
}
function mt_classify_(th) {
  var ms = th.getMessages(), d = mt_classify0_(th, ms);
  if (d && d.lab.indexOf('ИТМ') < 0 && mt_toItm_(ms)) d.lab.unshift('ИТМ');
  return d;
}
function mt_classify0_(th, ms) {
  var first = ms[0], froms = ms.map(function (m) { return mt_addr_(m.getFrom()); });
  var others = froms.filter(function (f) { return f !== MT_ME; });
  if (!others.length) {
    if (MT_BOT_SUBJ.test(String(first.getSubject() || ''))) return { k: 'bot', lab: ['Поручения'], read: true, arch: true };
    return null;
  }
  if (others.every(function (f) { return f === 'user2@example.org'; })) return { k: 'report', lab: ['1С — отчёты'], read: true, arch: true };
  if (others.every(function (f) { return MT_SVC_FROM.test(f); })) return { k: 'svc', lab: ['Служебные'], read: true, arch: true };
  var last = ms[ms.length - 1], lf = mt_addr_(last.getFrom()), att = false;
  try { att = last.getAttachments({ includeInlineImages: false }).length > 0; } catch (e) { att = false; }
  if (att && MT_ECON.test(lf) && others.every(function (f) { return f === lf; })) return { k: 'econ', lab: ['ИТМ/экономика', 'Портал: в работе'], read: false, arch: false };
  if (att && MT_PROD.test(lf) && others.every(function (f) { return f === lf; })) return { k: 'econ', lab: ['ИТМ/производство', 'Портал: в работе'], read: false, arch: false };
  var ourThread = mt_addr_(first.getFrom()) === MT_ME;
  var toItm = ms.some(function (m) { return mt_addr_(m.getFrom()) !== MT_ME && MT_COPY.test(String(m.getTo()) + ',' + String(m.getCc())); });
  var toMe = ms.some(function (m) { return mt_addr_(m.getFrom()) !== MT_ME && (String(m.getTo()) + ',' + String(m.getCc())).toLowerCase().indexOf(MT_ME) >= 0; });
  var ask = false; try { ask = MT_TASK.test(String(last.getSubject() || '') + ' ' + String(last.getPlainBody() || '').slice(0, 1500)); } catch (e1) { ask = false; }
  if (!ourThread && toItm && !toMe && !ask) {
    var fo = mt_itmFolder_(lf);
    return { k: 'copy', lab: (fo ? ['ИТМ', 'ИТМ/' + fo] : ['ИТМ']).concat(['Портал: в работе']), read: false, arch: false };
  }
  var fo2 = mt_itmFolder_(lf);
  return { k: 'people', lab: ourThread ? ['Служебные'] : (fo2 ? ['ИТМ/' + fo2] : []), read: false, arch: false };
}
var MT_SEEN = 'mt_seen', MT_FULL_H = [3, 5];
function mt_seenLoad_() { try { var o = JSON.parse(PropertiesService.getScriptProperties().getProperty(MT_SEEN) || 'null'); return o && typeof o === 'object' ? o : null; } catch (e) { return null; } }
function mt_has_(th) { var s = {}; try { (th.getLabels() || []).forEach(function (l) { s[l.getName()] = 1; }); } catch (e) { s = {}; } return s; }
function mt_staleWanted_() {
  var dow = Number(mt_msk_('u')), hh = Number(mt_msk_('H'));
  if (dow > 5 || hh < 12 || hh >= 15) return false;
  return PropertiesService.getScriptProperties().getProperty('mt_stale_day') !== mt_msk_('yyyy-MM-dd');
}
function mt_staleLine_(th) {
  var lm = th.getMessages().pop();
  return String(lm.getFrom()).replace(/<[^>]*>/g, '').replace(/"/g, '').trim().slice(0, 40) + ' — ' + String(th.getFirstMessageSubject() || '').replace(/^(re|fw|fwd)\s*:\s*/ig, '').slice(0, 70);
}
function mt_toItm_(ms) { return ms.some(function (m) { return mt_addr_(m.getFrom()) !== MT_ME && /user31@example\.org/i.test(String(m.getTo()) + ',' + String(m.getCc())); }); }
function mt_run(dry) { gsrOnly_(); /* 10.12.2026 ревью TG-4: не со страницы (google.script.run) */
  var t0 = Date.now(), L = {}, st = { t: mt_msk_('dd.MM HH:mm'), seen: 0, same: 0, report: 0, bot: 0, econ: 0, svc: 0, copy: 0, people: 0, young: 0, lab: 0, err: 0 }, plan = [];
  var P = PropertiesService.getScriptProperties(), day = mt_msk_('yyyy-MM-dd'), hh = Number(mt_msk_('H'));
  var mem = dry ? null : mt_seenLoad_(), night = hh >= MT_FULL_H[0] && hh < MT_FULL_H[1] && P.getProperty('mt_full_day') !== day;
  var full = dry || !mem || night, seen0 = mem || {}, seen1 = {}, wantStale = !dry && mt_staleWanted_();
  st.full = full ? 1 : 0;
  var TH = GM.search('in:inbox', 0, MT_MAX), stale = [], now = Date.now(), i = 0;
  for (i = 0; i < TH.length && Date.now() - t0 < MT_BUDGET_MS; i++) {
    var th = TH[i];
    try {
      st.seen++;
      var id = String(th.getId()), lm = th.getLastMessageDate().getTime(), key = lm.toString(36), old = seen0[id];
      if (now - lm < MT_AGE_MIN * 60000) { st.young++; continue; }
      if (!full && old && old[0] === key) {
        seen1[id] = old; st.same++;
        if (wantStale && old[1] === 'p' && now - lm > MT_STALE_H * 3600000 && th.isUnread()) stale.push(mt_staleLine_(th));
        continue;
      }
      var d = mt_classify_(th);
      if (!d) { seen1[id] = [key, '']; continue; }
      st[d.k]++;
      if (dry) { plan.push(d.k + ' · ' + d.lab.join('+') + ' · ' + String(th.getFirstMessageSubject() || '').slice(0, 60)); continue; }
      var has = mt_has_(th);
      d.lab.forEach(function (n) { if (!has[n]) { th.addLabel(mt_lab_(L, n)); st.lab++; } });
      if (d.read) th.markRead();
      if (d.arch) th.moveToArchive();
      else seen1[id] = [key, d.k === 'people' ? 'p' : d.k.charAt(0)];
      if (wantStale && d.k === 'people' && now - lm > MT_STALE_H * 3600000 && th.isUnread()) stale.push(mt_staleLine_(th));
    } catch (e) { st.err++; console.log('mt: ' + e); }
  }
  st.ms = Date.now() - t0;
  if (dry) return { st: st, plan: plan };
  for (var j = i; j < TH.length; j++) { try { var idj = String(TH[j].getId()); if (seen0[idj]) seen1[idj] = seen0[idj]; } catch (e3) { } }
  try {
    var sv = JSON.stringify(seen1); if (sv !== JSON.stringify(mem)) P.setProperty(MT_SEEN, sv);
    if (night && i >= TH.length) P.setProperty('mt_full_day', day);
    var lg = JSON.parse(P.getProperty('mt_log') || '[]');
    lg.push(st); P.setProperty('mt_log', JSON.stringify(lg.slice(-30)));
  } catch (e2) { console.log('mt log: ' + e2); }
  mt_stale_(stale);
  return st;
}
function mt_stale_(stale) {
  if (!stale.length) return;
  var dow = Number(mt_msk_('u')), hh = Number(mt_msk_('H')), day = mt_msk_('yyyy-MM-dd');
  if (dow > 5 || hh < 12 || hh >= 15) return;
  var p = PropertiesService.getScriptProperties(); if (p.getProperty('mt_stale_day') === day) return;
  var txt = '⚠️ <b>Сбой разбора почты 1c@</b>: ' + stale.length + ' ' + (stale.length % 10 === 1 && stale.length % 100 !== 11 ? 'письмо' : 'писем') +
    ' людей во «Входящих» не разобраны дольше суток.\n<i>Разбор Claude по расписанию не идёт — проверить облачные задания почты.</i>';
  try {
    if (typeof ITM_TO === 'undefined') return;
    var msg = { chat_id: ITM_TO, text: txt, parse_mode: 'HTML', disable_web_page_preview: true };
    var queued = typeof gatePush_ === 'function' && p.getProperty('gate_off') !== '1' && gatePush_({ t: Date.now(), m: 'sendMessage', p: msg });
    if (queued || (typeof tgMsg_ === 'function' && tgMsg_(ITM_TO, txt) !== false)) p.setProperty('mt_stale_day', day);
  } catch (e) { console.log('mt stale: ' + e); }
}
function mt_tick() { gsrOnly_(); /* 10.12.2026 ревью TG-4: не со страницы (google.script.run) */
  var c = CacheService.getScriptCache(); if (c.get('mt_tick')) return null;
  c.put('mt_tick', '1', MT_EVERY_MIN * 60);
  return mt_run(false);
}
