"""03.11.2026 ~21:00, Т. В.: «Отчёты из ящика 1c@ не забраны». Письмо ПЭО «11_Гальваника НОЯБРЬ 2026» (03.11 08:51, без вложения:
«выпуск … за 02.11.2026 в 1С отсутствуют») ящик 1c@ прошёл до того, как робот научился читать такие письма. itm_arch.REREAD: пройденные письма
по запросу один раз ставятся на повторный разбор (fs['retry']) — без второй строки архива. Почта — подделка в памяти, данные выдуманные."""
import email, email.utils, datetime, imaplib, json, os, sys
from email.message import EmailMessage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', trap='refused')
live = MH.load_live(M)
sys.path.insert(0, M['C'])
import itm_arch as IA
IA.REREAD = ['from:(user22@example.org OR user21@example.org) after:2026/11/01']   # 23.11.2026: проверяем механизм на прежнем запросе (в itm_arch теперь — продажи окном)
FL = M['FL']; open(os.path.join(FL, 'imap_1c'), 'w').write('pass-1c')

def mk(frm, subj, mid, text, att=None):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user1@example.org'; m['Subject'] = subj; m['Message-ID'] = mid
    m['Date'] = email.utils.format_datetime(datetime.datetime(2026, 11, 3, 5, 51, tzinfo=datetime.timezone.utc)); m.set_content(text)
    if att: m.add_attachment(att[1], maintype='application', subtype='pdf', filename=att[0])
    return m.as_bytes()
BOX = {1: mk('user2@example.org', 'ПКС свободные остатки склада от 03.11.2026', '<a1@x>', 'Сформированы отчеты'),
       2: mk('Сотрудник68 <user21@example.org>', '11_Гальваника НОЯБРЬ 2026', '<g1@x>', 'по состоянию на 09:00 выпуск за 02.11.2026 в 1С отсутствуют'),
       3: mk('user9@example.org', 'Служебная записка', '<m1@x>', 'текст')}
SEARCHES = []
class FakeGmail:
    def __init__(self, host, port, ssl_context=None):
        assert host == 'imap.gmail.com', host
        self.untagged_responses = {'UIDVALIDITY': [b'7']}; self.literal = None
    def login(self, u, p): return 'OK', [b'']
    def logout(self): return 'BYE', [b'']
    def list(self): return 'OK', [b'(\\HasNoChildren) "/" "INBOX"']
    def select(self, raw, readonly=False): return 'OK', [b'3']
    def uid(self, cmd, *a):
        if cmd == 'SEARCH':
            if 'X-GM-RAW' in a:
                q = (self.literal or b'').decode('utf-8'); SEARCHES.append(q); self.literal = None
                # 04.11.2026: как настоящий Gmail — «11_Гальваника» одно слово, subject:Гальваника его НЕ находит; по отправителю — находит
                return 'OK', [b'2' if ('user21@example.org' in q and 'subject:Гальваника' not in q) else b'']
            return 'OK', [b' '.join(str(u).encode() for u in BOX)]
        if cmd == 'FETCH':
            u = int(a[0]); raw = BOX[u]
            if 'HEADER' in a[1]: return 'OK', [(('%d (UID %d RFC822.SIZE %d BODY[HEADER] {1}' % (u, u, len(raw))).encode(), raw.split(b'\n\n')[0]), b')']
            return 'OK', [(('%d (UID %d BODY[] {%d}' % (u, u, len(raw))).encode(), raw), b')']
        raise AssertionError('uid ' + cmd)
imaplib.IMAP4_SSL = FakeGmail
CALLS = []
def ingest(raw):
    m = email.message_from_bytes(raw); CALLS.append(str(m['Message-ID']))
    return [{'k': 'galv', 'date': '2026-11-02'}] if 'g1' in str(m['Message-ID']) else []
CFG = {'mail_1c': 'user1@example.org'}
# ящик уже пройден до правки: позиция — последнее письмо, версии повторного разбора нет
live.jsave('arch_1c.json', {'folders': {'INBOX': {'uv': '7', 'last': 3, 'name': 'INBOX', 'n': 3}}, 'n': 3, 'files': 0, 'bytes': 0, 'reports': 0})
idx = os.path.join(FL, 'state', 'arch_index.jsonl'); n0 = sum(1 for _ in open(idx, encoding='utf-8')) if os.path.exists(idx) else 0
r = IA.run_1c(FL, CFG, ingest, lambda *a: None, live.jload, live.jsave)
st = live.jload('arch_1c.json', {})
check(CALLS == ['<g1@x>'], 'пройденное письмо ПЭО о гальванике — разобрано ещё раз (и только оно)')
check(r.get('reports') == 1, 'повторный разбор: отчёт засчитан (гальваника за 02.11)')
check(any('user21@example.org' in q and 'subject:' not in q and 'after:2026/11/01' in q for q in SEARCHES), 'поиск Gmail — по запросу REREAD (по отправителю, v2)')
check(st['folders']['INBOX'].get('rr') == IA.REREAD_V and not st['folders']['INBOX'].get('retry'), 'версия отмечена, очередь повтора пуста')
n1 = sum(1 for _ in open(idx, encoding='utf-8')) if os.path.exists(idx) else 0
check(n1 == n0, 'строка архива не задвоена')
CALLS.clear(); SEARCHES.clear()
IA.run_1c(FL, CFG, ingest, lambda *a: None, live.jload, live.jsave)
check(CALLS == [] and SEARCHES == [], 'следующий прогон — без повторов и без поиска')
# новый ящик (позиция 0) — повторный разбор не нужен: письма и так читаются впервые
live.jsave('arch_1c.json', {'folders': {}, 'n': 0, 'files': 0, 'bytes': 0, 'reports': 0}); CALLS.clear(); SEARCHES.clear()
IA.run_1c(FL, CFG, ingest, lambda *a: None, live.jload, live.jsave)
check(SEARCHES == [] and CALLS.count('<g1@x>') <= 1, 'первое чтение ящика — без отдельного поиска, каждое письмо один раз')
check(live.jload('arch_1c.json', {})['folders']['INBOX'].get('rr') == IA.REREAD_V, 'и версия сразу отмечена — потом повтора нет')
CALLS.clear(); IA.run_1c(FL, CFG, ingest, lambda *a: None, live.jload, live.jsave)
check(CALLS == [] and SEARCHES == [], 'второй прогон после первого чтения — ничего не перечитывает')
print('test_reread: %d проверок — ALL OK' % ok)
