# 29.11.2026 (задача Т. В. «сборка портала без заплаток», noov2911): правки модели 3D, которые 25–28.11 вносились прямо в действующий
#   портал (index.html), — в исходниках. Данные — build/corr_live_2911.json: путь (здание/оборудование по ключу k) → значение, как на портале:
#   цвет кровель по спутниковому снимку (det.roof.c, mat), участки цехов (zones), энергоустановка «Гефест 600 М» и ТШ-15НМ (nGef, equip2, tsh15),
#   газовые устройства (gasdev), примечания. Применяется последним, после corr_net_2911 (gen_app.py).
import json, os
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'corr_live_2911.json')


def _step(o, k):
    if isinstance(k, dict):
        (kk, vv), = k.items()
        for x in o:
            if isinstance(x, dict) and x.get(kk) == vv: return x
        raise KeyError('нет элемента %s=%s' % (kk, vv))
    return o[k]


def apply(d):
    ops = json.load(open(SRC, encoding='utf-8'))['ops']; n = 0
    for op in ops:
        p = op['path']; o = d
        for k in p[:-1]:
            if isinstance(k, str) and isinstance(o, dict) and k not in o: o[k] = {}
            o = _step(o, k)
        o[p[-1]] = op['value']; n += 1
        if op.get('after') and isinstance(o, dict) and op['after'] in o:   # место ключа в данных — как на портале (порядок в JSON)
            items = [(k, v) for k, v in o.items() if k != p[-1]]; at = [k for k, _ in items].index(op['after']) + 1
            items.insert(at, (p[-1], o[p[-1]])); o.clear(); o.update(items)
    print('corr_live_2911: правок модели с портала', n)
