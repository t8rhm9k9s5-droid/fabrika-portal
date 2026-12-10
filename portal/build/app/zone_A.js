// 09.12.2026, зона A (периметр, ворота, северо-восток): колючая проволока поверху ограды (данные S.camA.wire — review/corr_0912_camA.py)
ZONE_BUILDERS.push(function(){
  const C = typeof S !== 'undefined' && S.camA; if (!C) return;
  for (const c of gF.children.slice()) if (c.userData && c.userData.zoneA) dropDeep(gF, c);   // 10.12.2026 (ревью P4-6)
  const wm = lLam('wireA', 0x4a4f53);
  for (const W of C.wire || []){
    const a = S.fence[W.seg], b = S.fence[W.seg + 1]; if (!a || !b) continue;
    const L = Math.hypot(b[0] - a[0], b[1] - a[1]) * (W.t1 - W.t0);
    const v = (t, z) => { const x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t; return V(x, y, gy(zat(x, y)) + z); };
    const A = nAcc(), n = Math.max(2, Math.round(L / .4));
    for (const zz of [W.top + .12, W.top + .6]) nBeam(A, v(W.t0, zz), v(W.t1, zz), .012, .012);
    for (let k = 0; k < n; k++){ const t0 = W.t0 + (W.t1 - W.t0) * k / n, t1 = W.t0 + (W.t1 - W.t0) * (k + 1) / n, up = k % 2;
      nBeam(A, v(t0, W.top + (up ? .6 : .12)), v(t1, W.top + (up ? .12 : .6)), .01, .01); }
    const m = nMesh(A, wm); m.userData = Object.assign({zoneA:true}, lUD('Ограждение', 'Колючая проволока по ограде', 'Спираль «егоза» поверху ограды: высота ≈0,5 м, положение — по кадрам камер 26.10.2026.', W.src, [['Длина', '≈ ' + L.toFixed(0) + ' м']])); gF.add(m); pickables.push(m);   // 10.12.2026 (ревью P4-26): выбирается кликом
  }
});
