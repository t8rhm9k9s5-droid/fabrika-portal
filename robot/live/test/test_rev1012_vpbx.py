"""10.12.2026 ревью P4-45: ВАТС МТС — обрыв связи не роняет участок и не повторяет опрос каждый прогон.
Запуск: cd live && python3 -I test/test_rev1012_vpbx.py"""
import datetime, os, sys, tempfile, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mts_vpbx as V
L = tempfile.mkdtemp(); open(os.path.join(L, 'mts_vpbx'), 'w').write('k')
n = [0]
def boom(*a, **k): n[0] += 1; raise urllib.error.URLError('timed out')
urllib.request.urlopen = boom
js = {}; now = datetime.datetime(2026, 12, 10, 12, 0)
r = V.run(L, lambda *a: None, lambda n_, d: js.get(n_, d), lambda n_, v: js.__setitem__(n_, v), lambda n_, o: True, now)
assert 'нет связи' in r['state'], r
k = n[0]; r2 = V.run(L, lambda *a: None, lambda n_, d: js.get(n_, d), lambda n_, v: js.__setitem__(n_, v), lambda n_, o: True, now)
assert n[0] == k and 'next' in r2, 'следующий прогон — без нового опроса'
print('ALL OK')
