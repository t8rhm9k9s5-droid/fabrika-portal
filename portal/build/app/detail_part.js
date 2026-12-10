/* ---------- detailed buildings: wall materials, roof forms, plinths, parapets, openings, flues (data: detail/specs.py → b.det) ---------- */
const DTEX = {};
function dCanvas(w, h){ const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }
function dRnd(i){ const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
// texture kinds: physical tile size (m) and a painter; colours come from the material colour (textures are light-grey)
const DT = {
  brick: {w:1.04, h:0.616, px:[256, 152], paint(g, W, H){ g.fillStyle = '#b9b6ae'; g.fillRect(0, 0, W, H);
    const bw = W / 4, bh = H / 8; for (let r = 0; r < 8; r++) for (let c = -1; c < 5; c++){ const x = c * bw + (r % 2 ? bw / 2 : 0), v = 228 + Math.round((dRnd(r * 7 + c * 13) - .5) * 26);
      g.fillStyle = `rgb(${v},${v - 2},${v - 6})`; g.fillRect(x + 1.5, r * bh + 1.5, bw - 3, bh - 3); } }},
  panel: {w:6.0, h:1.2, px:[512, 102], paint(g, W, H){ g.fillStyle = '#e2e0da'; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 900; i++){ const v = 205 + Math.round(dRnd(i) * 40); g.fillStyle = `rgba(${v},${v},${v - 4},.35)`; g.fillRect(dRnd(i * 3) * W, dRnd(i * 5) * H, 2, 2); }
    g.fillStyle = '#8f8c86'; g.fillRect(0, 0, W, 2); g.fillRect(0, 0, 2, H); }},
  plaster: {w:3, h:3, px:[256, 256], paint(g, W, H){ g.fillStyle = '#e6e3dc'; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 2500; i++){ const v = 210 + Math.round(dRnd(i) * 40); g.fillStyle = `rgba(${v},${v},${v - 5},.3)`; g.fillRect(dRnd(i * 3) * W, dRnd(i * 5) * H, 2, 2); } }},
  metal: {w:1.0, h:1.0, px:[160, 16], paint(g, W, H){ const p = W / 5; for (let x = 0; x < W; x++){ const t = (x % p) / p;   // trapezoid sheet: flat pan, narrow rib with a lit and a shaded flank
    const v = t < .06 ? 212 : t < .16 ? 244 : t < .22 ? 236 : t < .28 ? 214 : 230; g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(x, 0, 1, H); } }},
  sandwich: {w:6.0, h:1.0, px:[256, 64], paint(g, W, H){ g.fillStyle = '#eceef0'; g.fillRect(0, 0, W, H);
    for (let y = 8; y < H; y += 8){ g.fillStyle = 'rgba(160,165,170,.25)'; g.fillRect(0, y, W, 1); } g.fillStyle = '#9aa0a6'; g.fillRect(0, H - 2, W, 2); }},
  concrete: {w:2, h:1, px:[128, 64], paint(g, W, H){ g.fillStyle = '#cfcbc3'; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 700; i++){ const v = 170 + Math.round(dRnd(i) * 60); g.fillStyle = `rgba(${v},${v},${v},.45)`; g.fillRect(dRnd(i * 3) * W, dRnd(i * 5) * H, 2, 2); } }},
  bitumen: {w:4, h:4, px:[128, 128], paint(g, W, H){ g.fillStyle = '#d0d0d0'; g.fillRect(0, 0, W, H);
    for (let i = 0; i < 1600; i++){ const v = 150 + Math.round(dRnd(i) * 90); g.fillStyle = `rgba(${v},${v},${v},.5)`; g.fillRect(dRnd(i * 3) * W, dRnd(i * 5) * H, 2, 2); }
    g.fillStyle = 'rgba(120,120,120,.35)'; g.fillRect(0, 0, W, 1); }},
  slab: {w:6, h:1.5, px:[256, 64], paint(g, W, H){ g.fillStyle = '#dddad4'; g.fillRect(0, 0, W, H); g.fillStyle = '#9b978f'; g.fillRect(0, 0, W, 2); g.fillRect(0, 0, 2, H); }},
};
const DMAT = {   // material: texture kind and base colour
  silicate:{t:'brick', c:0xe9e5da}, redbrick:{t:'brick', c:0xa35a3e}, darkbrick:{t:'brick', c:0x6f4d3c}, yellowbrick:{t:'brick', c:0xdcbf86},
  panel:{t:'panel', c:0xc9c6bd}, plaster:{t:'plaster', c:0xd3cec4}, metal:{t:'metal', c:0xa3abb0}, sandwich:{t:'sandwich', c:0xc8cdd1},
  concrete:{t:'concrete', c:0xa9a59c}, roofmetal:{t:'metal', c:0x939ca2}, bitumen:{t:'bitumen', c:0x5a5650}, membrane:{t:'bitumen', c:0xd9dcde}, slab:{t:'slab', c:0x9a968e}};
