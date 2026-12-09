#!/usr/bin/env python3
"""Рассылка «Остатки на складе» (презентация А) — стандарт Т. В. от 03.12.2026: обложка графит + интерьер, модели 3/4 к тексту, склад и дата, мобильные менеджеров склада.
  python3 deck_ostatki.py ryazan|moskva|krasnodar  → out/Ostatki_<склад>_<дата>.pdf"""
import sys, json, re, os
from collections import defaultdict
sys.path.insert(0, '/home/claude/fabrika/work/prez'); import prez as P
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import price_basis as PB   # 05.12.2026: цена по базису склада
P.OUT = HERE + '/out'; P.__file__ = HERE + '/prez.py'   # КОПИЯ: PDF/HTML — в out/ рядом, боевой work/prez/out не трогаем
import os; rows = json.load(open(os.environ.get('ROWS', 'REDACTED_B64_32.json')))   # 04.12: ROWS — свежий отчёт FTP
EXC = ('Склад рекламаций', 'Склад готовой продукции Возвратный брак')
WH = {  # склад: (как назвать, отбор складов 1С, колонка прайса, контакты [(ФИО, должность, мобильный)])
 'ryazan': ('Рязань', lambda s: not s.startswith('Имя2') and s != 'Итого' and s not in EXC, 'I',
            [('Сотрудник59 Сотрудник28', 'начальник отдела продаж', '+7 000 000-00-22'), ('Сотрудник18 Сотрудник10', 'директор по развитию', '+7 000 000-00-18, доб. 3019')]),
 'moskva': ('Москва (Денежниково)', lambda s: s == 'Имя2 продаж Москва Денежниково', 'I',
            [('Сотрудник59 Сотрудник28', 'начальник отдела продаж', '+7 000 000-00-22'), ('Имя15 Сотрудник26', 'менеджер', '+7 000 000-00-23')]),   # 03.12.2026, Т. В.
 'krasnodar': ('Краснодар', lambda s: s == 'Имя2 продаж Краснодар', 'II',
            [('Сотрудник17 Сотрудник5', 'руководитель сети офисов продаж', '+7 000 000-00-24'), ('Сотрудник61 Сотрудник21', 'менеджер филиала в Краснодаре', '+7 000 000-00-25')]),   # 03.12.2026, Т. В.
 'nn': ('Сотрудник8 Имя3', lambda s: s == 'Имя2 продаж Сотрудник8 Имя3', 'II',
            [('Сотрудник62 Сотрудник22', 'руководитель офиса в Сотрудник8 Имя3', '+7 000 000-00-26'), ('Сотрудник17 Сотрудник5', 'руководитель сети офисов продаж', '+7 000 000-00-24')]),   # 04.12.2026: директор филиала + Сотрудник5
 'samara': ('Самара', lambda s: s == 'Имя2 продаж Самара', 'III',
            [('Сотрудник63 Сотрудник93', 'менеджер филиала в Самаре', '+7 000 000-00-27'), ('Сотрудник17 Сотрудник5', 'руководитель сети офисов продаж', '+7 000 000-00-24')]),
 'ekb': ('Екатеринбург', lambda s: s == 'Имя2 продаж Екатеринбург', 'IV',
            [('Сотрудник52 Сотрудник19', 'менеджер в Екатеринбурге', '+7 000 000-00-28'), ('Сотрудник17 Сотрудник5', 'руководитель сети офисов продаж', '+7 000 000-00-24')]),
 'simf': ('Симферополь', lambda s: s == 'Имя2 продаж Симферополь', 'V',
            [('Сотрудник55 Сотрудник24', 'менеджер офиса в Симферополе', '+7 000 000-00-29'), ('Сотрудник17 Сотрудник5', 'руководитель сети офисов продаж', '+7 000 000-00-24')]),
}
W = sys.argv[1] if len(sys.argv) > 1 else 'ryazan'; WN, WF, COL, CONT = WH[W]
assert COL == PB.BASIS[W][1], 'колонка склада в WH не совпадает с таблицей базисов price_basis.BASIS'
BAS = PB.BASIS[W][0]; PLAB = PB.label(W)
SALE = os.environ.get('MODE') == 'sale'   # 04.12.2026, Т. В.: тип Б — лежит на складе больше месяца (мин. остаток за 30 дней)
DATE = sys.argv[2] if len(sys.argv) > 2 else '03.12.2026'   # остаток 1С на начало этого дня
R = [(s.strip(), v, re.sub(r'\s+', ' ', n).strip(), c or '', e) for s, v, n, c, e in rows if s and WF(s.strip()) and e > 0]
PRICE = PB.load()
def short(c):
    parts = [x.strip() for x in re.sub(r'\s+', ' ', c).split(',') if x.strip()]
    head = parts[:3]; frame = [x for x in parts[3:] if re.fullmatch(r'(BL|CH|WH|AL|GD|BK|softBL)', x)]
    t = ', '.join(head + frame).replace('Кожа иск.', 'экокожа').replace('Ткань', 'ткань')
    return re.sub(r' \(\d{4}\)', '', t)
