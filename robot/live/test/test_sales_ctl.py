"""30.10.2026, пользователь: «user52@example.org — на особый контроль … вопросы по ним Сотрудник4, Сотрудник8 и Сотрудник12»; опрос «Робот: напоминание и вам сводка».
sales_ctl: запросы клиентов через sales@, ответ сотрудника с клиентом или sales@ в получателях, 4 и 8 рабочих часов — напоминание, сводка владельцу 08:50."""
import os as _os; _os.environ['FABRIKA_LEADERS'] = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'leaders_four.json')   # 03.11.2026: список «без вопросов» — прежние четверо (FR-080 — в test_leaders.py)
import datetime, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import sales_ctl as SC
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
MSK = SC.MSK
T = lambda d, h, m=0: datetime.datetime(2026, 11, d, h, m, tzinfo=MSK)
_cfg0 = SC.load_cfg
SC.load_cfg = lambda path=None: dict(_cfg0(path), on=True, leaders_too=False)   # 28.11.2026: в выкладке on=false (контроль ведёт бот MAX) — прогоны проверяют сам механизм
cfg = SC.load_cfg()
if os.path.exists(SC.CFG_FILE): check(_cfg0().get('on') is False and _cfg0().get('cc') == [] and _cfg0().get('leaders_too') is True, 'настройки выкладки: on=false (без дубля с ботом MAX), без копии itm@, троим')
check(cfg['to'] == ['user9@example.org', 'user17@example.org', 'user23@example.org'] and cfg['hours'] == 4 and cfg['from'] == '2026-10-31', 'настройки: Сотрудник4, Сотрудник8, Сотрудник12; 4 ч; с 31.10')
# рабочее время: пн–пт 09–18, 04.11 — праздник
check(SC.work_mins(T(2, 10), T(2, 14), cfg) == 240, '02.11 10:00 → 14:00 = 4 ч')
check(SC.work_mins(T(3, 16), T(5, 11), cfg) == 240, '03.11 16:00 → 05.11 11:00 = 4 ч (04.11 праздник)')
check(SC.due_at(T(3, 16), 240, cfg) == T(5, 11), 'срок 4 ч от 03.11 16:00 — 05.11 11:00')
check(SC.due_at(T(6, 17), 240, cfg) == T(9, 12), 'пятница 06.11 17:00 → понедельник 09.11 12:00')
check(SC.work_mins(datetime.datetime(2026, 10, 31, 12, 0, tzinfo=MSK), T(2, 9, 30), cfg) == 30, 'письмо в субботу — отсчёт с понедельника 09:00')
check(SC.tkey('[sales] Fwd: Покупка 500 стульев ИСО') == SC.tkey('Re: [sales] Fwd:  Покупка 500 стульев ИСО') == 'покупка 500 стульев исо', 'ключ переписки без Re/Fwd/[sales]')
check(bool(SC.ASK.search('Добрый день! Нужен счёт на 30 стульев')) and not SC.ASK.search('Спасибо, получили'), 'вопрос/просьба')
check(bool(SC.OFFER.search('Наша компания предлагает услуги по продвижению сайта')), 'реклама — не запрос')

def C(t, key, f, n, ask=True, re_=False, offer=False, mid=None, x='текст'):
    return {'k': 'c', 't': SC.iso_(t), 'key': key, 'mid': mid or SC.h16(key + SC.iso_(t)), 'rc': {'user52@example.org'}, 'f': f, 'n': n, 's': ('Re: ' if re_ else '') + '[sales] ' + key,
            're': re_, 'refs': set(), 'ask': ask, 'offer': offer, 'x': x, 'dom': f.split('@')[1]}
def S(t, key, f, n, rc, refs=()):
    return {'k': 's', 't': SC.iso_(t), 'key': key, 'mid': SC.h16('s' + key + SC.iso_(t)), 'rc': set(rc), 'f': f, 'n': n, 's': 'Re: [sales] ' + key, 're': True, 'refs': set(refs)}
