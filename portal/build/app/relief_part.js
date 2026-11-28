/* ---- 3D: поверхности с рельефом (28.11.2026, задача реестра № 399) — этап 2 из 4 плана «3D как модель дома» (16.11.2026).
   Свет ложится по шву кладки, по ребру профлиста, по зерну асфальта и бетона: карты нормалей (normal map) считаются в браузере
   из тех же рисунков, что и цвет стен и кровель (detail_part.js: DT — кирпич, панели, штукатурка, профлист, сэндвич, бетон,
   рулонная кровля, плиты), плюс земля (зерно рельефа, 7 м), асфальт, бетон, газон, грунт и щебень площадок (front, parking).
   Размеры — физические, в метрах: шов кладки 10–12 мм при кирпиче 250 × 65 (рисунок DT.brick), ребро профлиста ≈ 21 мм с шагом 200 мм
   (рисунок DT.metal: 5 рёбер на метр), шов панели 10 мм; зерно — мелкий шум без рисунка (раскладку плитки и брусчатки не придумываем).
   Шероховатость и блеск — по виду материала (крашеный профлист и сэндвич глаже, кирпич и асфальт — матовые; металличность 0 — краска).
   Высоты земли не трогаются: рельеф участка — по отметкам топосъёмки 2016 г. (S.terrain, data3d.py), здесь только фактура.
   Только на «Высоком» вместе с физическими материалами (pbr_part). ?relief=0 в адресе — выключить на устройстве, ?relief=1 — включить. */
