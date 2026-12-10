# 29.11.2026 (Т. В., сверка карты, часть 2 — СЕТИ; агент «сети», отчёт: fabrika/work/map2911/networks.xlsx)
#   3D: apply(d) — разрывы в сетях закрыты по данным самой модели (колодцы, соседние трубы, стены, места камер).
#   2D: plan2d(html, d) — те же правки на плане + то, что было только в 3D: трубы/кабели, колодцы, газовые узлы, теплотрассы.
#   Сети не придумываются: связываются только концы в пределах 1,5–7 м от узла, на который указывает источник;
#   остальное — лист «Нет данных» (вопросы А. В. Сотрудник18). Здания, камеры, двери, оборудование не трогаются.
import json, math, re, html as _h

SRC = 'сверка сетей 29.11.2026 (агент «сети», данные модели: топосъёмка 2016 г., схема В1 2015 г., генплан 03.26 с правками А. В. Сотрудник18)'

# (что, где конец, куда) — координаты модели (м); 'pt' — точка, 'line' — ближайшая точка трубы с этим концом, 'wall' — стена здания, 'cam' — камера
MOVES = [
    ('W1', 'utils', [-52.64, -5.35], ('pt', [-53.36, -7.2]), 'Водопровод ВК-6 — ВК-7 вдоль столярного цеха: начало в 2,0 м от колодца ВК-6 / ПГ-2 → в колодец ВК-6',
     'схема В1 2015 г.: труба ВК-6 — ВК-7 начинается в колодце ВК-6'),
    ('W2', 'utils', [-30.73, -14.2], ('line', [28.85, -46.57]), 'Водопровод, дуга ВК-5 — ВК-6 у цеха офисной мебели: конец в 3,4 м от трубы-подхода к ВК-6 → на трубу',
     'схема В1 2015 г.: дуга от ВК-5 идёт до колодца ВК-6 одной трубой'),
    ('W3', 'utils', [4.75, 108.2], ('pt', [5.31, 109.67]), 'Водопровод Жилпромсервиса у камеры ВК-1: конец в 1,6 м от узла труб «ст.400» и к ВК-1 → в узел',
     'топосъёмка 2016 г.: три трубы сходятся в одной точке у камеры ВК-1'),
    ('S1', 'utils', [-28.62, 50.31], ('line', [-38.06, 57.2]), 'Канализация у цеха мягкой мебели: начало в 1,9 м от коллектора чуг. 200 → на коллектор',
     'топосъёмка 2016 г.: отвод примыкает к коллектору чуг. 200'),
    ('S2', 'utils', [7.15, -89.89], ('pt', [6.32, -91.72]), 'Канализация от административного здания: начало в 2,0 м от колодца у пункта SP11 → в колодец',
     'топосъёмка 2016 г. и генплан 03.26 (А. В. Сотрудник18): трасса идёт от колодца у SP11'),
    ('G1', 'utils', [-127.28, -25.4], ('append', [-130.5, -31.35]), 'Газ по забору ст.50 у гаража и склада «КН»: разрыв 6,8 м между двумя участками одной трубы по забору → один газопровод',
     'генплан 03.26: «газ по забору ст.50» — одна труба, ворот и проёмов в этом месте нет'),
    ('G2', 'utils', [146.79, 1.98], ('rise', [147.91, 5.62]), 'Газ низкого давления у восточного забора: подземная труба кончалась в 1,5 м от трубы по забору (нет стояка) → стояк к трубе по забору',
     'топосъёмка 2016 г.: газ н.д. выходит из земли у забора к ШГРП'),
    ('E1', 'overhead', [-91.8, 7.2], ('wall', 'b26'), 'Воздушный кабель от трубопрокатного цеха: конец в 2,0 м от стены цеха гальванического покрытия → на стену',
     'топосъёмка 2016 г.: «концы у стен — по стрелкам», кабель между двумя цехами'),
    ('C1', 'camcab', [154.22, 6.02], ('cam', '048'), 'Кабель к камере 048 «Собака»: кончался у старой опоры, камера 28.11 перенесена на отдельный столб в углу ограждения (8,8 м) → кабель продлён до камеры',
     'место камеры 048 — сверено по кадру (корр. камер 28.11.2026), кабель — схема видеокамер А. В. Сотрудник20'),
]

