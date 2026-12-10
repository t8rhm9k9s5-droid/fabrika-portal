/* ---------- hero objects: detailed procedural models of single buildings, built by photo (09.12.2026, method img2threejs:
   blockout → structure → form → material; every part sized from the photos, see review/corr_0912.py).
   b.det.hero = {t:'chapel', front:<edge index of the entrance facade>} — buildDet hands the building over to heroDet(b). ---------- */
const HMAT = {};
function hPhong(key, color, o){ return HMAT[key] || (HMAT[key] = new THREE.MeshPhongMaterial(Object.assign({color, shininess:30, side:THREE.DoubleSide}, o || {}))); }
function hLam(key, color){ return HMAT[key] || (HMAT[key] = new THREE.MeshLambertMaterial({color, side:THREE.DoubleSide})); }
// box with uv in metres on every face (brick courses stay brick-sized on any box)
function hBoxGeo(w, h, d){
  const g = new THREE.BoxGeometry(w, h, d), uv = g.attributes.uv, dims = [[d, h], [d, h], [w, d], [w, d], [w, h], [w, h]];
  for (let f = 0; f < 6; f++) for (let k = 0; k < 4; k++){ const i = f * 4 + k; uv.setXY(i, uv.getX(i) * dims[f][0], uv.getY(i) * dims[f][1]); }
  return g;
}
function hBox(par, mat, w, h, d, x, y, z, ry){ const m = new THREE.Mesh(hBoxGeo(w, h, d), mat); m.position.set(x, y, z); if (ry) m.rotation.y = ry; par.add(m); return m; }
// flat shape (in the z–y plane of the local frame) extruded along x by depth d, front face at x0 (extrusion towards +x)
function hShapeX(par, shape, d, x0, mat, bevel){
  const g = new THREE.ExtrudeGeometry(shape, {depth:d, bevelEnabled:!!bevel, bevelThickness:bevel || 0, bevelSize:bevel || 0, bevelSegments:1, curveSegments:24});
  const m = new THREE.Mesh(g, mat); m.rotation.y = -Math.PI / 2; m.position.x = x0 + d; par.add(m); return m;   // shape x → local z, extrusion z → local x
}
// arched opening outline: width w, straight jambs up to hs, semicircle on top
function hArchShape(w, hs, cx, y0){ const s = new THREE.Shape(), r = w / 2; s.moveTo(cx - r, y0); s.lineTo(cx + r, y0); s.lineTo(cx + r, y0 + hs); s.absarc(cx, y0 + hs, r, 0, Math.PI, false); s.lineTo(cx - r, y0); return s; }
function hRing(w, hs, cx, y0, t){ const s = hArchShape(w + 2 * t, hs, cx, y0), r = w / 2, h = new THREE.Path(); h.moveTo(cx - r, y0); h.absarc(cx, y0 + hs, r, Math.PI, 0, true); h.lineTo(cx + r, y0); h.lineTo(cx - r, y0); s.holes.push(h); return s; }

function heroDet(b){
  const H = b.det.hero; if (H && (H.t === 'admin' || H.t === 'annex') && typeof adminHero === 'function') return adminHero(b);   // 09.12.2026: админздание лит. А и пристройка со входом (ниже, adminModel/annexModel)
  if (!H || H.t !== 'chapel' || !b.poly || b.poly.length !== 4) return false;
  const P = b.poly, fe = H.front != null ? H.front : 3, re = (fe + 2) % 4, mid = e => dLerp(P[e], P[(e + 1) % 4], .5);
  const mf = mid(fe), mr = mid(re), L = dLen(mf, mr), W = (dLen(P[fe], P[(fe + 1) % 4]) + dLen(P[re], P[(re + 1) % 4])) / 2;
  const root = new THREE.Group(), c = [(mf[0] + mr[0]) / 2, (mf[1] + mr[1]) / 2];
  root.position.copy(V(c[0], c[1], gy(b.base))); root.rotation.y = Math.atan2(mr[1] - mf[1], mr[0] - mf[0]);
  chapelModel(root, H.l || L, H.w || W, H);   // H.l/H.w: размеры стен по фото, если контур топосъёмки шире (отмостка, крыльцо)
  root.traverse(o => { o.userData = {kind:'b', b}; if (o.isMesh) pickables.push(o); });
  gB.add(root); bMeshes[b.k] = root; return true;
}

