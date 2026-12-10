"""10.12.2026 ревью P4-40 (остаток): remind.send_mail — ответ очереди «дубль: …» (то же письмо уже отправлено за последние часы)
считать ушедшим письмом, а не ошибкой (иначе повтор каждый прогон и настоящий дубль после окна 6 ч).
Запуск: cd live && python3 -I test/test_rev1012_p440c.py [каталог_с_remind.py]"""
import datetime, importlib.util, os, sys
LIVE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else LIVE
sys.path.insert(0, LIVE)
sp = importlib.util.spec_from_file_location('remind_t', os.path.join(D, 'remind.py'))
RM = importlib.util.module_from_spec(sp); sp.loader.exec_module(RM)
RM.MP.quiet = lambda t: False
t = datetime.datetime(2026, 12, 10, 11, 0)
def ctx(): return {'t': t, 'on': True, 'st': {}, 'res': {}}
c = ctx()
r = RM.send_mail(c, lambda s, x, to, cc: 'дубль: то же письмо уже отправлено в 10:20', 'mail:q', 'Тема', 'Текст', ['user176@example.org'], [])
assert isinstance(r, dict) and r.get('kind') == 'mail', 'дубль — письмо уже ушло, ожидалась запись об отправке, получено %r' % (r,)
assert not c['res'].get('err'), 'дубль — не ошибка'
c = ctx()
r = RM.send_mail(c, lambda s, x, to, cc: 'почта: очередь недоступна', 'mail:q', 'Тема', 'Текст', ['user176@example.org'], [])
assert r is None and c['res'].get('err'), 'настоящая ошибка — None и err'
print('ALL OK')