TN = {'gas_hp': 'Газопровод высокого давления', 'gas_lp': 'Газопровод низкого давления', 'gas_ug': 'Газопровод подземный', 'gas_over': 'Газопровод надземный',
      'water': 'Водопровод', 'sewer': 'Канализация', 'unknown': 'Сеть без подписи', 'heat': 'Теплотрасса'}
CLS = {'gas_hp': 'g-gas_hp', 'gas_lp': 'g-gas_lp', 'gas_ug': 'g-gas_ug', 'gas_over': 'g-gas_over', 'water': 'w-water', 'sewer': 'w-sewer', 'unknown': 'w-unk', 'heat': 'w-heat'}
CSS = ('.w-heat{fill:none;stroke:#c0392b;stroke-width:.55;stroke-dasharray:1.6 .6}.w-unk{fill:none;stroke:#8a8f98;stroke-width:.45;stroke-dasharray:1 .8}'
       '.mh{stroke:var(--halo,#fff);stroke-width:.2}.mh-w{fill:var(--water,#2d7fd3)}.mh-s{fill:var(--sewer,#8a5a2b)}.mh-h{fill:#d0312d}'
       '.mhl{fill:var(--ink,#1d282e);stroke:var(--halo,#fff);stroke-width:.35;paint-order:stroke;font-weight:600}.ovc{fill:none;stroke:#7cb342;stroke-width:.4;stroke-dasharray:.8 .6}')

def _d(a, b): return math.hypot(a[0] - b[0], a[1] - b[1])

def _lines(d, kind):
    if kind == 'utils': return [u['pts'] for u in d['utils']]
    if kind == 'overhead': return [c['pts'] for c in d['elec'].get('overhead') or []]
    if kind == 'camcab': return d.get('camcab') or []
    return []

def _find(d, kind, p):
    for pts in _lines(d, kind):
        if _d(pts[0], p) < .06: return pts, 0
        if _d(pts[-1], p) < .06: return pts, -1
    return None, None

def _near_on(pts, p):
    best = None
    for a, b in zip(pts, pts[1:]):
        dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        q = [a[0] + dx * t, a[1] + dy * t] + ([a[2] + (b[2] - a[2]) * t] if len(a) > 2 and len(b) > 2 else [])
        dd = _d(p, q)
        if best is None or dd < best[0]: best = (dd, q)
    return best[1]

def _wall(poly, p):
    best = None
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy or 1e-9
        t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2)); q = [a[0] + dx * t, a[1] + dy * t]
        if best is None or _d(p, q) < best[0]: best = (_d(p, q), q)
    return best[1]

def _target(d, kind, how, tgt, old):
    """проверка опоры правки до изменений (то же, что ниже в apply): исключение — опоры нет"""
    if how == 'line':
        ref, _ = _find(d, kind, tgt)
        if ref is None: raise LookupError('труба ' + str(tgt))
        return [round(c, 2) for c in _near_on(ref, old)][:2]
    if how == 'wall': b = next(b for b in d['buildings'] if b['k'] == tgt); return [round(c, 2) for c in _wall([q[:2] for q in b['poly']], old)]
    if how == 'cam': c = next(c for c in d['cams'] if c.get('num') == tgt); return [c['x'], c['y']]
    return None


