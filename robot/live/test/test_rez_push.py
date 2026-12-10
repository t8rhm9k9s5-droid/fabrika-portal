"""Проверка rez_push.py без сети (08.12.2026): python3 -I test/test_rez_push.py → «ALL OK».
Данные — копия rez_push.json (как есть, из трекера 08.12 10:40); временный HOME с ~/.fabrika_max (config.json, groups.json, history_all.json)
и ~/.fabrika_live/imap_1c; API MAX — заглушка (группа, личные чаты, POST — журнал); ящик 1c@ — поддельный IMAP; «сейчас» — подмена now().
Сценарий: вт 08.12 11:00 dry (кто, что, когда) → тихие часы, суббота, праздник → on: 11:00 / 11:05 / 11:10 / 12:00 → ответы письмом,
письмом руководителя, в группе, в личном чате, стоп-файлом, автоответ и письмо до старта — не ответ → 18:00 B2 → потолок писем → новый start."""
import copy, datetime, email.message, json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import mx_ctl as MC, rez_push as RZ

MSK = MC.MSK
NOW = [datetime.datetime(2026, 12, 8, 11, 0, tzinfo=MSK)]
RZ.now = lambda: NOW[0]
fails = []; nok = [0]


def ok(c, what):
    if c: nok[0] += 1; print('  ✓', what)
    else: fails.append(what); print('  FAIL:', what)


def at(d, h, m=0): return datetime.datetime(2026, 12, d, h, m, tzinfo=MSK)


def ms(t): return int(t.timestamp() * 1000)


W = tempfile.mkdtemp(prefix='rez_'); L = os.path.join(W, '.fabrika_live'); M = os.path.join(W, '.fabrika_max'); S = os.path.join(L, 'state')
for d in (L, M, S): os.makedirs(d)
open(os.path.join(L, 'imap_1c'), 'w').write('test pass')
json.dump({'token': 'x', 'owner': {'user_id': 1}, 'bot': {'user_id': 999}}, open(os.path.join(M, 'config.json'), 'w'))
json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}, '200': {'on': True, 'title': 'Производство'}}, open(os.path.join(M, 'groups.json'), 'w'))
SRC = json.load(open(os.path.join(CODE, 'rez_push.json'), encoding='utf-8'))
SRC['cfg'].update({'mail_cap': 300, 'mail_min': 10, 'lead_min': 5, 'mail_run': 100})   # 10.12 ревью P4-31: предел писем за прогон проверяется в test_rev1012_rez.py   # 08.12: логика проверяется на прежних числах; боевые (12 писем, 2 ч / 4 ч) — в rez_push.json
DATA = os.path.join(W, 'rez_push.json'); STOPF = os.path.join(W, 'rez_push_stop.json')
RZ.DATA, RZ.STOP = DATA, STOPF
P = {p['key']: p for p in SRC['people']}
UID = {k: (p['uids'] or [None])[0] for k, p in P.items()}


def put_data(**cfg):
    D = copy.deepcopy(SRC); D['cfg'].update(cfg); json.dump(D, open(DATA, 'w'), ensure_ascii=False); return D


# история группы (max_hist.py): последние сообщения тех, кому лично бот не пишет
H = {'msgs': {}}
for i, k in enumerate(('Сотрудник55', 'Сотрудник23', 'Сотрудник12', 'Сотрудник9', 'Сотрудник56')):
    mid = 'h%d' % i
    H['msgs'][mid] = {'ts': ms(at(5, 10, i)), 'mid': mid, 'uid': UID[k], 'name': k, 'bot': False, 'text': 'отчёт за день', 'rmid': '', 'mentions': []}
json.dump(H, open(os.path.join(M, 'history_all.json'), 'w'), ensure_ascii=False)


