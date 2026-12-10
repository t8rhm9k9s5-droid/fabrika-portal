#!/usr/bin/env python3
"""03.12.2026, Т. В.: «на примере Самбы сделаем презентацию, опубликуй в группе» — остаток Рязани (1С на конец 02.12), без учёта резервов."""
import sys, json, re
sys.path.insert(0, '/home/claude/fabrika/work/prez'); import prez as P
F = json.load(open('REDACTED_B64_46.json'))
def short(c):
    c = re.sub(r'\s+', ' ', c).replace('Кожа иск., ', 'экокожа ').replace('Ткань, ', 'ткань ')
    c = re.sub(r', ТГ, кр\. Альфа\(600\)(\w+), подл\. Самба \w+', r', крестовина \1', c).replace(', ролик ст.', '').replace(', пиастра, PL 600, подл. Самба BL', ', пиастра')
    c = re.sub(r' \(\d{4}\)', '', c).replace(' ,', ',')
    return c
def table(fam, top=6):
    rows = {}
    for n, c, q in F[fam]: rows[short(c)] = rows.get(short(c), 0) + q
    rs = sorted(rows.items(), key=lambda x: -x[1]); tot = sum(rows.values())
    t = '<table style="font-size:14px;border-collapse:collapse;margin-top:6px">' + ''.join(
        '<tr><td style="padding:2px 12px 2px 0">%s</td><td style="text-align:right"><b>%d шт.</b></td></tr>' % (P.esc(c), q) for c, q in rs[:top])
    if len(rs) > top: t += '<tr><td style="padding:2px 12px 2px 0;color:#667">ещё %d вариантов</td><td style="text-align:right"><b>%d шт.</b></td></tr>' % (len(rs) - top, sum(q for _, q in rs[top:]))
    return tot, t + '</table>'
CODE = {'Самба': 'samba-box4-stul', 'Самба М': 'samba-m-box4-stul', 'Самба G М кресло': 'samba-g-m-kreslo', 'Самба G кресло': 'samba-g-kreslo'}
PR = {'Самба': (2810, 'от 2 810 ₽ (каркас AL/BL), хром CH — 3 350 ₽'), 'Самба М': (2810, 'от 2 810 ₽ (AL/BL), хром CH — 3 640 ₽'),
      'Самба G М кресло': (3380, 'от 3 380 ₽'), 'Самба G кресло': (4860, 'от 4 860 ₽')}
total = sum(q for f in F for _, _, q in F[f])
c0 = P.card('samba-box4-stul'); ph = (c0.get('th') or {}).get('day')
sl = [P.s_cover('Самба — %s шт. на складах Рязани' % '{:,}'.format(total).replace(',', ' '),
                'Стулья и кресла Самба в наличии: отгрузка сразу, без ожидания производства. Экокожа DO, каркас хром, алюминий или чёрный.',
                'Декабрь 2026', 'ГК «Фабрикант» · fabrikant.su', P.img(ph, '') if ph else None)]
for fam in ['Самба', 'Самба М', 'Самба G М кресло', 'Самба G кресло']:
    tot, t = table(fam)
    sl.append(P.s_model(CODE[fam], stock='В наличии в Рязани: <b>%d шт.</b>%s' % (tot, t),
                        price=(PR[fam][0], 'колонка I прайс-листа 28.10.2026 (Рязань, Москва), с НДС; ' + PR[fam][1]), max_specs=6))
tb, tt = table('Самба В40'); ts, tst = table('Самба СТ')
sl.append(P.s_text('Ещё в наличии', 'Самба В40 и Самба СТ',
                   'Самба В40 — %d шт., от 2 660 ₽ (AL/BL), хром CH — 3 200 ₽. Самба СТ — %d шт., от 4 180 ₽ (AL/BL), хром CH — 4 720 ₽. Цены — колонка I, с НДС.' % (tb, ts),
                   table=[['Самба В40', 'шт.']] + [[short(c), str(q)] for n, c, q in sorted(F['Самба В40'], key=lambda x: -x[2])[:5]]
                         + [['Самба СТ', 'шт.']] + [[short(c), str(q)] for n, c, q in sorted(F['Самба СТ'], key=lambda x: -x[2])[:3]]))
REG = ['I — Рязань, Москва', 'II — Краснодар, Н. Новгород', 'III — Самара', 'IV — Екатеринбург', 'V — Крым']
PRT = {'Самба, DO CH': (3350, 3600, 3600, 3600, 4690), 'Самба, DO AL/BL': (2810, 2810, 2810, 2810, 3930), 'Самба М, DO CH': (3640, 3950, 3950, 3950, 5100), 'Самба G М, DO': (3380, 3690, 3690, 3690, 4730)}
sl.append(P.s_text('Цены', 'Цена по региону отгрузки', 'Прайс-лист от 28.10.2026, экокожа DO, с НДС, за 1 шт. Стулья — упаковка BOX2/BOX4.',
                   table=[['Колонка прайса'] + list(PRT)] + [[REG[i]] + [P.rub(PRT[k][i]) for k in PRT] for i in range(5)]))
sl.append(P.s_text('Как продавать', 'Отгрузка со склада сразу после оплаты', bullets=[
    'Остаток 1С на конец 02.12.2026, без учёта резервов; перед счётом проверьте свободное количество в 1С.',
    'Больше всего: Самба BOX4, чёрная экокожа №350, орех, хром — 720 шт.; кремовая №122, бук, хром — 193 шт.',
    'Партии для кафе, столовых, офисов: 50–200 шт. одного цвета — уже на складе.',
    'Перемещение в филиал — служебной запиской по правилу 6 пунктов.'],
    small='Цвет на экране может отличаться от образца.'))
print(P.build('Самба_в_наличии_Рязань_декабрь_2026', sl), len(sl))
