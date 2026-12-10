// 09.12.2026, зона B1 (центральный двор): решётчатая опора-эстакада у камеры 055 (данные S.camB1.mast — review/corr_0912_camB1.py)
ZONE_BUILDERS.push(function(){
  const C = typeof S !== 'undefined' && S.camB1; if (!C) return;
  for (const g of [gF, gLx]) for (const c of g.children.slice()) if (c.userData && c.userData.zoneB1) dropDeep(g, c);   // 10.12.2026 (ревью P4-6; P4-26 — группа gLx)
  const rust = lPh('mastB1', 0x7a4a32, {shininess:12});
  for (const M of C.mast || []){
    const g0 = zat(M.x, M.y), h = M.h, w = M.w / 2, v = (dx, dy, z) => V(M.x + dx, M.y + dy, gy(g0) + z);
    const A = nAcc(), cn = [[-w, -w], [w, -w], [w, w], [-w, w]], nz = Math.max(3, Math.round(h / .8));
    for (const [dx, dy] of cn) nBeam(A, v(dx, dy, -.2), v(dx, dy, h), .06, .06);                       // 4 стойки
    for (let k = 0; k <= nz; k++){ const z = h * k / nz;
      for (let i = 0; i < 4; i++){ const a = cn[i], b = cn[(i + 1) % 4]; nBeam(A, v(a[0], a[1], z), v(b[0], b[1], z), .035, .035);   // пояса
        if (k < nz){ const z1 = h * (k + 1) / nz; nBeam(A, v(a[0], a[1], z), v(b[0], b[1], z1), .03, .03); } } }                       // раскосы
    nBeam(A, v(-w - .15, 0, h + .05), v(w + .15, 0, h + .05), .08, .08);                                // оголовок под трубу
    const m = nMesh(A, rust); m.userData = Object.assign({zoneB1:true}, lUD('Конструкция', 'Опора-эстакада (решётчатая)', 'Стальная решётчатая опора 0,5 × 0,5 м, ≈' + h.toFixed(1) + ' м, под трубой; место по лучу камеры 055, ±2 м.', M.src, [['Высота', '≈ ' + h.toFixed(1) + ' м']])); gLx.add(m); pickables.push(m);   // 10.12.2026 (ревью P4-26): не в «Ограждении», выбирается кликом
  }
});
