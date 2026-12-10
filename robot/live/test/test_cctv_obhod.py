# -*- coding: utf-8 -*-
# 28.11.2026, реестр №434: режим обхода охраны (отметки «обход начал/закончил» из группы охраны MAX) — cctv.py + bots_drive.py.
# Запуск: python3 test/test_cctv_obhod.py (из папки с cctv.py). Сеть и Диск не нужны.
import sys, os, json, shutil, tempfile, datetime, base64
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cctv as CC, bots_drive as BD

ok = 0
def chk(c, s, extra=''):
    global ok; assert c, s + ' → ' + str(extra)[:600]; ok += 1; print('  ✓', s)

IP = {'1': '249', '2': '250'}
def ev(t, name, ch=50, kind='Пересечение линии', nvr='2'):
    """строка реестра писем — как письмо регистратора Dahua с cctv@"""
    d, h = t.split(' ')
    x = ('Трев. событие: %s / № входного канала тревоги: %d / Имя канала тревожного входа: %s / Начало(Время)): %s/%s/%s %s / IP адрес: 10.0.0.%s'
         % (kind, ch, name, d[8:10], d[5:7], d[:4], h, IP[nvr]))
    return {'fr': CC.FROM, 't': t.replace(' ', 'T')[:16], 's': 'NVR ALERT', 'x': x, 'mid': 'm%s%s' % (name, t), 'a': []}

def mk(a, t, who='Петров П.', src='max'): return {'a': a, 't': t, 'who': who, 'src': src}

