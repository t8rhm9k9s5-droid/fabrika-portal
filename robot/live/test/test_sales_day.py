"""30.10.2026, пользователь: «собери отчеты по продажам - отобрази на сайте» → «Свежие продажи из 1С»: ежедневные рассылки 1С
«Продажи в разрезе типов товаров / мощностей производства» → live.ingest_message → state/sales_day.json → sales_rep → sales.bin (sday).
Вложение — как у 1С: строки в xl/SharedStrings.xml (с большой буквы), даты «Дата: ДД.ММ.ГГГГ». Данные — выдуманные."""
import io, json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

def xlsx(head, rows, date='29.10.2026'):
    ss = ['Параметры:', 'Дата: ' + date, head, 'Количество', 'Стоимость'] + [r[0] for r in rows] + ['Итого']
    ix = {s: i for i, s in enumerate(ss)}
    def c(ref, v):
        if isinstance(v, str): return '<c r="%s" t="s"><v>%d</v></c>' % (ref, ix[v])
        return '<c r="%s"><v>%s</v></c>' % (ref, v)
    R = ['<row r="2">%s%s</row>' % (c('A2', 'Параметры:'), c('B2', 'Дата: ' + date)), '<row r="4">%s%s%s</row>' % (c('A4', head), c('D4', 'Количество'), c('E4', 'Стоимость'))]
    for i, (n, q, s) in enumerate(rows, 5): R.append('<row r="%d">%s%s%s</row>' % (i, c('A%d' % i, n), c('D%d' % i, q), c('E%d' % i, s)))
    i = len(rows) + 5; R.append('<row r="%d">%s%s%s</row>' % (i, c('A%d' % i, 'Итого'), c('D%d' % i, sum(r[1] for r in rows)), c('E%d' % i, sum(r[2] for r in rows))))
    NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    b = io.BytesIO(); z = zipfile.ZipFile(b, 'w')
    z.writestr('[Content_Types].xml', '<Types/>')
    z.writestr('xl/SharedStrings.xml', '<sst xmlns="%s">%s</sst>' % (NS, ''.join('<si><t>%s</t></si>' % s for s in ss)))
    z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (NS, ''.join(R)))
    z.close(); return b.getvalue()

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sales_day as SDY
# период 10.2026 закрывается 06.11.2026 00:00 (period_lock). Тест фиксирует часы на 03.11.2026 и пишет замки во временную папку теста
import datetime as _dt
import period_lock as PL                                       # тот же модуль, что у live (sys.modules)
PL._now_fn = lambda: _dt.datetime(2026, 11, 3, 12, 0, tzinfo=PL.MSK)
T = xlsx('Номенклатурная группа', [(' 1. Стулья', 100, 150000.5), (' 2. Кресла', 10, 40000), ('Мягкие части', 3, 720)])
C = xlsx('Группа производства', [('Изо', 60, 90000), ('Самба', 53, 101000.5)])
r = SDY.parse(T)
check(r and r['kind'] == 'types' and r['date'] == '2026-10-29', 'типы товаров: вид и дата отчёта')
check([x[0] for x in r['rows']] == ['Стулья', 'Кресла', 'Мягкие части'], 'номера групп «1.» убраны, порядок как в 1С')
check(r['tot'] == [113.0, 190720.5], 'итог — строка «Итого»')
r2 = SDY.parse(C)
check(r2 and r2['kind'] == 'cap' and len(r2['rows']) == 2, 'мощности производства: вид и строки')
check(SDY.parse(xlsx('Склад', [('Рязань', 1, 1)])) is None, 'чужой отчёт — не продажи за день')

M = MH.make('smtp', 'imap', trap='refused')
os.environ['T14_LOCK_DIR'] = os.path.join(M['T'], 'locked')     # замки закрытия месяца — только во временной папке теста
live = MH.load_live(M)
from email.message import EmailMessage
def mail(subj, fn, data, mid):
    m = EmailMessage(); m['From'] = 'user2@example.org'; m['To'] = 'user1@example.org'; m['Subject'] = subj
    m['Date'] = 'Fri, 30 Oct 2026 14:08:00 +0300'; m['Message-ID'] = mid; m.set_content('Сформированы отчеты:')
    m.add_attachment(data, maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=fn)
    return m.as_bytes()
