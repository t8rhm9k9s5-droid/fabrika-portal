/* ---------- land_part: въезд, парковка, ограды и соседний участок у ворот — по кадрам камер 010–012 (09.12.2026, img2threejs).
   Данные — S.land (review/corr_0912_land.py): brickfence, kovka, gate, wall, nbr. buildLand() вызывается после buildParking/buildFleet.
   Всё в стиле hero_part: THREE r128, Lambert/Phong, uv в метрах (hBoxGeo), userData {kind:'rv'|'surf'|'gate2'} — карточки открываются как у соседей. ---------- */
const LM = {};
// 10.12.2026 (ревью P4-26): соседний участок, пандусы у ворот склада, грунт у рампы, опора-эстакада — своя группа без слоя (всегда видна);
//   раньше они лежали в группе «Ограждение» (gF) и пропадали вместе с ней
const gLx = G('landx');
function lMat(key, mk){ return LM[key] || (LM[key] = mk()); }
function lLam(key, c){ return lMat('L' + key + c, () => new THREE.MeshLambertMaterial({color:c, side:THREE.DoubleSide})); }
function lPh(key, c, o){ return lMat('P' + key + c, () => new THREE.MeshPhongMaterial(Object.assign({color:c, shininess:40, side:THREE.DoubleSide}, o || {}))); }
// профлист (текстура DT.metal, рёбра вдоль u); rot — рёбра горизонтально
function lMetal(c, rot){ return lMat('M' + c + (rot ? 'r' : ''), () => { const m = dMat('metal', c); if (rot){ m.map = m.map.clone(); m.map.needsUpdate = true; m.map.center.set(.5, .5); m.map.rotation = Math.PI / 2; } return m; }); }
function lTagged(o, ud){ o.userData = Object.assign({landTag:true}, ud || {}); return o; }
function lPlace(par, m, x, y, relz, ang, ud, g){ m.position.copy(V(x, y, gy(g != null ? g : zat(x, y)) + relz)); if (ang) m.rotation.y = ang; lTagged(m, ud); par.add(m); if (ud && ud.kind) pickables.push(m); return m; }
function lBox(par, mat, w, h, d, x, y, z0, ang, ud, g){ return lPlace(par, new THREE.Mesh(hBoxGeo(w, h, d), mat), x, y, z0 + h / 2, ang, ud, g); }
// ломаная по земле: короткие куски вдоль a→b; off — смещение по левой нормали плана (метры)
function lRun(par, mat, a, b, z0, z1, th, off, ud, step){
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]); if (L < .02) return; const n = Math.max(1, Math.ceil(L / (step || 3))), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, ang = Math.atan2(uy, ux);
  for (let j = 0; j < n; j++){ const t = (j + .5) / n, x = a[0] + (b[0] - a[0]) * t + -uy * (off || 0), y = a[1] + (b[1] - a[1]) * t + ux * (off || 0);
    lBox(par, mat, L / n + .02, z1 - z0 + .12, th, x, y, z0 - .12, ang, ud); }
}
// единичная нормаль плана внутрь участка (по полигону забора)
function lInward(a, b){
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = -uy, ny = ux;
  return ctxInFence([mx + nx * 1.5, my + ny * 1.5]) ? [nx, ny] : [-nx, -ny];
}
const lUD = (cat, name, note, src, rows) => rvUD(cat, {name, rows:rows || [], note:note || '', src:src || ''});

