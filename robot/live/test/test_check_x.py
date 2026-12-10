"""03.11.2026, Т. В. (опрос Р3 «Добавить в робота»): проверка 10:35 знает и про рассылки 1С «Продажи в разрезе …» 10:00 (оба письма, за вчера),
ОМТС (просрочки ЖПС и ФТС 08:35, «Покупные товары» 08:30 пн/ср/пт — из архива state/arch_index.jsonl) и «Реестр рекламаций»
(не старше прошлого рабочего дня; дата и из state/recl_1c.json — реестр мог прийти дочиткой архива).
Запуск: cd live && unshare -n python3 -W ignore test/test_check_x.py → «ALL OK»."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
_real = os.path.join(os.path.dirname(os.path.dirname(MH.HERE)), 'drive_pack.py')
if not os.path.exists(MH.PACKER) and os.path.exists(_real): MH.PACKER = _real
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', passwords=False)
live = MH.load_live(M)
R = MH.Rec().hook(live)
# 28.11.2026: самопроверка робота (rob_check) сама пишет о продажах 1С и ОМТС в окно 10:30; этот тест проверяет 10:35 (live.check) — её покрытие выключено
import rob_check as RCK; RCK.owns_report_alerts = lambda: False
MSK = live.MSK
ST = live.STATE

def arch(rows):
    with open(os.path.join(ST, 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')

def base(day, prev):
    r = [{'k': k, 'date': (prev if rule == 'prev' else day), 'got': day + 'T09:00:00+03:00', 'mid': 'x' + k} for k, _, _, rule in live.REPORTS]
    return r

def a1c(t, s, fn): return {'t': t, 'fr': 'user2@example.org', 's': s, 'a': [{'n': fn, 'sha': 'x' * 24}]}

status = {'mail_t': '2026-11-03T10:30', 'mail': 'ok'}

print('ОМТС из архива: даты по видам')
arch([a1c('2026-11-02T08:35:00+03:00', 'ЖПС Заявки снабжения: просроченные даты поставки от 02.11.2026', 'a.xlsx'),
      a1c('2026-11-03T08:35:00+03:00', 'Жилпромсервис Заявки снабжения: просроченные даты поставки от 03.11.2026', 'b.xlsx'),
      a1c('2026-11-03T08:35:00+03:00', 'ФТС Заявки снабжения: просроченные даты поставки от 03.11.2026', 'c.xlsx'),
      a1c('2026-11-02T08:30:00+03:00', 'Покупные товары от 02.11.2026', 'Покупные товары.xlsx'),
      {'t': '2026-11-03T09:00:00+03:00', 'fr': 'user165@example.org', 's': 'Покупные товары от 03.11.2026', 'a': [{'n': 'Покупные.xlsx'}]}])
om = live.omts_last()
check(om == {'zps': '2026-11-03', 'fts': '2026-11-03', 'pok': '2026-11-02'}, 'zps/fts — 03.11, pok — 02.11; письмо не от 1С не считается: %s' % om)

print('вт 03.11: всё пришло — оповещения нет; «Покупные товары» по вторникам не ждём')
T = datetime.datetime(2026, 11, 3, 10, 40, tzinfo=MSK)
recv = base('2026-11-03', '2026-11-02') + [{'k': 'sday:types', 'date': '2026-11-02', 'got': 'g', 'mid': 's1'}, {'k': 'sday:cap', 'date': '2026-11-02', 'got': 'g', 'mid': 's2'},
                                           {'k': 'recl', 'date': '2026-11-02', 'got': 'g', 'mid': 'r'}]
rows = live.expected_x(T.date(), live.last_by_kind(recv))
check([r['k'] for r in rows] == ['sday:types', 'sday:cap', 'omts:zps', 'omts:fts'], 'вторник: 4 строки — без «Покупных товаров» и без реестра (реестр — только по понедельникам, 12.11.2026)')
a = live.check(T, live.last_by_kind(recv), {}, status)
check(a['miss'] == [] and not R.mail, 'всё пришло — письма нет')

print('вт 03.11: нет «Продаж» за 02.11 и реестра — в оповещении')
recv2 = [x for x in recv if x['k'] not in ('sday:cap', 'recl')]
a = live.check(T, live.last_by_kind(recv2), {}, status)
check(a['miss'] == ['sday:cap'], 'вторник: не пришли продажи (мощности); реестр во вторник не ждём: %s' % a['miss'])
check('1С «Продажи в разрезе мощностей производства» — обычно в 10:00; последний: не было' in a['text'], 'строка про «Продажи», «обычно в 10:00»')
check('Реестр рекламаций' not in a['text'], 'во вторник в тексте нет строки про реестр')
check(R.mail and R.mail[-1][0] == 'Фабрика: не пришли отчёты за 02.11.2026', 'тема письма — как раньше')

print('реестр пришёл дочиткой архива — дата из state/recl_1c.json')
json.dump({'open': {'asof': '2026-11-02'}}, open(os.path.join(ST, 'recl_1c.json'), 'w'))
a = live.check(T, live.last_by_kind(recv2), {}, status)
check(a['miss'] == ['sday:cap'], 'реестр засчитан по recl_1c.json: %s' % a['miss'])
recv3 = [x for x in recv if x['k'] != 'sday:types'] + [{'k': 'sday:types', 'date': '2026-11-01', 'got': 'g', 'mid': 's0'}]
a = live.check(T, live.last_by_kind(recv3), {}, status)
check(a['miss'] == ['sday:types'] and 'последний: за 01.11' in a['text'], 'продажи за 01.11 вместо 02.11 — «последний: за 01.11»')

print('пн 02.11: «Покупные товары» ждём; реестр — не старше пятницы 30.10; продажи — за воскресенье 01.11')
T2 = datetime.datetime(2026, 11, 2, 10, 40, tzinfo=MSK)
rows = live.expected_x(T2.date(), {})
w = {r['k']: r['want'] for r in rows}
check('omts:pok' in w and w['recl'] == '2026-11-02' and w['sday:types'] == '2026-11-01' and w['omts:zps'] == '2026-11-02', 'понедельник: реестр за сегодня (02.11), %s' % w)

print('ср 04.11 — праздник (HOLIDAYS): проверки нет')
check(live.expected_x(datetime.date(2026, 11, 4), {}) == [], 'праздник — строк нет')
T4 = datetime.datetime(2026, 11, 4, 10, 40, tzinfo=MSK)
check(live.check(T4, {}, {}, status) is None, 'праздник — оповещения нет')

print('чт 05.11: после праздника — реестр не старше 03.11, продажи за 04.11')
w = {r['k']: r['want'] for r in live.expected_x(datetime.date(2026, 11, 5), {})}
check('recl' not in w and w['sday:cap'] == '2026-11-04' and 'omts:pok' not in w, 'четверг 05.11: реестра нет (только по понедельникам), продажи за 04.11: %s' % w)

print('нет архива — ОМТС «не было», проверка не падает')
os.remove(os.path.join(ST, 'arch_index.jsonl'))
a = live.check(T, live.last_by_kind(recv), {}, status)
check(a['miss'] == ['omts:zps', 'omts:fts'], 'без архива: %s' % a['miss'])
print('ALL OK (%d)' % ok)