// Часовня лит. Н — по фото Сотрудник5 О. В. 26–27.10.2026 (5 снимков: фасад со входом, тыл с рельефным крестом, бока), кадру камеры 012.
// Local frame: x from the entrance facade (−L/2) to the rear (+L/2), z across, y up from the building base (b.base).
function chapelModel(G, L, W, H){
  const F = H.floor != null ? H.floor : .45;            // floor of the chapel (top of the podium) above b.base
  const T = .38, CORN = F + 2.75, CROWN = CORN + (H.rise || 1.25);      // wall thickness, cornice line, top of the gable arches
  const brick = dMat('redbrick', 0xb4543b), brickD = dMat('redbrick', 0x9a4632), brickL = dMat('redbrick', 0xc4664a);
  const red = hPhong('chRoof', 0xa3242a, {shininess:60, specular:0x553333}), gold = hPhong('chGold', 0xd6a63c, {shininess:90, specular:0xffe7a0, emissive:0x2a1c04});
  const black = hPhong('chIron', 0x1b1c1e, {shininess:40}), wood = hLam('chWood', 0x8a5a30), glass = hPhong('chGlass', 0x1f2c3a, {shininess:100, specular:0x99aacc});
  const pave = dMat('redbrick', 0x8a4a3b), soil = hLam('chSoil', 0x4a3a2c), white = hLam('chWhite', 0xece9e2);
  const x0 = -L / 2, x1 = L / 2, hw = W / 2;
  // --- podium, plinth, walls
  hBox(G, brickD, L + .08, F + .3, W + .08, 0, (F - .3) / 2, 0);                     // plinth under the walls
  hBox(G, brick, L, CORN - F, W, 0, (F + CORN) / 2, 0);                               // wall body (solid)
  // corner pilasters (lesenes) on all four corners, both faces
  for (const sx of [-1, 1]) for (const sz of [-1, 1]){
    hBox(G, brickL, .06, CORN - F, .34, sx * (L / 2 + .03), (F + CORN) / 2, sz * (hw - .17));
    hBox(G, brickL, .34, CORN - F, .06, sx * (L / 2 - .17), (F + CORN) / 2, sz * (hw + .03)); }
  // cornice: corbelled brick band along the side walls, three courses
  for (const sz of [-1, 1]) for (let i = 0; i < 3; i++) hBox(G, brickL, L + .1 + i * .06, .075, .06 + i * .04, 0, CORN - .2 + i * .075, sz * (hw + .02 + i * .02));
  // --- gables: segmental arch from the cornice to the crown on both ends
  const rise = CROWN - CORN, Rg = (hw * hw + rise * rise) / (2 * rise), yc = CROWN - Rg, a0 = Math.asin(Math.min(1, hw / Rg));
  const gab = new THREE.Shape(); gab.moveTo(-hw, CORN - .01); gab.lineTo(hw, CORN - .01); gab.absarc(0, yc, Rg, Math.PI / 2 - a0, Math.PI / 2 + a0, false); gab.lineTo(-hw, CORN - .01);
  hShapeX(G, gab, T, x0, brick); hShapeX(G, gab, T, x1 - T, brick);
  // brick archivolt along the gable edge (raised band) — front and rear
  const band = (x, sgn) => { const s = new THREE.Shape(), r1 = Rg + .02, r0 = Rg - .16, b0 = Math.asin(Math.min(1, (hw + .02) / r1)), b1 = Math.asin(Math.min(1, (hw - .16) / r0));
    s.absarc(0, yc, r1, Math.PI / 2 - b0, Math.PI / 2 + b0, false); s.absarc(0, yc, r0, Math.PI / 2 + b1, Math.PI / 2 - b1, true);
    hShapeX(G, s, .06, sgn < 0 ? x - .06 : x, brickL); };
  band(x0, -1); band(x1, 1);
  // --- barrel roof: red painted metal, 6 cm thick, 15 cm eaves and gable overhang
  { const ov = .14, r1 = Rg + .08, r0 = Rg + .02, b0 = Math.asin(Math.min(1, (hw + ov) / r1)), b1 = Math.asin(Math.min(1, (hw + ov) / r0)), s = new THREE.Shape();
    s.absarc(0, yc, r1, Math.PI / 2 - b0, Math.PI / 2 + b0, false); s.absarc(0, yc, r0, Math.PI / 2 + b1, Math.PI / 2 - b1, true);
    hShapeX(G, s, L + .3, x0 - .15, red);
    // red flashing over the gable heads (the red rim seen on both arches)
    for (const x of [x0 - .16, x1 + .1]){ const f = new THREE.Shape(), rr = Rg + .1, rq = Rg - .02, c0 = Math.asin(Math.min(1, (hw + .16) / rr)), c1 = Math.asin(Math.min(1, (hw + .1) / rq));
      f.absarc(0, yc, rr, Math.PI / 2 - c0, Math.PI / 2 + c0, false); f.absarc(0, yc, rq, Math.PI / 2 + c1, Math.PI / 2 - c1, true); hShapeX(G, f, .06, x, red); } }
  // --- drum, onion dome, cross (on the ridge, a little towards the entrance as on the photos)
  const dx = H.domeX != null ? H.domeX : -.15, rd = .3, hd = .62, zr = CROWN + .06;
  hBox(G, red, .9, .22, .9, dx, zr + .02, 0);                                          // saddle on the barrel
  const drum = new THREE.Mesh(new THREE.CylinderGeometry(rd, rd, hd, 28), red); drum.position.set(dx, zr + .13 + hd / 2, 0); G.add(drum);
  for (const [y, r, h] of [[zr + .13, rd + .05, .06], [zr + .13 + hd - .02, rd + .06, .07], [zr + .13 + hd * .55, rd + .015, .04]]){
    const ring = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 28), gold); ring.position.set(dx, y, 0); G.add(ring); }
  const rb = .44, hb = .82, yb = zr + .13 + hd;
  const prof = [[rd * .9, 0], [rb * .82, hb * .1], [rb, hb * .3], [rb * .97, hb * .44], [rb * .8, hb * .6], [rb * .5, hb * .76], [rb * .22, hb * .9], [.05, hb]].map(p => new THREE.Vector2(p[0], p[1]));
  const bulb = new THREE.Mesh(new THREE.LatheGeometry(new THREE.SplineCurve(prof).getPoints(28), 36), gold); bulb.position.set(dx, yb, 0); G.add(bulb);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(.06, 14, 10), gold); ball.position.set(dx, yb + hb + .04, 0); G.add(ball);
  { const cr = new THREE.Group(), t = .045, hc = 1.0, cw = .5; cr.position.set(dx, yb + hb + .08, 0); cr.rotation.y = Math.PI / 2;   // cross faces the entrance
    const bar = (w, h, y, rz) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, t), gold); m.position.y = y; if (rz) m.rotation.z = rz; cr.add(m); };
    bar(t, hc, hc / 2); bar(cw, t, hc * .64); bar(cw * .5, t, hc * .85); bar(cw * .52, t, hc * .26, -.4); G.add(cr); }
  // --- entrance facade (x0): portal with an arched brick surround, door with a fanlight, open black shutters, icon, plaque
  const xf = x0 - .001, dw = .92, dh = 2.0, pr = dw / 2;
  hShapeX(G, hRing(dw, dh, 0, F, .16), .07, xf - .07, brickL);                       // archivolt around the doorway
  hShapeX(G, hArchShape(dw, dh, 0, F), .02, xf - .02, hLam('chReveal', 0x2b2422));    // reveal (dark) behind the door
  hBox(G, wood, .05, dh - .02, dw - .06, xf - .03, F + dh / 2, 0);                    // door leaf
  for (const zz of [-.2, .2]) for (const [yy, hh] of [[F + .55, .7], [F + 1.4, .75]]) hBox(G, hLam('chWoodD', 0x6e4524), .02, hh, .3, xf - .065, yy, zz);   // panels
  hBox(G, hPhong('chHandle', 0x222222), .05, .16, .03, xf - .08, F + 1.05, .32);
  { const fl = new THREE.Shape(); fl.moveTo(-pr + .04, F + dh); fl.absarc(0, F + dh, pr - .04, Math.PI, 0, true); fl.lineTo(-pr + .04, F + dh); hShapeX(G, fl, .03, xf - .04, glass);
    for (const a of [.55, 1.05, 1.57, 2.09, 2.6]){ const m = hBox(G, white, .045, pr - .04, .025, xf - .045, 0, 0); m.position.set(xf - .045, F + dh + Math.sin(a) * (pr - .04) / 2, Math.cos(a) * (pr - .04) / 2); m.rotation.x = Math.PI / 2 - a; }
    hBox(G, white, .045, .04, dw - .06, xf - .045, F + dh, 0); }
  // shutters: black steel leaves opened flat against the facade, arched heads
  for (const sz of [-1, 1]){ const w = .38, cz = sz * (pr + .16 + w / 2), s = new THREE.Shape();
    s.moveTo(cz - w / 2, F + .02); s.lineTo(cz + w / 2, F + .02);
    if (sz < 0){ s.lineTo(cz + w / 2, F + dh + .38); s.quadraticCurveTo(cz - w / 2 + .05, F + dh + .4, cz - w / 2, F + dh); } else { s.lineTo(cz + w / 2, F + dh); s.quadraticCurveTo(cz + w / 2 - .05, F + dh + .4, cz - w / 2, F + dh + .38); }
    s.lineTo(cz - w / 2, F + .02); hShapeX(G, s, .04, xf - .04, black); }
  // icon in an arched niche in the gable
  { const iw = .42, ih = .38, iy = CORN + .12; hShapeX(G, hRing(iw, ih, 0, iy, .05), .05, xf - .05, black); hShapeX(G, hArchShape(iw, ih, 0, iy), .01, xf - .012, hLam('chIcon', 0xc8a25a));
    hBox(G, hLam('chIconF', 0x5a3a2a), .015, .32, .16, xf - .02, iy + .24, 0); hBox(G, hLam('chIconH', 0xe0c487), .016, .1, .1, xf - .025, iy + .44, 0); }
  hBox(G, black, .025, .5, .18, xf - .015, F + 1.35, -(pr + .16 + .38 + .105));        // memorial plaque left of the door
  // wrought-iron arch over the entrance: follows the gable a little in front of it, scrolls, a small cross at the top left
  { const pts = [], R2 = Rg + .28, ga = Math.asin(Math.min(1, (hw + .2) / R2)); for (let i = 0; i <= 40; i++){ const a = Math.PI / 2 + ga - 2 * ga * i / 40; pts.push(new THREE.Vector3(x0 - .32, yc + R2 * Math.sin(a), R2 * Math.cos(a))); }
    pts.unshift(new THREE.Vector3(x0 - .32, CORN - .55, pts[0].z)); pts.push(new THREE.Vector3(x0 - .32, CORN - .55, pts[pts.length - 1].z));
    G.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 80, .018, 6, false), black));
    for (let i = 0; i < 9; i++){ const p = pts[2 + Math.round(i * (pts.length - 5) / 8)], tor = new THREE.Mesh(new THREE.TorusGeometry(.07, .01, 5, 14, Math.PI * 1.6), black);
      tor.position.set(p.x, p.y - .1, p.z * .93); tor.rotation.y = Math.PI / 2; tor.rotation.x = i * .7; G.add(tor); }
    for (const p of [pts[1], pts[pts.length - 2]]) hBox(G, black, .03, .03, .35, x0 - .17, p.y + .02, p.z * .98);   // brackets to the wall
    const top = pts[14], cr = new THREE.Group(); cr.position.set(top.x, top.y + .02, top.z); cr.rotation.y = Math.PI / 2;
    const bar = (w, h, y) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, .02), black); m.position.y = y; cr.add(m); }; bar(.025, .45, .22); bar(.2, .025, .3); bar(.1, .025, .38); G.add(cr); }
  // --- side walls: one tall arched window in a recessed brick frame, iron grille
  for (const sz of [-1, 1]){ const zf = sz * (hw + .001), w = .48, hs = 1.0, y0 = F + 1.0, g = new THREE.Group(); g.position.set(0, 0, zf); g.rotation.y = sz < 0 ? Math.PI : 0;
    // inside g: shape plane x→g.x (= along L), y up, extrude towards the wall face
    const ring = new THREE.Mesh(new THREE.ExtrudeGeometry(hRing(w, hs, 0, y0, .12), {depth:.05, bevelEnabled:false, curveSegments:20}), brickL); g.add(ring);
    const gl = new THREE.Mesh(new THREE.ExtrudeGeometry(hArchShape(w, hs, 0, y0), {depth:.012, bevelEnabled:false, curveSegments:20}), glass); gl.position.z = -.005; g.add(gl);
    for (const q of [-.12, 0, .12]){ const m = new THREE.Mesh(new THREE.BoxGeometry(.018, hs + w / 2 - .05, .02), black); m.position.set(q, y0 + (hs + w / 2) / 2, .02); g.add(m); }
    for (const yy of [y0 + .3, y0 + .65, y0 + hs]){ const m = new THREE.Mesh(new THREE.BoxGeometry(w - .04, .018, .02), black); m.position.set(0, yy, .02); g.add(m); }
    const sill = new THREE.Mesh(hBoxGeo(w + .3, .06, .12), brickL); sill.position.set(0, y0 - .04, .05); g.add(sill);
    G.add(g); }
  // --- rear facade: relief brick Orthodox cross on Golgotha steps
  { const relief = dMat('redbrick', 0xd27a58), xr = x1 + .045, cz = 0, rb2 = (w, h, y, z) => hBox(G, relief, .1, h, w, xr, y, z);
    rb2(.22, 2.65, F + .2 + 1.325, cz); rb2(1.3, .22, F + 2.05, cz); rb2(.6, .18, F + 2.5, cz);
    const sl = hBox(G, relief, .1, .18, .75, xr, F + .95, cz); sl.rotation.x = -.42;
    for (let i = 0; i < 4; i++) rb2(.2 + .22 * (4 - i), .14, F + .07 + i * .14, cz + .11 * (4 - i)); }   // Голгофа: ступени уходят вправо, как на фото
  // --- podium with the landing, steps down to the road, raised brick planters around, plants, urns, the red sign
  const LX = 1.05, SW = 2.5, ST = 3, sr = (F + .15) / (ST + 1), sd = .36;               // landing depth, step width, steps
  hBox(G, pave, LX, .06, SW + .5, x0 - LX / 2, F - .03, 0);                            // landing paving
  hBox(G, brickD, LX, F + .15, SW + .5, x0 - LX / 2, (F - .15) / 2 - .03, 0);
  for (let i = 0; i < ST; i++){ const top = F - (i + 1) * sr, xs = x0 - LX - (i + .5) * sd; hBox(G, pave, sd + .02, top + .15, SW, xs, (top - .15) / 2, 0); }
  // planter walls: a U around the chapel, open at the steps
  const PX0 = x0 - LX - ST * sd + .1, PX1 = x1 + 1.3, PZ = hw + 1.25, ph = F + .2, pt = .26;
  const wall = (x, z, lx, lz) => hBox(G, brick, lx, ph + .15, lz, x, (ph - .15) / 2, z);
  const cap = (x, z, lx, lz) => hBox(G, pave, lx + .04, .05, lz + .04, x, ph + .025, z);
  for (const sz of [-1, 1]){ const zf = sz * (SW / 2 + .25), zw = sz * PZ, lz = Math.abs(zw - zf);
    wall(PX0, (zf + zw) / 2, pt, lz); cap(PX0, (zf + zw) / 2, pt, lz);                 // front walls beside the steps
    wall((PX0 + PX1) / 2, zw, PX1 - PX0, pt); cap((PX0 + PX1) / 2, zw, PX1 - PX0, pt); // side walls
    hBox(G, soil, PX1 - PX0 - .3, .04, PZ - hw - .2, (PX0 + PX1) / 2, ph - .08, sz * (hw + (PZ - hw) / 2)); }
  wall(PX1, 0, pt, 2 * PZ); cap(PX1, 0, pt, 2 * PZ); hBox(G, soil, PX1 - x1 - .3, .04, 2 * PZ - .3, (x1 + PX1) / 2, ph - .08, 0);
  // plants: thujas (narrow cones) and low junipers, placed as on the photos
  const thuja = hLam('chThuja', 0x557a2e), jun = hLam('chJun', 0x2f5a3e), junL = hLam('chJunL', 0x3f6e48);
  const cone = (x, z, h, r) => { const m = new THREE.Mesh(new THREE.ConeGeometry(r, h, 10, 3), thuja); m.position.set(x, ph + h / 2 - .1, z); G.add(m);
    const m2 = new THREE.Mesh(new THREE.ConeGeometry(r * .75, h * .7, 9, 2), junL); m2.position.set(x + .05, ph + h * .62, z - .04); G.add(m2); };
  cone(x1 + .55, -hw - .55, 3.0, .42); cone(x1 + .6, hw + .55, 2.6, .38); cone(x0 + .4, -hw - .6, 2.3, .36); cone(.2, hw + .7, 2.8, .4);
  const bush = (x, z, sx, sy, sz, m) => { const s = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 8), m); s.scale.set(sx, sy, sz); s.position.set(x, ph + sy * .5, z); G.add(s); };
  for (const [x, z, s] of [[x0 - .9, -hw - .7, .55], [x0 - .5, hw + .8, .6], [x1 + .9, 0, .5], [x1 + .4, -.9, .45], [.9, -hw - .75, .5], [-.6, hw + .75, .5], [x1 + .2, hw + .8, .45]])
    bush(x, z, s, s * .45, s * .8, (x * 7 + z) % 2 > 0 ? jun : junL);
  // urns and pots at the landing and on the planter caps
  const urnP = [[.16, 0], [.22, .08], [.12, .2], [.2, .34], [.27, .42]].map(p => new THREE.Vector2(p[0], p[1]));
  for (const [x, z, col] of [[x0 - LX + .25, SW / 2 + .05, 0xcfc4ad], [x0 - LX + .25, -SW / 2 - .05, 0x75806d], [PX0, -SW / 2 - .55, 0x75806d], [PX0, SW / 2 + .6, 0xcfc4ad]]){
    const u = new THREE.Mesh(new THREE.LatheGeometry(urnP, 16), hLam('chUrn' + col, col)); u.position.set(x, (x === PX0 ? ph + .05 : F), z); G.add(u); }
  // red sign «Частная территория» on a black post, right of the steps
  { const zs = SW / 2 + .2, xs = PX0 - .35; hBox(G, black, .05, 1.9, .05, xs, .95 - .15, zs);
    const sgn = hBox(G, hLam('chSign', 0xd21f26), .03, .62, .38, xs - .03, 1.5, zs); sgn.rotation.y = 0; }
}


