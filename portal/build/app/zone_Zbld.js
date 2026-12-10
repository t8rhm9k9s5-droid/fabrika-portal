// 09.12.2026, зона Zbld (облик зданий по описи фото территории): данные S.camZbld — review/corr_0912_camZbld.py
//   nav — навес котельной по фото (вынос ≈2,6 м, 2 передние стойки, волнистый профлист); tpBrick — кирпичная текстура ТП-2/ТП-3;
//   ws — 18 окон по 2 створки в ленте швейного цеха (кадр 050); redwall — красно-коричневая стена с бетонными плитами за газоном у курилки (кадр 023)
ZONE_BUILDERS.push(function(){
  const Z = typeof S !== 'undefined' && S.camZbld; if (!Z) return;
  const drop = dropDeep;   // 10.12.2026 (ревью P4-6): и геометрия из видеопамяти, не только из списка кликабельных
  // ---- навес котельной ----
  // 10.12.2026 (ревью P4-26): котельная скрыта — bMeshes хранит модель прошлой сборки (уже без родителя); навес не строим, иначе он оставался на сцене до перезагрузки
  const navB = Z.nav && S.buildings.find(q => q.k === Z.nav.k), navOld = Z.nav && bMeshes[Z.nav.k];
  if (Z.nav && navOld && navB && !navB.hidden && navOld.parent){
    const N = Z.nav, b = navB, old = navOld, grp = old.parent && old.parent !== gB ? old.parent : old;
    if (grp.parent) drop(grp.parent, grp);
    const g0 = gy(b.base), G2 = new THREE.Group(), ud = {kind:'b', b};
    const NX = hEditXf(b), [w0, w1] = N.wall.map(NX.f), [f0, f1] = N.front.map(NX.f), A = dAcc();   // 10.12.2026 (ревью P4-18): навес едет и поворачивается с котельной
    const p3 = (p, z) => V(p[0], p[1], g0 + z), Lw = dLen(w0, w1), Ld = dLen(w0, f0);
    dTri(A, [p3(w0, N.zw), 0, 0], [p3(w1, N.zw), Lw, 0], [p3(f1, N.zf), Lw, Ld]); dTri(A, [p3(w0, N.zw), 0, 0], [p3(f1, N.zf), Lw, Ld], [p3(f0, N.zf), 0, Ld]);
    const roof = dMesh(A, dMat('roofmetal', N.c)); roof.userData = ud; G2.add(roof); pickables.push(roof);
    const FA = dAcc(); dWallQuad(FA, f0, f1, N.zf - .18, N.zf, N.zf, N.zf, 0, g0); const fas = dMesh(FA, new THREE.MeshLambertMaterial({color:0x8d969b, side:THREE.DoubleSide})); fas.userData = ud; G2.add(fas);
    const pm = new THREE.MeshLambertMaterial({color:N.post});
    for (const p of [f0, f1]){ const k = new THREE.Mesh(new THREE.BoxGeometry(.16, N.zf - .1, .16), pm); k.position.copy(V(p[0], p[1], g0 + (N.zf - .1) / 2)); k.userData = ud; G2.add(k); pickables.push(k); }
    const bm = new THREE.Mesh(new THREE.BoxGeometry(dLen(f0, f1), .16, .12), pm); bm.position.copy(V((f0[0] + f1[0]) / 2, (f0[1] + f1[1]) / 2, g0 + N.zf - .26)); bm.rotation.y = Math.atan2(f1[1] - f0[1], f1[0] - f0[0]); bm.userData = ud; G2.add(bm);
    G2.userData = {zoneZbld:true}; gB.add(G2); bMeshes[N.k] = roof;
  }
  // ---- ТП-2, ТП-3: кремовый кирпич ----
  for (const k of Z.tpBrick || []){ const m = bMeshes[k]; if (m && Array.isArray(m.material)) m.material[1] = dMat('yellowbrick', 0xe8dcc0); }
  // ---- швейный цех: 18 окон по 2 створки без импоста ----
  if (Z.ws && typeof wsG !== 'undefined' && wsG.ws_walls && !wsG.ws_walls.userData.zbWin){
    const g = wsG.ws_walls, W = Z.ws; let info = null; g.userData.zbWin = true;
    for (const c of g.children.slice()){
      const col = c.material && c.material.color ? c.material.color.getHex() : -1;
      if (c.isMesh && (col === 0xe9ecee || col === 0x9fc3d6)){ if (col === 0x9fc3d6 && c.userData && c.userData.title) info = Object.assign({}, c.userData); drop(g, c); }
    }
    if (info){ info.rows = [['Окна', W.n + ' окон по 2 створки, без импоста (кадр 050)'], ['Низ / верх', '+1,000 / +3,000']]; info.src = (info.src || '') + '; ' + W.src; delete info.kind; }
    wbox(g, W.s0, W.s1, -.22, -.18, W.z0, W.z1, 0x55697a, info, .97);
    const step = (W.s1 - W.s0) / W.n;
    for (let i = 0; i <= W.n; i++){ const s = W.s0 + step * i; wbox(g, s - .08, s + .08, -.25, -.16, W.z0, W.z1, 0xe9ecef); if (i < W.n) wbox(g, s + step / 2 - .04, s + step / 2 + .04, -.24, -.17, W.z0, W.z1, 0xe9ecef); }
    for (const z of [W.z0, W.z1]) wbox(g, W.s0, W.s1, -.25, -.16, z - .05, z + .05, 0xe9ecef);
  }
  // ---- красно-коричневая стена с бетонными плитами за газоном у курилки ----
  if (Z.redwall && typeof gF !== 'undefined'){
    for (const c of gF.children.slice()) if (c.userData && c.userData.zoneZbld) drop(gF, c);
    const R = Z.redwall, P0 = R.pts[0], P1 = R.pts[1], L = Math.hypot(P1[0] - P0[0], P1[1] - P0[1]), ux = (P1[0] - P0[0]) / L, uy = (P1[1] - P0[1]) / L;
    const BF = (S.land && S.land.brickfence || []).find(q => q.pts === R.pts || (q.pts && q.pts[0][0] === P0[0] && q.pts[0][1] === P0[1]));
    // промежуточные столбы на этом участке на кадре 023 не видны — убрать (столб у правого края кадра остаётся)
    if (BF) for (const c of gF.children.slice()){
      if (!c.isMesh || !c.userData || c.userData.sf !== BF) continue;
      const isP = c.material === LM.byel || (c.geometry && c.geometry.type === 'ConeGeometry') || (c.material && c.material.color && c.material.color.getHex() === 0x5d3430);
      if (!isP) continue;
      const x = c.position.x + CX, y = CY - c.position.z, t = ((x - P0[0]) * ux + (y - P0[1]) * uy) / L;
      if (t > R.t0 + .01 && t < R.t1 - .01 && Math.abs(-(x - P0[0]) * uy + (y - P0[1]) * ux) < .6) drop(gF, c);
    }
    const a = [P0[0] + ux * L * R.t0, P0[1] + uy * L * R.t0], b = [P0[0] + ux * L * R.t1, P0[1] + uy * L * R.t1];
    const nin = lInward(P0, P1), left = [-uy, ux], sg = (left[0] * nin[0] + left[1] * nin[1]) >= 0 ? 1 : -1;
    const ud = lUD('Ограждение', 'Стена за газоном у курилки (изнутри)', 'Изнутри участка: сплошная красно-коричневая стена ≈' + R.h.toFixed(1) + ' м, у её подножия ряд бетонных плит ≈1 м; промежуточных столбов нет, кирпичный столб у правого края кадра.', R.src, [['Высота', '≈ ' + R.h.toFixed(1) + ' м']]);
    const tag = o => { o.userData = Object.assign({}, o.userData, {zoneZbld:true}); };
    const n0 = gF.children.length;
    lRun(gF, lMat('zbRed', () => dMat('redbrick', R.c)), a, b, 0, R.h, .1, sg * .16, ud, 3);
    lRun(gF, lMat('zbSlab', () => dMat('concrete', 0xb4b1a8)), a, b, 0, R.slab, .16, sg * .42, ud, 3);
    for (const c of gF.children.slice(n0)) tag(c);
  }
});
