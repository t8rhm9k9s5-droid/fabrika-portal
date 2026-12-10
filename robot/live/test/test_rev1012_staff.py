"""10.12.2026 ревью P4-21 (часть робота): человек есть в исходном файле как «работает» и в списке уволенных — считается уволенным.
Запуск: cd live && python3 -I test/test_rev1012_staff.py"""
import os as _os; _os.environ['FABRIKA_LEADERS'] = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'leaders_four.json')
import datetime, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import staff_watch as SW
now = datetime.datetime(2026, 12, 10, 9, 30, tzinfo=SW.MSK)
ko = {'zones': [], 'people': [{'name': 'Сотрудник1 Сотрудник1 Отчество31', 'group': 'Сеть офисов продаж'},
                              {'name': 'Петров Пётр Отчество44', 'group': 'Сеть офисов продаж'},
                              {'name': 'Сотрудник1 Сотрудник1 Отчество31', 'group': 'Не работают', 'status': 'уволен', 'left': '2026-12-04'}]}
ch, q, snap = SW.check(ko, {'names': ['Сотрудник1 Сотрудник1 Отчество31', 'Петров Пётр Отчество44'], 'max': []}, {}, {}, now)
assert snap['names'] == ['Петров Пётр Отчество44'], snap['names']
assert [(c['kind'], c['name']) for c in ch] == [('gone', 'Сотрудник1 Сотрудник1 Отчество31')], ch
print('ALL OK')
