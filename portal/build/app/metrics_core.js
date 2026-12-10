/* «Фабрика» — ОДИН источник цифр портала (04.11.2026, замечание Т. В. 20:12: «Две иконки на главном экране показывают разные данные из продаж,
   сразу делай для всех меню и под меню пиши в код один источник данных и вторую проверку внутри, чтобы такого не могло повториться»).
   Одна функция на метрику → {значение, дата, источник, подписи}. Ей пользуются ВСЕ места: плитки «Пульса», карточки «Разделов» на главной,
   подписи разделов в листе «Разделы», страницы разделов (сверка своих цифр — verify), контекст помощника (ctx).
   Правило свежести одно: свежий файл робота хостинга (st/*.bin) — если его дата не раньше даты снимка сборки, иначе снимок; дата — всегда в подписи.
   Снимок сборки вшивает build_site.py (метка SNAP в первой строке кода: те же данные, что у разделов). Свежие файлы — assets/live.js (T14Live).
   T14M.get(k) — метрика сейчас; T14M.on(fn) — перерисовать, когда пришёл свежий файл; T14M.verify(k, {v, date}, где) — вторая проверка;
   T14M.journal() — журнал расхождений (localStorage t14.mjournal). Метрики: sales, prod, stock, stockRz, stockAll, omts, recl, rev, map, offices, promises. */