/* ================= Административное здание лит. А (b10) и пристройка со входом (b12) — по фото 21.10 и 26–27.10.2026 (09.12.2026) =================
   Фото: foto_fasad (длинный фасад к парковке), foto_torec (торец, трубы, пристройка), кадр 011, 1252_1…3 (вход, переход, торец пристройки).
   Данные (размеры, окна, трубы) — b.det.hero из review/corr_0912_b10.py; здесь только построение.
   Общая система: корень стоит в центре админздания, x — вдоль длинной стороны от СВ-торца (вход) к ЮЗ, z — поперёк (−z — фасад к парковке), y — вверх от b.base.
   Стена = запись {p0:[x,z], t:[tx,tz]}: s — вдоль стены, dep — вглубь здания (внутрь), y — высота; hwBox() кладёт брусок в этой системе. */
const HCOL = {};   // сборные геометрии по материалам: сотни мелких брусков окон и ламелей склеиваются в один меш на материал
function hcNew(){ return new Map(); }
function hcBox(col, mat, w, h, d, x, y, z, ry){
  const g = hBoxGeo(w, h, d); if (ry) g.rotateY(ry); g.translate(x, y, z); let a = col.get(mat); if (!a){ a = []; col.set(mat, a); } a.push(g);
}
function hcFlush(par, col){
  for (const [mat, list] of col){
    const P = [], N = [], U = [], I = []; let off = 0;
    for (const g of list){ const p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv, ix = g.index;
      for (let i = 0; i < p.count; i++){ P.push(p.getX(i), p.getY(i), p.getZ(i)); N.push(n.getX(i), n.getY(i), n.getZ(i)); U.push(u.getX(i), u.getY(i)); }
      for (let i = 0; i < ix.count; i++) I.push(ix.getX(i) + off); off += p.count; g.dispose(); }
    const G = new THREE.BufferGeometry(); G.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); G.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); G.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); G.setIndex(I);
    par.add(new THREE.Mesh(G, mat));
  }
  col.clear();
}
// wall frame: point at distance s along the wall, depth dep inwards
function hwPt(w, s, dep){ const n = [-w.t[1], w.t[0]]; return [w.p0[0] + w.t[0] * s + n[0] * dep, w.p0[1] + w.t[1] * s + n[1] * dep]; }
function hwRot(w){ return Math.atan2(-w.t[1], w.t[0]); }
// brick of the box: centre at (s, y, dep), size sw along the wall × h × dd deep
function hwBox(col, mat, w, s, y, dep, sw, h, dd){ const p = hwPt(w, s, dep); hcBox(col, mat, sw, h, dd, p[0], y, p[1], hwRot(w)); }
// a wall plate: outline pts [[s,y],…], holes [[s0,y0,s1,y1],…], thickness d inwards; front (outer) face gets the panel texture
function hPlate(par, w, pts, holes, d, matFront, matSide){
  const sh = new THREE.Shape(pts.map(p => new THREE.Vector2(p[0], p[1])));
  for (const h of holes){ const ph = new THREE.Path(); ph.moveTo(h[0], h[1]); ph.lineTo(h[2], h[1]); ph.lineTo(h[2], h[3]); ph.lineTo(h[0], h[3]); ph.lineTo(h[0], h[1]); sh.holes.push(ph); }
  const g = new THREE.ExtrudeGeometry(sh, {depth:d, bevelEnabled:false, curveSegments:1});
  const m = new THREE.Mesh(g, [matFront, matSide]); m.position.set(w.p0[0], 0, w.p0[1]); m.rotation.y = hwRot(w); par.add(m); return m;
}
// ---- materials/textures
function hAdTex(key, wm, hm, px, paint){
  if (HMAT[key]) return HMAT[key];
  const c = dCanvas(px[0], px[1]); paint(c.getContext('2d'), px[0], px[1]);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(1 / wm, 1 / hm);
  try { t.anisotropy = renderer.capabilities.getMaxAnisotropy(); } catch (e) {}
  return (HMAT[key] = t);
}
// light-grey fibre-cement facade panels 1.2 × 1.5 m (the tile = 2 × 2 panels = 2.4 × 3.0 m), thin dark joints, slight tone differences per panel
function hFcMat(key, base, o){
  if (HMAT[key]) return HMAT[key];
  const tex = hAdTex(key + 'T', 2.4, 3.0, [256, 256], (g, W, H) => {
    g.fillStyle = base || '#d3d4d1'; g.fillRect(0, 0, W, H);
    for (let r = 0; r < 2; r++) for (let c = 0; c < 2; c++){ const v = Math.round((dRnd(r * 5 + c * 11 + 3) - .5) * 14); g.fillStyle = `rgba(${v > 0 ? 255 : 90},${v > 0 ? 255 : 90},${v > 0 ? 250 : 90},${Math.abs(v) / 90})`; g.fillRect(c * 128, r * 128, 128, 128); }
    for (let i = 0; i < 2600; i++){ const v = 175 + Math.round(dRnd(i) * 70); g.fillStyle = `rgba(${v},${v},${v - 3},.30)`; g.fillRect(dRnd(i * 3) * W, dRnd(i * 5) * H, 2 + (i % 3), 2); }
    g.fillStyle = '#6f7378'; for (const k of [0, 128]){ g.fillRect(k, 0, 2, H); g.fillRect(0, k, W, 2); } });
  return (HMAT[key] = new THREE.MeshLambertMaterial(Object.assign({map:tex, color:0xffffff, side:THREE.DoubleSide}, o || {})));
}
// metal tile roof (Monterrey type): rows every 0.35 m with shadow under each step, joints every 1.1 m
function hTileMat(key, base){
  if (HMAT[key]) return HMAT[key];
  const tex = hAdTex(key + 'T', 1.1, 0.35 * 2, [128, 128], (g, W, H) => {
    g.fillStyle = base || '#9ba0a5'; g.fillRect(0, 0, W, H);
    for (let r = 0; r < 2; r++){ const y = r * 64; const gr = g.createLinearGradient(0, y, 0, y + 64); gr.addColorStop(0, 'rgba(255,255,255,.28)'); gr.addColorStop(.55, 'rgba(255,255,255,0)'); gr.addColorStop(.8, 'rgba(0,0,0,.30)'); gr.addColorStop(1, 'rgba(0,0,0,.05)'); g.fillStyle = gr; g.fillRect(0, y, W, 64); }
    g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(0, 0, 2, H); });
  return (HMAT[key] = new THREE.MeshLambertMaterial({map:tex, color:0xffffff, side:THREE.DoubleSide}));
}
function hAdMats(){
  return {
    fc: hFcMat('adFc', '#dadad6'), white: hLam('adWhite', 0xe9e9e4), cap: hLam('adCap', 0xf3f3ef), black: hPhong('adBlack', 0x17181a, {shininess:25}),
    glass: hPhong('adGlass', 0x6f8697, {shininess:110, specular:0xaabbcc}), frame: hLam('adFrame', 0xefefea), alu: hLam('adAlu', 0xc9cbcc),
    brick: dMat('darkbrick', 0x57504c), plinth: dMat('darkbrick', 0x5d5753), core: hLam('adCore', 0xb9bbb8), roof: hLam('adRoof', 0x6a5a4b),
    tile: hTileMat('adTile', '#a9aeb2'), zinc: hPhong('adZinc', 0xb3b9be, {shininess:60, specular:0x666b70}), zincD: hPhong('adZincD', 0x8c9298, {shininess:50}),
    step: hLam('adStep', 0xb5a994), concrete: dMat('concrete', 0xa09c94), gutter: hLam('adGutter', 0xdcdcd8), dark: hLam('adDark', 0x34363a), steel: hPhong('adSteel', 0x8a9096, {shininess:40}),
  };
}
// window unit set into a reveal: white frame, two sashes with a mullion, fanlight transom, dark glass
function hWindow(col, M, w, s0, s1, y0, y1, dep, kind){
  const sc = (s0 + s1) / 2, gw = s1 - s0, gh = y1 - y0, fr = .07, yc = (y0 + y1) / 2;
  hwBox(col, M.glass, w, sc, yc, dep, gw - 2 * fr, gh - 2 * fr, .03);
  hwBox(col, M.frame, w, sc, y0 + fr / 2, dep, gw, fr, .09); hwBox(col, M.frame, w, sc, y1 - fr / 2, dep, gw, fr, .09);
  hwBox(col, M.frame, w, s0 + fr / 2, yc, dep, fr, gh, .09); hwBox(col, M.frame, w, s1 - fr / 2, yc, dep, fr, gh, .09);
  if (kind !== 'single'){ hwBox(col, M.frame, w, sc, yc, dep, .06, gh - 2 * fr, .09); }
  hwBox(col, M.frame, w, sc, y1 - gh * .24, dep, gw - 2 * fr, .05, .09);
}
// 10.12.2026 (ревью P4-18): правки «сдвиг», «поворот», «высота» из редактора — так же, как applyEditsData двигает контур (E.xf вокруг центра исходного контура)
function hEditXf(b){
  const k = b.parent || b.k, e = typeof E !== 'undefined' && E.get('b:' + k), o = typeof S0 !== 'undefined' && S0.b[k];
  const f = e && o && (e.dx || e.dy || e.rot) ? E.xf(e, E.centroid(o.poly)) : (p => p);
  return {f, rot: e && e.rot ? -e.rot * Math.PI / 180 : 0, sy: o && o.h && b.h && Math.abs(b.h - o.h) > 1e-6 ? b.h / o.h : 1};
}
function hAdminFrame(b, H, yBase){
  const X = hEditXf(b), c = X.f(H.c);
  const root = new THREE.Group(); root.position.copy(V(c[0], c[1], gy(yBase))); root.rotation.y = H.th + X.rot; root.scale.y = X.sy; return root;
}
function adminHero(b){
  const H = b.det.hero; if (!H || !H.c) return false;
  const root = hAdminFrame(b, H, b.base);
  if (H.t === 'admin') adminModel(root, H); else annexModel(root, H);
  root.traverse(o => { o.userData = {kind:'b', b}; if (o.isMesh) pickables.push(o); });
  gB.add(root); bMeshes[b.k] = root; return true;
}
// ---- b10: three floors, panel facades, recessed windows, dark brick entrance bay and corner piers, flat roof with white parapet, flues on the end wall
function adminModel(G, H){
  const M = hAdMats(), L = H.L, W = H.W, hx = L / 2, hz = W / 2, T = H.t_wall || .28, PL = H.plinth || .6, HR = H.h || 10.5, col = hcNew();
  const BAY = H.bay || {s:4.6, out:.12, ret:.5}, PIER = H.pier != null ? H.pier : .4;
  const w1 = {p0:[-hx, -hz], t:[1, 0]}, wSW = {p0:[hx, -hz], t:[0, 1]}, w3 = {p0:[hx, hz], t:[-1, 0]}, w0 = {p0:[-hx, hz], t:[0, -1]};
  // plinth (dark brick band round the whole building) and the core (what is seen at the bottom of the window reveals)
  hBox(G, M.plinth, L + .1, PL, W + .1, 0, PL / 2, 0);
  hBox(G, M.core, L - 2 * T, HR - 1.0 - PL, W - 2 * T, 0, PL + (HR - 1.0 - PL) / 2, 0);
  // roof: slab with a slight membrane tone, white coping on the parapet
  hBox(G, M.roof, L - 2 * T + .02, .14, W - 2 * T + .02, 0, HR - .6 - .07, 0);
  const cop = .36; for (const sz of [-1, 1]) hBox(G, M.cap, L + .1, .1, cop, 0, HR - .05, sz * (hz - cop / 2 + .06)); for (const sx of [-1, 1]) hBox(G, M.cap, cop, .1, W + .1, sx * (hx - cop / 2 + .06), HR - .05, 0);
  // windows on a long facade: n per row at pitch p from s0, glazing gw × gh, sills z[…], reveal rv (white returns)
  const rv = H.reveal || .2, opens = {1: [], 2: [], 3: [], 0: []};
  const addWin = (e, wl, s0, s1, y0, y1) => { opens[e].push([s0 - rv, y0 - rv, s1 + rv, y1 + rv]); hWindow(col, M, wl, s0, s1, y0, y1, T - .02); };
  const W1 = H.win1, W3 = H.win3;
  for (let r = 0; r < W1.z.length; r++) for (let i = 0; i < W1.n; i++){ const s = W1.s0 + W1.pitch * (i + .5); addWin(1, w1, s - W1.w / 2, s + W1.w / 2, W1.z[r], W1.z[r] + W1.h); }
  for (let r = 0; r < W3.z.length; r++) for (let i = 0; i < W3.n; i++){ if ((W3.skip || []).some(k => k[0] === r && k[1] === i)) continue; const s = W3.s0 + W3.pitch * (i + .5); addWin(3, w3, s - W3.w / 2, s + W3.w / 2, W3.z[r], W3.z[r] + W3.h); }
  for (const o of (H.winEnd || [])) addWin(0, w0, o.s0, o.s1, o.z0, o.z1);
  // plates
  const top = HR - .1, p1 = [[BAY.s, PL], [L - PIER, PL], [L - PIER, top], [BAY.s, top]];
  hPlate(G, w1, p1, opens[1].map(o => [o[0], o[1], o[2], o[3]]), T, M.fc, M.white);
  hPlate(G, w3, [[0, PL], [L, PL], [L, top], [0, top]], opens[3], T, M.fc, M.white);
  hPlate(G, w0, [[0, PL], [W - BAY.ret, PL], [W - BAY.ret, top], [0, top]], opens[0], T, M.fc, M.white);
  hPlate(G, wSW, [[0, PL], [W, PL], [W, top], [0, top]], [], T, M.fc, M.white);
  // brick: entrance bay + return round the end wall, thin pier at the far end of the facade
  hBox(G, M.brick, BAY.s, HR - .0, BAY.out + T + .1, -hx + BAY.s / 2, HR / 2, -hz + (T + .1 - BAY.out) / 2 - .05 + 0);
  hBox(G, M.brick, BAY.out + T + .1, HR, BAY.ret, -hx - BAY.out + (BAY.out + T + .1) / 2, HR / 2, -hz + BAY.ret / 2 - .0);
  hBox(G, M.brick, PIER, HR, T + .1 + .1, hx - PIER / 2, HR / 2, -hz + (T + .2) / 2 - .1);
  for (const [bx, bw] of [[-hx + BAY.s / 2, BAY.s], [hx - PIER / 2, PIER]]) hBox(G, M.cap, bw + .08, .1, T + .3, bx, HR - .05, -hz + (T + .3) / 2 - .15);
  // flues on the end wall: galvanised pipes on brackets rising above the parapet, rain caps
  for (const f of (H.flues || [])){
    const x = -hx - f.off, z = f.z, r = f.r, y0 = f.y0, y1 = f.y1;
    const pipe = new THREE.Mesh(new THREE.CylinderGeometry(r, r, y1 - y0, 14), M.zinc); pipe.position.set(x, (y0 + y1) / 2, z); G.add(pipe);
    for (let k = 0; k * 1.4 + y0 < y1; k++){ const j = new THREE.Mesh(new THREE.CylinderGeometry(r + .015, r + .015, .06, 14), M.zincD); j.position.set(x, y0 + .7 + k * 1.4, z); G.add(j); }
    const cap = new THREE.Mesh(new THREE.CylinderGeometry(r * 1.45, r * 1.45, .06, 14), M.black); cap.position.set(x, y1 + .04, z); G.add(cap);
    if (f.off > .12) for (const yy of [f.y0 + 1.6, f.y0 + 4.8, y1 - 2.0]) if (yy < y1 - 1) hBox(G, M.dark, f.off + .02, .05, .05, -hx - f.off / 2 + .01, yy, z);
  }
  hcFlush(G, col);
}
// ---- b12: annex at the end wall — one-slope metal tile roof falling to the facade (eave with the canopy over the entrance), panel walls, dark plinth, entrance portal with black lamellae, steps
function hCyl(par, a, b, r, mat){   // cylinder between two points of the local frame
  const A = new THREE.Vector3(a[0], a[1], a[2]), B = new THREE.Vector3(b[0], b[1], b[2]), d = B.clone().sub(A), len = d.length();
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, len, 8), mat); m.position.copy(A).add(B).multiplyScalar(.5);
  m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); par.add(m); return m;
}
function annexModel(G, H){
  const M = hAdMats(), col = hcNew(), Q = H.q, n = Q.length, T = .2, PL = H.plinth || .45, S = H.slope, zF = H.zF;
  const roofY = z => H.E + (z - zF) * S;          // roof plane: height above the annex floor at distance z across (zF = facade line)
  const walls = []; for (let i = 0; i < n; i++){ const a = Q[i], c = Q[(i + 1) % n], len = Math.hypot(c[0] - a[0], c[1] - a[1]); walls.push({p0:a, t:[(c[0] - a[0]) / len, (c[1] - a[1]) / len], len, i}); }
  const F = H.front, wf = walls[F.e], lw = F.w, ds = F.door;
  for (const w of walls){
    if (w.i === 3) continue;   // wall against the admin building (hidden)
    const holes = [];
    if (w.i === F.e) holes.push([lw / 2 - ds / 2, PL, lw / 2 + ds / 2, F.dh]);
    for (const o of (H.open || [])) if (o.e === w.i){ holes.push(o.t === 'steel' ? [o.s0, PL, o.s1, o.z1] : [o.s0 - .1, o.z0 - .1, o.s1 + .1, o.z1 + .1]);
      if (o.t === 'win') hWindow(col, M, w, o.s0, o.s1, o.z0, o.z1, T - .02, 'single');
      else { hwBox(col, hPhong('adSteelDoor', 0x9aa1a8, {shininess:30}), w, (o.s0 + o.s1) / 2, (PL + o.z1) / 2, T - .06, o.s1 - o.s0, o.z1 - PL, .05);
        const sc = (o.s0 + o.s1) / 2; if (o.louvre){ for (let k = 0; k < 9; k++) hwBox(col, M.dark, w, sc, o.z1 - .35 - k * .055 - .0, T - .1, (o.s1 - o.s0) * .6, .03, .03); hwBox(col, hLam('adLouFrame', 0x8d949a), w, sc, o.z1 - .6, T - .105, (o.s1 - o.s0) * .64, .56, .02); }
        hwBox(col, M.white, w, o.s0 - .04, (PL + o.z1) / 2, .06, .06, o.z1 - PL + .1, .1); hwBox(col, M.white, w, o.s1 + .04, (PL + o.z1) / 2, .06, .06, o.z1 - PL + .1, .1); hwBox(col, M.white, w, sc, o.z1 + .05, .06, o.s1 - o.s0 + .14, .06, .1); } }
    const za = hwPt(w, 0, 0)[1], zb = hwPt(w, w.len, 0)[1];
    hPlate(G, w, [[0, PL], [w.len, PL], [w.len, roofY(zb) - .04], [0, roofY(za) - .04]], holes, T, M.fc, M.white);
    hwBox(col, M.plinth, w, w.len / 2, PL / 2, .03, w.len, PL, .06);     // dark plinth
  }
  // roof: one slope falling to the facade; the same plane runs on over the entrance as the canopy
  const ov = .3, ex = Q.filter((q, i) => i !== 3).map(q => q.slice());
  const xE = Math.min(...Q.map(q => q[0])), zmax = Math.max(...Q.map(q => q[1])), C = F.canopy;
  const pf = (p) => [p[0], roofY(p[1]) + .02, p[1]];
  const outline = [[xE - ov, zmax + ov * .5], [xE - ov, Q[1][1] - ov * .3], [Q[1][0] - ov * .6, Q[1][1] - ov * .8], [Q[2][0], Q[2][1] - ov], [-H.L / 2, Q[2][1] - ov], [-H.L / 2, zmax + ov * .5]];
  const tileMesh = (poly, scale) => { const tri = THREE.ShapeUtils.triangulateShape(poly.map(p => new THREE.Vector2(p[0], p[1])), []), pos = [], uv = [], k = Math.hypot(1, S);
    for (const t of tri) for (const i of t){ const p = poly[i], y = roofY(p[1]) + .02 + (scale || 0); pos.push(p[0], y, p[1]); uv.push(p[0], p[1] * k); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.computeVertexNormals(); return new THREE.Mesh(g, M.tile); };
  G.add(tileMesh(outline));
  // canopy slab over the entrance (same plane, 1.7 m beyond the facade line), black soffit and fascia, white gutter, downpipe at the NE end
  { const xa = hwPt(wf, C.s0, 0)[0], xb = hwPt(wf, C.s1, 0)[0], zf = zF - C.d, zw = zF - .0;
    const x0 = Math.min(xa, xb), x1 = Math.max(xa, xb);
    G.add(tileMesh([[x0, zf], [x1, zf], [x1, zw], [x0, zw]]));
    const yF = roofY(zf), yS = F.hs;
    // soffit (flat, black) and fascia
    hBox(G, M.black, x1 - x0, .05, C.d, (x0 + x1) / 2, yS, zF - C.d / 2);
    hBox(G, M.black, x1 - x0, yF - yS, .1, (x0 + x1) / 2, (yF + yS) / 2, zf + .05);
    for (const xx of [x0 + .05, x1 - .05]) hBox(G, M.black, .1, yF - yS, C.d, xx, (yF + yS) / 2, zF - C.d / 2);
    hCyl(G, [x0, yF + .03, zf - .06], [x1, yF + .03, zf - .06], .05, M.gutter);
    hCyl(G, [x0 + .05, yF, zf - .06], [x0 + .05, .1, zf - .06], .04, M.gutter);
    for (let x = x0 + .6; x < x1; x += .9) hcBox(col, M.dark, .22, .1, .05, x, yF + .16 + S * .6, zf + .55);
  }
  // gutter along the NE eave, snow guards near the facade eave
  hCyl(G, [xE - ov, roofY(Q[1][1] - ov * .3) - .04, Q[1][1] - ov * .3], [xE - ov, roofY(zmax + ov * .5) - .04, zmax + ov * .5], .05, M.gutter);
  for (let z = Q[1][1] + 1; z < zmax; z += 1.0) hcBox(col, M.dark, .22, .1, .05, xE + .3, roofY(z) + .08, z, Math.PI / 2);
  // entrance: black lamella wall (pitch 0.14 m), glass double door in a grey aluminium frame, two black posts
  { const bk = hLam('adLamBack', 0x2c2d30), dl = (lw - ds) / 2;
    hwBox(col, bk, wf, dl / 2, (PL + F.hs) / 2, -.015, dl, F.hs - PL, .03); hwBox(col, bk, wf, lw - dl / 2, (PL + F.hs) / 2, -.015, dl, F.hs - PL, .03); hwBox(col, bk, wf, lw / 2, (F.dh + F.hs) / 2, -.015, ds, F.hs - F.dh, .03);
    for (let s = .1; s < lw - .05; s += .14){ const inDoor = Math.abs(s - lw / 2) < ds / 2 + .03; if (inDoor){ if (F.hs - F.dh > .1) hwBox(col, M.black, wf, s, (F.dh + F.hs) / 2, -.02, .07, F.hs - F.dh, .13); } else hwBox(col, M.black, wf, s, (PL + F.hs) / 2, -.02, .07, F.hs - PL, .13); }
    const dc = lw / 2;
    hwBox(col, M.glass, wf, dc, PL + F.dh / 2, .05, ds - .2, F.dh - PL - .1, .03);
    hwBox(col, M.alu, wf, dc - ds / 2 + .05, PL + F.dh / 2, .02, .1, F.dh - PL + .1, .12); hwBox(col, M.alu, wf, dc + ds / 2 - .05, PL + F.dh / 2, .02, .1, F.dh - PL + .1, .12);
    hwBox(col, M.alu, wf, dc, F.dh + .02, .02, ds, .12, .08); hwBox(col, M.alu, wf, dc, PL + .06, .02, ds, .12, .12); hwBox(col, M.alu, wf, dc, PL + F.dh / 2, .02, .06, F.dh - PL, .1);
    for (const sx of [-.17, .17]) hwBox(col, M.alu, wf, dc + sx, PL + 1.0, -.04, .03, .45, .05);
    for (const s of F.posts){ hwBox(col, M.black, wf, s, (PL + F.hs) / 2 + .05, -.14, .22, F.hs - PL + .1, .22); hwBox(col, M.black, wf, s, PL + .06, -.14, .32, .12, .32); }
    hSteps(col, M, wf, lw / 2 + (F.steps.off || 0), F.steps.w, F.steps.h, F.steps.d, F.steps.tr);
  }
  for (const st of (H.doorSteps || [])) hSteps(col, M, walls[st.e], st.s, st.w, st.h, st.d, st.tr);
  hcFlush(G, col);
}
// landing at the door sill and three treads (beige paving), width sw centred at s on wall w
function hSteps(col, M, w, sc, sw, h, d, tr){
  hwBox(col, M.step, w, sc, h / 2, -d / 2 + .03, sw, h, d + .06);
  for (let k = 1; k <= 3; k++){ const hk = h * (4 - k) / 4; hwBox(col, M.step, w, sc, hk / 2, -(d + (k - .5) * tr), sw + k * .0, hk, tr); }
}
