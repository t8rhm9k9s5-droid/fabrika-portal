// 09.12.2026, зона B2 (склады): настилы у ворот склада — тёмная сталь на балках (кадры 042, 043, 053) и грунт вместо зелёного газона у камеры 042
ZONE_BUILDERS.push(function(){
  for (const g of [gF, gLx]) for (const c of g.children.slice()) if (c.userData && c.userData.zoneB2) dropDeep(g, c);   // 10.12.2026 (ревью P4-6; P4-26: настилы и грунт — в gLx, не в «Ограждении»)
  const tag = o => { o.userData = Object.assign({zoneB2:true}, o.userData); return o; };
  const steel = lLam('b2steel', 0x3d3a37), beam = lLam('b2beam', 0x5b4636);
  const deck = (cx, cy, L, W, ang, top, name, note) => {
    const g = zat(cx, cy), h = Math.max(.25, top - g);
    const ud = lUD('Конструкция', name, note, 'кадры камер 042, 043, 053 (26.10.2026)', [['Верх настила', '≈ ' + top.toFixed(2) + ' м']]);
    const m = lBox(gLx, steel, L, h, W, cx, cy, 0, ang, ud, g); tag(m);
    const m2 = lBox(gLx, beam, L, .12, W - .3, cx, cy, h - .02, ang, null, g); tag(m2);
  };
  // рампа у ворот по оси 1 (западная сторона склада): на кадре 042 шире модельной — ≈4,5 м
  { const ax = [5.27, 10.28], l = Math.hypot(ax[0], ax[1]), u = [ax[0] / l, ax[1] / l], nn = [-.889, .458], w = 4.5;
    const b0 = [-20.43, 89.25], cx = b0[0] + u[0] * l / 2 + nn[0] * w / 2, cy = b0[1] + u[1] * l / 2 + nn[1] * w / 2;
    deck(cx, cy, l, w, Math.atan2(u[1], u[0]), 106.56, 'Рампа у ворот по оси 1 (настил)', 'Тёмный стальной настил на деревянных балках, ширина ≈4,5 м по кадру 042; границы ±1 м.'); }
  // грунт и сухая трава вместо зелёного газона перед рампой (кадр 042: земля тёмная, справа сухая трава). Накладка по рельефу, ячейки 1,5 м, три оттенка
  { const ax = [5.27, 10.28], l = Math.hypot(ax[0], ax[1]), u = [ax[0] / l, ax[1] / l], nn = [-.889, .458], b0 = [-20.43, 89.25];
    const cols = [0x72654f, 0x7d7258, 0x76694f], buckets = [[], [], []], st = 1.5;
    for (let a = -14; a < l + 20; a += st) for (let w = 4.5; w < 20; w += st){
      const P = [[a, w], [a + st, w], [a + st, w + st], [a, w + st]].map(q => { const x = b0[0] + u[0] * q[0] + nn[0] * q[1], y = b0[1] + u[1] * q[0] + nn[1] * q[1]; return V(x, y, gy(zat(x, y)) + .07); });
      buckets[Math.floor(Math.abs(Math.sin(a * 12.9898 + w * 78.233) * 43758.5453) % 1 * 3)].push(P);
    }
    buckets.forEach((qs, i) => { if (!qs.length) return; const pos = [];
      for (const P of qs) for (const k of [0, 1, 2, 0, 2, 3]) pos.push(P[k].x, P[k].y, P[k].z);
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.computeVertexNormals();
      const m = new THREE.Mesh(g, lLam('b2soil' + i, cols[i])); m.userData = {zoneB2:true}; gLx.add(m); });
  }
  // рампа у ворот по оси А: высота ≈0,75 м над землёй, тёмная сталь (кадр 053)
  deck(-3.46, 51.2, 17.9, 3.1, Math.atan2(-.456, .89), 106.52, 'Рампа у ворот по оси А (настил)', 'Тёмный стальной настил, верх ≈0,75 м над землёй (кадр 053).');
});
