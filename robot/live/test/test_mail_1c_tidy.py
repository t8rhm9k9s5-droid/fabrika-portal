# 28.11.2026, реестр №137: робот на макете дома (~/.fabrika_live, test/mock_home.py) — ящик 1c@ (макет Gmail) разбирается и раскладывается сам.
#  1-й прогон участка reports: новое письмо камеры и учтённый отчёт → по своим ярлыкам сразу после разбора (_file_1c);
#   отчёт, перенос которого сервер отказал, и старые письма (разобраны до 19.11 / с ярлыком «Учтено на портале») → tidy_1c;
#   письма людей без решения — во «Входящих» непрочитанными; камера 6 суток → корзина; итог — в st/ls.bin → status.arch_1c (только числа).
#  ни \Deleted, ни EXPUNGE; IMAP открывается только imap.gmail.com логином 1c@; itm@ и Gmail владельца — ловушка.
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('1c', '1c', cfg={'mail_1c': 'user1@example.org'})
FL, C = M['FL'], M['C']
_mc = os.path.join(C, 'mail_cfg.json'); _j = json.load(open(_mc)); _j['tidy_1c'] = 'on'; json.dump(_j, open(_mc, 'w'))   # 28.11.2026: раскладка — только явным "on"
open(os.path.join(FL, 'imap_1c'), 'w').write('pass-1c')
json.dump({'id': '2511-go-1', 'done_ids': ['2511-go-1']}, open(os.path.join(FL, 'state', 'itm_unportal.json'), 'w'))   # как на хостинге: команда 25.11 уже выполнена
inner = r'''
import datetime, email, email.utils, imaplib, json, os, sys, time
from email.message import EmailMessage
TRAP, CALLS = [], []
class Trap(BaseException): pass
import itm as IT
U7 = IT.utf7_encode
CAM, DONE, NOP, TRASH = U7('Видеонаблюдение'), U7('Учтено на портале'), U7('Не для портала'), '[Gmail]/' + U7('Корзина')
NOW = datetime.datetime.now(datetime.timezone.utc)
def mk(frm, subj, days, mid, att=None, ctype=('application', 'pdf')):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user1@example.org'; m['Subject'] = subj
    _d = frm.split('@')[-1].strip('> ').lower()                       # 05.12.2026: настоящие письма 1c@ несут отметку Google о проверке
    m['Authentication-Results'] = 'mx.google.com; dkim=pass header.i=@%s; dmarc=pass (p=NONE) header.from=%s' % (_d, _d)
    m['Date'] = email.utils.format_datetime(NOW - datetime.timedelta(days=days)); m['Message-ID'] = mid; m.set_content('текст')
    if att: m.add_attachment(att[1], maintype=ctype[0], subtype=ctype[1], filename=att[0])
    return m.as_bytes()
# gid: (сырое письмо, ярлыки, флаги, дней назад)
MS = {
 1: [mk('NVR <user39@example.org>', 'Motion cam 3', 0, '<c1@x>', ('a.jpg', b'\xff\xd8jpg'), ('image', 'jpeg')), {'INBOX'}, set(), 0],
 2: [mk('Экономист <user21@example.org>', 'Гальваника НОЯБРЬ 2026', 0, '<g1@x>', ('Гальваника НОЯБРЬ 2026.pdf', b'%PDF-1.4 g')), {'INBOX'}, set(), 0],
 3: [mk('Экономист <user21@example.org>', 'Гальваника ОКТЯБРЬ 2026', 0, '<g2@x>', ('Гальваника ОКТЯБРЬ 2026.pdf', b'%PDF-1.4 h')), {'INBOX'}, set(), 0],
 4: [mk('Сотрудник4 <user9@example.org>', 'Re: заказы старше 180 дней', 1, '<p1@x>'), {'INBOX', DONE}, {'\\Seen'}, 1],
 5: [mk('Сотрудник56 <user54@example.org>', 'аренда — согласуйте', 1, '<p2@x>'), {'INBOX'}, set(), 1],
 6: [mk('NVR <user39@example.org>', 'Motion cam 5', 6, '<c2@x>', ('b.jpg', b'\xff\xd8jpg2'), ('image', 'jpeg')), {CAM}, {'\\Seen'}, 6],
}
FOLD = ['INBOX', CAM, DONE, NOP, TRASH]
UID = {}
def add(f, g): n = max([u for (ff, u) in UID if ff == f] or [0]) + 1; UID[(f, n)] = g
for f in FOLD:
    for g in sorted(MS):
        if f in MS[g][1]: add(f, g)
FAIL = {'once': {3}}
class FakeGmail:
    def __init__(self, host, port, ssl_context=None):
        if host != 'imap.gmail.com': TRAP.append('IMAP ' + host); raise Trap(host)
        self.cur, self.ro = None, True; self.untagged_responses = {'UIDVALIDITY': [b'7']}; self.literal = None
    def login(self, u, p):
        if u != 'user1@example.org': TRAP.append('login ' + u); raise Trap(u)
        return 'OK', [b'']
    def logout(self): return 'BYE', [b'']
    def capability(self): return 'OK', [b'IMAP4rev1 MOVE X-GM-EXT-1']
    def list(self):
        return 'OK', [b'(\\HasNoChildren) "/" "INBOX"', ('(\\HasNoChildren) "/" "%s"' % CAM).encode(), ('(\\HasNoChildren) "/" "%s"' % DONE).encode(),
                      ('(\\HasNoChildren) "/" "%s"' % NOP).encode(), b'(\\HasChildren \\Noselect) "/" "[Gmail]"',
                      b'(\\All \\HasNoChildren) "/" "[Gmail]/All Mail"', ('(\\HasNoChildren \\Trash) "/" "%s"' % TRASH).encode()]
    def box(self): return {u: g for (f, u), g in UID.items() if f == self.cur and f in MS[g][1]}
    def select(self, raw, readonly=False):
        self.cur, self.ro = raw.strip('"'), readonly; CALLS.append(('SELECT', self.cur, readonly))
        return ('OK', [b'1']) if self.cur in FOLD else ('NO', [b''])
    def uid(self, cmd, *a):
        CALLS.append((cmd, self.cur) + tuple(str(x) for x in a)); b = self.box()
        if cmd == 'SEARCH':
            if 'X-GM-RAW' in a: return 'OK', [b'']
            if a[1] == 'UID' and len(a) == 3:
                lo, hi = a[2].split(':'); return 'OK', [' '.join(str(u) for u in sorted(b) if int(lo) <= u <= int(hi)).encode()]
            if a[1] == 'UID':                                        # UID n:* SINCE …
                lo = int(a[2].split(':')[0]); return 'OK', [' '.join(str(u) for u in sorted(b) if u >= lo).encode()]
            if a[1] == 'FROM':
                cut = time.mktime(time.strptime(a[4], '%d-%b-%Y'))
                return 'OK', [' '.join(str(u) for u, g in sorted(b.items()) if a[2].strip('"').encode() in MS[g][0] and time.time() - MS[g][3] * 86400 < cut).encode()]
        if cmd == 'FETCH':
            out = []
            for u in [int(x) for x in a[0].split(',')]:
                g = b.get(u)
                if g is None: continue
                raw = MS[g][0]; h = raw.split(b'\n\n')[0] + b'\r\n\r\n'
                if 'BODY.PEEK[]' in a[1]: out += [(('%d (UID %d BODY[] {%d}' % (u, u, len(raw))).encode(), raw), b')']; continue
                if 'RFC822.SIZE' in a[1]: out += [(('%d (UID %d RFC822.SIZE %d BODY[HEADER] {%d}' % (u, u, len(raw), len(h))).encode(), h), b')']; continue
                labs = ' '.join('"%s"' % l for l in sorted(MS[g][1]) if l != self.cur)
                meta = '%d (UID %d FLAGS (%s) X-GM-LABELS (%s) INTERNALDATE %s BODY[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)] {%d}' % (
                    u, u, ' '.join(sorted(MS[g][2])), labs, imaplib.Time2Internaldate(time.time() - MS[g][3] * 86400), len(h))
                out += [(meta.encode(), h), b')']
            return 'OK', out
        if cmd == 'STORE':
            assert not self.ro
            g = b[int(a[0])]
            if 'FLAGS' in a[1]: MS[g][2].add(a[2].strip('()'))
            return 'OK', []
        if cmd == 'MOVE':
            assert not self.ro
            u, dst = int(a[0]), a[1].strip('"'); g = b[u]
            if g in FAIL['once']: FAIL['once'].discard(g); return 'NO', [b'[TEMP] try later']
            if dst == TRASH: MS[g][1] = {TRASH}
            else: MS[g][1].discard(self.cur); MS[g][1].add(dst)
            add(dst, g); return 'OK', []
        TRAP.append('uid ' + cmd); raise Trap(cmd)
def trap(name):
    def f(*a, **k): TRAP.append(name); raise Trap(name)
    return f
import smtplib, socket, ftplib
imaplib.IMAP4_SSL = FakeGmail; imaplib.IMAP4 = trap('imaplib.IMAP4'); smtplib.SMTP = trap('smtplib.SMTP'); smtplib.SMTP_SSL = trap('smtplib.SMTP_SSL')
def _sock(*a, **k): TRAP.append('socket'); raise ConnectionRefusedError(111, 'нет сети (тест)')
socket.create_connection = _sock; ftplib.FTP = trap('ftplib.FTP'); ftplib.FTP_TLS = trap('ftplib.FTP_TLS')
import live, itm_arch as IA
def where(g): return sorted(MS[g][1])
R = {}
R['lane1'] = live.lane_reports()
R['after1'] = {g: where(g) for g in MS}; R['flags1'] = {g: sorted(MS[g][2]) for g in MS}
ts = live.jload('tidy_1c.json', {}); ts['sweep_ts'] = 0; live.jsave('tidy_1c.json', ts)   # «прошёл час»
R['lane2'] = live.lane_reports()
R['after2'] = {g: where(g) for g in MS}; R['flags2'] = {g: sorted(MS[g][2]) for g in MS}
R['calls'] = CALLS; R['trap'] = TRAP
print(json.dumps(R, ensure_ascii=False, default=str))
'''
r = subprocess.run([sys.executable, '-W', 'ignore', '-c', inner], cwd=C, stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True,
                   env=dict(os.environ, PYTHONPATH=os.path.join(FL, 'py')))
