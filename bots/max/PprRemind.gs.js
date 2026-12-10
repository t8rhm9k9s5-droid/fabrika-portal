var PPR_DIR = 'ppr', PPR_STATE_FILE = 'remind.json';
var PPR_SHEET_DEF = 'REDACTED_ID_5';
var PPR_REMIND_DEF = 'on';
var PPR_URL = 'https://techfabrikant.ru/ppr.html', PPR_BOT_LINK = 'https://max.ru/example1';
var PPR_FROM = 14 * 60, PPR_TO = 16 * 60, PPR_LINES = 12, PPR_BACK_DAYS = 62;
var PPR_RESP_DEF = { all: { name: 'Сотрудник81 Ю. В.', greet: 'Имя14 Отчество36', uid: '900000084', mail: 'user64@example.org' } };
var PPR_PS = 'P. S. Такие напоминания удобнее получать в MAX: подключите бота «Фабрикант» по ссылке ' + PPR_BOT_LINK +
  ' (кнопка «Начать») — тогда они будут приходить сообщением бота, а не письмом.';
  var PPR_START = '2026-12-10';
  var PPR_HOL = {}, PPR_WSAT = {};
  ('2026-01-01 2026-01-02 2026-01-05 2026-01-06 2026-01-07 2026-01-08 2026-01-09 2026-02-23 2026-03-09 2026-05-01 2026-05-11 2026-06-12 2026-11-04 2026-12-31 2027-01-01 2027-01-04 2027-01-05 2027-01-06 2027-01-07 2027-01-08 2027-02-22 2027-02-23 2027-03-08 2027-05-03 2027-05-10 2027-06-14 2027-11-04 2027-11-05 2027-12-31')
    .split(' ').forEach(function (d) { PPR_HOL[d] = 1; });
  PPR_WSAT['2027-02-20'] = 1;   // 10.12.2026 W3: список выходных выше = эталон hub.js (29 дат); рабочая суббота 20.02.2027 (перенос с 22.02)
  function pprPad(x) { return (x < 10 ? '0' : '') + x; }
  function pprHk(s) { var x = 0x811c9dc5; for (var i = 0; i < s.length; i++) { x ^= s.charCodeAt(i); x = Math.imul(x, 900000005) >>> 0; } return x.toString(36); }
  function pprKP(r) { return pprHk('p|' + r[0] + '|' + r[1] + '|' + r[2]); }
  function pprKE(e) { return pprHk('e|' + e[0]); }
  function pprIsPlan(r) { return !/[SDW]/.test(r[7] || ''); }
  function pprWorkdays(y, m) {
    var out = [], n = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    for (var d = 1; d <= n; d++) {
      var s = y + '-' + pprPad(m + 1) + '-' + pprPad(d), wd = new Date(Date.UTC(y, m, d)).getUTCDay();
      if ((wd > 0 && wd < 6 && !PPR_HOL[s]) || PPR_WSAT[s]) out.push(s);
    }
    return out;
  }
  function pprPlan(D, y, m) {
    var W = pprWorkdays(y, m), N = W.length, items = [], by = {}, G = {}, gn = 0, en = 0, out = [];
    if (!N) return out;
    (D.rows || []).forEach(function (r) {
      if (!pprIsPlan(r) || !(r[4][m] > 0)) return;
      var g = r[0] + '|' + r[1], k = pprKP(r), x = by[k];
      if (!(g in G)) G[g] = gn++;
      if (!x) { x = by[k] = { t: 'p', k: k, g: G[g], n: 0, s: r[0], e: r[1], a: r[2], r: r[6] || '', h: r[5] || 0 }; items.push(x); }
      x.n += r[4][m];
    });
    (D.el || []).forEach(function (e) {
      var p = e[4][m]; if (!p) return;
      var k = pprKE(e), x = by[k];
      if (!x) { x = by[k] = { t: 'e', k: k, g: en++, n: 0, s: 'Электрооборудование', e: e[0], a: p[0] === 'Т' ? 'Текущий ремонт' : p[0] === 'К' ? 'Капитальный ремонт' : 'Осмотр', r: 'Электрослужба', h: p[1] || 0 }; items.push(x); }
      x.n += 1;
    });
    var pm = y + '-' + pprPad(m + 1), grp = { p: [], e: [] };
    items.forEach(function (x, oi) { x.o = oi; var L = grp[x.t]; (L[x.g] = L[x.g] || []).push(x); });
    function at(f, j, n) { return Math.min(N - 1, Math.floor((j + f) * N / n)); }
    ['p', 'e'].forEach(function (t) {
      var load = W.map(function () { return 0; });
      grp[t].forEach(function (L) {
        var best = null;
        for (var c = 0; c < N; c++) {
          var f = (c + 0.5) / N, add = {};
          L.forEach(function (x) { for (var j = 0; j < x.n; j++) { var i = at(f, j, x.n); add[i] = (add[i] || 0) + 1; } });
          var mx = 0, sq = 0; Object.keys(add).forEach(function (i) { var v = load[i] + add[i]; if (v > mx) mx = v; sq += v * v - load[i] * load[i]; });
          if (!best || mx < best.mx || (mx === best.mx && sq < best.sq)) best = { f: f, mx: mx, sq: sq };
        }
        L.forEach(function (x) {
          for (var j = 0; j < x.n; j++) {
            var i = at(best.f, j, x.n); load[i]++;
            out.push({ id: pm + '|' + x.k + '|' + (j + 1), d: W[i], j: j + 1, n: x.n, t: x.t, k: x.k, s: x.s, e: x.e, a: x.a, r: x.r, h: x.h, o: x.o });
          }
        });
      });
    });
    out.sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : a.o - b.o; });
    var pre = {};
    out.forEach(function (o) { if (o.d < PPR_START) { pre[o.k] = (pre[o.k] || 0) + 1; o.q = 0; } else o.q = o.j - (pre[o.k] || 0); });
    return out;
  }
  function pprIndex(rows) {
    var I = {};
    (rows || []).slice().sort(function (a, b) { return String(a.d) < String(b.d) ? -1 : String(a.d) > String(b.d) ? 1 : 0; }).forEach(function (r) {
      var pm = r.pm || String(r.d || '').slice(0, 7), P = I[pm] || (I[pm] = {});
      (r.k || []).forEach(function (k) { (P[k] = P[k] || []).push(r); });
    });
    return I;
  }
  function pprState(o, I, today) {
    var recs = ((I || {})[o.d.slice(0, 7)] || {})[o.k] || [], q = o.q == null ? o.j : o.q;
    if (o.d < PPR_START) return recs.length >= o.j ? { s: 'done', r: recs[o.j - 1] } : { s: 'pre' };
    if (q > 0 && recs.length >= q) return { s: 'done', r: recs[q - 1] };
    if (o.d < today) return { s: 'late' };
    return { s: o.d === today ? 'today' : 'plan' };
  }