F34 = '/home/claude/fabrika/work/foto_34/'  # 03.12.2026, Т. В.: фото 3/4 (45°, чуть сверху), все лицом вправо; общая папка для сайта и портала
PICK = {c: [F34 + c + '.png', 0, c in ('standart-stul', 'samba-box4-stul', 'oslo-stul-box2')] for c in ('izo-stul-1944805354','standart-stul','samba-box4-stul','anri-g','anri-stul-box4','prestizh-layt','bun-kreslo','prestizh-kreslo','alfa-kreslo','richi-stul-box4','oslo-stul-box2','feliks-g','cheri-a-kreslo')}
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

LEAD = {}
def stock(noms, top=6):
    d = defaultdict(int); raw = defaultdict(int)
    for s, v, n, c, e in R:
        if n in noms: d[short(c)] += e; raw[c] += e
    LEAD[tuple(noms)] = max(raw.items(), key=lambda x: x[1])[0] if raw else ''   # ходовое исполнение = вариант с наибольшим остатком на складе
    rs = sorted(d.items(), key=lambda x: -x[1]); tot = sum(d.values())
    t = '<table style="font-size:14px;border-collapse:collapse;margin-top:6px">' + ''.join('<tr><td style="padding:2px 12px 2px 0">%s</td><td style="text-align:right"><b>%s шт.</b></td></tr>' % (P.esc(c), '{:,}'.format(int(q)).replace(',', ' ')) for c, q in rs[:top])
    if len(rs) > top: t += '<tr><td style="padding:2px 12px 2px 0;color:#667">ещё %d вариантов</td><td style="text-align:right"><b>%d шт.</b></td></tr>' % (len(rs) - top, sum(q for _, q in rs[top:]))
    return tot, t + '</table>'
data = [x for x in [(lab, code, noms, pm) + stock(noms) for lab, code, noms, pm in M] if x[4] > 0]
data.sort(key=lambda x: -x[4])
# цена ходового исполнения по базису склада; нет цены — «по запросу» (не выдумываем)
PR = {}
for lab, code, noms, pm, t, tb in data: PR[code] = PB.price_for(PRICE, W, pm[0], LEAD[tuple(noms)]); PR[code]['lead'] = LEAD[tuple(noms)]
def pcell(code):
    p = PR[code]; return 'по запросу' if p['price'] is None else ('от ' if p['kind'] == 'от' else '') + P.rub(p['price'])
