"""28.11.2026, решение Т. В. (свод K23): робот сам сверяет содержимое слотов 08:50/09:20/09:40/10:22/11:15/20:30 и при сбое пишет владельцу
одной строкой в ближайшее окно 10:30/15:00/19:00, без дублей; выходные — не тревога (rob_check.py)."""
import datetime, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import rob_check as RC
from mx_ctl import HOLIDAYS, WORKSAT
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
MSK = datetime.timezone(datetime.timedelta(hours=3))
T = lambda d, h, m=0: datetime.datetime(2026, 11, d, h, m, tzinfo=MSK) if d <= 30 else datetime.datetime(2026, 12, d - 30, h, m, tzinfo=MSK)
def wd(d): return (d.weekday() < 5 or d.isoformat() in WORKSAT) and d.isoformat() not in HOLIDAYS
def pwd(d):
    d -= datetime.timedelta(days=1)
    while not wd(d): d -= datetime.timedelta(days=1)
    return d
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M')

def files(day, ls_t=None, oz_last=None, sales_got=None, maxrep_t=None, vyp_ok=True, onl_t=None, pdo_last=None):
    """полный «правильный» набор st/*.bin на рабочий день day (как на хостинге); параметры — что сломать"""
    d, p = day.isoformat(), pwd(day).isoformat()
    y = (day - datetime.timedelta(days=1)).isoformat()
    rows = [{'k': k, 'ok': True, 'want': d if k.startswith('sklad') or k == 'pks' else p, 'last': {'date': d}} for k in RC.NAMES]
    for r in rows:
        if r['k'] == 'vypusk' and not vyp_ok: r['ok'] = False; r['last'] = {'date': pwd(pwd(day)).isoformat()}
    return {'oz.bin': {'t': d + 'T08:40'}, 'ozh.bin': {'t': d + 'T06:40'}, 'ozd.bin': {'t': d + 'T08:40', 'days': [{'d': oz_last or y}, {'d': '2026-11-01'}]},
            'omts.bin': {'t': d + 'T08:40', 'kinds': [{'k': 'zps', 'series': [[p, 30]]}, {'k': 'fts', 'series': [[p, 10]]}, {'k': 'pok', 'series': [['2026-11-01', 5]]}]},
            'calls.bin': {'t': d + 'T08:11', 'calls': [{'d': p, 'svc': 'Телеф.'}, {'d': d, 'svc': '4G'}]},
            'poruch.bin': {'t': d + 'T08:41'}, 'promises.bin': {'t': d + 'T08:20'}, 'ftp_idx.bin': {'t': d + 'T08:50'}, 'ftp_stores.bin': {'t': d + 'T08:30'},
            'leads.bin': {'t': d + 'T08:20'}, 'onl.bin': {'t': onl_t or (d + 'T08:30+03:00')},
            'ls.bin': {'t': ls_t or (d + 'T10:20'), 'status': {'t': d + 'T10:20', 'expect': rows}},
            'pf.bin': {'pdo': {'days': [{'d': pdo_last or p}]}},
            'sales.bin': {'sday': {'days': {p: {}}, 'months': {pwd(day).strftime('%Y-%m'): {'to': p, 'got': (sales_got or d) + 'T11:00'}}}},
            'maxrep.bin': {'t': maxrep_t or (d + 'T20:21')}}

DB, SENT, PUB = {}, [], {}
jload = lambda n, d=None: DB.get(n, d)
jsave = lambda n, v: DB.__setitem__(n, v)
alert = lambda key, text, critical=False: SENT.append((key, text)) or 'письмо: ok; MAX: ok'
publish = lambda n, o: PUB.__setitem__(n, o) or True
log = lambda *a: None
F = {}
read = lambda n: F.get(n)
def run(t): return RC.run(t, read, wd, pwd, alert, jload, jsave, publish, log, iso)

# суббота 28.11 — выходной: ничего не сверяется и не пишется
F.update(files(datetime.date(2026, 11, 27)))
r = run(T(28, 10, 30))
check(r['state'].startswith('выходной') and not SENT and not DB, 'суббота — не проверяется, сообщений нет')

# понедельник 30.11: всё сошлось — молча
F.clear(); F.update(files(datetime.date(2026, 11, 30)))
for h, m in ((8, 55), (9, 25), (9, 45), (10, 25), (10, 30), (11, 20), (15, 0), (19, 0), (20, 35)): run(T(30, h, m))
check(not SENT and PUB['rchk.bin']['day'] == '2026-11-30' and len(PUB['rchk.bin']['slots']) == 6, 'всё сошлось — ни одного сообщения; в rchk.bin 6 слотов')
check(set(PUB['rchk.bin']['sent']) == {'10:30', '15:00', '19:00'}, 'окна 10:30/15:00/19:00 отмечены')

