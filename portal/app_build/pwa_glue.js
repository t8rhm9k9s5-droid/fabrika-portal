/* «Фабрика» — веб-приложение: работа без интернета, установка на экран «Домой», архив на телефоне */
(function () {
  'use strict';
  // 29.10.2026, пользователь: «Почему портал на айфон стартовая страница карта план, а не главная!? Замени». iOS запоминает адрес стартовой
  // страницы в момент «На экран Домой»: иконки, поставленные до 27.10 (тогда стартом была модель / план), открывают карту. При холодном
  // запуске приложения-иконки (вкладка новая, перехода не было) со старой стартовой страницы — сразу на «Главную».
  try {
    var sa0 = navigator.standalone === true || (window.matchMedia && matchMedia('(display-mode: standalone)').matches);
    var pg0 = (location.pathname.split('/').pop() || '').toLowerCase(), first0 = true;
    try { first0 = !sessionStorage.getItem('t14.boot'); sessionStorage.setItem('t14.boot', '1'); } catch (e) { }
    if (sa0 && first0 && !location.hash && !document.referrer && (pg0 === 'index.html' || pg0 === 'plan.html')) { location.replace('home.html'); return; }
  } catch (e) { }
  // 28.10.2026, совместимость: Safari 13–14.0 и Chrome < 84 не знают gap у flex-контейнеров — класс no-flexgap на <html> включает
  // фолбэки с отступами в assets/ios.css и assets/ui.css (проверка по высоте двух пустых блоков с row-gap)
  try {
    var fg = document.createElement('div'); fg.style.cssText = 'display:flex;flex-direction:column;row-gap:1px;position:absolute;visibility:hidden;height:auto';
    fg.appendChild(document.createElement('div')); fg.appendChild(document.createElement('div'));
    (document.body || document.documentElement).appendChild(fg);
    if (fg.scrollHeight !== 1) document.documentElement.classList.add('no-flexgap');
    fg.parentNode.removeChild(fg);
  } catch (e) { }
  if (!('serviceWorker' in navigator) || location.protocol === 'file:') return;
  var LS = { get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
  var box = null, timer = null;
  // 23.10.2026, the user: one style everywhere — the notice is the same glass panel as the menus and sheets (iOS blue buttons, round close)
  // есть ли на экране нижнее меню: да — плашка над ним, нет — внизу по центру (класс no-dock)
  function place() {
    if (!box) return;
    var tabbar = document.querySelector('.tabbar, .ptabs'), dock = false;
    if (tabbar) { var tcs = getComputedStyle(tabbar), tbr = tabbar.getBoundingClientRect(); dock = tcs.display !== 'none' && tcs.visibility !== 'hidden' && tbr.width > 0 && tbr.height > 0 && tbr.top > 0; }
    box.className = 't14-toast' + (dock ? '' : ' no-dock');
  }
  window.addEventListener('resize', function () { if (box && !box.hidden) place(); });
  function toast(text, act, fn, keep) {
    if (!document.body) return;
    var dark = !(document.documentElement.getAttribute('data-theme') === 'light') && (document.documentElement.getAttribute('data-theme') === 'dark' || (window.matchMedia && matchMedia('(prefers-color-scheme: dark)').matches));
    var C = dark ? {bg: 'rgba(28,28,30,.9)', fg: '#fff', edge: 'rgba(255,255,255,.14)', blue: '#0a84ff', fill: 'rgba(118,118,128,.32)', x: 'rgba(235,235,245,.7)'}
                 : {bg: 'rgba(242,242,247,.92)', fg: '#000', edge: 'rgba(0,0,0,.08)', blue: '#007aff', fill: 'rgba(118,118,128,.16)', x: 'rgba(60,60,67,.6)'};
    if (!box) {
      box = document.createElement('div'); box.setAttribute('role', 'status');
      document.body.appendChild(box);
    }
    // 15.11.2026, Т. В. (скриншот iPhone, «на компьютере вообще непонятно, куда вылезло, его даже не видно»): раньше место считалось один раз
    //   по положению меню в момент показа — после прокрутки и смены панелей Safari плашка висела посреди экрана. Теперь место задаёт CSS:
    //   ровно над нижним меню (та же переменная --tb-top, что у меню и листов), той же ширины, что меню (телефон — от края до края,
    //   шире 600 px — 454 px по центру); меню скрыто (компьютер и планшет с боковой панелью) — справа вверху, под кнопками колокольчика
    //   и профиля, как уведомления на компьютере. Стекло — как у листов портала,
    //   синяя кромка и значок — чтобы на тёмной странице и большом экране было видно сразу.
    if (!document.getElementById('t14-toast-css')) {
      var st = document.createElement('style'); st.id = 't14-toast-css';
      st.textContent = '.t14-toast{position:fixed;z-index:2147483647;left:var(--dock-x,max(26px,env(safe-area-inset-left,0px)));right:var(--dock-x,max(26px,env(safe-area-inset-right,0px)));bottom:calc(var(--tb-top,74px) + 12px);margin:0 auto;box-sizing:border-box;' +
        'display:flex;flex-wrap:wrap;gap:10px 12px;align-items:center;padding:10px 10px 10px 14px;border-radius:24px;font:400 15px/1.35 var(--f-body,-apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,sans-serif);' +
        '-webkit-backdrop-filter:blur(28px) saturate(170%);backdrop-filter:blur(28px) saturate(170%);animation:t14ToastIn .28s cubic-bezier(.2,.8,.2,1)}' +
        '.t14-toast.no-dock{top:calc(76px + env(safe-area-inset-top,0px));bottom:auto;left:auto;right:max(24px,env(safe-area-inset-right,0px));width:400px;max-width:calc(100% - 48px);margin:0;animation-name:t14ToastDown}' +
        '@keyframes t14ToastDown{from{opacity:0;transform:translateY(-10px)}to{opacity:1;transform:none}}' +
        '.t14-toast[hidden]{display:none}' +
        '.t14-toast .t14-ti{flex:none;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;font:600 17px/1 -apple-system,system-ui,sans-serif}' +
        '@media (min-width:600px){.t14-toast:not(.no-dock){left:0;right:0;width:454px;max-width:calc(100% - 24px)}}' +
        '@keyframes t14ToastIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}' +
        '@media (prefers-reduced-motion:reduce){.t14-toast{animation:none}}';
      document.head.appendChild(st);
    }
    place(); setTimeout(place, 1200);   // меню могло ещё не появиться (страница грузится) — проверить ещё раз
    box.style.cssText = 'background:var(--p-sheet,' + C.bg + ');color:var(--p-fg,' + C.fg + ');border:1px solid ' + (dark ? 'rgba(10,132,255,.55)' : 'rgba(0,122,255,.45)') + ';' +
      'box-shadow:inset 0 1px 0 var(--p-glass-rim,transparent),0 0 0 4px ' + (dark ? 'rgba(10,132,255,.14)' : 'rgba(0,122,255,.10)') + ',0 18px 48px rgba(0,0,0,.42),0 2px 8px rgba(0,0,0,.18)';
    box.textContent = '';
    var acts = Array.isArray(act) ? act : act ? [[act, fn]] : [];      // [[label, fn], ...]
    // 28.10.2026, пользователь: «Проверить» и «Выключить» — одной строкой, две кнопки рядом: текст и × сверху, кнопки — строкой под ним
    var two = acts.length > 1;
    var ic = document.createElement('span'); ic.className = 't14-ti'; ic.setAttribute('aria-hidden', 'true'); ic.textContent = '↻';
    ic.style.cssText = 'background:' + (dark ? 'rgba(10,132,255,.22)' : 'rgba(0,122,255,.12)') + ';color:var(--ios-blue,' + C.blue + ')' + (two ? ';order:0' : ''); if (/верси/i.test(text)) box.appendChild(ic);
    var t = document.createElement('span'); t.textContent = text; t.style.cssText = two ? 'flex:1 1 0;min-width:0;order:0' : 'flex:1 1 0;min-width:0'; box.appendChild(t);   // 15.11.2026: текст сжимается, кнопки и × — в той же строке
    var row = box;
    if (two) { row = document.createElement('div'); row.style.cssText = 'order:2;flex:1 0 100%;display:flex;gap:10px'; box.appendChild(row); }
    acts.forEach(function (a, i) { var b = document.createElement('button'); b.type = 'button'; b.textContent = a[0];
      b.style.cssText = (two ? 'flex:1 1 0;min-width:0;' : 'flex:none;') + 'min-height:40px;border:0;border-radius:999px;padding:0 16px;font:600 15px -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Roboto,sans-serif;cursor:pointer;white-space:nowrap;' +
        (i ? 'background:var(--ios-fill,' + C.fill + ');color:var(--ios-blue,' + C.blue + ')' : 'background:var(--ios-blue,' + C.blue + ');color:#fff');
      b.onclick = function () { box.hidden = true; a[1](); }; row.appendChild(b); });
    var x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'Закрыть'); if (two) x.style.order = '1';
    x.style.cssText = 'flex:none;width:40px;height:40px;border:0;border-radius:50%;background:var(--ios-fill,' + C.fill + ');color:var(--ios-2,' + C.x + ');font:400 20px/1 -apple-system,system-ui,sans-serif;cursor:pointer;display:grid;place-items:center;padding:0';   // 28.10.2026: × — 40 px, цель касания
    x.onclick = function () { box.hidden = true; }; box.appendChild(x);
    box.hidden = false; clearTimeout(timer); if (!keep) timer = setTimeout(function () { box.hidden = true; }, act ? 9000 : 5000);
  }
  // 15.11.2026, Т. В.: «Верни отображение сайта на всем экране, как было» — заливка шапки под цвет строки состояния (sb-solid, 2.5.56) снята:
  //   вид портала на iPhone — как в 2.5.55 (шапка-стекло, страница под ней).
  // 15.11.2026, Т. В.: «начало сайта должно быть под часами… меню сдвигаем вниз». Строка часов — непрозрачная (build_pwa: default),
  //   окно iOS от строки часов до низа экрана; меню — как вечером 14.11 (portal.css). Замер окна и --vgap (2.5.63–2.5.65) сняты.
  window.T14Toast = toast;   // 15.11.2026: для проверки вида плашки (тест на телефоне и компьютере)
  var SWC = navigator.serviceWorker, hadController = !!SWC.controller, ctl0 = SWC.controller;
  // 16.11.2026, Т. В.: «обновление портала само, без кнопок». Кнопки «Обновить» больше нет.
  // 28.11.2026, Т. В. (агент avtoobnov): «портал обновляется сам: новая версия подхватывается тихо при следующем открытии / возврате во вкладку,
  //   без перезагрузки страницы посреди действия пользователя (не терять открытую форму)». Раньше новая версия включалась, как только экран
  //   4 секунды не трогали, — посреди чтения: прокрутка и открытые блоки сбрасывались. Теперь страница перезагружается ТОЛЬКО в тихий момент:
  //   • вкладка / приложение ушли в фон (человек не смотрит) — перезагрузка в фоне, при возврате уже новая версия на том же месте;
  //   • сразу после открытия или возврата, пока экран ещё не трогали (не дольше 10 с);
  //   • экран не трогали 10 минут (оставленный открытым компьютер, экран-табло).
  //   Никогда — пока на странице несохранённый ввод (CG-32), курсор в поле, открыто окно (диалог, лист, просмотр PDF, полный экран).
  //   После перезагрузки — то же место: прокрутка страницы и прокручиваемых блоков, #раздел, открытые блоки <details>.
  //   Тот же путь — для свежих данных на страницах, которые сами не перерисовываются (live.js → T14Update.soft('data')).
  var lastCheck = 0, touched = false, lastTouch = 0, lastShow = Date.now(), pending = '', edited = false, hideT = 0;
  var QUIET = 10e3, IDLE = 10 * 60e3, RK = 't14.rl';
  function check(force) {
    if (!force && Date.now() - lastCheck < 30e3) return; lastCheck = Date.now();
    SWC.getRegistration().then(function (r) { if (r) return r.update(); }).catch(function () {}).then(function () {
      // контроллер сменился, а событие пропустили (новая версия включилась, пока страница грузилась) — тоже новая версия
      if (hadController && SWC.controller && ctl0 && SWC.controller !== ctl0 && !pending) { pending = 'ver'; maybe(); }
    });
  }
  // 16.11 (Рекс, CG-32 п. 3): несохранённый ввод — в любом поле страницы, не только в активном: значение отличается от исходного
  function fieldDirty(a) {
    var t = a.tagName;
    if (t === 'TEXTAREA') return a.value !== a.defaultValue;
    if (t === 'SELECT') { for (var i = 0; i < a.options.length; i++) if (a.options[i].selected !== a.options[i].defaultSelected) return true; return false; }
    if (t !== 'INPUT') return false;
    var ty = (a.type || 'text').toLowerCase();
    if (ty === 'checkbox' || ty === 'radio') return a.checked !== a.defaultChecked;
    if (/^(hidden|button|submit|reset|image|file|range|color|search)$/.test(ty)) return false;   // строка поиска — не ввод данных
    return a.value !== a.defaultValue;
  }
  function shown(e) {                                                         // элемент действительно на экране (не hidden / display:none / прозрачный)
    if (e.hidden || !e.getClientRects().length) return false;
    var cs = getComputedStyle(e), r = e.getBoundingClientRect();
    return cs.visibility !== 'hidden' && +cs.opacity !== 0 && r.width > 1 && r.height > 1;
  }
  function busy() {
    if (edited) return true;                                                  // правили contenteditable — до сохранения/ухода со страницы
    var els = document.querySelectorAll('input,textarea,select');
    for (var i = 0; i < els.length; i++) if (!els[i].disabled && !els[i].closest('[data-nodirty]') && fieldDirty(els[i])) return true;
    // 28.11.2026: курсор в поле ввода (человек начал печатать, значение ещё прежнее) и открытое окно — тоже «посреди действия»
    var a = document.activeElement;
    if (a && a !== document.body && !a.closest('[data-nodirty]') && (a.isContentEditable || a.tagName === 'TEXTAREA' || a.tagName === 'SELECT' ||
        (a.tagName === 'INPUT' && !/^(button|submit|reset|image|checkbox|radio|range|color|hidden)$/i.test(a.type || '')))) return true;
    if (document.fullscreenElement || document.webkitFullscreenElement) return true;
    var dl = document.querySelectorAll('dialog[open],[role="dialog"],[role="alertdialog"],[aria-modal="true"],.modal,.isheet');
    for (var j = 0; j < dl.length; j++) if (!dl[j].closest('[data-nodirty]') && shown(dl[j])) return true;
    return false;
  }
  addEventListener('input', function (e) { var t = e.target; if (t && t.isContentEditable && !t.closest('[data-nodirty]')) edited = true; }, true);
  addEventListener('submit', function () { edited = false; }, true);
  window.T14Saved = function () { edited = false; };                          // страница с contenteditable после сохранения снимает признак
  // место на странице — до перезагрузки в sessionStorage, после — обратно (страницы дорисовываются не сразу: несколько попыток до 6 с)
  function save() {
    try {
      var o = { p: location.pathname + location.search + location.hash, t: Date.now(), y: window.scrollY || 0, x: window.scrollX || 0, s: [], d: [] };
      var all = document.querySelectorAll('[id]');
      for (var i = 0; i < all.length && o.s.length < 20; i++) { var e = all[i]; if (e.scrollTop > 0 || e.scrollLeft > 0) o.s.push([e.id, e.scrollTop, e.scrollLeft]); }
      [].forEach.call(document.querySelectorAll('details[open][id]'), function (d) { if (o.d.length < 50) o.d.push(d.id); });
      sessionStorage.setItem(RK, JSON.stringify(o));
    } catch (e) { }
  }
  (function restore() {
    var o = null; try { o = JSON.parse(sessionStorage.getItem(RK) || 'null'); sessionStorage.removeItem(RK); } catch (e) { o = null; }
    if (!o || Date.now() - o.t > 120e3 || o.p !== location.pathname + location.search + location.hash) return;
    var stop = false, n = 0, waits = [0, 120, 300, 700, 1500, 3000, 6000];
    ['pointerdown', 'touchstart', 'wheel', 'keydown'].forEach(function (ev) { addEventListener(ev, function () { stop = true; }, { capture: true, passive: true, once: true }); });
    function put() {
      if (stop) return;
      (o.d || []).forEach(function (id) { var d = document.getElementById(id); if (d && d.tagName === 'DETAILS' && !d.open) d.open = true; });
      (o.s || []).forEach(function (s) { var e = document.getElementById(s[0]); if (e) { e.scrollTop = s[1]; e.scrollLeft = s[2]; } });
      if (o.y || o.x) window.scrollTo(o.x, o.y);
      if (++n < waits.length) setTimeout(put, waits[n] - waits[n - 1]);
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', put); else put();
  })();
  function go() {
    if (!pending || busy()) return false;                                     // посреди действия — ждём следующего тихого момента
    pending = ''; save(); location.reload(); return true;
  }
  function maybe() {                                                          // сейчас тихий момент?
    if (!pending) return;
    if (document.visibilityState === 'hidden') {                             // в фоне — чуть позже: если это уход на другую страницу, перезагрузка не перебьёт переход
      clearTimeout(hideT); hideT = setTimeout(function () { if (document.visibilityState === 'hidden') go(); }, 300); return;
    }
    if (lastTouch <= lastShow && Date.now() - lastShow < QUIET) return go(); // открыли / вернулись и ещё не трогали
    if (touched && Date.now() - lastTouch >= IDLE) return go();               // давно не трогали
    if (!touched && Date.now() - lastShow >= IDLE) return go();
  }
  ['pointerdown', 'touchstart', 'wheel', 'keydown'].forEach(function (ev) {   // «трогали экран» — касание, мышь, колесо, клавиши
    addEventListener(ev, function () { touched = true; lastTouch = Date.now(); }, { capture: true, passive: true });
  });
  addEventListener('scroll', function () { if (touched) lastTouch = Date.now(); }, { capture: true, passive: true });
  SWC.register('sw.js').then(function () { check(true); }, function () {});   // при открытии — проверить, нет ли новой версии
  function back() { lastShow = Date.now(); if (pending) maybe(); else check(true); }   // вернулись в приложение / вкладку
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') back(); else maybe();
  });
  addEventListener('pageshow', function (e) { if (e.persisted) back(); });   // страница из кэша «назад/вперёд» (Safari, Chrome)
  addEventListener('online', function () { check(true); });
  addEventListener('focus', function () { check(); });                        // окно браузера на компьютере снова в фокусе (не чаще раза в 30 с)
  setInterval(function () { if (document.visibilityState === 'visible') check(true); }, 10 * 60e3);   // раз в 10 минут
  setInterval(maybe, 30e3);                                                   // ждущая перезагрузка: «давно не трогали»
  SWC.addEventListener('controllerchange', function () {
    if (!hadController) { hadController = true; ctl0 = SWC.controller; if (!LS.get('t14.pwa.ready')) { LS.set('t14.pwa.ready', '1'); toast('Сайт сохранён на телефоне — теперь он открывается и без интернета.'); } return; }
    ctl0 = SWC.controller; pending = 'ver'; maybe();
  });
  // 09.12.2026, Т. В. (опрос: «загрузить всё локально и использовать — прям кнопкой „Загрузить на устройство“»): страница шлёт Service Worker'у
  //   'download-all' (весь портал, документы, данные — в кэш устройства), показывает ход и итог; кнопка — в «Профиль и настройки» (site.js → T14Offline).
  //   Без сети страницы открываются из копии, данные st/*.bin — последние полученные («данные от …»).
  (function () {
    var S = { supported: true, meta: null, dataAt: 0, plan: null, busy: false, n: 0, all: 0, bytes: 0, error: '', justDone: false }, subs = [], dog = 0, tries = 0, told = false;
    function emit() { subs.forEach(function (f) { try { f(S); } catch (e) { } }); }
    function send(m) { var c = SWC.controller; if (c) c.postMessage(m); else SWC.ready.then(function (r) { if (r.active) r.active.postMessage(m); }); }
    function dt(ms) { try { return new Date(ms).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }).replace(',', ''); } catch (e) { return ''; } }
    function watch() {      // Service Worker могли остановить (телефон усыпил) — продолжить: уже скачанное пропускается
      clearTimeout(dog); if (!S.busy) return;
      dog = setTimeout(function () { if (!S.busy) return; if (tries++ < 5) { send({ type: 'download-all' }); watch(); } else { S.busy = false; S.error = 'Загрузка прервалась — нажмите ещё раз, скачанное не пропадёт.'; emit(); } }, 90000);
    }
    function offlineNote() { if (told || navigator.onLine !== false || !S.dataAt) return; told = true; toast('Нет сети. Портал открыт из копии на устройстве, данные от ' + dt(S.dataAt) + '.'); }
    SWC.addEventListener('message', function (e) {
      var d = e.data || {}; if (typeof d.type !== 'string' || d.type.indexOf('offline-') !== 0) return;
      if (d.type === 'offline-progress') { tries = 0; S.busy = true; S.n = d.n; S.all = d.all; S.bytes = d.bytes; watch(); }
      else if (d.type === 'offline-done') { clearTimeout(dog); S.busy = false; S.justDone = !d.error; S.error = d.error || ''; if (d.meta) { S.meta = d.meta; S.dataAt = d.dataAt || S.dataAt; } }
      else if (d.type === 'offline-status') { S.meta = d.meta; S.dataAt = d.dataAt; S.plan = d.plan; if (d.busy && !S.busy) { S.busy = true; watch(); } offlineNote(); }
      else if (d.type === 'offline-cleared') { S.meta = null; S.dataAt = 0; S.justDone = false; S.error = ''; }
      emit();
    });
    window.T14Offline = {
      state: function () { return S; }, fmt: dt,
      on: function (f) { subs.push(f); return function () { subs = subs.filter(function (x) { return x !== f; }); }; },
      refresh: function () { send({ type: 'offline-status' }); },
      download: function () { if (S.busy) return; S.busy = true; S.error = ''; S.justDone = false; S.n = S.all = S.bytes = 0; tries = 0; emit();
        try { if (navigator.storage && navigator.storage.persist) navigator.storage.persist(); } catch (e) { }   // просим браузер не вычищать копию при нехватке места
        send({ type: 'download-all' }); watch(); },
      clear: function () { send({ type: 'offline-clear' }); }
    };
    addEventListener('offline', function () { told = false; send({ type: 'offline-status' }); });
    SWC.ready.then(function () { send({ type: 'offline-status' }); });
  })();
  window.T14Update = {
    state: function () { return { pending: pending, touched: touched, idle: Date.now() - lastTouch, shown: Date.now() - lastShow, busy: busy() }; },
    check: function () { check(true); },
    // свежие данные, а страница сама их не рисует: перезагрузить в тихий момент (новая версия важнее — её признак не затирается)
    soft: function (why) { if (!pending) pending = why || 'data'; maybe(); }
  };
  var standalone = navigator.standalone === true || (window.matchMedia && matchMedia('(display-mode: standalone)').matches);
  // Android (Chrome): offer to install the site as an app — it then updates itself from the site
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault(); if (LS.get('t14.pwa.inst')) return;
    setTimeout(function () { toast('Поставить «Фабрику» как приложение? Оно будет обновляться само.', 'Установить', function () { LS.set('t14.pwa.inst', '1'); e.prompt(); }, true); }, 4000);
  });
  var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

  // ---------- shared edits: this device's changes go to the server (encrypted); every day at 18:00 they join the main version ----------
  // sync.json: {url, tok, key} — the same Apps Script; the key exists only inside the encrypted site, the server keeps only ciphertext
  (function () {
    if (!window.crypto || !crypto.subtle || !window.fetch) return;
    var SCFG = null, KEY = null, busy = false, again = false, tmr = 0;
    function b64(u) { var s = ''; for (var i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); }
    function unb64(s) { var b = atob(s), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u; }
    function dev() {
      var d = LS.get('t14.dev');
      if (!d || !/^[0-9a-f]{24}$/.test(d)) { d = Array.prototype.map.call(crypto.getRandomValues(new Uint8Array(12)), function (b) { return (b < 16 ? '0' : '') + b.toString(16); }).join(''); LS.set('t14.dev', d); }
      return d;
    }
    function cfg() {
      if (KEY) return Promise.resolve(true);
      return fetch('sync.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (c) {
        if (!c || !c.url || !c.tok || !c.key) return false;
        return crypto.subtle.importKey('raw', unb64(c.key), { name: 'AES-GCM' }, false, ['encrypt']).then(function (k) { SCFG = c; KEY = k; return true; });
      }).catch(function () { return false; });
    }
    function hash(t) { return crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)).then(function (h) { return b64(new Uint8Array(h)).slice(0, 22); }); }
    function send() {
      var E = window.T14Edits; if (!E || !E.pending) return;
      if (busy) { again = true; return; }
      busy = true;
      var p = E.pending(), n = Object.keys(p).length, body = JSON.stringify(p), h0;
      hash(body + '|' + E.baseStamp()).then(function (h) {
        h0 = h;
        if (h === LS.get('t14.sync.h')) { if (n) E.setSync({ state: 'sent', at: Number(LS.get('t14.sync.t')) || 0 }); return 'same'; }
        if (!n && !LS.get('t14.sync.h')) return 'same';                    // nothing to send and nothing sent before
        return cfg().then(function (ok) {
          if (!ok) { E.setSync(null); return 'nocfg'; }                  // this build has no shared edits: they stay on the device, as before
          var d = dev(), msg = { v: 1, dev: d, who: device(), at: Date.now(), base: E.baseStamp(), page: location.pathname.split('/').pop() || 'index.html', edits: p };
          var iv = crypto.getRandomValues(new Uint8Array(12));
          var enc = n ? crypto.subtle.encrypt({ name: 'AES-GCM', iv: iv, additionalData: new TextEncoder().encode(d) }, KEY, new TextEncoder().encode(JSON.stringify(msg)))
                        .then(function (ct) { var u = new Uint8Array(12 + ct.byteLength); u.set(iv); u.set(new Uint8Array(ct), 12); return b64(u); })
                      : Promise.resolve('');
          return enc.then(function (data) {
            return fetch(SCFG.url, { method: 'POST', keepalive: data.length < 60000, headers: { 'Content-Type': 'text/plain;charset=utf-8' },
                                     body: JSON.stringify({ op: 'edits', tok: SCFG.tok, dev: d, n: n, data: data }) })
              .then(function (r) { return r.json(); }).then(function (r) {
                if (!r || !r.ok) throw new Error(r && r.error || 'нет ответа');
                LS.set('t14.sync.h', n ? h0 : ''); LS.set('t14.sync.t', String(Date.now()));
                E.setSync(n ? { state: 'sent', at: Date.now() } : null);
                if (n && !LS.get('t14.sync.told')) { LS.set('t14.sync.told', '1'); toast('Правки отправлены. Каждый день в 18:00 они вносятся в общий вариант — тогда их увидят все.'); }
                return 'sent';
              });
          });
        });
      }).catch(function () { var E2 = window.T14Edits; if (n && E2) E2.setSync({ state: 'wait' }); })
        .then(function () { busy = false; if (again) { again = false; later(1500); } });
    }
    function later(ms) { clearTimeout(tmr); tmr = setTimeout(send, ms); }
    function start() {
      var E = window.T14Edits; if (!E || !E.ready) return;
      E.ready().then(function () {
        E.on(function (why) { if (why !== 'preview') later(4000); });
        later(2500);
        window.addEventListener('online', function () { later(1000); });
        document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden') { clearTimeout(tmr); send(); } else later(3000); });
        setInterval(function () { if (navigator.onLine !== false) send(); }, 10 * 60e3);
      }).catch(function () {});
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
  })();
  function ready(fn) { if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fn); else fn(); }

  // ---------- notifications about new versions (Web Push) ----------
  // push.json: {url, key} — the «Фабрика — уведомления» Google Apps Script and its VAPID public key (served encrypted like the rest of the site)
  var canPush = window.isSecureContext && 'PushManager' in window && 'Notification' in window;
  var CFG = null, bellBtn = null, cfgReady = canPush ? fetch('push.json', { cache: 'no-cache' }).then(function (r) { return r.ok ? r.json() : null; })
    .then(function (c) {
      CFG = c && c.url && c.key ? c : null; if (!CFG) return null;
      // 29.10.2026 (VapidPkHashMismatch): the server's current key wins — it is recreated if the script's properties are lost, the copy in push.json may be old
      return Promise.race([fetch(CFG.url, { cache: 'no-cache' }).then(function (r) { return r.json(); }), new Promise(function (ok, no) { setTimeout(no, 8000); })])
        .then(function (j) { if (j && j.ok && typeof j.key === 'string' && j.key.length > 80) CFG.key = j.key; }, function () {}).then(function () { return CFG; });
    }).catch(function () { return null; }) : Promise.resolve(null);
  function u8(s) { s = s.replace(/-/g, '+').replace(/_/g, '/'); while (s.length % 4) s += '='; var b = atob(s), a = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a; }
  function device() { var u = navigator.userAgent; return (/iPhone/.test(u) ? 'iPhone' : /iPad/.test(u) || ios ? 'iPad' : /Android/.test(u) ? 'Android' : /Windows/.test(u) ? 'Windows' : /Mac/.test(u) ? 'Mac' : 'другое') + (standalone ? ', иконка' : ', браузер'); }
  function api(op, sub) {
    return fetch(CFG.url, { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify({ op: op, sub: sub.toJSON ? sub.toJSON() : sub, ua: device(), tok: LS.get('t14.tok') || undefined }) })
      .then(function (r) { return r.json(); }).then(function (j) { if (!j || !j.ok) throw new Error(j && (j.error || (j.codes ? 'служба уведомлений ответила ' + Object.keys(j.codes).join(', ') + (j.why ? ' (' + j.why + ')' : '') : '')) || 'сервер уведомлений не ответил'); return j; });
  }
  function swReg() { return navigator.serviceWorker.ready; }
  function current() { return swReg().then(function (r) { return r.pushManager.getSubscription(); }); }
  // the key a subscription was made with (base64url); '' if the browser does not tell
  function keyOf(s) {
    try { var k = s.options && s.options.applicationServerKey; if (!k) return ''; var a = new Uint8Array(k), b = ''; for (var i = 0; i < a.length; i++) b += String.fromCharCode(a[i]);
      return btoa(b).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, ''); } catch (e) { return ''; }
  }
  function stale(s) { return !!s && CFG && (keyOf(s) || LS.get('t14.push.key') || '') !== CFG.key; }
  function subscribe(r) {
    var old = null;
    return r.pushManager.getSubscription().then(function (s) {
      if (stale(s)) { old = s.toJSON(); return s.unsubscribe().then(function () { return null; }); }   // made with another key — the push service would answer VapidPkHashMismatch
      return s;
    }).then(function (s) { return s || r.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: u8(CFG.key) }); })
      .then(function (s) {
        if (old) api('unsub', old).catch(function () {});   // the old record off the server
        return api('sub', s).then(function () { LS.set('t14.push', '1'); LS.set('t14.push.key', CFG.key); LS.set('t14.push.t', String(Date.now())); return s; });
      });
  }
  function enable() {          // runs from a tap: the permission request must come first (iOS)
    return Notification.requestPermission().then(function (p) { if (p !== 'granted') throw new Error(p === 'denied' ? 'denied' : 'dismissed'); return swReg(); }).then(subscribe);
  }
  function disable() {
    return current().then(function (s) { if (s) return api('unsub', s).catch(function () {}).then(function () { return s.unsubscribe(); }); })
      .then(function () { LS.set('t14.push', ''); });
  }
  function test() {          // a tap: an old subscription is renewed first
    return swReg().then(function (r) { return r.pushManager.getSubscription().then(function (s) { if (!s) throw new Error('телефон не подписан'); return stale(s) ? subscribe(r) : s; }); })
      .then(function (s) { return api('test', s); })
      .then(function () { toast('Отправлено — уведомление придёт через несколько секунд.'); }, fail);
  }
  function fail(e) {
    var m = e && e.message || String(e);
    toast(m === 'denied' ? 'Уведомления запрещены. Разрешите их для «Фабрики» в настройках телефона и нажмите ещё раз.' :
          m === 'dismissed' ? 'Разрешение не дано — уведомления не включены.' : (/устройств/.test(m) ? 'Не получилось: ' + m + ' (больше 10). Напишите администратору — старые устройства снимут.' : 'Не получилось: ' + m + '. Проверьте интернет.')   /* 15.11.2026: «слишком много устройств» — не про интернет */, null, null, true);
    bell();
  }
  function on() { return canPush && Notification.permission === 'granted' && !!LS.get('t14.push'); }
  // a personal login after the phone was subscribed: tell the server whose phone it is (for messages to people and the chat)
  window.addEventListener('t14acct', function () { if (on()) cfgReady.then(function () { if (CFG) current().then(function (s) { if (s) api('sub', s).catch(function () {}); }); }); });
  // on open: a subscription made with an old key is renewed by itself; if the browser wants a tap for that, the bell shows «off» and one tap fixes it
  cfgReady.then(function () {
    if (!CFG || !on()) return;
    swReg().then(function (r) { return r.pushManager.getSubscription().then(function (s) { if (stale(s)) return subscribe(r).then(bell, function () { LS.set('t14.push', ''); bell(); }); }); }).catch(function () {});
  });
  function bell() {
    if (!bellBtn) return;
    bellBtn.classList.toggle('on', on()); bellBtn.setAttribute('aria-pressed', on() ? 'true' : 'false');
    bellBtn.title = on() ? 'Уведомления включены' : 'Уведомления о новых версиях';
  }
  function offer() {
    toast('Присылать уведомление, когда выходит новая версия сайта?', [['Включить', function () {
      enable().then(function () { bell(); toast('Уведомления включены.', [['Проверить', test]], null, true); }, fail);
    }]], null, true);
  }
  function pushMenu() {
    if (!canPush) {
      toast(ios && !standalone ? 'На iPhone и iPad уведомления приходят только в приложение-иконку: «Поделиться» → «На экран „Домой“», затем откройте иконку и нажмите колокольчик.'
                               : 'Этот браузер не получает уведомления. Откройте сайт в Chrome или Safari.', null, null, true);
      return;
    }
    cfgReady.then(function () {
      if (!CFG) { toast('Нет связи с сервером уведомлений — проверьте интернет.'); return; }
      if (Notification.permission === 'denied') { fail(new Error('denied')); return; }
      if (on()) toast('Уведомления о новых версиях включены.', [['Проверить', test], ['Выключить', function () {
        disable().then(function () { bell(); toast('Уведомления выключены.'); }, fail);
      }]], null, true);
      else offer();
    });
  }
  if (canPush) cfgReady.then(function () {         // keep the subscription known to the server; re-subscribe after a key change
    if (!CFG || Notification.permission !== 'granted' || !LS.get('t14.push')) return;
    current().then(function (s) {
      if (!s) { LS.set('t14.push', ''); bell(); return; }
      if (LS.get('t14.push.key') !== CFG.key || Date.now() - Number(LS.get('t14.push.t') || 0) > 7 * 864e5) return swReg().then(subscribe);
    }).catch(function () {});
  });
  ready(function () {
    var anchor = document.getElementById('pagesBtn');             // the bell lives in the toolbar of the 3D page
    if (!anchor || !(canPush || (ios && !standalone))) return;
    var css = document.createElement('style');
    css.textContent = '#pushBtn.on .bell{fill:currentColor}';
    document.head.appendChild(css);
    bellBtn = document.createElement('button'); bellBtn.type = 'button'; bellBtn.className = 'iconbtn'; bellBtn.id = 'pushBtn';
    bellBtn.setAttribute('aria-label', 'Уведомления о новых версиях');
    bellBtn.innerHTML = '<svg viewBox="0 0 20 20" aria-hidden="true"><path class="bell" d="M10 3c-2.6 0-4.5 2-4.5 4.6v2.9L4 13.5h12l-1.5-3V7.6C14.5 5 12.6 3 10 3z" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linejoin="round"/>' +
      '<path d="M8.1 15.6a2 2 0 0 0 3.8 0" stroke="currentColor" stroke-width="1.5" fill="none" stroke-linecap="round"/></svg>';
    anchor.parentNode.insertBefore(bellBtn, anchor);
    bellBtn.addEventListener('click', pushMenu); bell();
    // once, in the installed app: offer notifications a little after start
    if (canPush && standalone && !LS.get('t14.push.ask')) cfgReady.then(function () {
      if (!CFG || Notification.permission !== 'default' || on()) return;
      setTimeout(function () { if (box && !box.hidden) return; LS.set('t14.push.ask', '1'); offer(); }, 9000);
    });
  });
  ready(function () {
    if (ios && !standalone && !LS.get('t14.pwa.hint')) setTimeout(function () {
      toast('Чтобы поставить как приложение: «Поделиться» → «На экран „Домой“».', 'Понятно', function () { LS.set('t14.pwa.hint', '1'); }, true);
    }, 7000);
    var data = document.getElementById('arch-data'), lead = document.querySelector('p.lead');
    if (!data || !lead || !window.caches) return;
    var docs = JSON.parse(data.textContent).docs, files = docs.map(function (d) { return new URL('archive/' + d.file, location.href).href; });
    var total = docs.reduce(function (s, d) { return s + (d.size || 0); }, 0);
    var bar = document.createElement('div');
    bar.style.cssText = 'display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:12px 0 4px;font-size:14px';
    var st = document.createElement('span'); st.style.minWidth = '0';
    var btn = document.createElement('button'); btn.type = 'button'; btn.className = 'btn';
    btn.textContent = 'Сохранить весь архив на телефон · ' + Math.round(total / 1048576) + ' МБ';
    bar.appendChild(st); bar.appendChild(btn); lead.parentNode.insertBefore(bar, lead.nextSibling);
    function status() {
      return caches.open('t14-docs').then(function (c) { return c.keys(); }).then(function (keys) {
        var have = {}; keys.forEach(function (k) { have[k.url] = 1; });
        var n = files.filter(function (f) { return have[f]; }).length;
        // 10.12.2026 (приёмка, п. 2): вверху страницы «71 документов» (без старых редакций), здесь было «из 80» (все файлы, с редакциями) — счёт один: документы, как на странице;
        //   файлы старых редакций сохраняются вместе с ними, но в счёт «документов» не входят
        var mi = docs.map(function (d, i) { return d.alt_of ? -1 : i; }).filter(function (i) { return i >= 0; }), nm = mi.filter(function (i) { return have[files[i]]; }).length;
        st.textContent = 'Без интернета открываются: ' + nm + ' из ' + mi.length + ' документов' + (files.length > mi.length ? ' (и старые редакции: ' + (n - nm) + ' из ' + (files.length - mi.length) + ')' : '') + '.';
        btn.hidden = n === files.length; return have;
      });
    }
    status();
    btn.onclick = function () {
      btn.disabled = true;
      status().then(function (have) {
        var todo = files.filter(function (f) { return !have[f]; }), i = 0, bad = 0;
        return caches.open('t14-docs').then(function (c) {
          function next() {
            if (i >= todo.length) return Promise.resolve();
            btn.textContent = 'Сохраняю ' + (i + 1) + ' из ' + todo.length + '…';
            return c.add(todo[i]).catch(function () { bad++; }).then(function () { i++; return next(); });
          }
          return next();
        }).then(function () {
          btn.disabled = false; btn.textContent = 'Сохранить весь архив на телефон';
          status(); toast(bad ? 'Сохранено, кроме ' + bad + ' док. — проверьте интернет и нажмите ещё раз.' : 'Весь архив сохранён на телефоне.');
        });
      });
    };
  });
})();