function dTex(kind){
  if (DTEX[kind]) return DTEX[kind];
  const d = DT[kind], c = dCanvas(d.px[0], d.px[1]); d.paint(c.getContext('2d'), c.width, c.height);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1 / d.w, 1 / d.h);
  try { t.anisotropy = renderer.capabilities.getMaxAnisotropy(); } catch (e) {}
  return (DTEX[kind] = t);
}
function dMat(name, color, extra){
  const M = DMAT[name] || DMAT.plaster;
  return new THREE.MeshLambertMaterial(Object.assign({map: dTex(M.t), color: color != null ? color : M.c, side: THREE.DoubleSide}, extra || {}));
}
// geometry accumulators: positions + uv in metres (the texture repeat turns metres into tiles)
function dAcc(){ return {p:[], uv:[]}; }
function dPush(A, v, u, w){ A.p.push(v.x, v.y, v.z); A.uv.push(u, w); }
function dTri(A, a, b, c){ dPush(A, a[0], a[1], a[2]); dPush(A, b[0], b[1], b[2]); dPush(A, c[0], c[1], c[2]); }
function dMesh(A, mat){
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(A.p, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(A.uv, 2));
  g.computeVertexNormals(); return new THREE.Mesh(g, mat);
}
function dWallQuad(A, a, b, z0, z1, za1, zb1, u0, g0){   // wall a→b from z0 up to za1 at a and zb1 at b (heights above the floor)
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const A0 = [V(a[0], a[1], g0 + z0), u0, z0], B0 = [V(b[0], b[1], g0 + z0), u0 + L, z0], B1 = [V(b[0], b[1], g0 + zb1), u0 + L, zb1], A1 = [V(a[0], a[1], g0 + za1), u0, za1];
  dTri(A, A0, B0, B1); dTri(A, A0, B1, A1);
}
const dLen = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
const dLerp = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
function dArea(P){ let s = 0; for (let i = 0; i < P.length; i++){ const a = P[i], b = P[(i + 1) % P.length]; s += a[0] * b[1] - b[0] * a[1]; } return s / 2; }
function dInset(P, t){   // polygon moved inwards by t (mitred corners)
  const n = P.length, ccw = dArea(P) > 0, out = [];
  for (let i = 0; i < n; i++){
    const p = P[(i + n - 1) % n], c = P[i], q = P[(i + 1) % n];
    const e1 = [c[0] - p[0], c[1] - p[1]], e2 = [q[0] - c[0], q[1] - c[1]], l1 = Math.hypot(...e1) || 1, l2 = Math.hypot(...e2) || 1;
    let n1 = [-e1[1] / l1, e1[0] / l1], n2 = [-e2[1] / l2, e2[0] / l2]; if (!ccw){ n1 = [-n1[0], -n1[1]]; n2 = [-n2[0], -n2[1]]; }
    let m = [n1[0] + n2[0], n1[1] + n2[1]]; const ml = Math.hypot(...m) || 1; m = [m[0] / ml, m[1] / ml];
    const cs = Math.max(.35, m[0] * n1[0] + m[1] * n1[1]); out.push([c[0] + m[0] * t / cs, c[1] + m[1] * t / cs]);
  }
  return out;
}
function dOutward(P, i){   // unit outward normal of edge i
  const a = P[i], b = P[(i + 1) % P.length], L = dLen(a, b) || 1; let n = [(b[1] - a[1]) / L, -(b[0] - a[0]) / L];
  if (dArea(P) < 0) n = [-n[0], -n[1]]; return n;
}
// 09.12.2026: roof plane from 3D corners [x, y, z above g0] (convex, fan-triangulated); uv in metres: along the base edge b0→b1 and up the slope
function dRoofFace(A, pts, g0, b0, b1){
  const dx = b1[0] - b0[0], dy = b1[1] - b0[1], L = Math.hypot(dx, dy) || 1, ux = dx / L, uy = dy / L;
  const zb = pts[0][2], V3 = q => { const rx = q[0] - b0[0], ry = q[1] - b0[1], pu = rx * ux + ry * uy, pv = -rx * uy + ry * ux; return [V(q[0], q[1], g0 + q[2]), pu, Math.hypot(pv, q[2] - zb)]; };
  for (let i = 1; i < pts.length - 1; i++) dTri(A, V3(pts[0]), V3(pts[i]), V3(pts[i + 1]));
}
// 09.12.2026: кровля по поперечному профилю (базилика, ступенчатые цеха). s — расстояние от линии ребра R.e внутрь здания, z(s) — ломаная R.prof
//   [[s, z, цвет?], ...] (цвет — у участка, начинающегося в этой точке); одинаковое s дважды = вертикальный уступ (стена верхнего пролёта).
//   t:'basilica' строит профиль сам: c0..c1 — центральный пролёт (м от ребра e), eA/eB — карнизы наружных стен (s = 0 и дальняя стена),
//   hs (hsA/hsB) — низ боковых скатов у стен центрального пролёта, hc — верх стен центрального пролёта, b.h — конёк. Скаты боковых пролётов
//   падают наружу; выступ контура за дальней стеной основного объёма оказывается под продолжением бокового ската. Торцы закрыты ступенчатым фронтоном.
function dProf(b, R, P){
  const e = R.e || 0, a = P[e], c = P[(e + 1) % P.length], L = dLen(a, c) || 1, u = [(c[0] - a[0]) / L, (c[1] - a[1]) / L];
  const o = dOutward(P, e), nI = [-o[0], -o[1]];
  const S = q => (q[0] - a[0]) * nI[0] + (q[1] - a[1]) * nI[1], T = q => (q[0] - a[0]) * u[0] + (q[1] - a[1]) * u[1];
  const smax = Math.max(...P.map(S));
  let pr = R.prof;
  if (!pr){
    const H = b.h, c0 = R.c0 != null ? R.c0 : smax / 3, c1 = R.c1 != null ? R.c1 : smax * 2 / 3, hs = R.hs != null ? R.hs : H - 4, hc = R.hc != null ? R.hc : H - 1;
    const eA = R.eA != null ? R.eA : hs - 1;
    pr = [[0, eA], [c0, R.hsA != null ? R.hsA : hs], [c0, hc], [(c0 + c1) / 2, H], [c1, hc], [c1, R.hsB != null ? R.hsB : hs], [smax, R.eB != null ? R.eB : eA]];
  }
  const zAt = (s, dir) => {   // dir > 0: значение справа от s (со стороны больших s), dir < 0: слева — на уступе это низ/верх стены
    if (s <= pr[0][0]) return pr[0][1]; if (s >= pr[pr.length - 1][0]) return pr[pr.length - 1][1];
    for (let i = 0; i + 1 < pr.length; i++){ const p = pr[i], q = pr[i + 1]; if (q[0] - p[0] < 1e-6) continue;
      if (dir > 0 ? (s >= p[0] && s < q[0]) : (s > p[0] && s <= q[0])) return p[1] + (q[1] - p[1]) * (s - p[0]) / (q[0] - p[0]); }
    return pr[pr.length - 1][1];
  };
  const pt = (s, t) => [a[0] + u[0] * t + nI[0] * s, a[1] + u[1] * t + nI[1] * s];
  const clip = (lo, hi) => {   // часть контура в полосе lo ≤ s ≤ hi (Сазерленд — Ходжмен)
    let poly = P;
    for (const [k, sg] of [[lo, 1], [hi, -1]]){ const out = [], f = q => (S(q) - k) * sg;
      for (let i = 0; i < poly.length; i++){ const A = poly[i], B = poly[(i + 1) % poly.length], fa = f(A), fb = f(B);
        if (fa >= 0) out.push(A); if ((fa >= 0) !== (fb >= 0)){ const t = fa / (fa - fb); out.push([A[0] + (B[0] - A[0]) * t, A[1] + (B[1] - A[1]) * t]); } }
      poly = out.filter((q, i, arr) => dLen(q, arr[(i + 1) % arr.length]) > 1e-4); if (poly.length < 3) return []; }
    return poly;
  };
  const tRange = s => { const C = clip(s - .02, s + .02); if (!C.length) return null; const ts = C.map(T); return [Math.min(...ts), Math.max(...ts)]; };
  return {S, T, pt, pr, zAt, clip, tRange, smax, zmin: Math.min(...pr.filter(p => p[0] <= smax + .01).map(p => p[1]))};
}
function dProfBuild(b, PF, P, g0, roofMat, matName, topMat, grpMeshes, ln, eave){
  const {S, T, pt, pr, zAt, clip, tRange} = PF, byC = new Map();
  let cur = null;
  for (let i = 0; i + 1 < pr.length; i++){
    if (pr[i][2] != null) cur = pr[i][2];
    const p = pr[i], q = pr[i + 1], ds = q[0] - p[0]; if (ds < 1e-3) continue;
    const C = clip(p[0], q[0]); if (C.length < 3) continue;
    const k = (q[1] - p[1]) / ds, sl = Math.sqrt(1 + k * k), key = cur == null ? 'm' : cur;
    if (!byC.has(key)) byC.set(key, dAcc()); const A = byC.get(key);
    const vx = r => { const s = S(r), z = p[1] + k * (s - p[0]); return [V(r[0], r[1], g0 + z + .03), T(r), (s - p[0]) * sl]; };
    THREE.ShapeUtils.triangulateShape(C.map(r => new THREE.Vector2(r[0], r[1])), []).forEach(tr => dTri(A, ...tr.map(j => vx(C[j]))));
  }
  let roofMesh = null;
  for (const [key, A] of byC){ const m = dMesh(A, key === 'm' ? roofMat : dMat(matName, key)); if (!roofMesh && key === 'm') roofMesh = m; else grpMeshes.push(m); }
  if (!roofMesh && byC.size){ roofMesh = grpMeshes.pop(); }
  // стены выше общего карниза: по каждому ребру контура, верх — по профилю (на торцах — ступенчатый фронтон)
  const GA = dAcc(), n = P.length; let u = 0;
  for (let i = 0; i < n; i++){
    const A = P[i], C = P[(i + 1) % n], sa = S(A), sc = S(C), Le = dLen(A, C);
    if (Math.abs(sc - sa) < 1e-3){
      const o = dOutward(P, i), dir = (o[0] * (pt(1, 0)[0] - pt(0, 0)[0]) + o[1] * (pt(1, 0)[1] - pt(0, 0)[1])) < 0 ? 1 : -1, z = zAt(sa, dir);
      if (z - eave > .01){ dWallQuad(GA, A, C, eave, 0, z, z, u, g0); ln.push(V(A[0], A[1], g0 + z), V(C[0], C[1], g0 + z)); }
    } else {
      const lo = Math.min(sa, sc), hi = Math.max(sa, sc), sg = Math.sign(sc - sa);
      const ss = [sa, ...pr.map(p => p[0]).filter(s => s > lo + 1e-3 && s < hi - 1e-3).sort((x, y) => sg * (x - y)), sc].filter((s, j, arr) => !j || Math.abs(s - arr[j - 1]) > 1e-4);
      for (let j = 0; j + 1 < ss.length; j++){
        const s0 = ss[j], s1 = ss[j + 1], l0 = (s0 - sa) / (sc - sa), l1 = (s1 - sa) / (sc - sa), p0 = dLerp(A, C, l0), p1 = dLerp(A, C, l1);
        const z0 = zAt(s0, sg), z1 = zAt(s1, -sg);
        dWallQuad(GA, p0, p1, eave, 0, z0, z1, u + l0 * Le, g0); ln.push(V(p0[0], p0[1], g0 + z0), V(p1[0], p1[1], g0 + z1));
        if (j && Math.abs(zAt(s0, -sg) - z0) > .01) ln.push(V(p0[0], p0[1], g0 + zAt(s0, -sg)), V(p0[0], p0[1], g0 + z0));
      }
    }
    u += Le;
  }
  // уступы профиля — продольные стены верхнего пролёта над нижними скатами; коньки
  for (let i = 0; i + 1 < pr.length; i++){
    const p = pr[i], q = pr[i + 1];
    if (q[0] - p[0] < 1e-6 && Math.abs(q[1] - p[1]) > .01){ const r = tRange(p[0]); if (!r) continue;
      const a0 = pt(p[0], r[0]), a1 = pt(p[0], r[1]), zl = Math.min(p[1], q[1]), zh = Math.max(p[1], q[1]);
      dWallQuad(GA, a0, a1, zl, 0, zh, zh, 0, g0); ln.push(V(a0[0], a0[1], g0 + zh), V(a1[0], a1[1], g0 + zh)); }
    if (i > 0){ const m = pr[i - 1]; if (p[0] - m[0] > 1e-3 && q[0] - p[0] > 1e-3 && p[1] > m[1] + .05 && p[1] > q[1] + .05){ const r = tRange(p[0]); if (!r) continue;
      const a0 = pt(p[0], r[0]), a1 = pt(p[0], r[1]), rc = tubeAlong([V(a0[0], a0[1], g0 + p[1] + .06), V(a1[0], a1[1], g0 + p[1] + .06)], .07, 0x7f888e); rc.material.emissive = new THREE.Color(0); grpMeshes.push(rc); } }
  }
  grpMeshes.push(dMesh(GA, topMat));
  return roofMesh;
}
// wall-top profile: heights at both ends of every edge (flat: H; gable/arch: eave on all corners, the gable/arch above it is added separately)
function buildDet(b){
  if (b.det.inside) return;   // 09.12.2026 (Т. В.): помещение внутри другого здания под его кровлей (котельная К3 — в цехе порошковой покраски) — отдельный объём не строим
  if (b.det.hero && typeof heroDet === 'function' && heroDet(b)) return;   // 09.12.2026: отдельная подробная модель по фото (app/hero_part.js)
  // b.stack — 2-й ярус на крыше нижнего (бытовки, 29.11.2026): при «Рельеф ×3» масштабируется только земля под нижним ярусом
  if (b.det.frame){   // 08.12.2026: открытая конструкция без стен (ферма-навес) — только детали det.extra (только в тестовой сборке, где такие данные есть)
    const root = new THREE.Group(); root.userData = {kind:'b', b}; detExtras(b, root, gy(b.base)); gB.add(root);
    root.traverse(o => { if (o.isMesh) pickables.push(o); }); bMeshes[b.k] = root; return;
  }
  const D = b.det, P = b.poly, n = P.length, g0 = gy(b.base - (b.stack || 0)) + (b.stack || 0), R = D.roof || {t:'flat'};
  const PR = (R.rect && R.rect.length === 4) ? (typeof hEditXf === 'function' ? R.rect.map(hEditXf(b).f) : R.rect) : P;   // 09.12.2026: R.rect — 4 угла кровли, когда контур стен не четырёхугольник (стены идут по b.poly); 10.12.2026 (ревью, 3dplan2): углы кровли едут за правкой «сдвиг/поворот», как контур (b43)
  const prof = R.t === 'basilica' || R.t === 'prof', PF = prof ? dProf(b, R, P) : null;   // 09.12.2026: кровля по поперечному профилю (dProf)
  const pitched = prof || ((R.t === 'gable' || R.t === 'arch' || R.t === 'shed' || R.t === 'hip' || R.t === 'multi') && PR.length === 4);   // 09.12.2026: + shed (односкатная), hip (вальмовая)
  const H = b.h, eave = prof ? PF.zmin : pitched ? Math.min(R.eave || H - 1.5, H) : H;
  const top = pitched ? H : H, par = (!pitched && R.par) ? R.par : 0, roofZ = H - par;
  const grpMeshes = [];
  // wall bands
  const bands = (D.walls && D.walls.length ? D.walls : [{m:'plaster'}]).map((w, i, arr)=>({m:w.m, c:w.c, z0:i ? Math.min(arr[i - 1].z1, eave) : (D.plinth != null ? D.plinth : .45), z1:Math.min(w.z1 == null ? 999 : w.z1, eave)}));
  const plinthTop = bands[0].z0;
  const LOW = D.low && D.low.e ? D.low : null;   // 09.12.2026: низкая часть контура (переход цех–цех) — рёбра LOW.e стен до LOW.z, плоская кровля на этом уровне
  const mk = (z0, z1, mat) => { const A = dAcc(); let u = 0; for (let i = 0; i < n; i++){ const a = P[i], c = P[(i + 1) % n], zz = (LOW && LOW.e.includes(i)) ? Math.min(z1, LOW.z) : z1; if (zz > z0 + .001) dWallQuad(A, a, c, z0, zz, zz, zz, u, g0); u += dLen(a, c); } return dMesh(A, mat); };
  let root = null;
  for (const w of bands){ if (w.z1 - w.z0 < .02) continue; const m = mk(w.z0, w.z1, dMat(w.m, w.c)); grpMeshes.push(m); if (!root || w.z1 - w.z0 > root.userData.hh) { root = m; root.userData.hh = w.z1 - w.z0; } }
  if (plinthTop > .01) grpMeshes.push(mk(-.35, plinthTop, dMat('concrete', D.plinthC)));
  const topMat = dMat(bands[bands.length - 1].m, bands[bands.length - 1].c);
  // parapet: outer wall above the roof, inner face and coping
  if (par > 0){
    const I = dInset(P, .25), A = dAcc(), C = dAcc(); let u = 0;
    for (let i = 0; i < n; i++){ const a = I[i], c = I[(i + 1) % n]; dWallQuad(A, c, a, roofZ, H, H, H, u, g0); u += dLen(a, c);
      const o0 = P[i], o1 = P[(i + 1) % n]; dTri(C, [V(o0[0], o0[1], g0 + H + .04), o0[0], o0[1]], [V(o1[0], o1[1], g0 + H + .04), o1[0], o1[1]], [V(c[0], c[1], g0 + H + .04), c[0], c[1]]);
      dTri(C, [V(o0[0], o0[1], g0 + H + .04), o0[0], o0[1]], [V(c[0], c[1], g0 + H + .04), c[0], c[1]], [V(a[0], a[1], g0 + H + .04), a[0], a[1]]); }
    grpMeshes.push(dMesh(A, topMat), dMesh(C, new THREE.MeshLambertMaterial({color:D.copeC || 0x8d969b, side:THREE.DoubleSide})));
  }
  // roof
  const roofMat = dMat(R.mat || (pitched ? 'roofmetal' : 'bitumen'), R.c);
  let roofMesh = null;
  const profLn = [];
  if (prof){
    roofMesh = dProfBuild(b, PF, P, g0, roofMat, R.mat || 'roofmetal', topMat, grpMeshes, profLn, eave);
  } else if (R.t === 'gable' && PR.length === 4){
    const e = R.e || 0, A0 = PR[e], A1 = PR[(e + 1) % 4], B1 = PR[(e + 2) % 4], B0 = PR[(e + 3) % 4];
    // 09.12.2026: rp — где конёк поперёк пролёта (доля от ребра e; по умолчанию .5), c2 — цвет второго ската (ржавая полоса b31)
    const rp = R.rp != null ? R.rp : .5;
    const R0 = dLerp(A0, B0, rp), R1 = dLerp(A1, B1, rp), spanW = dLen(A0, B0), spanA = Math.max(spanW * rp, .5), spanB = Math.max(spanW * (1 - rp), .5), rise = top - eave, ov = .35, slA = rise / spanA, slB = rise / spanB;
    const nA = dOutward(PR, e), nB = dOutward(PR, (e + 2) % 4);
    const ex = (p, nn, d) => [p[0] + nn[0] * d, p[1] + nn[1] * d];
    const RA = dAcc(), RB = R.c2 != null ? dAcc() : RA;
    const slope = (Acc, E0, E1, Q0, Q1, sp, sl) => { const L = dLen(E0, E1), sLen = Math.hypot(sp + ov, rise + ov * sl);
      dTri(Acc, [V(E0[0], E0[1], g0 + eave - ov * sl), 0, 0], [V(E1[0], E1[1], g0 + eave - ov * sl), L, 0], [V(Q1[0], Q1[1], g0 + top + .02), L, sLen]);
      dTri(Acc, [V(E0[0], E0[1], g0 + eave - ov * sl), 0, 0], [V(Q1[0], Q1[1], g0 + top + .02), L, sLen], [V(Q0[0], Q0[1], g0 + top + .02), 0, sLen]); };
    slope(RA, ex(A0, nA, ov), ex(A1, nA, ov), R0, R1, spanA, slA); slope(RB, ex(B1, nB, ov), ex(B0, nB, ov), R1, R0, spanB, slB);
    roofMesh = dMesh(RA, roofMat);
    if (RB !== RA){ const m2 = dMesh(RB, dMat(R.mat || 'roofmetal', R.c2)); grpMeshes.push(m2); }
    // gable end walls above the eave
    const GA = dAcc(); for (const [p, q, r] of [[A1, B1, R1], [B0, A0, R0]]){ const L = dLen(p, q);
      dTri(GA, [V(p[0], p[1], g0 + eave), 0, eave], [V(q[0], q[1], g0 + eave), L, eave], [V(r[0], r[1], g0 + top), L * (p === A1 ? rp : 1 - rp), top]); }
    grpMeshes.push(dMesh(GA, topMat));
    // ridge cap and gutters with downpipes at the eave corners
    const rc = tubeAlong([V(R0[0], R0[1], g0 + top + .05), V(R1[0], R1[1], g0 + top + .05)], .07, 0x7f888e); rc.material.emissive = new THREE.Color(0); grpMeshes.push(rc);
    for (const [E0, E1, nn, slx] of [[A0, A1, nA, slA], [B1, B0, nB, slB]]){ const a = ex(E0, nn, ov + .05), c = ex(E1, nn, ov + .05), z = g0 + eave - ov * slx - .08;
      const gt = tubeAlong([V(a[0], a[1], z), V(c[0], c[1], z)], .07, 0x8d969b); gt.material.emissive = new THREE.Color(0); grpMeshes.push(gt);
      for (const p of [a, c]){ const dp = tubeAlong([V(p[0], p[1], z), V(p[0], p[1], g0 + .25)], .05, 0x8d969b); dp.material.emissive = new THREE.Color(0); grpMeshes.push(dp); } }
  } else if (R.t === 'arch' && PR.length === 4){
    const e = R.e || 0, A0 = PR[e], A1 = PR[(e + 1) % 4], B1 = PR[(e + 2) % 4], B0 = PR[(e + 3) % 4];
    const span = dLen(A0, B0), f = top - eave, Rr = (span * span / 4 + f * f) / (2 * f), N = 24, ov = .3;
    const zA = s => eave + Math.sqrt(Math.max(0, Rr * Rr - (s - span / 2) * (s - span / 2))) - (Rr - f);   // s: distance across the span
    const RA = dAcc(), L = dLen(A0, A1); let acc = 0;
    for (let k = 0; k < N; k++){
      const s0 = -ov + (span + 2 * ov) * k / N, s1 = -ov + (span + 2 * ov) * (k + 1) / N;
      const p0 = dLerp(A0, B0, s0 / span), q0 = dLerp(A1, B1, s0 / span), p1 = dLerp(A0, B0, s1 / span), q1 = dLerp(A1, B1, s1 / span);
      const z0 = zA(s0) + .03, z1 = zA(s1) + .03, dl = Math.hypot(s1 - s0, z1 - z0);
      dTri(RA, [V(p0[0], p0[1], g0 + z0), 0, acc], [V(q0[0], q0[1], g0 + z0), L, acc], [V(q1[0], q1[1], g0 + z1), L, acc + dl]);
      dTri(RA, [V(p0[0], p0[1], g0 + z0), 0, acc], [V(q1[0], q1[1], g0 + z1), L, acc + dl], [V(p1[0], p1[1], g0 + z1), 0, acc + dl]); acc += dl;
    }
    roofMesh = dMesh(RA, roofMat);
    const GA = dAcc(); for (const [p, q] of [[A1, B1], [B0, A0]]){ const L2 = dLen(p, q), M = 16;
      for (let k = 0; k < M; k++){ const s0 = L2 * k / M, s1 = L2 * (k + 1) / M, a = dLerp(p, q, s0 / L2), c = dLerp(p, q, s1 / L2);
        const sp = (s) => (p === A1 ? s : L2 - s);   // distance across the span from the A side
        const z0 = zA(sp(s0)), z1 = zA(sp(s1));
        dTri(GA, [V(a[0], a[1], g0 + eave), s0, eave], [V(c[0], c[1], g0 + eave), s1, eave], [V(c[0], c[1], g0 + z1), s1, z1]);
        dTri(GA, [V(a[0], a[1], g0 + eave), s0, eave], [V(c[0], c[1], g0 + z1), s1, z1], [V(a[0], a[1], g0 + z0), s0, z0]); } }
    grpMeshes.push(dMesh(GA, topMat));
  } else if (R.t === 'multi' && PR.length === 4){
    // 09.12.2026: многопролётная — n параллельных двускатных пролётов поверх контура; e — ребро ВДОЛЬ коньков (длинная ось), eave — высота долин/карниза, конёк на b.h; торцы закрыты зубцами
    const e = R.e || 0, A0 = PR[e], A1 = PR[(e + 1) % 4], B1 = PR[(e + 2) % 4], B0 = PR[(e + 3) % 4];
    const nb = Math.max(1, R.n || 2), span = dLen(A0, B0), w = span / nb, rise = top - eave, sl = rise / Math.max(w / 2, .5), ov = .3, L = dLen(A0, A1);
    const RA = dAcc(), pts = [-ov]; for (let j = 0; j < nb; j++) pts.push(j * w + w / 2, (j + 1) * w); pts.push(span + ov);
    const zAt = s => s <= 0 ? eave + s * sl : s >= span ? eave - (s - span) * sl : eave + rise * (1 - Math.abs(2 * ((s % w) || (s === span ? w : 0)) / w - 1));
    const P3 = (s, t, z) => { const a = dLerp(A0, B0, s / span), b = dLerp(A1, B1, s / span); return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, z]; };
    let acc = 0;
    for (let k = 0; k < pts.length - 1; k++){ const s0 = pts[k], s1 = pts[k + 1], z0 = zAt(s0) + .03, z1 = zAt(s1) + .03, dl = Math.hypot(s1 - s0, z1 - z0);
      const a0 = P3(s0, 0, z0), b0 = P3(s0, 1, z0), a1 = P3(s1, 0, z1), b1 = P3(s1, 1, z1);
      dTri(RA, [V(a0[0], a0[1], g0 + a0[2]), 0, acc], [V(b0[0], b0[1], g0 + b0[2]), L, acc], [V(b1[0], b1[1], g0 + b1[2]), L, acc + dl]);
      dTri(RA, [V(a0[0], a0[1], g0 + a0[2]), 0, acc], [V(b1[0], b1[1], g0 + b1[2]), L, acc + dl], [V(a1[0], a1[1], g0 + a1[2]), 0, acc + dl]); acc += dl; }
    roofMesh = dMesh(RA, roofMat);
    const GA = dAcc();
    for (const t of [1, 0]){ const br = [0]; for (let j = 0; j < nb; j++) br.push(j * w + w / 2, (j + 1) * w);
      for (let k = 0; k < br.length - 1; k++){ const s0 = br[k], s1 = br[k + 1], a = P3(s0, t, 0), b = P3(s1, t, 0);
        dTri(GA, [V(a[0], a[1], g0 + eave), s0, eave], [V(b[0], b[1], g0 + eave), s1, eave], [V(b[0], b[1], g0 + zAt(s1)), s1, zAt(s1)]);
        dTri(GA, [V(a[0], a[1], g0 + eave), s0, eave], [V(b[0], b[1], g0 + zAt(s1)), s1, zAt(s1)], [V(a[0], a[1], g0 + zAt(s0)), s0, zAt(s0)]); } }
    grpMeshes.push(dMesh(GA, topMat));
    for (let j = 0; j < nb; j++){ const a = P3(j * w + w / 2, 0, 0), b = P3(j * w + w / 2, 1, 0), rc = tubeAlong([V(a[0], a[1], g0 + top + .05), V(b[0], b[1], g0 + top + .05)], .07, 0x7f888e); rc.material.emissive = new THREE.Color(0); grpMeshes.push(rc); }
  } else if (R.t === 'shed' && PR.length === 4){
    // 09.12.2026: односкатная — e: ребро НИЗКОГО карниза (eave — высота низа), противоположное ребро — на высоте b.h; торцевые стены — трапеции
    const e = R.e || 0, A0 = PR[e], A1 = PR[(e + 1) % 4], B1 = PR[(e + 2) % 4], B0 = PR[(e + 3) % 4];
    const span = dLen(A0, B0), rise = top - eave, sl = rise / Math.max(span, .5), ov = .3, ovT = .12;
    const nA = dOutward(PR, e), nB = dOutward(PR, (e + 2) % 4), ex = (p, nn, d) => [p[0] + nn[0] * d, p[1] + nn[1] * d];
    const RA = dAcc(), zL = eave - ov * sl, zH = top + ovT * sl + .02, a0 = ex(A0, nA, ov), a1 = ex(A1, nA, ov), b1 = ex(B1, nB, ovT), b0 = ex(B0, nB, ovT);
    dRoofFace(RA, [[a0[0], a0[1], zL], [a1[0], a1[1], zL], [b1[0], b1[1], zH], [b0[0], b0[1], zH]], g0, a0, a1);
    roofMesh = dMesh(RA, roofMat);
    // end walls above the low eave (trapezoids) and the high wall up to the roof
    const GA = dAcc(); let uu = 0;
    dWallQuad(GA, A1, B1, eave, eave, eave, top, 0, g0); dWallQuad(GA, B0, A0, eave, eave, top, eave, 0, g0); dWallQuad(GA, B1, B0, eave, top, top, top, 0, g0);
    grpMeshes.push(dMesh(GA, topMat));
    // fascia board and gutter on the low edge
    const FA = dAcc(); dWallQuad(FA, a0, a1, zL - .14, zL + .02, zL + .02, zL + .02, 0, g0);
    grpMeshes.push(dMesh(FA, new THREE.MeshLambertMaterial({color:D.copeC || 0x7d868c, side:THREE.DoubleSide})));
    { const a = ex(A0, nA, ov + .05), c = ex(A1, nA, ov + .05), z = g0 + zL - .12;
      const gt = tubeAlong([V(a[0], a[1], z), V(c[0], c[1], z)], .06, 0x8d969b); gt.material.emissive = new THREE.Color(0); grpMeshes.push(gt);
      const dp = tubeAlong([V(c[0], c[1], z), V(c[0], c[1], g0 + .25)], .045, 0x8d969b); dp.material.emissive = new THREE.Color(0); grpMeshes.push(dp); }
  } else if (R.t === 'hip' && PR.length === 4){
    // 09.12.2026: вальмовая — e: ребро вдоль конька (длинная ось), eave — высота карниза, конёк на b.h; скаты всех сторон одного уклона
    const e = R.e || 0, A0 = PR[e], A1 = PR[(e + 1) % 4], B1 = PR[(e + 2) % 4], B0 = PR[(e + 3) % 4];
    const span = dLen(A0, B0), L = dLen(A0, A1), rise = top - eave, sl = rise / Math.max(span / 2, .5), ov = .35, inset = Math.min(span / 2, L / 2);
    const O = dInset(PR, -ov), zE = eave - ov * sl, zT = top + .02, RA = dAcc();
    const M0 = dLerp(A0, B0, .5), M1 = dLerp(A1, B1, .5), uA = [(A1[0] - A0[0]) / L, (A1[1] - A0[1]) / L];
    const Q0 = [M0[0] + uA[0] * inset, M0[1] + uA[1] * inset, zT], Q1 = [M1[0] - uA[0] * inset, M1[1] - uA[1] * inset, zT];
    const Eo = i => { const q = O[(e + i) % 4]; return [q[0], q[1], zE]; };   // eave corners A0, A1, B1, B0
    dRoofFace(RA, [Eo(0), Eo(1), Q1, Q0], g0, Eo(0), Eo(1));
    dRoofFace(RA, [Eo(2), Eo(3), Q0, Q1], g0, Eo(2), Eo(3));
    dRoofFace(RA, [Eo(1), Eo(2), Q1], g0, Eo(1), Eo(2));
    dRoofFace(RA, [Eo(3), Eo(0), Q0], g0, Eo(3), Eo(0));
    roofMesh = dMesh(RA, roofMat);
    if (Math.hypot(Q1[0] - Q0[0], Q1[1] - Q0[1]) > .3){ const rc = tubeAlong([V(Q0[0], Q0[1], g0 + zT + .04), V(Q1[0], Q1[1], g0 + zT + .04)], .07, 0x7f888e); rc.material.emissive = new THREE.Color(0); grpMeshes.push(rc); }
    for (const [i, j] of [[0, 1], [2, 3]]){ const a = Eo(i), c = Eo(j), z = g0 + zE - .1;
      const gt = tubeAlong([V(a[0], a[1], z), V(c[0], c[1], z)], .06, 0x8d969b); gt.material.emissive = new THREE.Color(0); grpMeshes.push(gt);
      const dp = tubeAlong([V(c[0], c[1], z), V(c[0], c[1], g0 + .25)], .045, 0x8d969b); dp.material.emissive = new THREE.Color(0); grpMeshes.push(dp); }
  } else {
    const I = par > 0 ? dInset(P, .25) : P, RA = dAcc();
    THREE.ShapeUtils.triangulateShape(I.map(p=>new THREE.Vector2(p[0], p[1])), []).forEach(t=>dTri(RA, ...t.map(i=>[V(I[i][0], I[i][1], g0 + roofZ + .01), I[i][0], I[i][1]])));
    roofMesh = dMesh(RA, roofMat);
    // roof edge flashing when there is no parapet
    if (!par && !D.flush){ const C = dAcc(), O = dInset(P, -.12); let u = 0;   // flush: под 2-м ярусом (бытовки) — без отлива, грани ярусов совпадают
      for (let i = 0; i < n; i++){ const a = O[i], c = O[(i + 1) % n]; dWallQuad(C, a, c, H - .25, H + .06, H + .06, H + .06, u, g0); u += dLen(a, c); }
      grpMeshes.push(dMesh(C, new THREE.MeshLambertMaterial({color:D.copeC || 0x7d868c, side:THREE.DoubleSide}))); }
  }
  if (pitched && !prof && PR !== P){   // 09.12.2026: контур стен шире прямоугольной кровли (выступы) — плоская крышка на уровне карниза, чтобы не было дыр
    const cap = (Q, z) => { const CA = dAcc(); THREE.ShapeUtils.triangulateShape(Q.map(p=>new THREE.Vector2(p[0], p[1])), []).forEach(t=>dTri(CA, ...t.map(i=>[V(Q[i][0], Q[i][1], g0 + z - .02), Q[i][0], Q[i][1]]))); grpMeshes.push(dMesh(CA, roofMat)); };
    if (LOW){   // переход: своя плоская кровля на уровне кромки соседнего цеха; основной контур — без выступа; стена основного корпуса над переходом — до карниза
      const e0 = Math.min(...LOW.e), e1 = Math.max(...LOW.e) + 1, Pm = P.filter((_, i) => i <= e0 || i >= e1), Pt = P.slice(e0, e1 + 1);
      cap(Pm, eave); cap(Pt, LOW.z);
      const WA = dAcc(); dWallQuad(WA, P[e1], P[e0], LOW.z, eave, eave, eave, 0, g0); grpMeshes.push(dMesh(WA, topMat));
    } else cap(P, eave); }
  // floor belts (slab edges) of multi-storey parts
  for (const z of (D.floors || [])){ const C = dAcc(), O = dInset(P, -.03); let u = 0;
    for (let i = 0; i < n; i++){ const a = O[i], c = O[(i + 1) % n]; dWallQuad(C, a, c, z - .12, z + .12, z + .12, z + .12, u, g0); u += dLen(a, c); }
    grpMeshes.push(dMesh(C, dMat('concrete', 0xb3afa6))); }
  if (!root) root = grpMeshes.shift();
  root.userData = {kind:'b', b};
  for (const m of grpMeshes){ if (m === root) continue; m.userData = {kind:'b', b}; root.add(m); }
  if (roofMesh){ roofMesh.userData = {kind:'b', b}; root.add(roofMesh); }
  // outline of the walls and the roof edge
  const ln = [];
  for (let i = 0; i < n; i++){ const a = P[i], c = P[(i + 1) % n];
    if (prof){ const s = PF.S(a), zt = Math.max(PF.zAt(s, 1), PF.zAt(s, -1)); ln.push(V(a[0], a[1], g0), V(c[0], c[1], g0), V(a[0], a[1], g0), V(a[0], a[1], g0 + zt)); continue; }   // 09.12.2026: верх стен по профилю — profLn
    const ez = (LOW && LOW.e.includes(i)) ? Math.min(eave, LOW.z) : eave, ea = (LOW && (LOW.e.includes(i) || LOW.e.includes((i + n - 1) % n))) ? Math.min(eave, LOW.z) : eave;
    ln.push(V(a[0], a[1], g0), V(c[0], c[1], g0), V(a[0], a[1], g0 + ez), V(c[0], c[1], g0 + ez), V(a[0], a[1], g0), V(a[0], a[1], g0 + (pitched ? ea : H))); }
  ln.push(...profLn);
  const el = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(ln), new THREE.LineBasicMaterial({color:b.edited ? 0xb06a00 : 0x46535a, transparent:true, opacity:.55})); root.add(el);
  detOpenings(b, root, g0); detExtras(b, root, g0); detBands(b, root, g0, P.map(()=>eave));
  if (b.skirt) addSkirt(b, root, 0);
  (b.kind === 'tp' || b.kind === 'tr' ? gTP : gB).add(root); pickables.push(root); if (roofMesh) pickables.push(roofMesh); bMeshes[b.k] = root;
}
function dEdgePt(P, e, s){ const a = P[e], b = P[(e + 1) % P.length], L = dLen(a, b) || 1; return [a[0] + (b[0] - a[0]) * s / L, a[1] + (b[1] - a[1]) * s / L]; }
function detOpenings(b, root, g0){
  const P = b.poly, D = b.det;
  for (const o of (D.open || [])){
    const a = P[o.e], c = P[(o.e + 1) % P.length], L = dLen(a, c) || 1, dir = [(c[0] - a[0]) / L, (c[1] - a[1]) / L], nn = dOutward(P, o.e);
    const s0 = o.s0 < 0 ? L + o.s0 : o.s0, s1 = o.s1 < 0 ? L + o.s1 : o.s1, w = s1 - s0, h = o.z1 - o.z0, mid = (s0 + s1) / 2, rot = Math.atan2(dir[1], dir[0]);
    const at = (s, z, d) => { const p = [a[0] + dir[0] * s + nn[0] * d, a[1] + dir[1] * s + nn[1] * d]; return V(p[0], p[1], g0 + z); };
    const box = (ww, hh, dd, s, z, d, col, em) => { const m = new THREE.Mesh(new THREE.BoxGeometry(ww, hh, dd), new THREE.MeshLambertMaterial({color:col, emissive:em || 0})); m.position.copy(at(s, z, d)); m.rotation.y = rot; m.userData = {kind:'b', b}; root.add(m); return m; };
    if (o.t === 'win'){
      const k = o.n || Math.max(1, Math.round(w / 1.5));
      box(w + .12, h + .12, .06, mid, o.z0 + h / 2, .03, 0xe3e6e8);
      box(w, h, .07, mid, o.z0 + h / 2, .045, 0x4b6477, 0x0b151d);
      for (let j = 1; j < k; j++) box(.06, h, .09, s0 + w * j / k, o.z0 + h / 2, .06, 0xe3e6e8);
      box(w + .2, .06, .2, mid, o.z0 - .03, .1, 0xc9ccce);
    } else if (o.t === 'gate'){
      box(w + .2, h + .1, .08, mid, o.z0 + h / 2, .04, 0x6f777c); box(w, h, .1, mid, o.z0 + h / 2, .06, o.c || 0x9aa3a8);
      for (let z = o.z0 + .5; z < o.z1 - .1; z += .5) box(w, .03, .12, mid, z, .07, 0x7d868d);
    } else if (o.t === 'fan'){   // window fan: a frame with a round fan in it
      box(w + .1, h + .1, .07, mid, o.z0 + h / 2, .035, 0xd9dcde); box(w, h, .08, mid, o.z0 + h / 2, .05, 0x39434a);
      const f = new THREE.Mesh(new THREE.CylinderGeometry(Math.min(w, h) * .42, Math.min(w, h) * .42, .06, 18), new THREE.MeshLambertMaterial({color:0x8b949a}));
      f.position.copy(at(mid, o.z0 + h / 2, .1)); f.rotation.set(Math.PI / 2, 0, 0); f.rotation.order = 'YXZ'; f.rotation.y = rot; f.userData = {kind:'b', b}; root.add(f);
      for (const k of [-1, 0, 1]) box(Math.min(w, h) * .8, .025, .1, mid, o.z0 + h / 2 + k * Math.min(w, h) * .2, .14, 0x5d666b);
    } else if (o.t === 'panel'){   // flat sheet cladding over part of a wall (a door may sit on it)
      box(w, h, .03, mid, o.z0 + h / 2, .015, o.c || 0xb9c0c4);
    } else if (o.t === 'louvre'){
      box(w, h, .08, mid, o.z0 + h / 2, .04, 0x5d666b); for (let z = o.z0 + .08; z < o.z1; z += .1) box(w - .04, .02, .12, mid, z, .07, 0x9aa1a5);
    } else {   // door
      box(w + .1, h + .06, .07, mid, o.z0 + h / 2, .035, 0x4f585d); box(w, h, .09, mid, o.z0 + h / 2, .05, o.c || 0x7a8489);
      if (o.canopy) box(w + .6, .08, o.canopy, mid, o.z1 + .3, o.canopy / 2, 0x8a9399);
    }
  }
}
// 08.12.2026: many thin square bars as one mesh (trusses, stairs, railings): segs = [[Vector3, Vector3], ...]
function dBars(segs, w, col, b){
  const pos = [], up = new THREE.Vector3(0, 1, 0), base = new THREE.BoxGeometry(w, 1, w).toNonIndexed().attributes.position.array, m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3(), v = new THREE.Vector3();
  for (const [p, e] of segs){ const d = e.clone().sub(p), l = d.length(); if (l < .01) continue; q.setFromUnitVectors(up, d.normalize()); sc.set(1, l, 1); m4.compose(p.clone().add(e).multiplyScalar(.5), q, sc);
    for (let i = 0; i < base.length; i += 3){ v.set(base[i], base[i + 1], base[i + 2]).applyMatrix4(m4); pos.push(v.x, v.y, v.z); } }
  const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({color:col})); m.userData = {kind:'b', b}; return m;
}
function detExtras(b, root, g0){
  const P = b.poly, D = b.det;
  for (const x of (D.extra || [])){
    if (x.t === 'flue'){   // steel flue pipe on wall brackets, out of the wall at z0, up past the roof to z1
      const p = dEdgePt(P, x.e, x.s), nn = dOutward(P, x.e), q = [p[0] + nn[0] * x.off, p[1] + nn[1] * x.off];
      const pipe = tubeAlong([V(p[0], p[1], g0 + x.z0), V(q[0], q[1], g0 + x.z0), V(q[0], q[1], g0 + x.z1)], x.r || .15, 0x8a9196); pipe.material.emissive = new THREE.Color(0); pipe.userData = {kind:'b', b}; root.add(pipe);
      for (let z = x.z0 + 1.5; z < x.z1 - .5; z += 2.2){ const br = tubeAlong([V(p[0], p[1], g0 + z), V(q[0], q[1], g0 + z)], .03, 0x5d666b); br.material.emissive = new THREE.Color(0); root.add(br); }
    } else if (x.t === 'canopy'){
      const a = dEdgePt(P, x.e, x.s0), c = dEdgePt(P, x.e, x.s1), nn = dOutward(P, x.e), d = x.d || 1.2, A = dAcc();
      const a2 = [a[0] + nn[0] * d, a[1] + nn[1] * d], c2 = [c[0] + nn[0] * d, c[1] + nn[1] * d], z = g0 + x.z, zl = z - (x.drop || .25);
      dTri(A, [V(a[0], a[1], z), 0, 0], [V(c[0], c[1], z), dLen(a, c), 0], [V(c2[0], c2[1], zl), dLen(a, c), d]); dTri(A, [V(a[0], a[1], z), 0, 0], [V(c2[0], c2[1], zl), dLen(a, c), d], [V(a2[0], a2[1], zl), 0, d]);
      const m = dMesh(A, dMat('roofmetal', x.c || 0x8e979c)); m.userData = {kind:'b', b}; root.add(m);
    } else if (x.t === 'box'){    // a box standing at a wall: steel platform, cabinet (w along the wall, d out of it)
      const a = P[x.e], c = P[(x.e + 1) % P.length], p = dEdgePt(P, x.e, x.s), nn = dOutward(P, x.e);
      const m = new THREE.Mesh(new THREE.BoxGeometry(x.w, x.h, x.d), new THREE.MeshLambertMaterial({color:x.c || 0x4a5054}));
      m.position.copy(V(p[0] + nn[0] * x.off, p[1] + nn[1] * x.off, g0 + (x.z || 0) + x.h / 2)); m.rotation.y = Math.atan2(c[1] - a[1], c[0] - a[0]); m.userData = {kind:'b', b}; root.add(m);
    } else if (x.t === 'dome'){   // 28.10.2026 (chapel, bot task №17): drum + onion dome + Orthodox cross on the roof; z — base above b.base, f — edge the cross faces along
      const c0 = E.centroid(P), cx = c0[0] + (x.dx || 0), cy = c0[1] + (x.dy || 0), z0 = g0 + x.z, rd = x.rd || .32, hd = x.hd || .55, rb = x.rb || .4, hb = x.hb || .75;
      const gold = new THREE.MeshLambertMaterial({color:x.g || 0xd9ab45, emissive:0x3b2a06});
      const drum = new THREE.Mesh(new THREE.CylinderGeometry(rd, rd, hd, 20), new THREE.MeshLambertMaterial({color:x.c || 0xa8352f}));
      drum.position.copy(V(cx, cy, 0)); drum.position.y = z0 + hd / 2; drum.userData = {kind:'b', b}; root.add(drum);
      const ring = new THREE.Mesh(new THREE.CylinderGeometry(rd + .04, rd + .04, .07, 20), gold); ring.position.copy(drum.position); ring.position.y = z0 + hd - .03; root.add(ring);
      const prof = [[rd * .92, 0], [rb * .93, hb * .17], [rb, hb * .36], [rb * .93, hb * .52], [rb * .62, hb * .72], [rb * .26, hb * .88], [.035, hb]].map(p=>new THREE.Vector2(p[0], p[1]));
      const bulb = new THREE.Mesh(new THREE.LatheGeometry(prof, 24), gold); bulb.position.copy(drum.position); bulb.position.y = z0 + hd; bulb.userData = {kind:'b', b}; root.add(bulb);
      const zc = z0 + hd + hb, hc = x.hc || .95, cw = x.cw || .42, t = .045, f = P[x.f || 0], f2 = P[((x.f || 0) + 1) % P.length], ang = Math.atan2(f2[1] - f[1], f2[0] - f[0]);
      const cross = new THREE.Group(); cross.position.copy(V(cx, cy, 0)); cross.position.y = zc; cross.rotation.y = ang;
      const bar = (w, h, y, rz) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, t), gold); m.position.y = y; if (rz) m.rotation.z = rz; cross.add(m); };
      bar(t, hc, hc / 2); bar(cw, t, hc * .66); bar(cw * .55, t, hc * .86); bar(cw * .5, t, hc * .26, -.38);
      root.add(cross);
    } else if (x.t === 'relief'){   // brick relief cross on wall e: s — centre along the edge (m), z0..z1 — bottom/top, zb — main bar height, w — bar length
      const p = dEdgePt(P, x.e, x.s), nn = dOutward(P, x.e), a = P[x.e], c = P[(x.e + 1) % P.length], ang = Math.atan2(c[1] - a[1], c[0] - a[0]), o = x.off || .05, bw = x.bw || .2;
      const mat = dMat('redbrick', x.c || 0x8f4630), g = new THREE.Group(); g.position.copy(V(p[0] + nn[0] * o, p[1] + nn[1] * o, 0)); g.position.y = g0; g.rotation.y = ang;
      const box = (w, h, y, xo) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, o * 2), mat); m.position.set(xo || 0, y, 0); m.userData = {kind:'b', b}; g.add(m); };
      box(bw, x.z1 - x.z0, (x.z0 + x.z1) / 2); box(x.w || 1.0, bw, x.zb);
      for (let i = 0; i < 3; i++) box(bw * (2.6 - i * .7), .14, x.z0 + .07 + i * .14);   // stepped foot (Golgotha)
      root.add(g);
    } else if (x.t === 'truss'){   // 08.12.2026: steel lattice truss, world points a→b; bottom chord at z, top chord at z + h (above g0); web zig-zag with posts every p
      const a = x.a, c = x.b, L = dLen(a, c), k = Math.max(2, Math.round(L / (x.p || x.h || .8))), at = (t, z) => V(a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t, g0 + z), S = [];
      S.push([at(0, x.z), at(1, x.z)], [at(0, x.z + x.h), at(1, x.z + x.h)]);
      for (let i = 0; i <= k; i++){ S.push([at(i / k, x.z), at(i / k, x.z + x.h)]); if (i < k) S.push(i % 2 ? [at(i / k, x.z + x.h), at((i + 1) / k, x.z)] : [at(i / k, x.z), at((i + 1) / k, x.z + x.h)]); }
      root.add(dBars(S, x.w || .07, x.c || 0x7d4a32, b));
    } else if (x.t === 'col'){     // 08.12.2026: free-standing column at a world point (concrete or steel), z..z+h above g0
      const m = new THREE.Mesh(new THREE.BoxGeometry(x.w || .3, x.h, x.w || .3), x.mat ? dMat(x.mat, x.c) : new THREE.MeshLambertMaterial({color:x.c || 0x7d4a32}));
      m.position.copy(V(x.p[0], x.p[1], g0 + (x.z || 0) + x.h / 2)); if (x.rot) m.rotation.y = x.rot; m.userData = {kind:'b', b}; root.add(m);
    } else if (x.t === 'sheet'){   // 08.12.2026: flat sheet over four world corners [x, y, z above g0] — light roof, deck, landing
      const q = x.q.map(p => V(p[0], p[1], g0 + p[2])), A = dAcc(), L0 = dLen(x.q[0], x.q[1]), L1 = dLen(x.q[1], x.q[2]);
      dTri(A, [q[0], 0, 0], [q[1], L0, 0], [q[2], L0, L1]); dTri(A, [q[0], 0, 0], [q[2], L0, L1], [q[3], 0, L1]);
      const m = dMesh(A, dMat(x.mat || 'roofmetal', x.c)); m.userData = {kind:'b', b}; root.add(m);
    } else if (x.t === 'stair'){   // 08.12.2026: straight steel flight, foot a (z0) → top b (z1), width w: two stringers, treads, railing on the side(s) in x.rail (-1 left, 1 right)
      const a = x.a, c = x.b, L = dLen(a, c), w = x.w || .9, u = [(c[0] - a[0]) / L, (c[1] - a[1]) / L], nn = [-u[1], u[0]], col = x.c || 0x6f777c;
      const pt = (t, o, z) => V(a[0] + (c[0] - a[0]) * t + nn[0] * o, a[1] + (c[1] - a[1]) * t + nn[1] * o, g0 + z), zz = t => x.z0 + (x.z1 - x.z0) * t, k = Math.max(2, Math.round((x.z1 - x.z0) / .19)), S = [], R = [];
      for (const o of [-w / 2, w / 2]) S.push([pt(0, o, zz(0)), pt(1, o, zz(1))]);
      const T = dAcc(); for (let i = 1; i <= k; i++){ const t0 = (i - .5) / k, t1 = Math.min(1, (i + .5) / k), z = zz(i / k);
        const p = [pt(t0, -w / 2, z), pt(t1, -w / 2, z), pt(t1, w / 2, z), pt(t0, w / 2, z)]; dTri(T, [p[0], 0, 0], [p[1], 1, 0], [p[2], 1, 1]); dTri(T, [p[0], 0, 0], [p[2], 1, 1], [p[3], 0, 1]); }
      for (const sd of (x.rail || [])){ const o = sd * w / 2, n = Math.max(1, Math.round(L / 1.2));
        R.push([pt(0, o, zz(0) + .9), pt(1, o, zz(1) + .9)], [pt(0, o, zz(0) + .45), pt(1, o, zz(1) + .45)]); for (let i = 0; i <= n; i++) R.push([pt(i / n, o, zz(i / n)), pt(i / n, o, zz(i / n) + .9)]); }
      root.add(dBars(S, .08, col, b)); if (R.length) root.add(dBars(R, .04, col, b));
      const tm = dMesh(T, new THREE.MeshLambertMaterial({color:x.tc || 0x5d6468, side:THREE.DoubleSide})); tm.userData = {kind:'b', b}; root.add(tm);
    } else if (x.t === 'rail'){    // 08.12.2026: railing along a world polyline at z (above g0): posts, handrail at h, mid rail; legs: posts down to the ground
      const S = [], h = x.h || 1.0;
      for (let i = 0; i + 1 < x.pts.length; i++){ const a = x.pts[i], c = x.pts[i + 1], L = dLen(a, c), n = Math.max(1, Math.round(L / 1.5)), p = t => [a[0] + (c[0] - a[0]) * t, a[1] + (c[1] - a[1]) * t];
        S.push([V(...a, g0 + x.z + h), V(...c, g0 + x.z + h)], [V(...a, g0 + x.z + h / 2), V(...c, g0 + x.z + h / 2)]);
        for (let j = 0; j <= n; j++){ const q = p(j / n); S.push([V(q[0], q[1], g0 + (x.legs ? 0 : x.z)), V(q[0], q[1], g0 + x.z + h)]); } }
      root.add(dBars(S, x.w || .045, x.c || 0x6f777c, b));
    } else if (x.t === 'lamp'){
      const p = dEdgePt(P, x.e, x.s), nn = dOutward(P, x.e), m = new THREE.Mesh(new THREE.BoxGeometry(.35, .22, .3), new THREE.MeshLambertMaterial({color:0x3d4448, emissive:0x1a1a10}));
      m.position.copy(V(p[0] + nn[0] * .2, p[1] + nn[1] * .2, g0 + x.z)); root.add(m);
    }
  }
}
function detBands(b, root, g0, tops){
  const P = b.poly, n = P.length, D = b.det; if (!D.bands && !D.corners) return;
  const O = dInset(P, -.025);
  for (const s of (D.bands || [])){ const A = dAcc(); let u = 0;
    for (let i = 0; i < n; i++){ const a = O[i], c = O[(i + 1) % n], tt = Math.min(tops[i], tops[(i + 1) % n]), t0 = s.fromTop ? tt + s.z0 : s.z0, t1 = s.fromTop ? tt + s.z1 : s.z1; dWallQuad(A, a, c, t0, t1, t1, t1, u, g0); u += dLen(a, c); }
    const m = dMesh(A, new THREE.MeshLambertMaterial({color:s.c, side:THREE.DoubleSide, polygonOffset:true, polygonOffsetFactor:-1})); m.userData = {kind:'b', b}; root.add(m); }
  if (D.corners){ const w = D.corners.w || 1, A = dAcc();
    for (let i = 0; i < n; i++){ const a = O[i], c = O[(i + 1) % n], L = dLen(a, c); if (L < 2.5 * w) continue; const t = Math.min(tops[i], tops[(i + 1) % n]) - (D.corners.top || 0), z0 = D.corners.z0 != null ? D.corners.z0 : .5;
      dWallQuad(A, a, dLerp(a, c, w / L), z0, t, t, t, 0, g0); dWallQuad(A, dLerp(a, c, 1 - w / L), c, z0, t, t, t, 0, g0); }
    const m = dMesh(A, new THREE.MeshLambertMaterial({color:D.corners.c, side:THREE.DoubleSide, polygonOffset:true, polygonOffsetFactor:-1})); m.userData = {kind:'b', b}; root.add(m); }
}
// bands and colour stripes on buildings drawn by the older builders (the warehouse and its boiler house: gable/mono roofs)
function detOverlay(b){
  const root = bMeshes[b.k]; if (!root || !b.det) return;
  const P = b.poly, g0 = gy(b.base - (b.stack || 0)) + (b.stack || 0);
  let tops = P.map(()=>b.h);
  if (b.roof && b.roof.type === 'gable' && P.length === 4) tops = [b.roof.a, b.roof.a, b.roof.b, b.roof.b];
  else if (b.roof && b.roof.lowSide) tops = P.map((p, i)=>b.roof.lowSide.includes(i) ? b.roof.low : b.roof.high);
  detBands(b, root, g0, tops); detOpenings(b, root, g0); detExtras(b, root, g0);
}

