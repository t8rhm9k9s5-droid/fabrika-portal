/* ---- 3D: скорость на iPhone (28.11.2026, задача реестра № 401) — этап 4 из 4 плана «3D как модель дома» (16.11.2026).
   Тени: то, что лежит в земле или вровень с ней (водопровод, канализация, газ под землёй, кабели в земле, люки, асфальт и газоны,
   границы участков), тень не отбрасывает — её не видно, а теневой проход считал эти треугольники каждый раз.
   Признак — по месту, а не по слою: верх предмета ниже земли в его середине + 12 см. Такие сетки — в window.__t14flat;
   sky_part (shadowFlags, раз в секунду) их тень больше не включает. Вид не меняется.
   Остальное этапа 4 — assets/perf.js (чёткость iPhone 2,25–2,5×, тени 2048, площадки 2,5 м, тени в покое — когда нужно). */
;(function(){
  if (!window.__t14pbr) return;                     // тени — только на «Высоком» (там же pbr_part)
  const box = new THREE.Box3(), seen = new WeakSet(), FLAT = window.__t14flat = new WeakSet(), ST = window.__t14speed = { n: 0, off: 0 };
  function flat(o){
    if (!o.isMesh || o.userData.__batch || seen.has(o)) return;
    const g = o.geometry; if (!g || !g.attributes || !g.attributes.position) return;
    seen.add(o);
    if (!g.boundingBox) g.computeBoundingBox();
    box.copy(g.boundingBox).applyMatrix4(o.matrixWorld);
    if (!isFinite(box.max.y)) return;
    const cx = (box.min.x + box.max.x) / 2, cz = (box.min.z + box.max.z) / 2; ST.n++;
    if (box.max.y < gy(zat(cx + CX, CY - cz)) + .12) { FLAT.add(o); o.castShadow = false; ST.off++; }
  }
  const prep0 = window.__t14pbrPrep;
  window.__t14pbrPrep = function (top) { if (prep0) prep0(top); top.updateMatrixWorld(true); top.traverse(flat); };
  let lastN = -1, scanT = 0;
  const _render = renderer.render.bind(renderer);
  renderer.render = function (sc, cam) {
    if (sc === scene) { const now = performance.now();
      if (now - scanT > 1500) { scanT = now; let n = 0; scene.traverse(() => { n++; });
        if (n !== lastN) { lastN = n; try { scene.updateMatrixWorld(); scene.traverse(flat); } catch (e) { console.warn('speed', e); } } } }
    return _render(sc, cam);
  };
})();