msgs = [
    C(T(2, 10), 'стулья исо 500', 'user183@example.org', 'Болотова Имя8', mid='A'),                                       # без ответа
    C(T(2, 11), 'счет на самба', 'user184@example.org', 'Скоробогатая Сотрудник49', mid='B'),
    S(T(2, 12), 'счет на самба', 'user23@example.org', 'Сотрудник12 Сотрудник54', ['user184@example.org', 'user52@example.org']),            # ответ клиенту
    C(T(2, 11, 30), 'упд в эдо', 'user185@example.org', 'Главбух', mid='C'),
    S(T(2, 11, 40), 'упд в эдо', 'user4@example.org', 'Сотрудник20 Сотрудник33', ['user17@example.org']),                           # пересылка коллеге — не ответ
    C(T(2, 9, 30), 'продвижение сайта', 'user186@example.org', 'Промо', offer=True, mid='D'),                                     # реклама
    C(T(2, 13), 'счет на самба', 'user184@example.org', 'Скоробогатая Сотрудник49', ask=False, re_=True, mid='E'),                     # «спасибо» после ответа
    C(datetime.datetime(2026, 10, 29, 10, 0, tzinfo=MSK), 'старое', 'user136@example.org', 'Старый', mid='F'),                          # до from — письмо владельца 30.10
]
req = SC.threads(msgs, cfg)
check(set(req) == {'A', 'B', 'C'}, 'запросы: Eventeam, СГС, Винтовкин (реклама, «спасибо» и письмо до 31.10 — не запросы)')
check(req['B']['ans'] and req['B']['ans']['n'] == 'Сотрудник12 Сотрудник54' and not req['A']['ans'] and not req['C']['ans'], 'ответ — письмо сотрудника клиенту/с sales@')
check(req['C']['fwd'] == ['Сотрудник20 Сотрудник33'], 'пересылка коллеге — в «переслано», запрос открыт')
msgs2 = msgs + [C(T(2, 15), 'счет на самба', 'user184@example.org', 'Скоробогатая Сотрудник49', re_=True, mid='G')]
check('G' in SC.threads(msgs2, cfg) and not SC.threads(msgs2, cfg)['G']['ans'], 'новый вопрос клиента после ответа — новый запрос')
msgs3 = msgs + [S(T(2, 16), 'упд в эдо', 'user23@example.org', 'Сотрудник12 Сотрудник54', ['user52@example.org'])]
check(SC.threads(msgs3, cfg)['C']['ans']['t'] == '2026-11-02T16:00', 'ответ, пересланный на sales@, закрывает запрос')

# прогоны: напоминания 4 и 8 ч, не больше двух, только в рабочее окно; сводка 08:50
DB = {}
jload = lambda n, d=None: DB.get(n, d)
jsave = lambda n, v: DB.__setitem__(n, v)
mails = []
ms = lambda subject, text, to=None, cc=None, att=None, html=None, reply_to=None: mails.append({'s': subject, 'x': text, 'to': list(to or []), 'cc': list(cc or [])}) or 'ok (test)'
log = lambda *a: None
iso = SC.iso_
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 13, 50), msgs=msgs)
check(not mails and r['open'] == 2 and r['req'] == 3, '13:50 — меньше 4 ч, писем нет; открыто 2 из 3')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 14, 10), msgs=msgs)
check(len(mails) == 1 and mails[0]['to'] == cfg['to'] and 'Болотова' in mails[0]['x'] and 'Главбух' not in mails[0]['x'], '14:10 — напоминание Сотрудник4, Сотрудник8, Сотрудник12 по Eventeam')
check('user52@example.org в копию' in mails[0]['x'] and mails[0]['s'].startswith('sales@: 1 запрос'), 'текст: ставить sales@ в копию')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 15, 40), msgs=msgs)
check(len(mails) == 2 and 'Главбух' in mails[1]['x'] and 'Переслано: Сотрудник20 Сотрудник33' in mails[1]['x'] and 'Болотова' not in mails[1]['x'], '15:40 — Винтовкин (переслано, ответа клиенту нет); Eventeam повторно не шлём')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 18, 30), msgs=msgs)
check(len(mails) == 2, 'после 18:00 — не пишем')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(3, 8, 55), msgs=msgs)
check(len(mails) == 3 and mails[2]['to'] == ['user1@example.org'] and  # 03.12.2026 ревью: sales_ctl owner — 1c@, не itm@
       'Без ответа клиенту' in mails[2]['x'] and 'Напоминаний: 1' in mails[2]['x'], '03.11 08:55 — сводка владельцу (на 1c@): открытые и напоминания')