# REDACTED_B64_1 заглушка MAX
class Api:
    def __init__(self): self.grp = []; self.dlg = {}; self.posts = []; self.dm_code = {}

    def msg(self, uid, name, text, t, cid='100'):
        x = {'sender': {'user_id': uid, 'name': name}, 'recipient': {'chat_id': int(cid)}, 'timestamp': ms(t), 'body': {'mid': 'g%d' % (len(self.grp) + 1), 'text': text}}
        if cid == '100': self.grp.append(x)
        else: self.dlg.setdefault(cid, []).append(x)

    def __call__(self, token, method, path, query=None, body=None):
        assert token == 'x', 'токен не из config.json'
        if method == 'GET' and path == '/messages':
            c = str(query['chat_id'])
            src = self.grp if c == '100' else self.dlg.get(c, [])
            return 200, {'messages': [x for x in src if x['timestamp'] <= ms(NOW[0])][-int(query.get('count') or 100):]}
        if method == 'POST' and path == '/messages':
            self.posts.append({'t': NOW[0], 'q': dict(query), 'body': body})
            u = query.get('user_id')
            if u is not None:
                code = self.dm_code.get(u, 200)
                if code != 200: return code, {'code': 'chat.not.found'}
                return 200, {'message': {'recipient': {'chat_id': 5000 + int(u) % 1000}, 'body': {'mid': 'dm%d' % len(self.posts)}}}
            return 200, {'message': {'body': {'mid': 'p%d' % len(self.posts)}}}
        return 404, {}


A = Api(); MC.api = A


# REDACTED_B64_1 поддельный IMAP (1c@, «Вся почта»)
class Box:
    def __init__(self): self.m = []                                    # (uid, bytes)

    def add(self, fr, subj, text, t, auto=False):
        e = email.message.EmailMessage(); e['From'] = fr; e['To'] = 'user1@example.org'; e['Subject'] = subj
        e['Date'] = email.utils.format_datetime(t)
        if auto: e['Auto-Submitted'] = 'auto-replied'
        e.set_content(text); self.m.append((len(self.m) + 1, bytes(e)))


BOX = Box(); IMAP_LOG = []
import email.utils


