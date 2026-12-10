"""03.11.2026, Т. В. Сотрудник20: «Динамика складов показана абсолютно неверно на схеме. Возьми отчет от Сотрудник7, используй его как базу.
То есть движение по складу в разрезе филиалов то же самое. Склады брака тоже можно указать уже внутри отчета. На главной плашке…
общее количество согласно того отчета.» Отчёт 1С «Товары на складах» («Запасы ГП»): live.ingest_message → stock_mv.py →
state/stock_mv.json → st/smv.bin (подробно) и st/smvs.bin (коротко, для главной). Форма — как у отчёта Сотрудник7 02.11; данные — выдуманные."""
import io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)


def report(period, rows, total):
    """xlsx в форме 1С «Товары на складах»: шапка, строка «Характеристика номенклатуры», строки с уровнями структуры 0…3, «Итог»"""
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active
    head = ['Товары на складах', 'Период: ' + period, 'Показатели: Количество (в базовых единицах)(Начальный остаток, Приход, Расход, Конечный остаток);',
            'Группировки строк: Склад (Элементы); Номенклатура.Вид номенклатуры сбыт (Элементы); Номенклатура (Элементы); Характеристика номенклатуры (Элементы);',
            'Отборы: …', 'Дополнительные поля: …', '', 'Склад', 'Номенклатура.Вид номенклатуры сбыт', 'Номенклатура, Базовая единица измерения', 'Характеристика номенклатуры', '']
    for i, h in enumerate(head, 1):
        if h: ws.cell(i, 2, h)
    r = len(head) + 1
    for lvl, name, v in rows:
        ws.cell(r, 2, name)
        for k, x in enumerate(v): ws.cell(r, 3 + k, x if x else None)
        if lvl: ws.row_dimensions[r].outline_level = lvl
        r += 1
    ws.cell(r, 2, 'Итог')
    for k, x in enumerate(total): ws.cell(r, 3 + k, x)
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def wh(name, v, model='Изо стул', char='Ткань серая'):
    return [(0, name, v), (1, 'Изо', v), (2, model + ', шт', v), (3, char, v)]


NOV = report('Ноябрь 2026 г.',
             wh('Склад готовой продукции (стулья )', [100, 50, 30, 120]) + wh('Склад рекламаций', [10, 2, 1, 11]) +
             wh('Офис продаж Самара', [40, 5, 15, 30]) + wh('Офис продаж Самара Рекламации', [3, 1, 0, 4]) + wh('Офис продаж Самара ВЫСТАВКА', [2, 0, 0, 2]) +
             wh('Офис продаж Симферополь БРАК', [5, 0, 1, 4]) + wh('Офис продаж Симферополь', [60, 10, 5, 65]),
             [220, 68, 52, 236])
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import stock_mv as SMV
check(SMV.is_mv('Запасы ГП 01_30.10.2026.xlsx') and SMV.is_mv('отчет.xlsx', 'Октябрь 2026 Запасы ГП') and SMV.is_mv('Товары на складах.xlsx'), 'имя файла или тема «Запасы ГП» / «Товары на складах»')
check(not SMV.is_mv('Продажи в разрезе типов товаров.xlsx', 'Продажи') and not SMV.is_mv('Запасы ГП.pdf'), 'другие рассылки и не xlsx — мимо')
J = SMV.parse(NOV, 'Запасы ГП.xlsx', '2026-11-03')
check(J['m'] == '2026-11' and J['from'] == '2026-11-01' and J['to'] == '2026-11-02', 'период «Ноябрь 2026» в письме 03.11 — с 1-го по вчера')
check(J['tot'] == [220, 68, 52, 236] and J['nw'] == 7, 'итог — как строка «Итог» 1С, 7 складов')
check([g['n'] for g in J['g']] == ['Рязань', 'ОП Симферополь', 'ОП Самара'], 'филиалы по конечному остатку: больше — выше')
R = J['g'][0]
check(R['v'] == [110, 52, 31, 131] and R['b'] == [10, 2, 1, 11] and R['nb'] == 1, 'Рязань: склады готовой продукции и склад рекламаций; брак внутри филиала')
check([(w['l'], w['k']) for w in J['g'][2]['w']] == [('Основной склад', ''), ('Рекламации', 'brak'), ('Выставка', 'vyst')], 'ОП Самара: основной, рекламации (брак), выставка')
check([w['l'] for w in J['g'][1]['w']] == ['Основной склад', 'Брак'] and J['g'][1]['b'][3] == 4, 'ОП Симферополь: «БРАК» — склад брака филиала')
check(J['brak'] == [18, 3, 2, 19] and J['nbrak'] == 3, 'брак и рекламации всего — 3 склада')
check(J['g'][0]['w'][0]['n'] == 'Склад готовой продукции (стулья)', 'лишние пробелы в названиях 1С убраны')
check(SMV.parse(report('01.11.2026 - 02.11.2026', wh('Офис продаж Самара', [1, 1, 0, 2]), [1, 1, 0, 2]), 'x.xlsx')['to'] == '2026-11-02', 'период датами — «по» из отчёта')
check(SMV.parse(report('Октябрь 2026 г.', wh('Офис продаж Самара', [1, 1, 0, 2]), [1, 1, 0, 2]), 'Запасы ГП 01_30.10.2026.xlsx', '2026-11-02')['to'] == '2026-10-30',
      'имя «Запасы ГП 01_30.10.2026» — остаток на 30.10 (как у Сотрудник7)')
