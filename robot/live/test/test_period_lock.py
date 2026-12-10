"""02.11.2026, пользователь: «данные забираем из 1С до 5 числа за предыдущий месяц… окончательно, изменению не подлежит; даже если в 1С
идёт корректировка, мы эти данные не принимаем». Проверка period_lock.py и закрытия месяца в sales_day.py. Данные — выдуманные."""
import datetime, json, os, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
os.environ['T14_LOCK_DIR'] = tempfile.mkdtemp(prefix='lock_')
import period_lock as PL
import sales_day as SDY
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
MSK = PL.MSK
def at(y, mo, d, h=12, mi=0): PL._now_fn = lambda: datetime.datetime(y, mo, d, h, mi, tzinfo=MSK)
def journal():
    p = os.path.join(PL.base(), 'journal.jsonl')
    return [json.loads(x) for x in open(p, encoding='utf-8')] if os.path.exists(p) else []

# --- срок закрытия
check(PL.lock_at('2026-10') == datetime.datetime(2026, 11, 6, 0, 0, tzinfo=MSK), 'октябрь закрывается в конце дня 05.11 (06.11 00:00 МСК)')
check(PL.lock_at('2026-12') == datetime.datetime(2027, 1, 6, 0, 0, tzinfo=MSK), 'декабрь — в конце 05.01 следующего года')
at(2026, 11, 5, 23, 59); check(not PL.is_locked('2026-10'), '05.11 23:59 — октябрь ещё принимаем')
at(2026, 11, 6, 0, 0); check(PL.is_locked('2026-10'), '06.11 00:00 — октябрь закрыт')
check(not PL.is_locked('2026-11'), 'текущий месяц открыт')
check(not PL.is_locked('мусор') and not PL.is_locked(None), 'не месяц — не закрыт')

# --- hold: первое закрытие и поздняя правка
at(2026, 11, 6, 9)
h = PL.hold('pdo', {'2026-10': {'f': 100}, '2026-11': {'f': 5}}, 'тест')
check(h['2026-10'] == {'f': 100} and PL.get('pdo', '2026-10') == {'f': 100}, 'закрытый месяц заморожен как есть')
check(h['2026-11'] == {'f': 5} and PL.get('pdo', '2026-11') is None, 'открытый месяц не трогаем')
h2 = PL.hold('pdo', {'2026-10': {'f': 130}}, 'поздний отчёт')
check(h2['2026-10'] == {'f': 100}, 'поздняя правка за закрытый месяц не применяется')
h3 = PL.hold('pdo', {'2026-10': {'f': 130}}, 'поздний отчёт')
J = journal()
check([j['act'] for j in J if j['ds'] == 'pdo'] == ['frozen', 'rejected'], 'в реестре: закрыт и одна запись об отклонении (повтор не дублируется)')
check(PL.freeze('pdo', '2026-10', {'f': 999}) == {'f': 100}, 'снимок второй раз не перезаписывается')

# --- hold_days: служебные ключи
d = PL.hold_days('stock', {'_bf2026-10': 1, '2026-10-30': {'w': 1}, '2026-10-31': {'w': 2}, '2026-11-02': {'w': 3}})
check(d['_bf2026-10'] == 1 and d['2026-10-31'] == {'w': 2} and d['2026-11-02'] == {'w': 3}, 'остатки: служебные ключи и открытый месяц на месте')
d2 = PL.hold_days('stock', {'2026-10-30': {'w': 77}, '2026-11-02': {'w': 3}})
check(d2['2026-10-30'] == {'w': 1} and d2['2026-10-31'] == {'w': 2}, 'остатки закрытого месяца — из снимка')

# --- продажи: до и после закрытия
at(2026, 11, 3, 10)
D = {}
r = {'kind': 'types', 'date': '2026-10-31', 'rows': [['Стулья', 10, 1000]], 'tot': [10, 1000]}
check(SDY.merge(D, r, '2026-11-01T10:00', 'a.xlsx'), '03.11: продажи за 31.10 принимаем')
SDY.merge_month(D, {'kind': 'types', 'month': '2026-10', 'days': {'2026-10-30': {'rows': [['Стулья', 5, 500]], 'tot': [5, 500]}, '2026-10-31': {'rows': [['Стулья', 10, 1000]], 'tot': [10, 1000]}}}, '2026-11-03T10:00', 'm.xlsx')
check(SDY.month_total(D, '2026-10')['tot'] == [15, 1500], 'итог октября по отчёту «за месяц»')
check(SDY.lock(D) == [], 'до срока ничего не закрыто')
at(2026, 11, 6, 0, 10)
check(SDY.lock(D, 'плановое') == ['2026-10'], '06.11: октябрь закрыт')
r2 = dict(r, rows=[['Стулья', 99, 9900]], tot=[99, 9900])
check(not SDY.merge(D, r2, '2026-11-06T10:00', 'late.xlsx'), 'корректировка 1С за 31.10 после закрытия не принимается')
check(SDY.merge_month(D, {'kind': 'types', 'month': '2026-10', 'days': {'2026-10-31': {'rows': [], 'tot': [1, 1]}}}, '2026-11-06T11:00', 'late_m.xlsx') == 0, 'отчёт «за месяц» после закрытия не принимается')
check(D['days']['2026-10-31']['types']['tot'] == [10, 1000], 'в данных — значения на момент закрытия')
D['days'] = {k: v for k, v in D['days'].items() if k >= '2026-10-31'}                       # обрезка рабочего окна
check(SDY.month_total(D, '2026-10')['tot'] == [15, 1500] and SDY.month_total(D, '2026-10').get('locked'), 'итог закрытого месяца — из снимка, обрезка окна не влияет')
D['days']['2026-10-31']['types']['tot'] = [1, 1]                                          # кто-то испортил рабочий файл
SDY.lock(D); check(D['days']['2026-10-31']['types']['tot'] == [10, 1000], 'рабочий файл восстанавливается из снимка')
acts = [(j['ds'], j['act']) for j in journal() if j['ds'] == 'sales']
check(acts[0] == ('sales', 'frozen') and acts.count(('sales', 'rejected')) == 2, 'реестр: продажи закрыты, две поздние правки отклонены')
S = PL.summary()
check(S['closed'].get('2026-10') == ['pdo', 'sales', 'stock'] and S['next'] == {'ym': '2026-11', 'at': '2026-12-06T00:00'}, 'сводка: что закрыто и следующий срок')
print('period_lock: всё верно, проверок', ok)
