"""10.12.2026 ревью NEW-7: выгрузка почты 1c@ (exp_1c.py) не висит «идёт» вечно.
Модель ящика: письмо 2 — заголовок есть, тело не отдаётся (удалено); письмо 3 — заголовок сохранён раньше, но в поиске его уже нет.
Сотрудник2 код: после 3 промахов письмо 2 — «исчезнувшее», письмо 3 не ждём → «письма собраны». Старый (--old, копия .before-rev1012) — «идёт» всегда.
Запуск: cd live && python3 -I test/test_rev1012_new7.py [--old]"""
import importlib.machinery, importlib.util, json, os, sys, tempfile, types
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
OLD = '--old' in sys.argv
_f = os.path.join(H, 'exp_1c.py' + ('.before-rev1012' if OLD else ''))
spec = importlib.util.spec_from_file_location('exp_1c_t', _f, loader=importlib.machinery.SourceFileLoader('exp_1c_t', _f))
E = importlib.util.module_from_spec(spec); spec.loader.exec_module(E)

HDR = b'From: Ivan <user166@example.org>\r\nSubject: test\r\nDate: Thu, 10 Dec 2026 10:00:00 +0300\r\nMessage-ID: <%d@x>\r\n\r\n'
class FakeM:
    def __init__(self, *a, **k): pass
    def login(self, *a): return 'OK', [b'']
    def list(self): return 'OK', [b'(\\HasNoChildren \\All) "/" "[Gmail]/All Mail"']
    def select(self, *a, **k): return 'OK', [b'2']
    def logout(self): pass
    def uid(self, cmd, *a):
        if cmd == 'SEARCH': return 'OK', [b'1 2']
        u, what = a[0], a[1]
        if 'HEADER' in what:
            return 'OK', [(b'%d (UID %d RFC822.SIZE 100 BODY[HEADER.FIELDS] {1}' % (int(x), int(x)), HDR % int(x)) for x in u.split(',')] + [b')']
        if u == '1': return 'OK', [(b'1 (UID 1 BODY[] {5}', HDR % 1 + b'hello'), b')']
        return 'OK', [b')']                                   # письмо 2: тела нет (удалено из ящика)

E.imaplib.IMAP4_SSL = FakeM
E.IA.pw_1c = lambda L: 'x'
T = tempfile.mkdtemp(); E.HERE = T
json.dump({'id': 'c1', 'since': '01-Dec-2026'}, open(os.path.join(T, 'exp_1c_cmd.json'), 'w'))
S = {'exp_1c.json': {'id': 'c1', 'since': '01-Dec-2026', 'hdr': {'3': {'u': 3, 't': '2026-12-09T10:00', 'fr': 'user181@example.org', 'n': '', 'to': [], 'cc': [],
                                                                      's': 'было', 'sz': 10, 'mid': 'x'}}, 'full_done': [], 'msgs': {}, 'last': {}, 'part_of': {}, 'part_sz': {}}}
jl = lambda n, d: json.loads(json.dumps(S.get(n, d)))
js = lambda n, v: S.__setitem__(n, json.loads(json.dumps(v)))
pub = lambda *a, **k: True
states = [E.run(T, T, {}, lambda *a: None, jl, js, pub, budget=100).get('state') for _ in range(5)]
print('состояния по прогонам:', states)
ok = any(str(s).startswith(('письма собраны', 'готово')) for s in states)
print(('  ✓ ' if ok else '  ✗ ') + 'NEW-7: выгрузка завершается, письма без тела/исчезнувшие не держат её «идёт»')
print('ALL OK' if ok else 'FAILED 1'); sys.exit(0 if ok else 1)