try: SMV.parse(report('Ноябрь 2026 г.', wh('Офис продаж Самара', [1, 1, 0, 5]), [1, 1, 0, 5]), 'x.xlsx'); bad = False
except ValueError: bad = True
check(bad, 'строка не сходится (начало + приход − расход ≠ конец) — отчёт не принимается')
import openpyxl
_wb = openpyxl.Workbook(); _wb.active.append(['Склад', 'Остаток']); _b = io.BytesIO(); _wb.save(_b)
check(SMV.parse(_b.getvalue(), 'Запасы ГП.xlsx') is None, 'чужая таблица с похожим именем — не отчёт')


def report2(rows, total):
    """06.11.2026: рассылка 1С «Товары на складах за месяц вчерашним днём … claude.xlsx» — без заголовка и «Периода»; имена — A, числа — E…H, «Итого»"""
    wb = openpyxl.Workbook(); ws = wb.active
    ws.cell(2, 1, 'Отбор:'); ws.cell(2, 2, 'Склад В списке "…"'); ws.row_dimensions[2].outline_level = 1
    for k, h in enumerate(['Количество Начальный остаток', 'Количество Приход', 'Количество Расход', 'Количество Конечный остаток']): ws.cell(4, 5 + k, h)
    ws.cell(4, 1, 'Склад'); ws.cell(5, 1, 'Номенклатура.Вид номенклатуры сбыт'); ws.cell(6, 1, 'Номенклатура'); ws.cell(7, 1, 'Характеристика номенклатуры')
    r = 8
    for lvl, name, v in rows:
        if name: ws.cell(r, 1, name)
        for k, x in enumerate(v): ws.cell(r, 5 + k, x if x else None)
        if lvl: ws.row_dimensions[r].outline_level = lvl
        r += 1
    ws.cell(r, 1, 'Итого')
    for k, x in enumerate(total): ws.cell(r, 5 + k, x)
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def wh2(name, v, mat=None):
    out = [(0, name, [v[k] + (mat[k] if mat else 0) for k in range(4)]), (1, 'Изо', v), (2, 'Изо стул', v), (3, 'Ткань серая', v)]
    if mat: out += [(1, 'Материалы', mat), (2, 'Ткань рулон', mat), (3, '', mat)]
    return out


N2 = report2(wh2('Офис продаж Екатеринбург', [10, 0, 2, 8], mat=[100, 0, 0, 100]) + wh2('Склад готовой продукции (стулья )', [50, 5, 10, 45]),
             [160, 5, 12, 153])
J2 = SMV.parse(N2, 'Товары на складах за месяц вчерашним днём claude.xlsx', '2026-11-06')
check(J2 and J2['m'] == '2026-11' and J2['from'] == '2026-11-01' and J2['to'] == '2026-11-05', 'новая рассылка 1С: период — с 1-го по день перед письмом')
check(J2['tot'] == [60, 5, 12, 53] and J2['g'][0]['n'] == 'Рязань' and J2['g'][1]['v'] == [10, 0, 2, 8], 'вид «Материалы» не считается — ни в складе, ни в итоге')
check(all(t['n'] != 'Материалы' for g in J2['g'] for w in g['w'] for t in w['t']), 'строк «Материалы» в данных нет')
N3 = report2(wh2('Денежниково склад материалов', [500, 0, 0, 500]) + wh2('Офис продаж Самара', [5, 0, 1, 4]), [505, 0, 1, 504])
check(SMV.parse(N3, 'Товары на складах за месяц вчерашним днём .xlsx', '2026-11-06') is None, 'отчёт со складом материалов — не остатки ГП, не берётся')

