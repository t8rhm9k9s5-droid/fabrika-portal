# -*- coding: utf-8 -*-
# 28.11.2026, решение Т. В. «Обходы охраны: куда их отправлять в MAX?» → «Только тревоги» (cctv.py obhod_check / obhod_notify, bots_drive obhod_dm.json).
# Обычные обходы — никуда (только cam.bin → obhod); пропуск / опоздание > нормы / нет «закончил» / отметки пропали — утром Сотрудник19 лично
# (state/obhod_dm.json для бота MAX), Т. В. — вечером одним оповещением, если тревоги были; одна тревога — один раз.
# Образцы: ночь 27→28.11.2026 — события камер из st/cam.bin портала (как есть: время, камера, канал, регистратор).
# CAM_JSON=<расшифрованный cam.json> — дополнительно прогон по всем событиям за 3 суток. Запуск: python3 test/test_obhod_alerts.py. Сеть не нужна.
import sys, os, json, shutil, tempfile, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cctv as CC, bots_drive as BD

ok = 0
def chk(c, s, extra=''):
    global ok; assert c, s + ' → ' + str(extra)[:900]; ok += 1; print('  ✓', s)

NIGHT = [('2026-11-27 20:00:09', '011_Парковка', 11, '2'),
         ('2026-11-27 20:00:22', '011_Парковка', 11, '2'),
         ('2026-11-27 20:00:27', '050_Периметр', 50, '2'),
         ('2026-11-27 20:00:34', '052_Ворота', 52, '2'),
         ('2026-11-27 20:02:50', '011_Парковка', 11, '2'),
         ('2026-11-27 20:03:05', '001_Первый этаж', 1, '1'),
         ('2026-11-27 20:05:48', '011_Парковка', 11, '2'),
         ('2026-11-27 20:06:55', '052_Ворота', 52, '2'),
         ('2026-11-27 20:06:57', '052_Ворота', 52, '2'),
         ('2026-11-27 20:09:04', '052_Ворота', 52, '2'),
         ('2026-11-27 20:10:03', '011_Парковка', 11, '2'),
         ('2026-11-27 20:12:50', '011_Парковка', 11, '2'),
         ('2026-11-27 20:15:59', '011_Парковка', 11, '2'),
         ('2026-11-27 20:24:03', '011_Парковка', 11, '2'),
         ('2026-11-27 20:24:38', '016_Сборка Престиж', 16, '2'),
         ('2026-11-27 20:25:09', '011_Парковка', 11, '2'),
         ('2026-11-27 20:27:58', '011_Парковка', 11, '2'),
         ('2026-11-27 20:30:14', '011_Парковка', 11, '2'),
         ('2026-11-27 20:32:20', '011_Парковка', 11, '2'),
         ('2026-11-27 20:44:08', '001_Первый этаж', 1, '1'),
         ('2026-11-27 20:46:50', '011_Парковка', 11, '2'),
         ('2026-11-27 20:50:18', '011_Парковка', 11, '2'),
         ('2026-11-27 20:52:28', '011_Парковка', 11, '2'),
         ('2026-11-27 20:56:44', '011_Парковка', 11, '2'),
         ('2026-11-27 20:57:24', '052_Ворота', 52, '2'),
         ('2026-11-27 20:59:27', '011_Парковка', 11, '2'),
         ('2026-11-27 21:01:32', '011_Парковка', 11, '2'),
         ('2026-11-27 21:02:11', '011_Парковка', 11, '2'),
         ('2026-11-27 21:06:22', '011_Парковка', 11, '2'),
         ('2026-11-27 21:10:26', '011_Парковка', 11, '2'),
         ('2026-11-27 21:16:59', '011_Парковка', 11, '2'),
         ('2026-11-27 21:20:26', '052_Ворота', 52, '2'),
         ('2026-11-27 21:23:02', '011_Парковка', 11, '2'),
         ('2026-11-27 21:27:38', '011_Парковка', 11, '2'),
         ('2026-11-27 21:31:11', '011_Парковка', 11, '2'),
         ('2026-11-27 21:43:32', '011_Парковка', 11, '2'),
         ('2026-11-27 21:52:19', '011_Парковка', 11, '2'),
         ('2026-11-27 22:31:31', '011_Парковка', 11, '2'),
         ('2026-11-27 22:38:39', '011_Парковка', 11, '2'),
         ('2026-11-27 22:44:31', '011_Парковка', 11, '2'),
         ('2026-11-27 22:48:38', '011_Парковка', 11, '2'),
         ('2026-11-27 23:36:32', '011_Парковка', 11, '2'),
         ('2026-11-28 02:14:44', '011_Парковка', 11, '2'),
         ('2026-11-28 03:56:25', '001_Первый этаж', 1, '1'),
         ('2026-11-28 05:21:31', '011_Парковка', 11, '2'),
         ('2026-11-28 05:55:28', '011_Парковка', 11, '2'),
         ('2026-11-28 05:56:13', '001_Первый этаж', 1, '1'),
         ('2026-11-28 06:04:19', '011_Парковка', 11, '2'),
         ('2026-11-28 06:21:56', '011_Парковка', 11, '2'),
         ('2026-11-28 06:31:55', '011_Парковка', 11, '2'),
         ('2026-11-28 06:40:13', '011_Парковка', 11, '2'),
         ('2026-11-28 06:49:00', '052_Ворота', 52, '2'),
         ('2026-11-28 06:50:21', '011_Парковка', 11, '2')]

