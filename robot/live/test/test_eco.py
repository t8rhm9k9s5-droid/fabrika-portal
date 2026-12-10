"""Режим экономии (30.10.2026, reg.ru: CPU 20% при лимите 5,5%): интервалы участков день/ночь, окно проверки 10:35, пропуск раздатчиком,
счётчик процессора (cpu, every, cpu_day) в состоянии участка и в st/hs.bin, порог «не запускался» по интервалу."""
import datetime, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', trap='refused', sock='all'); FL, C = M['FL'], M['C']
code = r'''
import live, datetime, json, time, os
MSK = live.MSK
fri = datetime.datetime(2026, 10, 30, 14, 0, tzinfo=MSK); night = datetime.datetime(2026, 10, 30, 23, 30, tzinfo=MSK); early = datetime.datetime(2026, 10, 30, 6, 50, tzinfo=MSK)
E = lambda n, t: live.lane_every(n, t)
assert [E(n, fri) for n in ('portal', 'bots', 'mail', 'reports', 'glonass', 'ozon', 'ozon_hist', 'history', 'docs')] == [10, 10, 10, 20, 15, 30, 60, 60, 60]; print('  ✓ днём: 10,10,10,20,15,30,60,60,60')
assert (E('tenders', fri), E('tenders', night)) == (30, 60); print('  ✓ тендеры (08.12): днём 30, ночью 60')
assert [E(n, night) for n in ('portal', 'bots', 'mail', 'reports', 'glonass', 'ozon')] == [10, 10, 10, 60, 60, 60] and E('reports', early) == 60; print('  ✓ ночью (21–07): портал, боты, почта — 10, остальное — 60')
w = lambda h, m: E('reports', datetime.datetime(2026, 10, 30, h, m, tzinfo=MSK))
assert (w(10, 19), w(10, 20), w(10, 35), w(11, 0), w(11, 1)) == (20, 10, 10, 10, 20); print('  ✓ рабочий день: отчёты каждые 10 мин с 10:20 до 11:00 (проверка 10:35 не съезжает)')
sat = datetime.datetime(2026, 10, 31, 10, 35, tzinfo=MSK); assert E('reports', sat) == 20; print('  ✓ выходной: окна проверки нет')
assert live.lane_due('docs') and live.lane_due('portal'); print('  ✓ нет состояния — участок запускается')
now = time.time()
json.dump({'t': live.iso(live.now()), 'ts': now - 600, 'state': 'ok'}, open(os.path.join(live.STATE, 'lane_docs.json'), 'w'))
json.dump({'t': live.iso(live.now()), 'ts': now - 30, 'state': 'ok'}, open(os.path.join(live.STATE, 'lane_portal.json'), 'w'))
assert not live.lane_due('docs') and live.lane_due('portal'); print('  ✓ docs 10 мин назад — пропуск; портал — всегда')
json.dump({'t': live.iso(live.now()), 'ts': now - 3600 + 60, 'state': 'ok'}, open(os.path.join(live.STATE, 'lane_docs.json'), 'w'))
assert live.lane_due('docs'); print('  ✓ docs 59 мин назад — запуск (запас 90 с на неровный cron)')
old = (live.now() - datetime.timedelta(minutes=70)).strftime('%Y-%m-%dT%H:%M')
json.dump({'t': old, 'state': 'ok'}, open(os.path.join(live.STATE, 'lane_docs.json'), 'w'))
assert live.lane_due('docs'); print('  ✓ старое состояние без ts — по полю t')
'''
r = subprocess.run([sys.executable, '-W', 'ignore', '-c', code], cwd=C, env=M['ENV'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
print(r.stdout.rstrip()); check(r.returncode == 0, 'интервалы и lane_due ' + r.stderr[-800:]); ok += r.stdout.count('✓')

# раздатчик: первый прогон — все 9, второй сразу — только 10-минутные; --all — все
for f in os.listdir(os.path.join(FL, 'state')):
    if f.startswith('lane_'): os.remove(os.path.join(FL, 'state', f))
code2 = r'''
import live, json, time, sys
s1 = live.main(); time.sleep(8)
s2 = live.main(); sys.argv.append('--all'); s3 = live.main()
print(json.dumps([s1, s2, s3]))
'''
r = subprocess.run([sys.executable, '-W', 'ignore', '-c', code2], cwd=C, env=M['ENV'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
s1, s2, s3 = json.loads(r.stdout.strip().splitlines()[-1])
check(len(s1) == 12 and 'glm' in s1 and 'rez' in s1 and 'tenders' in s1, 'первый прогон: все 12 участков (в т.ч. glm, rez, tenders — 08.12) ' + str(s1))
check(set(s2) <= {'portal', 'bots', 'mail', 'glm', 'rez'} and 'portal' in s2 and 'glm' in s2 and 'docs' not in s2 and 'history' not in s2, 'сразу второй: только 10-минутные (портал, боты, почта, glm; не tenders — 30 мин) ' + str(s2))
check(len(s3) >= 8, 'с --all — все (кроме занятых) ' + str(s3))
time.sleep(10)
st = json.load(open(os.path.join(FL, 'state', 'lane_history.json'), encoding='utf-8'))
check(isinstance(st.get('cpu'), (int, float)) and st['every'] in (60,) and isinstance(st.get('ts'), (int, float)), 'в состоянии участка: cpu %s с, every %s, ts' % (st.get('cpu'), st.get('every')))
d = live_day = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 3 * 3600))
check(st['cpu_day'].get(d) and st['cpu_day'][d][1] >= 1, 'cpu_day за сегодня: %s' % st['cpu_day'].get(d))
hs = MH.unseal(open(os.path.join(M['SITE'], 'st', 'hs.bin')).read(), bytes.fromhex(MH.KL))
check(hs and all('cpu' in v for v in hs['lanes'].values()) and 'cpu_day' in hs['lanes']['portal'], 'st/hs.bin: cpu и cpu_day у участков')
print('ALL OK', ok)
