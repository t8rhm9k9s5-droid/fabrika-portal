/* «Фабрика» — зашифрованная версия для открытого хостинга (GitHub Pages). Версия __VERSION__
   Все файлы сайта лежат на хостинге зашифрованными (AES-256-GCM, ключ из пароля через PBKDF2-SHA256).
   Этот обработчик расшифровывает их на телефоне: ключ хранится только на устройстве (IndexedDB, без возможности выгрузки).
   Без ключа на любой странице открывается вход. Всё, кроме документов архива, сохраняется на телефоне сразу после входа. */
const VERSION = '__VERSION__';
const CORE = 't14-core-' + VERSION, DOCS = 't14-docs', PUB = 't14-public';
const BASE = new URL('./', self.location).href;
const OFF_PLAN = __OFFPLAN__;   // 09.12.2026: что скачает «Загрузить на устройство» ({n файлов, mb}; без fsu/) — до ограничений доступа человека
const PUBLIC = new Set(['sw.js', 'manifest.webmanifest', 'm.bin', '404.html', 'login.html', 'fabrika.apk', 'applink.js']);   // applink.js: «Приложение для Android» в меню (24.10.2026)
const isPublic = p => PUBLIC.has(p) || p.startsWith('b/') || p.startsWith('icons/') || p.startsWith('k/') || p.startsWith('wx/') || p.startsWith('st/') || p.startsWith('menutest/') || p.startsWith('gtest/');   // 29.11.2026: тестовая копия /gtest/ — своё приложение, основной SW её не трогает (Safari открывал «Такой страницы нет»)   // 15.11.2026: тест меню — отдельное приложение, не через портал   // st/q.php: анонимная статистика устройств для «Качество: Авто» (26.10.2026)   // wx/f.php: погода Яндекса с сервера (26.10.2026)   // k/<id>.bin: the site key for each personal login (wrapped by the person's key)

// ---------- key and map in IndexedDB ----------
// 21.11.2026 (аудит): одно соединение с базой на весь Service Worker — раньше каждое фото «Сайта» после сна SW открывало базу заново
let IDB = null;
function idb() {
  if (IDB) return IDB;
  IDB = new Promise((ok, bad) => { const r = indexedDB.open('t14', 1); r.onupgradeneeded = () => r.result.createObjectStore('kv');
    r.onsuccess = () => { const db = r.result; db.onclose = () => { IDB = null; }; db.onversionchange = () => { try { db.close(); } catch (e) { } IDB = null; }; ok(db); };
    r.onerror = () => { IDB = null; bad(r.error); }; });
  return IDB;
}
async function kvGet(k) { const db = await idb(); return new Promise((ok, bad) => { const r = db.transaction('kv').objectStore('kv').get(k); r.onsuccess = () => ok(r.result); r.onerror = () => bad(r.error); }); }
async function kvSet(k, v) { const db = await idb(); return new Promise((ok, bad) => { const t = db.transaction('kv', 'readwrite'); t.objectStore('kv').put(v, k); t.oncomplete = () => ok(); t.onerror = () => bad(t.error); }); }
async function kvPut(o) { const db = await idb(); return new Promise((ok, bad) => { const t = db.transaction('kv', 'readwrite'), st = t.objectStore('kv'); for (const k in o) st.put(o[k], k); t.oncomplete = () => ok(); t.onerror = () => bad(t.error); }); }   // several keys in one transaction
// 09.12.2026 (ревью): удалить все ключи с префиксом (подкарты разделов mp:*, закрытые кэши sc:*)
async function kvDelPrefix(pre) { const db = await idb(); return new Promise(ok => { const t = db.transaction('kv', 'readwrite'), st = t.objectStore('kv'), r = st.openKeyCursor ? st.openKeyCursor() : st.openCursor();
  r.onsuccess = () => { const c = r.result; if (!c) return; if (typeof c.key === 'string' && c.key.startsWith(pre)) st.delete(c.key); c.continue(); }; t.oncomplete = () => ok(); t.onerror = () => ok(); t.onabort = () => ok(); }); }
async function kvDel(k) { const db = await idb(); return new Promise(ok => { const t = db.transaction('kv', 'readwrite'); t.objectStore('kv').delete(k); t.oncomplete = () => ok(); t.onerror = () => ok(); }); }

