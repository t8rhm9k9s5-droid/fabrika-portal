"""10.12.2026 ревью ROB-5: история MAX (max_hist.py) сохраняется сразу после каждой отправки.
Модель: два напоминания в личные; первое ушло, на втором прогон оборвался (лимит времени / сбой).
Сотрудник2 код: в history_all.json первое уже записано — в следующий прогон оно не повторится. Старый (--old) — не записано, повтор.
Запуск: cd live && python3 -I test/test_rev1012_rob5.py [--old]"""
import datetime, importlib.machinery, importlib.util, json, os, sys, tempfile
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
OLD = '--old' in sys.argv
import mx_ctl as MC
_f = os.path.join(H, 'max_hist.py' + ('.before-rev1012' if OLD else ''))
spec = importlib.util.spec_from_file_location('max_hist_t', _f, loader=importlib.machinery.SourceFileLoader('max_hist_t', _f))
X = importlib.util.module_from_spec(spec); spec.loader.exec_module(X)

FIX = datetime.datetime(2026, 12, 10, 11, 0, tzinfo=MC.MSK)          # рабочий день, 11:00 МСК
class DT(datetime.datetime):
    @classmethod
    def now(cls, tz=None): return FIX
X.datetime.datetime = DT
MC.workday = lambda d: True

class Cut(BaseException): pass                                          # обрыв прогона (лимит времени убивает процесс)
sent = []
def api(token, meth, path, q=None, body=None):
    if meth == 'GET': return 200, {'messages': [], 'members': []}
    sent.append(q.get('user_id'))
    if len(sent) == 2: raise Cut()
    return 200, {'message': {'body': {'mid': 'm%d' % len(sent)}}}
MC.api = api

T = tempfile.mkdtemp(); L = os.path.join(T, '.fabrika_live'); M = os.path.join(T, '.fabrika_max'); os.makedirs(L); os.makedirs(M)
json.dump({'token': 'x'}, open(os.path.join(M, 'config.json'), 'w'))
json.dump({'-1': {'on': True, 'title': 'Коммерческий отдел'}}, open(os.path.join(M, 'groups.json'), 'w'))
who = {n: {'t': '2026-12-10T08:00', 'mid': '', 'n': 1, 'uid': u, 'text': 'текст ' + n} for n, u in (('Сотрудник1', '101'), ('Петров', '102'))}
json.dump({'msgs': {}, 'done': True, 'export_in': True, 'calls': 0, 'errs': [], 'ask_v1': {'who': who, 'errs': [], 'done': '2026-12-10T08:00'}},
          open(os.path.join(M, 'history_all.json'), 'w'))
try: X.run(L, lambda *a: None, lambda n, d: d, lambda n, v: None, lambda *a, **k: True, lambda t: t.strftime('%Y-%m-%dT%H:%M'))
except Cut: pass
h = json.load(open(os.path.join(M, 'history_all.json')))
dm = h['ask_v1'].get('dm') or {}
ok = 'Сотрудник1' in dm
print('отправлено:', sent, '· записано в историю:', sorted(dm))
print(('  ✓ ' if ok else '  ✗ ') + 'ROB-5: отправленное до обрыва записано — повтора не будет')
print('ALL OK' if ok else 'FAILED 1'); sys.exit(0 if ok else 1)
