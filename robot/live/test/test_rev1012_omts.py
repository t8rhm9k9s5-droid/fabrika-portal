"""10.12.2026 ревью P4-7 (часть робота): omts.bin — на дату одна точка (последняя рассылка дня). Файлов нет — точки из кэша.
Запуск: cd live && python3 -I test/test_rev1012_omts.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import omts as O
L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'state'))
rows = []
for i, (t, s, sha) in enumerate([('2026-12-09T09:00', 'Жилпромсервис Заявки снабжения: просроченные даты поставки', 'a1'),
                                 ('2026-12-09T15:00', 'Жилпромсервис Заявки снабжения: просроченные даты поставки', 'a2'),
                                 ('2026-12-10T09:00', 'Жилпромсервис Заявки снабжения: просроченные даты поставки', 'a3')]):
    rows.append({'fr': 'user2@example.org', 't': t, 's': s, 'a': [{'n': 'r.xlsx', 'p': 1, 'sha': sha}]})
open(os.path.join(L, 'state', 'arch_index.jsonl'), 'w').write('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows))
js = {'omts_cache2.json': {'a1.xlsx': 10, 'a2.xlsx': 12, 'a3.xlsx': 7}}
pub = {}
O.history = lambda *a, **k: None
O.run(L, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), lambda n, o: pub.__setitem__(n, o), lambda t: str(t))
z = [k for k in pub['omts.bin']['kinds'] if k['k'] == 'zps'][0]
assert z['series'] == [['2026-12-09', 12], ['2026-12-10', 7]], z['series']
print('ALL OK')
