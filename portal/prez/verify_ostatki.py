#!/usr/bin/env python3
"""Сверка цен по базису перед сборкой презентаций «Остатки» (шаг в tasks/ostatki_dasha.md).
  python3 verify.py <rows.json> [A|B] [склад ...]   → отчёт на stdout + verify_report.json; код выхода 1 — есть ОШИБКИ (сборку не делать), 0 — можно (предупреждения идут в отчёт).
Проверяет для каждой позиции склада (модель, ходовое исполнение = вариант с макс. остатком):
 ОШИБКА (Крым = колонка I × 1,45, вверх до 10 ₽): колонка склада в deck_ostatki.WH ≠ таблице базисов; цена 0/отрицательная; цена не из колонки базиса склада (контроль пересчётом).
 ПРЕДУПРЕЖДЕНИЕ: цена в прайсе не найдена («цена по запросу»); исполнение не опознано (дана «от»); цена базиса = цене соседнего базиса в строке прайса;
 пара складов с одним базисом (Рязань/Москва — I, Краснодар/Н.Имя3 — II): цены совпадают по легенде — это не ошибка, но отмечается."""
import sys, os, json, re
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import price_basis as PB
src = open(HERE + '/deck_ostatki.py', encoding='utf-8').read()
WHCOL = dict(re.findall(r"^ '(\w+)': \('[^']+', lambda s: .*?, '(I|II|III|IV|V)',", src, re.M))
rows_f = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else 'A'; whs = sys.argv[3:] or list(PB.BASIS)
rows = json.load(open(rows_f)); price = PB.load()
# отбор складов и модели — из deck_ostatki (берём тот же код через exec только определений WH/M, без сборки)
ns = {}; head = src.split("W = sys.argv")[0]
head = head.split("rows = json.load")[0] + "\nrows=[]\n" + head.split("EXC =", 1)[1].join(["EXC =", ""]) if False else None
EXC = ('Склад рекламаций', 'Склад готовой продукции Возвратный брак')
WFILT = {'ryazan': lambda s: not s.startswith('Имя2') and s != 'Итого' and s not in EXC}
for w, name in {'moskva': 'Москва Денежниково', 'krasnodar': 'Краснодар', 'nn': 'Сотрудник8 Имя3', 'samara': 'Самара', 'ekb': 'Екатеринбург', 'simf': 'Симферополь'}.items():
    WFILT[w] = (lambda n: lambda s: s == 'Имя2 продаж ' + n)(name)
M = eval('[' + src.split('M = [', 1)[1].split('\n]\n', 1)[0].split('\n', 1)[1] + ']')   # (подпись, карточка, номенклатура 1С, модели прайса)
errors, warns, info, report = [], [], [], {}
for w in whs:
    city, col = PB.BASIS[w]
    if WHCOL.get(w) != col: errors.append('%s: колонка в deck_ostatki.WH = %s, по таблице базисов = %s' % (w, WHCOL.get(w), col))
    R = [(s.strip(), re.sub(r'\s+', ' ', n).strip(), c or '', e) for s, v, n, c, e in rows if s and WFILT[w](s.strip()) and e > 0]
    items = []
    for lab, code, noms, pm in M:
        raw = defaultdict(int)
        for s, n, c, e in R:
            if n in noms: raw[c] += e
        if not raw: continue
        lead = max(raw.items(), key=lambda x: x[1])[0]; tot = sum(raw.values())
        r = PB.price_for(price, w, pm[0], lead); it = dict(model=lab, qty=tot, lead=lead, price=r['price'], kind=r['kind'], note=r['note'])
        if r['price'] is None: warns.append('%s · %s: нет цены базиса %s → «цена по запросу» (%s)' % (w, lab, col, r['note']))
        else:
            if r['price'] <= 0: errors.append('%s · %s: цена ≤ 0' % (w, lab))
            row = r['row']
            exp = PB.crimea(row['pr'][PB.MARKUP[w][0]]) if w in PB.MARKUP else row['pr'].get(col)
            if exp != r['price']: errors.append('%s · %s: цена %s не из колонки %s' % (w, lab, r['price'], col))
            if r['kind'] == 'от': warns.append('%s · %s: %s (цена «от %s»)' % (w, lab, r['note'], r['price']))
            nb = [] if w in PB.MARKUP else PB.neighbours(row, col)   # Крым — расчётная цена I×1,45
            if nb: warns.append('%s · %s: цена базиса %s (%s ₽) совпадает с базисом %s в прайсе (строка %s, лист «%s») — вопрос к ПЭО' % (w, lab, col, int(r['price']), '/'.join(nb), row['row'], row['sheet']))
            it['same_as_neighbour'] = nb
        it['rowkey'] = (row['sheet'], row['row']) if r['price'] else None
        items.append(it)
    report[w] = dict(basis=city, col=col, items=items)
# одинаковые цены у складов разных базисов (не должно быть) и одного базиса (по легенде допустимо)
byp = defaultdict(dict)
for w, d in report.items():
    for it in d['items']: byp[(it['model'], it.get('rowkey'))][w] = (d['col'], it['price'])   # сравниваем склады только по ОДНОЙ и той же строке прайса
for (m, rk), ws in byp.items():
    if rk is None: continue
    for a in ws:
        for b in ws:
            if a < b and ws[a][1] and ws[a][1] == ws[b][1]:
                (warns if ws[a][0] != ws[b][0] else info).append('%s: склады %s и %s — одна цена %s ₽ (%s)' % (m, a, b, int(ws[a][1]), 'базисы %s и %s разные — быть не должно' % (ws[a][0], ws[b][0]) if ws[a][0] != ws[b][0] else 'один базис %s, по легенде допустимо' % ws[a][0]))
n = sum(len(d['items']) for d in report.values()); nq = sum(1 for d in report.values() for i in d['items'] if i['price'] is None); nf = sum(1 for d in report.values() for i in d['items'] if i['kind'] == 'от')
print('СВЕРКА ЦЕН ПО БАЗИСУ · тип %s · %s · прайс от %s · позиций %d · по запросу %d · «от» (исполнение не опознано) %d' % (mode, os.path.basename(rows_f), PB.PRICE_DATE, n, nq, nf))
print('ОШИБОК %d · предупреждений %d · справка %d' % (len(errors), len(warns), len(info)))
for t, L in (('ОШИБКА', errors), ('ПРЕДУПР.', warns), ('СПРАВКА', info)):
    for x in L: print(' %s: %s' % (t, x))
json.dump(dict(mode=mode, rows=rows_f, errors=errors, warnings=warns, info=info, report=report), open(HERE + '/verify_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
sys.exit(1 if errors else 0)