def apply(d):
    """3D: правки MOVES; возвращает журнал (код, было, стало). Повторный запуск ничего не меняет."""
    if d.get('net2911'): return d['net2911']['log']
    log, moves2d = [], []
    for code, kind, p, (how, tgt), what, src in MOVES:
        pts, ei = _find(d, kind, p)
        if pts is None: log.append(dict(code=code, ok=False, what=what, was='конец не найден (данные уже изменены)', now='', src=src)); continue
        old = list(pts[ei])
        try: new = _target(d, kind, how, tgt, old)   # 10.12.2026 (ревью P4-27): пропала опорная труба / здание / камера — правка пропускается с записью в журнал, сборка идёт дальше
        except Exception as e: log.append(dict(code=code, ok=False, what=what, was='опора правки не найдена (%s: %s)' % (type(e).__name__, e), now='', src=src)); continue
        if how == 'pt': new = [tgt[0], tgt[1]]
        elif how == 'line':
            ref, _ = _find(d, kind, tgt); new = [round(c, 2) for c in _near_on(ref, old)][:2]
        elif how == 'wall':
            b = next(b for b in d['buildings'] if b['k'] == tgt); new = [round(c, 2) for c in _wall([q[:2] for q in b['poly']], old)]
        elif how == 'cam':
            c = next(c for c in d['cams'] if c.get('num') == tgt); new = [c['x'], c['y']]
        elif how in ('append', 'rise'):
            new = [tgt[0], tgt[1]]
        if how == 'rise':
            try: ref, rei = _find(d, 'utils', tgt); q = [round(c, 2) for c in _near_on(ref, old)]; next(i for i, u in enumerate(d['utils']) if u['pts'] is ref)
            except Exception as e: log.append(dict(code=code, ok=False, what=what, was='труба для стояка не найдена (%s)' % type(e).__name__, now='', src=src)); continue
            d.setdefault('netlinks', []).append({'t': 'rise', 'a': q, 'b': old, 'u': next(i for i, u in enumerate(d['utils']) if u['pts'] is ref),
                                                 'w': next(i for i, u in enumerate(d['utils']) if u['pts'] is pts), 'd': round(_d(q, old), 2), 'fix': 'net2911'})
            moves2d.append(dict(code=code, kind=kind, old=old[:2], new=q[:2], mode='prepend' if ei == 0 else 'append'))
            log.append(dict(code=code, ok=True, what=what, was='конец %.2f; %.2f, стояка нет' % tuple(old[:2]), now='стояк %.2f; %.2f → %.2f; %.2f (%.1f м)' % (q[0], q[1], old[0], old[1], _d(q, old)), src=src))
            continue
        if _d(old, new) > 9.0:
            log.append(dict(code=code, ok=False, what=what, was='%.2f; %.2f' % tuple(old[:2]), now='не применено: до узла %.1f м (больше 9 м)' % _d(old, new), src=src)); continue
        np_ = new + ([old[2]] if len(old) > 2 else [])
        if how in ('append', 'cam'):
            if ei == -1: pts.append(np_)
            else: pts.insert(0, np_)
            moves2d.append(dict(code=code, kind=kind, old=old[:2], new=new, mode='append' if ei == -1 else 'prepend'))
        else:
            pts[ei] = np_; moves2d.append(dict(code=code, kind=kind, old=old[:2], new=new, mode='move'))
        for L in d.get('netlinks') or []:
            for k in ('a', 'b'):
                if _d(L[k], old) < .06 and how not in ('append', 'cam'): L[k] = np_ + L[k][len(np_):] if len(L[k]) > len(np_) else np_
        for u in d['utils']:
            if u['pts'] is pts and u.get('len'): u['len'] = round(sum(_d(a, b) for a, b in zip(u['pts'], u['pts'][1:])), 1)
        log.append(dict(code=code, ok=True, what=what, was='%.2f; %.2f' % tuple(old[:2]), now='%.2f; %.2f' % tuple(new[:2]) + (' (продлено)' if how in ('append', 'cam') else ''), src=src))
    d['net2911'] = {'src': SRC, 'log': log, 'moves2d': moves2d}
    return log

# REDACTED_B64_1 2D
def _fmt(v): return '%.2f' % v

def _pts(dd):
    n = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', dd)]
    return [(n[i], n[i + 1]) for i in range(0, len(n) - 1, 2)]

def _dstr(P): return 'M' + ' L'.join('%s %s' % (_fmt(x), _fmt(y)) for x, y in P)

def _hd(A, B):
    def one(P, Q):
        m = 0
        for p in P:
            m = max(m, min(_dseg(p, a, b) for a, b in zip(Q, Q[1:])) if len(Q) > 1 else _d(p, Q[0]))
        return m
    return max(one(A, B), one(B, A))

def _dseg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]; L2 = dx * dx + dy * dy
    t = 0 if L2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return _d(p, (a[0] + dx * t, a[1] + dy * t))

def _dense(P, step=1.0):
    out = []
    for a, b in zip(P, P[1:]):
        n = max(1, int(_d(a, b) / step))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out + [P[-1]]

def _grp(p, gid):
    m = re.search(r'<g id="%s">' % gid, p); st = m.end(); depth = 1
    for t in re.finditer(r'<(/?)g\b[^>]*?(/?)>', p[st:]):
        if t.group(1): depth -= 1
        elif not t.group(2): depth += 1
        if depth == 0: return st, st + t.start()

def _esc(s): return _h.escape(str(s or ''), quote=True)