class FakeIMAP:
    untagged_responses = {'UIDVALIDITY': [b'77']}
    def login(self, u, p): IMAP_LOG.append('login ' + u); assert u == 'user1@example.org' and p == 'testpass'
    def list(self): return 'OK', [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/&BBIEQQRP- &BD8EPgRHBEIEMA-"']
    def select(self, box, readonly=False):
        IMAP_LOG.append('select %s ro=%s' % (box, readonly)); assert readonly; return 'OK', [b'1']
    def uid(self, cmd, *a):
        if cmd == 'SEARCH':
            if a[1] == 'UID': lo = int(a[2].split(':')[0]); us = [u for u, _ in BOX.m if u >= lo] or [BOX.m[-1][0]] if BOX.m else []
            else: us = [u for u, _ in BOX.m]
            return 'OK', [' '.join(str(u) for u in us).encode()]
        if cmd == 'FETCH':
            us = [int(x) for x in a[0].split(',')]; out = []
            for u, raw in BOX.m:
                if u not in us: continue
                if 'HEADER.FIELDS' in a[1]:
                    hdr = raw.split(b'\n\n')[0] + b'\r\n\r\n'
                    out += [(('1 (UID %d RFC822.SIZE %d BODY[HEADER.FIELDS (FROM SUBJECT DATE)] {%d}' % (u, len(raw), len(hdr))).encode(), hdr), b')']
                else: out += [(('1 (UID %d BODY[] {%d}' % (u, len(raw))).encode(), raw), b')']
            return 'OK', out
        raise AssertionError('IMAP: ' + cmd)
    def logout(self): pass
    def store(self, *a): raise AssertionError('ящик только для чтения')


RZ.imap_open = lambda: FakeIMAP()
MAILS = []


def mail_send(subj, text, to, cc):
    assert cc == [] and len(to) == 1, 'одно письмо — один адресат, без копий'
    MAILS.append({'t': NOW[0], 'to': to[0], 's': subj, 'x': text}); return 'ok (очередь)'


PUB = {}
jl = lambda n, d, peek=False: json.load(open(os.path.join(S, n), encoding='utf-8')) if os.path.exists(os.path.join(S, n)) else d
def js(n, v): json.dump(v, open(os.path.join(S, n), 'w', encoding='utf-8'), ensure_ascii=False)
LOG = []


def go(t):
    NOW[0] = t
    return RZ.run(L, lambda *a: LOG.append(' '.join(str(x) for x in a)), jl, js, lambda n, o: PUB.__setitem__(n, o), lambda x: x.strftime('%Y-%m-%dT%H:%M'), mail_send)


def st(): return jl(RZ.STN, {})


def reset():
    for f in os.listdir(S): os.remove(os.path.join(S, f))
    del A.posts[:], MAILS[:], A.grp[:]; A.dlg.clear(); A.dm_code.clear(); BOX.m[:] = []
    if os.path.exists(STOPF): os.remove(STOPF)


# ================================================================== 1) сухой прогон 08.12 11:00
print('1) dry: вт 08.12 11:00 — кто, что, когда')
put_data(on=False)
r = go(at(8, 11, 0)); s = st()
ok(r['state'] == 'ok' and not A.posts and not MAILS, 'on=false: в MAX и почту ничего не ушло (state %s)' % r['state'])
dk = {}
for x in s['dry']: dk.setdefault(x['kind'], []).append(x)
dm_to = sorted(json.loads(x['to'])['user_id'] for x in dk.get('dm', []))
want_dm = sorted(P[k]['dm_uid'] for k in P if P[k]['dm_uid'] and any(l['cat'] == 'B1' for l in P[k]['lines']))
ok(dm_to == want_dm, 'лично — только тем, у кого есть допуск и строки B1: %s' % ', '.join(k for k in P if P[k]['dm_uid'] in dm_to))
fb = [x for x in dk.get('group_reply', [])]
ok(len(fb) == 4 and all('chat_id' in x['to'] for x in fb), 'без допуска — ответом в группе на их сообщение: Сотрудник55, Сотрудник23, Сотрудник12, Сотрудник9 (%d)' % len(fb))
ok(len(dk.get('group', [])) == 1 and 'Сотрудник56' not in dk['group'][0]['text'] and 'Сотрудник8' in dk['group'][0]['text'], 'группа: один пост-список, B2-only (Сотрудник56) до 18:00 нет')
mto = sorted(x['to'] for x in dk.get('mail', [])); lto = sorted(x['to'] for x in dk.get('lead', []))
ok('user23@example.org' in mto and 'user17@example.org' in mto and 'user9@example.org' in mto and 'user54@example.org' not in mto, 'письма должникам: Сотрудник12, Сотрудник8, Сотрудник4 — тоже; Сотрудник56 (только B2) — нет')
ok(set(lto) == {'user23@example.org', 'user9@example.org'} and len(lto) == 8, 'руководителям: Сотрудник12 (Сотрудник55, Сотрудник25, Савидова, Сотрудник9), Сотрудник4 (Сотрудник57, Сотрудник62, Сотрудник23, Сотрудник59) — 8 писем')
ok(not any(x['to'] in ('user4@example.org', 'user3@example.org') or '"user_id": 1}' in x['to'] for x in s['dry']), 'владельцу — ничего')
ok(not any(k in json.dumps(s['dry'], ensure_ascii=False) for k in ('Сотрудник48', 'Сотрудник64', 'employee5', 'sale_7@')), 'Сотрудник48, Сотрудник64 — не адресаты')
d1 = dk['dm'][0]['text']
ok('каждые 10 минут' in d1 and '«Резервы — ' in d1 and 'Фабрика · сама, по графику' in d1, 'текст лично: срок, как ответить, подпись')
print('    пример лично:', dk['dm'][0]['text'][:260].replace('\n', ' / '))
print('    пример группе:', dk['group'][0]['text'][:300].replace('\n', ' / '))
print('    письмо руководителю:', dk['lead'][0]['text'][:200].replace('\n', ' / '))
print('    интервал писем: должнику / руководителю, мин:', r.get('every'), '; писем за прогон', r['mail'], '+', r['lead'])
print('    строка сводки:', r['line'])
ok(r['every'][0] >= 10 and r['every'][1] >= 5, 'интервалы не чаще 10 / 5 мин')

# ================================================================== 2) тихие часы, выходной, праздник
print('2) пауза')
for t, what in ((at(8, 19, 5), 'тихие часы 19:05'), (at(9, 6, 50), '06:50'), (at(12, 12, 0), 'суббота 12.12'), (at(31, 12, 0), 'праздник 31.12')):
    n0 = len(st()['dry']); r = go(t)
    ok(r.get('pause') and len(st()['dry']) == n0, '%s — ничего (%s)' % (what, r.get('pause')))

# ================================================================== 3) on: частота
print('3) on=true: частота')
reset(); put_data(on=True)
r = go(at(8, 11, 0))
dms = [p for p in A.posts if 'user_id' in p['q']]; gr = [p for p in A.posts if p['q'].get('chat_id') == '100' and 'link' not in p['body']]
ok(len(dms) == 6 and len(gr) == 1 and r['mail'] > 0, '11:00 — лично %d, пост в группу %d, писем %d + %d' % (len(dms), len(gr), r['mail'], r['lead']))
n_m = len(MAILS)
r = go(at(8, 11, 5)); ok(len(A.posts) == 6 + 1 + 4 and len(MAILS) == n_m, '11:05 — ничего нового')
r = go(at(8, 11, 10)); dms = [p for p in A.posts if 'user_id' in p['q']]; gr = [p for p in A.posts if 'link' not in p['body'] and 'chat_id' in p['q']]
ok(len(dms) == 12 and len(gr) == 1, '11:10 — лично снова (через 10 мин), пост в группу — нет (раз в час)')
r = go(at(8, 12, 0)); gr = [p for p in A.posts if 'link' not in p['body'] and 'chat_id' in p['q']]
ok(len(gr) == 2 and len(MAILS) > n_m, '12:00 — второй пост в группу, письма по интервалу (%d)' % len(MAILS))
ok(st()['p']['Сотрудник57'].get('dlg'), 'диалог с ботом запомнен (chat_id)')

# ================================================================== 4) ответы
print('4) кто ответил')
BOX.add('user58@example.org', 'Re: Резервы — Сотрудник57: нет ответа', 'Добрый день, все отгружены 05.12', at(8, 12, 3))
BOX.add('user9@example.org', 'Re: Невыполненное поручение', 'По резервам Сотрудник59: разберёмся до 10.12, план приложу', at(8, 12, 4))
BOX.add('user60@example.org', 'Автоответ: Резервы — Сотрудник23', 'Я в отпуске', at(8, 12, 5), auto=True)
BOX.add('user18@example.org', 'Резервы', 'по резервам — позже', at(8, 9, 0))                     # до старта 10:40 — не ответ
BOX.add('user25@example.org', 'Счёт', 'пришлите счёт', at(8, 12, 6))                             # без «резерв» — не ответ
A.msg(UID['Сотрудник25'], 'Имя5 Сотрудник25', 'По резервам: Ж0000000343 отгружено 05.12', at(8, 12, 7))
A.msg(UID['Сотрудник55'], 'Имя7 Сотрудник55', 'Добрый день, коллеги', at(8, 12, 8))
A.msg(UID['Сотрудник8'], 'Сотрудник11 Сотрудник8', 'Сниму сегодня всё', at(8, 12, 9), cid=str(st()['p']['Сотрудник8']['dlg']))
json.dump({'stop': [{'who': 'Сотрудник12', 'why': 'ответила Т. В. по телефону'}]}, open(STOPF, 'w'), ensure_ascii=False)
r = go(at(8, 12, 10)); d = st()['done']
ok(set(d) == {'Сотрудник57', 'Сотрудник59', 'Сотрудник25', 'Сотрудник8', 'Сотрудник12'} and 'Сотрудник4' not in d, 'ответили: %s' % ', '.join('%s (%s)' % (k, v['via']) for k, v in sorted(d.items())))
ok(d['Сотрудник59']['via'] == 'mail_lead' and d['Сотрудник57']['via'] == 'mail' and d['Сотрудник25']['via'] == 'group' and d['Сотрудник8']['via'] == 'dm' and d['Сотрудник12']['via'] == 'claude',
   'пути: письмо, письмо руководителя (Сотрудник4 «по Сотрудник59» — ответ за неё, не за себя), группа, личный чат, стоп-файл')
ok('Сотрудник23' not in d and 'Сотрудник55' not in d and 'Сотрудник9' not in d, 'автоответ, письмо до старта, письмо без «резерв», сообщение без «резерв» — не ответ')
ok(any('select' in x and 'ro=True' in x for x in IMAP_LOG), '1c@ — только чтение (EXAMINE)')
n0 = len(A.posts); m0 = len(MAILS)
r = go(at(8, 12, 20))
new = A.posts[n0:]; newm = MAILS[m0:]
stopped_uids = [P[k]['dm_uid'] for k in d if P[k]['dm_uid']]
ok(not any(p['q'].get('user_id') in stopped_uids for p in new), 'ответившим лично больше не пишем')
ok(not any(any(k in m['s'] for k in d) for m in newm), 'ни им, ни руководителю по ним писем нет (%d новых писем)' % len(newm))
ok(any(p['q'].get('user_id') == P['Сотрудник62']['dm_uid'] for p in new), 'остальным — дальше')
gr = [p for p in A.posts if 'link' not in p['body'] and 'chat_id' in p['q']]
r = go(at(8, 13, 0)); gr2 = [p for p in A.posts if 'link' not in p['body'] and 'chat_id' in p['q']]
ok(len(gr2) == len(gr) + 1 and 'Сотрудник57' not in gr2[-1]['body']['text'] and 'Сотрудник62' in gr2[-1]['body']['text'], 'пост в группу — без ответивших')
ok(PUB.get('rez.bin') and any(x['ans'] for x in PUB['rez.bin']['rows']), 'st/rez.bin — ответы для разбора Claude')

# ================================================================== 5) нет диалога → ответом в группе
print('5) нет личного чата')
A.dm_code[P['Сотрудник62']['dm_uid']] = 404
A.msg(UID['Сотрудник62'], 'Сотрудник50 Сотрудник62', 'добрый день', at(8, 13, 1))
r = go(at(8, 13, 10)); last = A.posts[-12:]
ok(st()['p']['Сотрудник62'].get('dm_off') == 1 and any(p['body'].get('link') and 'Сотрудник50' in p['body']['text'] for p in A.posts[-10:]), '404 — ответом на её сообщение в группе')

# ================================================================== 6) B2 с 18:00
print('6) B2')
r = go(at(8, 17, 50)); ok('Сотрудник56' not in r['line'], '17:50 — B2 ещё нет')
r = go(at(8, 18, 0)); ok('Сотрудник56 3' in r['line'] and 'Сотрудник24 3' in r['line'] and 'Михайлов 1' in r['line'], '18:00 — B2: Сотрудник56, Сотрудник24, Михайлов')
ok(any(m['to'] == 'user54@example.org' for m in MAILS if m['t'] == at(8, 18, 0)), 'письмо Сотрудник56 ушло в 18:00')

# ================================================================== 7) потолок писем
print('7) потолок')
reset(); put_data(on=True, mail_cap=7)
for h, mi in ((7, 0), (8, 0), (9, 0), (10, 0), (11, 0)): r = go(at(9, h, mi))
md = st()['mail_day']
ok(len(MAILS) == 7 and md['on'] == 7 and md.get('cap_t'), 'потолок 7 — ровно 7 писем, отметка времени %s' % md.get('cap_t'))
ok(len([p for p in A.posts if p['t'] == at(9, 11, 0) and 'user_id' in p['q']]) > 0, 'после потолка MAX продолжается')
ok('потолок писем достигнут' in r['line'], 'строка сводки: ' + r['line'][-80:])
reset(); put_data(on=True)
r = go(at(9, 7, 0))
act = RZ.active(SRC['people'], at(9, 7, 0), SRC['cfg'], {'done': {}})
Wt = sum((1 if p.get('mail') else 0) + (2 if (p.get('lead') or {}).get('mail') else 0) for p, _ in act)
ok(len(act) == 14 and abs(r['every'][0] - 720.0 * Wt / 300) < 1 and abs(r['every'][1] - 360.0 * Wt / 300) < 1,
   '09.12 07:00, %d человек, W=%d: интервал должнику %s мин (720×W/300), руководителю %s' % (len(act), Wt, r['every'][0], r['every'][1]))
per = {}
for p, _ in act:
    if p.get('mail'): per[p['mail']] = per.get(p['mail'], 0) + 720.0 / r['every'][0]
    lm = (p.get('lead') or {}).get('mail')
    if lm: per[lm] = per.get(lm, 0) + 720.0 / r['every'][1]
print('    писем в сутки по адресам (при 14 должниках):', ', '.join('%s %.0f' % kv for kv in sorted(per.items(), key=lambda kv: -kv[1])), '; всего %.0f' % sum(per.values()))

# ================================================================== 8) новый старт после ответа
print('8) повторно в работу')
reset(); put_data(on=True)
json.dump({'stop': ['Сотрудник57']}, open(STOPF, 'w'), ensure_ascii=False)
r = go(at(9, 10, 0)); ok('Сотрудник57' in st()['done'], 'стоп-файл: Сотрудник57')
os.remove(STOPF)
D = put_data(on=True)
for p in D['people']:
    if p['key'] == 'Сотрудник57': p['start'] = '2026-12-09T10:05'
json.dump(D, open(DATA, 'w'), ensure_ascii=False)
r = go(at(9, 10, 10)); ok(any(p['q'].get('user_id') == P['Сотрудник57']['dm_uid'] and p['t'] == at(9, 10, 10) for p in A.posts), 'новый people[].start — снова напоминания')

shutil.rmtree(W, True)
print('\n%d проверок' % nok[0])
if fails: print('FAILED:', len(fails)); sys.exit(1)
print('ALL OK')
