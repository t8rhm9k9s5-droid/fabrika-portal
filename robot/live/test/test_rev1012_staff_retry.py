"""10.12.2026 ревью P4-46: staff_watch — письмо-вопрос по штату не уходит: не больше 3 попыток, потом — в отчёт («не ушло»), из повторов убирается.
Запуск: cd live && python3 -I test/test_rev1012_staff_retry.py"""
import os as _os; _os.environ['FABRIKA_LEADERS'] = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'leaders_four.json')
import datetime, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import staff_watch as SW
ko = {'zones': [], 'people': [{'name': 'Сотрудник48 Сотрудник44 Отчество8', 'group': 'ОП Рязань', 'status': 'уволен'},
                              {'name': 'Сотрудник56 Сотрудник47 Отчество18', 'group': 'Сеть офисов продаж'}]}
snap = {'names': ['Сотрудник56 Сотрудник47 Отчество18', 'Сотрудник48 Сотрудник44 Отчество8'], 'max': [], 't': '2026-12-07T09:30'}
L = tempfile.mkdtemp(); SW.HERE = tempfile.mkdtemp()
json.dump(ko, open(os.path.join(SW.HERE, 'ko_staff.json'), 'w'), ensure_ascii=False)
now = datetime.datetime(2026, 12, 7, 9, 30, tzinfo=SW.MSK)
class FakeDT(datetime.datetime):
    @classmethod
    def now(cls, tz=None): return now
SW.datetime.datetime = FakeDT
store = {'staff_watch.json': {'snap': snap, 'week': '2026-W49'}}; sent = []
args = (L, lambda *a: None, lambda n, d: store.get(n, d), lambda n, v: store.__setitem__(n, json.loads(json.dumps(v))), lambda n, o: None,
        lambda *a, **k: sent.append(a) or 'ошибка: нет связи')
for i in range(6):
    now = datetime.datetime(2026, 12, 7 + i // 3, 10 + i % 3, 0, tzinfo=SW.MSK)
    SW.run(*args)
st = store['staff_watch.json']
assert len(sent) == 3, ('попыток', len(sent))
assert not st.get('retry'), st.get('retry')
assert 'gone:Сотрудник48 Сотрудник44 Отчество8' in st['asked'] and not str(st['asked']['gone:Сотрудник48 Сотрудник44 Отчество8'].get('via')).startswith('ok'), st['asked']
print('ALL OK')
