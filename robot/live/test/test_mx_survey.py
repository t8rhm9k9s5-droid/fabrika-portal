"""Проверка mx_survey.py и bot/max_poll.py results без сети (03.11.2026): python3 -I test/test_mx_survey.py → «ALL OK».
Временный HOME с ~/.fabrika_max/polls/*.json (как их пишет max/hook.php); max_send и publish — заглушки; mxsurvey.bin запечатывается
настоящей seal() из live.py (вынута из исходника) тестовым ключом владельца и читается max_poll.py results."""
import ast, datetime, hashlib, hmac, json, os, secrets, base64, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.dirname(HERE)
sys.path.insert(0, LIVE)
import mx_survey as SV

fails = []
def ok(c, what, extra=''):
    print(('  ok    ' if c else '  FAIL  ') + what + ('' if c or not extra else '  [%s]' % extra))
    if not c: fails.append(what)

MSK = datetime.timezone(datetime.timedelta(hours=3))
home = tempfile.mkdtemp(prefix='fab_sv_'); L = os.path.join(home, '.fabrika_live'); M = os.path.join(home, '.fabrika_max')
os.makedirs(os.path.join(M, 'polls')); os.makedirs(os.path.join(L, 'state'))
STATE = {}; SENT = []; PUB = []; LOG = []
def jload(n, d): return json.loads(json.dumps(STATE.get(n, d)))
def jsave(n, v): STATE[n] = json.loads(json.dumps(v))
def log(*a): LOG.append(' '.join(str(x) for x in a))
def iso(t): return t.strftime('%Y-%m-%dT%H:%M')
def now(): return datetime.datetime.now(MSK)
SEND_RC = ['ok']
def max_send(t): SENT.append(t); return SEND_RC[0]
def publish(n, o): PUB.append((n, o)); return True
def run(): return SV.run(L, log, jload, jsave, publish, iso, now, max_send)

def mk(pid, dl, answers, nq=6, published=True, names=None):
    q = [{'q': 'Вопрос %d?' % (i + 1), 'o': ['Да %d' % (i + 1), 'Нет %d' % (i + 1), 'Не знаю %d' % (i + 1)], 'mid': 'm%d' % i if published else ''} for i in range(nq)]
    a = {}
    for (qi, uid, o, n) in answers: a.setdefault('q%d' % qi, {})['u%d' % uid] = {'o': o, 'n': n, 't': int(time.time())}
    p = {'id': pid, 'title': 'Тема ' + pid, 'intro': '', 'deadline': int(dl), 'q': q, 'cid': '-100', 'group': 'Производство',
         'created': int(time.time()) - 3600, 'intro_mid': 'i1' if published else '', 'a': a}
    with open(os.path.join(M, 'polls', pid + '.json'), 'w', encoding='utf-8') as f: json.dump(p, f, ensure_ascii=False)

print('## срок не прошёл — итогов нет, bin есть')
mk('a1', time.time() + 3600, [(0, 301, 1, 'Сотрудник1 Петров'), (0, 302, 1, 'Анна Смирнова'), (1, 301, 0, 'Сотрудник1 Петров')])
r = run()
ok(r['state'] == 'ok' and r['polls'] == 1 and not SENT, 'до срока владельцу ничего не уходит')
ok(len(PUB) == 1 and PUB[0][0] == 'mxsurvey.bin' and r['bin'] == 'ok', 'st/mxsurvey.bin опубликован')
b = PUB[0][1]['polls'][0]
ok(b['id'] == 'a1' and not b['done'] and sorted(x['n'] for x in b['q'][0]['a']) == ['Анна Смирнова', 'Сотрудник1 Петров'], 'в bin — ответы с именами (для выжимки)')
run(); ok(len(PUB) == 1, 'без изменений bin не переписывается')

print('## срок прошёл — итоги владельцу один раз')
mk('a1', time.time() - 10, [(0, 301, 1, 'Сотрудник1 Петров'), (0, 302, 1, 'Анна Смирнова'), (0, 303, 2, 'Сотрудник66'), (1, 301, 0, 'Сотрудник1 Петров')])
r = run()
ok(r['reported'] == ['a1'] and len(SENT) == 1, 'итоги отправлены владельцу')
t = SENT[0]
ok('Итоги опроса «Тема a1»' in t and 'Ответили: 3 чел.' in t and '— завершён' in t, 'заголовок: тема, число ответивших, завершён')
ok('• Нет 1 — 2 (67%): Анна Смирнова, Сотрудник1 Петров' in t and '• Не знаю 1 — 1 (33%): Сотрудник66' in t and '• Да 1 — 0' in t, 'по вариантам: число, %, имена')
ok('2. Вопрос 2? — ответов 1' in t and '6. Вопрос 6? — ответов 0' in t, 'все вопросы, в том числе без ответов')
ok('<b>' not in t, 'простой текст (max_send без HTML)')
ok(len(PUB) == 2 and PUB[1][1]['polls'][0]['done'], 'bin обновлён: опрос завершён')
run(); ok(len(SENT) == 1, 'второй прогон — повторно не шлёт')

