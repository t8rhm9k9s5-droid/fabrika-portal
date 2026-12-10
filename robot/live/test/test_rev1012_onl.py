"""10.12.2026 ревью P3-7, P4-36: onl_sheet — неудачная выкладка повторяется; onl_find — выкладывает поверх СВЕЖЕЙ основы (перечитывает onl_last).
Запуск: cd live && python3 -I test/test_rev1012_onl.py"""
import json, os, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import onl_sheet as OS_, onl_find as OF
L = tempfile.mkdtemp(); CODE = os.path.join(L, 'code'); os.makedirs(CODE); os.makedirs(os.path.join(L, 'state'))
json.dump({'arts': [{'a': 1}], 'prices': [{'bc': '900000113', 's': 'X', 'p': 10}], 't': '2026-12-10T10:00'}, open(os.path.join(CODE, 'online.json'), 'w'))
js = {}; pubs = []
jl = lambda n, d=None, peek=False: js.get(n, d); jsv = lambda n, v: js.__setitem__(n, json.loads(json.dumps(v)))
OS_._gd = lambda: types.SimpleNamespace(_url=lambda: '')
OS_.run(L, CODE, lambda *a: None, jl, jsv, lambda n, o: False)
assert 'm' not in js['onl_pub.json'], js['onl_pub.json']
OS_.run(L, CODE, lambda *a: None, jl, jsv, lambda n, o: pubs.append(o) or True)
assert pubs and js['onl_pub.json'].get('m'), 'повтор после неудачной выкладки'
print('  ✓ P3-7')
# P4-36: основа меняется, пока onl_find «качает страницы»
js['onl_last.json'] = {'arts': [1], 'prices': [{'bc': '900000113', 's': 'X', 'p': 10}], 'sp': [{'bc': '900000113', 's': 'X', 'p': 10}], 't': 'T1', 'ts': 'T1'}
def pages(*a, **k):
    js['onl_last.json'] = {'arts': [1], 'prices': [{'bc': '900000113', 's': 'X', 'p': 99}], 'sp': [{'bc': '900000113', 's': 'X', 'p': 99}], 't': 'T2', 'ts': 'T2'}
    return 0
OF.from_pages = pages; OF.RUN_AFTER = (0, 0)
OF._gd = lambda: types.SimpleNamespace(_url=lambda: '')
OF.apply = lambda base, st: dict(base, t=base['t'] + '+robot')
out = []
OF.run(L, lambda *a: None, jl, jsv, lambda n, o: out.append(o) or True)
assert out and out[-1]['t'] == 'T2+robot', out
print('  ✓ P4-36')
print('ALL OK')
