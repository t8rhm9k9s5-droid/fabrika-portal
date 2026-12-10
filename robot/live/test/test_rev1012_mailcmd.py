"""10.12.2026 ревью P4-42: обрыв связи с почтой до передачи боту — письмо-команда читается снова (раньше отметка ставилась до чтения).
Запуск: cd live && python3 -I test/test_rev1012_mailcmd.py"""
import imaplib, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail_cmd as MC
RAW = b'From: Brat <user176@example.org>\r\nSubject: zadacha\r\nDate: Thu, 10 Dec 2026 10:00:00 +0300\r\n\r\ntext'
DROP = [True]
class FakeM:
    untagged_responses = {'UIDVALIDITY': [b'5']}
    def login(self, *a): pass
    def select(self, *a, **k): return 'OK', [b'1']
    def uid(self, cmd, *a):
        if cmd == 'SEARCH': return 'OK', [b'7']
        if 'BODY.PEEK[]' in a[1]:
            if DROP[0]: raise imaplib.IMAP4.abort('socket error: EOF')
            return 'OK', [(b'7 (BODY[] {%d}' % len(RAW), RAW)]
        return 'OK', [(b'7 (BODY[HEADER.FIELDS (FROM)]', b'From: user176@example.org\r\n\r\n')]
    def logout(self): pass
MC.imaplib.IMAP4_SSL = lambda *a, **k: FakeM()
MC._cfg = lambda: {'people': [{'emails': ['user176@example.org'], 'max': 1, 'name': 'Брат'}], 'gas': 'https://x'}
MC._mx_key = lambda L: 'k'; MC.authentic = lambda m, f: (True, 'dkim=pass'); MC._sync_wait = lambda *a: None; MC.time.sleep = lambda s: None
sent = []; MC._gas = lambda url, key, up: sent.append(up) or {'ok': True}
js = {'mail_cmd.json': {'uv': '5', 'last': 6, 'wait': {}, 'log': []}}
L = tempfile.mkdtemp()
try: MC.run(L, {}, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), None, 'pw')
except imaplib.IMAP4.abort: pass
assert js['mail_cmd.json']['last'] == 6 and not sent, js['mail_cmd.json']
DROP[0] = False
MC.run(L, {}, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), None, 'pw')
assert js['mail_cmd.json']['last'] == 7 and sent, js['mail_cmd.json']
print('ALL OK')