IP = {'1': '249', '2': '250'}
def row(t, name, ch, nvr, kind='Движение'):
    d, h = t.split(' ')
    x = ('Трев. событие: %s / № входного канала тревоги: %d / Имя канала тревожного входа: %s / Начало(Время)): %s/%s/%s %s / IP адрес: 10.0.0.%s'
         % (kind, ch, name, d[8:10], d[5:7], d[:4], h, IP[nvr]))
    return {'fr': CC.FROM, 't': t.replace(' ', 'T')[:16], 's': 'NVR ALERT', 'x': x, 'mid': 'm%s%s' % (name, t), 'a': []}

def mk(a, t, who='Петров П.'): return {'a': a, 't': t, 'who': who, 'src': 'max'}

class Box:
    """состояние робота между прогонами: state/*.json (jload/jsave), оповещения Т. В. (alert), письма (mail_send)"""
    def __init__(self, rows, marks=None):
        self.rows, self.S, self.A, self.M = rows, {'cctv.json': {'mark': '2026-11-27T12:00:00'}}, [], []
        if marks is not None: self.S[CC.OBHOD_FILE] = {'t': '', 'marks': marks}
    def run(self, now, mod=CC):
        L = tempfile.mkdtemp(prefix='obhod_al_'); os.makedirs(os.path.join(L, 'state'))
        with open(os.path.join(L, 'state', 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
            for r in self.rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
        S, P = self.S, {}
        def jload(n, d, peek=False): return json.loads(json.dumps(S[n])) if n in S else d
        def jsave(n, v): S[n] = json.loads(json.dumps(v))
        def alert(key, text, critical=False): self.A.append((now, key, text, critical)); return 'ok (Диск → бот Google)'
        def mail_send(subj, text, to=None, cc=None, **k): self.M.append((now, subj, to, cc)); return 'ok (очередь)'
        if hasattr(mod, 'PULL'): mod.PULL = lambda *a: False
        res = mod.run(L, lambda *a: None, jload, jsave, lambda n, o: P.__setitem__(n, o), lambda sha, raw: True, alert,
                      datetime.datetime.strptime(now, '%Y-%m-%dT%H:%M:%S'), mail_send)
        shutil.rmtree(L, ignore_errors=True)
        return res, P['cam.bin']
    def dm(self): return self.S.get(CC.OBHOD_DM_FILE) or []
    def ob_alerts(self): return [a for a in self.A if a[1].startswith('obhod')]

ROWS = [row(*r) for r in NIGHT]

print('1) сейчас (отметок нет) — по образцам ночи 27→28.11 ничего нового не уходит; прежние тревоги камер те же, что до правки')
import importlib.util
spec = importlib.util.spec_from_file_location('cctv_old', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cctv.before-obhod2811.py'))
OLD = None
if spec and os.path.exists(spec.origin):
    OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)
for now in ('2026-11-27T23:00:00', '2026-11-28T03:00:00', '2026-11-28T07:45:00', '2026-11-28T19:30:00'):
    b = Box(ROWS); b.run('2026-11-27T20:30:00'); res, cam = b.run(now)
    chk(not b.dm() and not b.ob_alerts(), now + ': ни сообщения Сотрудник19, ни оповещения Т. В. об обходах', (b.dm(), b.ob_alerts()))
    chk(cam['obhod']['alerts'] == [] and res['obhod'].get('al') == 0, now + ': в cam.bin тревог обходов нет', cam['obhod'])
    if OLD:
        o = Box(ROWS); o.run('2026-11-27T20:30:00', OLD); o.run(now, OLD)
        chk([a[1] for a in b.A] == [a[1] for a in o.A] and [m[1:] for m in b.M] == [m[1:] for m in o.M],
            now + ': оповещения и письма камер — как в cctv.before-obhod2811.py', (b.A, o.A, b.M, o.M))

print('2) нормальная ночь по образцам: отметки рядом с реальными событиями маршрута (21:20 ворота, 06:49 ворота) — никуда ничего')
good = [mk('start', '2026-11-27T21:02:00'), mk('end', '2026-11-27T21:29:00'), mk('start', '2026-11-28T00:05:00'), mk('end', '2026-11-28T00:31:00'),
        mk('start', '2026-11-28T04:00:00'), mk('end', '2026-11-28T04:27:00'), mk('start', '2026-11-28T06:10:00'), mk('end', '2026-11-28T06:40:00')]
b = Box(ROWS, good)
for now in ('2026-11-27T22:00:00', '2026-11-28T01:30:00', '2026-11-28T05:30:00', '2026-11-28T07:35:00', '2026-11-28T08:10:00', '2026-11-28T19:25:00', '2026-11-28T19:45:00'):
    res, cam = b.run(now)
chk(not b.dm() and not b.ob_alerts(), 'ночь без отклонений: Сотрудник19 и Т. В. — ничего', (b.dm(), b.ob_alerts()))
chk(len(cam['obhod']['list']) == 4 and cam['obhod']['alerts'] == [], 'на портале (cam.bin) — 4 обхода, тревог нет', cam['obhod'])
chk(not any(m for m in b.M if 'бход' in m[1]), 'писем об обходах нет', b.M)
chk(it_g := [i for i in cam['items'] if i['name'] == '052_Ворота' and i['t'][11:16] == '21:20' and i['gsrc'] == 'm'], 'ворота 21:20 — в окне отметки «обход»', cam['items'][:3])

print('3) ночь с отклонениями: 00:00 нет отметки, 04:00 начат в 04:32, 06:00 начат 06:04 без «закончил», 21:00 начат 21:10 (в норме)')
bad = [mk('start', '2026-11-27T21:10:00'), mk('end', '2026-11-27T21:35:00'), mk('start', '2026-11-28T04:32:00', 'Сидоров С.'), mk('end', '2026-11-28T05:01:00'),
       mk('start', '2026-11-28T06:04:00', 'Сотрудник1 И.')]
b = Box(ROWS, bad)
for now in ('2026-11-27T22:00:00', '2026-11-28T01:30:00', '2026-11-28T03:10:00', '2026-11-28T05:55:00', '2026-11-28T07:20:00'):
    res, cam = b.run(now)
chk(not b.dm() and not b.ob_alerts(), 'ночью ничего не шлётся (итог ночи — утром)', (b.dm(), b.ob_alerts()))
ks = sorted(v['k'] for v in b.S['cctv.json']['obal'].values())
chk(ks == ['late', 'miss', 'open'], 'найдены ровно 3 тревоги: пропуск 00:00, опоздание 04:00, нет «закончил» 06:00', b.S['cctv.json']['obal'])
res, cam = b.run('2026-11-28T07:31:00')
D = b.dm()
chk(len(D) == 1 and D[0]['id'] == 'obhod-2026-11-28' and D[0]['name'] == 'Сотрудник19' and D[0]['mail'] == 'user10@example.org' and D[0]['at'] == '2026-11-28T08:00', 'утром — одна запись для бота MAX: Сотрудник19 лично, запасной адрес security@', D)
t = D[0]['text']
chk('обход 00:00 — не отмечен' in t and 'обход 04:00 — начат в 04:32, на 32 мин позже (норма — до 15 мин), отметил Сидоров С.' in t and 'обход 06:00 — начат в 06:04 (Сотрудник1 И.)' in t and '21:00' not in t, 'текст: три отклонения, обход 21:10 (в норме) не упомянут', t)
chk('cc' not in D[0] and 'itm@' not in json.dumps(D, ensure_ascii=False), 'без копий, itm@ нет', D)
chk(not b.ob_alerts(), 'Т. В. утром ничего не получает', b.A)
for now in ('2026-11-28T07:40:00', '2026-11-28T09:00:00', '2026-11-28T15:00:00'):
    b.run(now)
chk(len(b.dm()) == 1, 'повторные прогоны днём — вторая запись не появляется', b.dm())
b.S['mx_direct_from_bots.json'] = {'t': '2026-11-28T08:05', 'direct': {'obhod-2026-11-28': {'t': '2026-11-28T08:05', 'st': 'sent', 'who': 'Сотрудник52 Сотрудник19'}}}
b.run('2026-11-28T19:21:00')
E = b.ob_alerts()
chk(len(E) == 1 and E[0][1] == 'obhod_eve:2026-11-28' and not E[0][3] and 'тревоги за сутки (3)' in E[0][2] and 'Сотрудник19 С. В.: лично в MAX' in E[0][2], 'вечером — одно оповещение Т. В. (не срочное): 3 тревоги, Сотрудник19 доставлено лично', E)
b.run('2026-11-28T19:35:00'); b.run('2026-11-28T19:55:00')
chk(len(b.ob_alerts()) == 1, 'вечером второй раз не шлётся', b.ob_alerts())
res, cam = b.run('2026-11-28T21:00:00')
chk(len(cam['obhod']['alerts']) == 3 and all(a['dm'] for a in cam['obhod']['alerts']), 'на портале — 3 тревоги с отметкой «сообщено»', cam['obhod']['alerts'])

print('4) следующая ночь нормальная — ничего нового; письмо вместо MAX отражается в вечернем тексте')
b.S[CC.OBHOD_FILE]['marks'] += [mk('start', '2026-11-28T21:00:00'), mk('end', '2026-11-28T21:25:00'), mk('start', '2026-11-29T00:00:00'), mk('end', '2026-11-29T00:25:00'),
                               mk('start', '2026-11-29T04:05:00'), mk('end', '2026-11-29T04:30:00'), mk('start', '2026-11-29T06:00:00'), mk('end', '2026-11-29T06:26:00')]
for now in ('2026-11-29T02:00:00', '2026-11-29T07:31:00', '2026-11-29T19:22:00'):
    b.run(now)
chk(len(b.dm()) == 1 and len(b.ob_alerts()) == 1, 'ночь 28→29 без отклонений: новых сообщений нет', (b.dm(), b.ob_alerts()))
b2 = Box(ROWS, [mk('start', '2026-11-27T21:00:00'), mk('end', '2026-11-27T21:30:00')])
for now in ('2026-11-28T07:31:00',): b2.run(now)
b2.S['mx_direct_from_bots.json'] = {'direct': {'obhod-2026-11-28': {'st': 'mail', 'err': 'нет среди участников групп бота'}}}
b2.run('2026-11-28T19:30:00')
E = b2.ob_alerts()
chk(len(E) == 1 and 'письмом на security@ (бот у него не подключён)' in E[0][2] and 'тревоги за сутки (3)' in E[0][2], 'бот у Сотрудник19 не подключён — Т. В. видит «письмом на security@»', E)
chk('За ночь 27.11→28.11 нет' not in b2.dm()[0]['text'], 'ночь с одной отметкой — не «ни одной отметки»', b2.dm())

print('5) отметки пропали: вся ночь без отметок → «ни одной отметки»; 3 суток без отметок — одна тревога «отметки не приходят», дальше тишина')
b = Box(ROWS, [mk('start', '2026-11-26T21:00:00'), mk('end', '2026-11-26T21:25:00'), mk('start', '2026-11-27T00:00:00'), mk('end', '2026-11-27T00:20:00'),
               mk('start', '2026-11-27T04:00:00'), mk('end', '2026-11-27T04:20:00'), mk('start', '2026-11-27T06:00:00'), mk('end', '2026-11-27T06:20:00')])
b.run('2026-11-28T07:31:00')
chk(len(b.dm()) == 1 and 'нет ни одной отметки' in b.dm()[0]['text'] and b.dm()[0]['text'].count('не отмечен') == 4, 'ночь 27→28 без отметок: 4 пропуска и строка о возможном сбое', b.dm())
b.run('2026-11-29T07:31:00')
n_dm = len(b.dm())
b.run('2026-11-30T07:31:00')                     # последняя отметка 27.11 06:20 + 3 суток
chk(len(b.dm()) == n_dm + 1 and 'отметок обходов нет с 27.11 06:20' in b.dm()[-1]['text'] and 'не отмечен' not in b.dm()[-1]['text'],
    '30.11: одна тревога «отметки не приходят» (без пропусков)', b.dm()[-1]['text'])
b.run('2026-12-01T07:31:00'); b.run('2026-12-02T07:31:00'); b.run('2026-12-03T07:31:00')
al = b.S['cctv.json']['obal']
chk(sum(1 for v in al.values() if v['k'] == 'stop') == 1, 'тревога «отметки не приходят» — одна', al)
chk(len(b.dm()) == n_dm + 1, 'после неё сообщений о пропусках больше нет', [x['id'] for x in b.dm()])
b.S[CC.OBHOD_FILE]['marks'] = [mk('start', '2026-12-03T21:00:00'), mk('end', '2026-12-03T21:20:00')]
b.run('2026-12-04T07:31:00')
txt = b.dm()[-1]['text']
chk(b.dm()[-1]['id'] == 'obhod-2026-12-04' and 'ночь 03.12→04.12, обход 00:00' in txt and '02.12→03.12' not in txt, 'отметки вернулись: учёт заново с первой отметки, старые ночи не поднимаются', txt)

print('6) bots_drive: obhod_dm.json из state уходит в «Для ботов» (бот MAX)')
L = tempfile.mkdtemp(prefix='obhod_bd_'); os.makedirs(os.path.join(L, 'state'))
with open(os.path.join(L, 'state', 'obhod_dm.json'), 'w', encoding='utf-8') as f: json.dump([{'id': 'obhod-x', 'name': 'Сотрудник19', 'text': 'т'}], f, ensure_ascii=False)
chk(('obhod_dm.json', 'state') in BD.FILES and BD._read_src(L, L, 'obhod_dm.json', 'state'), 'obhod_dm.json — в списке выгрузки и читается из state/')
chk(BD._read_src(L, L, 'nope.json', 'state') is None, 'нет файла — None')
shutil.rmtree(L, ignore_errors=True)

cj = os.environ.get('CAM_JSON')
if cj and os.path.exists(cj):
    print('7) все события за 3 суток из st/cam.bin (CAM_JSON) — без отметок ничего нового, с отметками по графику — тоже')
    c = json.load(open(cj, encoding='utf-8'))
    R = [row(i['t'][:19].replace('T', ' '), i['name'], i['ch'] if i['ch'] is not None else 0, '1' if str(i.get('nvr')).endswith('1') else '2') for i in reversed(c['items'])]
    b = Box(R); b.S['cctv.json']['mark'] = c['t'] + ':00'; res, cam = b.run(c['t'] + ':30')
    chk(not b.dm() and not b.ob_alerts() and cam['obhod']['alerts'] == [], 'реальные 3 суток, отметок нет: тревог обходов нет (%d событий)' % len(R))
    days = sorted({i['t'][:10] for i in c['items']})
    M = []
    for d in days:
        for a, e in CC.ROUNDS:
            M += [mk('start', d + 'T' + a + ':00'), mk('end', d + 'T' + e[:3] + '25:00')]
    b = Box(R, M); b.S['cctv.json']['mark'] = c['t'] + ':00'; b.run(c['t'] + ':30')
    chk(not b.dm() and not b.ob_alerts(), 'реальные 3 суток, все обходы отмечены вовремя: ничего не уходит')
print('ALL OK', ok)