print('## не опубликован / не ушло / длинные итоги')
mk('a2', time.time() - 10, [], published=False)
run(); ok(len(SENT) == 1, 'неопубликованный опрос — без итогов')
SEND_RC[0] = 'MAX 500'
mk('a3', time.time() - 10, [(0, 301, 0, 'Сотрудник1 Петров')])
r = run(); ok(r['reported'] == [] and len(SENT) == 2, 'MAX не принял — не отмечено')
SEND_RC[0] = 'ok'
r = run(); ok(r['reported'] == ['a3'] and len(SENT) == 3, 'следующий прогон — отправлено')
many = [(qi, 1000 + u, u % 3, 'Сотрудник Длинноефамилия Номер%03d' % u) for qi in range(7) for u in range(40)]
mk('a4', time.time() - 10, many, nq=7)
n0 = len(SENT); r = run(); part = SENT[n0:]
ok(r['reported'] == ['a4'] and len(part) >= 2 and all(len(x) <= 3990 for x in part), 'длинные итоги — %d сообщения(й) ≤ 3990 знаков' % len(part))
ok(sum(x.count('Номер039') for x in part) == 7, 'ни одного имени не потеряно при разбивке')
ok(STATE['mx_survey.json']['sent'].keys() >= {'a1', 'a3', 'a4'}, 'отметки — в state/mx_survey.json')
ok(not any('Сотрудник1' in x or 'Анна' in x for x in LOG), 'журнал робота — без имён')
old = json.load(open(os.path.join(M, 'polls', 'a1.json'), encoding='utf-8'))
ok('reported' not in old and old['a']['q0']['u301']['o'] == 1, 'файлы опросов только читаются (не меняются)')

print('## live.py: mxsurvey.bin — файл владельца; seal() → max_poll.py results')
src = open(os.path.join(LIVE, 'live.py'), encoding='utf-8').read()
tree = ast.parse(src)
ob = [n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '') == 'OWNER_BINS'][0]
ok('mxsurvey.bin' in ast.literal_eval(ob.value), 'mxsurvey.bin в OWNER_BINS (шифруется ключом владельца, не ключом сайта)')
ok("MSV.run(L, log, jload, jsave, publish, iso, now, max_send)" in src, 'lane_bots вызывает mx_survey.run')
fn = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'seal'][0]
g = {'json': json, 'secrets': secrets, 'hmac': hmac, 'hashlib': hashlib, 'base64': base64, 'KEY': b'x' * 32}
exec(compile(ast.Module(body=[fn], type_ignores=[]) if sys.version_info >= (3, 8) else ast.Module(body=[fn]), 'seal', 'exec'), g)
bk = secrets.token_hex(32); kf = os.path.join(home, 'bk.txt'); open(kf, 'w').write(bk)
kown = hmac.new(bytes.fromhex(bk), b'fabrika-owner-v1', hashlib.sha256).digest()
binf = os.path.join(home, 'mxsurvey.txt'); open(binf, 'w').write(g['seal'](PUB[-1][1], kown))
mp = os.path.join(os.path.dirname(os.path.dirname(LIVE)), '..', 'bot', 'max_poll.py')
mp = os.environ.get('MAX_POLL_PY') or os.path.abspath(mp)
env = dict(os.environ, MAX_POLL_BOTKEY=kf)
out = subprocess.run([sys.executable, mp, 'results', binf, '--id', 'a1'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, universal_newlines=True).stdout
ok('== a1 «Тема a1»' in out and '• Нет 1 — 2: Анна Смирнова, Сотрудник1 Петров' in out and bk not in out, 'max_poll.py results расшифровал bin ключом владельца', out[:300])
bad = os.path.join(home, 'bk2.txt'); open(bad, 'w').write(secrets.token_hex(32))
out2 = subprocess.run([sys.executable, mp, 'results', binf], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, MAX_POLL_BOTKEY=bad), universal_newlines=True)
ok(out2.returncode != 0 and 'подпись файла не сходится' in out2.stdout, 'чужой ключ — отказ, не мусор')
shutil.rmtree(home)
print('\nALL OK' if not fails else '\nFAILED: %d' % len(fails)); sys.exit(1 if fails else 0)
