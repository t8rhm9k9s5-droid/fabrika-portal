"""05.11.2026 шаг 4 — bots_drive.py: обмен робота с ботами Google через Диск 1c@. Диск подменён (FakeGD), сети нет, временный ~/.fabrika_live.
Запуск: cd live && python3 -I test/test_bots_drive.py → «ALL OK <n>»."""
import io, json, os, shutil, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bots_drive as BD

ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)


class FakeGD:
    """веб-приложение Диска: put — перезапись по имени в подпапке «Фабрика — портал»/<sub>; ls — portal:true (корень) или по id; get — по id"""
    def __init__(self):
        self.puts, self.calls = [], []
        self.dirs = {'portal': {}}                      # dir id → {name: {'id', 'data', 'mod', 'dir'}}
        self.fail = False
    def _url(self): return 'https://script.google.com/macros/s/REDACTED_4/exec'
    def mkdir(self, parent, name):
        did = 'd_' + name
        self.dirs.setdefault(parent, {})[name] = {'id': did, 'dir': True, 'mod': '2026-11-05T00:00:00.000Z'}
        self.dirs.setdefault(did, {}); return did
    def put_raw(self, did, name, data, mod='2026-11-05T01:00:00.000Z'):
        self.dirs.setdefault(did, {})[name] = {'id': 'f_%s_%s' % (did, name), 'data': data, 'mod': mod, 'size': len(data)}
    def put_file(self, L, name, data, mime='application/octet-stream', sub=None):
        self.puts.append((name, data, mime, sub))
        if self.fail: return {'ok': False, 'err': 'update 500'}
        did = 'd_' + (sub or 'portal')
        if sub and sub not in self.dirs['portal']: self.mkdir('portal', sub)
        existed = name in self.dirs.setdefault(did, {})
        self.put_raw(did, name, data)
        return {'ok': True, 'id': self.dirs[did][name]['id'], 'updated': existed, 'created': not existed}
    def call(self, L, op, args=None, timeout=90):
        self.calls.append((op, args))
        if op == 'ls':
            did = 'portal' if (args or {}).get('portal') else (args or {}).get('id')
            items = [dict(name=n, **{k: v for k, v in it.items() if k != 'data'}) for n, it in self.dirs.get(did, {}).items()]
            return {'ok': True, 'items': items, 'more': False}
        return {'ok': False, 'err': 'op'}
    def get_file(self, L, fid):
        for did, D in self.dirs.items():
            for n, it in D.items():
                if it['id'] == fid: return {'ok': True, 'name': n, 'data': it['data'], 'mod': it['mod']}
        return {'ok': False, 'err': 'нет'}


def make_home():
    H = tempfile.mkdtemp(prefix='fabrika_bd_')
    L = os.path.join(H, '.fabrika_live'); SITE = os.path.join(H, 'www', 'site')
    for d in ('code', 'state', 'drafts'):
        os.makedirs(os.path.join(L, d))
    os.makedirs(os.path.join(SITE, 'st')); os.makedirs(os.path.join(H, '.wx_cache'))
    return H, L, os.path.join(L, 'code'), SITE


def mk_state(L):
    S = os.path.join(L, 'state')
    def jload(n, d, peek=False):
        try: return json.load(open(os.path.join(S, n), encoding='utf-8'))
        except Exception: return d
    def jsave(n, v): json.dump(v, open(os.path.join(S, n), 'w', encoding='utf-8'), ensure_ascii=False)
    return jload, jsave


logs = []
def log(*a): logs.append(' '.join(str(x) for x in a))
def iso(t): return t.strftime('%Y-%m-%dT%H:%M')

H, L, CODE, SITE = make_home()
jload, jsave = mk_state(L)
G = FakeGD(); BD.GD = G