check('За 02.11 отвечено: 1' in mails[2]['x'] and 'Сотрудник2 запросов за 02.11: 3' in mails[2]['x'], 'сводка: вчера отвечено 1, новых 3')
check(mails[2]['s'] == 'sales@ на 03.11: без ответа — 2', 'тема сводки')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(3, 9, 10), msgs=msgs)
check(len(mails) == 4 and 'Повторно' in mails[3]['x'] and 'Болотова' in mails[3]['x'] and 'Главбух' not in mails[3]['x'], '03.11 09:10 — повторно по Eventeam (8 ч 10 мин)')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(3, 13, 0), msgs=msgs)
check(len(mails) == 5 and 'Повторно' in mails[4]['x'] and 'Главбух' in mails[4]['x'], '03.11 13:00 — повторно по Винтовкину')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(3, 17, 0), msgs=msgs)
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(4, 9, 0), msgs=msgs)
check(len(mails) == 5, '04.11 (праздник) — ни напоминаний, ни сводки')
r = SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(5, 11, 0), msgs=msgs)
check(len(mails) == 6 and mails[5]['s'].startswith('sales@ на 05.11') and 'За 03.11 отвечено' not in mails[5]['x'], '05.11 — только сводка (вчера рабочий — 03.11, ответов не было); больше двух напоминаний нет')
check(not any('@' in str(v) for v in (DB['sales_ctl.json']['req'] or {}).values()), 'в состоянии — без почтовых адресов')
# 28.11.2026: копия itm@ сама не ставится (правило 25.11) — только cc из настроек
import mail_q as MQ
o = MQ.send_1c
MQ.send_1c = lambda: True
check(SC.cc_owner(cfg) == [] and SC.cc_owner(dict(cfg, cc=['user23@example.org'])) == ['user23@example.org'], 'send="1c" — без копии itm@; cc — из настроек')
MQ.send_1c = o
check(all(not m['cc'] for m in mails), 'напоминания ушли без копии itm@')
# on=false — только записи
DB.clear(); mails.clear()
o = SC.load_cfg
SC.load_cfg = lambda path=None: dict(o(), on=False)   # o — уже с on=True (выше)
SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 14, 10), msgs=msgs)
SC.load_cfg = o
check(not mails and DB['sales_ctl.json']['dry'][0]['k'] == 'mail:sales_rem', 'on=false — письма не уходят, запись dry')

# разбор почты (scan): поддельный IMAP — папки, поиск, заголовки и тело
import imaplib, tempfile
from email.message import EmailMessage
def mk(frm, to, subj, dt, mid, body, irt='', cc='', extra=None):
    m = EmailMessage(); m['From'] = frm; m['To'] = to; m['Subject'] = subj; m['Date'] = dt; m['Message-ID'] = mid
    if cc: m['Cc'] = cc
    if irt: m['In-Reply-To'] = irt; m['References'] = irt
    for k, v in (extra or {}).items(): m[k] = v
    m.set_content(body); return m.as_bytes()
