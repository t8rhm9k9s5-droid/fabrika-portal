# 29.11.2026 (Т. В., снимок 3D с iPad 19:16): «строительные вагончики стоят в два этажа — выровняй сцену, они кривые».
#   Было: 10 бытовок у склада лит. Ф (byt11–15 — 1-й ярус, byt21–25 — 2-й) строились по осям с углом 111° между ними
#   (corr_cams_1028b.BYT: u и v не перпендикулярны) — план-параллелограмм, крыша косая, ряд повёрнут на 10° к забору;
#   при «Рельеф ×3» 2-й ярус отрывался от 1-го (высота основания умножалась на 3).
#   Стало: прямоугольные блок-контейнеры 6,0 × 2,45 × 2,6 м (размер из данных 28.10), 5 в ряд, ряд параллелен забору (участок 27)
#   и складу лит. Ф (b45); 2-й ярус строго над 1-м (stack — app/detail_part.js ставит его на крышу 1-го при любом масштабе рельефа).
#   То же правило — к другим коробкам не из топосъёмки (src maker/review) с перекосом углов > 3°: mM2 (контейнер у западного забора), nAdmN.
#   3D: apply(d) — из gen_app.py после corr_live_2911. 2D: plan2d(html) — build/plan_frag.html (вызывается один раз и при пересборке, повторно не меняет).
import json, math, re

AX = -118.2                  # направление ряда, °: забор (участок 27) −117,3°, длинная стена склада лит. Ф −119,1° — среднее
C = (-179.6, -101.6)         # центр блока — прежний (скриншот А. Сотрудник20 28.10)
W, L, H, N = 2.45, 6.0, 2.6, 5
SKEW = 3.0                   # допуск перекоса углов, °


def _u(a):
    r = math.radians(a); return (math.cos(r), math.sin(r))


def byt_polys():
    """5 контуров бытовок (по одному на столбик из двух ярусов) — прямоугольники, порядок вершин как в corr_cams_1028b"""
    u = _u(AX); v = (u[1], -u[0])           # v ⟂ u, к прежней оси v (≈ −16°)
    out = []
    for i in range(N):
        o = (i - (N - 1) / 2) * W
        cx, cy = C[0] + u[0] * o, C[1] + u[1] * o
        out.append([[round(cx + u[0] * su * W + v[0] * sv * L, 2), round(cy + u[1] * su * W + v[1] * sv * L, 2)]
                    for su, sv in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))])
    return out


def skew(P):
    if len(P) != 4: return 0.0
    m = 0.0
    for i in range(4):
        a, b, c = P[i - 1], P[i], P[(i + 1) % 4]
        x1, y1, x2, y2 = a[0] - b[0], a[1] - b[1], c[0] - b[0], c[1] - b[1]
        l1, l2 = math.hypot(x1, y1), math.hypot(x2, y2)
        if l1 < 1e-9 or l2 < 1e-9: return 0.0
        m = max(m, abs(math.degrees(math.acos(max(-1, min(1, (x1 * x2 + y1 * y2) / l1 / l2)))) - 90))
    return m


def rect(P):
    """четырёхугольник → прямоугольник: тот же центр, стороны — средние противоположных, ось — по более длинной паре сторон"""
    e = [(P[(i + 1) % 4][0] - P[i][0], P[(i + 1) % 4][1] - P[i][1]) for i in range(4)]
    A = (e[0][0] - e[2][0], e[0][1] - e[2][1]); Bv = (e[1][0] - e[3][0], e[1][1] - e[3][1])
    la, lb = (math.hypot(*e[0]) + math.hypot(*e[2])) / 2, (math.hypot(*e[1]) + math.hypot(*e[3])) / 2
    if la >= lb:
        ua = (A[0] / math.hypot(*A), A[1] / math.hypot(*A)); ub = (-ua[1], ua[0])
        if ub[0] * Bv[0] + ub[1] * Bv[1] < 0: ub = (-ub[0], -ub[1])
    else:
        ub = (Bv[0] / math.hypot(*Bv), Bv[1] / math.hypot(*Bv)); ua = (ub[1], -ub[0])
        if ua[0] * A[0] + ua[1] * A[1] < 0: ua = (-ua[0], -ua[1])
    cx, cy = sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4
    p0 = (cx - ua[0] * la / 2 - ub[0] * lb / 2, cy - ua[1] * la / 2 - ub[1] * lb / 2)
    Q = [p0, (p0[0] + ua[0] * la, p0[1] + ua[1] * la), (p0[0] + ua[0] * la + ub[0] * lb, p0[1] + ua[1] * la + ub[1] * lb), (p0[0] + ub[0] * lb, p0[1] + ub[1] * lb)]
    return [[round(x, 2), round(y, 2)] for x, y in Q]


def _others(B):
    return [k for k, b in B.items() if not k.startswith('byt') and b.get('src') in ('maker', 'review') and len(b.get('poly') or []) == 4 and skew(b['poly']) > SKEW]