# вторник 01.12: Ozon заказы по позавчера, онлайн-цены старые, выпуск ПДО не пришёл; к 10:30 Ozon исправился
DB.clear(); SENT.clear()
day = datetime.date(2026, 12, 1)
F.clear(); F.update(files(day, oz_last='2026-11-29', onl_t='2026-11-19T09:22+03:00', vyp_ok=False))
run(T(31, 8, 55)); run(T(31, 9, 25))
check(not SENT and any(not x[1] for x in DB['rob_check.json']['days']['2026-12-01']['slots']['08:50']['res']), '08:55 — сбой записан, сообщения до окна нет')
F['ozd.bin']['days'][0]['d'] = '2026-11-30'
run(T(31, 10, 30))
check(len(SENT) == 1 and 'Ozon' not in SENT[0][1] and 'онлайн-цены' in SENT[0][1] and 'выпуск ПДО' in SENT[0][1], '10:30 — одно сообщение: онлайн-цены и выпуск ПДО; Ozon исправился — не упомянут')
check('\n' not in SENT[0][1] and SENT[0][1].startswith('Фабрика: проверка роботов (10:30)'), 'одной строкой: ' + SENT[0][1][:120])
run(T(31, 10, 40)); run(T(31, 11, 20))
check(len(SENT) == 1, 'после окна — повторов нет')
# 11:15 продажи: итог месяца из письма 1С вчерашний → в 15:00 одно сообщение только о продажах
F['sales.bin']['sday']['months']['2026-12'] = {'to': '2026-11-30', 'got': '2026-11-30T11:00'}
F['sales.bin']['sday']['months']['2026-11'] = {'to': '2026-11-30', 'got': '2026-11-30T11:00'}
run(T(31, 15, 0))
check(len(SENT) == 2 and 'итог месяца' in SENT[1][1] and 'онлайн-цены' not in SENT[1][1], '15:00 — только продажи (онлайн-цены уже сообщались — без дубля)')
run(T(31, 19, 0))
check(len(SENT) == 2, '19:00 — нового нет, сообщений нет')
# 20:30 — вечерние отчёты MAX не пришли → в 10:30 следующего рабочего дня
F['maxrep.bin'] = {'t': '2026-12-01T18:00'}
run(T(31, 20, 35))
check(len(SENT) == 2, '20:35 — не окно, молчим')
F2 = files(datetime.date(2026, 12, 2)); F2['maxrep.bin'] = {'t': '2026-12-01T18:00'}
F.clear(); F.update(F2)
run(T(32, 10, 30))
check(len(SENT) == 3 and 'за 01.12: вечерние отчёты MAX' in SENT[2][1], 'среда 10:30 — «за 01.12: вечерние отчёты MAX»: ' + SENT[2][1][:140])
# пропущенное окно (робот стоял до 18:00) — без сообщения вне окна; сверка уходит в 19:00
DB.clear(); SENT.clear()
F.clear(); F.update(files(datetime.date(2026, 12, 3), onl_t='2026-11-19T09:22+03:00'))
run(T(33, 18, 0))
check(not SENT and DB['rob_check.json']['days']['2026-12-03']['sent']['10:30'].get('skip'), '18:00 после простоя — окна 10:30/15:00 прошли давно: без сообщения')
run(T(33, 19, 0))
check(len(SENT) == 1 and 'онлайн-цены' in SENT[0][1], '19:00 — пропущенное вместе со следующим окном')
# ON=False — только сверка
DB.clear(); SENT.clear(); RC.ON = False
F.clear(); F.update(files(datetime.date(2026, 12, 4), onl_t='2026-11-19T09:22+03:00'))
run(T(34, 10, 30))
check(not SENT and DB['rob_check.json']['days']['2026-12-04']['sent']['10:30']['r'] == 'dry' and not RC.owns_report_alerts(), 'ON=False — без сообщений; 10:35 live.check() пишет сам')
RC.ON = True
check(RC.owns_report_alerts(), 'ON=True — о не пришедших отчётах пишет самопроверка (live.check() молчит)')
check({'pks', 'vypusk', 'omts:zps', 'sday:cap'} <= RC.covered() and not ({'recl', 'omts:pok'} & RC.covered()),
      '10:35 молчит только о том, что сверяет самопроверка; «Реестр рекламаций» и «Покупные товары» — по-прежнему в 10:35')
# сломанный файл — сверка не падает
F['ls.bin'] = {'status': 'x'}
r = run(T(34, 15, 5))
check(r['state'] == 'ok', 'испорченный ls.bin — сверка продолжается: ' + str(r))
print('OK', ok)