print('флаг bots_off')
check(BD.off(CODE) is False, 'нет файла — выключен')
open(os.path.join(CODE, 'bots_off.json'), 'w').write('{"off": true, "note": "переключение 05.11"}')
check(BD.off(CODE) is True, 'файл с off:true — включён')
open(os.path.join(CODE, 'bots_off.json'), 'w').write('{"off": false}')
check(BD.off(CODE) is False, '{"off": false} — выключен, файл остаётся')
open(os.path.join(CODE, 'bots_off.json'), 'w').write('не json')
check(BD.off(CODE) is True, 'битый файл — включён (безопаснее: хостинг молчит)')
os.remove(os.path.join(CODE, 'bots_off.json'))

print('робот → «Для ботов»: только нужные файлы, только по изменению, ключи не уходят')
open(os.path.join(SITE, 'st', 'lb.bin'), 'w').write('T14B1.lb-v1'); open(os.path.join(SITE, 'st', 'gl.bin'), 'w').write('T14B1.gl-v1')
open(os.path.join(SITE, 'bd.bin'), 'w').write('T14B1.bd-v1'); open(os.path.join(SITE, 'bot_done.json'), 'w').write('{"done":[]}')
open(os.path.join(SITE, 'sw.js'), 'w').write("/* сайт */ const VERSION = 'v1.28.5-abc123';\n")
open(os.path.join(CODE, 'bot_rules.json'), 'w').write('{"kb":{"how":"norm"}}'); open(os.path.join(CODE, 'k_cmd.txt'), 'w').write('33' * 32)
open(os.path.join(CODE, 'gmail_app_password'), 'w').write('secret'); open(os.path.join(CODE, 'live.py'), 'w').write('# код')
open(os.path.join(H, '.wx_cache', 'fabrika_f.json'), 'w').write('{"alerts":[],"yandex":false}')
r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
names = [p[0] for p in G.puts]
check(r['state'] == 'ok' and r['up'] == 7, 'передано 7 файлов: ' + str(r))
check(set(names) == {'lb.bin', 'bd.bin', 'gl.bin', 'bot_done.json', 'wx_f.json', 'site_ver.json', 'bot_rules.json'}, 'состав: ' + ','.join(names))
check(all(p[3] == 'Для ботов' for p in G.puts), 'все — в «Для ботов»')
check(not any(n in names for n in ('k_cmd.txt', 'gmail_app_password', 'live.py')), 'ключи, пароли и код не уходят')
sv = json.loads([p[1] for p in G.puts if p[0] == 'site_ver.json'][0].decode('utf-8')); check(sv['ver'] == 'v1.28.5-abc123', 'site_ver.json из sw.js')
check([p[2] for p in G.puts if p[0] == 'wx_f.json'][0] == 'application/json', 'wx_f.json как JSON')
check(names.index('lb.bin') < names.index('bot_rules.json'), 'приоритет: оперативные файлы первыми')
n0 = len(G.puts); r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(r['up'] == 0 and len(G.puts) == n0, 'без изменений — ничего не передаётся')
open(os.path.join(SITE, 'st', 'lb.bin'), 'w').write('T14B1.lb-v2'); r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(r['up'] == 1 and G.puts[-1][0] == 'lb.bin' and G.puts[-1][1] == b'T14B1.lb-v2', 'изменился lb.bin — передан только он')
st = jload(BD.STATE_FILE, {}); check(st['sent']['lb.bin']['bytes'] == 11 and 'id' in st['sent']['lb.bin'], 'состояние: sha и id файла')
G.fail = True; open(os.path.join(SITE, 'st', 'lb.bin'), 'w').write('T14B1.lb-v3'); r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(r['state'].startswith('ошибка') and r['up'] == 0, 'Диск не принял — ошибка в состоянии, без исключения')
G.fail = False; r = BD.run(L, CODE, SITE, log, jload, jsave, iso); check(r['up'] == 1, 'после ошибки файл уходит в следующий прогон')
big = os.path.join(SITE, 'st', 'kb.bin'); open(big, 'wb').write(b'T14B1.' + b'x' * 100)
r = BD.run(L, CODE, SITE, log, jload, jsave, iso); check(r['up'] == 1 and G.puts[-1][0] == 'kb.bin', 'kb.bin тоже копируется')

