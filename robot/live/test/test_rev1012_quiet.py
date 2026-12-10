"""10.12.2026 ревью P4-44: тихие часы и выходные. mx_ctl — личное сообщение по поручению в субботу не уходит (только рабочий день);
live.py — письма по поручению (mail_send из ms) только 08–19. Запуск: cd live && python3 -I test/test_rev1012_quiet.py"""
import datetime, json, os, re, shutil, sys, tempfile, types
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
tmp = tempfile.mkdtemp(prefix='quiet_'); cdir = os.path.join(tmp, 'code'); os.makedirs(cdir)
shutil.copy(os.path.join(CODE, 'mx_ctl.py'), cdir)
for _f in ('leaders.py', 'leaders.json'): shutil.copy(os.path.join(CODE, _f), cdir)
sys.path.insert(0, cdir)
import mx_ctl as MC
NOW = [None]
class FakeDT(datetime.datetime):
    @classmethod
    def now(cls, tz=None): return NOW[0]
MC.datetime = types.SimpleNamespace(datetime=FakeDT, timedelta=datetime.timedelta, date=datetime.date, timezone=datetime.timezone)
posts = []
def api(token, method, path, query=None, body=None):
    if method == 'GET' and path.endswith('/members'): return 200, {'members': [{'user_id': 12, 'first_name': 'Сотрудник58', 'last_name': 'Сотрудник57'}]}
    if method == 'GET': return 200, {'messages': []}
    if method == 'POST' and path == '/messages': posts.append(query); return 200, {'message': {'body': {'mid': 'm1'}, 'timestamp': 1}}
    return 200, {}
MC.api = api; MC.time.sleep = lambda s: None
L = os.path.join(tmp, '.fabrika_live'); M = os.path.join(tmp, '.fabrika_max'); os.makedirs(L); os.makedirs(M)
json.dump({'token': 'x', 'bot': {'user_id': 99}}, open(os.path.join(M, 'config.json'), 'w'))
json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}}, open(os.path.join(M, 'groups.json'), 'w'))
run = lambda: MC.run(L, lambda *a: None, lambda n, d: d, lambda n, v: None, lambda t: t.strftime('%Y-%m-%dT%H:%M'))
NOW[0] = datetime.datetime(2026, 12, 12, 10, 0, tzinfo=MC.MSK)            # суббота, 12.12.2026 (не рабочая)
assert not MC.workday(NOW[0].date())
json.dump([{'id': 'q1', 'name': 'Сотрудник58 Сотрудник57', 'at': '2026-12-12T09:55', 'text': 'вопрос'}], open(os.path.join(cdir, 'mx_direct.json'), 'w'), ensure_ascii=False)
run()
assert not posts, ('в выходной личное сообщение ушло', posts)
NOW[0] = datetime.datetime(2026, 12, 11, 10, 0, tzinfo=MC.MSK)            # пятница — уходит
json.dump([{'id': 'q2', 'name': 'Сотрудник58 Сотрудник57', 'at': '2026-12-11T09:55', 'text': 'вопрос'}], open(os.path.join(cdir, 'mx_direct.json'), 'w'), ensure_ascii=False)
run()
assert posts, 'в рабочий день не ушло'
src = open(os.path.join(CODE, 'live.py'), encoding='utf-8').read()
m = re.search(r"if not iid or iid in ms\['sent'\] or iid in took or not \(8 <= _now\.hour < (\d+)\)", src)
assert m and m.group(1) == '19', 'live.py: письма по поручению после 19:00'
print('ALL OK')