let ST = null, STP = null;                         // {key, map} in memory; STP — одно чтение на все одновременные запросы (21.11.2026, аудит)
async function state() {
  if (ST) return ST;
  if (STP) return STP;
  STP = (async () => {
    const key = await kvGet('key'), map = await kvGet('map');
    if (key instanceof CryptoKey && map) ST = { key, map, docs: new Set(map.docs), sets: (await kvGet('sets')) || {} };   // 15.11.2026: Safari может отдать Service Worker'у не ключ
    return ST;
  })();
  try { return await STP; } finally { STP = null; }
}
async function decrypt(key, buf) {
  const iv = new Uint8Array(buf, 0, 12), ct = new Uint8Array(buf, 12);
  return crypto.subtle.decrypt({ name: 'AES-GCM', iv }, key, ct);
}
// 15.11.2026: доступ по группам — k/<id>.bin = 32 байта ключа сайта, дальше JSON {набор групп: ключ hex} (без групп — только ключ сайта)
async function keyring() {                       // the personal keyring of this device: {key, sets} or null
  const uk = await kvGet('uk'), id = await kvGet('uid');
  if (!uk || !id) return null;
  const r = await fetch(BASE + 'k/' + id + '.bin', { cache: 'no-cache' });
  if (!r.ok) return null;
  const buf = await r.arrayBuffer();
  const raw = new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: new Uint8Array(buf, 0, 12), additionalData: new TextEncoder().encode('fabrika-kr') }, uk, new Uint8Array(buf, 12)));
  const key = await crypto.subtle.importKey('raw', raw.slice(0, 32), 'AES-GCM', false, ['decrypt']), sets = {};   // saved by the caller together with the map
  if (raw.length > 32) {
    const j = JSON.parse(new TextDecoder().decode(raw.slice(32)));
    for (const s in j) sets[s] = await crypto.subtle.importKey('raw', new Uint8Array(j[s].match(/../g).map(h => parseInt(h, 16))), 'AES-GCM', false, ['decrypt']);
  }
  return { key, sets };
}
async function rekey() { const k = await keyring(); return k && k.key; }   // the site key has changed: a personal login gets the new one by itself
const fkey = (st, f) => (f[3] ? (st.sets || {})[f[3]] : st.key);           // a group page — the key of its set; a common one — the site key
// 10.12.2026 (ревью SITE-1): ключи групп устройства — только этого входа. Есть личный вход (uk/uid) — из k/<id>.bin; связи нет — прежние;
//   личного входа нет (вышел, общий пароль) — НИКАКИХ. Раньше общий пароль после выхода «Продаж» оставлял их ключи — разделы были открыты.
async function setsNow() {
  if (!(await kvGet('uk')) || !(await kvGet('uid'))) return {};
  try { const kr = await keyring(); if (kr) return kr.sets; } catch (e) { /* нет связи — прежние */ }
  return (await kvGet('sets')) || {};
}
// расшифрованные страницы разделов, ключей которых у устройства больше нет, — из всех кэшей (версии портала, документы, «Загрузить на устройство»)
async function dropClosed(st) {
  if (!st || !st.map || !st.map.files) return;
  for (const n of await caches.keys()) {
    if (!(n.startsWith('t14-core-') || n === DOCS || n === 't14-data')) continue;
    const c = await caches.open(n);
    for (const q of await c.keys()) { const p = relPath(new URL(q.url)), f = p !== null && st.map.files[p]; if (f && f[3] && !fkey(st, f)) await c.delete(q); }
  }
}
const lost = (a, b) => Object.keys(a || {}).some(k => !(b || {})[k]);   // у устройства пропал хоть один набор групп
// 10.12.2026 (доступ по группам, волна 3): экран закрытого раздела — понятный текст и кнопка запроса (лист «Запросить доступ» на главной)
const NOGROUP = p => new Response('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark"><title>Раздел закрыт</title>' +
  '<div style="font:16px/1.45 -apple-system,system-ui,sans-serif;padding:max(24px,env(safe-area-inset-top)) 20px 24px;max-width:520px;margin:0 auto"><p style="font-size:20px;font-weight:600;margin:24px 0 8px">Раздел открыт только своей группе</p>' +
  '<p style="margin:0 0 20px;opacity:.75">Чтобы его видеть, запросите доступ у Т. В. — запрос уйдёт ему в Telegram.</p>' +
  '<p><a href="' + BASE + 'home.html#dostup=' + encodeURIComponent(p || '') + '" style="display:inline-block;padding:12px 18px;border-radius:12px;background:#0a84ff;color:#fff;text-decoration:none;font-weight:600">Запросить доступ</a>' +
  '<a href="' + BASE + 'home.html" style="display:inline-block;padding:12px 6px;margin-left:12px;color:#0a84ff;text-decoration:none">На главную</a></p></div>',
  { status: 403, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
async function loadMap(key) {                     // the newest map from the host; throws if the password no longer fits
  const r = await fetch(BASE + 'm.bin', { cache: 'no-cache' });
  if (!r.ok) throw new Error('m.bin ' + r.status);
  return JSON.parse(new TextDecoder().decode(await decrypt(key, await r.arrayBuffer())));
}
// 21.11.2026 (аудит): карта может быть разделена — m.bin (портал, ~20 КБ) и части по разделам: {parts: {'fsu/': 'mf.bin', …}}.
//   Часть грузится при первом обращении к разделу, хранится в памяти и в базе (ключ — имя части и версия карты). Без parts — как раньше.
const PARTS = {};
async function need(st, p) {
  if (st.map.files[p] || !st.map.parts) return;
  const pre = Object.keys(st.map.parts).filter(x => p.startsWith(x)).sort((a, b) => b.length - a.length)[0]; if (!pre) return;
  const nm = st.map.parts[pre], id = nm + '@' + st.map.v;
  if (!PARTS[id]) PARTS[id] = (async () => {
    let fl = null, zl = null; try { const c = await kvGet('mp:' + nm); if (c && c.v === st.map.v) { fl = c.files; zl = c.z || null; } } catch (e) { }
    if (!fl) { const r = await fetch(BASE + nm, { cache: 'no-cache' }); if (!r.ok) throw new Error(nm + ' ' + r.status); const j = JSON.parse(new TextDecoder().decode(await decrypt(st.key, await r.arrayBuffer()))); fl = j.files || {}; zl = j.z || null; try { await kvSet('mp:' + nm, { v: st.map.v, files: fl, z: zl }); } catch (e) { } }
    return { fl, zl };
  })().catch(e => { delete PARTS[id]; throw e; });
  const { fl, zl } = await PARTS[id];
  for (const k in fl) if (!st.map.files[k]) st.map.files[k] = fl[k];
  if (zl) { if (!st.map.z) st.map.z = {}; for (const k in zl) if (!st.map.z[k]) st.map.z[k] = zl[k]; }   // 29.11.2026 (агент skorost): сжатые копии файлов части
}
// 29.11.2026 (агент skorost, «на 1–2 Мбит/с должно летать»): страницы, скрипты и данные лежат на хостинге ещё и сжатыми (map.z: путь → блок
//   со сжатым gzip содержимым, тот же ключ). Зашифрованный блок хостинг сжать не может, поэтому раньше sales.html (1,3 МБ) качался целиком —
//   ~7 с на 1,5 Мбит/с; сжатый — 0,23 МБ. Нет DecompressionStream (старый Safari) или сжатый блок не открылся — прежний блок f[0].
//   Имя блока версии (X-T14-Blob) — по-прежнему f[0]: кэш, сверка документов и перенос из прошлой версии не меняются.
const ZOK = typeof DecompressionStream === 'function';
async function gunzip(buf) { return new Response(new Response(buf).body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer(); }
async function plain(st, p) {                     // decrypted response for a site path
  await need(st, p);
  const f = st.map.files[p], k = fkey(st, f);
  if (!k) throw new Error(p + ' — раздел другой группы');
  let body = null;
  const zb = ZOK && st.map.z && st.map.z[p];      // 29.11.2026 (агент skorost): сначала сжатый блок
  if (zb) { try { const rz = await fetch(BASE + 'b/' + zb); if (rz.ok) { body = await gunzip(await decrypt(k, await rz.arrayBuffer())); if (body.byteLength !== f[2]) body = null; } } catch (e) { body = null; } }
  if (!body) {
    const r = await fetch(BASE + 'b/' + f[0]);
    if (!r.ok) throw new Error(p + ' ' + r.status);
    body = await decrypt(k, await r.arrayBuffer());
  }
  const h = { 'Content-Type': f[1], 'Content-Length': String(body.byteLength), 'X-T14-Blob': f[0] };   // the blob name = the version of the file
  if (CSP_TYPES.test(f[1] || '')) { h[CSP_HDR] = await cspFor(body); h['X-T14-CSP'] = CSP_V; h['X-Frame-Options'] = 'SAMEORIGIN'; h['X-Content-Type-Options'] = 'nosniff'; }   // 09.12.2026: политика — по тексту страницы (хэши её скриптов)   // 21.11.2026: CSP — сразу, без второго копирования страницы
  return new Response(body, { status: 200, headers: h });
}
// 15.11.2026 (облачный браузер Рекса: «Quota exceeded.» при входе): места в браузере мало — сохраняем, сколько влезает, вход не ломаем;
//   остальные страницы расшифровываются с хостинга при открытии (serve0), как документы архива.
const isQuota = e => !!e && (e.name === 'QuotaExceededError' || /quota/i.test(String(e.message || e)));
async function precache(st, report, prev, until) {  // prev: the map of the version on the phone — its unchanged files are copied, not downloaded; until — не дольше этого времени
  let full = false;
  const c = await caches.open(CORE), pre = st.map.pre.filter(p => st.map.files[p] && fkey(st, st.map.files[p]));   // разделы чужих групп на телефон не сохраняются
  const olds = prev && prev.files ? await Promise.all((await caches.keys()).filter(k => k.startsWith('t14-core-') && k !== CORE).map(k => caches.open(k))) : [];
  let done = 0;
  const N = until ? 2 : 6;                         // 20.11.2026, срочно (Т. В.: «плохо грузится, не могу запустить»): фоном — по 2 файла и только пока страница ничего не просит
  for (let i = 0; i < pre.length; i += N) {
    if (until) { while (Date.now() - LAST_REQ < 4000 && Date.now() <= until) await new Promise(r => setTimeout(r, 500)); if (Date.now() > until) { full = true; break; } }
    await Promise.all(pre.slice(i, i + N).map(async p => {
      if (until && Date.now() > until) full = true;
      if (!full && !(await c.match(BASE + p))) {
        let r = null;
        // 10.12.2026 (ревью P4-16): из прошлой версии — только копия с тем же блоком (X-T14-Blob); карта на устройстве могла обновиться раньше файлов («Загрузить на устройство»)
        if (olds.length && prev.files[p] && prev.files[p][0] === st.map.files[p][0]) for (const oc of olds) { const o = await oc.match(BASE + p); if (o && o.headers.get('X-T14-Blob') === st.map.files[p][0]) { r = o; break; } }
        try { await c.put(BASE + p, r || await plain(st, p)); } catch (e) { if (isQuota(e)) full = true; else throw e; }
      }
      done++; if (report) report(done, pre.length);
    }));
  }
  return { partial: full };
}

// ---------- life cycle ----------
// 15.11.2026 (Т. В.: «Safari и Рекс не могут зайти»): установка новой версии не должна срываться ни на чём — ни на месте, ни на связи, ни на
//   долгой загрузке. Раньше она скачивала весь сайт (~300 МБ) прямо при установке: в Safari не успевала, в облачном браузере не хватало места —
//   установка срывалась, и браузер навсегда оставался на старой версии со старой страницей входа. Теперь при установке — не дольше 20 с,
//   остальное докачивается фоном при открытии страниц (fillLater), а чего нет в кэше — расшифровывается с хостинга.
async function refresh(until) {                     // a new version on a device that is signed in: the newest map (and keys), the cache filled as far as time and space allow
  const key = await kvGet('key');
  if (!(key instanceof CryptoKey)) return;
  // 15.11.2026: пока шла проверка старого ключа, человек мог войти заново — новый ключ (он открывает карту сайта) не стираем
  const signOut = async () => { try { const cur = await kvGet('key'); if (cur) { await loadMap(cur); return; } } catch (e0) { /* старый ключ — стираем */ }
    await kvDel('key'); await kvDel('map'); await kvDel('sets'); ST = null;
    // 10.12.2026 (аудит): доступ снят (ключ сайта сменился, личного ключа нет) — расшифрованные копии страниц и документов с устройства тоже убрать
    try { await kvDelPrefix('mp:'); await kvDelPrefix('sc:'); for (const k in PARTS) delete PARTS[k]; for (const k of await caches.keys()) if (k.startsWith('t14-core-') || k === DOCS || k === OFFC) await caches.delete(k); } catch (e6) { } };
  let k = key, map = null, kr = null;
  try { map = await loadMap(key); }
  catch (err) {
    if (!(err && err.name === 'OperationError')) throw err;
    // the site key changed: a personal login opens the new one; otherwise sign in again
    let k2 = null; try { kr = await keyring(); k2 = kr && kr.key; } catch (e2) { k2 = null; }
    if (k2) { try { map = await loadMap(k2); k = k2; } catch (e3) { if (!(e3 && e3.name === 'OperationError')) throw e3; } }
    if (!map) { await signOut(); return; }
  }
  // ключи групп — свежие с каждой версией: выдали или сняли группу — телефон узнаёт при следующем обновлении
  if (!kr) { try { kr = await keyring(); } catch (e4) { kr = null; } }
  const was = (await kvGet('sets')) || {}, hasUk = !!(await kvGet('uk')) && !!(await kvGet('uid'));
  const sets = kr ? kr.sets : (hasUk ? was : {});   // 10.12.2026 (ревью SITE-1): без личного входа ключей групп нет (прежние — от вышедшего)
  const next = { key: k, map, docs: new Set(map.docs), sets };
  try { await precache(next, null, await kvGet('map'), until); } catch (e5) { /* связь или место — докачается позже */ }
  await kvPut({ key: k, map, sets }); ST = next;
  if (lost(was, sets)) try { await dropClosed(next); } catch (e7) { /* */ }
}
self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const pub = async () => { const pc = await caches.open(PUB); await pc.put(BASE + 'login.html', await fetch(BASE + 'login.html', { cache: 'reload' })); };
    try { await pub(); } catch (e0) { try { await dropOld(true); await caches.delete(PUB); await pub(); } catch (e1) { /* без копии — страница входа берётся из сети */ } }
    try { await refresh(Date.now() + 8000); } catch (err) { /* ключ и карта остаются прежними */ }   // 20.11.2026: установка не дольше ~8 с, остальное — фоном
    await self.skipWaiting();
  })());
});
let FILLED = 0, LAST_REQ = 0;   // LAST_REQ: когда страница последний раз что-то просила — фоновая докачка уступает ей сеть
async function coreFull(st) {   // новая версия докачана целиком — прошлую можно убрать
  const c = await caches.open(CORE); for (const p of st.map.pre) { if (st.map.files[p] && fkey(st, st.map.files[p]) && !(await c.match(BASE + p))) return false; } return true;
}
function fillLater(e) {                            // докачать сайт в кэш фоном, понемногу: не чаще раза в 2 минуты, не дольше 25 с за раз
  if (Date.now() - FILLED < 120000) return; FILLED = Date.now();
  e.waitUntil((async () => { try { await new Promise(r => setTimeout(r, 3000)); const st = await state(); if (st) { const r = await precache(st, null, null, Date.now() + 20000); if (r && !r.partial && await coreFull(st)) await dropOld(false); } } catch (x) { /* в другой раз */ } })());
}
// 21.11.2026 (Рекс CG-56, блокер офлайна): прошлая версия сайта на телефоне держится, пока новая не докачана целиком —
//   без связи сразу после обновления страницы открываются из неё. Удаляются только версии старше прошлой; прошлая — когда новая полная.
async function oldCores() { return (await caches.keys()).filter(k => k.startsWith('t14-core-') && k !== CORE).sort(); }
async function dropOld(keepPrev) { const o = await oldCores(); for (const k of (keepPrev ? o.slice(0, -1) : o)) await caches.delete(k); }
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    await dropOld(true);
    await self.clients.claim();
  })());
});
// 28.11.2026 (CodeQL js/missing-origin-check 1629): сообщения — только от страниц своего сайта (у Service Worker'а и так только свои клиенты,
//   проверка — вторая стена). js/remote-property-injection 1627: id набора групп — только вида «sales», «prod+sales» (access.set_id).
const validSetId = s => typeof s === 'string' && s.length <= 120 && /^[a-z0-9_]+(\+[a-z0-9_]+)*$/.test(s) && s !== '__proto__' && s !== 'constructor' && s !== 'prototype';
self.addEventListener('message', e => {
  if (e.origin && e.origin !== self.location.origin) return;
  const d = e.data || {}, src = e.source;
  if (d.type === 'unlock') e.waitUntil((async () => {
    try {
      ST = null;
      // 15.11.2026 (Safari на iPhone: «Argument 2 ('key') to SubtleCrypto.decrypt must be an instance of CryptoKey»): ключ приходит в самом
      //   сообщении — не ждём, успела ли страница записать его в IndexedDB и не стёр ли его параллельно старый обработчик
      let key = null;
      if (d.raw && (d.raw.byteLength === 32)) { key = await crypto.subtle.importKey('raw', d.raw, 'AES-GCM', false, ['decrypt']); await kvSet('key', key); }
      else key = await kvGet('key');
      if (!(key instanceof CryptoKey)) throw new Error('Страница входа устарела — обновите страницу (потяните вниз) и войдите ещё раз.');
      // ключи наборов групп — тоже в сообщении (Safari не даёт Service Worker'у ключи, записанные страницей)
      // 10.12.2026 (ревью SITE-1): набор ключей групп ЗАМЕНЯЕТСЯ всегда — из сообщения, иначе по личному входу устройства (setsNow), иначе пустой
      const was = (await kvGet('sets')) || {};
      let sets = {};
      if (d.sets && typeof d.sets === 'object') {
        for (const s of Object.keys(d.sets)) if (validSetId(s) && /^[0-9a-f]{64}$/.test(d.sets[s])) sets[s] = await crypto.subtle.importKey('raw', new Uint8Array(d.sets[s].match(/../g).map(h => parseInt(h, 16))), 'AES-GCM', false, ['decrypt']);
      } else sets = await setsNow();
      await kvSet('sets', sets);
      const map = await loadMap(key), prev = await kvGet('map');
      const next = { key, map, docs: new Set(map.docs), sets };
      if (lost(was, sets)) try { await dropClosed(next); } catch (e7) { /* */ }
      const pc = await precache(next, (n, all) => src && src.postMessage({ type: 'progress', n, all }), prev, Date.now() + 5000);   // 20.11.2026 (Т. В.: «не могу запустить»): вход не ждёт сохранения сайта — не дольше 5 с, остальное фоном (fillLater), чего нет в кэше — с хостинга
      await kvSet('map', map); ST = next;
      src && src.postMessage({ type: 'unlocked', partial: !!(pc && pc.partial) });
    } catch (err) { src && src.postMessage({ type: 'error', text: String(err && err.message || err) }); }
  })());
  // 09.12.2026 (ревью, п. 3): блокировка стирает ключ сайта, карты (и подкарты разделов mp:*), токен входа (tokx) и закрытые кэши (sc:*).
  //   uk/uid (личный ключ входа, им зашифрован k/<id>.bin) и qldk/ql (быстрый вход) ОСТАЮТСЯ: без них после блокировки нельзя снова войти
  //   по Face ID / коду — это задумано; ключ сайта без нового входа (пароль/Face ID/код → signIn) из них не получить.
  // 10.12.2026 (доступ по группам, волна 3): какие разделы этому устройству закрыты (по его ключам групп, без запроса на сервер) — страница прячет ссылки на них
  // 10.12.2026 (ревью SITE-1): выход из личного входа (acct_core forget) — ключи групп забыть сразу (и в памяти), их страницы убрать из кэша
  if (d.type === 'dropsets') e.waitUntil((async () => {
    try { await kvDel('sets'); const st = await state(); if (st) { st.sets = {}; await dropClosed(st); } } catch (x) { /* */ }
    src && src.postMessage({ type: 'setsdropped' });
  })());
  if (d.type === 'closed') e.waitUntil((async () => {
    const st = await state(), L = [];
    if (st) for (const p in st.map.files) { const f = st.map.files[p]; if (f[3] && !fkey(st, f)) L.push(p); }
    const port = e.ports && e.ports[0]; (port || src) && (port || src).postMessage({ type: 'closed', list: L });
  })());
  if (d.type === 'lock') e.waitUntil((async () => { await kvDel('key'); await kvDel('map'); await kvDel('sets'); await kvDel('tokx'); await kvDelPrefix('mp:'); await kvDelPrefix('sc:'); for (const k in PARTS) delete PARTS[k]; ST = null; for (const k of await caches.keys()) if (k.startsWith('t14-core-') || k === DOCS || k === OFFC) await caches.delete(k); src && src.postMessage({ type: 'locked' }); })());
});