function lKovka(par, K){
  const A = nAcc(), h = K.h || .9, ud = lUD('Ограждение', K.name, K.note, K.src, [['Высота', '≈ ' + h.toFixed(1) + ' м']]);
  const P = K.pts, v = (x, y, z) => V(x, y, gy(zat(x, y)) + z);
  for (let i = 0; i + 1 < P.length; i++){
    const a = P[i], b = P[i + 1], L = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.round(L / 2.4)), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L;
    const at = t => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    for (let k = 0; k <= n; k++){ const p = at(k / n);                                  // столб + шарик
      nBeam(A, v(p[0], p[1], 0), v(p[0], p[1], h + .06), .07, .07); nSph(A, v(p[0], p[1], h + .1), .05, 8, 5); }
    for (let k = 0; k < n; k++){ const p = at(k / n), q = at((k + 1) / n), W = L / n;
      nBeam(A, v(p[0], p[1], h - .03), v(q[0], q[1], h - .03), .035, .03); nBeam(A, v(p[0], p[1], .13), v(q[0], q[1], .13), .03, .03); nBeam(A, v(p[0], p[1], .5), v(q[0], q[1], .5), .02, .02);
      const np = Math.round(W / .11);
      for (let j = 1; j < np; j++){ const t = j / np, x = p[0] + (q[0] - p[0]) * t, y = p[1] + (q[1] - p[1]) * t; nBeam(A, v(x, y, .13), v(x, y, h - .05), .016, .016); }
      const na = 3, r = W / na / 2;                                                      // дуги над верхним прогоном
      for (let m = 0; m < na; m++){ const cs = (m + .5) / na; let prev = null;
        for (let s = 0; s <= 6; s++){ const th = Math.PI * s / 6, tt = cs + Math.cos(th) * (1 / na / 2), x = p[0] + (q[0] - p[0]) * tt, y = p[1] + (q[1] - p[1]) * tt, z = h - .03 + Math.sin(th) * .17;
          const cur = v(x, y, z); if (prev) nBeam(A, prev, cur, .017, .017); prev = cur; } }
    }
  }
  const m = nMesh(A, lPh('kov', 0x1b1d20, {shininess:50, specular:0x333a40})); m.userData = Object.assign({landTag:true}, ud); par.add(m); pickables.push(m);
}

function lBrickFence(par, BF){
  const P0 = BF.pts[0], P1 = BF.pts[1], L = Math.hypot(P1[0] - P0[0], P1[1] - P0[1]), ux = (P1[0] - P0[0]) / L, uy = (P1[1] - P0[1]) / L, ang = Math.atan2(uy, ux);
  const nin = lInward(P0, P1), h = BF.h || 2.2, pw = BF.pillar_w || .4, np = Math.max(1, Math.round(L / (BF.pillar_step || 5.4))), pl = BF.plinth || .45;
  const ud = {kind:'surf', sf:BF}, at = t => [P0[0] + (P1[0] - P0[0]) * t, P0[1] + (P1[1] - P0[1]) * t];
  const brick = lMat('byel', () => dMat('yellowbrick', 0xe9d8a6)), plinth = lMat('bpl', () => dMat('yellowbrick', 0xd8c28c));
  for (let j = 0; j < np; j++){
    const a = at(j / np), b = at((j + 1) / np), sa = [a[0] + ux * pw / 2, a[1] + uy * pw / 2], sb = [b[0] - ux * pw / 2, b[1] - uy * pw / 2];
    lRun(par, lMetal(BF.sheet_out || 0x6b3a26), sa, sb, pl, h - .1, .03, 0, ud, 2.7);           // снаружи (в сторону парковки) — коричневый профлист
    const nL = nin;                                                                                  // внутрь: серо-голубая сторона (кадры 010, 011)
    const si = [sa[0] + nL[0] * .045, sa[1] + nL[1] * .045], ei = [sb[0] + nL[0] * .045, sb[1] + nL[1] * .045];
    // смещение вдоль нормали внутрь: lRun смещает по левой нормали плана, поэтому считаем знак
    const left = [-uy, ux], sg = (left[0] * nL[0] + left[1] * nL[1]) >= 0 ? 1 : -1;
    lRun(par, lMetal(BF.sheet_in || 0x7587a0), sa, sb, pl, h - .1, .03, sg * .045, ud, 2.7);
    for (const [zr, w] of [[h - .2, .1], [h * .42, .06]]) lRun(par, lLam('rust', BF.rail || 0x84532f), sa, sb, zr, zr + w, .05, sg * .1, ud, 2.7);   // ржавые прогоны изнутри
    lRun(par, plinth, sa, sb, 0, pl, .24, 0, ud, 2.7);
  }
  for (let j = 0; j <= np; j++){
    const p = at(j / np), px = p[0], py = p[1];
    lBox(par, brick, pw, h, pw, px, py, -.15, ang, ud);
    lBox(par, lLam('cb', 0x5d3430), pw + .14, .05, pw + .14, px, py, h - .02, ang, ud);
    const cone = new THREE.Mesh(new THREE.ConeGeometry((pw + .12) * .72, .28, 4), lPh('cap', 0x6c3b36, {shininess:55, specular:0x4a2a26}));
    cone.rotation.y = Math.PI / 4; lPlace(par, cone, px, py, h + .17, 0, ud); cone.rotation.y = ang + Math.PI / 4;
  }
}