def plan_vars(p):
    """2D: цвета воды и канализации. Правила .w-water/.w-sewer берут var(--water)/var(--sewer), а на странице плана эти переменные не заданы —
    трубы водопровода и канализации на 2D были невидимы (найдено при сверке 29.11.2026). Цвета — как в 3D (index.html)."""
    if '--water:' in p: return p
    p = p.replace('--chip:#e7ece6; --sel:#1d282e; --halo:#f3f5f2;', '--chip:#e7ece6; --sel:#1d282e; --halo:#f3f5f2; --water:#2475d6; --sewer:#94561f;', 1)
    return p.replace('--chip:#222b30; --sel:#e2e9ec; --halo:#12181b;', '--chip:#222b30; --sel:#e2e9ec; --halo:#12181b; --water:#5aa2f0; --sewer:#cf8f52;')

def plan2d(p, d):
    """2D: те же правки, что в 3D (d — данные модели после apply). Возвращает (html, журнал)."""
    if 'data-net2911' in p: return plan_vars(p), []
    p = plan_vars(p)
    a = p.index('const DATA=') + 11; D, _ = json.JSONDecoder().raw_decode(p[a:]); L0 = D['loc0']
    s2 = lambda q: (q[0] - L0[0], L0[1] - q[1])
    log = []
    NETC = r'(?:w-water|w-sewer|g-gas_\w+|cab|wallc|tray|vl|psew|hit)'
    # 1) перенос концов
    for mv in d['net2911']['moves2d']:
        if mv['kind'] == 'camcab': continue                      # кабелей камер на 2D нет
        o = s2(mv['old']); n = s2(mv['new']); hits = 0
        def rep(m):
            nonlocal hits
            P = _pts(m.group(2))
            if len(P) < 2: return m.group(0)
            T = .3
            if mv['mode'] == 'move':
                if _d(P[0], o) < T: P[0] = n
                elif _d(P[-1], o) < T: P[-1] = n
                else: return m.group(0)
            elif mv['mode'] == 'append':
                if _d(P[-1], o) < T: P.append(n)
                elif _d(P[0], o) < T: P.insert(0, n)
                else: return m.group(0)
            else:
                if _d(P[0], o) < T: P.insert(0, n)
                elif _d(P[-1], o) < T: P.append(n)
                else: return m.group(0)
            hits += 1
            return '<path class="%s" d="%s"' % (m.group(1), _dstr(P))
        for gid in ('wat', 'gas', 'elec'):
            s0, s1 = _grp(p, gid)
            blk = re.sub(r'<path class="(%s)" d="([^"]+)"' % NETC, rep, p[s0:s1]); p = p[:s0] + blk + p[s1:]
        log.append(dict(code=mv['code'], ok=hits > 0, n=hits, what='' if hits else 'на 2D этой линии не было — добавлена целиком (п. «L+»)'))
    # 2) линии, которые есть только в 3D (после правок): добавить; если на 2D есть та же труба в другом месте (правка 17.11 «на стену/забор») — заменить
    have = []
    for gid in ('wat', 'gas', 'elec'):
        s0, s1 = _grp(p, gid)
        for m in re.finditer(r'<path class="([\w-]+)" d="([^"]+)"', p[s0:s1]):
            if m.group(1) != 'hit': have.append((gid, m.group(1), _pts(m.group(2)), s0 + m.start()))
    FAM2 = lambda c: 'gas' if c.startswith('g-gas') else ('water' if c == 'w-water' else ('sewer' if c in ('w-sewer', 'psew') else ('el' if c in ('cab', 'wallc', 'tray', 'vl', 'ovc') else c)))
    F3 = lambda t: 'gas' if t.startswith('gas') else t
    used2 = set(); add = {'wat': [], 'gas': [], 'elec': [], 'heat': []}; repl = []
    cand = []
    for i, u in enumerate(d['utils']):
        cand.append(('u', u['t'], F3(u['t']), [s2(q) for q in u['pts']], u))
    for c in d['elec']['cables']: cand.append(('cab', 'cab', 'el', [s2(q) for q in c['pts']], c))
    for c in d['elec']['wall']: cand.append(('wallc', 'wallc', 'el', [s2(q) for q in c['pts']], c))
    for c in d['elec'].get('overhead') or []: cand.append(('ovc', 'ovc', 'el', [s2(q) for q in c['pts']], c))
    for c in d['power']: cand.append(('vl', 'vl', 'el', [s2(q) for q in c['pts']], c))
    from shapely.geometry import LineString as _LS; import shapely as _shp
    HG = [_LS(Q) if len(Q) > 1 else None for (gid, c, Q, off) in have]
    def hd_to(G, fam, skip):
        best = None
        for j, (gid, c, Q, off) in enumerate(have):
            if j in skip or HG[j] is None or (FAM2(c) != fam and fam != 'unknown'): continue
            if G.distance(HG[j]) > 15: continue
            h = _shp.hausdorff_distance(G, HG[j], densify=.1)
            if best is None or h < best[0]: best = (h, j)
        return best
    miss = []
    for src, t, fam, P, raw in cand:                       # проход 1: что уже есть на 2D (≤ 2 м)
        if len(P) < 2: continue
        best = hd_to(_LS(P), fam, ())
        if best and best[0] <= 2.0: used2.add(best[1])
        else: miss.append((src, t, fam, P, raw))
    for src, t, fam, P, raw in miss:                       # проход 2: добавить или заменить несопоставленную 2D-трубу той же сети
        cls = CLS.get(t, t)
        if src == 'u':
            title = TN[t] + (', ' + ', '.join(raw['labels']) if raw.get('labels') else '')
            note = (raw.get('note') or '') + (' Диаметр: ' + raw['dsrc'] + '.' if raw.get('dsrc') else '') + ' Длина ≈ %d м.' % round(raw.get('len') or 0)
        else:
            title = raw.get('name') or {'wallc': 'Кабель по стене', 'ovc': 'Воздушный кабель', 'vl': 'ВЛ', 'cab': 'Кабель в земле'}[src]
            if src == 'wallc': title = 'Кабель по забору' if raw.get('kind') == 'fence' else 'Кабель по стене'
            note = (raw.get('note') or '') + (' Источник: ' + raw['src'] + '.' if raw.get('src') else '')
        note = (note + ' На план перенесено из 3D-модели (сверка 29.11.2026).').strip()
        lbl = {'gas': 'Газ', 'water': 'Вода и стоки', 'sewer': 'Вода и стоки', 'unknown': 'Вода и стоки', 'heat': 'Отопление', 'el': 'Электросети'}[fam]
        dd = _dstr(P); L = sum(_d(a, b) for a, b in zip(P, P[1:]))
        el = ('<g class="hitg%s" data-lbl="%s" data-h="%s" data-note="%s" data-net2911="1"><path class="%s" d="%s"/><path class="hit" d="%s"/></g>'
              % (' heatpt heatln' if fam == 'heat' else '', lbl, _esc(title), _esc(note), cls, dd, dd))
        best = hd_to(_LS(P), fam, used2) if fam == 'gas' else None
        if best and best[0] <= 15 and p.rfind('<g class="hitg"', 0, have[best[1]][3]) > p.rfind('</g>', 0, have[best[1]][3]):
            used2.add(best[1]); repl.append((best[1], el, '%s, %.0f м (на 2D была в %.1f м)' % (title, L, best[0]))); continue
        grp = 'heat' if fam == 'heat' else ('wat' if fam in ('water', 'sewer', 'unknown') else ('gas' if fam == 'gas' else 'elec'))
        add[grp].append(el); log.append(dict(code='L+', ok=True, what='%s — добавлено на 2D (было только в 3D), %.0f м' % (title, L)))
    for j, el, title in sorted(repl, key=lambda r: -have[r[0]][3]):
        gid, c, Q, off = have[j]
        st = p.rfind('<g class="hitg"', 0, off); en = p.index('</g>', off) + 4
        p = p[:st] + el + p[en:]; log.append(dict(code='L~', ok=True, what=title + ' — на 2D положено как в 3D (правка 17.11.2026 «на стену/забор», топосъёмка 2016 г.)'))
    # 3) колодцы, гидранты, газовые узлы
    pw = [(float(x), float(y)) for x, y in re.findall(r'<circle class="pwell" cx="([\d.]+)" cy="([\d.]+)"', p)]
    for m in d['manholes']:
        q = s2((m['x'], m['y']))
        if any(_d(q, w) < 1.0 for w in pw): continue
        k = m.get('kind'); nm = {'water': 'Колодец водопровода', 'sewer': 'Колодец канализации', 'hydrant': 'Пожарный гидрант'}.get(k, 'Колодец')
        lab = m.get('label') or ''
        z = '; '.join(x for x in ('верх %.2f' % m['top'] if m.get('top') else '', 'дно %.2f' % m['bot'] if m.get('bot') else '') if x)
        note = ('<b>%s</b>. ' % _esc(lab) if lab else '') + _esc((m.get('note') or '') + (' Отметки: ' + z + '.' if z else '') + (' Источник: ' + m['src'] + '.' if m.get('src') else ''))
        el = ('<g class="hitg" data-lbl="Вода и стоки" data-h="%s" data-note="%s" data-net2911="1"><circle class="mh mh-%s" cx="%s" cy="%s" r=".75"/>%s</g>'
              % (nm, note, {'water': 'w', 'sewer': 's', 'hydrant': 'h'}.get(k, 'w'), _fmt(q[0]), _fmt(q[1]),
                 '<text class="mhl" x="%s" y="%s" font-size="1.7">%s</text>' % (_fmt(q[0] + 1.0), _fmt(q[1] - .6), _esc(lab.replace('камера ', ''))) if lab else ''))
        add['wat'].append(el)
    log.append(dict(code='M+', ok=True, what='колодцы и гидранты на 2D: %d (было 2 — только проектные КК-1, КК-2)' % sum(1 for e in add['wat'] if 'class="mh ' in e)))
    q = s2((d['artwell']['x'], d['artwell']['y']))
    add['wat'].append('<g class="hitg" data-lbl="Вода и стоки" data-h="Артезианская скважина" data-note="%s" data-net2911="1"><circle class="mh mh-w" cx="%s" cy="%s" r="1.1"/><text class="mhl" x="%s" y="%s" font-size="1.7">Скв.</text></g>'
                      % (_esc(d['artwell']['name'] + '. Водопровод от скважины на топосъёмке 2016 г. и на схеме В1 не нарисован.'), _fmt(q[0]), _fmt(q[1]), _fmt(q[0] + 1.3), _fmt(q[1] - .7)))
    gin = [(float(x), float(y)) for x, y in re.findall(r'<circle class="gin" cx="([\d.]+)" cy="([\d.]+)"', p)] + \
          [(float(x) + 1.3, float(y) + 1.3) for x, y in re.findall(r'<rect class="shgrp" x="([\d.]+)" y="([\d.]+)"', p)]
    ng = 0
    for g in d['gasdev']:
        if g.get('heat'): continue
        q = s2((g['x'], g['y']))
        if any(_d(q, c) < 5.0 for c in gin): continue
        if g['name'].startswith('ШГРП'):
            el = '<g class="hitg" data-lbl="Газ" data-h="%s" data-note="%s" data-net2911="1"><rect class="shgrp" x="%s" y="%s" width="2.6" height="2.6"/></g>' % (_esc(g['name']), _esc(g.get('note')), _fmt(q[0] - 1.3), _fmt(q[1] - 1.3))
        else:
            el = '<g class="hitg" data-lbl="Газ" data-h="%s" data-note="%s" data-net2911="1"><circle class="gin" cx="%s" cy="%s" r=".9"/></g>' % (_esc(g['name']), _esc(g.get('note')), _fmt(q[0]), _fmt(q[1]))
        add['gas'].append(el); ng += 1
    log.append(dict(code='G+', ok=True, what='газовые узлы на 2D добавлены: %d (ШГРП, вводы, газовые стойки — были только в 3D)' % ng))
    # 4) вставка
    for gid in ('wat', 'gas', 'elec'):
        if not add[gid]: continue
        s0, s1 = _grp(p, gid); p = p[:s1] + '\n' + '\n'.join(add[gid]) + '\n' + p[s1:]
    if add['heat']:
        m = list(re.finditer(r'<text class="blab[^"]*" data-lb="[^"]+"[^>]*>[^<]*</text>', p))[-1]
        hp = list(re.finditer(r'<g class="heatpt" data-k="К\d+">.*?</g>', p))
        at = hp[-1].end() if hp else m.end()
        p = p[:at] + ' ' + ''.join(add['heat']) + p[at:]
    css = CSS + ('' if '.noheat .heatpt' in p else '.noheat .heatpt{display:none}')
    i = p.index('.w-sewer{'); j = p.index('}', i) + 1; p = p[:j] + css + p[j:]
    p = p.replace('id="tHeat" aria-pressed="false">Отопление — теплопункты<', 'id="tHeat" aria-pressed="false">Отопление — теплопункты и трассы<')
    return p, log