print('боты → робот: «От ботов»')
fid = G.mkdir('portal', 'От ботов')
G.put_raw(fid, 'ev.bin', b'T14B1.ev-sealed', '2026-11-05T02:00:00.000Z')
G.put_raw(fid, 'hb.json', json.dumps({'t': 1762300000, 'gas_t': 1762300000, 'v': 'v44m-1c', 'q': 0, 'fe': 1, 'crit': [], 'd_t': 1762300000, 'extra': 'x'}).encode(), '2026-11-05T02:00:00.000Z')
G.put_raw(fid, 'mx_direct.json', '[{"id":"dm-1","uid":1,"text":"личное"}]'.encode('utf-8'), '2026-11-05T02:00:00.000Z')
G.put_raw(fid, 'evil.json', b'{}', '2026-11-05T02:00:00.000Z')
drid = G.mkdir(fid, 'dr'); G.put_raw(drid, 'abcdefabcdef.json', json.dumps({'id': 'abcdefabcdef', 'text': 'Черновик ответа', 'send': 0}).encode(), '2026-11-05T02:00:00.000Z')
G.put_raw(drid, 'bad name.json', b'{"text":"x"}')
r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(r['down'] == 4, 'принято 4 (ev, hb, mx_direct, черновик): ' + str(r))
check(open(os.path.join(SITE, 'st', 'ev.bin'), 'rb').read() == b'T14B1.ev-sealed', 'ev.bin → st/ev.bin')
hb = json.load(open(os.path.join(L, 'state', 'gas_hb.json'))); check(hb['t'] == 1762300000 and hb['v'] == 'v44m-1c' and hb['src'] == 'gdrive' and 'extra' not in hb, 'hb.json → state/gas_hb.json (поля сторожа)')
check(os.path.exists(os.path.join(L, 'state', 'mx_direct_from_bots.json')) and not os.path.exists(os.path.join(SITE, 'st', 'mx_direct.json')) and not os.path.exists(os.path.join(CODE, 'mx_direct.json')), 'mx_direct.json — в state, не на сайт и не в код')
dr = json.load(open(os.path.join(L, 'drafts', 'in', 'abcdefabcdef.json'))); check(dr['id'] == 'abcdefabcdef' and dr['text'] == 'Черновик ответа' and dr['send'] == 0 and dr['got'] > 0, 'dr/ → drafts/in (формат st/dr.php)')
check(not os.path.exists(os.path.join(L, 'drafts', 'in', 'bad name.json')) and not os.path.exists(os.path.join(SITE, 'st', 'evil.json')), 'чужие имена не принимаются')
r = BD.run(L, CODE, SITE, log, jload, jsave, iso); check(r['down'] == 0, 'без изменений на Диске — ничего не читается')
G.put_raw(fid, 'ev.bin', 'не шифр'.encode('utf-8'), '2026-11-05T03:00:00.000Z'); r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(r['down'] == 0 and open(os.path.join(SITE, 'st', 'ev.bin'), 'rb').read() == b'T14B1.ev-sealed', 'ev.bin без T14B1 — не кладётся на сайт')
G.put_raw(fid, 'hb.json', '{"t":"не число"}'.encode('utf-8'), '2026-11-05T03:00:00.000Z'); r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(json.load(open(os.path.join(L, 'state', 'gas_hb.json')))['t'] == 1762300000, 'битый hb.json не портит отметку сторожа')
ls_before = len([c for c in G.calls if c[0] == 'ls']); BD.run(L, CODE, SITE, log, jload, jsave, iso)
check(len([c for c in G.calls if c[0] == 'ls']) - ls_before == 2, 'за прогон — два ls (От ботов и dr), id папок запомнены')

