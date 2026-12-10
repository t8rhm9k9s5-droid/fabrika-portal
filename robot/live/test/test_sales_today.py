"""28.11.2026, решение Т. В.: рассылка 1С «Продажи на сегодняшний день» (10:00 и 15:00, два xlsx «по группам производства» и
«по номенклатурным группам») → live.ingest_message → state/sales_today.json → sales_rep → sales.bin today («Продано сегодня к 15:00»).
Итоги дня и месяца (state/sales_day.json) не трогаются; пустой отчёт (выходные) не перезаписывает. Образцы — настоящие вложения
26.11 15:43, 27.11 10:00 и 15:00, 28.11 10:00 (суббота, пустые) и «Продажи в разрезе мощностей» от 28.11 (за 27.11) — test/data/sday_today."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

DD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'sday_today')
X = lambda n: open(os.path.join(DD, n + '.xlsx'), 'rb').read()
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sales_day as SDY

M = MH.make('smtp', 'imap', trap='refused')
live = MH.load_live(M)
FL = M['FL']
# 06.12.2026: часы закрытия месяца — на 28.11 (данные теста за 26–28.11; с 06.12 ноябрь закрыт и итог дня 27.11 отклонялся)
for _pl in [m for k, m in list(sys.modules.items()) if k == 'period_lock' or k.endswith('.period_lock')] + [getattr(SDY, 'PL', None)]:
    if _pl: _pl._now_fn = lambda: datetime.datetime(2026, 11, 28, 12, 0, tzinfo=_pl.MSK)
from email.message import EmailMessage
def mail(subj, date, files, mid):
    m = EmailMessage(); m['From'] = 'user2@example.org'; m['To'] = 'user1@example.org'; m['Subject'] = subj
    m['Date'] = date; m['Message-ID'] = mid; m.set_content('Сформированы отчеты:')
    for fn, data in files:
        m.add_attachment(data, maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=fn)
    return m.as_bytes()
CAP, TYP = 'Продажи по группам производства.xlsx', 'Продажи по номенклатурным группам.xlsx'
SUBJ = 'Продажи на сегодняшний день'
st = lambda n, d=None: (json.load(open(os.path.join(FL, 'state', n), encoding='utf-8')) if os.path.exists(os.path.join(FL, 'state', n)) else d)

check(live.SALES_TODAY_SUBJ.search(SUBJ) and not live.SALES_DAY_SUBJ.search(SUBJ), 'тема «Продажи на сегодняшний день» — своё правило, не «Продажи в разрезе…»')
recv = []
g = live.ingest_message(mail(SUBJ, 'Fri, 27 Nov 2026 10:00:12 +0300', [(CAP, X('2711_1000_0')), (TYP, X('2711_1000_1'))], '<t2711a@1c>'), recv)
check(sorted(x['k'] for x in g) == ['stoday:cap', 'stoday:types'] and all(x['date'] == '2026-11-27' for x in g), '27.11 10:00: оба вложения разобраны как «продажи на сегодня»')
T = st('sales_today.json')
check(T['d'] == '2026-11-27' and T['kinds']['cap']['tot'] == [239.0, 696222.0] and T['kinds']['cap']['at'] == '10:00', '10:00 — 239 шт / 696 222 ₽, слот «10:00»')
check(st('sales_day.json') in (None, {}) or '2026-11-27' not in (st('sales_day.json') or {}).get('days', {}), 'итоги дня не тронуты: 27.11 в sales_day.json нет')
P = SDY.today_pub(T, '2026-11-27')
check(P['qty'] == 239 and P['sum'] == 696222.0 and P['at'] == '10:00' and P['t'] == '2026-11-27T10:00', 'в sales.bin: к 10:00 — 239 шт · 696 222 ₽')

live.ingest_message(mail(SUBJ, 'Fri, 27 Nov 2026 15:00:40 +0300', [(CAP, X('2711_1500_0')), (TYP, X('2711_1500_1'))], '<t2711b@1c>'), recv)
T = st('sales_today.json'); P = SDY.today_pub(T, '2026-11-27')
check(P['qty'] == 978 and abs(P['sum'] - 2901052.89) < 0.01 and P['at'] == '15:00', '15:00 заменяет 10:00 — 978 шт · 2 901 052,89 ₽, «к 15:00»')
check(len(P['cap']) == 12 and len(P['types']) == 6 and P['types'][0][0] == 'Стулья', 'по группам производства и номенклатурным группам — строки 1С')

live.ingest_message(mail(SUBJ, 'Fri, 27 Nov 2026 10:00:12 +0300', [(CAP, X('2711_1000_0'))], '<t2711a-late@1c>'), recv)
check(st('sales_today.json')['kinds']['cap']['tot'][0] == 978, 'письмо 10:00, пришедшее позже 15:00, не откатывает 15:00')

# «Продажи в разрезе…» от 28.11 (итог дня 27.11) — как раньше, в итоги дня; «на сегодня» туда не попадает
live.ingest_message(mail('Продажи в разрезе мощностей производства от 28.11.2026', 'Sat, 28 Nov 2026 10:00:05 +0300', [(CAP, X('razrez_cap_2811'))], '<r2811@1c>'), recv)
sd = st('sales_day.json')
check(sd['days']['2026-11-27']['cap']['tot'] == [1233.0, 3731222.89], 'итог дня 27.11 — из «Продажи в разрезе…»: 1 233 шт / 3 731 222,89 ₽')
check(st('sales_today.json')['kinds']['cap']['tot'][0] == 978, 'итог дня не меняет «на сегодня»')

# суббота 28.11 10:00 — пустые отчёты: не пишутся (ни нулями в «сегодня», ни в итоги дня), письмо разобрано (не в «прочее»)
before = json.dumps(st('sales_today.json'), sort_keys=True)
g = live.ingest_message(mail(SUBJ, 'Sat, 28 Nov 2026 10:00:09 +0300', [(CAP, X('2811_1000_0')), (TYP, X('2811_1000_1'))], '<t2811@1c>'), recv)
check(sorted(x['k'] for x in g) == ['stoday:cap', 'stoday:types'], 'суббота: пустые вложения узнаны (не уходят в «прочее»)')
check(json.dumps(st('sales_today.json'), sort_keys=True) == before, 'суббота: пустой отчёт ничего не перезаписал')
check('2026-11-28' not in st('sales_day.json')['days'], 'суббота: в итоги дня нули не записаны')
check(SDY.today_pub(st('sales_today.json'), '2026-11-28') is None, 'суббота: в sales.bin «сегодня» нет — строка на портале не показывается')

# письмо «на сегодня» за другой день (переразбор старой почты) — не пишется
T0 = {}
check(not SDY.merge_today(T0, SDY.parse(X('2611_1543_0')), '2026-11-27T09:00', '10:00') and T0 == {}, 'отчёт не за день письма — не записывается')
check(SDY.today_slot(datetime.datetime(2026, 11, 26, 15, 43)) == '15:00' and SDY.today_slot(datetime.datetime(2026, 11, 26, 10, 7)) == '10:00', 'слот: 15:43 → «15:00», 10:07 → «10:00»')

# архив 1c@: письмо «на сегодня» с именем файла «Продажи в разрезе…» — дочитка архива его не берёт в итоги дня
os.makedirs(os.path.join(FL, 'arch', 'files'), exist_ok=True)
open(os.path.join(FL, 'arch', 'files', 'a' * 24 + '.xlsx'), 'wb').write(X('2711_1500_0'))
with open(os.path.join(FL, 'state', 'arch_index.jsonl'), 'a', encoding='utf-8') as f:
    f.write(json.dumps({'s': SUBJ, 't': '2026-11-28T15:00',   # позже итога дня: без правила 28.11 перезаписал бы 27.11
                        'a': [{'n': 'Продажи в разрезе мощностей производства.xlsx', 'p': 1, 'sha': 'a' * 24}]}, ensure_ascii=False) + '\n')
live.sales_day_backfill()
check(st('sales_day.json')['days']['2026-11-27']['cap']['tot'] == [1233.0, 3731222.89], 'архив 1c@: «на сегодня» не попадает в итоги дня')

# sales_rep → sales.bin: today только за сегодняшний день (по часам хостинга)
import sales_rep as SR
cfg = json.load(open(os.path.join(FL, 'cfg.json')))
out = {}
SR.run(FL, cfg, lambda *a: None, live.jload, live.jsave, lambda n, d: out.__setitem__(n, d), live.iso)
td = datetime.datetime.now(SR.MSK).date().isoformat()
check('today' not in out['sales.bin'] or out['sales.bin']['today']['d'] == td, 'sales.bin: «сегодня» за прошлый день не публикуется')
r = SDY.parse(X('2711_1500_1')); r['date'] = td
T1 = st('sales_today.json'); SDY.merge_today(T1, r, td + 'T15:02', '15:00', 'тест'); live.jsave('sales_today.json', T1)
out = {}
SR.run(FL, cfg, lambda *a: None, live.jload, live.jsave, lambda n, d: out.__setitem__(n, d), live.iso)
t = out['sales.bin'].get('today') or {}
check(t.get('d') == td and t.get('at') == '15:00' and t.get('qty') == 978 and t.get('t') == td + 'T15:02', 'sales.bin today: {d, t, at, qty, sum, …} за сегодня')
check(out['sales.bin']['sday']['days']['2026-11-27']['cap']['tot'][0] == 1233, 'sales.bin sday: итоги дня прежние')
print('test_sales_today: %d проверок — ALL OK' % ok)
