"""30.10.2026, пользователь: «ИТМ и Бостимур — мои ящики, к хостингу никакого отношения … 1С оставь на хостинге» —
code/mail_cfg.json {"send": "1c", "read": "1c"}:
  • ящик itm@ (imap.mail.ru, smtp.mail.ru) и Gmail cfg.json → mail НЕ открываются ни одним блоком (вызов — ловушка);
  • отчёты читаются из 1c@ (imap.gmail.com, логин user1@example.org), письма офисов продаж — тоже из 1c@ (без двойного счёта);
  • письма уходят только через smtp.gmail.com с логином 1c@; «ответ от имени владельца» (from_name) — отказ без сети."""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('1c', '1c', cfg={'mail_1c': 'user1@example.org'})
T, FL, C = M['T'], M['FL'], M['C']
open(os.path.join(FL, 'imap_1c'), 'w').write('pass-1c')
inner = r'''
import datetime, email, email.policy, json, os, sys, time
from email.message import EmailMessage
TRAP, LOG = [], []
class Trap(BaseException): pass
STORED = []
def mk(frm, subj, date, mid, att=None):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user4@example.org'; m['Subject'] = subj; m['Date'] = date; m['Message-ID'] = mid
    m.set_content('текст отчёта')
    if att: m.add_attachment(att[1], maintype='application', subtype='pdf', filename=att[0])
    return m.as_bytes()
D = email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1))
BOX = {'INBOX': [(1, mk('Сотрудник47 <user54@example.org>', 'Отчёт ОП ЕКБ 29.10', D, '<user170@example.org>')),
                 (2, mk('Экономист <user22@example.org>', 'Гальваника ОКТЯБРЬ 2026', D, '<user171@example.org>', ('Гальваника ОКТЯБРЬ 2026.pdf', b'%PDF-1.4 g')))]}
class FakeGmail:
    def __init__(self, host, port, ssl_context=None):
        if host != 'imap.gmail.com': TRAP.append('IMAP ' + host); raise Trap(host)
        self.cur = None; self.untagged_responses = {'UIDVALIDITY': [b'7']}
    def login(self, u, p):
        LOG.append(('imap-login', u))
        if u != 'user1@example.org': TRAP.append('IMAP login ' + u); raise Trap(u)
        return 'OK', [b'']
    def logout(self): return 'BYE', [b'']
    def capability(self): return 'OK', [b'IMAP4rev1 MOVE']
    def list(self): return 'OK', [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/All Mail"']
    def select(self, raw, readonly=False):
        self.cur = raw.strip('"'); return ('OK', [b'2']) if self.cur in BOX else ('NO', [b''])
    def uid(self, cmd, *a):
        ms = BOX.get(self.cur, [])
        if cmd == 'SEARCH': return 'OK', [' '.join(str(u) for u, _ in ms).encode()]
        if cmd == 'FETCH':
            u = int(a[0]); raw = dict(ms)[u]
            if 'HEADER' in a[1]: return 'OK', [(('%d (UID %d RFC822.SIZE %d BODY[HEADER] {1}' % (u, u, len(raw))).encode(), raw.split(b'\n\n')[0]), b')']
            return 'OK', [(('%d (UID %d BODY[] {%d}' % (u, u, len(raw))).encode(), raw), b')']
        if cmd in ('STORE', 'MOVE'): STORED.append((self.cur, cmd) + a); return 'OK', []   # 19.11.2026: разобранное из «Входящих» 1c@ — в свою папку
        raise Trap('uid ' + cmd)
class FakeSMTP:
    def __init__(self, host, port, timeout=None, context=None):
        if host != 'smtp.gmail.com': TRAP.append('SMTP ' + host); raise Trap(host)
    def login(self, u, p): LOG.append(('smtp-login', u)); return (235, b'ok')
    def send_message(self, m): LOG.append(('smtp-from', str(m['From']))); return {}
    def quit(self): pass
def trap(name):
    def f(*a, **k): TRAP.append(name); raise Trap(name)
    return f
import imaplib, smtplib, socket, subprocess
imaplib.IMAP4_SSL = FakeGmail; imaplib.IMAP4 = trap('imaplib.IMAP4')
smtplib.SMTP = trap('smtplib.SMTP'); smtplib.SMTP_SSL = FakeSMTP
socket.create_connection = trap('socket.create_connection')
_run = subprocess.run
subprocess.run = lambda args, *a, **k: trap('sendmail')() if 'sendmail' in str(args[0]) else _run(args, *a, **k)
import live, mail_q as MQ, itm as IT, itm_arch as IA, itm_sort as IS, itm_ytd as IY, unans as UA, sales_rep as SR, mail_pkg as MKP
R = {'mode': MQ.mode(), 'fetch': live.fetch_mail({})}
R['smtp'] = live._smtp_send('Тема', 'текст', ['user23@example.org'])
R['smtp_owner'] = live._smtp_send('Re: x', 'ответ', ['user9@example.org'], from_name='Сотрудник33 Сотрудник20')
R['itm'] = IT.run(live.L, live.CFG, lambda raw: [], live.log, live.jload, live.jsave, live.publish)
R['arch'] = IA.run(live.L, live.CFG, lambda raw: [], live.log, live.jload, live.jsave)
got = []
R['arch_1c'] = IA.run_1c(live.L, live.CFG, lambda raw: got.append(str(email.message_from_bytes(raw, policy=email.policy.default)['Subject'])) or [{'k': 'galv', 'date': '2026-10-29'}], live.log, live.jload, live.jsave)
R['ingested'] = got
R['stored'] = [list(x) for x in STORED]
R['sort'] = IS.run(live.L, live.CFG, live.log, live.jload, live.jsave)
R['ytd'] = IY.run(live.L, live.CFG, live.IG, live.BO, live.OUTD, live.log, live.jload, live.jsave, live.publish)
R['unans'] = UA.mail(live.L, live.CFG, UA.work_days(UA._now().date(), 2), live.log)[0]
R['pkg'] = MKP.run(live.L, live.CFG, live.log, live.jload, live.jsave)
st = {'mail': {'INBOX:9': {'k': 'ekb', 't': '2026-10-29T10:00', 'fr': 'user54@example.org', 'mid': '<user170@example.org>'}}}   # то же письмо уже прочитано из itm@
res = {}; keep = SR.mail_part(live.L, live.CFG, st, res); R['sales'] = res; R['sales_keys'] = sorted(keep); R['skip1c'] = st.get('skip1c')
st2 = {}; res2 = {}; keep2 = SR.mail_part(live.L, live.CFG, st2, res2); R['sales2_keys'] = sorted(keep2)
R['trap'] = TRAP; R['log'] = LOG
print(json.dumps(R, ensure_ascii=False, default=str))
'''
r = subprocess.run([sys.executable, '-W', 'ignore', '-c', inner], cwd=C, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                   env=dict(os.environ, PYTHONPATH=os.path.join(FL, 'py')))
assert r.returncode == 0, r.stderr[-2500:]
R = json.loads(r.stdout.strip().splitlines()[-1])
OFF1 = 'отключено: ящики владельца хостингом не читаются (почта — 1c@)'
check(R['mode'] == {'send': '1c', 'read': '1c'}, 'режим 1c/1c читается из mail_cfg.json')
check(R['fetch'] == [[], OFF1], 'Gmail cfg.json → mail не открывается: ' + str(R['fetch']))
check(R['smtp'] == 'ok (1c@)' and ['smtp-login', 'user1@example.org'] in R['log'] and ['smtp-from', 'Фабрика <user1@example.org>'] in R['log'], 'письмо ушло с 1c@ через smtp.gmail.com: ' + R['smtp'])
check(R['smtp_owner'].startswith('почта: ответ от имени владельца с itm@ отключён'), 'ответ от имени владельца — отказ без сети')
st_ = R.get('stored') or []
check(any(x[1] == 'MOVE' and 'BCMERwRC' in x[3] for x in st_) and any(x[1] == 'STORE' and 'Seen' in x[4] for x in st_) and all(x[0] == 'INBOX' for x in st_),
      'учтённый отчёт из «Входящих» 1c@ → «Учтено на портале», прочитан, из «Входящих» убран: ' + str(st_)[:200])