print('флаг: install → max_send/mail_send в очереди для ботов, очереди уходят на Диск первыми')
class Live: pass
live = Live(); live.CFG = {'alert_to': ['user4@example.org']}
live.max_send = lambda text: 'MAX настоящий'; live.mail_send = lambda *a, **k: 'SMTP настоящий'
check(BD.install(live, L, CODE) is False and live.max_send('x') == 'MAX настоящий', 'без флага — не подменяется')
open(os.path.join(CODE, 'bots_off.json'), 'w').write('{"off": true}')
check(BD.install(live, L, CODE) is True, 'с флагом — подменено')
r1 = live.mail_send('Фабрика: не пришли отчёты за 04.11', 'Фабрика: не пришли отчёты за 04.11\nПДО — нет')
r2 = live.max_send('Фабрика: не пришли отчёты за 04.11\nПДО — нет')
A = json.load(open(os.path.join(L, 'state', BD.ALERTS_FILE)))
check(r1.startswith('ok') and r2.startswith('ok') and len(A['items']) == 1 and A['items'][0]['subj'].startswith('Фабрика: не пришли') and A['items'][0]['id'].startswith('ra-'), 'оповещение (письмо+MAX с одним текстом) — одна запись')
live.mail_send('Фабрика: другое', 'другой текст')
check(len(json.load(open(os.path.join(L, 'state', BD.ALERTS_FILE)))['items']) == 2, 'другое оповещение — вторая запись')
r3 = live.mail_send('Остатки на 05.11', 'текст письма', ['user22@example.org'], ['user1@example.org'], [('остатки.xlsx', b'\x00\x01' * 10, 'application/vnd.ms-excel'), ('big.bin', b'z' * (BD.MAX_ATT + 1), None)])
M = json.load(open(os.path.join(L, 'state', BD.MAIL_FILE)))
m = M['items'][0]
check(r3.startswith('ok') and len(M['items']) == 1 and m['to'] == ['user22@example.org'] and m['cc'] == ['user1@example.org'] and m['reply_to'] == 'user1@example.org', 'письмо адресату — в очередь писем, ответ на 1c@ (itm@ не используется)')  # 03.12.2026 ревью п.1: reply_to по умолчанию 1c@
check(len(m['att']) == 1 and m['att'][0]['name'] == 'остатки.xlsx' and m['att'][0]['mime'] == 'application/vnd.ms-excel' and 'big.bin' in m['text'], 'вложение в base64; слишком большое — отметка в письме')
r = BD.run(L, CODE, SITE, log, jload, jsave, iso)
pn = [p[0] for p in G.puts[-2:]]
check(r['up'] == 2 and set(pn) == {'robot_alerts.json', 'robot_mail.json'} and r['off'] is True, 'очереди ушли в «Для ботов»: ' + ','.join(pn))
RA = json.loads([p[1] for p in G.puts if p[0] == 'robot_alerts.json'][-1].decode('utf-8')); check(len(RA['items']) == 2 and RA['items'][0]['text'].startswith('Фабрика: не пришли'), 'robot_alerts.json для бота')
RM = json.loads([p[1] for p in G.puts if p[0] == 'robot_mail.json'][-1].decode('utf-8')); check(RM['items'][0]['subject'] == 'Остатки на 05.11' and RM['items'][0]['id'].startswith('rm-'), 'robot_mail.json для бота')
r = BD.run(L, CODE, SITE, log, jload, jsave, iso); check(r['up'] == 0, 'очереди без изменений — повторно не уходят')
live.max_send('Фабрика: не пришли отчёты за 04.11\nПДО — нет'); check(len(json.load(open(os.path.join(L, 'state', BD.ALERTS_FILE)))['items']) == 2, 'тот же текст в течение часа — не дублируется')

print('без адреса Диска — тихо')
class NoUrl(FakeGD):
    def _url(self): return ''
BD.GD = NoUrl(); r = BD.run(L, CODE, SITE, log, jload, jsave, iso); check('нет адреса' in r['state'], 'нет gdrive_1c.json → состояние без исключения')

shutil.rmtree(H, ignore_errors=True)
print('ALL OK', ok)
