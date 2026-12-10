#!/usr/bin/env python3
"""Сверка цен по базису перед сборкой презентаций «Остатки» (шаг в tasks/ostatki_dasha.md).
  python3 verify_ostatki.py <rows.json> [A|B] [склад ...]   → до сборки: отчёт на stdout + verify_report.json; код выхода 1 — есть ОШИБКИ (сборку не делать), 0 — можно (предупреждения идут в отчёт).
  python3 verify_ostatki.py --slides <ДДММГГГГ | prices_*.json ...>  → после сборки, ПЕРЕД ОТПРАВКОЙ: цены со слайдов (out/prices_*.json) против прайса; код 1 — не отправлять.
Ревью 10.12.2026 (P4-57): «ожидаемая» цена раньше читалась из той же строки прайса, что вернул проверяемый код, — проверка всегда отвечала «ошибок нет».
Теперь строку прайса заново ищет независимый модуль price_check.py (свой разбор исполнения, все поля строки должны совпасть) + границы правдоподобия цены.
Проверяет для каждой позиции склада (модель, ходовое исполнение = вариант с макс. остатком):
 ОШИБКА (Крым = колонка I × 1,45, вверх до 10 ₽): колонка склада в deck_ostatki.WH ≠ таблице базисов; цена 0/отрицательная; цена не из колонки базиса склада (контроль пересчётом).
 ПРЕДУПРЕЖДЕНИЕ: цена в прайсе не найдена («цена по запросу»); исполнение не опознано (дана «от»); цена базиса = цене соседнего базиса в строке прайса;
 пара складов с одним базисом (Рязань/Москва — I, Краснодар/Н.Новгород — II): цены совпадают по легенде — это не ошибка, но отмечается."""
import sys, os, json, re
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import price_basis as PB
import price_check as PC   # независимый поиск строки прайса (P4-57)
src = open(HERE + '/deck_ostatki.py', encoding='utf-8').read()
M = eval('[' + src.split('M = [', 1)[1].split('\n]\n', 1)[0].split('\n', 1)[1] + ']')   # (подпись, карточка, номенклатура 1С, модели прайса)
PMODEL = {lab: pm[0] for lab, code, noms, pm in M}