// ---------- requests ----------
function relPath(u) {
  const s = u.origin + u.pathname;
  if (!s.startsWith(BASE)) return null;
  let p; try { p = decodeURIComponent(s.slice(BASE.length)); } catch (e) { return null; }   // 21.11.2026: «%» без кода не роняет обработчик
  return p === '' ? '' : p;            // 27.10.2026, портал: адрес сайта без страницы → главная home.html (в старой сборке её нет → модель)
}
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const u = new URL(req.url);
  if (u.origin !== self.location.origin) return;
  const p = relPath(u);
  if (p === null) return;
  LAST_REQ = Date.now();   // 29.11.2026 (агент skorost): и запросы свежих данных (st/, wx/) — фоновая докачка сайта уступает им сеть (раньше видела только страницы)
  if (OFF_STRE.test(p)) return e.respondWith(stNet(req));   // 09.12.2026: данные робота (st/*.bin) — сеть сначала, без сети копия из кэша «от даты»
  if (isPublic(p)) return;
  e.respondWith(serve(p, req));
  if (req.mode === 'navigate') fillLater(e);
});
// 04.11.2026, остаток аудита безопасности 29.10 (В6): страницы после входа собирает этот обработчик (plain → new Response), заголовки Apache
// (.htaccess) к ним не применяются — CSP ставится здесь, на каждый ответ HTML/SVG/XML: из сети, из кэша и из кэша прошлой версии.
// Текст — как в app_build/host/htaccess, КРОМЕ script-src (с 09.12.2026: здесь хэши считает cspFor, там — csp_pub.py и blob: для T14Lite;
//   старая проверка fix/security_1104/tests/test_csp.py «текст одинаковый» больше не применима). ЭТАП 1 — только отчёты (Report-Only);
// ЭТАП 2 (после 5–7 дней без нарушений от своих страниц в st/csp.php) — CSP_HDR = 'Content-Security-Policy' здесь и в .htaccess.
// 28.11.2026 (bezopasnost2, задача №96): ЭТАП 2 — блокировка. Проверка: все страницы выложенной версии (портал, сайт /fsu/, вход, 404)
//   с данными робота st/*.bin в Chromium с этим заголовком — 0 нарушений (tests/csp_live_check.js). В .htaccess — та же замена.
const CSP_HDR = 'Content-Security-Policy';
// 09.12.2026 (ревью Gemini, п. 1): без 'unsafe-inline' и 'unsafe-eval' в script-src. Встроенные <script> страницы разрешаются по хэшам
//   sha256 — Service Worker считает их сам по тексту отдаваемой страницы (страницы — только из зашифрованной сборки, ключ сайта; подменить
//   текст без ключа нельзя: AES-GCM). Так работают и страницы прошлой версии из кэша, и офлайн-копия. Атрибуты onclick=/onerror= и
//   «внедрённые» скрипты (innerHTML, данные) — не выполняются. 'wasm-unsafe-eval' — только WebAssembly (разбор DWG, libredwg), не eval.
//   Яндекс Карты JS API 2.1 (calls.html, transport.html): проверка 09.12.2026 в Chromium и WebKit — Map, Placemark (islands#circleIcon,
//   circleDotIcon, StretchyIcon, iconContent), Polyline, GeoObjectCollection, балун, подсказка, шаблоны templateLayoutFactory — работают
//   БЕЗ 'unsafe-eval', нарушений 0. Если какой-то функции карты он всё же понадобится (придёт отчёт в st/csp.php: «script-src eval» со
//   страницы карты) — вернуть его только этим страницам: CSP_MAP = /api-maps\.yandex\.ru\/2\.1/.
//   X-T14-CSP — метка «политика посчитана этим Service Worker'ом» (в кэше лежат ответы с ней — повторно не считается).
const CSP_V = 'h1';
const CSP_A = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'";
const CSP_B = " https://api-maps.yandex.ru https://*.api-maps.yandex.ru https://suggest-maps.yandex.ru https://*.maps.yandex.net https://yandex.ru https://yastatic.net; style-src 'self' 'unsafe-inline' blob: https://api-maps.yandex.ru https://*.api-maps.yandex.ru https://yastatic.net; img-src 'self' data: blob: https://*.maps.yandex.net https://api-maps.yandex.ru https://*.api-maps.yandex.ru https://yandex.ru https://yastatic.net; font-src 'self' data:; connect-src 'self' https://script.google.com https://script.googleusercontent.com https://api.met.no https://api-maps.yandex.ru https://*.api-maps.yandex.ru https://suggest-maps.yandex.ru https://*.maps.yandex.net https://yandex.ru; frame-src 'self' blob: https://api-maps.yandex.ru; child-src 'self' blob: https://api-maps.yandex.ru; worker-src 'self' blob:; media-src 'self' data: blob:; manifest-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'; upgrade-insecure-requests; report-uri /st/csp.php";
const CSP = CSP_A + CSP_B;                         // без встроенных скриптов (SVG, XML, страница без <script>)
const CSP_MAP = null;                              // страницы, которым нужен 'unsafe-eval' (сейчас — никому, см. выше)
const CSP_TYPES = /^(text\/html|application\/xhtml\+xml|image\/svg\+xml|text\/xml|application\/xml)\b/i;
const SCRIPT_RX = /<script\b([^>]*)>([\s\S]*?)<\/script[\s\/>]/gi;
const JS_TYPE = /^\s*(|text\/javascript|application\/javascript|module|text\/ecmascript|application\/ecmascript)\s*$/i;
async function cspFor(buf) {                       // буфер страницы → текст политики с хэшами её встроенных скриптов
  const t = typeof buf === 'string' ? buf : new TextDecoder().decode(buf), te = new TextEncoder(), hs = new Set(), jobs = [];
  SCRIPT_RX.lastIndex = 0; let m;
  while ((m = SCRIPT_RX.exec(t))) {
    const a = m[1] || '';
    if (/(^|\s)src\s*=/i.test(a)) continue;                                    // внешний — по 'self' / адресу
    const ty = /(?:^|\s)type\s*=\s*["']?([^"'\s>]*)/i.exec(a);
    if (ty && !JS_TYPE.test(ty[1])) continue;                                   // данные (application/json и т. п.) не выполняются
    const code = m[2].replace(/\r\n?/g, '\n');
    if (hs.has(code)) continue; hs.add(code);
    jobs.push(crypto.subtle.digest('SHA-256', te.encode(code)).then(d => { let b = ''; new Uint8Array(d).forEach(x => { b += String.fromCharCode(x); }); return "'sha256-" + btoa(b) + "'"; }));
  }
  const H = await Promise.all(jobs);
  return CSP_A + (CSP_MAP && CSP_MAP.test(t) ? " 'unsafe-eval'" : '') + (H.length ? ' ' + H.join(' ') : '') + CSP_B;
}
async function withCsp(r) {
  if (!r || r.type === 'opaque' || !CSP_TYPES.test(r.headers.get('Content-Type') || '') || r.headers.get('X-T14-CSP') === CSP_V) return r;
  // 28.11.2026: копия из кэша прошлой версии несёт старый заголовок отчётов — убрать, иначе каждое нарушение придёт отчётом дважды
  const buf = await r.arrayBuffer();               // 14.11.2026: arrayBuffer(), не blob() и не body — ответ из Blob на iPhone при смене версии давал «WebKitBlobResource, ошибка 1»
  const h = new Headers(r.headers); h.delete('Content-Security-Policy-Report-Only'); h.set(CSP_HDR, await cspFor(buf)); h.set('X-T14-CSP', CSP_V); h.set('X-Frame-Options', 'SAMEORIGIN'); h.set('X-Content-Type-Options', 'nosniff');
  return new Response(buf, { status: r.status, statusText: r.statusText, headers: h });
}
const HTML = t => new Response('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><p style="font:16px system-ui;padding:24px">' + t + '</p>',
  { status: 503, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
// 15.11.2026 (Safari на iPhone, 15:27: «Ключ сайта не сохранился…», без кнопки «Сбросить»): страница входа отдавалась из копии в кэше — в Safari
//   копия не обновлялась, и вход шёл старой страницей. Теперь — всегда свежая с хостинга (не дольше 4 с), копия — только без интернета.
async function login() {
  try {
    let r = await Promise.race([fetch(BASE + 'login.html', { cache: 'no-cache' }), new Promise((ok, bad) => setTimeout(() => bad(new Error('slow')), 4000))]);
    if (r && r.ok) {
      if (r.redirected) r = new Response(await r.arrayBuffer(), { status: 200, headers: { 'Content-Type': 'text/html; charset=utf-8' } });
      try { const c = await caches.open(PUB); await c.put(BASE + 'login.html', r.clone()); } catch (e) { /* места нет — копия старая, не страшно */ }
      return r;
    }
  } catch (err) { /* нет связи — копия */ }
  const c = await caches.open(PUB); const hit = await c.match(BASE + 'login.html');
  return hit || HTML('Нет связи. Откройте сайт один раз при интернете.');
}
async function serve(p, req) {
  if (p === '') { const st = await state(); p = st && st.map.files['home.html'] ? 'home.html' : 'index.html'; }
  // 21.11.2026 (аудит): applink.js вставляет сборка (build_enc), CSP ставит plain() — страница не перекладывается в памяти дважды;
  //   старые копии без заголовка (кэш прошлой версии) — по-прежнему через withApp/withCsp
  let r = await serve0(p, req);
  if (r && r.status === 200 && r.headers.get('X-T14-CSP') !== CSP_V && CSP_TYPES.test(r.headers.get('Content-Type') || '')) r = await withCsp(await withApp(p, r));
  return range(req, r);
}
// 21.11.2026 (аудит): Safari на iPhone и Mac запрашивает видео частями (Range) — отвечаем 206 с нужным отрезком
async function range(req, r) {
  const h = req.headers.get('Range');
  if (!r || r.status !== 200 || !/^(video|audio)\//.test(r.headers.get('Content-Type') || '')) return r;
  if (!h) { if (r.headers.get('Accept-Ranges')) return r; const h0 = new Headers(r.headers); h0.set('Accept-Ranges', 'bytes'); return new Response(r.body, { status: 200, headers: h0 }); }   // 21.11.2026 (GPT): Safari перематывает видео, если видит Accept-Ranges и в полном ответе
  const m = /^bytes=(\d*)-(\d*)$/.exec(h.trim()); if (!m) return r;
  const buf = await r.arrayBuffer(), size = buf.byteLength;
  let a = m[1] === '' ? Math.max(0, size - +m[2]) : +m[1], b = m[1] !== '' && m[2] !== '' ? Math.min(+m[2], size - 1) : size - 1;
  if (a >= size || a > b) return new Response('', { status: 416, headers: { 'Content-Range': 'bytes */' + size } });
  const hh = new Headers(r.headers); hh.set('Content-Range', 'bytes ' + a + '-' + b + '/' + size); hh.set('Content-Length', String(b - a + 1)); hh.set('Accept-Ranges', 'bytes');
  return new Response(buf.slice(a, b + 1), { status: 206, headers: hh });
}
async function withApp(p, r) {                     // 24.10.2026: each page gets applink.js — the «Приложение для Android» row in the menu
  if (!/\.html$/.test(p) || !r || r.status !== 200) return r;
  const t = await r.clone().text();
  if (t.indexOf('applink.js') >= 0) return r;
  const tag = '<script src="applink.js?v=20261025" defer></script>'; let i = t.lastIndexOf('</body>');
  if (i >= 0 && t.lastIndexOf('<script', i) > t.lastIndexOf('</script', i)) i = -1;   // 10.12.2026: «</body>» внутри кода скрипта — вставлять в конец
  const h = new Headers(r.headers); h.delete('Content-Length');
  return new Response(i >= 0 ? t.slice(0, i) + tag + t.slice(i) : t + tag, { status: 200, headers: h });
}
// 21.11.2026 (Т. В.: «для офиса», «HoReCa» в копии «Сайта» пустые): список товаров по любому сочетанию фильтров — из индекса _fidx.json.
//   Внутри фильтра — «или», между фильтрами — «и»; порядок — как на сайте без фильтров. Ответ того же вида, что у fabrikant.su.
const FQ = {};
async function fq(st, req) {
  const v = st.map.v;
  for (const k in FQ) if (k !== String(v)) delete FQ[k];   // 21.11.2026 (GPT): индекс прошлой версии из памяти убираем
  if (!FQ[v]) FQ[v] = (async () => { const r = await serve0('fsu/_api/_fidx.json', { mode: 'cors' }); if (!r.ok) throw new Error('fidx ' + r.status); return r.json(); })().catch(e => { delete FQ[v]; throw e; });
  let X; try { X = await FQ[v]; } catch (e) { return new Response(JSON.stringify({ success: false, offline: true, message: 'Список этого раздела не сохранён в копии сайта — откройте fabrikant.su' }), { status: 503, headers: { 'Content-Type': 'application/json; charset=utf-8' } }); }   // 21.11.2026 (Рекс CG-56): ошибка индекса — не «пустой каталог»
  const q = new URL(req.url).searchParams; let f = {}; try { f = JSON.parse(q.get('filter') || '{}') || {}; } catch (e) { }
  let ids = X.order.slice();
  const sec = q.get('sectionId'); if (sec && (X.v['miblock-section-id'] || {})[sec]) f['miblock-section-id'] = (f['miblock-section-id'] || []).concat([sec]);
  for (const code in f) {
    const vals = [].concat(f[code] || []).map(String); if (!vals.length) continue;
    const ok = new Set(); for (const x of vals) for (const i of ((X.v[code] || {})[x] || [])) ok.add(i);
    ids = ids.filter(i => ok.has(i));
  }
  let its = ids.map(i => X.items[String(i)]).filter(Boolean);
  const total = its.length, lim = +q.get('limit') || 0, ps = +q.get('pageSize') || 0, pg = Math.max(1, +q.get('page') || 1);
  if (lim) its = its.slice(0, lim); else if (ps) its = its.slice((pg - 1) * ps, pg * ps);
  const body = q.get('withTotal') ? { items: its, total } : its;
  return new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
}
// 10.12.2026 (t/b3d «Такой страницы нет» у Т. В. на iPhone и в Chrome при верной карте на хостинге): если при установке новой версии карту
//   не удалось скачать (связь), refresh() оставляет прежнюю — и новых страниц устройство «не знает» до следующего выпуска. Теперь при переходе
//   на страницу, которой нет в карте, карта один раз (не чаще раза в 30 с) перечитывается с хостинга; новая — сохраняется.
let FRESH_T = 0;
async function freshMap(st) {
  if (Date.now() - FRESH_T < 30000) return false; FRESH_T = Date.now();
  try {
    const m = await loadMap(st.key); if (!m || m.v === st.map.v) return false;
    st.map = m; st.docs = new Set(m.docs || []); for (const id in PARTS) delete PARTS[id];
    await kvPut({ key: st.key, map: m, sets: st.sets }); return true;
  } catch (e) { return false; }
}
async function serve0(p, req) {
  const st = await state();
  if (!st) return req.mode === 'navigate' ? login() : new Response('', { status: 401 });
  if (p === 'fsu/_q') return fq(st, req);
  try { await need(st, p); } catch (e0) { if (req.mode === 'navigate') return HTML('Нет связи: раздел ещё не открывался на этом устройстве. Откройте его при интернете.'); return new Response('', { status: 504 }); }
  if (!st.map.files[p] && /^fsu\//.test(p) && req.mode === 'navigate') { p = 'fsu/index.html'; try { await need(st, p); } catch (e1) { } }   // 20.11.2026: копия fabrikant.su — адреса страниц сайта ведут в её оболочку
  // 10.12.2026 (аудит, t/b3d): адрес папки «…/b3d/» — её index.html; адрес без «/» на конце — переход на «…/b3d/» (иначе относительные ссылки страницы ведут мимо)
  const dirIdx = async () => { if (st.map.files[p] || !req.mode || req.mode !== 'navigate') return null; const q = p.endsWith('/') ? p + 'index.html' : p + '/index.html';
    try { await need(st, q); } catch (e) { } if (!st.map.files[q]) return null; if (p.endsWith('/') || p === '') { p = q; return null; } return Response.redirect(BASE + p + '/', 302); };
  let rd = await dirIdx(); if (rd) return rd;
  if (!st.map.files[p] && req.mode === 'navigate' && await freshMap(st)) { try { await need(st, p); } catch (e2) { } rd = await dirIdx(); if (rd) return rd; }   // 10.12.2026: на устройстве могла остаться карта прошлой версии — перечитать с хостинга
  if (!st.map.files[p]) return req.mode === 'navigate' ? HTML('Такой страницы нет.') : new Response('', { status: 404 });
  if (!fkey(st, st.map.files[p])) return req.mode === 'navigate' ? NOGROUP(p) : new Response('', { status: 403 });
  const name = st.docs.has(p) ? DOCS : CORE;
  const c = await caches.open(name);
  const hit = await c.match(BASE + p);
  // 10.12.2026 (ревью P4-16): и в кэше версии — только тот же блок, что в карте (карту мог обновить «Загрузить на устройство» до скачивания файлов); нет связи — старая копия ниже
  if (hit && (hit.headers.get('X-T14-Blob') === st.map.files[p][0] || (name === CORE && !hit.headers.get('X-T14-Blob')))) return hit;   // a document changed on the site: download it again
  // 28.11.2026 (скорость, Т. В.: «быстро на слабом интернете и на iPhone»): вышла новая версия портала, а установка (не дольше 8 с) не успела
  //   перенести эту страницу в новый кэш — та же страница (тот же блок, X-T14-Blob) берётся из кэша прошлой версии сразу, без скачивания.
  //   Раньше в этом случае страница (до 1,3 МБ) заново качалась с хостинга и расшифровывалась — на 1–2 Мбит/с это секунды на каждый раздел.
  if (!hit && name === CORE) {
    try {
      for (const k of (await oldCores()).reverse()) {
        const o = await (await caches.open(k)).match(BASE + p);
        if (o && o.headers.get('X-T14-Blob') === st.map.files[p][0]) { try { await c.put(BASE + p, o.clone()); } catch (e) { /* места нет — не страшно */ } return o; }
      }
    } catch (e) { /* нет — с хостинга, как раньше */ }
  }
  try {
    const r = await plain(st, p);
    try { await c.put(BASE + p, r.clone()); } catch (e) { /* 15.11.2026: места в браузере нет — страница всё равно открывается */ }
    return r;
  } catch (err) {
    // 10.12.2026 (аудит): блока нет на хостинге (404) — карта на устройстве устарела (хостинг хранит блоки только 2 последних версий): свежая карта и ещё раз
    if (/ 404$/.test(String(err && err.message)) && await freshMap(st)) { try { await need(st, p); if (st.map.files[p] && fkey(st, st.map.files[p])) { const r2 = await plain(st, p); try { await c.put(BASE + p, r2.clone()); } catch (e) { } return r2; } } catch (e3) { } }
    if (hit) return hit;                          // no connection: the old copy is better than nothing
    try {   // 21.11.2026 (аудит): без связи после обновления — прошлая сохранённая версия страницы из кэша прошлой версии портала
      for (const k of await caches.keys()) { if (!k.startsWith('t14-core-') || k === CORE) continue; const o = await (await caches.open(k)).match(BASE + p); if (o) return o; }
    } catch (e2) { /* нет — сообщение ниже */ }
    if (req.mode === 'navigate') return HTML('Нет связи, а эта страница ещё не сохранена на телефоне. Откройте её один раз при интернете.');
    return new Response('', { status: name === DOCS ? 404 : 504 });
  }
}

// 09.12.2026 (Т. В.: «кнопка „Загрузить на устройство“»): список для скачивания — страницы и ресурсы портала (map.pre), документы архива, библиотека, отчёты (map.docs).
//   Только то, что открывается ключами этого человека (fkey): разделы чужих групп не качаются и не расшифровываются; fsu/ (копия fabrikant.su) — нет.
//   Карта — свежая с хостинга (как при входе): изменившийся файл (другой блок) заменяется в кэше, неизменный не качается заново.
async function offItems() {
  let st = await state(); if (!st) throw new Error('Нужен вход в портал');
  try { const m = await loadMap(st.key); if (m && m.v !== st.map.v) { ST = st = { key: st.key, map: m, docs: new Set(m.docs), sets: st.sets }; await kvSet('map', m); } } catch (e) { /* нет связи — карта прежняя */ }
  const out = [];
  for (const p of new Set(st.map.pre.concat(st.map.docs))) {
    try { await need(st, p); } catch (e) { out.push({ p, n: 0, name: CORE, ok: () => false, get: () => { throw e; } }); continue; }   // часть карты не пришла — файл посчитается «не скачался»
    const f = st.map.files[p]; if (!f || !fkey(st, f) || /^fsu\//.test(p)) continue;
    out.push({ p, n: f[2], name: st.docs.has(p) ? DOCS : CORE, ok: h => !!h && h.headers.get('X-T14-Blob') === f[0], get: () => plain(st, p) });
  }
  return out;
}
/*__OFFLINE__*/

// ---------- notifications (Web Push from the «Фабрика — уведомления» (Фабрика) Google Apps Script) ----------
// The message is only {t: 'update' | 'test', v}; the text «что нового» comes from the encrypted map, so nothing about the site travels in the clear.
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (err) { d = {}; }
  e.waitUntil((async () => {
    let body = 'Вышла новая версия сайта — откройте, чтобы обновить.', title = 'Фабрика', url = BASE, tag = 't14-update';
    if (d.t === 'test') { body = 'Проверка: уведомления работают.'; tag = 't14-test'; }
    else if (d.t === 'msg') { body = String(d.x || ''); title = 'Фабрика' + (d.f ? ' · ' + d.f : ''); tag = 't14-msg-' + Date.now(); }
    else if (d.t === 'chat') { body = String(d.x || ''); title = 'Чат · ' + (d.f || 'Фабрика'); tag = 't14-chat'; url = BASE + 'chat.html'; }
    else {
      // 21.11.2026 (аудит): текст новости — из карты, сохранённой на телефоне (1,2 МБ карты с хостинга ради одной строки не качаем: iPhone ждёт показа сразу)
      try { const m = (ST && ST.map) || await Promise.race([kvGet('map'), new Promise(ok => setTimeout(() => ok(null), 1500))]); if (m && m.news && (!d.v || !m.v || String(m.v).indexOf(String(d.v)) >= 0 || String(d.v).indexOf(String(m.v)) >= 0)) {   /* новость другой версии — общий текст, не устаревший */ const i = m.news.indexOf('\n'); if (i > 0) { title = m.news.slice(0, i); body = m.news.slice(i + 1); } else body = m.news; } }   // first line = the topic (what was updated)
      catch (err) { /* без связи или пароль сменился — общий текст */ }
    }
    await self.registration.showNotification(title, {
      body, icon: BASE + 'icons/icon-192.png', badge: BASE + 'icons/badge-96.png',
      tag, renotify: true, data: { url }
    });
    if (d.t === 'update') self.registration.update().catch(() => {});
  })());
});
self.addEventListener('notificationclick', e => {
  e.notification.close();
  e.waitUntil((async () => {
    for (const c of await self.clients.matchAll({ type: 'window', includeUncontrolled: true }))
      if (c.url.startsWith(BASE) && 'focus' in c) { const u = e.notification.data && e.notification.data.url; if (u && u !== BASE && 'navigate' in c) c.navigate(u).catch(() => {}); return c.focus(); }
    return self.clients.openWindow((e.notification.data && e.notification.data.url) || BASE);
  })());
});
