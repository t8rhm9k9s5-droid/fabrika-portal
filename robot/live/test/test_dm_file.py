"""30.10.2026, пользователь: «опубликуй в группе или личном сообщении в чат макс» — mx_ctl: личное сообщение по ИМЕНИ (uid из участников
группы «Коммерческий отдел») с файлом (code/mx_files.json → POST /uploads?type=file → multipart → token → attachments); нет диалога с ботом (404)
— в группу (group_text); файл не загрузился — ещё попытки, на третьей — без файла с пометкой. Сеть и MAX подменены, «сейчас» — реальное
(проверка идёт, только если сейчас 08–20 МСК; иначе — проверки помощников без run)."""
import base64, datetime, io, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

tmp = tempfile.mkdtemp(prefix='dmfile_'); cdir = os.path.join(tmp, 'code'); os.makedirs(cdir)
shutil.copy(os.path.join(CODE, 'mx_ctl.py'), cdir)
for _f in ('leaders.py', 'leaders.json'): shutil.copy(os.path.join(CODE, _f), cdir)     # 03.11.2026: руководство (импорт mx_ctl)
sys.path.insert(0, cdir)
import mx_ctl as MC
MSK = MC.MSK; now = datetime.datetime.now(MSK)
PDF = b'%PDF-1.4 test scan'
json.dump({'scan': {'name': 'Сверка — Сотрудник57.pdf', 'b64': base64.b64encode(PDF).decode()}}, open(os.path.join(cdir, 'mx_files.json'), 'w'), ensure_ascii=False)
at = (now - datetime.timedelta(minutes=5)).strftime('%Y-%m-%dT%H:%M')
def direct(entries): json.dump(entries, open(os.path.join(cdir, 'mx_direct.json'), 'w'), ensure_ascii=False)

class Api:
    def __init__(s): s.posts, s.uploads, s.dm_fail, s.notready, s.up_fail = [], 0, set(), 0, False
    def __call__(s, token, method, path, query=None, body=None):
        query = query or {}
        if method == 'GET' and path.startswith('/chats/') and path.endswith('/members'):
            return 200, {'members': [{'user_id': 12, 'first_name': 'Сотрудник58', 'last_name': 'Сотрудник57'}, {'user_id': 13, 'first_name': 'Сотрудник10', 'last_name': 'Сотрудник4'},
                                     {'user_id': 99, 'first_name': 'Фабрикант', 'is_bot': True}]}
        if method == 'GET': return 200, {'messages': []}
        if method == 'POST' and path == '/uploads':
            s.uploads += 1
            return (500, {'message': 'fail'}) if s.up_fail else (200, {'url': 'https://upload.example/u?x=1'})
        if method == 'POST' and path == '/messages':
            if 'user_id' in query and int(query['user_id']) in s.dm_fail: return 404, {'code': 'not.found', 'message': 'Dialog not found'}
            if body.get('attachments') and s.notready: s.notready -= 1; return 400, {'code': 'attachment.not.ready', 'message': 'Key: errors.process.attachment.file.not.processed'}
            s.posts.append({'q': dict(query), 'body': body}); return 200, {'message': {'body': {'mid': 'm%d' % len(s.posts)}, 'recipient': dict(query), 'timestamp': 1}}
        return 200, {}
up_seen = []
class R:
    def __init__(s, b): s.b = b; s.status = 200
    def read(s): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): return False
def fake_urlopen(req, timeout=None, context=None):
    up_seen.append({'url': req.full_url, 'ct': req.headers.get('Content-type'), 'data': req.data})
    return R(json.dumps({'token': 'TOK123'}).encode())
MC.urllib.request.urlopen = fake_urlopen
MC.time.sleep = lambda s: None

# помощники
check(MC.uid_by_name({'12': 'Сотрудник58 Сотрудник57', '13': 'Сотрудник10 Сотрудник4'}, 'Сотрудник58 Сотрудник57') == '12', 'имя → uid (порядок слов любой, ё/е)')
check(MC.uid_by_name({'12': 'Сотрудник58 Сотрудник57', '14': 'Сотрудник58 Сотрудник57-Смирнова'}, 'Сотрудник57 Сотрудник58') == '12', 'точнее всего — все слова имени')
check(MC.uid_by_name({'12': 'Сотрудник58 Сотрудник57', '15': 'Сотрудник58 Сотрудник57'}, 'Сотрудник58 Сотрудник57') is None, 'два одинаковых имени — не гадать')
MC.api = Api(); tok, err = MC.upload_file('t', PDF, 'Сверка.pdf')
L = os.path.join(tmp, '.fabrika_live'); M = os.path.join(tmp, '.fabrika_max'); os.makedirs(L); os.makedirs(M)
json.dump({'token': 'x', 'bot': {'user_id': 99}}, open(os.path.join(M, 'config.json'), 'w'))
json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}}, open(os.path.join(M, 'groups.json'), 'w'))
env = dict(log=lambda *a: None, jload=lambda n, d: d, jsave=lambda n, v: None, iso=lambda t: t.strftime('%Y-%m-%dT%H:%M'))
def run(): return MC.run(L, env['log'], env['jload'], env['jsave'], env['iso'])
def ctl(): return json.load(open(os.path.join(M, 'ctl.json'), encoding='utf-8'))
if not (8 <= now.hour < 19):
    print('test_dm_file: сейчас вне 08–19 МСК — run не проверялся; помощники: %d — ALL OK' % ok); sys.exit()