check(R['itm']['mail'] == OFF1, 'itm@: ' + str(R['itm'].get('mail')))
check(R['arch']['state'] == OFF1, 'архив itm@ — отключено')
check(R['arch_1c']['state'] == 'готово' and R['ingested'] == ['Гальваника ОКТЯБРЬ 2026'], '1c@ читается, отчёт разобран: ' + str(R['arch_1c'].get('state')) + ' ' + str(R['ingested']))
check(R['sort']['state'] == OFF1 and R['ytd']['state'] == OFF1 and R['pkg']['state'].startswith(OFF1), 'раскладка, почта с начала года, пакеты письмом — отключены')
check(R['unans'].get('box') == '1c' and R['unans'].get('mail') in ('ok', 'не открылась папка «Вся почта» 1c@'), '28.11.2026 (K22): вопросы без ответа — по копиям писем itm@ в 1c@ (ящик itm@ не открывается): ' + str(R['unans'])[:120])
check(R['sales']['mail'] == 'ok (1c@)' and R['sales_keys'] == ['INBOX:9'] and R['skip1c'] == ['1c:INBOX:1'], 'офисы продаж из 1c@; письмо, уже прочитанное из itm@, второй раз не считается')
check(R['sales2_keys'] == ['1c:INBOX:1'], 'новое письмо офиса из 1c@ — учтено')
check(not R['trap'] and all(x[1] == 'user1@example.org' for x in R['log'] if x[0].endswith('login')), 'ни itm@, ни Gmail владельца не открывались: ' + str(R['trap']))
print('mail_1c: прошло', ok)