function lGate(par, G0, g){
  const a = g.a, b = g.b, L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, ang = Math.atan2(uy, ux);
  const ud = {kind:'gate2', g}, h = G0.h || 2.3, low = G0.low || 1.25, mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, gz = zat(mx, my);
  const frame = lPh('gf', G0.col_frame || 0x3c4b5c), panel = lMetal(G0.col_panel || 0x9fb1c2, true), bar = lLam('gbar', G0.col_bar || 0xc2ccd4);
  const pos = s => [a[0] + ux * s, a[1] + uy * s];
  const LL = L - .5, s0 = .25;
  // рама полотна: низ, середина, верх, стойки между секциями
  lBox(par, frame, LL, .12, .07, mx, my, .08, ang, ud, gz); lBox(par, frame, LL, .08, .07, mx, my, low, ang, ud, gz); lBox(par, frame, LL, .1, .07, mx, my, h - .1, ang, ud, gz);
  const ns = Math.max(3, Math.round(LL / 1.3));
  for (let k = 0; k <= ns; k++){ const p = pos(s0 + LL * k / ns); lBox(par, frame, .08, h - .08, .08, p[0], p[1], .08, ang, ud, gz); }
  for (let k = 0; k < ns; k++){ const p = pos(s0 + LL * (k + .5) / ns); lBox(par, panel, LL / ns - .1, low - .22, .03, p[0], p[1], .2, ang, ud, gz); }   // сплошные панели с рёбрами
  const nb = Math.floor(LL / .13);
  for (let k = 0; k < nb; k++){ const p = pos(s0 + .06 + k * (LL - .12) / (nb - 1)); lBox(par, bar, .022, h - low - .2, .022, p[0], p[1], low + .06, ang, ud, gz); }  // решётка сверху
  lBox(par, frame, L + 1.2, .08, .14, mx, my, 0, ang, ud, gz);                                            // направляющая внизу
  for (const q of [a, b]) lBox(par, frame, .2, h + .35, .2, q[0], q[1], 0, ang, ud, zat(q[0], q[1]));       // столбы
  lBox(par, frame, LL + .4, .06, .1, mx, my, h + .3, ang, ud, gz);
}

