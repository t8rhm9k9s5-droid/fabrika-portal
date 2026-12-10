/* «Фабрика» — «Пульс раздела» (13.11.2026, Т. В.: «каждый раздел как на айфоне — одно и то же: 6 одинаковых карточек пульса, потом две
   большие карточки с диаграммами (продажи, брак, производство); структура везде одна, стекло с бликом»; макет «Продажи» согласован опросом).
   T14Pulse.render(раздел, контейнер) — рисует 6 карточек и 2 диаграммы над списком отчётов раздела. Цифры: живые — у робота (T14M — metrics.js,
   T14Live.bin — live.js), сборочные — window.T14_PULSE_STATIC (gen_pulse.py). Нет цифры — карточка честно пишет «нет данных», без выдумки. */
(function () {
  'use strict';
  var ST = window.T14_PULSE_STATIC || {}, BIN = {}, ASK = {}, CUR = null;
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function n(x) { return x == null || isNaN(x) ? '—' : String(Math.round(x)).replace('-', '−').replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function d1(x) { if (x == null || isNaN(x)) return '—'; var r = Math.round(x * 10) / 10; return String(r).replace('.', ',').replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function mln(x) { return x == null ? '—' : d1(x / 1e6); }
  function dd(s) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ''); return m ? m[3] + '.' + m[2] : ''; }
  function M(k) { try { return window.T14M ? T14M.get(k) : null; } catch (e) { return null; } }
  function bin(nm) {
    if (ASK[nm] || !window.T14Live || !T14Live.bin) return BIN[nm];
    ASK[nm] = 1; T14Live.bin(nm).then(function (d) { BIN[nm] = d || null; again(); }, function () { BIN[nm] = null; });
    return BIN[nm];
  }
  function again() { if (CUR) try { draw(CUR[0], CUR[1]); } catch (e) { } }
  // 14.11.2026, Т. В.: «пульс раздела «Логистика» пустой — если я зашёл и доступ есть, прогрузи сразу; не хочу ходить в «Машины / ГЛОНАСС»,
  //   чтобы увидеть пробег». ГЛОНАСС отдаёт только скрипт бота владельцу (или тому, кого он пустил) — тот же запрос, что на странице
  //   «Транспорт» (T14Acct.api('gl')). Для пульса на устройстве хранится только сводка (машины, км по дням, число расхождений СКУД) — следующий
  //   вход показывает её сразу, свежая приходит следом.
  var GLQ = false, GLC;
  function glOk() {
    var A = window.T14Acct; if (!A || !A.tok || !A.tok()) return false;
    var p = A.me && A.me(); if (!p || p.st === 'pending') return false;
    if (p.id === 'REDACTED_HEX_1') return true;
    try { var f = JSON.parse(localStorage.getItem('t14.gl') || 'null'); return !!(f && f.id === p.id); } catch (e) { return false; }
  }
  function glSum(G) {
    var dk = G.day ? Object.keys(G.day).sort().slice(-12) : [], day = {};
    dk.forEach(function (d) { day[d] = (G.day[d] || []).map(function (r) { return { id: r.id, km: r.km || 0 }; }); });
    // 14.11.2026: расхождение СКУД — строка со сбоями (flags, glonass.py 13.11); полей fails/bad в файле нет — раньше всегда выходил 0
    var sk = G.skud && G.skud.rows ? { month: G.skud.month || '', rows: G.skud.rows.map(function (r) { return { bad: skBad(r) ? 1 : 0 }; }) } : null;
    return { t: G.t || '', cars: (G.cars || []).map(function (c) { return { id: c.id, name: c.name, vrn: c.vrn }; }), day: day, skud: sk, km: kmTot(G.km) };
  }
  function skBad(r) { return !!(r && ((r.flags && r.flags.length) || r.bad || r.fails)); }
  // 14.11.2026, Т. В. («Пробег по дням» — два столбика): история км за 31 день — gl.bin km {дата: {id: км}}; на устройстве — только суммы по дням
  function kmTot(K) {
    if (!K || typeof K !== 'object') return null;
    var o = {}; Object.keys(K).forEach(function (d) { var v = K[d]; o[d] = typeof v === 'number' ? v : v && typeof v === 'object' ? Object.keys(v).reduce(function (a, id) { return a + (+v[id] || 0); }, 0) : 0; });
    return o;
  }
  function glData() {
    if (!glOk()) return null;
    // 16.11.2026, проверка Рекса (PR №2, п. 2 / №24): сводка «Транспорта» — только своего входа; ответ, пришедший после выхода или смены входа, не пишется
    var uid = (T14Acct.me() || {}).id, tk = T14Acct.tok();
    if (GLC === undefined || (GLC && GLC.u !== uid)) { GLC = null; try { var c = JSON.parse(localStorage.getItem('t14.glsum') || 'null'); if (c && c.u === uid) GLC = c; } catch (e) { } }
    // 16.11 (Рекс, CG-32 п. 2): GLQ — ключ входа (id + tok): новый вход делает свой запрос; сбой или пустой ответ — повтор не раньше чем через 60 с
    var qk = uid + '|' + tk;
    if (GLQ !== qk && !(GLQ && GLQ.err === qk && Date.now() - GLQ.t < 60e3)) {
      GLQ = qk;
      var fail = function () { if (GLQ === qk) GLQ = { err: qk, t: Date.now() }; };
      T14Acct.api('gl', { tok: tk, fresh: 0 }).then(function (r) {   // один запрос на вход (again() перерисовывает — повторного запроса нет)
        var tkNow = T14Acct.tok(); if ((tk === T14Acct.PEND ? !tkNow : tkNow !== tk) || (T14Acct.me() || {}).id !== uid) return;   // ответ чужого (прошлого) входа не пишем (09.12.2026: tk может быть меткой «токен ещё читается»)
        if (!r || !r.gl) return fail();
        GLC = glSum(r.gl); GLC.u = uid; try { localStorage.setItem('t14.glsum', JSON.stringify(GLC)); } catch (e) { } again();
      }, fail);
    }
    return GLC;
  }
  var MSK = function () { return new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10); };
  // карточка: [заголовок, цвет, значение, единица, подпись, % полосы | null, ссылка]
  function K(t, c, v, u, s, p, h) { return [t, c, v, u, s, p, h]; }
  // 10.12.2026, решение Т. В.: дата данных карточки (k[7]; k[8] — свой текст) → пометка «данные от ДД.ММ — устарели» (T14M.staleTag, metrics.js)
  function setDt(k, title, dt, txt) { k.forEach(function (x) { if (x && x[0] === title) { x[7] = dt; x[8] = txt; } }); return k; }
  function stl(k) { try { return (k[7] === undefined && !k[8]) || !window.T14M || !T14M.staleTag ? '' : T14M.staleTag(k[7], k[8], 1); } catch (e) { return ''; } }   // 10.12.2026: отдельной строкой — подпись обрезается многоточием, пометка не должна
  var C = { o: '#e8590c', b: '#0a84ff', g: '#34c759', v: '#af52de', y: '#ff9f0a', r: '#ff3b30', t: '#30b0c7', i: '#5e5ce6' };
  // Use the same merged day series as the canonical sales metric, not an older raw live snapshot.
  function salesDays(S) {
    if (window.T14M && T14M.sday) { M('sales'); return T14M.sday(); }
    return S && S.sday;
  }
  function lastDay(SD) { var D = SD && SD.days; if (!D) return null; var ks = Object.keys(D).filter(function (k) { return D[k] && D[k].types && D[k].types.tot && D[k].types.tot[1] > 0 && D[k].types.tot[1] < 6e7; }).sort(); return ks.length ? [ks[ks.length - 1], D[ks[ks.length - 1]]] : null; }
  // 21.11.2026 (Т. В.: «продажи 73, а тут 45 — карточка некорректна»): факт месяца — из тех же продаж 1С, что «Продажи за день» (sales.bin),
  //   план — из плана Сотрудник8; «надо на дату» — план × отработанные дни / рабочие дни месяца. Один источник факта на весь портал.
  // 10.12.2026, решение Т. В.: предновогодние веса дней (декабрь 2026) — одна таблица T14M.dayW (metrics.js)
  function DW(s) { return window.T14M && T14M.dayW ? T14M.dayW(s) : 1; }
  function planNow(P, SD) {
    if (window.T14M && T14M.plan) { var X = T14M.plan(); if (X && X.live) return X; }   // 21.11.2026: один расчёт для всех страниц — в metrics.js
    // ревью 10.12 (P4-11): запасная ветка — «должно быть на дату» тем же расчётом, что тревога (build/plan_need.py → gen_alerts.py → T14_ALERTS.kpi.plan),
    //   а не значением из файла 1С (там на 1 рабочий день больше): план, факт и «на дату» — одной тройкой, без смешения с другим охватом
    var AL4 = window.T14_ALERTS, AK = AL4 && AL4.kpi && AL4.kpi.plan;
    if (AK && AK.plan && AK.need && String(AK.asof || '').slice(0, 7) === (P.month || String(P.asof || '').slice(0, 7) || String(AK.asof).slice(0, 7))) {
      var af = AK.fact || 0;
      return { plan: AK.plan, fact: af, need: AK.need, diff: af - AK.need, pct: 100 * af / AK.plan, onDate: 100 * af / AK.need, asof: String(AK.asof).slice(0, 10), live: AK.agreed ? 1 : 0, wd: AK.wd, wp: AK.wp, agreed: AK.agreed ? 1 : 0 };
    }
    var T = P.tot || {}; if (!T.plan) return T;
    var D = SD && SD.days, mon = (P.month || MSK().slice(0, 7)), f = 0, last = '', nd = 0;
    if (D) Object.keys(D).forEach(function (k) { var t = D[k] && D[k].types && D[k].types.tot; if (k.slice(0, 7) === mon && t && t[1] > 0) { f += t[1]; nd++; if (k > last) last = k; } });
    // 21.11.2026 (аудит): факт — та же цифра, что «Продажи за месяц» (единый модуль T14M: отчёт «Выполнение плана» + рассылки после него)
    var SM = M('sales'); if (SM && SM.v != null && SM.ym === mon) { f = SM.v; if (SM.to) last = String(SM.to).slice(0, 10); nd = nd || 1; }
    if (!nd) return T;
    var HOL = { '2026-01-01': 1, '2026-01-02': 1, '2026-01-05': 1, '2026-01-06': 1, '2026-01-07': 1, '2026-01-08': 1, '2026-01-09': 1, '2026-02-23': 1, '2026-03-09': 1, '2026-05-01': 1, '2026-05-11': 1, '2026-06-12': 1, '2026-11-04': 1, '2026-12-31': 1, '2027-01-01': 1, '2027-01-04': 1, '2027-01-05': 1, '2027-01-06': 1, '2027-01-07': 1, '2027-01-08': 1, '2027-02-22': 1, '2027-02-23': 1, '2027-03-08': 1, '2027-05-03': 1, '2027-05-10': 1, '2027-06-14': 1, '2027-11-04': 1, '2027-11-05': 1, '2027-12-31': 1 }, WS = { '2027-02-20': 1 }, wp = 0;   // производственный календарь РФ
    for (var dt = new Date(mon + '-01T12:00:00Z'); dt.toISOString().slice(0, 10) <= last; dt.setUTCDate(dt.getUTCDate() + 1)) { var w = dt.getUTCDay(), ds = dt.toISOString().slice(0, 10); if ((w > 0 && w < 6 || WS[ds]) && !HOL[ds]) wp += DW(ds); }
    // 21.11.2026 (аудит): рабочие дни месяца — по тому же календарю, что прошедшие (ноябрь 2026 — 20, а не 21 из файла плана)
    var wd = 0; for (var d2 = new Date(mon + '-01T12:00:00Z'); d2.toISOString().slice(0, 7) === mon; d2.setUTCDate(d2.getUTCDate() + 1)) { var w2 = d2.getUTCDay(); if ((w2 > 0 && w2 < 6 || WS[d2.toISOString().slice(0, 10)]) && !HOL[d2.toISOString().slice(0, 10)]) wd += DW(d2.toISOString().slice(0, 10)); }
    wd = wd || P.wd || P.wd_month || 21; wp = Math.min(wd, Math.max(wp, 1)); var need = T.plan * wp / wd;
    return { plan: T.plan, fact: f, need: need, diff: f - need, pct: 100 * f / T.plan, onDate: 100 * f / need, asof: last, live: 1, wd: wd, wp: wp };
  }
  // 21.11.2026 (аудит): поручения — тот же счёт, что на странице «Поручения» (poruch.bin): отметки бота, руководство, офисы продаж,
  //   совещания по единому протоколу (списки отдельных совещаний второй раз не считаются); просрочено — срок-дата раньше сегодня
  function poruchCnt(d) {
    if (d && window.T14M && T14M.poruch) { var X = T14M.poruch(d); if (X) return { open: X.open, late: X.late, n: X.open, inc: X.inc }; }
    if (!d) return null; var td = MSK().slice(0, 10), open = 0, late = 0;
    function one(due) { open++; if (/^\d{4}-\d\d-\d\d/.test(due || '') && due.slice(0, 10) < td) late++; }
    (d.ctl || []).forEach(function (e) { if ((e.who || []).some(function (w) { return w.st === 'open' || w.st === 'stale'; })) one(e.due); });
    (d.lead || []).forEach(function (r) { one(r.due); }); (d.cp || []).forEach(function (r) { one(r.due); });
    var M = d.meet || [], pr = M.filter(function (m) { return m.id === 'ctl_protocol'; }); (pr.length ? pr : M).forEach(function (m) { (m.tasks || []).forEach(function (x) { if (x.st !== 'done') one(x.due); }); });
    return { open: open, late: late, n: open };
  }
  var SEC = {
    sales: function () {
      var P = ST.planm || {}, S = bin('sales.bin'), Ld = bin('leads.bin'), SD = salesDays(S), ld = lastDay(SD), NC = ST.newcl || {}, T = planNow(P, SD);
      var ops = S && S.ops ? S.ops.filter(function (o) { return o.k !== 'net'; }) : null, td = MSK(), rep = ops ? ops.filter(function (o) { return o.rep && o.rep[td]; }).length : null;
      var SH = ST.ship || {}, PM = M('sales') || {}, ldOld = !!(ld && (Date.parse(MSK().slice(0, 10)) - Date.parse(String(ld[0]).slice(0, 10))) / 864e5 > 7);
      var k = [K('План месяца', C.o, T.pct != null ? d1(T.pct) : '—', '%', T.plan ? d1(T.pct) + ' % от плана месяца: ' + mln(T.fact) + ' из ' + mln(T.plan) + ' млн ₽ · на ' + ((T.asof || P.asof) ? (T.asof || P.asof).slice(8, 10) + '.' + (T.asof || P.asof).slice(5, 7) : 'дату') + ' надо ' + mln(T.need) + (T.onDate ? ' (' + Math.round(T.onDate) + ' % на дату)' : '') + (T.live ? ' · факт по 1С' : ' · факт из плана Сотрудник8') : 'нет данных', T.pct, 'sales.html#planm'),
        // 10.12.2026 (приёмка, п. 1): последний день старше 7 дней (запасной снимок сборки до 02.11) не выдаём за текущий — «—» и дата последнего отчёта
        K('Продажи за день', C.b, ld && !ldOld ? d1(ld[1].types.tot[1] / 1e6) : '—', ld && !ldOld ? 'млн ₽' : '', ld ? (ldOld ? 'свежего отчёта за день нет · последний — на ' + dd(ld[0]) : dd(ld[0]) + ' · ' + n(ld[1].types.tot[0]) + ' шт') : 'данные робота ещё не пришли', null, 'sales.html#s-s1c'),
        // 02.12.2026, Т. В.: «где карточка прошлый месяц — она обязательно нужна!» (опрос: вместо «Отчёты офисов»)
        K('Прошлый месяц', C.g, PM.prev && !PM.old ? mln(PM.prev.v) : '—', PM.old ? '' : 'млн ₽', PM.old ? PM.oldTxt : PM.prev ? ['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь'][PM.prev.m - 1] + ' · итог по 1С' : 'данные робота ещё не пришли', null, 'sales.html#s-year'),
        K('Лиды выставок', C.v, Ld && Ld.tot ? n(Ld.tot.done) : '—', Ld && Ld.tot ? 'из ' + n(Ld.tot.rows) : '', Ld && Ld.tot ? 'отмечено ' + Math.round(Ld.tot.done / Ld.tot.rows * 100) + ' %' + (Ld.t ? ' · на ' + dd(Ld.t) : '') : 'робот собирает раз в час', Ld && Ld.tot ? Ld.tot.done / Ld.tot.rows * 100 : null, 'sales.html#leads'),
        K('Сотрудник2 клиенты', C.y, NC.n != null ? NC.n : '—', 'в 2026', NC.n != null ? 'в таблицах ' + NC.of + ' офисов' + (NC.t ? ' · на ' + dd(NC.t) : '') : 'нет данных', null, 'sales.html#s-cls'),
        K('Отгрузка недели', C.r, SH.tot && SH.tot.s ? d1(SH.tot.s / 1e6) : '—', 'млн ₽', SH.from ? n(SH.tot.q) + ' шт · ' + dd(SH.from) + '–' + dd(SH.to) : 'график отгрузки 1С', null, 'sales.html#ship')];   // 13.11.2026: отгрузки — в продажах
      var D = SD && SD.days, ym = MSK().slice(0, 7), days = D ? Object.keys(D).filter(function (x) { return x.slice(0, 7) === ym && D[x].types && D[x].types.tot && D[x].types.tot[1] > 1e5 && D[x].types.tot[1] < 6e7; }).sort().slice(-12) : [];
      var b1 = ['Продажи по дням — ' + ['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь'][+ym.slice(5) - 1], 'млн ₽ · рассылки 1С «Продажи по номенклатурным группам»', 'bars',
        days.map(function (x) { var v = D[x].types.tot[1] / 1e6; return [dd(x), v, d1(v)]; })];
      var kk = P.wd ? P.wp / P.wd * 100 : null, old = P.asof && (Date.parse(MSK().slice(0, 10)) - Date.parse(P.asof.slice(0, 10))) / 864e5 > 2;   // 21.11.2026 (аудит): дата данных и пометка, если файлу больше 2 дней
      // 29.11.2026, решение Т. В.: карточка без данных не показывается — появится сама, когда придут данные (файл плана менеджеров)
      var b2 = !(P.rows && P.rows.length) ? null : ['План и факт по менеджерам' + (P.asof ? ' — на ' + dd(P.asof) + (old ? ' (устарело, ждём новый файл)' : '') : ''), '% месячного плана · файл Сотрудник8' + (kk ? ' · черта — сколько должно быть на ' + dd(P.asof) + ' (' + Math.round(kk) + ' %)' : ''), 'hbars',
        (P.rows || []).slice().sort(function (a, b) { return (b[3] || 0) - (a[3] || 0); }).map(function (r) { var v = r[3] || 0; return [r[0].replace(/\s+[А-ЯЁ]\.\s*[А-ЯЁ]?\.?$/, '').replace(/^(\S+)\s+(\S)\S*.*/, '$1 $2.'), v, kk == null ? C.b : v >= kk ? C.g : v >= kk * 0.6 ? C.y : C.r, d1(v)]; }), kk];
      setDt(k, 'План месяца', T.asof || P.asof || null); setDt(k, 'Сотрудник2 клиенты', NC.t || null); setDt(k, 'Продажи за день', ld ? ld[0] : null); if (Ld && Ld.t) setDt(k, 'Лиды выставок', Ld.t);
      return [k, [b1, b2]];
    },
    prod: function () {
      var R = M('prod') || {}, G = (R.groups || []), gv = G.filter(function (g) { return g.f != null && g.p; }), P = bin('pf.bin'), gl = P && P.galv;
      var sf = gv.reduce(function (a, g) { return a + g.f; }, 0), sp = gv.reduce(function (a, g) { return a + g.p; }, 0), pd = G.reduce(function (a, g) { return a + (g.pd || 0); }, 0);
      var low = gv.filter(function (g) { return g.v < 90; }), best = gv.slice().sort(function (a, b) { return b.v - a.v; })[0], worst = gv.slice().sort(function (a, b) { return a.v - b.v; })[0];
      var gd = gl && gl.d ? gl.d.filter(function (x) { return x[1] > 0; }) : [], gavg = gd.length ? gd.reduce(function (a, x) { return a + x[1]; }, 0) / gd.length : null, norm = gl && gl.norm || 165;
      // 14.11.2026 (ревью Рекса CG-10 п. 8): при отчётах по дням план — на прошедшие рабочие дни, это «план на дату», не процент месяца
      var onDate = !!(R.daily && R.part), mo = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'][+String(R.m || '').slice(5, 7) - 1] || '';
      var k = [K(onDate ? 'Выпуск: план на дату' : 'Выпуск месяца', C.o, sp ? Math.round(sf / sp * 100) : '—', '%', sp ? n(sf) + ' из ' + n(sp) + ' шт ' + (onDate ? 'плана на ' + (R.dn ? R.dn + ' раб. дн. ' : '') + mo : 'плана ' + mo) : 'отчёты ПДО ещё не пришли', sp ? sf / sp * 100 : null, 'staff.html#s-pf'),
        K('План в сутки', C.b, pd ? n(pd) : '—', 'шт', 'по ' + G.length + ' группам продукции', null, 'staff.html#s-pf'),
        K('Ниже 90 % плана', C.r, gv.length ? low.length : '—', gv.length ? 'из ' + gv.length : '', low.length ? low.slice(0, 2).map(function (g) { return g.s || g.n; }).join(', ') : gv.length ? 'все группы в графике' : 'нет данных', null, 'staff.html#s-pf'),
        K('Лучшая группа', C.g, best ? Math.round(best.v) : '—', best ? '%' : '', best ? best.n : 'нет данных', best ? Math.min(100, best.v) : null, 'staff.html#s-pf'),
        K('Отстающая группа', C.y, worst ? Math.round(worst.v) : '—', worst ? '%' : '', worst ? worst.n : 'нет данных', worst ? Math.min(100, worst.v) : null, 'staff.html#s-pf'),
        K('Гальваника', C.t, gavg != null ? Math.round(gavg / norm * 100) : '—', '%', gavg != null ? 'в среднем ' + Math.round(gavg) + ' траверс в сутки при норме ' + norm : 'отчёт линии ещё не пришёл', gavg != null ? gavg / norm * 100 : null, 'staff.html#s-galv')];
      var b1 = ['Выпуск по группам продукции', (onDate ? '% плана на дату' : '% плана месяца') + ' · черта — 100 %', 'hbars', G.map(function (g) { var v = g.v; return [g.s || g.n, v == null ? 0 : Math.min(130, v), v == null ? '#c7c7cc' : v >= 90 ? C.g : v >= 70 ? C.y : C.r, v == null ? '—' : Math.round(v)]; }), 100];
      var b2 = ['Гальваническая линия по дням', 'траверс в сутки · норма ' + norm, 'bars', gd.slice(-12).map(function (x) { return [String(x[0]).length > 2 ? dd(x[0]) : x[0], x[1], n(x[1])]; })];
      if (R.groups) setDt(k, k[0] && k[0][0], R.last || null); if (gd.length && String(gd[gd.length - 1][0]).length > 2) setDt(k, 'Гальваника', gd[gd.length - 1][0]);
      return [k, [b1, b2]];
    },
    quality: function () {
      var R = M('recl') || {}, V = M('rev') || {}, X = V.M || {};
      var k = [K('Рекламации', C.r, R.all != null ? n(R.all) : '—', 'открыто', R.all_sum ? 'на ' + mln(R.all_sum) + ' млн ₽ · ' + (R.date ? 'на ' + dd(R.date) : '') : 'реестр 1С', null, 'sales.html#s-recl'),
        K('Старше 30 дней', C.o, R.old30 != null ? n(R.old30) : '—', 'шт', R.age_med ? 'медиана ' + R.age_med + ' дн.' : '', R.all ? R.old30 / R.all * 100 : null, 'sales.html#s-recl'),
        K('Старше 90 дней', C.r, R.old90 != null ? n(R.old90) : '—', 'шт', 'нужно закрыть в первую очередь', R.all ? R.old90 / R.all * 100 : null, 'sales.html#s-recl'),
        K('Сотрудник2 за месяц', C.y, R.n != null ? n(R.n) : '—', 'шт', R.sum ? 'ущерб ' + n(R.sum) + ' ₽' : '', null, 'sales.html#s-recl'),
        K('Отзывы — оценка', C.g, X.avg != null ? d1(X.avg) : '—', '★', X.n ? n(X.n) + ' отзывов · не обработано ' + n(X.unproc) : 'выгрузка кабинетов', X.avg ? X.avg / 5 * 100 : null, 'sales.html#rev'),
        K('Плохие без ответа', C.r, X.neg_unproc != null ? X.neg_unproc : '—', 'шт', X.neg != null ? 'плохих всего ' + X.neg + (X.oldest_neg_unproc ? ' · самый ранний ' + dd(X.oldest_neg_unproc) : '') : '', null, 'sales.html#rev')];
      var b1 = ['Рекламации по возрасту', 'шт · реестр рекламаций 1С', 'bars', R.all != null ? [['до 30 дн.', R.all - R.old30, n(R.all - R.old30)], ['30–90 дн.', R.old30 - R.old90, n(R.old30 - R.old90)], ['больше 90', R.old90, n(R.old90)]] : []];
      setDt(k, 'Рекламации', R.date || null);   // 10.12.2026: дата реестра 1С → пометка «устарели»
      var SH = X.shops || {}, b2 = ['Отзывы по магазинам', 'средняя оценка · полоса — доля от 5 ★', 'hbars', Object.keys(SH).map(function (s) { var a = SH[s]; return [s.replace(/^ООО\s*/, ''), a.avg / 5 * 100, a.avg >= 4.7 ? C.g : a.avg >= 4.3 ? C.y : C.r, d1(a.avg) + ' · ' + a.n]; }), null];
      return [k, [b1, b2]];
    },
    supply: function () {
      var A = (M('stockAll') || {}), R = M('stockRz') || {}, O = M('omts') || {};
      var t = A.tot || [], b = A.brak || [];
      var k = [K('Остатки всех складов', C.o, A.v != null ? n(A.v) : '—', 'шт', A.date ? 'на ' + dd(A.date) : 'отчёт 1С', null, 'stock.html#s-whs'),
        K('Рязань', C.b, A.rz != null ? n(A.rz) : '—', 'шт', R.rub ? 'ГП Рязань ' + mln(R.rub) + ' млн ₽' : '', A.v ? A.rz / A.v * 100 : null, 'stock.html#mb1'),   // 08.12.2026: «Рязань» → сам филиал Рязань (та же цифра сверху)
        K('Офисы продаж', C.g, A.op != null ? n(A.op) : '—', 'шт', 'остатки складов офисов', A.v ? A.op / A.v * 100 : null, 'stores.html'),
        K('Брак на складах', C.r, b.length ? n(b[b.length - 1]) : '—', 'шт', b.length ? 'на начало месяца ' + n(b[0]) : '', null, 'stock.html#brak'),
        K('Минусовые остатки', C.y, R.neg ? R.neg.length : '—', 'позиций', R.neg && R.neg[0] ? R.neg[0][0] + ' ' + R.neg[0][2] : '', null, 'stock.html#s-mis'),
        K('Заявки ОМТС', C.v, O.v != null ? n(O.v) : '—', O.v != null ? 'в просрочке' : '', 'раздел «ОМТС»', null, 'razdel.html#omts')];
      // 14.11.2026 (ревью Рекса CG-10 п. 7): строка склада — массив [имя, начало, приход, расход, конец] (smvs.bin) или объект {n, v} (smv.bin)
      var g = (A.g || []).map(function (x) { var a = Array.isArray(x); return [String(a ? x[0] : x.n).replace(/^ОП\s+/, ''), +(a ? x[4] : (x.v || [])[3]) || 0]; }).sort(function (a, b) { return b[1] - a[1]; }).slice(0, 9), mx = g.length && g[0][1] > 0 ? g[0][1] : 1;
      var b1 = ['Остатки по складам', 'шт · на ' + dd(A.date), 'hbars', g.map(function (x) { return [x[0], x[1] / mx * 100, C.b, n(x[1])]; }), null];
      var b2 = ['Движение за месяц — все склады', 'шт · начало, приход, расход, конец', 'bars', t.length === 4 ? [['начало', t[0], n(t[0])], ['приход', t[1], n(t[1])], ['расход', t[2], n(t[2])], ['конец', t[3], n(t[3])]] : []];
      setDt(k, 'Остатки всех складов', A.date || null); setDt(k, 'Рязань', R.date || A.date || null); ['Офисы продаж', 'Брак на складах'].forEach(function (t) { setDt(k, t, A.date || null); }); setDt(k, 'Минусовые остатки', R.date || A.date || null);
      return [k, [b1, b2]];
    },
    // 24.11.2026, Т. В.: «ОМТС — отдельная служба, должен быть отдельный раздел» — пульс по рассылкам 1С о просрочке (omts.bin, метрика omts)
    omts: function () {
      var O = M('omts') || {}, D = bin('omts.bin'), KS = ((D && D.kinds) || []).filter(function (r) { return (r.k === 'zps' || r.k === 'fts') && r.hist && r.hist.dn; });
      var NM = { zps: 'Жилпромсервис', fts: 'Фабрика торговых систем' }, byD = {}, last = {};
      KS.forEach(function (r) { var dn = r.hist.dn || []; dn.forEach(function (z) { var e = byD[z[0]] = byD[z[0]] || [0, 0, 0, 0]; e[0] += z[1] || 0; e[1] += z[2] || 0; e[2] += z[3] || 0; e[3] += z[4] || 0; }); if (dn.length) last[r.k] = dn[dn.length - 1]; });
      var ds = Object.keys(byD).sort(), ld = ds[ds.length - 1], L = ld ? byD[ld] : null, src = O.fail ? 'данные снабжения ещё не пришли' : '';
      var k = [K('В просрочке всего', C.v, O.v != null ? n(O.v) : '—', O.v != null ? 'позиций' : '', O.fail ? src : (O.card || ''), null, 'omts.html#s-hist'),
        K('Жилпромсервис', C.o, O.z != null ? n(O.z) : '—', O.z != null ? 'в просрочке' : '', last.zps ? 'на ' + dd(last.zps[0]) : src, O.v ? O.z / O.v * 100 : null, 'omts.html#s-zps'),
        K('Фабрика торговых систем', C.b, O.f != null ? n(O.f) : '—', O.f != null ? 'в просрочке' : '', last.fts ? 'на ' + dd(last.fts[0]) : src, O.v ? O.f / O.v * 100 : null, 'omts.html#s-fts'),
        K('Заявок в просрочке', C.y, L ? n(L[0]) : '—', L ? 'заявок' : '', L ? n(L[1]) + ' позиций · на ' + dd(ld) : 'нет данных', null, 'omts.html#s-hist'),
        K('Попали в просрочку', C.r, L ? n(L[2]) : '—', L ? 'заявок' : '', L ? 'за ' + dd(ld) : 'нет данных', null, 'omts.html#s-hist'),
        K('Ушли из просрочки', C.g, L ? n(L[3]) : '—', L ? 'заявок' : '', L ? 'поставлено или закрыто за ' + dd(ld) : 'нет данных', null, 'omts.html#s-hist')];
      var tl = ds.slice(-10).map(function (d) { return [dd(d), byD[d][0], n(byD[d][0])]; });
      var b1 = ['Заявки в просрочке по дням', 'заявок на конец дня · рассылки 1С', 'bars', tl];
      var hv = KS.map(function (r) { var z = last[r.k]; return [NM[r.k] || r.k, z ? z[1] || 0 : 0]; }), mx = Math.max.apply(null, hv.map(function (x) { return x[1]; }).concat([1]));
      setDt(k, 'В просрочке всего', O.fail ? null : (O.date || ld || null));
      var b2 = ['Просрочка по компаниям', 'заявок · последний отчёт', 'hbars', hv.map(function (x, i) { return [x[0], x[1] / mx * 100, i ? C.b : C.o, n(x[1])]; }), null];
      return [k, [b1, b2]];
    },
    log: function () {                                     // 13.11.2026, Т. В.: «логистика — только автотранспорт, перемещение грузов, свой транспорт; отгрузки — продажи»
      var G = glData() || bin('gl.bin');
      var cars = G && G.cars || [], nm = {}; cars.forEach(function (c) { nm[c.id] = c.name + (c.vrn ? ' ' + c.vrn.split(' ').slice(0, 2).join(' ') : ''); });
      // 14.11.2026 (ревью Рекса CG-10 п. 9): «вчера» — вчерашняя дата по Москве, а не предпоследний день в файле
      var ydw = new Date(Date.now() + 3 * 3600e3 - 864e5).toISOString().slice(0, 10);
      var dk = G && G.day ? Object.keys(G.day).sort() : [], yd = G && G.day && G.day[ydw] ? ydw : null, rows = yd ? (G.day[yd] || []) : [];
      var km = rows.reduce(function (a, r) { return a + (r.km || 0); }, 0), moving = rows.filter(function (r) { return (r.km || 0) > 1; }).length;
      var sk = G && G.skud, skn = sk && sk.rows ? sk.rows.filter(skBad).length : null;
      var k = [K('Машин в учёте', C.b, cars.length || '—', '', G ? 'ГЛОНАСС · обновлено ' + (G.t || '').slice(11, 16) : 'нужен доступ к ГЛОНАСС', null, 'transport.html'),
        K('Пробег вчера', C.o, yd ? n(km) : '—', 'км', yd ? dd(yd) : G ? 'нет данных за вчера' : '', null, 'transport.html'),
        K('В движении вчера', C.g, yd ? moving : '—', yd ? 'из ' + rows.length : '', yd ? 'машин с пробегом больше 1 км' : G ? 'нет данных за вчера' : '', yd && rows.length ? Math.round(moving / rows.length * 100) : null, 'transport.html'),
        // 29.11.2026, решение Т. В.: «СКУД» и «Перемещение грузов» без данных не показываются; придут данные — карточка появится сама
        skn == null ? null : K('СКУД и треки', C.r, skn != null ? skn : '—', skn != null ? 'из ' + sk.rows.length + ' с расхождениями' : '', sk ? 'турникет против треков · ' + (['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'][+String(sk.month || '').slice(5, 7) - 1] || sk.month || '') : G ? 'сверка турникета с треками ещё не пришла' : 'водители территориального транспорта — уточняем', skn != null && sk.rows.length ? skn / sk.rows.length * 100 : null, 'transport.html#skud'),
        // 14.11.2026, Т. В.: «почему карточка пустая?» — была заглушка; теперь последний месяц от логиста (ST.gsm, build/gsm/make_gsm.py)
        K('Расход ГСМ', C.y, ST.gsm ? n(ST.gsm.out) : '—', ST.gsm ? 'л' : '', ST.gsm ? ST.gsm.name + (ST.gsm.above ? ' · выше нормы: ' + ST.gsm.above : '') + (ST.gsm.next ? ' · ' + ST.gsm.next : '') : 'отчёт логиста — до 25-го следующего месяца', null, 'transport.html#gsm'),
        ST.move && ST.move.n != null ? K('Перемещение грузов', C.t, n(ST.move.n), ST.move.u || 'рейсов', ST.move.s || 'своим транспортом между складами и офисами', null, ST.move.href || '') : null];   // ST.move — gen_pulse.py, когда появится источник
      // 14.11.2026: по дням — история км (km), свежие вчера/сегодня — из day; без истории — как раньше, только day
      var KT = kmTot(G && G.km) || {}, dset = {}; Object.keys(KT).concat(dk).forEach(function (d) { if (/^\d{4}-\d\d-\d\d$/.test(d)) dset[d] = 1; });
      var tl = Object.keys(dset).sort().slice(-10).map(function (d) { var s = G.day && G.day[d] ? (G.day[d] || []).reduce(function (a, r) { return a + (r.km || 0); }, 0) : KT[d] || 0; return [dd(d), s, n(s)]; });
      var b1 = ['Пробег по дням', 'км в сутки, все машины · ГЛОНАСС', 'bars', tl];
      var top = rows.filter(function (r) { return (r.km || 0) > 0; }).sort(function (a, b) { return b.km - a.km; }).slice(0, 8), mk = top.length ? top[0].km : 1;
      var b2 = ['Пробег по машинам — ' + dd(yd), 'км за сутки · ГЛОНАСС', 'hbars', top.map(function (r) { return [nm[r.id] || 'машина', r.km / mk * 100, C.o, n(r.km)]; }), null];
      setDt(k, 'Расход ГСМ', ST.gsm ? String(ST.gsm.m || '').slice(0, 7) || null : null); setDt(k, 'Машин в учёте', G ? String(G.t || '').slice(0, 10) || null : null);   // месячные: правило «после 5-го числа» — T14M.stale
      return [k, [b1, b2]];
    },
    online: function () {                                  // 13.11.2026, Т. В.: «онлайн-продажи — отдельный блок» (мониторинг сайтов build/online + отзывы Ozon)
      var O = ST.online || {}, R = M('rev') || {};
      var rv = R.v != null ? d1(R.v) : '—';
      var k = [K('Предложений в Рунете', C.b, O.total != null ? n(O.total) : '—', '', O.t ? 'наши модели · на ' + dd(O.t) : 'мониторинг сайтов ещё не собран', null, 'sales.html#online'),
        K('Сайтов-продавцов', C.i, O.sites != null ? n(O.sites) : '—', '', 'маркетплейсы и интернет-магазины', null, 'sales.html#online'),
        K('Найдено моделей', C.g, O.checked != null ? n(O.checked) : '—', O.checked_of ? 'из ' + n(O.checked_of) : '', 'вся номенклатура 1С: название и штрихкод', null, 'sales.html#online'),
        K('Ниже РРЦ', C.r, O.below != null ? n(O.below) : '—', 'предлож.', O.low != null ? 'у партнёров ниже РРЦ больше чем на 10 % — ' + O.low : '', null, 'sales.html#online'),
        K('Отзывы Ozon', C.y, rv, R.v != null ? 'из 5' : '', R.date ? 'средняя оценка · на ' + dd(R.date) : (R.src || 'отзывы ещё не пришли'), R.v != null ? R.v / 5 * 100 : null, 'sales.html#rev'),
        K('Магазины — не клиенты', C.o, O.noship != null ? n(O.noship) : '—', 'сайтов', 'продают наше, но покупают не у нас напрямую', null, 'sales.html#online')];
      var bs = O.by_site || [], ms = bs.length ? bs[0][1] : 1, bm = O.by_model || [], mm = bm.length ? bm[0][1] : 1;
      var b1 = ['Предложения по сайтам', 'сколько наших позиций продаёт сайт · на ' + dd(O.t), 'hbars', bs.map(function (x) { return [x[0], x[1] / ms * 100, C.b, n(x[1])]; }), null];
      var b2 = ['Предложения по моделям', 'на скольких сайтах продаётся модель', 'hbars', bm.map(function (x) { return [x[0], x[1] / mm * 100, C.i, n(x[1])]; }), null];
      setDt(k, 'Отзывы Ozon', R.date || null); ['Предложений в Рунете', 'Сайтов-продавцов', 'Найдено моделей', 'Ниже РРЦ', 'Магазины — не клиенты'].forEach(function (t) { setDt(k, t, O.t || null); });
      return [k, [b1, b2]];
    },
    fin: function () {
      var S = M('sales') || {}, P = ST.planm || {}, T = planNow(P, salesDays(bin('sales.bin'))), R = M('stockRz') || {}, Q = M('recl') || {}, H = ST.ship || {};
      // 14.11.2026, Т. В.: «выручка 0,3 млн — это что такое?» — пока свежие продажи с хостинга не пришли, бралась сборка с одним днём месяца.
      //   Теперь: без свежих данных — «обновляю», а не неполная цифра; подпись — за какой месяц и по какой день.
      var MN = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'];
      var sOk = S.v != null && (S.live || !window.T14Live);
      var k = [K('Продажи за ' + (S.m ? MN[S.m - 1] : 'месяц'), C.o, sOk ? mln(S.v) : '—', 'млн ₽', sOk ? (S.when || '') + ' · 1С' : 'обновляю данные 1С…', null, 'sales.html#s-s1c'),
        K('Прошлый месяц', C.b, S.prev ? mln(S.prev.v) : '—', 'млн ₽', 'итог по 1С', null, 'sales.html#s-year'),   // 08.12.2026: как такая же карточка «Продаж»
        K('План менеджеров', C.g, T.pct != null ? d1(T.pct) : '—', '%', T.plan ? mln(T.fact) + ' из ' + mln(T.plan) + ' млн ₽' : '', T.pct, 'sales.html#planm'),
        K('Склад Рязань, ₽', C.v, R.rub ? mln(R.rub) : '—', 'млн ₽', R.date ? 'на ' + dd(R.date) : '', null, 'stock.html'),
        K('Рекламации открыты', C.r, Q.all != null ? n(Q.all) : '—', '', Q.all ? (Q.all_sum ? 'сумма ' + mln(Q.all_sum) + ' млн ₽ указана в ' + (Q.all_sum_n || '?') + ' из ' + Q.all : 'суммы в 1С не указаны') + (Q.asof ? ' · на ' + dd(Q.asof) : '') : '', null, 'sales.html#s-recl'),   // 21.11.2026 (аудит): сумма по части документов — не итог
        K('Отгрузка недели', C.y, H.tot && H.tot.s ? d1(H.tot.s / 1e6) : '—', 'млн ₽', H.from ? dd(H.from) + '–' + dd(H.to) : '', null, 'sales.html#ship')];
      var MS = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
      var b1 = ['Выручка по месяцам', 'млн ₽ · 1С «Продажи»', 'bars', (S.bars || []).map(function (b) { return [MS[b[0] - 1], b[1] / 1e6, d1(b[1] / 1e6)]; })];
      var b2 = !(P.rows && P.rows.length) ? null : ['План и факт по менеджерам', '% месячного плана', 'hbars', (P.rows || []).slice().sort(function (a, b) { return (b[3] || 0) - (a[3] || 0); }).slice(0, 8).map(function (r) { return [r[0].replace(/^(\S+)\s+(\S)\S*.*/, '$1 $2.'), r[3] || 0, C.b, d1(r[3])]; }), P.wd ? P.wp / P.wd * 100 : null];
      setDt(k, 'План менеджеров', T.asof || P.asof || null); setDt(k, 'Склад Рязань, ₽', R.date || null);
      return [k, [b1, b2]];
    },
    items: function () {
      var I = ST.items || {}, S = bin('sales.bin'), SD = salesDays(S), ld = lastDay(SD), cap = ld && ld[1].cap ? ld[1].cap.rows : [], ty = ld ? ld[1].types.rows : [];
      var top = cap.slice().sort(function (a, b) { return b[1] - a[1]; })[0];
      var k = [K('Типов продукции', C.o, I.types || '—', '', 'каталог по типам', null, 'products.html#s-catalog'),
        K('Моделей', C.b, I.models != null ? n(I.models) : '—', '', 'в каталоге по типам', null, 'products.html#s-catalog'),
        K('Исполнений', C.v, I.isp != null ? n(I.isp) : '—', '', 'по прайсу', null, 'products.html#s-catalog'),
        K('Прайс-листов', C.g, I.prices || '—', '', 'и акций в документах', null, 'library.html#prices'),
        K('Каталогов', C.t, I.catalogs || '—', '', 'и презентаций', null, 'library.html#catalogs'),
        K('Лидер продаж', C.y, top ? n(top[1]) : '—', top ? 'шт' : '', top ? top[0] + ' · ' + dd(ld[0]) : 'данные робота ещё не пришли', null, 'sales.html#s-s1c')];
      var mx = cap.length ? Math.max.apply(null, cap.map(function (r) { return r[1]; })) : 1;
      var b1 = ['Продажи по моделям — ' + (ld ? dd(ld[0]) : ''), 'шт · 1С «Продажи по группам производства»', 'hbars', cap.slice().sort(function (a, b) { return b[1] - a[1]; }).slice(0, 8).map(function (r) { return [r[0], r[1] / mx * 100, C.o, n(r[1])]; }), null];
      var b2 = ['Продажи по типам — ' + (ld ? dd(ld[0]) : ''), 'тыс ₽ · 1С «Продажи по номенклатурным группам»', 'bars', ty.slice().sort(function (a, b) { return b[2] - a[2]; }).slice(0, 7).map(function (r) { return [r[0], r[2] / 1e3, n(r[2] / 1e3)]; })];
      return [k, [b1, b2]];
    },
    people: function () {
      var Pp = ST.people || {}, S = bin('sales.bin'), ops = S && S.ops ? S.ops.filter(function (o) { return o.k !== 'net'; }) : [], cp = poruchCnt(bin('poruch.bin')), td = MSK();
      var days = S && S.days ? S.days.slice(-10) : [];
      var k = [K('Людей в структуре', C.o, Pp.n || '—', '', 'карточки с именем · тот же счёт, что в «Кому звонить»', null, 'sales.html#struct'),
        K('Подразделений', C.b, Pp.deps || '—', '', 'в оргструктуре «Кому звонить»', null, 'calls.html#s-seat'),   // 10.12.2026 (приёмка, п. 2): было «Контактов 156» — число строк поиска, не людей
        K('Офисов продаж', C.g, ops.length || '—', '', 'с вечерними отчётами', null, 'sales.html#s-days'),
        K('Отчёты сегодня', C.v, ops.length ? ops.filter(function (o) { return o.rep && o.rep[td]; }).length : '—', ops.length ? 'из ' + ops.length : '', 'вечерние отчёты офисов', null, 'sales.html#s-days-' + td),
        K('Поручения открыты', C.y, cp ? n(cp.open) : '—', '', cp ? 'отметки бота, руководство, совещания, офисы' : 'данные робота ещё не пришли', null, 'poruch.html'),
        K('Поручения просрочены', C.r, cp ? cp.late : '—', '', cp && cp.open ? Math.round(cp.late / cp.open * 100) + ' % открытых' : '', cp && cp.open ? cp.late / cp.open * 100 : null, 'poruch.html')];
      // 10.12.2026 (приёмка, п. 3): данных нет — подпись «нет данных за последние дни», а не «за последние 0», и без пустой диаграммы
      var b1 = ['Сдача вечерних отчётов', days.length ? '% рабочих дней за последние ' + days.length + ' · по офисам' : 'нет данных за последние дни — отчёты офисов ещё не пришли', 'hbars', !days.length ? [] : ops.map(function (o) { var c = days.filter(function (d) { return o.rep && o.rep[d]; }).length, v = days.length ? c / days.length * 100 : 0; return [String(o.n).replace(/^ОП\s+/, ''), v, v >= 80 ? C.g : v >= 50 ? C.y : C.r, c + '/' + days.length]; }), null];
      var b2 = ['Поручения', 'шт · как на странице «Поручения»', 'bars', cp ? [['открыто', cp.open, n(cp.open)], ['просрочено', cp.late, n(cp.late)]] : []];
      return [k, [b1, b2]];
    },
    docs: function () {
      var Dd = ST.docs || {}, cats = Dd.cats || [], mx = cats.length ? cats[0][1] : 1;
      var NM = { regs: 'Регламенты', dog: 'Договоры', marketing: 'Маркетинг', reports: 'Отчёты и сводки', prices: 'Прайсы', catalogs: 'Каталоги', memo: 'Служебные записки', other: 'Прочее', cards: 'Карточки предприятий', hr: 'Кадры', forms: 'Бланки', econ: 'Экономика', recl: 'Рекламации', certs: 'Сертификаты', brand: 'Фирменный стиль', kp: 'КП' };
      var k = [K('Документов', C.o, Dd.n || '—', '', 'карточек в картотеке (договоры и регламенты — отдельно)', null, 'library.html'),   // 10.12.2026 (приёмка, п. 2): подпись — что именно считается; на странице «Документы» «всего» шире (+ договоры, регламенты, реестры)
        K('Сотрудник2 сегодня', C.y, Dd.today != null ? Dd.today : '—', '', 'подсвечены до полуночи', null, 'library.html'),
        K('Договоров', C.b, Dd.dog || '—', '', 'типовые формы и соглашения · как на странице', null, 'library.html#dog'),
        K('Регламентов', C.v, Dd.regs || '—', '', 'действующие, без бланков · как на странице', null, 'library.html#regs'),
        K('Категорий', C.g, cats.length || '—', '', 'договоры, отчёты, прайсы…', null, 'library.html'),
        K('Служебных записок', C.t, (cats.filter(function (c) { return c[0] === 'memo'; })[0] || [0, '—'])[1], '', 'в общей форме документов', null, 'library.html#memo')];
      var b1 = ['Документы по категориям', 'шт', 'hbars', cats.slice(0, 9).map(function (c) { return [NM[c[0]] || c[0], c[1] / mx * 100, C.b, n(c[1])]; }), null];
      var b2 = ['Поступление документов', 'шт по дням за 2 недели', 'bars', (Dd.days || []).map(function (d) { return [dd(d[0]), d[1], n(d[1])]; })];
      return [k, [b1, b2]];
    },
    site: function () {
      var U = ST.utils || {}, m = U.m || [], L = m.length - 1, MP = M('map') || {};
      var MS = ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'], ml = function (s) { return MS[+String(s).slice(5) - 1]; };
      var k = [K('Электроэнергия', C.y, L >= 0 ? n(U.elec[L] / 1e3) : '—', 'тыс кВт·ч', L >= 0 ? 'за ' + ml(m[L]) + ' · наши ' + n(U.own[L] / 1e3) + ' тыс' : '', null, 'utils.html'),
        K('Газ', C.o, L >= 0 ? n(U.gas[L] / 1e3) : '—', 'тыс м³', L >= 0 ? 'за ' + ml(m[L]) : '', null, 'utils.html'),
        K('Вода', C.b, L >= 0 ? n(U.water[L]) : '—', 'м³', L >= 0 ? 'за ' + ml(m[L]) : '', null, 'utils.html'),
        K('Счётчиков', C.v, U.meters || '—', '', U.nodata ? 'без показаний ' + U.nodata + ' — уточняем у главного инженера' : '', U.meters ? (U.meters - U.nodata) / U.meters * 100 : null, 'utils.html'),
        K('Зданий на плане', C.g, MP.b || '—', '', 'территория Терёхина, 14', null, 'plan.html'),
        K('Камер', C.t, MP.c || '—', '', 'видеонаблюдение на плане', null, 'plan.html')];
      var b1 = ['Электроэнергия по месяцам', 'тыс кВт·ч · наши счётчики и субабоненты', 'bars', m.map(function (x, i) { return [ml(x), U.elec[i] / 1e3, n(U.elec[i] / 1e3)]; })];
      var b2 = ['Газ по месяцам', 'тыс м³ · справки «Газопотребление»', 'bars', m.map(function (x, i) { return [ml(x), (U.gas[i] || 0) / 1e3, n((U.gas[i] || 0) / 1e3)]; })];
      if (m.length) { setDt(k, 'Электроэнергия', String(m[L]).slice(0, 7)); setDt(k, 'Счётчиков', String(m[L]).slice(0, 7)); }
      return [k, [b1, b2]];
    }
  };
  function bars(rows, day) {   // 13.11.2026 (опрос по «Dashboard V22»): столбики-капсулы на «дорожке»; по дням — последний день выделен
    if (!rows.length) return '<p class="pz-none">Данных для диаграммы пока нет.</p>';
    var mx = Math.max.apply(null, rows.map(function (r) { return r[1] || 0; })) || 1;
    return '<div class="pz-ch' + (day ? ' pz-day' : '') + '">' + rows.map(function (r) { return '<div><em>' + esc(r[2]) + '</em><b style="height:' + Math.max(2, Math.round((r[1] || 0) / mx * 86)) + '%"></b></div>'; }).join('') + '</div><div class="pz-chx">' + rows.map(function (r) { return '<span>' + esc(r[0]) + '</span>'; }).join('') + '</div>';
  }
  function hbars(rows, mark) {
    if (!rows.length) return '<p class="pz-none">Данных для диаграммы пока нет.</p>';
    return rows.map(function (r) { return '<div class="pz-hb"><span>' + esc(r[0]) + '</span><span class="tr"><b style="width:' + Math.max(0, Math.min(100, r[1])) + '%;background:' + r[2] + '"></b>' + (mark != null ? '<i style="left:' + Math.min(100, mark) + '%"></i>' : '') + '</span><span>' + esc(r[3]) + '</span></div>'; }).join('');
  }
  function draw(sec, host) {
    var f = SEC[sec]; if (!f || !host) return;
    var x = f(), K = x[0].filter(Boolean), B = x[1].filter(Boolean);   // 29.11.2026: null — карточка без данных, не рисуется
    var h = '<p class="pz-h">Пульс раздела</p><div class="pz-k" data-n="' + K.length + '">' + K.map(function (k, i) {
      var tg = k[6] ? 'a' : 'div';                          // нет отчёта (готовится) — карточка без ссылки
      return '<' + tg + ' class="gl" style="--c:' + k[1] + ';--gd:' + (i * 0.7).toFixed(1) + 's"' + (k[6] ? ' href="' + esc(k[6]) + '"' : '') + '><span class="t"><i></i>' + esc(k[0]) + '</span><span class="v">' + esc(k[2]) + (k[3] ? '<small>' + esc(k[3]) + '</small>' : '') + '</span><span class="s">' + esc(k[4]) + '</span>' + stl(k) + (k[5] != null ? '<span class="bar"><b style="width:' + Math.max(2, Math.min(100, k[5])) + '%"></b></span>' : '') + '</' + tg + '>';
    }).join('') + '</div><div class="pz-b" data-n="' + B.length + '">' + B.map(function (b, i) {
      return '<div class="gl" style="--gd:' + (4.2 + i * 0.7).toFixed(1) + 's"><h3>' + esc(b[0]) + '</h3><p class="sub">' + esc(b[1]) + '</p>' + (b[2] === 'bars' ? bars(b[3], /по дням|в сутки/.test(b[0] + ' ' + b[1])) : hbars(b[3], b[4])) + '</div>';
    }).join('') + '</div><p class="pz-h">Отчёты раздела</p>';
    host.innerHTML = h;
  }
  window.T14Pulse = { render: function (sec, host) { CUR = [sec, host]; draw(sec, host); }, has: function (sec) { return !!SEC[sec]; } };
  try { if (window.T14M && T14M.on) T14M.on(again); } catch (e) { }
})();