if not os.path.exists(MH.PACKER): MH.PACKER = os.path.join(os.path.dirname(os.path.dirname(MH.PACKER)), 'drive_pack.py')   # упаковщик — app_build/drive_pack.py
M = MH.make('1c', '1c', cfg={'mail_1c': 'user1@example.org'})
live = MH.load_live(M)
from email.message import EmailMessage
def mail(fn, data, mid, date, subj='Запасы ГП от 03.11.2026', frm='user2@example.org'):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user1@example.org'; m['Subject'] = subj
    m['Date'] = date; m['Message-ID'] = mid; m.set_content('Сформированы отчеты')
    m.add_attachment(data, maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=fn)
    return m.as_bytes()
recv = []
g = live.ingest_message(mail('Товары на складах.xlsx', NOV, '<s1@1c>', 'Tue, 03 Nov 2026 08:00:00 +0300'), recv)
check([x['k'] for x in g] == ['smv'] and g[0]['date'] == '2026-11-02', 'робот: рассылка 1С разобрана, остаток — на 02.11')
S = lambda n: json.load(open(os.path.join(M['FL'], 'state', n), encoding='utf-8'))
st = S('stock_mv.json')
check(sorted(st['months']) == ['2026-11'] and sorted(st['days']) == ['2026-11-02'] and st['days']['2026-11-02']['tot'][3] == 236, 'state/stock_mv.json: месяц подробно, итог по дню')
OLD = report('Ноябрь 2026 г.', wh('Офис продаж Самара', [1, 1, 0, 2]), [1, 1, 0, 2])
live.ingest_message(mail('Товары на складах.xlsx', OLD, '<s0@1c>', 'Mon, 02 Nov 2026 08:00:00 +0300', 'Запасы ГП от 02.11.2026'), recv)
st = S('stock_mv.json')
check(st['months']['2026-11']['tot'][3] == 236 and sorted(st['days']) == ['2026-11-01', '2026-11-02'], 'отчёт старее не заменяет месяц, но день 01.11 записан')
check('1c@' not in json.dumps(st, ensure_ascii=False), 'в данных нет пометок о почте')
sys.path.insert(0, M['C'])
import itm as IT
check(IT.report_like('user2@example.org', 'Запасы ГП от 03.11.2026', ['Товары на складах.xlsx']) and IT.report_like('user44@example.org', 'Октябрь 2026 Запасы ГП', ['Запасы ГП 01_30.10.2026.xlsx']),
      '1c@/itm@: рассылка 1С и письмо Сотрудник7 — отчёт для разбора')
check(not IT.report_like('user174@example.org', 'Запасы ГП', ['Запасы ГП.xlsx']) and not IT.report_like('user2@example.org', 'Запасы ГП', ['фото.jpg']), 'чужой отправитель или без таблицы — нет')
R = SMV.publish_all(live.jload, live.jsave, live.publish, lambda bn: os.path.exists(os.path.join(M['SITE'], 'st', bn)))
check(R == ['smv.bin', 'smvs.bin'], 'st/smv.bin и st/smvs.bin опубликованы')
b = MH.unseal(open(os.path.join(M['SITE'], 'st', 'smv.bin')).read(), bytes.fromhex(MH.KL))
s = MH.unseal(open(os.path.join(M['SITE'], 'st', 'smvs.bin')).read(), bytes.fromhex(MH.KL))
check(b and b['months'][0]['m'] == '2026-11' and b['months'][0]['g'][0]['w'][0]['t'][0]['m'][0]['c'], 'smv.bin — ключом сайта, подробно до характеристик')
check(s and s['last']['tot'][3] == 236 and s['last']['brak'][3] == 19 and s['last']['g'][0] == ['Рязань', 110, 52, 31, 131] and len(s['days']) == 2, 'smvs.bin — итог для главной, филиалы, дни')
check(SMV.publish_all(live.jload, live.jsave, live.publish, lambda bn: True) == [], 'без нового отчёта — не переписывается')
check('Самара' not in open(os.path.join(M['SITE'], 'st', 'smv.bin'), encoding='utf-8', errors='ignore').read(), 'на сайте — без открытого текста')
print('OK', ok)
