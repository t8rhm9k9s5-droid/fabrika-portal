#!/usr/bin/env python3
"""Рассылка «Остатки на складе» (презентация А) — стандарт Т. В. от 03.12.2026: обложка графит + интерьер, модели 3/4 к тексту, склад и дата, мобильные менеджеров склада.
  ROWS=<папка>/rows_A.json python3 deck_ostatki.py <склад> [ДД.ММ.ГГГГ]  → out/Ostatki_<склад>_<дата>.pdf (MODE=sale и rows_B.json — тип Б)
  Дата — из rows_meta.json (снимок, пишет rows_ostatki.py); снимок старше прошлого рабочего дня или ошибка цены — СТОП, PDF нет. DRY=1 — только проверки."""
import sys, json, re, os
from collections import defaultdict
sys.path.insert(0, '/home/claude/fabrika/work/prez'); import prez as P
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import price_basis as PB   # 05.12.2026: цена по базису склада
P.OUT = HERE + '/out'; P.__file__ = HERE + '/prez.py'   # КОПИЯ: PDF/HTML — в out/ рядом, боевой work/prez/out не трогаем
import os
if not os.environ.get('ROWS'): sys.exit('СТОП: не задан ROWS (rows_A.json / rows_B.json от rows_ostatki.py)')
rows = json.load(open(os.environ['ROWS']))   # 04.12: ROWS — свежий отчёт FTP
EXC = ('Склад рекламаций', 'Склад готовой продукции Возвратный брак')
WH = {  # склад: (как назвать, отбор складов 1С, колонка прайса, контакты [(ФИО, должность, мобильный)])
 'ryazan': ('Рязань', lambda s: not s.startswith('Офис') and s != 'Итого' and s not in EXC, 'I',
            [('Сотрудник54 Сотрудник12', 'начальник отдела продаж', '+7 000 000-00-16'), ('Сотрудник11 Сотрудник8', 'директор по развитию', '+7 000 000-00-09, доб. 3019')]),
 'moskva': ('Москва (Денежниково)', lambda s: s == 'Офис продаж Москва Денежниково', 'I',
            [('Сотрудник54 Сотрудник12', 'начальник отдела продаж', '+7 000 000-00-16'), ('Имя8 Сотрудник9', 'менеджер', '+7 000 000-00-17')]),   # 03.12.2026, Т. В.
 'krasnodar': ('Краснодар', lambda s: s == 'Офис продаж Краснодар', 'II',
            [('Сотрудник10 Сотрудник4', 'руководитель сети офисов продаж', '+7 000 000-00-18'), ('Сотрудник61 Сотрудник23', 'менеджер филиала в Краснодаре', '+7 000 000-00-19')]),   # 03.12.2026, Т. В.
 'nn': ('Нижний Новгород', lambda s: s == 'Офис продаж Нижний Новгород', 'II',
            [('Сотрудник58 Сотрудник57', 'руководитель офиса в Нижнем Новгороде', '+7 000 000-00-20'), ('Сотрудник10 Сотрудник4', 'руководитель сети офисов продаж', '+7 000 000-00-18')]),   # 04.12.2026: директор филиала + Сотрудник4
 'samara': ('Самара', lambda s: s == 'Офис продаж Самара', 'III',
            [('Сотрудник60 Сотрудник91', 'менеджер филиала в Самаре', '+7 000 000-00-21'), ('Сотрудник10 Сотрудник4', 'руководитель сети офисов продаж', '+7 000 000-00-18')]),
 'ekb': ('Екатеринбург', lambda s: s == 'Офис продаж Екатеринбург', 'IV',
            [('Сотрудник47 Сотрудник56', 'менеджер в Екатеринбурге', '+7 000 000-00-22'), ('Сотрудник10 Сотрудник4', 'руководитель сети офисов продаж', '+7 000 000-00-18')]),
 'simf': ('Симферополь', lambda s: s == 'Офис продаж Симферополь', 'V',
            [('Сотрудник50 Сотрудник62', 'менеджер офиса в Симферополе', '+7 000 000-00-23'), ('Сотрудник10 Сотрудник4', 'руководитель сети офисов продаж', '+7 000 000-00-18')]),
}
W = sys.argv[1] if len(sys.argv) > 1 else 'ryazan'; WN, WF, COL, CONT = WH[W]
assert COL == PB.BASIS[W][1], 'колонка склада в WH не совпадает с таблицей базисов price_basis.BASIS'
BAS = PB.BASIS[W][0]; PLAB = PB.label(W)
SALE = os.environ.get('MODE') == 'sale'   # 04.12.2026, Т. В.: тип Б — лежит на складе больше месяца (мин. остаток за 30 дней)
# Ревью 10.12.2026 (P4-56, P4-59): дата остатков — из снимка (rows_meta.json рядом с ROWS, пишет rows_ostatki.py), а не «03.12.2026» по умолчанию;
# снимок старше прошлого рабочего дня (производственный календарь) — слайды НЕ собираем.
import ostatki_snap as SNAP
_meta = SNAP.read_meta(os.environ.get('ROWS', ''))
if not _meta: sys.exit('СТОП: рядом с ROWS нет rows_meta.json (дата снимка остатков) — сначала python3 work/prez/rows_ostatki.py <папка>')
_ok, _why = SNAP.check(_meta['snapshot'], os.environ.get('OSTATKI_TODAY_TEST'))
if not _ok: sys.exit('СТОП: ' + _why)
DATE = __import__('datetime').date.fromisoformat(_meta['snapshot']).strftime('%d.%m.%Y')   # остаток 1С на начало этого дня
if len(sys.argv) > 2 and sys.argv[2] != DATE: sys.exit('СТОП: дата в команде %s, а снимок остатков от %s' % (sys.argv[2], DATE))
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
    LEAD[tuple(noms)] = max(raw.items(), key=lambda x: (x[1], x[0]))[0] if raw else ''   # при равном остатке — по названию (не зависит от порядка строк, ревью 10.12)   # ходовое исполнение = вариант с наибольшим остатком на складе
    rs = sorted(d.items(), key=lambda x: -x[1]); tot = sum(d.values())
    t = '<table style="font-size:14px;border-collapse:collapse;margin-top:6px">' + ''.join('<tr><td style="padding:2px 12px 2px 0">%s</td><td style="text-align:right"><b>%s шт.</b></td></tr>' % (P.esc(c), '{:,}'.format(int(q)).replace(',', ' ')) for c, q in rs[:top])
    if len(rs) > top: t += '<tr><td style="padding:2px 12px 2px 0;color:#667">ещё %d вариантов</td><td style="text-align:right"><b>%d шт.</b></td></tr>' % (len(rs) - top, sum(q for _, q in rs[top:]))
    return tot, t + '</table>'
