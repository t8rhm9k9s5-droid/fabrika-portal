"""10.12.2026 ревью P4-35 (+ остаток P4-34 письмом): tenders.py — строка владельцу (owner_max выкл., боевой режим) попадает в tenders.bin; строка формируется и
при недоставке никому; адресат без id MAX и без почты — в ошибках участка. Обвязка — из test_tenders.py. Запуск: cd live && python3 -I test/test_rev1012_tenders2.py"""
import os, sys
__h = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_tenders.py')
_src = open(__h, encoding='utf-8').read(); __file__ = __h
exec(compile(_src[:_src.index("print('— разбор страницы")], __h, 'exec'))
import copy, json
def put2(people=None, **cfg):
    D = copy.deepcopy(SRC); D['cfg'].update(cfg)
    if people is not None: D['people'] = people
    json.dump(D, open(DATA, 'w'), ensure_ascii=False)
# 1) боевой путь «владельцу — окно Telegram»: строка в tenders.bin
reset(); put2(on=True, probe=False, owner_max=False); API.members = {}; API.code = {}
run(at(12, 8, 9, 40)); run(at(12, 8, 10, 25))
o = (PUB.get('tenders.bin') or {}).get('owner') or {}
assert o.get('txt') and 'новых закупок мебели' in o['txt'], ('строки владельцу нет в tenders.bin', o)
# 2) никому не доставлено (MAX 403, почта выключена) — строка владельцу всё равно
reset(); put2(on=True, probe=False, owner_max=False, mail_fb=False); API.members = {}; API.code = {900000114: 403}
run(at(12, 8, 9, 40)); run(at(12, 8, 10, 25))
o = (PUB.get('tenders.bin') or {}).get('owner') or {}
assert o.get('txt'), ('недоставка: строки владельцу нет', st().get('owner'))
# 3) адресат без способа доставки — ошибка
reset(); put2(people=[{'key': 'Тестов', 'fio': 'Сотрудник119 Т. Т.', 'first': 'Тест', 'uid': None, 'max': '', 'mail': ''}], on=True, probe=False, owner_max=False)
API.members = {}; API.code = {}
r = run(at(12, 8, 9, 40))
assert 'Тестов' in str(r.get('err')) and r['state'] != 'ok', r
# 4) P4-34: не вошедшие в сообщение уходят следующим — и в MAX, и письмом (письмо — в тот же день, а не завтра)
reset(); put2(on=True, probe=False, owner_max=False, msg_max=1); API.members = {}; API.code = {}
run(at(12, 8, 9, 40)); run(at(12, 8, 9, 50))
assert len(POSTS) == 2 and len(MAILS) == 2, ('остаток не ушёл', len(POSTS), len(MAILS))
assert all(sorted(it.get('to') or []) == ['Сотрудник8', 'Сотрудник14'] for it in st()['items'].values() if it.get('status') == 'sent')
print('ALL OK')