tot_all = sum(x[4] for x in data)
fmt = lambda v: '{:,}'.format(int(v)).replace(',', ' ')
ph = (P.card(data[0][1]).get('th') or {}).get('day')
import os; COV = '/home/claude/fabrika/work/prez/hq/cover_%s.png' % W   # 03.12.2026, Т. В.: на обложке — модель с наибольшим остатком склада, в ходовом исполнении, лицом к тексту (gen_cover_int.py)
cont = ' · '.join('%s\u00a0%s' % (n.replace(' ', '\u00a0'), t.replace(' ', '\u00a0')) for n, _, t in CONT)
sl = [P.s_cover(('лежат на складе %s больше месяца — распродажа, %d\u00a0моделей' if SALE else 'стульев и кресел на складе %s — %d\u00a0ходовых моделей') % (WN, len(data)),
                ('Остаток на %s, лежит больше 30 дней. Специальные условия на эти позиции — у менеджера. Отгрузка со склада %s сразу после оплаты. Звоните: %s' if SALE else 'Остаток на %s. Отгрузка со склада %s сразу после оплаты. Звоните: %s') % (DATE, WN, cont),
                ('Распродажа · склад %s · на %s' if SALE else 'Склад %s · на %s') % (WN, DATE), 'ГК «Фабрикант» · fabrikant.su', COV if os.path.exists(COV) else (P.img(ph, '') if ph else PICK['izo-stul-1944805354'][0]), var='cv-red' if SALE else 'cv-dark', big='%s шт.' % fmt(tot_all), full=True)]
half = (len(data) + 1) // 2
sl.append(P.s_text('Склад %s · остаток на %s' % (WN, DATE), 'Что есть на складе %s' % WN, 'Цена ходового исполнения — %s (%s). «По запросу» — цены по базису в прайсе нет. Количество меняется каждый день — точное наличие подтвердит менеджер.' % (PLAB, ('цена базиса I × 1,45, округление вверх до 10 ₽' if W in PB.MARKUP else 'колонка ' + COL)),
                   table=[['Модель', 'шт.', 'цена', 'Модель', 'шт.', 'цена']] + [sum(([d[0], fmt(d[4]), pcell(d[1])] if d else ['', '', ''] for d in pair), []) for pair in [(data[i], data[i + half] if i + half < len(data) else None) for i in range(half)]]))
for lab, code, noms, pm, t, tb in data:
    p = PR[code]; pp = p['price'] is not None
    h = (P.s_model(code, stock='На складе %s на %s: <b>%s шт.</b>%s%s' % (WN, DATE, fmt(t), tb, '' if pp else '<div style="margin-top:8px;font-size:16px"><b>Цена по запросу</b> — уточните у менеджера</div>'),
                        price=(p['price'], ('от · ' if p['kind'] == 'от' else '') + PLAB) if pp else None, show_price=pp, max_specs=6, pick=PICK.get(code)))
    if pp: h = re.sub(r'(<div class="price">.*?</div></div>)', lambda m: m.group(1) + '<div style="font-size:12px;color:#6B7280;margin-top:4px">цена за исполнение: %s</div>' % P.esc(short(p['lead'])), h, count=1, flags=re.S)   # 05.12, Т. В.: исполнение мелко под ценой
    sl.append(h)
sl.append(P.s_text('Как заказать', 'Отгрузка со склада %s сразу после оплаты' % WN,
                   boxes=[(n, d[0].upper() + d[1:] + ' — звоните или пишите в мессенджер', t) for n, d, t in CONT], cols=min(3, max(2, len(CONT))),
                   small='Остаток на %s; количество меняется каждый день — наличие и цену в счёте подтвердит менеджер. Цвет на экране может отличаться от образца.' % DATE))
out = ('Rasprodazha_%s_%s' if SALE else 'Ostatki_%s_%s') % (W, DATE.replace('.', ''))
json.dump({'warehouse': W, 'basis': BAS, 'col': COL, 'date': DATE, 'mode': 'B' if SALE else 'A', 'items': [{'code': c, 'label': l, 'lead': PR[c]['lead'], 'price': PR[c]['price'], 'kind': PR[c]['kind'], 'note': PR[c]['note']} for l, c, _, _, _, _ in data]}, open(P.OUT + '/prices_' + out + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)   # для verify
print(P.build(out, sl), len(sl), tot_all)
