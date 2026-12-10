"""10.12.2026 ревью P4-46: glonass_month — причина сбоя (выгрузка дня, выкладка glm.bin) видна в состоянии участка, а не только в файле состояния.
Запуск: cd live && python3 -I test/test_rev1012_glm.py"""
import os, sys, tempfile, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glonass_month as GM
L = tempfile.mkdtemp()
GM._cfg = lambda L: {'month': '2026-11'}
GM.GL.creds = lambda L: ('u', 'p', None)
GM.GL.file_token = lambda L: ''
S = {'glonass_ref.json': {'schemas': [1], 'devices': {}}, 'glonass.json': {'ids': {}}}
jl = lambda n, d: S.get(n, d)
def js(n, v): S[n] = v
GM.GL.day_data = lambda *a: ([], 0, {}, {})
r = GM.run(L, lambda *a: None, jl, js, lambda n, o: False, None)          # месяц собран, выкладка glm.bin не удалась
assert r['err'] and 'glm.bin' in r['err'] and r['state'] != 'собираю', r
S.pop('glonass_month_2026-11.json')
def boom(*a): raise RuntimeError('ГЛОНАСС: 401 Unauthorized')
GM.GL.day_data = boom
r = GM.run(L, lambda *a: None, jl, js, lambda n, o: True, None)
assert '401' in r['err'] and r['state'].startswith('сбой'), r
print('ALL OK')