function lWall(par, W){
  const a = S.fence[W.seg], b = S.fence[(W.seg + 1) % S.fence.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, ang = Math.atan2(uy, ux);
  const nin = lInward(a, b), left = [-uy, ux], sg = (left[0] * nin[0] + left[1] * nin[1]) >= 0 ? 1 : -1;
  const ud = lUD('Ограждение', W.name, W.note, W.src, [['Длина', '≈ ' + L.toFixed(0) + ' м'], ['Высота', '≈ ' + W.top.toFixed(1) + ' м']]);
  const conc = lMat('conc', () => dMat('concrete', 0xb2b4b0)), sheet = lMetal(0x80898d, true), pipe = lPh('pipe', 0x9aa0a0, {shininess:60});
  lRun(par, conc, a, b, -.3, W.conc, .3, 0, ud, 2.6);
  const n = Math.max(1, Math.round(L / 3.2));
  for (let j = 0; j <= n; j++){ const x = a[0] + (b[0] - a[0]) * j / n + nin[0] * .04, y = a[1] + (b[1] - a[1]) * j / n + nin[1] * .04; lBox(par, conc, .42, W.conc + .05, .42, x, y, -.3, ang, ud);   // пилястры
    lBox(par, lPh('post', 0x6f7478), .08, W.rail - W.conc + .05, .08, x, y, W.conc, ang, ud); }                                                          // стойки над стенкой
  lRun(par, sheet, a, b, W.conc - .08, W.top, .05, sg * -.0, ud, 2.6);                                  // горизонтальный профлист
  lRun(par, lLam('rb', 0x57514c), a, b, W.top - .06, W.top + .1, .12, 0, ud, 2.6);                       // обвязка по верху листа
  const nrm = [nin[0], nin[1]];
  // труба-прогон и колючая проволока: нитки зигзагом между стойками
  const A = nAcc(), A2 = nAcc(), v = (t, off, z) => { const x = a[0] + (b[0] - a[0]) * t + nrm[0] * off, y = a[1] + (b[1] - a[1]) * t + nrm[1] * off; return V(x, y, gy(zat(x, y)) + z); };
  nCyl(A, v(0, .06, W.rail), v(1, .06, W.rail), .04, 8);
  for (const zz of [W.top + .25, W.top + .5]) nCyl(A2, v(0, .06, zz), v(1, .06, zz), .006, 4);
  const nz = Math.round(L / .35);
  for (let k = 0; k < nz; k++){ const t0 = k / nz, t1 = (k + 1) / nz, up = k % 2; nBeam(A2, v(t0, .06, W.top + .25 + (up ? .25 : 0)), v(t1, .06, W.top + .25 + (up ? 0 : .25)), .008, .008); }
  const m1 = nMesh(A, pipe), m2 = nMesh(A2, lLam('wire', 0x2c2c2c)); for (const m of [m1, m2]){ lTagged(m, ud); par.add(m); }
  pickables.push(m1);
  // белый щиток на стене
  const t = .42, bx = a[0] + (b[0] - a[0]) * t + nin[0] * .16, by = a[1] + (b[1] - a[1]) * t + nin[1] * .16;
  lBox(par, lLam('wh', 0xe9ece9), .75, .95, .05, bx, by, 1.15, ang, ud);
}

function lNeighbour(par, N, W){
  const a = S.fence[W.seg], b = S.fence[(W.seg + 1) % S.fence.length], L = Math.hypot(b[0] - a[0], b[1] - a[1]), nin = lInward(a, b);
  const e2 = [-nin[0], -nin[1]], O2 = a, f1 = [(b[0] - a[0]) / L, (b[1] - a[1]) / L];   // s — вдоль стены от откатных ворот к красным (на кадре 012 слева направо), t — наружу
  const P = (s, t) => [O2[0] + f1[0] * s + e2[0] * t, O2[1] + f1[1] * s + e2[1] * t], ang = Math.atan2(f1[1], f1[0]), g0 = zat(O2[0], O2[1]) + N.lift;
  const ud = lUD('Соседний участок', 'Участок за стеной (по кадру 012)', 'Площадка выше двора на ≈1,45 м: сарай из блоков с односкатной кровлей, бетонный шкаф, низкая бетонная стенка, белая цистерна на прицепе. Положение ±3 м, размеры ±15 %.', N.src);
  // площадка
  const earth = lLam('earth', 0x6b6048), grass = lMat('grassd', () => dMat('plaster', 0x6c7745));
  const PW = 19, PD = 14, cx = P(8.5, PD / 2), gz0 = zat(O2[0], O2[1]);
  lBox(par, grass, PW, .1, PD, cx[0], cx[1], N.lift - .1, ang, ud, gz0);
  for (const [p, w, d] of [[P(18, PD / 2), .2, PD], [P(8.5, PD), PW, .2]]) lBox(par, earth, w, N.lift + .5, d, p[0], p[1], -.5, ang, ud, gz0);
  const base = (s, t) => P(s, t);
  // бетонный шкаф
  { const c = N.cab, p = base(c.s, c.t); lBox(par, lMat('conc2', () => dMat('concrete', 0xaeaaa2)), c.l, c.h, c.w, p[0], p[1], 0, ang, ud, g0); lBox(par, lLam('capc', 0x8c8982), c.l + .1, .1, c.w + .1, p[0], p[1], c.h, ang, ud, g0); }
  // низкая бетонная стенка вдоль сарая
  { const l = N.low, p0 = base(l.s0, l.t), p1 = base(l.s1, l.t), ldx = p1[0] - p0[0], ldy = p1[1] - p0[1], ll = Math.hypot(ldx, ldy);
    lBox(par, lMat('conc3', () => dMat('concrete', 0xaaa69e)), ll, l.h, .2, (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, 0, ang, ud, g0); }
  // сарай: блоки, односкатная кровля, дверь
  { const s = N.shed, p = base(s.s, s.t);
    lBox(par, lMat('block', () => dMat('silicate', 0xc3c2bb)), s.l, s.h, s.w, p[0], p[1], 0, ang, ud, g0);
    const rg = new THREE.Group(), roof = new THREE.Mesh(hBoxGeo(s.l + .5, .08, s.w + .5), lMetal(0x8d979c, false)); roof.rotation.x = Math.atan2(s.rise, s.w); rg.add(roof);
    rg.position.copy(V(p[0], p[1], gy(g0) + s.h + s.rise / 2 + .04)); rg.rotation.y = ang; lTagged(rg, ud); par.add(rg); rg.traverse(o => { if (o.isMesh){ lTagged(o, ud); pickables.push(o); } });
    const q = base(s.s - s.l / 2 + 1.6, s.t - s.w / 2 - .02); lBox(par, lLam('dr', 0x5f625f), 1.0, 2.0, .06, q[0], q[1], 0, ang, ud, g0); }
  // цистерна на прицепе
  { const T = N.tank, p = base(T.s, T.t), tg = new THREE.Group(), steel = lPh('tk', 0xeceeec, {shininess:35}), dark = lLam('chas', 0x2b2e31);
    const cyl = new THREE.Mesh(new THREE.CylinderGeometry(T.r, T.r, T.l, 24), steel); cyl.rotation.z = Math.PI / 2; cyl.position.set(0, T.r + .95, 0); tg.add(cyl);
    for (const sx of [-1, 1]){ const cap = new THREE.Mesh(new THREE.SphereGeometry(T.r, 18, 12), steel); cap.scale.set(.4, 1, 1); cap.position.set(sx * T.l / 2, T.r + .95, 0); tg.add(cap); }
    const fr = new THREE.Mesh(hBoxGeo(T.l, .22, 1.2), dark); fr.position.set(0, .8, 0); tg.add(fr);
    for (const sx of [-3.2, -2.0, 3.1]) for (const sz of [-1, 1]){ const w = new THREE.Mesh(new THREE.CylinderGeometry(.5, .5, .3, 14), dark); w.rotation.x = Math.PI / 2; w.position.set(sx, .5, sz * .95); tg.add(w); }
    const wk = new THREE.Mesh(hBoxGeo(T.l - 1, .05, .55), lLam('wk', 0xb7bbbd)); wk.position.set(0, 2 * T.r + .98, 0); tg.add(wk);
    for (const sx of [-2.4, 0, 2.4]){ const mh = new THREE.Mesh(new THREE.CylinderGeometry(.28, .28, .12, 12), lLam('mh', 0xa9adb0)); mh.position.set(sx, 2 * T.r + 1.02, 0); tg.add(mh); }
    const lad = new THREE.Mesh(hBoxGeo(.06, 2.4, .5), dark); lad.position.set(-T.l / 2 + .2, 1.9, 1.2); tg.add(lad);
    tg.position.copy(V(p[0], p[1], gy(g0))); tg.rotation.y = ang + (T.turn || 0) * Math.PI / 180; lTagged(tg, ud); par.add(tg); tg.traverse(o => { if (o.isMesh){ lTagged(o, ud); pickables.push(o); } }); }
}

function buildLand(){
  try { for (const c of gTree.children) if (c.material && c.material.color && c.material.color.getHex() === 0x2f2c29 && !c.userData.landTag){ c.material = lMat('birchMark', () => new THREE.MeshLambertMaterial({color:0x8d877d})); } } catch (e) {}
  const L = typeof S !== 'undefined' && S.land; if (!L) return;
  for (const g of [gF, gLx]) for (const c of g.children.slice()) if (c.userData && c.userData.landTag) dropDeep(g, c);   // 10.12.2026 (ревью P4-6): с освобождением геометрии
  try {
    for (const K of L.kovka || []) lKovka(gF, K);
    for (const BF of L.brickfence || []) lBrickFence(gF, BF);
    if (L.gate){ const g = (S.gates2 || [])[L.gate.i];
      if (g){ for (const c of gF.children){ if (c.userData && c.userData.kind === 'gate2' && c.userData.g === g && !c.userData.landTag) c.visible = false;
          const gp = c.geometry && c.geometry.parameters; if (gp && !c.userData.landTag && Math.abs(gp.width - (Math.hypot(g.b[0] - g.a[0], g.b[1] - g.a[1]) + 1.2)) < .01 && Math.abs(gp.height - .08) < .01) c.visible = false; }
        lGate(gF, L.gate, g); } }
    for (const W of L.wall || []) lWall(gF, W);
    if (L.nbr && (L.wall || [])[0]) lNeighbour(gLx, L.nbr, L.wall[0]);   // 10.12.2026 (ревью P4-26): не в «Ограждении»
  } catch (e){ console.error('buildLand', e); }
}
