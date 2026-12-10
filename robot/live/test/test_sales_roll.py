"""23.11.2026: 1С «Продажи в течение месяца … (вчера-месяц)» — скользящее окно по дням → sales_day.parse_roll / merge_roll.
Поздние документы 1С правят прошлые дни; дневное письмо за тот же день старше — окно его заменяет. Данные — выдуманные."""
import io, os, sys, zipfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import sales_day as SDY
SDY.PL = None
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

def xlsx(kind_row, days):
    R = [['День', 'Количество', 'Стоимость'], [kind_row, None, None]]
    for d, rows in days:
        R.append([d, sum(r[1] for r in rows), sum(r[2] for r in rows)]); R += [list(r) for r in rows]
    R.append(['Итого', 0, 0])
    ss = sorted({v for r in R for v in r if isinstance(v, str)}); ix = {s: i for i, s in enumerate(ss)}
    NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    def c(ref, v):
        if v is None: return ''
        if isinstance(v, str): return '<c r="%s" t="s"><v>%d</v></c>' % (ref, ix[v])
        return '<c r="%s"><v>%s</v></c>' % (ref, v)
    X = ''.join('<row r="%d">%s</row>' % (i, ''.join(c('%s%d' % ('ABC'[j], i), v) for j, v in enumerate(r))) for i, r in enumerate(R, 1))
    b = io.BytesIO(); z = zipfile.ZipFile(b, 'w')
    z.writestr('[Content_Types].xml', '<Types/>')
    z.writestr('xl/SharedStrings.xml', '<sst xmlns="%s">%s</sst>' % (NS, ''.join('<si><t>%s</t></si>' % s for s in ss)))
    z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (NS, X)); z.close()
    return b.getvalue()

T = xlsx('Номенклатурная группа', [('30.10.2026', [(' 1. Стулья', 5, 500)]), ('02.11.2026', [(' 1. Стулья', 10, 1000), (' 2. Кресла', 2, 800)]), ('03.11.2026', [(' 1. Стулья', 4, 400)])])
C = xlsx('Номенклатура.Вид номенклатуры сбыт', [('02.11.2026', [('Изо', 12, 1800)])])
r = SDY.parse_roll(T)
check(r and r['kind'] == 'types' and r['from'] == '2026-10-30' and r['to'] == '2026-11-03', 'окно: вид «типы», первый и последний день')
check(r['days']['2026-11-02']['rows'] == [['Стулья', 10.0, 1000.0], ['Кресла', 2.0, 800.0]] and r['days']['2026-11-02']['tot'] == [12.0, 1800.0], 'группы дня без номеров «1.», итог дня из строки даты')
check(SDY.parse_roll(C)['kind'] == 'cap', '«Номенклатура.Вид номенклатуры сбыт» → группы производства')
check(SDY.parse(T) is None and SDY.parse_month(T) is None, 'дневной и месячный разборщики окно не берут')
D = {'days': {'2026-11-02': {'types': {'rows': [['Стулья', 3, 300]], 'tot': [3, 300], 'got': '2026-11-03T10:00'}}}}
n = SDY.merge_roll(D, r, '2026-11-23T11:00', 'w.xlsx')
check(n == 3 and D['days']['2026-11-02']['types']['tot'] == [12.0, 1800.0], 'поздний документ 1С: окно заменяет старое дневное письмо')
check('2026-11' in D['months'] and '2026-10' not in D['months'], 'ноябрь покрыт с 1-го — полный месяц; октябрь — нет')
check(SDY._month_total_raw(D, '2026-11')['tot'] == [16.0, 2200.0], 'итог ноября = сумма дней окна')
D['days']['2026-11-03']['types']['got'] = '2026-11-24T10:00'
SDY.merge_roll(D, r, '2026-11-23T11:00', 'w.xlsx')
check(D['days']['2026-11-03']['types']['got'] == '2026-11-24T10:00', 'более позднее письмо за день окно не перетирает')
print('ok', ok)