// ---------- canopy project over lit. З (ТЕР14-НК): translucent roof of the 5 m variant, the 7 m variant dashed ----------
const gProjN = G('projn');
function buildProjCanopy(){
  gProjN.clear(); const C = S.projcanopy; if (!C) return;
  const P = C.v['5'], b0 = gy(C.base), zt = b0 + C.top, ze = b0 + C.edge['5'];
  const q = [V(P[0][0], P[0][1], 0), V(P[1][0], P[1][1], 0), V(P[2][0], P[2][1], 0), V(P[3][0], P[3][1], 0)]; q[0].y = q[1].y = zt; q[2].y = q[3].y = ze;
  const pos = []; for (const k of [0, 1, 2, 0, 2, 3]) pos.push(q[k].x, q[k].y, q[k].z);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
  const m = new THREE.Mesh(g, new THREE.MeshLambertMaterial({color:0xd9a520, transparent:true, opacity:.45, side:THREE.DoubleSide, depthWrite:false}));
  m.userData = {kind:'pcan'}; gProjN.add(m); pickables.push(m);
  const ol = q.concat([q[0]]); gProjN.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(ol), new THREE.LineBasicMaterial({color:0xa87a0a})));
  for (let s = 0; s <= 9; s++){ const t = s / 9, a = q[0].clone().lerp(q[1], t), c = q[3].clone().lerp(q[2], t); gProjN.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, c]), new THREE.LineBasicMaterial({color:0xb8860b, transparent:true, opacity:.7}))); }   // beams Б-1 on axes 1–10
  const P7 = C.v['7'], e7 = b0 + C.edge['7'], r7 = [V(P7[0][0], P7[0][1], 0), V(P7[1][0], P7[1][1], 0), V(P7[2][0], P7[2][1], 0), V(P7[3][0], P7[3][1], 0)]; r7[0].y = r7[1].y = zt; r7[2].y = r7[3].y = e7;
  const dl = new THREE.Line(new THREE.BufferGeometry().setFromPoints([r7[1], r7[2], r7[3], r7[0]]), new THREE.LineDashedMaterial({color:0xa87a0a, dashSize:.8, gapSize:.5})); dl.computeLineDistances(); gProjN.add(dl);
}
