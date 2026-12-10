"""10.12.2026 ревью P4-40 (остаток): mail_q на то же письмо, отправленное за последние часы, отвечает «дубль: …» (не «ok»).
rez_push.put_mail должен считать такое письмо ушедшим (без счётчика суток), а не ошибкой — иначе ставит его каждый прогон,
а через 6 ч (окно дублей) отправляет настоящий повтор.
Запуск: cd live && python3 -I test/test_rev1012_p440b.py [каталог_с_rez_push.py]"""
import datetime, importlib.util, os, sys
LIVE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = sys.argv[1] if len(sys.argv) > 1 else LIVE
sys.path.insert(0, LIVE)
sp = importlib.util.spec_from_file_location('rez_push_t', os.path.join(D, 'rez_push.py'))
RZ = importlib.util.module_from_spec(sp); sp.loader.exec_module(RZ)
t = datetime.datetime(2026, 12, 10, 11, 0)
RZ.quiet = lambda t: False
def ctx(): return {'st': {'mail_day': {}, 'dry': []}, 't': t, 'cfg': {}, 'on': True, 'res': {}}
c = ctx()
ok = RZ.put_mail(c, lambda s, x, to, cc: 'дубль: то же письмо уже отправлено в 10:20', 'rem', 'Резервы', 'Текст', 'user176@example.org')
assert ok is True, 'дубль — письмо уже ушло: put_mail должен вернуть True, вернул %r' % ok
assert not c['res'].get('err'), 'дубль — не ошибка: %r' % c['res']
assert int(c['st']['mail_day'].get('on') or 0) == 0, 'дубль не считается новым письмом в счётчике суток'
c = ctx()
ok = RZ.put_mail(c, lambda s, x, to, cc: 'почта: очередь недоступна: OSError', 'rem', 'Резервы', 'Текст', 'user176@example.org')
assert ok is False and c['res'].get('err'), 'настоящая ошибка — False и запись в err'
c = ctx()
ok = RZ.put_mail(c, lambda s, x, to, cc: 'ok (очередь)', 'rem', 'Резервы', 'Текст', 'user176@example.org')
assert ok is True and c['st']['mail_day'].get('on') == 1, 'обычное письмо — True и +1'
print('ALL OK')