def check_slides(files):
    """Цены, которые реально стоят на слайдах (prices_*.json пишет deck_ostatki.py), — против прайса, независимым поиском строки."""
    import glob
    price = PB.load(); errs, warns, n, rep = [], [], 0, []
    for f in files:
        d = json.load(open(f, encoding='utf-8')); w = d['warehouse']; tag = os.path.basename(f)[7:-5]
        if not d.get('items'): errs.append('%s: на слайдах ни одной модели — склад пуст или отчёт 1С разобран неверно' % tag)   # ревью 10.12
        if d.get('col') != PC.BASIS_COL.get(w): errs.append('%s: колонка на слайде %s, по базису склада %s' % (tag, d.get('col'), PC.BASIS_COL.get(w)))
        for it in d['items']:
            n += 1; pm = it.get('pmodel') or PMODEL.get(it['label'])
            r = PC.check_item(price, w, pm, it['lead'], it['price'], it['kind'])
            rep.append(dict(file=tag, warehouse=w, model=it['label'], lead=it['lead'], slide=it['price'], kind=it['kind'], expected=r['expected'], rows=r['rows'], level=r['level'], msg=r['msg']))
            if r['level'] == 'error': errs.append('%s · %s: %s' % (tag, it['label'], r['msg']))
            elif r['level'] == 'warn': warns.append('%s · %s: %s' % (tag, it['label'], r['msg']))
    print('СВЕРКА ЦЕН СО СЛАЙДОВ · файлов %d · позиций %d · прайс от %s' % (len(files), n, PB.PRICE_DATE))
    print('ОШИБОК %d · предупреждений %d' % (len(errs), len(warns)))
    for t, L in (('ОШИБКА', errs), ('ПРЕДУПР.', warns)):
        for x in L: print(' %s: %s' % (t, x))
    json.dump(dict(mode='slides', files=files, errors=errs, warnings=warns, items=rep), open(HERE + '/verify_slides_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 1 if errs or not files else 0


if len(sys.argv) > 1 and sys.argv[1] == '--slides':
    import glob
    args = sys.argv[2:]
    files = [a for a in args if a.endswith('.json')] + [f for a in args if not a.endswith('.json') for f in sorted(glob.glob(HERE + '/out/prices_*_%s.json' % a))]
    if not files: print('нет файлов цен со слайдов для: %s' % ' '.join(args))
    rc = check_slides(files)
    # ревью 10.12: по дате — должны быть все 7 складов × (Остатки, Распродажа); пропавший склад = письмо ушло бы без него
    miss = ['%s_%s_%s' % (t, w, a) for a in args if not a.endswith('.json') for t in ('Ostatki', 'Rasprodazha') for w in PC.BASIS_COL
            if not os.path.exists(HERE + '/out/prices_%s_%s_%s.json' % (t, w, a))]
    for m in miss: print(' ОШИБКА: нет слайдов %s — склад пропал из рассылки' % m)
    sys.exit(1 if rc or miss else 0)
WHCOL = dict(re.findall(r"^ '(\w+)': \('[^']+', lambda s: .*?, '(I|II|III|IV|V)',", src, re.M))
rows_f = sys.argv[1]; mode = sys.argv[2] if len(sys.argv) > 2 else 'A'; whs = sys.argv[3:] or list(PB.BASIS)
rows = json.load(open(rows_f)); price = PB.load()
# отбор складов и модели — из deck_ostatki (берём тот же код через exec только определений WH/M, без сборки)
EXC = ('Склад рекламаций', 'Склад готовой продукции Возвратный брак')
WFILT = {'ryazan': lambda s: not s.startswith('Офис') and s != 'Итого' and s not in EXC}
for w, name in {'moskva': 'Москва Денежниково', 'krasnodar': 'Краснодар', 'nn': 'Нижний Новгород', 'samara': 'Самара', 'ekb': 'Екатеринбург', 'simf': 'Симферополь'}.items():
    WFILT[w] = (lambda n: lambda s: s == 'Офис продаж ' + n)(name)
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
        lead = max(raw.items(), key=lambda x: (x[1], x[0]))[0]; tot = sum(raw.values())
        r = PB.price_for(price, w, pm[0], lead); it = dict(model=lab, qty=tot, lead=lead, price=r['price'], kind=r['kind'], note=r['note'])
        if r['price'] is None:
            c = PC.check_item(price, w, pm[0], lead, None, r['kind'])
            if c['level'] == 'error': errors.append('%s · %s: %s' % (w, lab, c['msg']))   # ревью 10.12: пустая цена при цене в прайсе — ошибка
            elif c['level'] != 'ok': warns.append('%s · %s: %s' % (w, lab, c['msg']))
        if r['price'] is None: warns.append('%s · %s: нет цены базиса %s → «цена по запросу» (%s)' % (w, lab, col, r['note']))
        else:
            if r['price'] <= 0: errors.append('%s · %s: цена ≤ 0' % (w, lab))
            row = r['row']
            c = PC.check_item(price, w, pm[0], lead, r['price'], r['kind'])   # строку прайса ищет заново независимый модуль, не берём row из проверяемого кода
            if c['level'] == 'error': errors.append('%s · %s: %s' % (w, lab, c['msg']))
            if r['kind'] == 'от': warns.append('%s · %s: %s (цена «от %s»)' % (w, lab, r['note'], r['price']))
            nb = [] if w in PB.MARKUP else PB.neighbours(row, col)   # Крым — расчётная цена I×1,45
            if nb: warns.append('%s · %s: цена базиса %s (%s ₽) совпадает с базисом %s в прайсе (строка %s, лист «%s») — вопрос к ПЭО' % (w, lab, col, int(r['price']), '/'.join(nb), row['row'], row['sheet']))
            it['same_as_neighbour'] = nb
        it['rowkey'] = (row['sheet'], row['row']) if r['price'] else None
        items.append(it)
    report[w] = dict(basis=city, col=col, items=items)
    if not items: errors.append('%s: на складе не нашлось ни одной модели презентации — отчёт 1С пуст или разобран неверно; без этого склада письмо не отправлять' % w)   # ревью 10.12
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