assert r.returncode == 0, r.stderr[-3000:]
R = json.loads(r.stdout.strip().splitlines()[-1])
sys.path.insert(0, C); import itm as IT
U7 = IT.utf7_encode
CAM, DONE, TRASH = U7('Видеонаблюдение'), U7('Учтено на портале'), '[Gmail]/' + U7('Корзина')
A1, A2, F1, F2 = R['after1'], R['after2'], R['flags1'], R['flags2']
check(not [x for x in R['trap'] if x != 'socket'], 'почта: только макет imap.gmail.com логином 1c@; itm@, SMTP, FTP не открывались (HTTP-пробы — без сети) ' + str(R['trap']))
check(A1['1'] == [CAM] and '\\Seen' in F1['1'], 'новая камера после разбора → «Видеонаблюдение», прочитана')
check(A1['2'] == [DONE] and '\\Seen' in F1['2'], 'новый отчёт разобран → «Учтено на портале», прочитан')
check(A1['3'] == [DONE] and '\\Seen' in F1['3'], 'отчёт, перенос которого сервер отказал при разборе, — дожат раскладкой в том же прогоне')
check(A1['4'] == [DONE] and F1['4'] == ['\\Seen'], 'старое письмо с ярлыком «Учтено на портале», прочитанное, — убрано из «Входящих» (флаги не менялись)')
check(A1['5'] == ['INBOX'] and F1['5'] == [], 'письмо человека без решения — во «Входящих», непрочитанное')
check(A1['6'] == [TRASH], 'камера 6 суток из «Видеонаблюдения» → корзина')
check(A2 == A1 and F2 == F1, 'второй прогон (через час) — ничего лишнего')
bad = [c for c in R['calls'] if 'EXPUNGE' in str(c) or 'Deleted' in str(c)]
check(not bad, 'ни \\Deleted, ни EXPUNGE: ' + str(bad)[:200])
mv_trash = [c for c in R['calls'] if c[0] == 'MOVE' and c[3].strip('"') == TRASH]
check(len(mv_trash) == 1 and mv_trash[0][1] == CAM, 'в корзину — один перенос, из «Видеонаблюдения»')
check(not any(c[0] in ('STORE', 'MOVE') and c[1] == 'INBOX' and c[2] == '5' for c in R['calls']), 'письмо человека — ни STORE, ни MOVE')
S = MH.unseal(open(os.path.join(M['SITE'], 'st', 'ls.bin')).read(), bytes.fromhex(MH.KL))
a1 = (S or {}).get('status', {}).get('arch_1c') or {}
td = a1.get('tidy') or {}
check(a1.get('state') == 'готово' and a1.get('reports') == 0 and td.get('mode') == 'on', 'st/ls.bin → status.arch_1c: разбор и раскладка видны: ' + json.dumps(a1, ensure_ascii=False)[:300])
st1 = json.load(open(os.path.join(M['FL'], 'state', 'status.json'), encoding='utf-8')).get('arch_1c') or {}
check(json.dumps(td, ensure_ascii=False).count('@') == 0 and 'заказ' not in json.dumps(a1, ensure_ascii=False), 'в status — только числа, без адресов и тем')
print('mail_1c_tidy: прошло', ok, '— ALL OK')