BOX = {'INBOX': [mk('Сотрудник1 Пётр <user187@example.org>', 'user52@example.org', '[sales] Нужен счёт на 20 стульев Самба', 'Mon, 02 Nov 2026 10:00:00 +0300', '<user188@example.org>', 'Добрый день! Прошу выставить счёт на 20 стульев Самба. Тел. +7 000 000-00-12'),
                 mk('1C <user2@example.org>', 'user52@example.org', '[sales] Покупные товары', 'Mon, 02 Nov 2026 08:00:00 +0300', '<user189@example.org>', 'отчёт'),
                 mk('Кто-то <user136@example.org>', 'user4@example.org', 'Другое письмо', 'Mon, 02 Nov 2026 09:00:00 +0300', '<user190@example.org>', 'Вопрос?')],
       '&BB8EQAQ+BDQEMAQ2BDg- &BB4EHw-': [mk('Промо <user191@example.org>', 'user52@example.org', '[sales] Продвижение', 'Mon, 02 Nov 2026 09:30:00 +0300', '<user192@example.org>', 'Наша компания предлагает услуги по продвижению сайтов', extra={'List-Unsubscribe': '<mailto:user193@example.org>'}),
                 mk('Сотрудник12 Сотрудник54 <user23@example.org>', 'user187@example.org', 'Re: [sales] Нужен счёт на 20 стульев Самба', 'Mon, 02 Nov 2026 11:00:00 +0300', '<user194@example.org>', 'Счёт во вложении', irt='<user188@example.org>', cc='user52@example.org')],
       'Spam': [mk('x <user195@example.org>', 'user52@example.org', '[sales] spam', 'Mon, 02 Nov 2026 09:00:00 +0300', '<user196@example.org>', 'spam')]}
class FakeM:
    def __init__(self, *a, **k): self.cur = None; FakeM.log = []
    def login(self, u, p): FakeM.log.append(('login', u))
    def list(self): return 'OK', [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren) "/" "&BB8EQAQ+BDQEMAQ2BDg- &BB4EHw-"', b'(\\HasNoChildren \\Junk) "/" "Spam"']
    def select(self, raw, readonly=False):
        assert readonly; self.cur = raw.strip('"'); return 'OK', [b'1']
    def uid(self, cmd, *a):
        msgs = BOX[self.cur]
        if cmd == 'SEARCH':
            q = ' '.join(x for x in a if x)
            if 'OR' in q: return 'BAD', [b'']                       # сервер без OR — три простых поиска
            hit = []
            for i, raw in enumerate(msgs, 1):
                txt = raw.decode('utf-8', 'replace')
                if ('[sales]' in q and '[sales]' in txt) or ('TO' in q and 'To: sales@' in txt) or ('CC' in q and 'Cc: sales@' in txt): hit.append(str(i))
            return 'OK', [' '.join(hit).encode()]
        u = int(a[0]); raw = msgs[u - 1]
        if 'HEADER' in a[1]: return 'OK', [(b'%d (RFC822.SIZE %d BODY[HEADER] {1}' % (u, len(raw)), raw.split(b'\n\n')[0] + b'\n\n'), b')']
        FakeM.log.append(('body', u)); return 'OK', [(b'%d (BODY[] {1}' % u, raw), b')']
    def logout(self): pass