(function () {
  'use strict';
  var SNAP = __SNAP__;   // build_site.py: всегда объект ({} — если данных нет)
  var MN = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'];
  var MNP = ['январе', 'феврале', 'марте', 'апреле', 'мае', 'июне', 'июле', 'августе', 'сентябре', 'октябре', 'ноябре', 'декабре'];
  var MNR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
  function n(x) { return x == null ? '—' : String(Math.round(x)).replace('-', '−').replace(/\B(?=(\d{3})+(?!\d))/g, ' '); }
  function nf(v) { if (v == null) return '—'; var r = Math.round(v * 10) / 10; if (r === Math.round(r)) return n(r); var a = Math.abs(r), i = Math.floor(a); return (r < 0 ? '−' : '') + n(i) + ',' + Math.round((a - i) * 10); }
  function dd(s) { var m = /^(\d{4})-(\d\d)-(\d\d)/.exec(s || ''); return m ? m[3] + '.' + m[2] : ''; }
  function mln(v) { return (Math.round(v / 1e5) / 10).toFixed(1).replace('.', ','); }
  function mln2(v) { return v < 1e8 ? (v / 1e6).toFixed(2).replace('.', ',') : mln(v); }
  function pc(f, p) { return p ? Math.round(f / p * 100) : null; }
  function pl(k, a, b, c) { k = Math.abs(k) % 100; var m = k % 10; return k > 10 && k < 20 ? c : m === 1 ? a : m >= 2 && m <= 4 ? b : c; }
  function S(x) { return String(x == null ? '' : x); }

  // ---------- свежие файлы робота ----------
  var LIVE = {}, ASKED = {}, FAIL = {}, SUBS = [], WANT = ['ls.bin', 'sales.bin', 'smv.bin', 'smvs.bin', 'pf.bin', 'omts.bin', 'recl.bin', 'ozrev.bin', 'oz.bin', 'promises.bin'];
  var tq = 0;
  function emit() { if (tq) return; tq = setTimeout(function () { tq = 0; SUBS.slice().forEach(function (f) { try { f(); } catch (e) { try { console.error(e); } catch (x) { } } }); }, 0); }
  function put(nm, d) { if (WANT.indexOf(nm) < 0) return; LIVE[nm] = d || null; if (!d) FAIL[nm] = 1; else delete FAIL[nm]; emit();
    // 05.12.2026, Т. В. (опрос): суммы ущерба — ключом владельца; ему (и тем, кому он открыл) бот тихо доливает их (acct.js secFill)
    if (nm === 'recl.bin' && d && d._sk && !d._skf) { var go = function () { if (window.T14Acct && T14Acct.secFill) T14Acct.secFill('ov_recl', d).then(function (o) { if (o && LIVE[nm] === d) put(nm, o); }, function () { }); }; if (window.T14Acct) go(); else window.addEventListener('load', go); } }
  // 14.11.2026 (Т. В.: «Производство» — выпуск «—», «отчёты ПДО ещё не пришли», хотя данные есть): слушатели «t14bin» вешались только
  //   в start(), а start() звали лишь страницы «Склад», «Продажи», «ОМТС», «Производство». Пульс разделов (pulse.js) и главная брали
  //   метрику без start() → снимок сборки вместо файла хостинга. Теперь: слушатели — сразу при загрузке, а get(k) сам запрашивает файлы,
  //   нужные метрике k (NEED). Любое место, где показана метрика, получает свежие данные без своих вызовов.
  //   Править ЭТОТ файл (build/app/metrics_core.js): assets/metrics.js пересобирается из него при каждой сборке.
  try {
    window.addEventListener('t14bin', function (e) { var x = e.detail || {}; if (x.name && x.data) put(x.name, x.data); });
    window.addEventListener('t14live', function (e) { if (e.detail) put('ls.bin', e.detail); });
  } catch (e) { }
  function start(names) {
    if (!window.T14Live && document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', function () { start(names); }); return; }   // live.js ниже по странице
    (names || WANT).forEach(function (nm) {
      if (ASKED[nm]) return; ASKED[nm] = 1;
      var L = window.T14Live;
      if (!L) { FAIL[nm] = 1; emit(); return; }
      var p = nm === 'ls.bin' ? L.load() : (L.bin ? L.bin(nm) : Promise.resolve(null));
      Promise.resolve(p).then(function (d) { put(nm, d); }, function () { put(nm, null); });
    });
  }

  // ---------- продажи: отчёт 1С «Продажи» за месяц по дням + рассылки 1С за день (как страница «Продажи», sdMerge) ----------
  function sdGot(y) { y = y || {}; return S((y.types || {}).got || (y.cap || {}).got || ''); }
  function sdClosed(m) {
    var t = new Date(), cm = t.getFullYear() + '-' + ('0' + (t.getMonth() + 1)).slice(-2), y = +m.slice(0, 4), mo = +m.slice(5), nx = (mo === 12 ? (y + 1) + '-01' : y + '-' + ('0' + (mo + 1)).slice(-2));
    return m < cm && (cm > nx || t.getDate() >= 6);
  }
  // снимок сборки и хостинг сводятся по каждому дню и месяцу: берётся пришедшее позже (got), при равенстве — хостинг; закрытый месяц — только хостинг
  function sdMerge(A, B) {
    if (!B || !B.days) return A; if (!A || !A.days) return B;
    var hm = {}; Object.keys(B.days).forEach(function (d) { hm[d.slice(0, 7)] = 1; });
    var days = {}, months = {};
    Object.keys(A.days).forEach(function (d) { if (!(sdClosed(d.slice(0, 7)) && hm[d.slice(0, 7)])) days[d] = A.days[d]; });
    Object.keys(B.days).forEach(function (d) { if (!days[d] || sdGot(B.days[d]) >= sdGot(days[d])) days[d] = B.days[d]; });
    Object.keys(A.months || {}).forEach(function (m) { if (!(sdClosed(m) && hm[m])) months[m] = A.months[m]; });
    Object.keys(B.months || {}).forEach(function (m) { if (!months[m] || S((B.months[m] || {}).got) >= S((months[m] || {}).got)) months[m] = B.months[m]; });
    var o = {}; Object.keys(days).sort().forEach(function (d) { o[d] = days[d]; });
    return { src: B.src || A.src, days: o, months: months };
  }
  function sday() { var Z = LIVE['sales.bin'], hs = Z && Z.sday && Z.sday.days ? Z.sday : null; return hs ? sdMerge(SNAP.sday || null, hs) : (SNAP.sday || null); }
  function mend(m) { return new Date(+m.slice(0, 4), +m.slice(5), 0).getDate(); }
  function salesMonth(SD, ym) {                           // как hero страницы «Продажи»: сумма дней месяца по «типам товаров» (нет — по «мощностям»)
    var D = (SD && SD.days) || {}, ks = Object.keys(D).sort().filter(function (x) { return x.slice(0, 7) === ym; });
    if (!ks.length) return null;
    function agg(kind) { var q = 0, sm = 0, any = false; ks.forEach(function (x) { var R = (D[x] || {})[kind]; if (!R) return; any = true; if (R.tot) { q += R.tot[0] || 0; sm += R.tot[1] || 0; } }); return any ? { q: q, s: sm } : null; }
    var A = agg('types') || agg('cap'); if (!A) return null;
    var got = ks.reduce(function (a, x) { var g = sdGot(D[x]); return g > a ? g : a; }, S(((SD.months || {})[ym] || {}).got));
    var MM = (SD.months || {})[ym], whole = !!(MM && MM.to && got.slice(0, 10) > ym + '-' + String(mend(ym)).padStart(2, '0'));
    // 16.11.2026, Т. В. (42,65 на портале против ~45,4 в 1С): дневные рассылки не видят проведённое задним числом. Есть накопительный отчёт
    //   «Выполнение плана» (SNAP.pmgr: факт с 1-го числа на дату) — берём его + дни после его даты, если так больше.
    // 30.11.2026, Т. В. (на портале 113,7, в 1С 116,1): робот кладёт в sales.bin sday.pmgr[ГГГГ-ММ] — рассылка 1С «Выполнение плана по менеджерам» (10:00);
    //   берём её, если она свежее снимка сборки
    var ZP = LIVE['sales.bin'] && LIVE['sales.bin'].sday && LIVE['sales.bin'].sday.pmgr && LIVE['sales.bin'].sday.pmgr[ym];
    var P = ZP && ZP.fact && (!SNAP.pmgr || SNAP.pmgr.ym !== ym || S(ZP.got || ZP.asof) > S(SNAP.pmgr.asof)) ? ZP : SNAP.pmgr, mix = null;
    // 02.12.2026, Т. В. («Прошлый месяц» 116,1 — откуда?): отчёт по менеджерам на 30.11 10:00 не видит последний день и проведённое задним числом;
    //   закрытый месяц (рассылка 1С «Продажи в течение месяца» пришла после его конца) — итог по дням из 1С, отчёт по менеджерам — только для текущего
    if (P && P.ym === ym && P.fact && P.asof && !whole) {
      var after = 0, lastA = ''; ks.forEach(function (x) { if (x > S(P.asof)) { var R = (D[x] || {}).types || (D[x] || {}).cap; if (R && R.tot) { after += R.tot[1] || 0; lastA = x; } } });
      // 21.11.2026 (Рекс CG-56): накопительный отчёт — Имя1 (в нём и корректировки вниз), а не «что больше»; период — его дата или последний день после неё
      mix = { v: P.fact + after, asof: P.asof, to: lastA || S(P.asof).slice(0, 10) };
    }
    return { ym: ym, v: mix ? mix.v : A.s, q: A.q, to: mix ? mix.to : ks[ks.length - 1], asof: got, whole: whole, n: ks.length, daily: A.s, pm: mix };
  }
  function sales() {
    var SD = sday(), R = SNAP.rev || null, bars = {}, ag = {};
    if (R && R.v && R.v.length) {
      var y = +S(R.to).slice(0, 4), last = R.m[R.m.length - 1];
      R.m.forEach(function (m, i) { bars[(m > last ? y - 1 : y) + '-' + String(m).padStart(2, '0')] = R.v[i]; });
    }
    var ms = SD && SD.days ? Object.keys(SD.days).map(function (d) { return d.slice(0, 7); }).filter(function (m, i, a) { return a.indexOf(m) === i; }) : [];
    ms.forEach(function (ym) { var a = salesMonth(SD, ym); if (a) { bars[ym] = a.v; ag[ym] = a; } });
    var keys = Object.keys(bars).sort(); if (!keys.length) return null;
    var cur = keys[keys.length - 1], A = ag[cur] || { ym: cur, v: bars[cur], to: R && R.to, asof: R && R.asof, whole: false };
    var pv = keys.length > 1 ? keys[keys.length - 2] : null, Z = LIVE['sales.bin'];
    var live = !!(Z && Z.sday && Z.sday.days && S(A.asof) > S(R && R.asof));
    var m = +cur.slice(5);
    var when = A.asof && A.to && S(A.asof).slice(0, 10) > S(A.to).slice(0, 10) ? 'по ' + dd(A.to) + ' (рассылка ' + dd(A.asof) + ' ' + S(A.asof).slice(11, 16) + ')' : A.asof ? 'на ' + dd(A.asof) + ' ' + S(A.asof).slice(11, 16) : (A.to ? 'по ' + dd(A.to) : '');
    // 10.12.2026 (приёмка 2.41.14, п. 1): на главной рядом стояли «0,33 млн, ноябрь на 02.11» (запасной снимок сборки) и «57 %, 31,6 из 55,7 млн»
    //   (свежий план, T14_ALERTS.kpi.plan от 09.12). Запасной снимок, который старше свежих данных плана больше чем на 7 дней, помечается old —
    //   карточки не показывают его сумму как текущую, а пишут «свежего отчёта 1С нет, последний — на ДД.ММ». Живые данные (live) не затрагиваются.
    var KAL = window.T14_ALERTS, KPo = KAL && KAL.kpi && KAL.kpi.plan, kd = KPo && S(KPo.asof).slice(0, 10), ad = S(A.to || (R && R.to)).slice(0, 10);
    var old = !live && /^\d{4}-\d\d-\d\d$/.test(kd || '') && /^\d{4}-\d\d-\d\d$/.test(ad) && (Date.parse(kd) - Date.parse(ad)) > 7 * 864e5;
    var oldTxt = 'свежего отчёта 1С нет · последний — на ' + dd(A.asof || A.to);
    return { k: 'sales', v: A.v, ym: cur, m: m, to: A.to, asof: A.asof, whole: A.whole, date: A.to, when: when, live: live, old: old, oldTxt: oldTxt,
      prev: pv ? { ym: pv, m: +pv.slice(5), v: bars[pv] } : null, bars: keys.slice(-6).map(function (k) { return [+k.slice(5), bars[k]]; }),
      src: (A.pm ? 'отчёт «Выполнение плана» на ' + dd(A.pm.asof) + ' + ' : '') + (live ? 'рассылки 1С «Продажи» (робот хостинга)' : 'отчёт 1С «Продажи» по дням (снимок сборки)'),
      card: old ? oldTxt : mln2(A.v) + ' млн ₽ · ' + MN[m - 1] + ' ' + (A.whole ? 'весь месяц' : 'по ' + dd(A.to)) };
  }

  // ---------- склад: Рязань, склады ГП (1С «Складские остатки», каждый день) и все склады и ОП (1С «Товары на складах») ----------
  function stockRz() {                                    // как hero страницы «Склад»: свежий ls.bin, если его дата позже снимка (или та же, но новее сборка)
    var B = SNAP.stock || {}, L = LIVE['ls.bin'], St = L && L.stock, use = !!(St && St.date && St.total && (S(St.date) > S(B.date) || (St.date === B.date && S(St.gen) > S(B.gen))));
    var T = use ? St.total : { qty: B.qty, d_day: B.d_day, d_month: B.d_month }, date = use ? St.date : B.date;
    if (T.qty == null) return null;
    var rub = use ? ((St.rub && St.rub.v) || (L.brief && L.brief.rub)) : (B.brief || {}).rub;
    return { k: 'stockRz', v: T.qty, date: date, d_day: T.d_day, d_month: T.d_month, rub: rub || null, neg: (use ? St.neg : B.neg) || [], live: use,
      src: use ? '1С «Складские остатки» (робот хостинга)' : '1С «Складские остатки» (снимок сборки)', card: n(T.qty) + ' шт ГП Рязань · на ' + dd(date) };
  }
  function gN(g) { return Array.isArray(g) ? g[0] : g.n; }
  function gEnd(g) { return Array.isArray(g) ? +g[4] || 0 : +((g.v || [])[3]) || 0; }
  function stockAll() {                                   // как «Склад → Движение»: последний месяц отчёта по (по дату, затем время письма)
    var C = [], B = SNAP.move || null, V = LIVE['smv.bin'], Z = LIVE['smvs.bin'];
    if (B && B.tot) C.push({ x: B, live: false });
    if (V && V.months) V.months.forEach(function (x) { if (x && x.tot && x.to) C.push({ x: x, live: true }); });
    if (Z && Z.last && Z.last.tot) C.push({ x: Object.assign({ got: Z.t }, Z.last), live: true });
    if (!C.length) return null;
    C.sort(function (a, b) { return S(b.x.to).localeCompare(S(a.x.to)) || S(b.x.got).localeCompare(S(a.x.got)) || (b.live - a.live); });
    var A = C[0].x, T = A.tot, rz = 0, op = 0;
    (A.g || []).forEach(function (g) { if (/^ОП\s/.test(gN(g))) op += gEnd(g); else rz += gEnd(g); });
    return { k: 'stockAll', v: T[3], date: A.to, m: A.m, from: A.from, tot: T, brak: A.brak || null, rz: rz, op: op, g: A.g || [], nw: A.nw, live: C[0].live,
      src: '1С «Товары на складах»' + (C[0].live ? ' (робот хостинга)' : ' (снимок сборки)'), card: nf(T[3]) + ' шт все склады и ОП · на ' + dd(A.to) };
  }
  // плитка, карточка и подпись «Склада» — одна метрика: «все склады и ОП», если этот отчёт не старше «Складских остатков»; иначе — свежие склады ГП
  //   Рязани, а «все склады» — строкой ниже с её датой (04.11.2026: плитка показывала 41 993,5 на 30.10, карточка — 4 979 на 04.11)
  function stock() {
    var A = stockAll(), R = stockRz();
    if (!A && !R) return null;
    // 05.11.2026 (Т. В.: «разрыв в 10 раз с реальностью»): «Склад» — ВСЕГДА все склады и ОП (1С «Товары на складах», 41 993,5 на 30.10).
    //   Подменять плитку ежедневными «Складскими остатками» нельзя: там только склады ГП Рязани (≈4–5 тыс. против 23 тыс. Рязани в «Товарах»).
    //   Отчёт «Товары на складах» 1С шлёт раз в месяц — показываем его цифру с его датой и пометкой, ГП — отдельной строкой.
    var useAll = !!A, stale = !!(A && R && S(A.date) < S(R.date));
    var M = useAll ? A : R;
    return { k: 'stock', v: M.v, date: M.date, kind: useAll ? 'all' : 'rz', stale: stale, all: A, rz: R, live: M.live, src: M.src,
      href: useAll ? 'stock.html#move' : 'stock.html',
      label: useAll ? 'все склады и ОП — 1С «Товары на складах»' : 'склады ГП Рязань — 1С «Складские остатки»',
      card: useAll ? A.card : R.card + (A ? ' · все склады ' + nf(A.v) + ' на ' + dd(A.date) : '') };
  }

  // ---------- выпуск: «План-факт» ПДО / отчёты выпуска за день (pf.bin робота или снимок сборки) ----------
  var PFL = ['Изо', 'Стандарты', 'Сильвия', 'КаБаРе', 'Кресла руководителя', 'Операторские кресла', 'Бун', 'Самба', 'Анри', 'Мягкая мебель', 'ГКЗ', 'Накладки Самба', 'ГКИ Одди', 'ГКИ', 'Шеффилд'];
  // 02.11.2026, Т. В.: выпуск — по группам изделий, у каждой свой % плана; «Шеффилд» считается в группе «Кресла руководителя» (решение 02.11)
  var PFG = [['Кресла руководителя', 'Кресла рук.', ['Кресла руководителя', 'Шеффилд']], ['Операторские кресла', 'Операторские', ['Операторские кресла']],
    ['Изо', 'Изо', ['Изо']], ['Стандарт', 'Стандарт', ['Стандарты', 'Стандарт']], ['Самба', 'Самба', ['Самба']], ['Анри', 'Анри', ['Анри']]];
  function pfMerge(RAW) {
    var a = null, b = null; RAW.forEach(function (x) { if (x.n === 'Кресла руководителя') a = x; else if (x.n === 'Шеффилд') b = x; });
    if (!b) return RAW;
    if (!a) { b.n = 'Кресла руководителя'; return RAW; }
    ['p', 'f', 'pm'].forEach(function (k) { if (b[k] != null) a[k] = (a[k] || 0) + b[k]; });
    return RAW.filter(function (x) { return x !== b; });
  }
  function pfGroups(RAW) {
    return PFG.map(function (g) {
      var p = 0, f = 0, hf = false; RAW.forEach(function (x) { if (g[2].indexOf(x.n) < 0) return; if (x.p) p += x.p; if (x.f != null) { f += x.f; hf = true; } });
      return { n: g[0], s: g[1], p: p, f: hf ? f : null, v: p && hf ? pc(f, p) : null, src: g[2] };
    });
  }
  function prodCalc(D) {
    if (!D || !D.months) return null;
    var ms = Object.keys(D.months).sort().filter(function (k) { var M = D.months[k]; return M && (M.days || M.pdo); });
    var PF = D.calc && D.calc.pdo_pf, m = null, RAW = [], part = false, dn = 0, daily = false;
    var pfm = PF ? Object.keys(PF).filter(function (k) { return PF[k] && Object.keys(PF[k]).length; }).sort() : [];
    var mPF = pfm.length ? pfm[pfm.length - 1] : null, mD = ms.length ? ms[ms.length - 1] : null;
    var now = new Date(), cm = now.getFullYear() + '-' + ('0' + (now.getMonth() + 1)).slice(-2), PV = D.planv && D.planv[cm];
    if (PV && PV.lines && !(D.months[cm] && D.months[cm].days) && (!mD || cm > mD) && (!mPF || cm > mPF)) {
      var RP = pfMerge(Object.keys(PV.lines).map(function (k) { return { n: k, p: PV.lines[k], f: null }; }));
      var GP = pfGroups(RP); GP.forEach(function (g) { g.pd = g.p && PV.wd ? Math.round(g.p / PV.wd) : null; });
      return { m: cm, lines: [], groups: GP, noRep: true, wd: PV.wd };
    }
    if (mPF && (!mD || mPF >= mD)) { m = mPF; Object.keys(PF[m]).forEach(function (k) { var r = PF[m][k]; if (r) RAW.push({ n: k, p: r.pm || null, f: r.fm != null ? r.fm : null }); }); }
    else if (mD) {
      m = mD; var M = D.months[m], Lx = M.lines || {};
      if (M.pdo) Object.keys(Lx).forEach(function (k) { var l = Lx[k]; RAW.push({ n: k, p: l.p || null, f: l.fp != null ? l.fp : null }); });
      else {
        daily = true; dn = Math.min(M.days || 0, M.wd_done || M.wd || 0);
        if (dn && M.wd) Object.keys(Lx).forEach(function (k) { var l = Lx[k]; if (PFL.indexOf(k) >= 0) RAW.push({ n: k, p: l.p ? Math.round(l.p * dn / M.wd) : null, f: l.f != null ? l.f : null, pm: l.p || null }); });
        part = !(M.wd && dn >= M.wd); if (!part) dn = M.wd;
      }
    }
    RAW = pfMerge(RAW);
    var L = RAW.filter(function (x) { return x.p && x.f != null; }), G = pfGroups(RAW);
    if (!L.length && !G.some(function (g) { return g.v != null; })) return null;
    L.forEach(function (x) { x.v = pc(x.f, x.p); });
    L.sort(function (a, b) { return a.v - b.v; });
    // 14.11.2026: «План в сутки» — месячный план группы / рабочие дни месяца во всех ветках (раньше только «план без отчётов» → «—» при живых данных)
    var wdm = (D.months[m] || {}).wd || (D.planv && D.planv[m] && D.planv[m].wd) || null;
    G.forEach(function (g) { var pm = 0; RAW.forEach(function (x) { if (g.src.indexOf(x.n) >= 0) pm += (x.pm != null ? x.pm : daily ? 0 : (x.p || 0)); }); g.pd = pm && wdm ? Math.round(pm / wdm) : null; });
    return { m: m, lines: L, groups: G, part: part, dn: dn, daily: daily, wd: (D.months[m] || {}).wd, last: (D.months[m] || {}).last || null };
  }
  // Compare coverage before publication time: an old live file must not roll back a newer build snapshot.
  function prodPreferLive(A, B, liveData, snapData) {
    if (!A) return false; if (!B) return true;
    var period = S(A.m).localeCompare(S(B.m)); if (period) return period > 0;
    if (!!A.noRep !== !!B.noRep) return !A.noRep;
    var coverage = S(A.last).localeCompare(S(B.last)); if (coverage) return coverage > 0;
    return S(liveData && liveData.t) >= S(snapData && snapData.t);
  }
  // 07.12.2026 (проверка портала): у робота хостинга нет плана текущего месяца (out/plan_ГГГГ-ММ.json не пересчитан) — живой pf.bin без «p»,
  //   prodCalc давал null и плитка откатывалась на октябрь сборки. Берём план месяца из сборки (SNAP.pf.planv), факт — живой.
  function borrowPlan(Z) {
    try {
      var PVS = SNAP.pf && SNAP.pf.planv; if (!Z || !Z.months || !PVS) return Z;
      Object.keys(Z.months).forEach(function (m) {
        var PV = PVS[m], M = Z.months[m]; if (!PV || !PV.lines || !M || !M.lines || (Z.planv && Z.planv[m])) return;
        Z.planv = Z.planv || {}; Z.planv[m] = PV; if (!M.wd && PV.wd) M.wd = PV.wd;
        Object.keys(M.lines).forEach(function (k) { var l = M.lines[k]; if (l && l.p == null && PV.lines[k] != null) l.p = PV.lines[k]; });
      });
    } catch (e) {}
    return Z;
  }
  function prod() {
    var Z = borrowPlan(LIVE['pf.bin']), A = prodCalc(Z), B = prodCalc(SNAP.pf);
    var live = prodPreferLive(A, B, Z, SNAP.pf), R = live ? A : B;
    if (!R) return null;
    var gv = R.groups.filter(function (g) { return g.v != null; }), ok = gv.filter(function (g) { return g.v >= 90; }).length;
    R.k = 'prod'; R.live = live; R.date = R.last || R.m; R.ok = ok; R.ng = gv.length;
    R.worst = gv.length ? Math.min.apply(null, gv.map(function (g) { return g.v; })) : null;
    R.src = R.live ? 'отчёты ПДО (робот хостинга)' : 'отчёты ПДО (снимок сборки)';
    R.card = R.noRep ? 'план ' + MNR[+R.m.slice(5) - 1] + ' утверждён, отчётов ещё нет' : ok + ' из ' + gv.length + ' групп ≥ 90% · ' + MN[+R.m.slice(5) - 1] + (R.last ? ' по ' + dd(R.last) : '');
    return R;
  }

  // ---------- ОМТС: просрочка заявок (рассылки 1С, omts.bin) ----------
  function omts() {
    var D = LIVE['omts.bin'];
    if (!D || !D.kinds) return FAIL['omts.bin'] || !window.T14Live ? { k: 'omts', fail: true } : null;
    var K = {}; (D.kinds || []).forEach(function (x) { K[x.k] = x; });
    var z = K.zps && K.zps.total, f = K.fts && K.fts.total;
    if (z == null && f == null) return { k: 'omts', none: true };
    // 16.11.2026 (R5-11 Рекса): общий итог — только когда есть обе рассылки за один день; иначе «частично» и каждая компания со своей датой
    //   (раньше Жилпромсервис на 15.11 + ФТС на 10.11 складывались в одно число «на 15.11», а один Жилпромсервис выглядел полной картиной)
    var tot = (z || 0) + (f || 0), tz = K.zps && K.zps.t, tf = K.fts && K.fts.t;
    var same = z != null && f != null && S(tz).slice(0, 10) === S(tf).slice(0, 10), t = same ? tz : [tz, tf].filter(Boolean).sort()[0];
    var part = function (nm, v, d) { return v == null ? nm + ' — нет данных' : nm + ' ' + n(v) + (d ? ' на ' + dd(d) : ''); };
    return { k: 'omts', v: tot, z: z, f: f, t: t, date: t, live: true, partial: !same, src: 'рассылки 1С о просрочке (робот хостинга)',
      card: same ? n(tot) + ' ' + pl(tot, 'позиция', 'позиции', 'позиций') + ' в просрочке' + (t ? ' · на ' + dd(t) : '')
        : 'частично: ' + part('Жилпромсервис', z, tz) + ' · ' + part('ФТС', f, tf) };
  }

  // ---------- качество: незакрытые рекламации (1С «Закрыта = Нет»; recl.bin робота, если не старше снимка) ----------
  function reclAgg(R) {
    if (!R || !R.docs || !R.asof) return null;
    var rm = S(R.asof).slice(0, 7), ms = {};
    R.docs.forEach(function (d) { var m = S(d.d).slice(0, 7); if (m && m <= rm) ms[m] = 1; });
    var mk = Object.keys(ms).sort(); if (mk.length && !ms[rm]) rm = mk[mk.length - 1];
    var D = R.docs.filter(function (d) { return S(d.d).slice(0, 7) === rm; });
    return { asof: R.asof, m: rm, n: D.length, q: D.reduce(function (s, d) { return s + (d.q || 0); }, 0),
      sum: Math.round(D.reduce(function (s, d) { return s + (d.sum || 0); }, 0)), sum_n: D.filter(function (d) { return d.sum; }).length,
      all: R.n, all_sum: R.sum, all_sum_n: R.sum_n, old30: R.old30, old90: R.old90, age_med: R.age_med, live: true };
  }
  function recl() {
    var Z = LIVE['recl.bin'], LQ = Z && Z.open && Z.open.docs ? reclAgg(Z.open) : null, B = SNAP.recl || null;
    var Q = LQ && (!B || S(LQ.asof) >= S(B.asof)) ? LQ : B;
    if (!Q) return null;
    var o = {}; for (var x in Q) o[x] = Q[x];
    o.k = 'recl'; o.v = Q.all; o.date = Q.asof; o.live = Q === LQ; o.src = o.live ? '1С «Реестр рекламаций» (робот хостинга)' : '1С «Реестр рекламаций» (снимок сборки)';
    o.card = n(Q.all) + ' незакрытых · на ' + dd(Q.asof);
    return o;
  }

  // ---------- отзывы Ozon: выгрузка кабинетов (ozrev.bin / снимок) или API (oz.bin) ----------
  function rev() {
    var E = SNAP.ozrev, Z = LIVE['ozrev.bin'];
    var M = Z && Z.n && (!E || S(Z.to) > S(E.to) || (S(Z.to) === S(E.to) && S(Z.asof) >= S(E.asof))) ? Z : E;
    var V = LIVE['oz.bin'] && LIVE['oz.bin'].rev;
    if ((!V || !V.ok) && M && M.n) return { k: 'rev', mode: 'export', M: M, v: M.avg, date: M.asof, live: M === Z, src: 'выгрузка отзывов Ozon' + (M === Z ? ' (робот хостинга)' : ' (снимок сборки)'), card: String(M.avg.toFixed(1)).replace('.', ',') + ' из 5 · не обработано ' + n(M.unproc) + ' · выгрузка ' + dd(M.asof) };
    if (!V) return { k: 'rev', mode: 'none', fail: !!FAIL['oz.bin'] || !window.T14Live };
    if (!V.ok) return { k: 'rev', mode: 'err', err: S(V.err) };
    var c = V.count || {}, nw = c.unprocessed != null ? c.unprocessed : V.new;
    return { k: 'rev', mode: 'api', V: V, v: V.avg, nw: nw, total: c.total != null ? c.total : V.n, live: true, src: 'API отзывов Ozon (робот хостинга)', card: (V.avg != null ? String(V.avg.toFixed(1)).replace('.', ',') + ' из 5 · ' : '') + 'без ответа ' + n(nw) };
  }

  // ---------- прочее для главной: карта, офисы продаж, обещания ----------
  function map() { var M = SNAP.map; return M ? { k: 'map', b: M.b, c: M.c, v: M.c, src: 'план 2D (снимок сборки)', card: M.b + ' ' + pl(M.b, 'здание', 'здания', 'зданий') + ' на плане · ' + M.c + ' ' + pl(M.c, 'камера', 'камеры', 'камер') } : null; }
  function offices() {
    var Z = LIVE['sales.bin'], B = SNAP.sales || {}, D = Z && Z.ops && S(Z.t) >= S(B.t) ? Z : null, ops;
    if (D) ops = D.ops.map(function (o) { var s = o.stat || {}; return { k: o.k, n: o.n, of: s.of, sent: s.sent, last: s.last }; });
    else ops = B.ops || [];
    var lag = ops.filter(function (o) { return o.of != null && o.of - (o.sent || 0) >= 2 && o.k !== 'uz' && !/Узбек/i.test(o.n || ''); })
      .sort(function (a, b) { return (b.of - (b.sent || 0)) - (a.of - (a.sent || 0)); });
    return { k: 'offices', lag: lag, cp: (D ? D.cp : B.cp) || null, live: !!D };
  }
  function promises() { var P = LIVE['promises.bin']; return P && P.n != null ? { k: 'promises', st: P.st || {}, live: true } : null; }

  var F = { sales: sales, prod: prod, stock: stock, stockRz: stockRz, stockAll: stockAll, omts: omts, recl: recl, rev: rev, map: map, offices: offices, promises: promises };
  var NEED = { sales: ['sales.bin'], prod: ['pf.bin'], stock: ['ls.bin', 'smv.bin', 'smvs.bin'], stockRz: ['ls.bin'], stockAll: ['smv.bin', 'smvs.bin'],
    omts: ['omts.bin'], recl: ['recl.bin'], rev: ['ozrev.bin', 'oz.bin'], offices: ['sales.bin'], promises: ['promises.bin'], map: [] };
  function get(k) {
    try { var nd = NEED[k]; if (nd && nd.some(function (nm) { return !ASKED[nm]; })) start(nd); } catch (e) { }
    try { return F[k] ? F[k]() : null; } catch (e) { try { console.error('T14M ' + k, e); } catch (x) { } return null; }
  }

  // ---------- вторая проверка: одна метрика в плитке, карточке и разделе — одно число и одна дата ----------
  var JK = 't14.mjournal';
  function journal() { try { return JSON.parse(localStorage.getItem(JK) || '[]') || []; } catch (e) { return []; } }
  function note(rec) {
    try { console.warn('Фабрика · сверка цифр: ' + rec.k + ' — ' + rec.where + ' показывает ' + rec.shown + ', единый источник — ' + rec.canon); } catch (e) { }
    try { var J = journal(); J.push(rec); localStorage.setItem(JK, JSON.stringify(J.slice(-50))); } catch (e) { }
    try { window.dispatchEvent(new CustomEvent('t14mismatch', { detail: rec })); } catch (e) { }
  }
  function close(a, b, k) { if (a == null || b == null) return a == b; var t = k === 'sales' ? 5000 : 0.51; return Math.abs(+a - +b) <= t; }   // продажи — до 5 тыс ₽ (округление в млн), штуки — до 0,5
  // shown: {v, date} — что показывает место; → {ok, canon: метрика}. Расхождение — запись в журнал, место должно показать canon с пометкой.
  function verify(k, shown, where) {
    var M = get(k); if (!M || M.v == null || !shown) return { ok: true, canon: M };
    var okv = close(shown.v, M.v, k), okd = !shown.date || !M.date || S(shown.date).slice(0, 10) === S(M.date).slice(0, 10);
    if (okv && okd) return { ok: true, canon: M };
    note({ t: new Date().toISOString().slice(0, 19), k: k, where: where || location.pathname.split('/').pop(), shown: S(shown.v) + (shown.date ? ' на ' + shown.date : ''), canon: S(M.v) + ' на ' + S(M.date), src: M.src });
    return { ok: false, canon: M };
  }
  // подписи разделов (карточки «Разделов» на главной и строки листа «Разделы») — те же тексты
  var CARD = { 'sales.html': 'sales', 'stock.html': 'stock', 'omts.html': 'omts', 'staff.html': 'prod', 'plan.html': 'map' };
  function card(page) { var k = CARD[page]; if (!k) return null; var M = get(k); return M && M.card ? M.card : null; }
  function ctx() {                                        // для помощника: те же цифры, что видит человек
    var o = [];
    ['sales', 'prod', 'stock', 'omts', 'recl', 'rev'].forEach(function (k) { var M = get(k); if (M && M.card) o.push(k + ': ' + M.card + ' (' + M.src + ')'); });
    return o.length ? 'Цифры портала (один источник для всех страниц):\n' + o.join('\n') : '';
  }
  // 21.11.2026 (аудит, Т. В.: «одни исходные данные у всех»): общие расчёты для главной, «Продаж» и «Поручений»
  //   plan() — выполнение плана месяца: план — файл Сотрудник8 (SNAP.planm), факт — get('sales'), рабочие дни — производственный календарь
  // 10.12.2026 (аудит): календарь 2027 был неполным (январь 16 раб. дней вместо 15, февраль 20 вместо 18 — % на дату завышался); список — как site/assets/hub.js
  //   и build/output/build_output.py (пост. № 1187 от 17.09.2026); WS — рабочие субботы
  var HOL = { '2026-11-04': 1, '2026-12-31': 1, '2027-01-01': 1, '2027-01-04': 1, '2027-01-05': 1, '2027-01-06': 1, '2027-01-07': 1, '2027-01-08': 1, '2027-02-22': 1, '2027-02-23': 1, '2027-03-08': 1, '2027-05-03': 1, '2027-05-10': 1, '2027-06-14': 1, '2027-11-04': 1, '2027-11-05': 1, '2027-12-31': 1 }, WS = { '2027-02-20': 1 };
  // 10.12.2026, решение Т. В. (опрос): предновогодние веса дней — только декабрь 2026: 21–25.12 ×1,4, 28–30.12 ×⅓ (сумма за месяц = 22), иначе 1;
  //   та же таблица — build/gen_alerts.py, build/gen_pulse.py, fabrika/tools/ko_daily.py и kpi_friday.py (сообщения MAX)
  function dayW(s) { s = S(s); if (s.slice(0, 7) !== '2026-12') return 1; var d = +s.slice(8, 10); return d >= 21 && d <= 25 ? 1.4 : d >= 28 ? 1 / 3 : 1; }
  function wdays(mon, to) { var n = 0; for (var d = new Date(mon + '-01T12:00:00Z'); d.toISOString().slice(0, 7) === mon && (!to || d.toISOString().slice(0, 10) <= to); d.setUTCDate(d.getUTCDate() + 1)) { var w = d.getUTCDay(), s = d.toISOString().slice(0, 10); if ((w > 0 && w < 6 || WS[s]) && !HOL[s]) n += dayW(s); } return Math.round(n * 1e6) / 1e6; }
  // 10.12.2026, решение Т. В. (опрос): пометка «данные от ДД.ММ — устарели», если после даты данных прошло больше 3 рабочих дней
  //   (производственный календарь выше; выходные и праздники не считаются — в понедельник данные пятницы не «устарели»). Нет даты — «нет данных».
  //   Месячные показатели (ГСМ, счётчики; дата вида ГГГГ-ММ — последний месяц с данными) устаревают, когда после 5-го числа нет данных за прошлый закрытый месяц.
  //   stale(d[, сегодня]) → { old, n, txt }; staleTag(d, txt, row) → готовая пометка (класс t14-stale, цвет портала --t-warn, 12 px) или '';
  //   row — отдельной строкой (под подписью карточки, вне обрезки многоточием). Для незрячих — «Внимание:» перед текстом.
  function mskToday() { return new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10); }
  function stale(d, td) {
    td = S(td || mskToday()).slice(0, 10); d = S(d).slice(0, 10);
    if (/^\d{4}-\d\d$/.test(d.slice(0, 7)) && !/^\d{4}-\d\d-\d\d$/.test(d)) {   // месячные: d = ГГГГ-ММ
      var y = +td.slice(0, 4), m = +td.slice(5, 7), need = new Date(Date.UTC(y, m - 1 - (+td.slice(8, 10) > 5 ? 1 : 2), 1)).toISOString().slice(0, 7);
      return d >= need ? { old: 0, n: 0, txt: '' } : { old: 1, n: null, txt: 'данных за ' + MN[+need.slice(5, 7) - 1] + (need.slice(0, 4) !== td.slice(0, 4) ? ' ' + need.slice(0, 4) : '') + ' нет' };
    }
    if (!/^\d{4}-\d\d-\d\d$/.test(d)) return { old: 1, n: null, txt: 'нет данных' };
    var n = 0;
    for (var x = new Date(d + 'T12:00:00Z'); ;) { x.setUTCDate(x.getUTCDate() + 1); var s = x.toISOString().slice(0, 10), w = x.getUTCDay(); if (s > td || n > 40) break; if ((w > 0 && w < 6 || WS[s]) && !HOL[s]) n++; }
    return { old: n > 3 ? 1 : 0, n: n, txt: n > 3 ? 'данные от ' + d.slice(8, 10) + '.' + d.slice(5, 7) + ' — устарели' : '' };
  }
  function staleTag(d, txt, row) {
    var x = txt ? { old: 1, txt: txt } : stale(d); if (!x.old) return '';
    try { if (!document.getElementById('t14-stale-css')) { var st = document.createElement('style'); st.id = 't14-stale-css'; st.textContent = '.t14-stale{display:inline-block;margin-left:6px;color:var(--t-warn,#B25E00);font:600 12px/1.35 var(--f-body,inherit);white-space:normal;overflow-wrap:anywhere;letter-spacing:0}.t14-stale.t14-row{display:block;margin:-4px 0 10px}.pk>.t14-stale.t14-row{margin:0}.t14-sr{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}'; (document.head || document.documentElement).appendChild(st); } } catch (e) { }
    var t = x.txt.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; });
    return '<span class="t14-stale' + (row ? ' t14-row' : '') + '" title="Данные не обновлялись больше 3 рабочих дней"><span class="t14-sr">Внимание: </span>' + t + '</span>';
  }
  function plan(P) {
    // 10.12.2026, решение Т. В. (опрос): план декабря — согласованный с менеджерами (175,19 млн), факт — по тому же правилу, что сообщения MAX (ko_daily.py:
    //   без маркетплейсов Сотрудник9, клиенты уволившегося менеджера — в плане). Готовые цифры кладёт build/gen_alerts.py в T14_ALERTS.kpi.plan (agreed)
    var AL = window.T14_ALERTS, A = !P && AL && AL.kpi && AL.kpi.plan;
    if (A && A.agreed && A.plan) {
      var am = S(A.asof).slice(0, 7), awd = wdays(am), awp = Math.min(awd, Math.max(1, wdays(am, A.asof))), aneed = A.plan * awp / awd;
      return { plan: A.plan, fact: A.fact, need: aneed, diff: A.fact - aneed, pct: 100 * A.fact / A.plan, onDate: 100 * A.fact / aneed, asof: S(A.asof), live: 1, wd: awd, wp: awp, agreed: 1, plan1c: A.plan1c };
    }
    P = P || SNAP.planm || {}; var T = P.tot || P.total || {}; if (!T.plan) return null;
    var mon = P.month || S(P.asof).slice(0, 7), Sm = get('sales'); if (!Sm || Sm.v == null || Sm.ym !== mon) return { plan: T.plan, fact: T.fact, pct: T.pct, asof: P.asof, live: 0 };
    var last = S(Sm.to).slice(0, 10), wd = wdays(mon), wp = Math.min(wd, Math.max(1, wdays(mon, last))), need = T.plan * wp / wd;
    return { plan: T.plan, fact: Sm.v, need: need, diff: Sm.v - need, pct: 100 * Sm.v / T.plan, onDate: 100 * Sm.v / need, asof: last, live: 1, wd: wd, wp: wp };
  }
  //   poruch(d) — поручения из poruch.bin: тот же список и счёт, что страница «Поручения» (совещания — по единому протоколу)
  var RX_INC = /происшеств|авари|травм|пожар|возгоран|задымл|(^|[^а-я])чп([^а-я]|$)|кража|хищен|протеч|затоп|порыв|обрушен|нарушен[а-я]* (периметр|охран|техник[а-я]* безопасн)|несчастн/i;
  function poruch(d) {
    if (!d) return null; var td = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10), L = [];
    function add(text, who, due, src) { L.push({ text: S(text), who: S(who), due: S(due), src: src, late: /^\d{4}-\d\d-\d\d/.test(S(due)) && S(due).slice(0, 10) < td, inc: RX_INC.test(S(text) + ' ' + S(who)) }); }
    (d.ctl || []).forEach(function (e) { if ((e.who || []).some(function (w) { return w.st === 'open' || w.st === 'stale'; })) add(e.text, e.g, e.due, 'ctl'); });
    (d.lead || []).forEach(function (r) { add(r.what, r.who, r.due, 'lead'); }); (d.cp || []).forEach(function (r) { add(r.what, r.who, r.due, 'cp'); });
    var M = d.meet || [], pr = M.filter(function (m) { return m.id === 'ctl_protocol'; }); (pr.length ? pr : M).forEach(function (m) { (m.tasks || []).forEach(function (x) { if (x.st !== 'done') add(x.what, x.who, x.due, 'meet'); }); });
    // журнал происшествий и охраны (таблица, бот MAX → ev): происшествия — открытые; периметр и машины — за 7 дней
    var E = d.ev || null, ER = E && E.ok ? E.rows || [] : [], d7 = new Date(Date.now() + 3 * 3600e3 - 7 * 864e5).toISOString().slice(0, 10);
    var Ptxt = L.map(function (x) { return x.text; }).join(' ');   // строка журнала из совещания (P-007…) уже посчитана в поручениях — второй раз не считаем
    var evInc = ER.filter(function (r) { var m = /P-\d{3}/.exec(S(r.who)); return r.k === 'inc' && r.st !== 'done' && !(m && Ptxt.indexOf(m[0]) >= 0); }).length;
    return { open: L.length + evInc, late: L.filter(function (x) { return x.late; }).length, inc: L.filter(function (x) { return x.inc; }).length + evInc, items: L, t: d.t,
      ev: E ? { ok: !!E.ok, err: E.err || '', per7: ER.filter(function (r) { return r.k === 'per' && r.d > d7 && r.d <= td; }).length, car7: ER.filter(function (r) { return r.k === 'car' && r.d > d7 && r.d <= td; }).length,   // 21.11.2026 (Рекс CG-56): ровно 7 дат, включая сегодня
        carToday: ER.filter(function (r) { return r.k === 'car' && r.d === td; }).length, inc: evInc, last: ER[0] || null } : null };
  }
  //   21.11.2026, Т. В. («периметр — камеры»): perim(cam) — события камер периметра и ворот вне рабочего графика (cam.bin, 3 суток).
  //   Эпизод — подряд идущие события одной камеры с разрывом меньше 15 минут. Это сигнал для проверки, а не подтверждённое нарушение — те вносит охрана в журнал.
  function perim(c) {
    if (!c || !c.items) return null; var ev = c.items.filter(function (e) { return e.perim && e.off && /motion|line|zone|human/.test(e.k || ''); }).sort(function (a, b) { return a.t < b.t ? -1 : 1; });
    var last = {}, ep = [], byCam = {};
    ev.forEach(function (e) { var t = Date.parse(e.t + '+03:00'), L0 = last[e.name]; if (!L0 || t - L0.t1 > 15 * 60e3) { L0 = { cam: e.name, t0: t, t1: t, n: 0, night: !!e.night }; ep.push(L0); last[e.name] = L0; } L0.t1 = t; L0.n++; byCam[e.name] = (byCam[e.name] || 0) + 1; });
    var td = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10);
    return { n: ep.length, ev: ev.length, today: ep.filter(function (x) { return new Date(x.t0 + 3 * 3600e3).toISOString().slice(0, 10) === td; }).length, cams: Object.keys(byCam).length, days: c.days || 3, t: c.t,
      top: Object.keys(byCam).sort(function (a, b) { return byCam[b] - byCam[a]; }).slice(0, 3).map(function (k) { return [k, byCam[k]]; }) };
  }
  //   21.11.2026 («машины — ГЛОНАСС и график отгрузки»): fleet(gl) — грузовые машины компании сегодня: в рейсе (больше 5 км) / стоят;
  //   перенос по графику отгрузки (заказы прошлой недели, снова стоящие в графике, — не уехали) — SNAP.shipcar (ship_carry.py, тот же расчёт, что «Продажи»)
  var RX_CAR_PASS = /audi|chery|тойота|toyota|kia|hyundai solaris|škoda|skoda|lada|лада/i;
  function fleet(g) {
    var sc = SNAP.shipcar || null, out = { ship: sc };
    if (g && g.cars) {
      var td = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 10), km = (g.km || {})[td] || {}, cargo = g.cars.filter(function (c) { return !RX_CAR_PASS.test(c.name || ''); });
      out.cargo = cargo.length; out.go = cargo.filter(function (c) { return (km[c.id] || 0) > 5; }).length; out.t = g.t;
    }
    return out;
  }
  window.T14M = { perim: perim, fleet: fleet, plan: plan, poruch: poruch, wdays: wdays, dayW: dayW, stale: stale, staleTag: staleTag, get: get, on: function (f) { SUBS.push(f); }, start: start, verify: verify, journal: journal, card: card, ctx: ctx, sdMerge: sdMerge, sday: sday,
    snap: function (k) { return SNAP[k]; }, failed: function (nm) { return !!FAIL[nm]; }, fmt: { n: n, nf: nf, dd: dd, mln: mln, mln2: mln2, pc: pc, pl: pl, MN: MN, MNP: MNP, MNR: MNR },
    _live: LIVE, _put: put };
})();
