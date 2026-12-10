var TM_SUB = 'tm';
var TM_POLLS_SUB = 'polls';
var TM_ITM = 'user4@example.org';
var TM_KOM_CID = '-900000083';
var TM_KOM_RE = /коммерческ/i;
var TM_OWNER_RE = /^\s*Сотрудник33(?![а-яё])/i;
var TM_HOLIDAYS = ['2026-01-01', '2026-01-02', '2026-01-05', '2026-01-06', '2026-01-07', '2026-01-08', '2026-01-09', '2026-02-23', '2026-03-09', '2026-05-01', '2026-05-11', '2026-06-12', '2026-11-04', '2026-12-31', '2027-01-01', '2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-02-22', '2027-02-23', '2027-03-08', '2027-05-03', '2027-05-10', '2027-06-14', '2027-11-04', '2027-11-05', '2027-12-31'];   // 10.12.2026 W3: календарь = эталон (hub.js / mx_ctl.py), 29 дат
var TM_WORKSAT = ['2027-02-20'];   // рабочая суббота (перенос с 22.02.2027)
var TM_QUIET_FROM = 19, TM_QUIET_TO = 7;
var TM_BUDGET = { minute: 90000, five: 280000 };
var TM_HIST_DAYS = 60;
var TM_SHEETS = {
  tm_settings: ['k', 'v', 'note'],
  tm_sent:     ['id', 't', 'kind', 'to', 'mid', 'job'],
  tm_runs:     ['job', 'key', 't', 'res'],
  tm_mail_log: ['id', 't', 'from', 'subj', 'status']
};
var TM_CORE = { chat: 'mx_tmSendChat', user: 'mx_tmSendUser', 'delete': 'mx_tmDelete', members: 'mx_tmMembers', queue: 'mx_tmQueue' };
var TM_OWNER_BIN_RE = /^(ua|grp|mq|diag|rem|poll|gl|mo|grpp|mxsurvey)\.bin$|^exp_/;
var TM_MEM = { files: {}, cfg: null, cfgT: 0, triggers: null, groups: null };
var TM_QUOTA_DAY_MS = 3.5 * 3600e3;
function tm_props_() { return PropertiesService.getScriptProperties(); }
function tm_on_() { return String(tm_props_().getProperty('MODE') || '').trim().toLowerCase() === 'google'; }
function tm_log_(k, msg) { logRow_('tm:' + k, msg); }
function tm_err_(e) { return String(e && e.message || e).slice(0, 200); }
function tm_msk_(d) {
  var t = new Date((d instanceof Date ? d : new Date(d)).getTime() + 3 * 3600e3);
  var z = function (n) { return (n < 10 ? '0' : '') + n; };
  return { date: t.getUTCFullYear() + '-' + z(t.getUTCMonth() + 1) + '-' + z(t.getUTCDate()), h: t.getUTCHours(), m: t.getUTCMinutes(),
           hm: z(t.getUTCHours()) + ':' + z(t.getUTCMinutes()), wd: (t.getUTCDay() + 6) % 7, ms: (d instanceof Date ? d : new Date(d)).getTime(),
           iso: t.getUTCFullYear() + '-' + z(t.getUTCMonth() + 1) + '-' + z(t.getUTCDate()) + 'T' + z(t.getUTCHours()) + ':' + z(t.getUTCMinutes()) };
}
function tm_dateMs_(s) { var p = String(s).slice(0, 10).split('-'); return Date.UTC(+p[0], +p[1] - 1, +p[2]) - 3 * 3600e3; }
function tm_dateOf_(ms) { return tm_msk_(ms).date; }
function tm_addDays_(s, n) { return tm_dateOf_(tm_dateMs_(s) + n * 864e5 + 3600e3); }
function tm_wd_(s) { return tm_msk_(tm_dateMs_(s) + 3600e3).wd; }
function tm_ddmm_(s) { s = String(s || ''); return s.slice(8, 10) + '.' + s.slice(5, 7); }
function tm_dmy_(s) { s = String(s || ''); return s.slice(8, 10) + '.' + s.slice(5, 7) + '.' + s.slice(0, 4); }
function tm_hmMin_(s, def) { var m = /^(\d{1,2}):(\d{2})$/.exec(String(s || '').trim()); return m ? (+m[1]) * 60 + (+m[2]) : def; }
function tm_isoMs_(s) { return tm_dateMs_(s) + tm_hmMin_(String(s || '').slice(11, 16), 0) * 60000; }
function tm_minOf_(msk) { return msk.h * 60 + msk.m; }
function tm_holidays_() {
  var extra = String(tm_cfgGet_('holidays', '') || '').split(/[,\s;]+/).filter(Boolean);
  return TM_HOLIDAYS.concat(extra);
}
function tm_workdayForced_(d) {
  try {
    if (typeof au_mode_ === 'function' && !au_mode_()) return false;
    if (typeof au_settings_ === 'function') { var S = au_settings_(); return !!(S && S.workday && S.workday[d]); }
    if (typeof au_isWorkday_ === 'function' && tm_wd_(d) >= 5) return !!au_isWorkday_(d);
  } catch (e) { tm_log_('calendar', tm_err_(e)); }
  return false;
}
function tm_isHoliday_(s) {
  var d = String(s).slice(0, 10);
  if (tm_workdayForced_(d)) return false;
  if (typeof au_isHoliday === 'function') { try { if (au_isHoliday(tm_dateMs_(d) + 12 * 3600e3)) return true; } catch (e) { } }
  return tm_holidays_().indexOf(d) >= 0;
}
function tm_workday_(s) { var d = String(s).slice(0, 10); if (tm_workdayForced_(d)) return true; if (TM_WORKSAT.indexOf(d) >= 0) return true; return tm_wd_(d) < 5 && !tm_isHoliday_(d); }
function tm_nextWorkday_(s) { var d = s; for (var i = 0; i < 20 && !tm_workday_(d); i++) d = tm_addDays_(d, 1); return d; }
function tm_wdBetween_(d0, d1) { var n = 0, d = d0; while (d < d1) { d = tm_addDays_(d, 1); if (tm_workday_(d)) n++; } return n; }
function tm_quiet_(now) {
  var ms = now instanceof Date ? now.getTime() : (now || Date.now());
  var k = tm_msk_(ms);
  return k.h >= TM_QUIET_FROM || k.h < TM_QUIET_TO || tm_isHoliday_(k.date);
}
function tm_daysRu_(n) { n = Number(n) || 0; var a = n % 10, b = n % 100; return n + ' ' + (a === 1 && b !== 11 ? 'день' : a >= 2 && a <= 4 && !(b >= 12 && b <= 14) ? 'дня' : 'дней'); }
function tm_daysGen_(n) { n = Number(n) || 0; return n + ' ' + (n % 10 === 1 && n % 100 !== 11 ? 'дня' : 'дней'); }
function tm_sheet_(name) {
  var s = ss_(), sh = s.getSheetByName(name);
  if (!sh) { sh = s.insertSheet(name); sh.appendRow(TM_SHEETS[name] || ['k', 'v']); }
  return sh;
}
function tm_cell_(v) { return cell_(v); }
function tm_findRow_(name, key) {
  var sh = tm_sheet_(name), n = Math.max(sh.getLastRow(), 1);
  var f = sh.getRange(1, 1, n, 1).createTextFinder(String(key)).matchEntireCell(true).findNext();
  if (!f || f.getRow() === 1) return null;
  var r = f.getRow(); return { row: r, vals: sh.getRange(r, 1, 1, sh.getLastColumn()).getValues()[0] };
}
var TM_DEFAULTS = [
  ['owner_uid', '', 'id владельца бота в MAX (иначе — свойство OWNER_UID или импорт config.json)'],
  ['bot_uid', '', 'id самого бота в MAX (сообщения бота не разбираются)'],
  ['kom_cid', TM_KOM_CID, 'chat_id группы «Коммерческий отдел» (иначе ищется по названию в листе groups)'],
  ['holidays', '', 'дополнительные нерабочие дни, через запятую: ГГГГ-ММ-ДД (производственный календарь; базовый список — в коде)'],
  ['remind_groups', 'all', 'напоминания о вопросах без ответа: all — все группы бота, kom — только «Коммерческий отдел»'],
  ['mail_on', '1', '1 — письма людям от 1c@ (ответ на 1c@; 28.11: itm@ в копию не ставим (слово Т. В.)); 0 — писем нет, только записи dry в состоянии'],
  ['mail_cmd_from', 'user4@example.org, user8@example.org, user65@example.org', 'чьи письма на 1c@ — команды (push к Claude); подлинность — dkim/spf/dmarc pass'],
  ['mail_cmd_subjects', '^(?:(?:re|fw|fwd|отв)\\s*:\\s*)*Фабрика\\s*:\\s*(?:команда|голос|промт|документ|заявка)', 'темы писем-команд (регулярное выражение) — для всех из mail_cmd_from'],
  ['mail_cmd_any', 'user4@example.org, user8@example.org', 'чьи письма на 1c@ — команды с любой темой (кроме пересланных и отчётов), как было на хостинге'],
  ['poll', '', 'JSON: настройки опросов поверх встроенных (on, morning, morning_due, evening, evening_due, executors, ban, heads, …)'],
  ['leaders', '', 'JSON-список руководителей поверх встроенного (fio, mail[], names[], uids[], unique_surname)'],
  ['ctl_manual', '[]', 'JSON: свои контрольные точки [{id, what, due, who, uid, recur, done}] — как ctl_manual.json на хостинге'],
  ['export_jobs', '[]', 'JSON: выгрузки переписки групп [{id, g (регулярка по названию), from, to}] — каждая один раз'],
  ['sales', '', 'JSON: контроль sales@ поверх встроенного (on, hours, second, to, owner, digest_at)'],
  ['org', '', 'JSON: почта → [ФИО, должность, отдел] поверх встроенной оргструктуры'],
  ['staff_heads', '', 'JSON: отдел → [имя, почта] руководителей для вопросов проверки штата (поверх встроенного)']
];
function tm_cfg_() {
  if (TM_MEM.cfg && Date.now() - TM_MEM.cfgT < 60000) return TM_MEM.cfg;
  var sh = tm_sheet_('tm_settings'), n = sh.getLastRow(), o = {}, has = {};
  if (n > 1) sh.getRange(2, 1, n - 1, 2).getValues().forEach(function (r) { if (r[0] !== '') { has[String(r[0])] = 1; o[String(r[0])] = r[1] == null ? '' : String(r[1]); } });
  TM_DEFAULTS.forEach(function (r) { if (!has[r[0]]) { sh.appendRow(r); if (!(r[0] in o)) o[r[0]] = r[1]; } });
  TM_MEM.cfg = o; TM_MEM.cfgT = Date.now();
  return o;
}
function tm_cfgGet_(k, def) { var o = tm_cfg_(), v = o[k]; return v == null || v === '' ? def : v; }
function tm_def_(k) { for (var i = 0; i < TM_DEFAULTS.length; i++) if (TM_DEFAULTS[i][0] === k) return TM_DEFAULTS[i][1]; return ''; }
function tm_cfgJson_(k, def) {
  var v = tm_cfgGet_(k, '');
  if (!v) return def;
  try { var j = JSON.parse(v); return j == null ? def : j; } catch (e) { tm_log_('cfg', 'настройка ' + k + ': не JSON'); return def; }
}
function tm_ownerUid_() {
  var v = tm_cfgGet_('owner_uid', '') || tm_props_().getProperty('OWNER_UID') || '';
  return String(v || '').trim();
}
function tm_botUid_() { return String(tm_cfgGet_('bot_uid', '') || '').trim(); }
function tm_bool_(v) { return v === true || v === 1 || String(v) === '1' || String(v).toLowerCase() === 'true'; }
function tm_groups_() {
  if (TM_MEM.groups) return TM_MEM.groups;
  var out = {};
  try {
    var sh = sheet_('groups'), n = sh.getLastRow();
    if (n >= 2) sh.getRange(2, 1, n - 1, 5).getValues().forEach(function (r) {
      var cid = String(r[0] || ''); if (!cid) return;
      out[cid] = { title: String(r[1] || ''), on: tm_bool_(r[2]), appr: tm_bool_(r[3]), channel: tm_bool_(r[4]) };
    });
  } catch (e) { tm_log_('groups', tm_err_(e)); return out; }
  TM_MEM.groups = out; return out;
}
function tm_chatOk_(cid) { var g = tm_groups_()[String(cid)]; return !!g && g.appr && g.on && !g.channel; }
function tm_komCid_() {
  var c = String(tm_cfgGet_('kom_cid', '') || '').trim(); if (c) return c;
  var G = tm_groups_(), k = Object.keys(G).filter(function (x) { return TM_KOM_RE.test(G[x].title); });
  return k.length ? k[0] : TM_KOM_CID;
}
function tm_groupTitle_(cid) { var G = tm_groups_(); return (G[cid] && G[cid].title) || (cid === TM_KOM_CID ? 'Коммерческий отдел' : 'группа ' + cid); }
var TM_LEADERS_DEF = [
  { fio: 'Сотрудник20 Сотрудник33 Отчество1', mail: ['user4@example.org', 'user3@example.org'], names: ['Сотрудник33 М', 'Сотрудник33 Сотрудник20', 'Сотрудник20 Сотрудник33', 'Сотрудник33 Отчество1'], unique_surname: false, owner: true },
  { fio: 'Сотрудник13 Сотрудник89 Отчество29', mail: ['user50@example.org'], names: ['Сотрудник89 Сотрудник13', 'Сотрудник13 Сотрудник89', 'Сотрудник89 Отчество29'], unique_surname: true },
  { fio: 'Сотрудник7 Сотрудник10 Отчество23', mail: ['user44@example.org'], names: ['Сотрудник10 Сотрудник7', 'Сотрудник7 Сотрудник10', 'Сотрудник10 Отчество23'], unique_surname: true },
  { fio: 'Сотрудник28 Сотрудник37 Отчество1', mail: ['user46@example.org'], names: ['Сотрудник37 Сотрудник28', 'Сотрудник28 Сотрудник37', 'Сотрудник37 Отчество1'], unique_surname: false },
  { fio: 'Сотрудник12 Сотрудник54 Отчество14', mail: ['user23@example.org'], names: ['Сотрудник12 Ю. А.', 'Сотрудник54 Сотрудник12', 'Сотрудник12 Сотрудник54'], unique_surname: true },
  { fio: 'Сотрудник8 Сотрудник11 Отчество13', mail: ['user17@example.org'], names: ['Сотрудник11 Сотрудник8', 'Сотрудник8 Сотрудник11', 'Сотрудник8 К. В.'], unique_surname: true },
  { fio: 'Сотрудник4 Сотрудник10', mail: [], uids: ['900000093'], names: ['Сотрудник10 Сотрудник4', 'Сотрудник4 Сотрудник10', 'Сотрудник4 М.'], unique_surname: true },   // 10.12.2026 (аудит, решение Т. В.): Сотрудник4 — руководство, напоминаний нет
  { fio: 'Сотрудник20 Сотрудник63 Отчество21', mail: ['user6@example.org'], names: ['Сотрудник20 А. А.', 'Сотрудник20 Сотрудник63', 'Сотрудник63 Сотрудник20'], unique_surname: false }
];
function tm_n_(s) { return String(s == null ? '' : s).toLowerCase().replace(/ё/g, 'е').replace(/[^0-9a-zа-я]+/g, ' ').trim(); }
function tm_stem_(w) {
  w = tm_n_(w);
  if (/(ский|ская|цкий|цкая)$/.test(w)) return w.slice(0, -2);
  if (/(ова|ева|ина)$/.test(w)) return w.slice(0, -1);
  if (w.length > 5 && /[аяйь]$/.test(w)) return w.slice(0, -1);
  return w;
}
var TM_LEADERS_CACHE = null;
function tm_leaders_() {
  if (TM_LEADERS_CACHE) return TM_LEADERS_CACHE;
  var raw = tm_cfgJson_('leaders', null);
  var list = (Array.isArray(raw) && raw.length ? raw : TM_LEADERS_DEF).map(function (x) {
    var parts = tm_n_(x.fio).split(' ').filter(Boolean); if (parts.length < 2) return null;
    var sur = parts[0], first = parts[1], pat = parts[2] || '';
    return { fio: x.fio || '', sur: tm_stem_(sur), sur0: sur[0], first: first, first_st: tm_stem_(first), pat: pat, pat_st: tm_stem_(pat),
             mail: (x.mail || []).map(function (m) { return String(m).trim().toLowerCase(); }), uids: (x.uids || []).map(String),
             names: (x.names || []).map(tm_n_), unique: !!x.unique_surname, owner: !!x.owner };
  }).filter(Boolean);
  TM_LEADERS_CACHE = list; return list;
}
function tm_nameHit_(p, toks) {
  if (p.names.indexOf(toks.join(' ')) >= 0) return true;
  var words = toks.filter(function (t) { return t.length > 1; }), inits = toks.filter(function (t) { return t.length === 1; });
  var isSur = function (w) { return w.indexOf(p.sur) === 0; }, isFirst = function (w) { return w.indexOf(p.first_st) === 0; }, isPat = function (w) { return !!p.pat && w.indexOf(p.pat_st) === 0; };
  var hasSur = words.some(isSur), hasFirst = words.some(isFirst), hasPat = words.some(isPat);
  var other = words.filter(function (w) { return !(isSur(w) || isFirst(w) || isPat(w)); });
  if (hasSur) {
    if (hasFirst) return true;
    if (inits.length) return inits[0] === p.first[0] && (inits.length < 2 || !p.pat || inits[1] === p.pat[0]);
    if (other.length) return false;
    return p.unique;
  }
  if (hasFirst && hasPat && !other.length) return true;
  if (hasFirst && inits.length && !other.length) return inits[0] === p.sur0;
  return false;
}
function tm_isLeader_(name, uid, mail) {
  var u = uid == null ? '' : String(uid), own = tm_ownerUid_();
  var P = tm_leaders_();
  if (u && own && u === own) { var o = P.filter(function (p) { return p.owner; })[0]; return o ? o.fio : 'владелец'; }
  var ml = String(mail || '').trim().toLowerCase(), toks = name ? tm_n_(name).split(' ').filter(Boolean) : [];
  for (var i = 0; i < P.length; i++) {
    var p = P[i];
    if (u && p.uids.indexOf(u) >= 0) return p.fio;
    if (ml && p.mail.indexOf(ml) >= 0) return p.fio;
    if (toks.length && tm_nameHit_(p, toks)) return p.fio;
  }
  if (typeof au_isLeader === 'function') {
    try { if ((name && au_isLeader(name)) || (u && au_isLeader(u))) return 'руководство'; } catch (e) { tm_log_('leader', tm_err_(e)); }
  }
  return '';
}
function tm_leaderMails_() { var s = {}; tm_leaders_().forEach(function (p) { p.mail.forEach(function (m) { s[m] = 1; }); }); return s; }
function tm_load_(name, def) {
  if (Object.prototype.hasOwnProperty.call(TM_MEM.files, name)) return TM_MEM.files[name] == null ? def : TM_MEM.files[name];
  var v = jget_(TM_SUB, name, null); if (v == null) return def;
  TM_MEM.files[name] = v; return v;
}
function tm_save_(name, obj) { TM_MEM.files[name] = obj; var ok = !!jput_(TM_SUB, name, obj); if (!ok) tm_log_('state', 'файл ' + name + ' не записан'); return ok; }
function tm_memReset_() { TM_MEM.files = {}; TM_MEM.cfg = null; TM_MEM.triggers = null; TM_MEM.groups = null; }
function tm_sentMark_(id, kind, to, mid, job) {
  try { tm_sheet_('tm_sent').appendRow([tm_cell_(id), new Date(), tm_cell_(kind), tm_cell_(to), tm_cell_(mid || ''), tm_cell_(job || '')]); }
  catch (e) { tm_log_('sent', 'отметка ' + id + ' не записана: ' + tm_err_(e)); }
}
function tm_runKeyEq_(v, key) {
  key = String(key);
  if (v instanceof Date) {
    var tz = Session.getScriptTimeZone();
    return Utilities.formatDate(v, tz, 'yyyy-MM-dd') === key || Utilities.formatDate(v, tz, 'yyyy-MM-dd HH:mm') === key;
  }
  return String(v) === key;
}
function tm_runDone_(job, key) { var r = tm_findRow_('tm_runs', job); return !!r && tm_runKeyEq_(r.vals[1], key); }
function tm_runMark_(job, key, res) {
  try {
    var sh = tm_sheet_('tm_runs'), r = tm_findRow_('tm_runs', job), row = [tm_cell_(job), tm_cell_(key), new Date(), tm_cell_(String(res == null ? '' : res).slice(0, 300))];
    var rn = r ? r.row : sh.getLastRow() + 1;
    sh.getRange(rn, 2).setNumberFormat('@');
    sh.getRange(rn, 1, 1, 4).setValues([row]);
  } catch (e) { tm_log_('runs', 'отметка ' + job + ': ' + tm_err_(e)); }
}
function tm_global_() { return this; }
function tm_core_(kind) { var fn = TM_CORE[kind] ? tm_global_()[TM_CORE[kind]] : null; return typeof fn === 'function' ? fn : null; }
function tm_send_(kind, payload) {
  var p = payload || {};
  var g0 = kind === 'chat' ? tm_groups_()[String(p.cid)] : null;
  if (kind === 'chat' && !tm_chatOk_(p.cid) && !(p.ctl && g0 && !g0.channel)) return { ok: false, perm: true, err: 'группа ' + p.cid + ' выключена или её нет в листе groups — не шлём' };
  if (kind === 'user' && !p.answer) {   // 10.12.2026 ревью (правила Т. В.): любое личное от таймеров — тихие часы и выходные, запрет по списку, руководству без напоминаний; ответ человеку (answer) — можно
    var own0 = tm_ownerUid_(), u0 = String(p.uid || '');
    if (u0 && u0 !== own0) {
      var why0 = tm_quiet_(Date.now()) ? 'тихие часы 19:00–07:00 или выходной' : (typeof mx_dmRules_ === 'function' ? mx_dmRules_(u0, p.name || '', { remind: true }) : (tm_isLeader_(p.name || '', u0, null) ? 'руководство' : null));
      if (why0) { tm_log_('rule', 'личное ' + u0 + ' не отправлено — ' + why0); return { ok: false, perm: true, rule: true, err: 'правило: ' + why0 }; }
    }
  }
  var fn = tm_core_(kind);
  if (!fn) return { ok: false, stub: true, err: 'нет функции ядра ' + (TM_CORE[kind] || kind) };
  var text = String(p.text || '').slice(0, 3990), r;
  try {
    if (kind === 'chat') r = fn(String(p.cid), text, { html: !!p.html, reply: p.reply ? String(p.reply) : '' });
    else if (kind === 'user') r = fn(String(p.uid), text, { html: !!p.html });
    else if (kind === 'delete') r = fn(String(p.mid));
    else if (kind === 'members') r = fn(String(p.cid));
    else r = fn(Number(p.limit) || 20, Number(p.budget) || undefined);
  } catch (e) { return { ok: false, err: tm_err_(e) }; }
  if (r == null) return { ok: false, err: 'ядро ничего не вернуло' };
  if (typeof r !== 'object') return { ok: !!r };
  if (kind === 'members') { var n = Object.keys(r.members || {}).length; return { ok: !!r.ok && n > 0, members: r.members || {}, n: n, err: r.err || (n ? '' : 'список участников пуст') }; }
  var out = { ok: !!r.ok, err: String(r.err || '') };
  if (r.mid != null) out.mid = String(r.mid); if (r.code != null) out.code = Number(r.code) || 0; if (r.n != null) out.n = Number(r.n) || 0;
  return out;
}
function tm_sendOnce_(id, kind, payload, job) {
  var was = tm_findRow_('tm_sent', id);
  if (was) return { ok: true, dup: true, mid: String(was.vals[4] == null ? '' : was.vals[4]) };
  var r = tm_send_(kind, payload);
  if (r.ok) tm_sentMark_(id, kind, kind === 'user' ? 'user' : String(payload.cid || ''), r.mid || '', job);
  return r;
}
function tm_h_(s) { return String(s == null ? '' : s).replace(/[&<>]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]; }); }
function tm_mask_(x) {
  x = String(x == null ? '' : x).replace(/(?<![\d.])\d{1,3}(\.\d{1,3}){3}(?![\d.])/g, '[IP]');
  x = x.replace(/[\w.+-]+@[\w-]+(\.[\w-]+)+/g, '[адрес]');
  return x.replace(/(\+7|(?<!\d)8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)/g, '[тел.]');
}
function tm_phoneMask_(x) { return String(x == null ? '' : x).replace(/(\+7|(?<!\d)8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}(?!\d)/g, '[тел.]'); }
function tm_sha12_(s) { return Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, Utilities.newBlob(String(s)).getBytes()).map(function (b) { return ('0' + (b & 255).toString(16)).slice(-2); }).join('').slice(0, 12); }
function tm_keyFor_(name) {
  if (TM_OWNER_BIN_RE.test(String(name))) return 'owner';
  var v = Number(tm_props_().getProperty('live_ver') || 1) || 1;
  return v <= 1 ? 'live1' : 'live:' + v;
}
function tm_publish_(name, obj) {
  if (typeof bf_write !== 'function' || typeof bf_seal !== 'function') { tm_log_('publish', name + ': нет bf_seal/bf_write (общий модуль KbFind.gs)'); return false; }
  var which = tm_keyFor_(name), packed;
  try { packed = bf_seal(JSON.stringify(obj), which); }
  catch (e) {
    tm_log_('publish', name + ': ключ ' + which + ' — ' + tm_err_(e));
    tm_alert_('key:' + which, 'Бот MAX (Google) не может записать для портала файл ' + name + ': нет ключа ' + which + ' (свойства скрипта BOT_KEY / K_CMD / live_ver). Файлы владельца ключом сайта не публикуются.');
    return false;
  }
  try { return !!bf_write(name, packed); } catch (e2) { tm_log_('publish', name + ': ' + tm_err_(e2)); return false; }
}
function tm_alert_(key, text) {
  var day = tm_msk_(Date.now()).date;
  if (tm_runDone_('alert:' + key, day)) return false;
  tm_runMark_('alert:' + key, day, String(text).slice(0, 120));
  var body = 'Бот MAX: техтревога (' + key + ')\n' + String(text) + '\nВремя МСК: ' + tm_msk_(Date.now()).iso.replace('T', ' ') + ' (не чаще раза в день по этой причине).';
  var mid = 'tmalert-' + String(key).replace(/[^\w-]/g, '_') + '-' + day, r = 'нет пути';
  try { if (typeof mx_tgOwner === 'function' && mx_tgOwner('⚠️ ' + tm_h_(body), [], { why: 'техтревога бота MAX', g: 'бот MAX', mid: mid })) r = 'tg'; } catch (e) { r = 'tg: ' + tm_err_(e); }
  if (r !== 'tg') {
    var own = tm_ownerUid_(), s = own ? tm_send_('user', { uid: own, text: '⚠️ ' + body }) : null;
    if (s && s.ok) { r = 'max'; tm_obClose_('tgowner:' + mid); }
  }
  tm_log_('alert', key + ': ' + r);
  return r === 'tg' || r === 'max';
}
function tm_bots_(name, def) {
  if (typeof bf_json !== 'function') return def;
  try { var v = bf_json(name); return v == null ? def : v; } catch (e) { return def; }
}
var TM_MAIL_DOMAINS = ['fabrikant.su', 'fabrikant.pro', 'techfabrikant.ru'];
var TM_MAIL_BAN = ['user35@example.org', 'user36@example.org', 'user66@example.org', 'user4@example.org'];
var TM_MAIL_BUH = /^(buh[a-z0-9._-]*|glav_buh|employee7)@fabrikant\.(su|pro)$/i;
var TM_MAIL_UNTIL = { 'user43@example.org': '2026-11-30', 'user37@example.org': '2026-11-30' };
function tm_mailOk_(a) {
  a = String(a || '').trim().toLowerCase(); var d = a.split('@').pop();
  if (TM_MAIL_BUH.test(a) || (TM_MAIL_UNTIL[a] && tm_msk_(Date.now()).date <= TM_MAIL_UNTIL[a])) return false;
  return TM_MAIL_DOMAINS.indexOf(d) >= 0 && TM_MAIL_BAN.indexOf(a) < 0;
}
function tm_mail_(to, cc, subject, text, ownerOnly) {
  to = (Array.isArray(to) ? to : [to]).map(function (a) { return String(a || '').trim().toLowerCase(); }).filter(Boolean);
  cc = (Array.isArray(cc) ? cc : (cc ? [cc] : [])).map(function (a) { return String(a || '').trim().toLowerCase(); }).filter(Boolean);
  var bad = to.concat(cc).filter(function (a) { return !tm_mailOk_(a); });
  if (bad.length) { tm_log_('mail', 'адресаты убраны (чужой домен или запрет): ' + bad.length); to = to.filter(tm_mailOk_); cc = cc.filter(tm_mailOk_); }
  if (!to.length) return 'err: нет адресата';
  if (String(tm_cfgGet_('mail_on', '1')) !== '1') return 'dry';
  if (!ownerOnly && tm_quiet_(Date.now())) return 'quiet';
  cc = cc.filter(function (a) { return to.indexOf(a) < 0; });
  try {
    if (MailApp.getRemainingDailyQuota() < 5) { tm_log_('mail', 'квота писем исчерпана'); return 'quota'; }
    var o = { to: to.join(','), replyTo: 'user1@example.org', name: 'Фабрикант — бот', subject: String(subject).slice(0, 200), body: String(text) };
    if (cc.length) o.cc = cc.join(',');
    MailApp.sendEmail(o);
    return 'ok';
  } catch (e) { tm_log_('mail', tm_err_(e)); return 'err: ' + tm_err_(e); }
}
function tm_normMsg_(u) {
  var m = u && u.message; if (!m) return null;
  var s = m.sender || {}, b = m.body || {}, lk = m.link || {}, rc = m.recipient || {};
  var cid = String(rc.chat_id || ''); if (!cid || String(rc.chat_type || '') === 'dialog') return null;
  var name = String(s.name || ((s.first_name || '') + ' ' + (s.last_name || '')).trim() || 'без имени');
  var out = { ts: Number(m.timestamp || u.timestamp || 0), mid: String(b.mid || ''), uid: s.user_id == null ? null : String(s.user_id), name: name.slice(0, 80),
              bot: !!s.is_bot, text: tm_phoneMask_(String(b.text || '')).slice(0, 4000), cid: cid, rmid: '', mentions: [] };
  (b.markup || []).forEach(function (x) { if (x && x.type === 'user_mention' && x.user_id) out.mentions.push(String(x.user_id)); });
  if (lk.type === 'reply') {
    out.rmid = String((lk.message || {}).mid || '');
    var rs = lk.sender || {};
    if (rs.user_id) { out.ruid = String(rs.user_id); out.rname = String(rs.name || ((rs.first_name || '') + ' ' + (rs.last_name || '')).trim() || '').slice(0, 80); }
  }
  if (lk.type === 'forward') {
    var fs = lk.sender || {};
    out.fwd = { from: String(fs.name || ((fs.first_name || '') + ' ' + (fs.last_name || '')).trim() || '').slice(0, 80), chat: lk.chat_id || null,
                text: tm_phoneMask_(String(((lk.message || {}).text) || '')).slice(0, 500) };
  }
  var att = b.attachments || [];
  if (att.length) out.att = att.map(function (a) { return String((a || {}).type || ''); }).slice(0, 10);
  return out;
}
function tm_cellMs_(v) { return v instanceof Date ? v.getTime() : (Number(new Date(v)) || 0); }
var TM_INGEST_PAGE = 400;
function tm_inBody_(v) {
  var s = String(v == null ? '' : v);
  if (typeof st_inBody === 'function') { try { var b = st_inBody(s); return b == null ? null : String(b); } catch (e) { return null; } }
  return s;
}
function tm_queueMsgs_(sinceMs, budgetMs) {
  var out = { msgs: [], lastT: 0, firstT: 0, more: false, rows: 0 }, t0 = Date.now();
  try {
    var sh = sheet_('max_in'), n = sh.getLastRow(); if (n < 2) return out;
    var hdr = sh.getRange(1, 1, 1, Math.max(8, sh.getLastColumn())).getValues()[0].map(String);
    var cT = (hdr.indexOf('t') + 1) || 2, cType = (hdr.indexOf('type') + 1) || 3, cBody = (hdr.indexOf('body') + 1) || 8, w = Math.max(cT, cType, cBody);
    var T = sh.getRange(2, cT, n - 1, 1).getValues(), first = -1;
    out.firstT = tm_cellMs_(T[0][0]);
    for (var i = 0; i < T.length; i++) { if (tm_cellMs_(T[i][0]) >= sinceMs) { first = i; break; } }
    if (first < 0) return out;
    for (var a = first; a < T.length; a += TM_INGEST_PAGE) {
      if (budgetMs && a > first && Date.now() - t0 > budgetMs) { out.more = true; break; }
      var k = Math.min(TM_INGEST_PAGE, T.length - a), V = sh.getRange(2 + a, 1, k, w).getValues();
      V.forEach(function (r) {
        var t = tm_cellMs_(r[cT - 1]); if (t > out.lastT) out.lastT = t;
        if (t < sinceMs || String(r[cType - 1]) !== 'message_created') return;
        var u, b = tm_inBody_(r[cBody - 1]); if (b == null) return;
        try { u = JSON.parse(b); } catch (e) { return; }
        var m = tm_normMsg_(u); if (m && m.mid && m.ts > 0) { m.qt = t; out.msgs.push(m); }
      });
      out.rows += k;
    }
  } catch (e) { out.err = tm_err_(e); tm_log_('queue', out.err); }
  out.msgs.sort(function (a, b) { return a.ts - b.ts; });
  return out;
}
function tm_histName_(cid) { return 'hist_' + String(cid).replace(/[^\w-]/g, '_') + '.json'; }
function tm_hist_(cid) { var H = tm_load_(tm_histName_(cid), null); if (!H || typeof H.msgs !== 'object') H = { title: '', msgs: {} }; return H; }
function tm_histList_(H) { return Object.keys(H.msgs).map(function (k) { return H.msgs[k]; }).sort(function (a, b) { return a.ts - b.ts; }); }
function tm_ingest_(ctx) {
  var st = tm_load_('in.json', { last_t: 0 }), last = Number(st.last_t) || 0;
  var since = last ? Math.max(0, last - 15 * 60000) : Date.now() - 36 * 3600e3;
  var q = tm_queueMsgs_(since, Math.max(5000, ctx.left() - 90000));
  if (q.err) return { err: 'очередь не прочитана: ' + q.err };
  var res = { 'new': 0, groups: [], rows: q.rows };
  if (last && q.firstT && q.firstT > last + 60000) { res.gap = true; tm_alert_('hist_gap', 'История групп для таймеров: строки очереди max_in после ' + tm_msk_(last).iso.replace('T', ' ') + ' МСК уже обрезаны до того, как их прочитали (разрыв). Напоминания и контроль сроков по сообщениям из разрыва не сработают.'); }
  var byCid = {};
  q.msgs.forEach(function (m) { (byCid[m.cid] = byCid[m.cid] || []).push(m); });
  var lo = Date.now() - TM_HIST_DAYS * 864e5, G = tm_groups_(), bad = [];
  Object.keys(byCid).forEach(function (cid) {
    if (G[cid] && G[cid].channel) return;
    var H = tm_hist_(cid), n = 0;
    byCid[cid].forEach(function (m) { if (!H.msgs[m.mid]) { var c = JSON.parse(JSON.stringify(m)); delete c.qt; H.msgs[m.mid] = c; n++; } });
    Object.keys(H.msgs).forEach(function (k) { if (H.msgs[k].ts < lo) delete H.msgs[k]; });
    H.title = (G[cid] && G[cid].title) || H.title || tm_groupTitle_(cid); H.t = ctx.msk.iso;
    if (n) { if (tm_save_(tm_histName_(cid), H)) { res['new'] += n; res.groups.push(cid); } else bad.push(cid); }
  });
  if (bad.length) { res.err = 'история не записана (' + bad.join(', ') + ') — курсор не сдвинут'; return res; }
  if (q.lastT > last) st.last_t = q.lastT;
  st.t = ctx.msk.iso; if (q.more) st.more = ctx.msk.iso; else delete st.more;
  if (!tm_save_('in.json', st)) res.err = 'курсор in.json не записан';
  if (q.more) res.more = true;
  return res;
}
function tm_histGroupsAll_() {
  var out = [], G = tm_groups_();
  try {
    var it = maxDir_(TM_SUB).getFiles();
    while (it.hasNext()) { var m = /^hist_(.+)\.json$/.exec(it.next().getName()); if (m && G[m[1]] && !G[m[1]].channel) out.push(m[1]); }
  } catch (e) { tm_log_('hist', tm_err_(e)); }
  return out;
}
function tm_histGroups_() {
  var out = [];
  try {
    var it = maxDir_(TM_SUB).getFiles();
    while (it.hasNext()) {
      var f = it.next(), m = /^hist_(.+)\.json$/.exec(f.getName()); if (!m) continue;
      var cid = m[1];
      if (!tm_chatOk_(cid)) continue;
      out.push(cid);
    }
  } catch (e) { tm_log_('hist', tm_err_(e)); }
  return out;
}
function tm_ctx_(scope) {
  tm_memReset_();
  var now = new Date(), msk = tm_msk_(now), t0 = Date.now();
  return { scope: scope, now: now, msk: msk, today: msk.date, workday: tm_workday_(msk.date), quiet: tm_quiet_(now), t0: t0,
           left: function () { return TM_BUDGET[scope] - (Date.now() - t0); }, res: {} };
}
function tm_begin_(scope) {
  var lock = LockService.getScriptLock(); if (!lock.tryLock(5000)) return false;
  try {
    var ca = CacheService.getScriptCache(), k = 'tm_run_' + scope;
    if (ca.get(k)) return false;
    ca.put(k, String(Date.now()), 360); return true;
  } finally { lock.releaseLock(); }
}
function tm_end_(scope) { try { CacheService.getScriptCache().remove('tm_run_' + scope); } catch (e) {} }
function tm_job_(ctx, name, fn) {
  var started = Date.now();
  if (ctx.left() < 15000) {
    ctx.res[name] = 'нет времени';
    try { console.log(JSON.stringify({ event: 'tm_job_ms', scope: ctx.scope, job: name, ms: Date.now() - started, skipped: 'budget' })); } catch (profileError) {}
    return;
  }
  var ca = null; try { ca = CacheService.getScriptCache(); } catch (e0) { ca = null; }
  var ck = 'tm_err_' + name;
  try { var r = fn(ctx); ctx.res[name] = r == null ? 'ok' : r; if (ca) ca.remove(ck); }
  catch (e) {
    var msg = tm_err_(e); ctx.res[name] = 'ошибка: ' + msg; tm_log_(name, msg);
    if (!ca) return;
    var n = (Number(ca.get(ck)) || 0) + 1; ca.put(ck, String(n), 21600);
    if (n === 3) tm_alert_('job:' + name, 'Работа таймера «' + name + '» падает третий раз подряд: ' + msg + '. Подробности — лист log служебной таблицы.');
  } finally {
    try { console.log(JSON.stringify({ event: 'tm_job_ms', scope: ctx.scope, job: name, ms: Date.now() - started })); } catch (profileError) {}
  }
}
function tm_daily_(ctx, name, from, to, fn, workdaysOnly) {
  var m = tm_minOf_(ctx.msk);
  if (m < from || m >= to) return;
  if (workdaysOnly && !ctx.workday) return;
  if (tm_runDone_(name, ctx.today)) return;
  tm_job_(ctx, name, function (c) { var r = fn(c); tm_runMark_(name, c.today, JSON.stringify(r == null ? 'ok' : r)); return r; });
}
function tm_every_(ctx, name, everyMin, fn) {
  var r = tm_findRow_('tm_runs', name), last = r && r.vals[2] instanceof Date ? r.vals[2].getTime() : (r ? Number(new Date(r.vals[2])) || 0 : 0);
  if (last && Date.now() - last < everyMin * 60000 - 20000) return;
  tm_job_(ctx, name, function (c) { var out = fn(c); tm_runMark_(name, c.msk.iso, JSON.stringify(out == null ? 'ok' : out)); return out; });
}
function tm_coreTrigger_() {
  if (TM_MEM.triggers !== null) return TM_MEM.triggers;
  var ca = null, v = null;
  try { ca = CacheService.getScriptCache(); v = ca.get('tm_core_trg'); } catch (e0) { ca = null; }
  if (v === null || v === undefined) {
    try { v = ScriptApp.getProjectTriggers().some(function (t) { return String(t.getHandlerFunction()) === 'mx_queueTick'; }) ? '1' : '0'; }
    catch (e) { v = '0'; }
    if (ca) { try { ca.put('tm_core_trg', v, 600); } catch (e1) {} }
  }
  TM_MEM.triggers = v === '1'; return TM_MEM.triggers;
}
function tm_slice_(ctx, cap, reserve) { return Math.max(1000, Math.min(cap, ctx.left() - (reserve || 0))); }
function tm_tickMinute() {
  if (rcot_timersPaused_()) return;
  if (!tm_on_()) return;
  var mm0_ = tm_minOf_(tm_msk_(new Date())); if (tm_offHours_() ? mm0_ % 5 !== 0 : mm0_ % 2 !== 0) return;
  if (!tm_begin_('minute')) return;
  var ctx = tm_ctx_('minute');
  try {
    tm_job_(ctx, 'http_ingress', lmhi_timerJob_);
    tm_job_(ctx, 'poll_send', tm_pollSend_);
    tm_job_(ctx, 'mail_cmd', tm_mailCmd_);
    if (typeof dc_run_ === 'function') tm_job_(ctx, 'dcheck', dc_run_);
    tm_job_(ctx, 'queue', function (c) {
      if (tm_coreTrigger_()) return 'очередь — триггер ядра';
      var r = tm_send_('queue', { limit: 20, budget: tm_slice_(c, 40000, 15000) }); return r.stub ? 'нет ядра' : (r.ok ? r.n || 0 : r.err);
    });
    tm_job_(ctx, 'push', function (c) { return typeof cp_flush === 'function' ? cp_flush(tm_slice_(c, 30000, 12000)) : 'нет cp_flush'; });
    tm_job_(ctx, 'outbox', tm_obRun_);
  } finally { tm_meter_(ctx); tm_end_('minute'); try { if (typeof gm_flush_ === 'function') gm_flush_(); } catch (eg) { } }
}
function tm_tick() {
  if (rcot_timersPaused_()) return;
  if (!tm_on_()) return;
  var mm_ = tm_minOf_(tm_msk_(new Date()));
  if (tm_offHours_() ? mm_ % 30 >= 5 : mm_ % 10 >= 5) return;
  if (!tm_begin_('five')) return;
  var ctx = tm_ctx_('five');
  try {
    tm_job_(ctx, 'ingest', tm_ingest_);
    tm_job_(ctx, 'poll', tm_poll_);
    tm_job_(ctx, 'ctl', tm_ctl_);
    tm_every_(ctx, 'remind', 30, tm_remind_);
    tm_every_(ctx, 'unans', 55, tm_unans_);
    tm_every_(ctx, 'sales', 25, tm_salesCtl_);
    tm_every_(ctx, 'survey', 15, tm_survey_);
    tm_daily_(ctx, 'recl', 8 * 60 + 30, 9 * 60 + 30, tm_reclWatch_, true);
    tm_job_(ctx, 'staff', tm_staffWatch_);
    tm_job_(ctx, 'export', tm_export_);
    tm_daily_(ctx, 'nightly', 90, 150, tm_nightly_);
    if (typeof ppr_tick_ === 'function') tm_daily_(ctx, 'ppr', PPR_FROM, PPR_TO, ppr_tick_, true);
  } finally { tm_meter_(ctx); tm_end_('five'); try { if (typeof gm_flush_ === 'function') gm_flush_(); } catch (eg) { } }
}
function tm_offHours_() { var now = new Date(); return tm_quiet_(now) || !tm_workday_(tm_msk_(now).date); }
function tm_meter_(ctx) {
  try {
    var ca = CacheService.getScriptCache(), k = 'tm_q_' + ctx.today, v = {};
    try { v = JSON.parse(ca.get(k) || '{}') || {}; } catch (e0) { v = {}; }
    v[ctx.scope] = (Number(v[ctx.scope]) || 0) + (Date.now() - ctx.t0); v['n_' + ctx.scope] = (Number(v['n_' + ctx.scope]) || 0) + 1;
    ca.put(k, JSON.stringify(v), 21600);
    if (ctx.scope !== 'five') return;
    tm_runMark_('quota', ctx.today, JSON.stringify(v));
    var used = (Number(v.minute) || 0) + (Number(v.five) || 0), el = ctx.msk.ms - tm_dateMs_(ctx.today);
    if (el >= 2 * 3600e3 && used / el * 864e5 > TM_QUOTA_DAY_MS)
      tm_alert_('quota', 'Таймеры бота MAX за сегодня уже ' + Math.round(used / 60000) + ' мин времени триггеров; прогноз на сутки — ' + (used / el * 24).toFixed(1) + ' ч (порог ' + (TM_QUOTA_DAY_MS / 3600e3) + ' ч из 6 ч на аккаунт 1c@ вместе с Telegram-проектом). Если так и дальше — tm_tick реже (TM_TRIGGERS: 10 мин).');
  } catch (e) { }
}
var TM_OB_KINDS = ['tm_chat', 'tm_user', 'tm_mail', 'tm_owner'];
function tm_obOn_() { return typeof ob_put === 'function' && typeof ob_runner === 'function'; }
function tm_obHandle_(item) {
  var k = item.kind, p = item.payload || {}, sid = p.sent_id ? String(p.sent_id) : '', r;
  if (sid) { var was = tm_findRow_('tm_sent', sid); if (was) return { status: 'sent', result: { mid: String(was.vals[4] == null ? '' : was.vals[4]), dup: true } }; }
  var ok = function (kindShort, to, mid) { if (sid) tm_sentMark_(sid, kindShort, to, mid || '', p.job || 'outbox'); return { status: 'sent', result: { mid: mid || '' } }; };
  if (k === 'tm_chat' || k === 'tm_user') {
    if (tm_quiet_(Date.now())) return { status: 'retry', err: 'тихие часы' };
    r = k === 'tm_chat' ? tm_send_('chat', { cid: item.target, text: p.text, html: p.html, reply: p.reply }) : tm_send_('user', { uid: item.target, text: p.text, html: p.html });
    if (r.ok) return ok(k === 'tm_chat' ? 'chat' : 'user', k === 'tm_chat' ? String(item.target) : 'user', r.mid);
    return (r.perm || r.code === 403 || r.code === 404) ? { status: 'permanent', err: r.err } : { status: 'retry', err: r.err || 'не отправлено' };
  }
  if (k === 'tm_mail') {
    r = tm_mail_(p.to, p.cc || [], p.subj, p.body, !!p.owner);
    if (r === 'ok' || r === 'dry') return ok('mail', 'mail', '');
    return r === 'err: нет адресата' ? { status: 'permanent', err: r } : { status: 'retry', err: r };
  }
  if (k === 'tm_owner') {
    var note = p.note || {}; if (!note.id && !note.mid) note.mid = item.key;
    try { if (typeof mx_tgOwner === 'function' && mx_tgOwner(tm_h_(p.text), [], note)) return ok('tg', 'owner', ''); } catch (e) { tm_log_('outbox', 'Telegram: ' + tm_err_(e)); }
    var own = tm_ownerUid_(), done = null;
    if (own) { r = tm_send_('user', { uid: own, text: p.text }); if (r.ok) done = ok('user', 'user', r.mid); }
    if (done) { tm_obClose_('tgowner:' + String(note.id || note.mid)); return done; }
    return { status: 'retry', err: 'владельцу не доставлено: ' + (r && r.err ? r.err : own ? 'MAX не принял' : 'нет owner_uid') };
  }
  return { status: 'permanent', err: 'неизвестный вид ' + k };
}
function tm_obSend_(key, kind, target, payload) {
  if (tm_obOn_()) {
    var p = null;
    for (var i = 0; i < 3; i++) {
      try { p = ob_put(key, kind, String(target), payload || {}) || {}; } catch (e) { p = { ok: false, status: 'err', err: tm_err_(e) }; }
      if (p.ok || p.status !== 'busy') break;
      Utilities.sleep(300);
    }
    if (p.ok) {
      if (p.status === 'sent') return { ok: true, dup: !!p.dup, status: 'sent', result: p.result };
      if (p.status === 'dead' || p.status === 'uncertain') return { ok: false, queued: false, status: p.status };
      return { ok: false, queued: true, status: p.status || 'pending' };
    }
    tm_log_('outbox', 'ob_put ' + key + ': ' + (p.err || p.status) + ' — одна попытка сразу');
  }
  var r0 = tm_obHandle_({ key: key, kind: kind, target: target, payload: payload || {}, tries: 0 });
  if (r0.status !== 'sent') tm_alert_('outbox', 'Уведомление таймеров (' + kind + ') не доставлено, а очередь повторов Outbox недоступна (нет модуля Outbox.gs или он не принял запись): ' + String(r0.err || '').slice(0, 100) + '. Подробности — лист log.');
  return { ok: r0.status === 'sent', queued: false, status: r0.status, err: r0.err };
}
function tm_obRun_(ctx) {
  if (!tm_obOn_()) return 'нет Outbox';
  var H = {}; TM_OB_KINDS.forEach(function (k) { H[k] = tm_obHandle_; });
  return ob_runner(H, tm_slice_(ctx, 25000, 3000));
}
function tm_obStatus_(key) { try { var o = typeof ob_get === 'function' ? ob_get(key) : null; return o ? String(o.status || '') : ''; } catch (e) { return ''; } }
function tm_obClose_(key) {
  try { var s = tm_obStatus_(key); if ((s === 'pending' || s === 'failed') && typeof ob_mark === 'function') { var m = ob_mark(key, 'sent', { via: 'fallback', note: 'доставлено владельцу запасным путём (MAX/почта)' }); return !!(m && m.ok); } }
  catch (e) { tm_log_('outbox', 'закрытие ' + key + ': ' + tm_err_(e)); }
  return false;
}
function ob_alert_(text) { text = String(text || ''); return tm_alert_(/push к claude/i.test(text) ? 'push_dead' : 'outbox_dead', text.slice(0, 3000)); }
function tm_nightly_(ctx) {
  var out = {};
  tm_job_(ctx, 'rotate', tm_rotate_); out.rotate = ctx.res.rotate;
  tm_job_(ctx, 'promises', tm_promises_); out.promises = ctx.res.promises;
  tm_job_(ctx, 'au_compact', function () { return typeof au_compact === 'function' ? au_compact(Date.now()) : 'нет au_compact'; }); out.au_compact = ctx.res.au_compact;
  return out;
}
var TM_TRIGGERS = [['tm_tickMinute', 1], ['tm_tick', 5]];
function tm_setupTriggers() {
  if (!tm_on_()) { console.log('MODE не google — триггеры tm_ не ставятся'); return { ok: false, err: 'MODE' }; }
  tm_removeTriggers();
  TM_TRIGGERS.forEach(function (t) { ScriptApp.newTrigger(t[0]).timeBased().everyMinutes(t[1]).create(); });
  try { CacheService.getScriptCache().remove('tm_core_trg'); } catch (e) {}
  tm_cfg_();
  Object.keys(TM_SHEETS).forEach(function (n) { tm_sheet_(n); });
  tm_log_('setup', 'триггеры поставлены: ' + TM_TRIGGERS.map(function (t) { return t[0] + '/' + t[1] + ' мин'; }).join(', '));
  console.log('поставлено: ' + TM_TRIGGERS.map(function (t) { return t[0] + ' каждые ' + t[1] + ' мин'; }).join('; '));
  return { ok: true, triggers: TM_TRIGGERS.map(function (t) { return t[0]; }) };
}
function tm_removeTriggers() {
  var n = 0;
  ScriptApp.getProjectTriggers().forEach(function (t) { if (String(t.getHandlerFunction()).indexOf('tm_') === 0) { ScriptApp.deleteTrigger(t); n++; } });
  if (n) tm_log_('setup', 'снято триггеров: ' + n);
  return n;
}
