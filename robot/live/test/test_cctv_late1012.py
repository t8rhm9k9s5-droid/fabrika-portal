# 10.12.2026 аудит: опоздавшее письмо / отстающие часы второго регистратора — тревога не теряется; повтор не шлётся
import sys, os, json, tempfile, shutil, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cctv as CC
IP = {'1': '249', '2': '250'}
def ev(t, name, ch=50, kind='Пересечение линии', nvr='2'):
    d, h = t.split(' ')
    x = ('Трев. событие: %s / № входного канала тревоги: %d / Имя канала тревожного входа: %s / Начало(Время)): %s/%s/%s %s / IP адрес: 10.0.0.%s'
         % (kind, ch, name, d[8:10], d[5:7], d[:4], h, IP[nvr]))
    return {'fr': CC.FROM, 't': t.replace(' ', 'T')[:16], 's': 'NVR ALERT', 'x': x, 'mid': 'm%s%s' % (name, t), 'a': []}
S = {'cctv.json': {'mark': '2026-12-10T01:00:00'}}
def run(now, events):
    L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'state'))
    with open(os.path.join(L, 'state', 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
        for r in events: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    A = []
    jl = lambda n, d, peek=False: json.loads(json.dumps(S[n])) if n in S else d
    def js(n, v): S[n] = v
    CC.PULL = lambda *a: False
    CC.run(L, lambda *a: None, jl, js, lambda n, o: None, lambda s, r: True, lambda k, t, critical=False: A.append(k) or 'ok',
           datetime.datetime.strptime(now, '%Y-%m-%dT%H:%M:%S'), None)
    shutil.rmtree(L, ignore_errors=True); return A
E1 = [ev('2026-12-10 02:30:00', '050_Периметр', 50, nvr='2')]
A = run('2026-12-10T02:40:00', E1); assert len(A) == 1, A                       # первый прогон после выкладки — по mark
E2 = E1 + [ev('2026-12-10 02:27:00', '012_Забор', 12, nvr='1')]                # второй регистратор, часы отстают / письмо опоздало
A = run('2026-12-10T02:50:00', E2); assert len(A) == 1 and '012_Забор' in A[0], A
A = run('2026-12-10T03:00:00', E2); assert A == [], A                           # повтор не шлётся
E3 = E2 + [ev('2026-12-09 18:00:00', '013_Забор', 13, nvr='1')]                # старое (>6 ч) — не тревога
A = run('2026-12-10T03:10:00', E3); assert A == [], A
assert len(S['cctv.json']['seen']) == 3, S['cctv.json']['seen']
print('ALL OK')