check(tok == 'TOK123' and err is None, 'загрузка файла: token из ответа')
# 1) личное сообщение по имени + файл (с «вложение не готово» один раз)
api = Api(); api.notready = 1; MC.api = api
direct([{'id': 'd1', 'name': 'Сотрудник58 Сотрудник57', 'at': at, 'file': 'scan', 'text': 'Сотрудник58 Отчество19, сверка во вложении', 'group_text': 'Сотрудник58 Отчество19 Сотрудник57, …'}])
r = run()
p = api.posts[-1]
check(p['q'] == {'user_id': '12'} and p['body']['attachments'] == [{'type': 'file', 'payload': {'token': 'TOK123'}}], 'личное сообщение Сотрудник57 (uid 12) с файлом')
check(up_seen and b'filename="\xd0\xa1\xd0\xb2\xd0\xb5\xd1\x80\xd0\xba\xd0\xb0' in up_seen[-1]['data'] and PDF in up_seen[-1]['data'] and 'multipart/form-data; boundary=' in (up_seen[-1]['ct'] or ''), 'файл ушёл multipart (поле data, имя файла)')
c = ctl()['direct']['d1']; check(c['how'] == 'dm' and c['file'] and str(c['uid']) == '12', 'ctl.json: отправлено лично, с файлом')
n = len(api.posts); run(); check(len(api.posts) == n, 'повторно не отправляется')
# 2) нет диалога с ботом — в группу
api = Api(); api.dm_fail.add(12); MC.api = api
direct([{'id': 'd2', 'name': 'Сотрудник58 Сотрудник57', 'at': at, 'file': 'scan', 'text': 'лично', 'group_text': 'Сотрудник58 Отчество19 Сотрудник57, в группу'}])
run(); p = api.posts[-1]
check(p['q'] == {'chat_id': '100'} and p['body']['text'].startswith('Сотрудник58 Отчество19 Сотрудник57') and p['body'].get('attachments'), 'нет диалога (404) — в группу «Коммерческий отдел», с файлом')
check(ctl()['direct']['d2']['how'] == 'group', 'ctl.json: how=group')
# 3) файл не загружается — две попытки ждём, на третьей без файла с пометкой
api = Api(); api.up_fail = True; MC.api = api
direct([{'id': 'd3', 'name': 'Сотрудник58 Сотрудник57', 'at': at, 'file': 'scan', 'text': 'текст'}])
run(); run(); check(not api.posts and ctl()['direct_try']['d3'] == 2, 'файл не загрузился — ждём следующего прогона (2 попытки)')
run(); p = api.posts[-1]
check('файл не прикрепился' in p['body']['text'] and not p['body'].get('attachments'), 'третья попытка — без файла, с пометкой')
# 4) нет такого человека в группе и нет group_text — не отправлено, ошибка в статусе
api = Api(); MC.api = api
direct([{'id': 'd4', 'name': 'Пётр Неизвестный', 'at': at, 'text': 'x'}])
r = run(); check(not api.posts and 'нет «Пётр Неизвестный»' in (r.get('dm_err') or ''), 'нет в группе — не отправлено, причина в статусе')
# 5) 30.10.2026 замеры ВиТ: адресат из другой группы бота (Сотрудник70), итог владельцу («Сотрудник33 М») с ответами
json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}, '200': {'on': True, 'title': 'Производство'}}, open(os.path.join(M, 'groups.json'), 'w'))
class Api2(Api):
    def __call__(s, token, method, path, query=None, body=None):
        if method == 'GET' and path == '/chats/200/members':
            return 200, {'members': [{'user_id': 21, 'first_name': 'Сотрудник63', 'last_name': 'Сотрудник70'}]}
        if method == 'GET' and path == '/chats/100/members':
            return 200, {'members': [{'user_id': 1, 'first_name': 'Сотрудник33', 'last_name': 'М'}, {'user_id': 17, 'first_name': 'Сотрудник11', 'last_name': 'Сотрудник8'}]}
        return Api.__call__(s, token, method, path, query, body)
api = Api2(); MC.api = api
direct([{'id': 'v-kr', 'name': 'Сотрудник11 Сотрудник8', 'at': at, 'text': 'Томилино: кто едет?'},
        {'id': 'v-pe', 'name': 'Сотрудник63 Сотрудник70', 'at': at, 'text': 'Томилино: кто едет?'}])
run()
check(any(p['q'] == {'user_id': '21'} for p in api.posts) and any(p['q'] == {'user_id': '17'} for p in api.posts), 'Сотрудник70 найден в другой группе бота, Сотрудник8 — в «Коммерческом отделе»')
c = json.load(open(os.path.join(M, 'ctl.json'), encoding='utf-8')); c['direct']['v-kr']['replies'] = [{'mid': 'r1', 't': at, 'text': 'Едет Сотрудник70, объект готов'}]
json.dump(c, open(os.path.join(M, 'ctl.json'), 'w'), ensure_ascii=False)
api = Api2(); MC.api = api
direct([{'id': 'v-kr', 'name': 'Сотрудник11 Сотрудник8', 'at': at, 'text': 'Томилино: кто едет?'},
        {'id': 'v-pe', 'name': 'Сотрудник63 Сотрудник70', 'at': at, 'text': 'Томилино: кто едет?'},
        {'id': 'v-own', 'to': 'owner', 'at': at, 'collect': ['v-kr', 'v-pe', 'v-xx'], 'text': 'Замеры ВиТ — ответы за день'}])
run(); p = [x for x in api.posts if x['q'] == {'user_id': '1'}]
check(p and 'Сотрудник11 Сотрудник8: «Едет Сотрудник70, объект готов»' in p[-1]['body']['text'] and 'Сотрудник63 Сотрудник70 — нет ответа' in p[-1]['body']['text'] and 'v-xx — сообщение не ушло' in p[-1]['body']['text'],
      'итог владельцу: ответы по каждому, «нет ответа», «не ушло»')
print('test_dm_file: %d проверок — ALL OK' % ok)