oi, op, og, o1, olk = imaplib.IMAP4_SSL, SC.IT.password, SC.IT.gas, SC.IT.only_1c, SC.IT.imap_lock
imaplib.IMAP4_SSL = FakeM; SC.IT.password = lambda L: 'x'; SC.IT.gas = lambda: False; SC.IT.only_1c = lambda: False
tmpd = tempfile.mkdtemp(); SC.IT.imap_lock = lambda L, w=20: open(os.path.join(tmpd, 'lk'), 'a+')
cache = {}
stt, got = SC.scan(tmpd, {}, cfg, cache, datetime.date(2026, 10, 25))
check(stt['mail'] == 'ok' and stt.get('simple') and stt['folders'] == 2, 'scan: папки без «Спама», поиск без OR — три простых')
check(sorted(m['k'] for m in got) == ['c', 's'] and all('1c@' not in m['f'] for m in got), 'scan: запрос клиента и ответ Сотрудник12; 1С, реклама с отпиской и письмо без sales@ — мимо')
c = [m for m in got if m['k'] == 'c'][0]
check(c['ask'] and not c['offer'] and '[тел.]' in c['x'] and '912' not in c['x'], 'scan: просьба, начало письма без телефона')
rq = SC.threads(got, dict(cfg, **{'from': '2026-11-01'}))
check(len(rq) == 1 and list(rq.values())[0]['ans']['n'] == 'Сотрудник12 Сотрудник54', 'scan → запрос отвечен Сотрудник12 (клиент в Кому, sales@ в копии)')
n_body = sum(1 for x in FakeM.log if x[0] == 'body')
SC.scan(tmpd, {}, cfg, cache, datetime.date(2026, 10, 25))
check(sum(1 for x in FakeM.log if x[0] == 'body') == 0 and n_body == 1, 'scan: тело письма клиента — один раз (дальше из кэша)')
# 28.11.2026 (K22): read="1c" — ящик 1c@ (Gmail, «Вся почта»), itm@ не открывается; read=off — ничего не открывается
BOX['[Gmail]/All Mail'] = BOX['INBOX'] + BOX['&BB8EQAQ+BDQEMAQ2BDg- &BB4EHw-']
FakeM.list = lambda self: ('OK', [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\All) "/" "[Gmail]/All Mail"', b'(\\HasNoChildren \\Junk) "/" "[Gmail]/Spam"'])
import itm_arch as IA
opw = IA.pw_1c; IA.pw_1c = lambda L: 'p1c'
SC.IT.only_1c = lambda: True; SC.IT.password = lambda L: (_ for _ in ()).throw(AssertionError('пароль itm@ не нужен'))
stt, got = SC.scan(tmpd, {}, cfg, {}, datetime.date(2026, 10, 25))
check(stt['box'] == '1c' and stt['folders'] == 1 and ('login', 'user1@example.org') in FakeM.log and not any(x[0] == 'login' and 'itm@' in x[1] for x in FakeM.log),
      'read=1c: только 1c@, папка «Вся почта», пароль itm@ не берётся')
check(sorted(m['k'] for m in got) == ['c', 's'], 'read=1c: запрос клиента и ответ Сотрудник12 из копий в 1c@')
SC.IT.only_1c = lambda: False; ooff = SC.IT.off; SC.IT.off = lambda: True
check(SC.box(tmpd, {})[0] is None, 'read=off (настройки не прочитаны) — itm@ не открывается')
SC.IT.off = ooff; IA.pw_1c = opw
# leaders_too: руководителям из leaders.json — тоже
oLD = SC.LD.mails; SC.LD.mails = lambda: {'user17@example.org', 'user23@example.org'}
DB.clear(); mails.clear()
SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 14, 10), msgs=msgs)
check(mails and mails[0]['to'] == ['user9@example.org'], 'leaders_too=false — только Сотрудник4 (Сотрудник8 и Сотрудник12 — руководство)')
o2 = SC.load_cfg; SC.load_cfg = lambda path=None: dict(o2(), leaders_too=True)
DB.clear(); mails.clear()
SC.run('/tmp', {}, log, jload, jsave, iso, ms, now=T(2, 14, 10), msgs=msgs)
check(mails and mails[0]['to'] == cfg['to'], 'leaders_too=true — троим, как в поручении 30.10')
SC.load_cfg = o2; SC.LD.mails = oLD
imaplib.IMAP4_SSL, SC.IT.password, SC.IT.gas, SC.IT.only_1c, SC.IT.imap_lock = oi, op, og, o1, olk
SC.load_cfg = _cfg0
print('OK', ok)