def apply(d):
    B = {b['k']: b for b in d['buildings']}; aff = d.get('aff'); n = 0
    ll = lambda x, y: (round(aff['ll'][0][0] * x + aff['ll'][0][1] * y + aff['ll'][0][2], 6), round(aff['ll'][1][0] * x + aff['ll'][1][1] * y + aff['ll'][1][2], 6))
    for i, P in enumerate(byt_polys()):
        b1, b2 = B.get(f'byt1{i + 1}'), B.get(f'byt2{i + 1}')
        if not b1: continue
        cx, cy = sum(p[0] for p in P) / 4, sum(p[1] for p in P) / 4
        for t, b in enumerate((b1, b2)):
            if not b: continue
            b['poly'] = [p[:] for p in P]; b['h'] = H; b['area'] = round(W * L)
            if t: b['base'] = round(b1['base'] + H, 2); b['stack'] = H     # 2-й ярус — на крыше 1-го
            elif b2: b.setdefault('det', {})['flush'] = True             # у 1-го яруса нет отлива кровли — грани ярусов совпадают
            if aff: b['lat'], b['lon'] = ll(cx, cy)
            n += 1
    fixed = []
    for k in _others(B):
        b = B[k]; s0 = skew(b['poly']); b['poly'] = rect(b['poly']); fixed.append(f'{k} {s0:.0f}°')
        if aff and 'lat' in b:
            cx, cy = sum(p[0] for p in b['poly']) / 4, sum(p[1] for p in b['poly']) / 4; b['lat'], b['lon'] = ll(cx, cy)
    bad = [b['k'] for b in d['buildings'] if b['k'].startswith('byt') and skew(b['poly']) > 0.5]
    if bad: print('ВНИМАНИЕ: corr_byt_2911 — бытовки с перекосом остались как есть (не из ряда у лит. Ф):', ', '.join(bad))   # 10.12.2026 (ревью P4-27): раньше assert останавливал сборку
    print(f'corr_byt_2911: бытовок выровнено {n} (ряд {AX}°, 6,0 × 2,45 × 2,6 м, ярусы друг над другом); коробок с перекосом исправлено: {", ".join(fixed) or "нет"}')
    return d


# ---------- 2D: build/plan_frag.html ----------
_ARR = r'\[\[[-0-9., ]+\](?:, \[[-0-9., ]+\])*\]'


def plan2d(html):
    m = re.search(r'"loc0": \[([-0-9.]+), ([-0-9.]+)\], "geo": ', html)
    l0 = (float(m.group(1)), float(m.group(2)))
    ms = json.loads(re.search(r'"ms": (\[\[[^\]]*\], \[[^\]]*\]\])', html[m.start():]).group(1))
    llm = json.loads(re.search(r'"ll": (\[\[[^\]]*\], \[[^\]]*\]\])', html[m.start():]).group(1))
    tp = lambda x, y: [round(x - l0[0], 2), round(l0[1] - y, 2)]
    put_n = 0

    def put(k, Q):
        nonlocal html, put_n
        dd = 'M' + ' L'.join('%.2f %.2f' % (x, y) for x, y in Q) + ' Z'
        html, c1 = re.subn(r'(<path class="[^"]*" data-b="%s" d=")[^"]*(")' % k, lambda g: g.group(1) + dd + g.group(2), html)
        i = html.find('"%s": {"name"' % k)
        if i < 0 or not c1: raise KeyError('план: нет ' + k)
        j = html.find('"poly": ', i); j2 = re.match(_ARR, html[j + 8:]).end() + j + 8
        html = html[:j + 8] + json.dumps(Q) + html[j2:]
        cx, cy = sum(q[0] for q in Q) / 4, sum(q[1] for q in Q) / 4
        seg = html[i:j]
        seg = re.sub(r'"corners": ' + _ARR, lambda g: '"corners": ' + json.dumps([[round(ms[0][0] * x + ms[0][1] * y + ms[0][2], 2), round(ms[1][0] * x + ms[1][1] * y + ms[1][2], 2)] for x, y in Q]), seg, 1)
        seg = re.sub(r'"lat": [-0-9.]+, "lon": [-0-9.]+', '"lat": %s, "lon": %s' % (round(llm[0][0] * cx + llm[0][1] * cy + llm[0][2], 6), round(llm[1][0] * cx + llm[1][1] * cy + llm[1][2], 6)), seg, 1)
        html = html[:i] + seg + html[j:]; put_n += 1

    for i, P in enumerate(byt_polys()):
        put(f'byt1{i + 1}', [tp(x, y) for x, y in P])
    for k in ('mM2', 'nAdmN'):
        mm = re.search(r'data-b="%s" d="M([^"]*) Z"' % k, html)
        if not mm: continue
        Q = [[float(a) for a in s.split()] for s in mm.group(1).split(' L')]
        if len(Q) == 4 and skew(Q) > SKEW: put(k, rect(Q))
    print('corr_byt_2911 (план 2D): контуров', put_n)
    return html
