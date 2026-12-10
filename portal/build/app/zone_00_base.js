// 09.12.2026: точки подключения для правок по зонам камер. Каждый app/zone_<зона>.js кладёт свою функцию в ZONE_BUILDERS; buildZones() вызывается после buildLand().
var ZONE_BUILDERS = [];
function buildZones() { for (var i = 0; i < ZONE_BUILDERS.length; i++) { try { ZONE_BUILDERS[i](); } catch (e) { console.error('zone', i, e); } } pickPrune(); }
// 10.12.2026 (ревью P4-6): при правке плана сцена пересобирается на каждый кадр перетаскивания. Убранный объект — вместе со всеми вложенными деталями:
//   геометрия освобождается в видеопамяти (dispose), детали уходят из списка кликабельных. Материалы общие (lMat/dMat) — их не трогаем.
function dropDeep(par, o) {
  if (par) par.remove(o);
  var gone = new Set();
  o.traverse(function (q) { gone.add(q); if (q.geometry && q.geometry.dispose) q.geometry.dispose(); });
  for (var i = pickables.length - 1; i >= 0; i--) if (gone.has(pickables[i])) pickables.splice(i, 1);
}
// кликабельные, чей корневой объект уже не сцена (группа очищена clear() или убрана целиком), — вон; раньше на каждое перетаскивание оставалось ~1 300 мёртвых ссылок
function pickPrune() {
  for (var i = pickables.length - 1; i >= 0; i--) { var r = pickables[i]; while (r.parent) r = r.parent; if (r !== scene) pickables.splice(i, 1); }
}
