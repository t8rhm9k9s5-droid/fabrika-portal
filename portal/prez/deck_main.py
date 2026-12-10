#!/usr/bin/env python3
"""03.12.2026, Т. В.: «сделай по основным моделям презентацию с остатками» — Рязань, 1С на конец 02.12.2026, без учёта резервов."""
import sys, json, re
from collections import defaultdict
sys.path.insert(0, '/home/claude/fabrika/work/prez'); import prez as P
rows = json.load(open('REDACTED_B64_45.json'))
EXC = ('Склад рекламаций', 'Склад готовой продукции Возвратный брак')
R = [(s.strip(), v, re.sub(r'\s+', ' ', n).strip(), c or '', e) for s, v, n, c, e in rows if s and not s.startswith('Офис') and s != 'Итого' and s not in EXC and e > 0]
PRICE = json.load(open('/home/claude/fabrika/work/pricelist/price_2810.json'))
def pmin(models): return min(r['pr']['I'] for r in PRICE if r['model'].strip() in models and r['pr'].get('I'))
def short(c):
    parts = [x.strip() for x in re.sub(r'\s+', ' ', c).split(',') if x.strip()]
    head = parts[:3]; frame = [x for x in parts[3:] if re.fullmatch(r'(BL|CH|WH|AL|GD|BK|softBL)', x)]
    t = ', '.join(head + frame).replace('Кожа иск.', 'экокожа').replace('Ткань', 'ткань')
    return re.sub(r' \(\d{4}\)', '', t)
F34 = '/home/claude/fabrika/work/foto_34/'  # 03.12.2026, Т. В.: фото 3/4 (45°, чуть сверху), все лицом вправо; общая папка для сайта и портала
PICK = {c: [F34 + c + '.png', 0, c in ('standart-stul', 'samba-box4-stul', 'oslo-stul-box2')] for c in ('izo-stul-1944805354','standart-stul','samba-box4-stul','anri-g','anri-stul-box4','prestizh-layt','bun-kreslo','prestizh-kreslo','alfa-kreslo','richi-stul-box4','oslo-stul-box2','feliks-g','cheri-a-kreslo')}
VAR = sys.argv[1] if len(sys.argv) > 1 else 'cv-dark'  # 03.12.2026, Т. В.: обложка «Графит»
M = [  # подпись, карточка, номенклатура 1С, модели прайса
 ('Изо стул', 'izo-stul-1944805354', ['Изо стул'], ['Изо стул']),
 ('Стандарт стул', 'standart-stul', ['Стандарт стул'], ['Стандарт стул']),
 ('Самба стул', 'samba-box4-stul', ['Самба BOX4 стул', 'Самба BOX2 стул'], ['Самба BOX4 стул']),
 ('Анри G', 'anri-g', ['Анри G'], ['Анри G']),
 ('Анри стул', 'anri-stul-box4', ['Анри стул BOX4', 'Анри стул BOX2'], ['Анри стул BOX4']),
 ('Престиж Лайт кресло', 'prestizh-layt', ['Престиж Лайт кресло'], ['Престиж Лайт кресло']),
 ('Бун кресло', 'bun-kreslo', ['Бун кресло'], ['Бун кресло']),
 ('Престиж+ кресло', 'prestizh-kreslo', ['Престиж+ кресло'], ['Престиж+ кресло']),
 ('Альфа кресло', 'alfa-kreslo', ['Альфа кресло'], ['Альфа кресло']),
 ('Ричи стул', 'richi-stul-box4', ['Ричи стул BOX4'], ['Ричи стул BOX4']),
 ('Осло стул', 'oslo-stul-box2', ['Осло стул BOX2'], ['Осло стул BOX2']),
 ('Феликс G', 'feliks-g', ['Феликс G'], ['Феликс G']),
 ('Чери А кресло', 'cheri-a-kreslo', ['Чери А кресло'], ['Чери А кресло']),
]
def stock(noms, top=6):
    d = defaultdict(int)
    for s, v, n, c, e in R:
        if n in noms: d[short(c)] += e
    rs = sorted(d.items(), key=lambda x: -x[1]); tot = sum(d.values())
    t = '<table style="font-size:14px;border-collapse:collapse;margin-top:6px">' + ''.join('<tr><td style="padding:2px 12px 2px 0">%s</td><td style="text-align:right"><b>%s шт.</b></td></tr>' % (P.esc(c), '{:,}'.format(int(q)).replace(',', ' ')) for c, q in rs[:top])
    if len(rs) > top: t += '<tr><td style="padding:2px 12px 2px 0;color:#667">ещё %d вариантов</td><td style="text-align:right"><b>%d шт.</b></td></tr>' % (len(rs) - top, sum(q for _, q in rs[top:]))
    return tot, t + '</table>'
data = [(lab, code, noms, pm) + stock(noms) for lab, code, noms, pm in M]
data.sort(key=lambda x: -x[4])
tot_all = sum(x[4] for x in data)
fmt = lambda v: '{:,}'.format(int(v)).replace(',', ' ')
c0 = P.card('izo-stul-1944805354'); ph = (c0.get('th') or {}).get('day')
sl = [P.s_cover('стульев и кресел в наличии в Рязани — 13\u00a0ходовых моделей',
                'Отгрузка со склада сразу после оплаты. Остаток 1С на начало 03.12.2026, без учёта резервов.',
                'Декабрь 2026', 'ГК «Фабрикант» · fabrikant.su', P.img(ph, '') if ph else PICK['izo-stul-1944805354'][0], var=VAR, big='%s шт.' % fmt(tot_all), full=bool(ph))]
sl.append(P.s_text('Сводка', 'Что лежит на складах Рязани', 'Остаток 1С на конец 02.12.2026 (начало 03.12), без учёта резервов; цена — колонка I прайса 28.10.2026, с НДС, «от».',
                   table=[['Модель', 'шт.', 'цена от', 'Модель', 'шт.', 'цена от']] + [sum(([d[0], fmt(d[4]), P.rub(pmin(d[3]))] if d else ['', '', ''] for d in pair), []) for pair in [(data[i], data[i + 7] if i + 7 < len(data) else None) for i in range(7)]]))
for lab, code, noms, pm, t, tb in data:
    sl.append(P.s_model(code, stock='В наличии в Рязани: <b>%s шт.</b>%s' % (fmt(t), tb), price=(pmin(pm), 'от, колонка I прайса 28.10.2026 (Рязань, Москва), с НДС'), max_specs=6, pick=PICK.get(code)))
sl.append(P.s_text('Как продавать', 'Отгрузка со склада сразу после оплаты', bullets=[
    'Цифры — остаток 1С на начало 03.12.2026 без учёта резервов; перед счётом проверьте свободное количество в 1С.',
    'Цена в филиалах — по своей колонке прайса (II — Краснодар, Н. Новгород; III — Самара; IV — Екатеринбург; V — Крым).',
    'Перемещение в филиал — служебной запиской по правилу 6 пунктов.'], small='Цвет на экране может отличаться от образца.'))
print(P.build('Ostatki_Ryazan_' + VAR, sl), len(sl), tot_all)
