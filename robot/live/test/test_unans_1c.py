"""28.11.2026, решение Т. В. (свод K22): «письма без ответа» (unans.py) — по копиям писем itm@ в ящике 1c@ (вся почта itm@ дублируется в 1c@);
ящик itm@ не открывается. Поддельный Gmail: «Вся почта», поиск TO/CC/FROM, заголовки и тело."""
import datetime, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import imaplib
from email.message import EmailMessage
import unans as UA, itm_arch as IA
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

MSK = UA.MSK
D = lambda d, h, m=0: datetime.datetime(2026, 11, d, h, m, tzinfo=MSK).strftime('%a, %d %b %Y %H:%M:%S +0300')
def mk(frm, to, subj, dt, mid, body, irt='', cc='', refs=''):
    m = EmailMessage(); m['From'] = frm; m['To'] = to; m['Subject'] = subj; m['Date'] = dt; m['Message-ID'] = mid
    if cc: m['Cc'] = cc
    if irt: m['In-Reply-To'] = irt; m['References'] = (refs + ' ' + irt).strip()
    m.set_content(body); return m.as_bytes()
ALL = [
    mk('Сотрудник4 Сотрудник10 <user9@example.org>', 'user4@example.org', 'Согласование скидки Альянс', D(26, 10), '<q1@f>', 'Сотрудник33 Отчество1, согласуйте скидку 7 % для Альянса?'),
    mk('Сотрудник12 Сотрудник54 <user23@example.org>', 'user4@example.org', 'График отгрузки', D(26, 11), '<q2@f>', 'Сотрудник33 Отчество1, подтвердите график отгрузки на неделю.'),
    # Т. В. ответил с itm@ (в копиях его письма нет), Сотрудник12 ответила на его ответ <a2@itm> — значит, ответ был
    mk('Сотрудник12 Сотрудник54 <user23@example.org>', 'user4@example.org', 'Re: График отгрузки', D(26, 15), '<q2b@f>', 'Спасибо, сделаем.', irt='<a2@itm>', refs='<q2@f>'),
    mk('Сотрудник8 Сотрудник11 <user17@example.org>', 'user4@example.org', 'Каширка 43', D(27, 9), '<q3@f>', 'Прошу согласовать расчёт панелей.'),
    # пересылка Т. В. в 1c@ со ссылкой на вопрос Сотрудник8 — отвечено
    mk('Employee3 Employee4 <user4@example.org>', 'user1@example.org', 'Fwd: Каширка 43', D(27, 12), '<f3@itm>', 'посчитай', irt='<q3@f>'),
    mk('Сотрудник1 <user187@example.org>', 'user23@example.org', 'Вопрос по счёту', D(27, 10), '<q4@c>', 'Когда оплата?', cc='user4@example.org'),   # в копии, обращение не к нему — всё равно вопрос (нет имени)
    mk('1C <user2@example.org>', 'user4@example.org', 'Складские остатки', D(27, 8), '<r1@f>', 'Когда?'),                                       # робот 1С — мимо
    mk('Кто-то <user135@example.org>', 'user197@example.org', 'Не ему', D(27, 9), '<n1@y>', 'Подскажите?'),                                              # не itm@ — мимо
]
BOX = {'[Gmail]/All Mail': ALL}
LOG = []
class FakeGmail:
    def __init__(self, host, port, ssl_context=None):
        LOG.append(('host', host))
        assert host == 'imap.gmail.com', 'открыт не Gmail: ' + host
        self.cur = None
    def login(self, u, p): LOG.append(('login', u)); assert u == 'user1@example.org', u
    def list(self): return 'OK', [b'(\\HasNoChildren) "/" "INBOX"', b'(\\HasNoChildren \\All) "/" "[Gmail]/All Mail"', b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Trash"']
    def select(self, raw, readonly=False):
        assert readonly, 'только чтение'; self.cur = raw.strip('"'); return ('OK', [b'1']) if self.cur in BOX else ('NO', [b''])
    def uid(self, cmd, *a):
        ms = BOX[self.cur]
        if cmd == 'SEARCH':
            q = [x for x in a if x]; assert 'OR' not in q
            fld, val = q[-2], q[-1].strip('"')
            hit = [str(i) for i, raw in enumerate(ms, 1) if any(ln.lower().startswith(fld.lower() + ':') and val in ln for ln in raw.decode('utf-8', 'replace').split('\n'))]
            return 'OK', [' '.join(hit).encode()]
        assert cmd == 'FETCH' and 'PEEK' in a[1], 'только BODY.PEEK'
        u = int(a[0]); raw = ms[u - 1]
        if 'HEADER' in a[1]: return 'OK', [(b'%d (RFC822.SIZE %d BODY[HEADER] {1}' % (u, len(raw)), raw.split(b'\n\n')[0] + b'\n\n'), b')']
        LOG.append(('body', u)); return 'OK', [(b'%d (BODY[] {1}' % u, raw), b')']
    def logout(self): pass

oi, o1, opw, oitm = imaplib.IMAP4_SSL, UA.IT.only_1c, IA.pw_1c, UA.IT.password
imaplib.IMAP4_SSL = FakeGmail; UA.IT.only_1c = lambda: True; IA.pw_1c = lambda L: 'p1c'
UA.IT.password = lambda L: (_ for _ in ()).throw(AssertionError('пароль itm@ не нужен'))
days = ['2026-11-27', '2026-11-26', '2026-11-25']
st, out = UA.mail(tempfile.mkdtemp(), {}, days, lambda *a: None)
check(st['mail'] == 'ok' and st['box'] == '1c' and ('login', 'user1@example.org') in LOG and all(x[1] == 'imap.gmail.com' for x in LOG if x[0] == 'host'),
      'read=1c: только 1c@ (Gmail), пароль и ящик itm@ не трогаются')
names = sorted(o['n'] for o in out)
check(names == ['Сотрудник1', 'Сотрудник4 Сотрудник10'], 'без ответа: Сотрудник4 (скидка) и Сотрудник1 (в копии); Сотрудник12 и Сотрудник8 — отвечены: ' + str(names))
check(st['asked'] == 4 and st['open'] == 2 and st['guess'] == 1, 'вопросов 4, открыто 2, «ответ по ответу автора» — 1')
check(all(o['fo'] == 'копия в 1c@' for o in out) and not any('@' in o['x'] for o in out), 'папка «копия в 1c@», в тексте без адресов')
# mail_cfg read=gas/off — ничего не открывается; MAX — не разбирается, если история не обновляется (боты в Google)
UA.IT.only_1c = lambda: False; og = UA.IT.off; UA.IT.off = lambda: True
LOG.clear(); st2, out2 = UA.mail(tempfile.mkdtemp(), {}, days, lambda *a: None)
check(not LOG and not out2 and st2.get('mail'), 'read=off/gas — ни 1c@, ни itm@ не открываются')
UA.IT.off = og
check(UA.max_fresh(tempfile.mkdtemp()) is False, 'нет свежей истории MAX на хостинге — группы MAX не разбираются')
imaplib.IMAP4_SSL, UA.IT.only_1c, IA.pw_1c, UA.IT.password = oi, o1, opw, oitm
print('OK', ok)