data = [x for x in [(lab, code, noms, pm) + stock(noms) for lab, code, noms, pm in M] if x[4] > 0]
data.sort(key=lambda x: -x[4])
if not data: sys.exit('СТОП: склад %s — ни одной из %d моделей на остатке (отчёт 1С пуст или разобран неверно?) — презентацию не собираю; письмо без этого склада не отправлять, разобраться' % (WN, len(M)))   # P4-59; ревью 10.12 (контроль цен): ошибка, а не тихий пропуск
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
    if pp: h = re.sub(r'(<div class="price">.*?</div></div>)', lambda m: m.group(1) + '<div style="font-size:12px;color:#6B7280;margin-top:4px">%s</div>' % (('цена за исполнение: %s' % P.esc(short(p['lead']))) if p['kind'] != 'от' else 'минимальная цена модели; цену исполнения %s уточнит менеджер' % P.esc(short(p['lead']))), h, count=1, flags=re.S)   # 05.12, Т. В.: исполнение мелко под ценой; ревью 10.12 (P4-59): у цены «от» — своя подпись
    sl.append(h)
sl.append(P.s_text('Как заказать', 'Отгрузка со склада %s сразу после оплаты' % WN,
                   boxes=[(n, d[0].upper() + d[1:] + ' — звоните или пишите в мессенджер', t) for n, d, t in CONT], cols=min(3, max(2, len(CONT))),
                   small='Остаток на %s; количество меняется каждый день — наличие и цену в счёте подтвердит менеджер. Цвет на экране может отличаться от образца.' % DATE))
out = ('Rasprodazha_%s_%s' if SALE else 'Ostatki_%s_%s') % (W, DATE.replace('.', ''))
# Ревью 10.12.2026 (P4-57): цены, которые встанут на слайды, сверяем с прайсом НЕЗАВИСИМЫМ поиском строки (price_check.py) — ошибка = PDF не собираем.
import price_check as PC
CHK = {c: PC.check_item(PRICE, W, pm[0], PR[c]['lead'], PR[c]['price'], PR[c]['kind']) for l, c, _, pm, _, _ in data}
json.dump({'warehouse': W, 'basis': BAS, 'col': COL, 'date': DATE, 'snapshot': _meta['snapshot'], 'mode': 'B' if SALE else 'A', 'items': [{'code': c, 'label': l, 'pmodel': pm[0], 'pmodel_price': PR[c].get('pmodel'), 'lead': PR[c]['lead'], 'price': PR[c]['price'], 'kind': PR[c]['kind'], 'note': PR[c]['note'], 'check': CHK[c]['level'], 'check_msg': CHK[c]['msg']} for l, c, _, pm, _, _ in data]}, open((os.path.dirname(os.path.abspath(os.environ['ROWS'])) if os.environ.get('DRY') == '1' else P.OUT) + '/prices_' + out + '.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)   # для verify_ostatki.py --slides
bad = [(l, CHK[c]['msg']) for l, c, _, _, _, _ in data if CHK[c]['level'] == 'error']
if bad:
    for l, m in bad: print('ОШИБКА ЦЕНЫ · %s · %s: %s' % (WN, l, m))
    sys.exit('СТОП: %d ошибок цены — презентацию %s не собираю, разобраться (prices_%s.json)' % (len(bad), out, out))
if os.environ.get('DRY') == '1': print('DRY: цены проверены, PDF не собираю', out, len(sl), tot_all); sys.exit(0)
print(P.build(out, sl), len(sl), tot_all)