function ppr_props_() { return PropertiesService.getScriptProperties(); }
function ppr_mode_() { var m = String(ppr_props_().getProperty('PPR_REMIND') || PPR_REMIND_DEF).trim().toLowerCase(); return /^(on|dry|off)$/.test(m) ? m : 'dry'; }
function ppr_respCfg_() {
  var R = JSON.parse(JSON.stringify(PPR_RESP_DEF));
  try { var x = JSON.parse(ppr_props_().getProperty('PPR_RESP') || '{}'); Object.keys(x || {}).forEach(function (k) { R[k] = x[k]; }); } catch (e) { ppr_log_('PPR_RESP — не JSON, беру Сотрудник81 на всё'); }
  return R;
}
function ppr_who_(o, R) { if (o.t === 'e' && R.el) return R.el; if (R.roles && R.roles[o.r]) return R.roles[o.r]; return R.all; }
// 29.11.2026 (агент boty): график ППР хранится сжатым (PPR_DATA_GZ в PprPlanData.gs) — разжимаем один раз за запуск; старое PPR_DATA тоже понимаем
var PPR_DATA_MEM = null;
function ppr_data_() {
  if (PPR_DATA_MEM) return PPR_DATA_MEM;
  if (typeof PPR_DATA !== 'undefined' && PPR_DATA) return (PPR_DATA_MEM = PPR_DATA);
  if (typeof PPR_DATA_GZ === 'undefined' || !PPR_DATA_GZ) return null;
  try { PPR_DATA_MEM = JSON.parse(Utilities.ungzip(Utilities.newBlob(Utilities.base64Decode(PPR_DATA_GZ), 'application/x-gzip', 'ppr.json.gz')).getDataAsString('UTF-8')); }
  catch (e) { PPR_DATA_MEM = null; ppr_log_('график ППР не разжат: ' + e); }
  return PPR_DATA_MEM;
}
function ppr_log_(t) { try { if (typeof mx_log === 'function') mx_log('ppr', t); } catch (e) { } }
function ppr_ymd_(ms) { var t = new Date(ms + 3 * 3600e3); return t.getUTCFullYear() + '-' + pprPad(t.getUTCMonth() + 1) + '-' + pprPad(t.getUTCDate()); }
function ppr_ms_(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10), 9); }
function ppr_add_(s, n) { return ppr_ymd_(ppr_ms_(s) - 3 * 3600e3 + n * 864e5); }
function ppr_wd_(s) { return (new Date(ppr_ms_(s)).getUTCDay() + 6) % 7; }
function ppr_isWork_(s) { return pprWorkdays(+s.slice(0, 4), +s.slice(5, 7) - 1).indexOf(s) >= 0; }
function ppr_next_(s) { var d = s; for (var i = 0; i < 20; i++) { d = ppr_add_(d, 1); if (ppr_isWork_(d)) return d; } return d; }
function ppr_dm_(s) { return s.slice(8, 10) + '.' + s.slice(5, 7); }
function ppr_nf_(k, a, b, c) { var x = k % 10, y = k % 100; return y >= 11 && y <= 14 ? c : x === 1 ? a : x >= 2 && x <= 4 ? b : c; }
function ppr_works_(k) { return k + ' ' + ppr_nf_(k, 'работа', 'работы', 'работ'); }
function ppr_units_(k) { return k + ' ' + ppr_nf_(k, 'единица', 'единицы', 'единиц'); }
function ppr_h_(x) { return String(Math.round(x * 10) / 10).replace('.', ','); }
function ppr_esc_(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
var PPR_WD_IN = ['в понедельник', 'во вторник', 'в среду', 'в четверг', 'в пятницу', 'в субботу', 'в воскресенье'];
function ppr_journal_() {
  var id = ppr_props_().getProperty('PPR_SHEET_ID') || PPR_SHEET_DEF; if (!id) return { err: 'нет свойства PPR_SHEET_ID (та же таблица, что у журнала в Telegram-боте)' };
  var sh = SpreadsheetApp.openById(id).getSheetByName('ppr'); if (!sh) return { rows: [] };
  var n = sh.getLastRow(); if (n < 2) return { rows: [] };
  var take = Math.min(n - 1, 4000), v = sh.getRange(n - take + 1, 1, take, 15).getDisplayValues(), out = [];
  v.forEach(function (r) { if (!r[1] || r[14]) return; out.push({ d: String(r[2]).replace(/^'/, ''), pm: String(r[3]).replace(/^'/, ''), k: r[6] ? String(r[6]).split(',') : [] }); });
  return { rows: out };
}
function ppr_collect_(D, rows, today, next, st) {
  var I = pprIndex(rows), R = ppr_respCfg_(), by = {}, from = ppr_add_(today, -PPR_BACK_DAYS);
  if (from < PPR_START) from = PPR_START;
  var y = +from.slice(0, 4), m = +from.slice(5, 7) - 1, ly = +next.slice(0, 4), lm = +next.slice(5, 7) - 1;
  for (var g = 0; g < 24 && (y < ly || (y === ly && m <= lm)); g++) {
    pprPlan(D, y, m).forEach(function (o) {
      if (o.d < from || o.d > next) return;
      var x = pprState(o, I, today), p = ppr_who_(o, R) || {}, key = String(p.uid || p.mail || p.name || '?');
      var B = by[key] || (by[key] = { key: key, p: p, next: [], late: [], lateAll: 0 });
      if (o.d === next && o.d >= PPR_START && x.s !== 'done') B.next.push(o);
      if (x.s === 'late') { B.lateAll++; if (!(st.late || {})[o.id]) B.late.push(o); }
    });
    if (++m > 11) { m = 0; y++; }
  }
  return by;
}
function ppr_lines_(L, withDay) {
  var G = {}, order = [];
  L.forEach(function (o) { var k = (withDay ? o.d : '') + '|' + o.t + '|' + o.e; if (!G[k]) { G[k] = []; order.push(k); } G[k].push(o); });
  return order.map(function (k) {
    var g = G[k], roles = {}, h = 0; g.forEach(function (o) { if (o.r) roles[o.r] = 1; h += o.h || 0; });
    return { d: g[0].d, e: g[0].e, n: g.length, r: Object.keys(roles).join(', '), h: h };
  });
}
function ppr_msg_(B, today, next) {
  var p = B.p, hi = (p.greet || p.name || 'коллега') + ', добрый день', H = [], T = [], url = PPR_URL + '#m=' + (+next.slice(5, 7)) + '&d=' + next;
  function add(html, plain) { H.push(html); T.push(plain == null ? html.replace(/<[^>]+>/g, '') : plain); }
  add('<b>' + ppr_esc_(hi) + '!</b>', hi + '.');
  if (B.next.length) {
    var NL = ppr_lines_(B.next), when = (next === ppr_add_(today, 1) ? 'Завтра, ' + PPR_WD_IN[ppr_wd_(next)] : PPR_WD_IN[ppr_wd_(next)].charAt(0).toUpperCase() + PPR_WD_IN[ppr_wd_(next)].slice(1)) + ' ' + ppr_dm_(next);
    add('');
    add('🛠 ' + ppr_esc_(when) + ', по графику ППР — ' + ppr_units_(NL.length) + ' оборудования, ' + ppr_works_(B.next.length) + ':', when + ', по графику ППР — ' + ppr_units_(NL.length) + ' оборудования, ' + ppr_works_(B.next.length) + ':');
    NL.slice(0, PPR_LINES).forEach(function (l) { var s = '• ' + l.e + ' — ' + ppr_works_(l.n) + (l.r ? ' · ' + l.r : '') + (l.h ? ' · ' + ppr_h_(l.h) + ' ч' : ''); add(ppr_esc_(s), s); });
    if (NL.length > PPR_LINES) add('• и ещё ' + ppr_units_(NL.length - PPR_LINES) + ' — в календаре');
    add('Когда сделаете — отметьте, пожалуйста, в журнале ППР на портале: календарь сам покажет «выполнено».');
  }
  if (B.late.length) {
    var LL = ppr_lines_(B.late, true);
    add('');
    add('📝 Пока не отмечено в журнале — ' + ppr_works_(B.late.length) + ':');
    LL.slice(0, PPR_LINES).forEach(function (l) { var s = '• ' + ppr_dm_(l.d) + ' — ' + l.e + ' — ' + ppr_works_(l.n); add(ppr_esc_(s), s); });
    if (LL.length > PPR_LINES) add('• и ещё ' + ppr_units_(LL.length - PPR_LINES) + ' — в календаре');
    add('Если работы уже сделаны — достаточно внести запись, отметка поставится сама. Если что-то перенесли — напишите об этом в журнале, в примечании.');
    if (B.lateAll > B.late.length) add('Всего не отмечено с ' + ppr_dm_(PPR_START > ppr_add_(today, -PPR_BACK_DAYS) ? PPR_START : ppr_add_(today, -PPR_BACK_DAYS)) + ': ' + ppr_works_(B.lateAll) + '.');
  }
  add('');
  add('Календарь и журнал ППР: <a href="' + url + '">открыть на портале</a>. Спасибо!', 'Календарь и журнал ППР: ' + url + '\nСпасибо!');
  var subj = B.next.length ? 'ППР ' + (next === ppr_add_(today, 1) ? 'на завтра, ' : 'на ') + ppr_dm_(next) + ': ' + ppr_units_(ppr_lines_(B.next).length) + ' оборудования'
    : 'Журнал ППР: не отмечено ' + ppr_works_(B.late.length);
  return { html: H.join('\n'), plain: T.join('\n') + '\n\n— бот «Фабрикант» (портал «Фабрика»)\n\n' + PPR_PS, subj: subj,
    kb: { attachments: [{ type: 'inline_keyboard', payload: { buttons: [[{ type: 'link', text: '📅 Календарь ППР', url: url }]] } }] } };
}
function ppr_mail_(to, subj, text) {
  to = String(to || '').trim().toLowerCase();
  if (typeof tm_mailOk_ === 'function' ? !tm_mailOk_(to) : !/@fabrikant\.su$/.test(to)) return 'адрес не годится';
  if (typeof tm_cfgGet_ === 'function' && String(tm_cfgGet_('mail_on', '1')) !== '1') return 'почта бота выключена (mail_on)';
  if (typeof tm_quiet_ === 'function' && tm_quiet_(Date.now())) return 'тихие часы';
  try {
    if (MailApp.getRemainingDailyQuota() < 5) return 'квота писем исчерпана';
    MailApp.sendEmail({ to: to, replyTo: 'user1@example.org', name: 'Фабрикант — бот', subject: String(subj).slice(0, 200), body: String(text) });
    return 'ok';
  } catch (e) { return 'ошибка: ' + String(e && e.message || e).slice(0, 120); }
}
function ppr_deliver_(B, msg) {
  var p = B.p, why = '';
  var rule = p.uid && typeof mx_dmRules_ === 'function' ? mx_dmRules_(p.uid, p.name, { remind: true }) : null;   // 10.12.2026 ревью: тихие часы, запрет по списку, руководство — ни в MAX, ни письмом
  if (rule) return { via: 'none', why: 'правило: ' + rule };
  if (p.uid) {
    var gate = typeof mx_dmGate_ === 'function' ? mx_dmGate_(p.uid, p.name) : null;
    if (!gate) {
      var r = mx_sendUser(Number(p.uid), msg.html, msg.kb);
      if (ok_(r[0])) return { via: 'max' };
      r = mx_sendUser(Number(p.uid), msg.html.replace(/<[^>]+>/g, ''), { format: null, attachments: msg.kb.attachments });
      if (ok_(r[0])) return { via: 'max' };
      why = 'MAX не принял: ' + r[0];
    } else why = gate;
  } else why = 'нет MAX id';
  if (!p.mail) return { via: 'none', why: why + '; почты нет' };
  var m = ppr_mail_(p.mail, msg.subj, msg.plain);
  return m === 'ok' ? { via: 'mail', why: why } : { via: 'err', why: why + '; письмо: ' + m };
}
function ppr_run_(opt) {
  opt = opt || {};
  var mode = opt.dry ? 'dry' : ppr_mode_(); if (mode === 'off') return { ok: true, mode: 'off' };
  var today = opt.at || ppr_ymd_(Date.now()), next = ppr_next_(today);
  var J = opt.rows ? { rows: opt.rows } : ppr_journal_();
  if (J.err) { ppr_log_('журнал не прочитан: ' + J.err); return { ok: false, error: J.err }; }
  var D = opt.data || ppr_data_(); if (!D) return { ok: false, error: 'нет графика (PprPlanData.gs)' };
  var st = jget_(PPR_DIR, PPR_STATE_FILE, null) || {}; st.late = st.late || {}; st.days = st.days || {}; st.dry = st.dry || [];
  var by = ppr_collect_(D, J.rows, today, next, st), out = [], marks = {}, sent = {};
  Object.keys(by).forEach(function (k) {
    var B = by[k]; if (!B.next.length && !B.late.length) return;
    if ((st.days[today] || {})[k] && !opt.force && mode === 'on') { out.push({ who: B.p.name, via: 'уже было сегодня' }); return; }
    var msg = ppr_msg_(B, today, next), res;
    if (mode === 'dry') res = { via: 'dry' };
    else res = ppr_deliver_(B, msg);
    out.push({ who: B.p.name, via: res.via, why: res.why || '', next: B.next.length, late: B.late.length, lateAll: B.lateAll, subj: msg.subj, text: msg.plain });
    if (res.via === 'max' || res.via === 'mail') { sent[k] = res.via; B.late.forEach(function (o) { marks[o.id] = today; }); }
  });
  if (!opt.noSave) jrmw_(PPR_DIR, PPR_STATE_FILE, null, function (cur) {
    cur = cur || {}; cur.late = cur.late || {}; cur.days = cur.days || {}; cur.dry = cur.dry || [];
    Object.keys(marks).forEach(function (id) { cur.late[id] = marks[id]; });
    if (Object.keys(sent).length) { cur.days[today] = cur.days[today] || {}; Object.keys(sent).forEach(function (k) { cur.days[today][k] = sent[k]; }); }
    if (mode === 'dry') out.forEach(function (x) { cur.dry.push({ t: today, who: x.who, subj: x.subj, text: String(x.text || '').slice(0, 3000) }); });
    var lim = ppr_add_(today, -120);
    Object.keys(cur.late).forEach(function (id) { if (cur.late[id] < lim) delete cur.late[id]; });
    Object.keys(cur.days).forEach(function (d) { if (d < lim) delete cur.days[d]; });
    cur.dry = cur.dry.slice(-20); cur.last = { t: today, mode: mode, n: out.length };
    return cur;
  });
  ppr_log_('ППР ' + today + ' (' + mode + '): ' + out.map(function (x) { return x.who + ' — ' + x.via + (x.why ? ' (' + x.why + ')' : ''); }).join('; '));
  return { ok: true, mode: mode, today: today, next: next, out: out };
}
function ppr_tick_(ctx) { var r = ppr_run_({}); return r.ok ? (r.mode + ': ' + (r.out || []).map(function (x) { return x.via; }).join(',')) : 'ошибка: ' + r.error; }
function ppr_op_(q) { var dry = q.dry !== false; return ppr_run_({ at: /^\d{4}-\d{2}-\d{2}$/.test(String(q.at || '')) ? String(q.at) : '', dry: dry, force: !!q.force, noSave: dry && q.save !== true }); }