def run(now, events, marks=None, mark='2026-11-27T12:00:00', pull=None):
    L = tempfile.mkdtemp(prefix='cctv_obhod_')
    os.makedirs(os.path.join(L, 'state'))
    with open(os.path.join(L, 'state', 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
        for r in events: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    S = {'cctv.json': {'mark': mark}}
    if marks is not None: S[CC.OBHOD_FILE] = {'t': now, 'marks': marks}
    def jload(n, d, peek=False): return json.loads(json.dumps(S[n])) if n in S else d
    def jsave(n, v): S[n] = v
    P, A, LOG = {}, [], []
    def publish(n, o): P[n] = o
    def publish_file(sha, raw): return True
    def alert(key, text, critical=False): A.append((key, text)); return 'ok'
    CC.PULL = (lambda L_, jl, lg: pull(S)) if pull else (lambda *a: False)
    res = CC.run(L, lambda *a: LOG.append(a), jload, jsave, publish, publish_file, alert,
                 datetime.datetime.strptime(now, '%Y-%m-%dT%H:%M:%S'), None)
    shutil.rmtree(L, ignore_errors=True)
    items = {(i['name'], i['t'][11:16]): i for i in P['cam.bin']['items']}
    return res, P['cam.bin'], A, items

print('1) график без отметок — как до правки (обходы и перерывы GUARD)')
same = all(bool(CC.guard_src('2026-11-28T%02d:%02d:00' % (h, m), '050_Периметр', [])) == any(x <= '%02d:%02d' % (h, m) < y for x, y in CC.ROUNDS)
           for h in range(24) for m in range(60))
chk(same, 'периметр без отметок: глушат только обходы по графику, перерывы — нет (решение Т. В. 10.12)')
same = all(bool(CC.guard_src('2026-11-28T%02d:%02d:00' % (h, m), '001_Первый этаж', [])) == CC._guard('2026-11-28T%02d:%02d:00' % (h, m))
           for h in range(24) for m in range(60))
chk(same, 'то же для помещения')
res, cam, A, it = run('2026-11-28T23:00:00', [ev('2026-11-28 21:10:00', '050_Периметр'), ev('2026-11-28 22:30:00', '063_Периметр', 63),
                                              ev('2026-11-28 21:55:00', '047_Ворота', 47)])
chk(it[('050_Периметр', '21:10')]['gsrc'] == 's' and it[('050_Периметр', '21:10')]['guard'], 'событие 21:10 — обход по графику', it)
chk(it[('047_Ворота', '21:55')]['gsrc'] is None, 'событие 21:55 ворота — перерыв не глушит (10.12)', it)
chk(len(A) == 2 and any('063_Периметр' in x[1] for x in A) and any('047_Ворота' in x[1] for x in A), 'тревоги: 22:30 периметр и 21:55 ворота', A)
chk(cam['obhod']['now'] is None and cam['obhod']['list'] == [], 'отметок нет — «идёт обход» не показывается', cam['obhod'])

res, cam, A, it = run('2026-12-11T03:50:00', [ev('2026-12-11 03:30:00', '050_Периметр'), ev('2026-12-11 03:30:00', '007_Склад', 7, 'Движение', '1')])
chk(it[('007_Склад', '03:30')]['gsrc'] == 'b' and len(A) == 1 and '050_Периметр' in A[0][1], 'перерыв 03:30: склад — тихо, периметр — тревога', A)

E10 = [ev('2026-12-11 %s:00' % hm, n, ch, 'Движение', nv) for hm in ('02:00', '03:30') for n, ch, nv in
       (('054_Гараж', 54, '2'), ('024_Хозарсенал', 24, '1'), ('009_Выход на погрузку', 9, '2'), ('017_Вагончики', 17, '1'),
        ('023_Курилка_1', 23, '1'), ('003_Часовня', 3, '1'), ('007_Склад', 7, '1'), ('050_Периметр', 50, '2'))]
res, cam, A, it = run('2026-12-11T03:50:00', E10, mark='2026-12-11T01:00:00')
loud = sorted({x[1].split('камера ')[1].split(' ')[0] for x in A})
chk(loud == sorted(['054_Гараж', '024_Хозарсенал', '009_Выход', '050_Периметр']), 'решение 10.12: гараж, арсенал, погрузка, периметр — тревога; вагончики, курилка, часовня, склад — тихо', loud)
chk(sum(1 for x in A if 'в 02:00' in x[1]) == 4 and len(A) == CC.NIGHT_MAX, '02:00 — 4 тревоги; всего за ночь не больше NIGHT_MAX', A)
res, cam, A, it = run('2026-12-11T03:50:00', [e for e in E10 if '03:30' in e['t'].replace('T', ' ')], mark='2026-12-11T01:00:00')
loud = sorted({x[1].split('камера ')[1].split(' ')[0] for x in A})
chk(loud == sorted(['054_Гараж', '024_Хозарсенал', '009_Выход', '050_Периметр']), 'перерыв 03:30: гараж, арсенал, погрузка, периметр — тревога; склад, вагончики, курилка, часовня — тихо', loud)

print('2) отметки «начал 21:40 / закончил 22:20» — окно вместо обхода 21:00 по графику')
marks = [mk('start', '2026-11-28T21:40:05'), mk('end', '2026-11-28T22:20:30', who='Сидоров С.', src='btn')]
E = [ev('2026-11-28 21:45:00', '050_Периметр'), ev('2026-11-28 22:10:00', '063_Периметр', 63), ev('2026-11-28 21:45:00', '001_Первый этаж', 1, 'Движение', '1'),
     ev('2026-11-28 21:10:00', '048_Периметр', 48), ev('2026-11-28 22:25:00', '044_Проходная', 44)]
res, cam, A, it = run('2026-11-28T23:00:00', E, marks)
chk(it[('050_Периметр', '21:45')]['gsrc'] == 'm' and it[('063_Периметр', '22:10')]['gsrc'] == 'm', 'камеры маршрута в окне — «обход» по отметке', it)
chk(it[('001_Первый этаж', '21:45')]['gsrc'] is None and it[('001_Первый этаж', '21:45')]['key'], 'помещение (не маршрут) в окне — обычное событие, вопрос Сотрудник19', it)
chk(it[('048_Периметр', '21:10')]['gsrc'] is None, 'обход 21:00 по графику заменён отметкой 21:40 — 21:10 уже не обход', it)
cams = sorted(a[1].split(' — ')[0] for a in A)
chk(len(A) == 2 and any('048_Периметр' in a[1] for a in A) and any('044_Проходная' in a[1] for a in A), 'тревоги: 21:10 (до обхода) и 22:25 (после «закончил»), в окне — нет', A)
o = cam['obhod']['list'][0]
chk(o['t0'] == '2026-11-28T21:40' and o['t1'] == '2026-11-28T22:20' and o['how'] == 'end' and o['who'] == 'Петров П.' and o['who1'] == 'Сидоров С.' and o['n'] == 2,
    'журнал обходов: 21:40–22:20, кто начал/закончил, 2 события маршрута', o)
chk(cam['obhod']['now'] is None and cam['obhod']['plan'] is None, 'в 23:00 обход не идёт', cam['obhod'])

print('3) «начал» без «закончил»: окно открыто не дольше часа; страница — «идёт обход»')
res, cam, A, it = run('2026-11-29T00:20:00', [ev('2026-11-29 00:10:00', '050_Периметр'), ev('2026-11-29 00:10:00', '016_Сборка Престиж', 16, 'Движение')],
                      [mk('start', '2026-11-28T23:55:00')])
chk(it[('050_Периметр', '00:10')]['gsrc'] == 'm' and not A, 'окно с 23:55 открыто — по маршруту тревоги нет', (it, A))
chk(it[('016_Сборка Престиж', '00:10')]['gsrc'] is None, 'обход 00:00 по графику заменён — помещение в 00:10 не «обход»', it)
n = cam['obhod']['now']
chk(n and n['t0'] == '2026-11-28T23:55' and n['t1'] == '2026-11-29T00:55' and n['who'] == 'Петров П.', '«идёт обход» с 23:55, не дольше 00:55', cam['obhod'])
chk(cam['obhod']['list'][0]['how'] == 'open', 'в журнале — «идёт»', cam['obhod'])
res, cam, A, it = run('2026-11-28T23:30:00', [ev('2026-11-28 22:30:00', '050_Периметр')], [mk('start', '2026-11-28T21:00:00')])
chk(it[('050_Периметр', '22:30')]['gsrc'] is None and len(A) == 1, 'забытое «закончил»: через час окно закрыто, 22:30 — тревога', (it, A))
chk(cam['obhod']['list'][0]['how'] == 'cap' and cam['obhod']['now'] is None, 'в журнале — «закрыт через час»', cam['obhod'])

print('4) «закончил» без «начал» и мусор — не окно')
W = CC.obhod_windows([mk('end', '2026-11-28T22:00:00'), {'a': 'start'}, 'x', {'a': 'stop', 't': '2026-11-28T22:00:00'}], '2026-11-28T23:00:00')
chk(W == [], 'нет окон', W)
W = CC.obhod_windows([mk('start', '2026-11-28T21:00:00'), mk('start', '2026-11-28T21:10:00', who='Сотрудник1'), mk('end', '2026-11-28T21:30:00')], '2026-11-28T23:00:00')
chk(len(W) == 1 and W[0]['who'] == 'Петров П.' and W[0]['t1'].strftime('%H:%M') == '21:30', 'повторное «начал» — то же окно', W)

print('5) по графику сейчас обход, отметки нет — страница показывает «по графику»')
res, cam, A, it = run('2026-11-28T21:12:00', [ev('2026-11-28 21:05:00', '050_Периметр')])
chk(cam['obhod']['plan'] == {'t0': '2026-11-28T21:00', 't1': '2026-11-28T21:30'} and cam['obhod']['now'] is None, 'plan 21:00–21:30', cam['obhod'])
res, cam, A, it = run('2026-11-28T21:12:00', [ev('2026-11-28 21:05:00', '050_Периметр')], [mk('start', '2026-11-28T21:08:00')])
chk(cam['obhod']['plan'] is None and cam['obhod']['now']['t0'] == '2026-11-28T21:08', 'есть отметка — график не показывается, идёт обход по отметке', cam['obhod'])
chk(it[('050_Периметр', '21:05')]['gsrc'] is None and len(A) == 1, '21:05 до отметки 21:08 (график 21:00 заменён) — тревога', (it, A))

print('6) отметка ещё не пришла с Диска: робот забирает её сам перед тревогой')
def pull_ok(S): S[CC.OBHOD_FILE] = {'t': '2026-11-28T21:41:00', 'marks': [mk('start', '2026-11-28T21:40:00')]}; return True
calls = []
def pull_cnt(S): calls.append(1); return pull_ok(S)
res, cam, A, it = run('2026-11-28T21:50:00', [ev('2026-11-28 21:45:00', '050_Периметр')], None, pull=pull_cnt)
chk(not A and res.get('obhod_pull') and it[('050_Периметр', '21:45')]['gsrc'] == 'm' and len(calls) == 1, 'забрал отметку — тревоги нет, один запрос к Диску', (A, res))
calls[:] = []
res, cam, A, it = run('2026-11-28T23:00:00', [ev('2026-11-28 22:30:00', '050_Периметр'), ev('2026-11-28 14:00:00', '050_Периметр')], None, pull=pull_cnt)
chk(not calls and len(A) == 1, 'вдали от обходов по графику (22:30) Диск не спрашивает, тревога сразу', (calls, A))
res, cam, A, it = run('2026-11-28T21:50:00', [ev('2026-11-28 21:45:00', '050_Периметр')], None, pull=lambda S: False)
chk(len(A) == 1, 'Диск не ответил — тревога (безопасная сторона)', A)

print('6б) 10.12 ревью P4-46: неиспользуемая publish_now (st/obhod.bin) удалена')
chk(not hasattr(CC, 'publish_now'), 'publish_now нет', None)

print('7) bots_drive: obhod.json из «От ботов» → state/obhod_from_bots.json')
L = tempfile.mkdtemp(prefix='bd_obhod_'); os.makedirs(os.path.join(L, 'state'))
raw = json.dumps({'t': '2026-11-28T21:41:00', 'marks': [mk('start', '2026-11-28T21:40:00'), {'a': 'hack', 't': 'x'}, 'x',
                                                         dict(mk('end', '2026-11-28T22:00:00'), uid=123, extra='y' * 500)]}, ensure_ascii=False).encode('utf-8')
chk('obhod.json' in BD.DOWN and BD._store(L, None, 'obhod.json', raw, lambda *a: None), '_store принимает obhod.json')
j = json.load(open(os.path.join(L, 'state', 'obhod_from_bots.json'), encoding='utf-8'))
chk(len(j['marks']) == 2 and set(j['marks'][1]) == {'a', 't', 'who', 'src'}, 'в state — только start/end и поля a, t, who, src', j)
chk(not BD._store(L, None, 'obhod.json', b'{"marks": 5}', lambda *a: None) and not BD._store(L, None, 'obhod.json', b'not json', lambda *a: None), 'битый файл — отказ')
class G:
    n = []
    @staticmethod
    def _url(): return 'https://x'
    @staticmethod
    def call(L, op, a=None, timeout=90):
        G.n.append((op, timeout))
        if op == 'ls': return {'ok': True, 'items': [{'name': 'hb.json', 'id': 'h'}, {'name': 'obhod.json', 'id': 'o', 'size': len(raw)}]}
        if op == 'get': return {'ok': True, 'b64': base64.b64encode(raw).decode()}
BD.GD = G
os.remove(os.path.join(L, 'state', 'obhod_from_bots.json'))
jl = lambda n, d, peek=False: {'id:portal/От ботов': 'F'} if n == BD.STATE_FILE else d
chk(BD.pull(L, 'obhod.json', jl, lambda *a: None) and os.path.exists(os.path.join(L, 'state', 'obhod_from_bots.json')), 'pull: файл забран сразу')
chk(all(t <= 30 for _, t in G.n), 'pull: ожидание Диска ≤ 30 с', G.n)
chk(not BD.pull(L, 'ev.bin', jl, lambda *a: None) and not BD.pull(L, 'obhod.json', lambda n, d, peek=False: d, lambda *a: None), 'pull: только obhod.json и только при известной папке')
shutil.rmtree(L, ignore_errors=True)
print('ALL OK', ok)