;(function(){
  if (!window.__t14pbr) return;
  let on = true;
  try { const q = new URLSearchParams(location.search).get('relief'); if (q === '0' || q === '1') localStorage.setItem('t14.relief', q); const _st = localStorage.getItem('t14.relief'); on = _st === '1' || (_st !== '0' && !/iPhone|iPod|Android.+Mobile/i.test(navigator.userAgent)); } catch (e) { }   // 28.11 (Claude): на телефоне по умолчанию выключен — плавность важнее (слово Т. В.: 120 кадров/с)
  if (!on) return;
  window.__t14relief = true;

  // ---------- шум без швов на плитке: целочисленный хеш, гладкая интерполяция, период = целое число ячеек ----------
  function hash(i, j, s){ let h = (Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(s, 1442695041)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
  function vn(u, v, fu, fv, s){
    const x = u * fu, y = v * fv, x0 = Math.floor(x), y0 = Math.floor(y), tx = x - x0, ty = y - y0, sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
    const g = (i, j) => hash(((i % fu) + fu) % fu, ((j % fv) + fv) % fv, s);
    const a = g(x0, y0) + (g(x0 + 1, y0) - g(x0, y0)) * sx, b = g(x0, y0 + 1) + (g(x0 + 1, y0 + 1) - g(x0, y0 + 1)) * sx;
    return a + (b - a) * sy - .5;
  }
  const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
  // shallow recess of width w (m) and depth d (m) with soft edges at distance x (m) from the seam line
  const seam = (x, w, d) => -d * (1 - ss(w * .5, w * .5 + .004, Math.abs(x)));

  // ---------- рисунки высот (метры), u и v — доли плитки (v вверх), тот же рисунок, что и у цвета ----------
  // tile: [ширина, высота] плитки в метрах, px: размер карты, f(u, v) → высота
  const RK = {
    brick: { tile: [1.04, .616], px: [512, 256], rough: .9, f(u, v){        // DT.brick: 8 рядов по 4 кирпича, ряды вперевязку, шов ≈ 12 мм
      const yr = (1 - v) * 8, r = Math.floor(yr), fy = yr - r, xr = u * 4 + (r % 2 ? -.5 : 0), c = Math.floor(xr), fx = xr - c;
      const jx = .012 / 1.04 * 4, jy = .012 / .616 * 8;   // шов в долях кирпича
      const ex = Math.min(fx, 1 - fx), ey = Math.min(fy, 1 - fy);
      const inB = ss(jx * .5, jx * .5 + .02, ex) * ss(jy * .5, jy * .5 + .06, ey);
      return -.009 * (1 - inB) + inB * (.0007 * (hash(c & 3, r, 11) - .5) + .0004 * vn(u, v, 64, 32, 3)); } },
    panel: { tile: [6, 1.2], px: [512, 128], rough: .86, f(u, v){            // DT.panel: стык панелей сверху и слева, мелкие раковины
      return seam(Math.min(u, 1 - u) * 6, .012, .008) + seam(Math.min(v, 1 - v) * 1.2, .012, .008) + .0006 * vn(u, v, 128, 32, 5); } },
    plaster: { tile: [3, 3], px: [256, 256], rough: .92, f(u, v){ return .0009 * vn(u, v, 96, 96, 7) + .0006 * vn(u, v, 24, 24, 8); } },
    metal: { tile: [1, 1], px: [256, 8], rough: .5, f(u){        // DT.metal: трапеция, 5 рёбер на метр, высота ≈ 21 мм
      const t = (u * 5) % 1; return .021 * (t < .06 ? ss(0, .06, t) : t < .22 ? 1 : t < .28 ? 1 - ss(.22, .28, t) : 0); } },
    sandwich: { tile: [6, 1], px: [256, 256], rough: .6, f(u, v){   // DT.sandwich: неглубокий рифт каждые 125 мм, стык панелей внизу
      const yr = (1 - v) * 8, d = Math.min(yr % 1, 1 - yr % 1) / 8; return seam(d, .006, .0015) + seam(Math.min(v, 1 - v), .014, .008); } },
    concrete: { tile: [2, 1], px: [256, 128], rough: .93, f(u, v){
      const p = vn(u, v, 160, 80, 9); return .0008 * vn(u, v, 40, 20, 10) - (p > .38 ? .0015 : 0); } },
    bitumen: { tile: [4, 4], px: [256, 256], rough: .88, f(u, v){              // DT.bitumen: посыпка и шов рулона сверху (наплавленный, чуть выше)
      return .0008 * vn(u, v, 256, 256, 12) + .003 * (1 - ss(.006, .012, Math.min(v, 1 - v) * 4)); } },
    slab: { tile: [6, 1.5], px: [512, 128], rough: .9, f(u, v){ return seam(Math.min(u, 1 - u) * 6, .015, .01) + seam(Math.min(v, 1 - v) * 1.5, .015, .01) + .0005 * vn(u, v, 128, 32, 13); } },
    // земля и площадки (у них нет рисунка цвета: только фактура)
    grain: { tile: [7, 7], px: [512, 512], rough: 1, f(u, v){ return .012 * vn(u, v, 14, 14, 21) + .004 * vn(u, v, 70, 70, 22) + .0015 * vn(u, v, 256, 256, 23); } },
    asphalt: { tile: [4, 4], px: [512, 512], rough: .95, f(u, v){ return .004 * vn(u, v, 10, 10, 31) + .0012 * vn(u, v, 256, 256, 32) + .0008 * vn(u, v, 128, 128, 33); } },
    gconcrete: { tile: [2, 2], px: [256, 256], rough: .9, f(u, v){ const p = vn(u, v, 160, 160, 41); return .0015 * vn(u, v, 8, 8, 42) - (p > .4 ? .0012 : 0); } },
    lawn: { tile: [2, 2], px: [256, 256], rough: 1, f(u, v){ return .006 * vn(u, v, 128, 128, 51) + .008 * vn(u, v, 6, 6, 52); } },
    gravel: { tile: [2, 2], px: [256, 256], rough: 1, f(u, v){ return .005 * Math.abs(vn(u, v, 96, 96, 61)) * 2 + .002 * vn(u, v, 192, 192, 62); } },
  };
  const SURFK = { asphalt: 'asphalt', concrete: 'gconcrete', porch: 'gconcrete', steps: 'gconcrete', tiles: 'gconcrete', paving: 'gconcrete', lawn: 'lawn', soil: 'gravel', gravel: 'gravel' };

  // ---------- карта нормалей из высот: наклон в метрах на метр, OpenGL-оси (зелёный — вверх по v) ----------
  const NMT = {};
  function nmap(kind){
    if (NMT[kind]) return NMT[kind];
    const K = RK[kind], W = K.px[0], H = K.px[1], du = K.tile[0] / W, dv = K.tile[1] / H, h = new Float32Array(W * H), d = new Uint8Array(W * H * 4);
    for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) h[j * W + i] = K.f((i + .5) / W, (j + .5) / H);
    for (let j = 0; j < H; j++) for (let i = 0; i < W; i++){
      const hx = (h[j * W + (i + 1) % W] - h[j * W + (i + W - 1) % W]) / (2 * du), hy = (h[((j + 1) % H) * W + i] - h[((j + H - 1) % H) * W + i]) / (2 * dv);
      const l = Math.hypot(hx, hy, 1), k = (j * W + i) * 4;
      d[k] = Math.round((-hx / l * .5 + .5) * 255); d[k + 1] = Math.round((-hy / l * .5 + .5) * 255); d[k + 2] = Math.round((1 / l * .5 + .5) * 255); d[k + 3] = 255;
    }
    const t = new THREE.DataTexture(d, W, H, THREE.RGBAFormat);
    t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true;
    t.repeat.set(1 / K.tile[0], 1 / K.tile[1]);   // без цветной карты (площадки) — свой масштаб; с цветной — её масштаб (тот же рисунок)
    try { t.anisotropy = Math.min(4, renderer.capabilities.getMaxAnisotropy()); } catch (e) { }   // 4: дешевле на телефоне
    t.needsUpdate = true; t.name = 't14nm_' + kind;
    return (NMT[kind] = t);
  }

  // ---------- издали рельеф гаснет: 30 м — весь, 90 м — нет (шов кладки и ребро профлиста там меньше точки экрана — иначе рябь) ----------
  function fade(sh){
    if (sh.fragmentShader.indexOf('t14f') >= 0) return;
    const ch = THREE.ShaderChunk.normal_fragment_maps; if (ch.indexOf('mapN.xy *= normalScale;') < 0) return;
    sh.fragmentShader = sh.fragmentShader.replace('#include <normal_fragment_maps>',
      'float t14f = clamp((90.0 - length(vViewPosition)) / 60.0, 0.0, 1.0);\n' + ch.replace('mapN.xy *= normalScale;', 'mapN.xy *= normalScale * t14f;'));
  }
  window.__t14reliefHook = fade;

  // ---------- какой материал у сетки ----------
  let byMap = new Map(), byMapN = -1;
  function mapKinds(){
    if (typeof DTEX === 'undefined') return byMap;
    const ks = Object.keys(DTEX); if (ks.length === byMapN) return byMap; byMapN = ks.length;
    byMap = new Map(); ks.forEach(k => { if (RK[k]) byMap.set(DTEX[k], k); }); return byMap;
  }
  function kindOf(o, m){
    if (o === terrain) return 'grain';
    if (m.map) return mapKinds().get(m.map) || null;
    const u = o.userData || {};
    if (u.kind === 'park') return 'asphalt';
    if (u.kind === 'surf' && u.sf) return SURFK[u.sf.kind] || null;
    if (m.normalMap && m.normalMap.name && m.normalMap.name.indexOf('t14nm_') === 0) return m.normalMap.name.slice(6);   // склейка (batch_part) переносит карту
    return null;
  }
  // площадки: развёртка по плану, метры (у сеток площадок её нет)
  function planUV(g){
    if (!g || g.attributes.uv || !g.attributes.position) return;
    const p = g.attributes.position, uv = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++){ uv[i * 2] = p.getX(i); uv[i * 2 + 1] = -p.getZ(i); }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  }
  const done = new WeakSet();
  function apply(o){
    if (!o.isMesh || Array.isArray(o.material)) return;
    const m = o.material; if (!m || !m.isMeshStandardMaterial) return;
    const k = kindOf(o, m); if (!k) return;
    if (!m.map) planUV(o.geometry);
    if (done.has(m)) return; done.add(m);
    const K = RK[k];
    if (!m.normalMap) { m.normalMap = nmap(k); m.normalScale.set(1, 1); m.needsUpdate = true; }
    if (!o.userData.__batch && !m.__t14rf) {                                        // склейка ставит ту же добавку сама (batch_part)
      m.__t14rf = 1; const b0 = m.onBeforeCompile, key = m.customProgramCacheKey.call(m);
      m.onBeforeCompile = function (sh, r) { b0.call(this, sh, r); fade(sh); }; m.customProgramCacheKey = () => key + '|t14rf'; m.needsUpdate = true;
    }
    if (!o.userData.__batch) { m.roughness = K.rough; m.metalness = K.metal || 0; }   // склейка берёт их от исходных (ключ склейки — по ним)
  }

  // перед склейкой слоя (batch_part → __t14pbrPrep) и по сцене, когда в ней что-то поменялось
  const prep0 = window.__t14pbrPrep;
  window.__t14pbrPrep = function (top) { if (prep0) prep0(top); top.traverse(apply); };
  let lastN = -1, again = 0, scanT = 0;
  const _render = renderer.render.bind(renderer);
  renderer.render = function (sc, cam) {
    if (sc === scene) {
      const now = performance.now();
      if (now - scanT > 1000) { scanT = now;
        let n = 0; scene.traverse(() => { n++; });
        if (n !== lastN) { lastN = n; again = 3; }                                       // новые сетки: и ещё пару раз (материалы меняет pbr_part, склейка — batch_part)
        if (again > 0) { again--; try { scene.traverse(apply); } catch (e) { console.warn('relief', e); } }
      }
    }
    return _render(sc, cam);
  };
})();