recv = []
g1 = live.ingest_message(mail('Продажи в разрезе типов товаров от 30.10.2026', 'Продажи по номенклатурным группам.xlsx', T, '<s1@1c>'), recv)
g2 = live.ingest_message(mail('Продажи в разрезе мощностей производства от 30.10.2026', 'Продажи по группам производства.xlsx', C, '<s2@1c>'), recv)
check([g['k'] for g in g1 + g2] == ['sday:types', 'sday:cap'] and all(g['date'] == '2026-10-29' for g in g1 + g2), 'робот: оба письма разобраны, дата — день продаж (29.10)')
sd = json.load(open(os.path.join(M['FL'], 'state', 'sales_day.json'), encoding='utf-8'))
check(sd['days']['2026-10-29']['types']['tot'][1] == 190720.5 and sd['days']['2026-10-29']['cap']['tot'][0] == 113, 'state/sales_day.json: оба вида за 29.10')
live.ingest_message(mail('Продажи в разрезе типов товаров от 30.10.2026', 'Продажи по номенклатурным группам.xlsx', T, '<s1@1c>'), recv)
check(len([x for x in recv if x['k'].startswith('sday:')]) == 2, 'повтор того же письма ничего не задваивает')
sys.path.insert(0, M['C'])
import itm as IT
check(IT.report_like('user2@example.org', 'Продажи в разрезе типов товаров от 30.10.2026', ['Продажи по номенклатурным группам.xlsx']), 'itm/1c@: рассылка о продажах — отчёт (скачивается и разбирается)')
import sales_rep as SR
out = {}
SR.run(M['FL'], json.load(open(os.path.join(M['FL'], 'cfg.json'))), lambda *a: None, live.jload, live.jsave, lambda n, d: out.__setitem__(n, d), live.iso)
check('sales.bin' in out and out['sales.bin'].get('sday', {}).get('days', {}).get('2026-10-29', {}).get('types', {}).get('tot', [0, 0])[1] == 190720.5, 'sales.bin: продажи за день (sday) едут на сайт')
# 30.10.2026: отчёт 1С «Продажи» за месяц по дням (В. В. Сотрудник3, evv@ → 1c@): «Период: Октябрь 2026 г.», «По дням» → группы; сумма, потом количество
def xlsx_month(group, days):
    NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    ss, R = [], []
    def si(t):
        if t not in ss: ss.append(t)
        return ss.index(t)
    def c(ref, v): return ('<c r="%s" t="s"><v>%d</v></c>' % (ref, si(v))) if isinstance(v, str) else '<c r="%s"><v>%s</v></c>' % (ref, v)
    lines = [['Продажи'], ['Период: Октябрь 2026 г.'], ['Группировки строк: По дням (Элементы); Номенклатура.%s (Элементы);' % group],
             ['По дням', 'Сумма продажи в руб.', 'Количество (в базовых единицах)'], ['Номенклатура.' + group]]
    for d, rows in days:
        lines.append([d, sum(r[1] for r in rows), sum(r[2] for r in rows)])
        for r in rows: lines.append(list(r))
    for i, ln in enumerate(lines, 1):
        cols = ['B', 'D', 'E'] if len(ln) == 3 else ['B']
        R.append('<row r="%d">%s</row>' % (i, ''.join(c('%s%d' % (cols[j], i), v) for j, v in enumerate(ln) if v is not None)))
    b = io.BytesIO(); z = zipfile.ZipFile(b, 'w')
    z.writestr('xl/SharedStrings.xml', '<sst xmlns="%s">%s</sst>' % (NS, ''.join('<si><t>%s</t></si>' % t for t in ss)))
    z.writestr('xl/worksheets/sheet1.xml', '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (NS, ''.join(R)))
    z.close(); return b.getvalue()
MT = xlsx_month('Номенклатурная группа', [('01.10.2026', [(' 1. Стулья', 1000000.5, 10), ('Бейсис', 2000, 1)]), ('29.10.2026', [(' 1. Стулья', 5000, 2)]),
                                           ('30.10.2026', [(' 2. Кресла', 7000, 3)])])
mr = SDY.parse_month(MT)
check(mr and mr['kind'] == 'types' and mr['month'] == '2026-10' and sorted(mr['days']) == ['2026-10-01', '2026-10-29', '2026-10-30'], 'отчёт за месяц: вид, месяц, дни')
check(mr['days']['2026-10-01']['rows'] == [['Стулья', 10.0, 1000000.5], ['Бейсис', 1.0, 2000.0]] and mr['days']['2026-10-01']['tot'] == [11.0, 1002000.5], 'за месяц: строки дня (шт, ₽) и итог дня')
check(SDY.parse(MT) is None and SDY.parse_month(T) is None, 'день и месяц не путаются')
def mmail(subj, fn, data, mid):
    m = EmailMessage(); m['From'] = 'user43@example.org'; m['To'] = 'user1@example.org'; m['Subject'] = subj
    m['Date'] = 'Fri, 30 Oct 2026 17:30:00 +0300'; m['Message-ID'] = mid; m.set_content('Вот корректные отчёты')
    m.add_attachment(data, maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=fn)
    return m.as_bytes()
check(IT.report_like('user43@example.org', 'Продажи в разрезе типов товаров за месяц.xlsx', ['Продажи в разрезе типов товаров за месяц2.xlsx']), 'itm/1c@: отчёт Сотрудник3 за месяц — отчёт')
gm = live.ingest_message(mmail('Продажи в разрезе мощностей производства за месяц.xlsx, Продажи в разрезе типов товаров за месяц.xlsx', 'Продажи в разрезе типов товаров за месяц2.xlsx', MT, '<m1@evv>'), recv)
sd = json.load(open(os.path.join(M['FL'], 'state', 'sales_day.json'), encoding='utf-8'))
check([g['k'] for g in gm] == ['smon:types'] and sd['months']['2026-10']['from'] == '2026-10-01', 'робот: отчёт за месяц разобран, месяц отмечен')
check(sd['days']['2026-10-29']['types']['tot'] == [2.0, 5000.0], 'день 29.10 из отчёта за месяц (письмо позже рассылки) заменил рассылку')
mt = SDY.month_total(sd, '2026-10')
check(mt['tot'] == [16.0, 1014000.5] and mt['to'] == '2026-10-30', 'сумма месяца = сумма дней месяца')
out = {}
SR.run(M['FL'], json.load(open(os.path.join(M['FL'], 'cfg.json'))), lambda *a: None, live.jload, live.jsave, lambda n, d: out.__setitem__(n, d), live.iso)
check(out['sales.bin']['sday'].get('months', {}).get('2026-10', {}).get('from') == '2026-10-01', 'sales.bin: месяц (months) едет на сайт')
# 30.10.2026: письма, пришедшие в 1c@ до установки разборщика, лежат в архиве ящика — дочитать их (live.sales_day_backfill)
import hashlib
T2 = xlsx('Номенклатурная группа', [(' 1. Стулья', 7, 7000)], date='28.10.2026')
FL = M['FL']; os.makedirs(os.path.join(FL, 'arch', 'files'), exist_ok=True)
sha = hashlib.sha256(T2).hexdigest()[:24]
open(os.path.join(FL, 'arch', 'files', sha + '.xlsx'), 'wb').write(T2)
idx = os.path.join(FL, 'state', 'arch_index.jsonl')
with open(idx, 'a', encoding='utf-8') as f:
    f.write(json.dumps({'f': 'ящик 1c@', 'u': 5, 't': '2026-10-29T14:08', 's': 'Продажи в разрезе типов товаров от 29.10.2026',
                        'a': [{'n': 'Продажи по номенклатурным группам.xlsx', 'sz': len(T2), 'sha': sha, 'p': 1}]}, ensure_ascii=False) + '\n')
    f.write(json.dumps({'f': 'ящик 1c@', 'u': 6, 't': '2026-10-29T15:00', 's': 'Складские остатки', 'a': []}, ensure_ascii=False) + '\n')
# 03.11.2026: месяц из сборки (code/sales_month_seed.json — настоящий октябрь) в этих проверках не нужен: отключаем, проверяем отдельно в конце
SEED = os.path.join(os.path.dirname(os.path.abspath(live.__file__)), 'sales_month_seed.json')
SEED_REAL = open(SEED, encoding='utf-8').read() if os.path.exists(SEED) else None
if SEED_REAL is not None: os.replace(SEED, SEED + '.off')
r = live.sales_day_backfill()
sd = json.load(open(os.path.join(FL, 'state', 'sales_day.json'), encoding='utf-8'))
check(r['n'] == 1 and sd['days']['2026-10-28']['types']['tot'] == [7.0, 7000.0], 'архив 1c@: письмо до разборщика дочитано (28.10)')
check('2026-10-29' in sd['days'], 'прежние дни на месте')
check(live.sales_day_backfill()['n'] == 0, 'повторный прогон — только новые строки архива, ничего не задваивает')
with open(idx, 'a', encoding='utf-8') as f: f.write('{"s": "Продажи в разрезе — оборванная стро')
check(live.sales_day_backfill()['n'] == 0 and json.load(open(os.path.join(FL, 'state', 'sales_day_bf.json')))['pos'] < os.path.getsize(idx), 'недописанная строка архива — дочитается позже')
# 30.10.2026 ~18:50: прежний разборщик (без «за месяц») уже прошёл архив — позиция в конце, месяца нет; v2 перечитывает архив один раз
shm = hashlib.sha256(MT).hexdigest()[:24]
open(os.path.join(FL, 'arch', 'files', shm + '.xlsx'), 'wb').write(MT)
with open(idx, 'a', encoding='utf-8') as f:
    f.write('\n' + json.dumps({'f': 'ящик 1c@', 'u': 9, 't': '2026-10-30T17:32', 's': 'Fwd: Продажи в разрезе за месяц', 'a': [{'n': 'Продажи за месяц2.xlsx', 'sz': len(MT), 'sha': shm, 'p': 1}]}, ensure_ascii=False) + '\n')
sdj = json.load(open(os.path.join(FL, 'state', 'sales_day.json'), encoding='utf-8')); sdj.pop('months', None); live.jsave('sales_day.json', sdj)
live.jsave('sales_day_bf.json', {'pos': os.path.getsize(idx), 't': '2026-10-30T17:40'})
r = live.sales_day_backfill()
sd = json.load(open(os.path.join(FL, 'state', 'sales_day.json'), encoding='utf-8'))
check(r['n'] >= 1 and '2026-10' in sd.get('months', {}) and json.load(open(os.path.join(FL, 'state', 'sales_day_bf.json')))['v'] == 2, 'v2: архив перечитан один раз — отчёт «за месяц» подобран')
check(sd['days']['2026-10-28']['types']['tot'] == [7.0, 7000.0], 'перечитывание не портит дни')
check(live.sales_day_backfill()['n'] == 0, 'дальше — снова только новые строки')
# 03.11.2026: месяц из сборки — применяется один раз на запись, заменяет дни месяца, повтор ничего не делает
check(SEED_REAL is not None and sum(1 for r in json.loads(SEED_REAL)['recs'] if r.get('month') == '2026-10') == 2, 'месяц 10.2026 из сборки едет пакетом кода (sales_month_seed.json, 2 вида; файл теперь содержит и 11.2026)')
rec = SDY.parse_month(MT); rec['got'] = '2026-11-02T15:52'; rec['src'] = 'тест: месяц из сборки'
json.dump({'recs': [rec]}, open(SEED, 'w', encoding='utf-8'), ensure_ascii=False)
live.sales_day_backfill()
sd = json.load(open(os.path.join(FL, 'state', 'sales_day.json'), encoding='utf-8'))
check(sd.get('seeded', {}).get(rec['month'] + ':' + rec['kind']) == '2026-11-02T15:52' and sd['months'][rec['month']].get('got') == '2026-11-02T15:52', 'месяц из сборки применён, месяц отмечен')
check(all(sd['days'][d][rec['kind']]['tot'] == v['tot'] for d, v in rec['days'].items()), 'дни месяца — из отчёта за месяц')
sd['days'][sorted(rec['days'])[0]][rec['kind']]['tot'] = [99.0, 99.0]; live.jsave('sales_day.json', sd)
live.sales_day_backfill()
sd = json.load(open(os.path.join(FL, 'state', 'sales_day.json'), encoding='utf-8'))
check(sd['days'][sorted(rec['days'])[0]][rec['kind']]['tot'] == [99.0, 99.0], 'повторный прогон: месяц из сборки второй раз не применяется')
os.replace(SEED + '.off', SEED) if os.path.exists(SEED + '.off') else None
# 03.11.2026: ответ Сотрудник3 02.11 15:52 — тема «Ответ: Продажи 1С… и «Реестр рекламаций»», файлы «Продажи в разрезе … за октябрь2.xlsx»
SUBJ = 'Ответ: Продажи 1С: ежедневная сводка за месяц нарастающим итогом и «Реестр рекламаций»'
check(IT.report_like('user43@example.org', SUBJ, ['Продажи в разрезе типов товаров за октябрь2.xlsx']), 'itm/1c@: ответ Сотрудник3 с любой темой — отчёт по имени файла')
check(not IT.report_like('user43@example.org', 'Обед', ['меню.xlsx']), 'itm/1c@: прочие письма Сотрудник3 — не отчёт')
gm = live.ingest_message(mmail(SUBJ, 'Продажи в разрезе типов товаров за октябрь2.xlsx', MT, '<egor-0211@1c>'), [])
check([g['k'] for g in gm] == ['smon:types'] and not os.path.exists(os.path.join(FL, 'state', 'recl_1c.json')), 'файл продаж в письме с «Реестр рекламаций» в теме — продажи, а не реестр рекламаций')
print('test_sales_day: %d проверок — ALL OK' % ok)
