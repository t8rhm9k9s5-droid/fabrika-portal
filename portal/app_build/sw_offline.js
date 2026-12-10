// ---------- «Загрузить на устройство» (Т. В., 09.12.2026): весь портал — на телефон или компьютер, работа без интернета ----------
// Общий кусок для pwa_sw.js и enc/enc_sw.js (сборка вставляет его вместо /*__OFFLINE__*/). Каждый Service Worker сам задаёт offItems():
// список [{p, n, name (кэш), ok(копия) → уже есть?, get() → Response}] — только то, что этому человеку можно открыть (в зашифрованной сборке — по его ключам).
// Страница шлёт 'download-all' | 'offline-status' | 'offline-clear'; отвечает 'offline-progress' | 'offline-done' | 'offline-status' | 'offline-cleared'.
const OFFC = 't14-data', OFFM = BASE + '__offline-meta';
const OFF_ST = ['ls', 'sales', 'poruch', 'pf', 'omts', 'recl', 'oz', 'ozh', 'ozd', 'promises', 'smv', 'smvs', 'leads', 'docs', 'tz1c', 'svc', 'staff', 'pub'].map(n => 'st/' + n + '.bin');   // те же файлы, что ALL в assets/live.js
const OFF_STRE = /^st\/(z\/|f\/)?[\w.-]+\.bin$/;       // данные робота хостинга; st/*.php (запись, отчёты) не трогаем
let OFFBUSY = false;
const offQuota = e => !!e && (e.name === 'QuotaExceededError' || /quota/i.test(String(e.message || e)));
async function offMeta() { try { const r = await (await caches.open(OFFC)).match(OFFM); return r ? await r.json() : null; } catch (e) { return null; } }
// данные: сеть сначала — свежая копия ложится в кэш (с отметкой времени X-T14-At); нет сети — копия из кэша («данные от …»)
async function stFetch(url) {                       // → Response (200) или null (файла нет — 404); ошибка сети — исключение
  const r = await fetch(url, { cache: 'no-cache', credentials: 'same-origin' });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(r.status);
  const b = await r.arrayBuffer(), h = new Headers(r.headers); h.delete('Content-Encoding'); h.set('Content-Length', String(b.byteLength)); h.set('X-T14-At', String(Date.now()));
  const out = new Response(b, { status: 200, headers: h });
  try { await (await caches.open(OFFC)).put(url.split('?')[0], out.clone()); } catch (e) { if (offQuota(e)) throw e; }
  return out;
}
async function stNet(req) {
  try { return (await stFetch(req.url)) || new Response('', { status: 404 }); }
  catch (e) { const hit = await (await caches.open(OFFC)).match(req.url.split('?')[0]); return hit || new Response('', { status: 504 }); }   // 504, не 404: страница не запоминает «файла нет»
}
async function offDataAt() { const hit = await (await caches.open(OFFC)).match(BASE + 'st/ls.bin'); return hit ? +hit.headers.get('X-T14-At') || 0 : 0; }
async function offDownload(src) {
  if (OFFBUSY) return; OFFBUSY = true;
  const say = m => { try { src && src.postMessage(m); } catch (e) { } };
  let ok = 0, fail = 0, bytes = 0, quota = false, n = 0, last = 0; const failed = [];
  try {
    const items = await offItems(), jobs = OFF_ST.map(p => ({ p, st: 1 })).concat(items), all = jobs.length, open = {};
    const tick = () => { if (Date.now() - last > 250) { last = Date.now(); say({ type: 'offline-progress', n, all, bytes }); } };
    let i = 0;
    await Promise.all([0, 1, 2, 3].map(async () => {
      while (i < jobs.length && !quota) {
        const j = jobs[i++];
        for (let a = 0; a < 2; a++) {                   // не получилось — ещё одна попытка; ошибка одного файла не роняет остальные
          try {
            if (j.st) { const r = await stFetch(BASE + j.p); if (r) { ok++; bytes += +r.headers.get('Content-Length') || 0; } }
            else {
              const c = open[j.name] || (open[j.name] = await caches.open(j.name)), hit = await c.match(BASE + j.p);
              if (j.ok(hit)) bytes += +hit.headers.get('Content-Length') || j.n || 0;
              else { const r = await j.get(); if (!r.ok) throw new Error(j.p + ' ' + r.status); await c.put(BASE + j.p, r.clone()); bytes += +r.headers.get('Content-Length') || j.n || 0; }
              ok++;
            }
            break;
          } catch (e) { if (offQuota(e)) { quota = true; fail++; if (failed.length < 5) failed.push(j.p); break; } if (a) { fail++; if (failed.length < 5) failed.push(j.p); } }
        }
        n++; tick();
      }
    }));
    if (quota) fail += jobs.length - i;
    const meta = { at: Date.now(), ok, fail, bytes, failed, quota };
    try { await (await caches.open(OFFC)).put(OFFM, new Response(JSON.stringify(meta), { headers: { 'Content-Type': 'application/json' } })); } catch (e) { }
    say({ type: 'offline-done', meta, dataAt: await offDataAt() });
  } catch (err) { say({ type: 'offline-done', error: String(err && err.message || err) }); }
  finally { OFFBUSY = false; }
}
self.addEventListener('message', e => {
  if (e.origin && e.origin !== self.location.origin) return;
  const d = e.data || {}, src = e.source;
  if (d.type === 'download-all') e.waitUntil(offDownload(src));
  else if (d.type === 'offline-status') e.waitUntil((async () => src && src.postMessage({ type: 'offline-status', meta: await offMeta(), dataAt: await offDataAt(), plan: OFF_PLAN, busy: OFFBUSY }))());
  else if (d.type === 'offline-clear') e.waitUntil((async () => {      // всё скачанное, кроме самого портала (CORE): документы, данные, их отметка
    for (const k of await caches.keys()) if (k === DOCS || k === OFFC) await caches.delete(k);
    src && src.postMessage({ type: 'offline-cleared' });
  })());
});
