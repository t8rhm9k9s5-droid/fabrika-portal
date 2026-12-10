# 28.11.2026, реестр №137 «Робот: раскладывать ящик 1c@ сам после разбора» — itm_arch.tidy_1c и _file_1c на макете Gmail.
# Проверяется: только перенос по ярлыкам и только разобранного; письма людей не трогаются; ни \Deleted, ни EXPUNGE;
# единственное удаление — письма cctv@ из «Видеонаблюдения» старше 4 суток (и есть в реестре) → корзина, раз в сутки;
# режимы plan/off; старый imaplib Python 3.6 (MOVE неизвестен) — команда напрямую; итог — только числа.
import email.utils, hashlib, imaplib, json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm, itm_arch as IA

ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

NOW = time.time()
U7 = itm.utf7_encode
INBOX, CAM, DONE, NOP, TRASH, WORK = 'INBOX', U7('Видеонаблюдение'), U7('Учтено на портале'), U7('Не для портала'), '[Gmail]/' + U7('Корзина'), U7('Портал: в работе')


def hdr(frm, subj, days, mid):
    d = email.utils.format_datetime(email.utils.localtime(None) - __import__('datetime').timedelta(days=days))
    return ('From: %s\r\nSubject: %s\r\nDate: %s\r\nMessage-ID: %s\r\n\r\n' % (frm, subj, d, mid)).encode('utf-8')


def mid_of(frm, subj, days, mid):
    import email.policy
    m = email.message_from_bytes(hdr(frm, subj, days, mid), policy=email.policy.default)
    n, a = itm.addr(m['From']); s = itm.clean(m['Subject']).strip()
    t = email.utils.parsedate_to_datetime(m['Date']).astimezone(itm.MSK).strftime('%Y-%m-%dT%H:%M')
    return hashlib.sha256(str(m['Message-ID'] or (a + s + t)).encode('utf-8')).hexdigest()[:16]


class Gmail:
    """макет Gmail IMAP: папка = ярлык; MOVE из папки = снять ярлык и поставить новый; MOVE в корзину = письмо в корзине (все ярлыки сняты)"""
    def __init__(s, msgs, old_imaplib=False, move_fail=()):
        s.m = msgs                     # gid → {'h': bytes, 'labels': set(raw), 'flags': set, 'days': n}
        s.uidmap = {}                  # (folder, uid) → gid
        for f in (INBOX, CAM, DONE, NOP, TRASH, WORK):
            for gid in sorted(msgs):
                if f in msgs[gid]['labels']: s._add(f, gid)
        s.cur, s.ro, s.calls, s.old, s.move_fail = None, True, [], old_imaplib, set(move_fail)
    def _add(s, f, gid):
        n = max([u for (ff, u) in s.uidmap if ff == f] or [0]) + 1; s.uidmap[(f, n)] = gid
    def _in(s, f): return sorted((u, g) for (ff, u), g in s.uidmap.items() if ff == f and f in s.m[g]['labels'])
    def select(s, raw, readonly=False):
        s.cur, s.ro = raw.strip('"'), readonly; s.calls.append(('SELECT', s.cur, readonly)); return 'OK', [b'1']
    def _simple_command(s, name, *a):
        s.calls.append(('RAW', name) + a); return s._uid(*a)
    def uid(s, cmd, *a):
        if cmd == 'MOVE' and s.old: raise imaplib.IMAP4.error('Unknown IMAP4 UID command: MOVE')
        return s._uid(cmd, *a)
    def _uid(s, cmd, *a):
        s.calls.append((cmd, s.cur) + a)
        box = dict(s._in(s.cur))
        if cmd == 'SEARCH':
            if a[1] == 'UID':
                lo, hi = a[2].split(':'); return 'OK', [' '.join(str(u) for u in box if int(lo) <= u <= int(hi)).encode()]
            if a[1] == 'FROM':
                cut = time.mktime(time.strptime(a[4], '%d-%b-%Y'))
                return 'OK', [' '.join(str(u) for u, g in box.items() if a[2].strip('"') in s.m[g]['h'].decode() and NOW - s.m[g]['days'] * 86400 < cut).encode()]
        if cmd == 'FETCH':
            out = []
            for u in [int(x) for x in a[0].split(',')]:
                g = box.get(u)
                if g is None: continue
                mm = s.m[g]
                labs = ' '.join('"%s"' % l.replace('\\', '\\\\') for l in sorted(mm['labels']) if l != s.cur)
                idt = imaplib.Time2Internaldate(NOW - mm['days'] * 86400)
                meta = '%d (UID %d FLAGS (%s) X-GM-LABELS (%s) INTERNALDATE %s BODY[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)] {%d}' % (u, u, ' '.join(sorted(mm['flags'])), labs, idt, len(mm['h']))
                out += [(meta.encode(), mm['h']), b')']
            return 'OK', out
        if cmd == 'STORE':
            assert not s.ro, 'STORE в папке только для чтения'
            g = box[int(a[0])]
            if 'FLAGS' in a[1]: s.m[g]['flags'].add(a[2].strip('()'))
            return 'OK', []
        if cmd == 'MOVE':
            assert not s.ro, 'MOVE в папке только для чтения'
            u, dst = int(a[0]), a[1].strip('"')
            if dst in s.move_fail: s.move_fail.discard(dst); return 'NO', [b'temporary']
            g = box[u]
            if dst == TRASH: s.m[g]['labels'] = {TRASH}
            else: s.m[g]['labels'].discard(s.cur); s.m[g]['labels'].add(dst)
            s._add(dst, g); return 'OK', []
        raise AssertionError('команда не разрешена: ' + cmd)

FL = [(INBOX, 'INBOX', '\\hasnochildren'), (CAM, 'Видеонаблюдение', '\\hasnochildren'), (DONE, 'Учтено на портале', '\\hasnochildren'),
      (NOP, 'Не для портала', '\\hasnochildren'), (WORK, 'Портал: в работе', ''), ('[Gmail]/' + U7('Вся почта'), '[Gmail]/Вся почта', '\\all \\hasnochildren'),
      (TRASH, '[Gmail]/Корзина', '\\hasnochildren \\trash')]
CCTV, ME = 'user39@example.org', 'NVR <user39@example.org>'
SPEC = [  # gid: (from, subj, days, labels, flags)
    (1, ME, 'Motion cam 3', 1, {INBOX}, set()),                                   # камера во «Входящих» — разобрана → «Видеонаблюдение»
    (2, 'Отчёт 1С <user2@example.org>', 'Товары на складах 27.11', 1, {INBOX}, set()),   # отчёт учтён (r) → «Учтено на портале»
    (3, 'Сотрудник4 <user9@example.org>', 'Re: заказы', 2, {INBOX, DONE}, {'\\Seen'}),     # Claude внёс и поставил «Учтено» — убрать из «Входящих»
    (4, 'Сотрудник12 <user23@example.org>', 'Re: отгрузки', 2, {INBOX, DONE}, set()),      # «Учтено», но непрочитано — ждёт человека
    (5, 'Сотрудник56 <user54@example.org>', 'аренда, согласуйте', 1, {INBOX, WORK}, set()),   # ждёт решения Т. В. — не трогать
    (6, 'Юрист <user20@example.org>', 'NDA', 3, {INBOX, NOP}, {'\\Seen'}),          # «Не для портала», прочитано → из «Входящих»
    (7, 'Петров <user35@example.org>', 'вопрос', 3, {INBOX}, {'\\Seen'}),             # прочитано, без ярлыка — не трогать
    (8, ME, 'Motion cam 5', 6, {CAM}, {'\\Seen'}),                                  # камера 6 дней, в реестре → корзина
    (9, ME, 'Motion cam 6', 6, {CAM}, {'\\Seen'}),                                  # камера 6 дней, НЕТ в реестре → оставить
    (10, ME, 'Motion cam 7', 2, {CAM}, {'\\Seen'}),                                 # камера 2 дня → оставить
    (11, 'Сотрудник45 <user40@example.org>', 'камеры user39@example.org: номера', 7, {CAM}, {'\\Seen'}),   # человек под ярлыком камер → оставить
    (12, ME, 'Motion cam 9', 0, {INBOX}, set()),                                    # камера, ещё НЕ разобрана (UID выше отметки) → не трогать
]


R_GIDS = {2}                                                                         # письма, отчёт из которых робот учёл (r в реестре)


def build(**kw):
    msgs = {g: {'h': hdr(f, s, d, '<m%d@x>' % g), 'labels': set(l), 'flags': set(fl), 'days': d} for g, f, s, d, l, fl in SPEC}
    return Gmail(msgs, **kw)


def home():
    T = tempfile.mkdtemp(); os.makedirs(os.path.join(T, 'state'))
    rows = []
    for g, f, s, d, l, fl in SPEC:
        n, a = itm.addr(f)
        r = {'f': 'ящик 1c@', 'fr': a, 's': s, 'mid': mid_of(f, s, d, '<m%d@x>' % g), 'a': []}
        if g in R_GIDS: r['r'] = ['smv 2026-11-27']
        if g in (9, 12): continue                                                  # не в реестре
        rows.append(r)
    with open(os.path.join(T, 'state', 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    S = {}
    jl = lambda n, d=None: json.loads(json.dumps(S.get(n, d)))
    def js(n, v): S[n] = json.loads(json.dumps(v))
    return T, S, jl, js

def gids(G, f): return sorted(g for _, g in G._in(f))
def assert_safe(G, label):
    bad = [c for c in G.calls if 'EXPUNGE' in str(c) or 'Deleted' in str(c) or (c[0] == 'STORE' and 'FLAGS' in c[3] and 'Seen' not in c[4])]
    check(not bad, label + ': ни \\Deleted, ни EXPUNGE, флаги — только \\Seen')
    tr = [c for c in G.calls if c[0] == 'MOVE' and c[3].strip('"') == TRASH]
    check(all(c[1] in (CAM, DONE) for c in tr), label + ': в корзину — только из «Видеонаблюдения» и «Учтено на портале» (МТС, 09.12)')

print('1) рабочий режим')
T, S, jl, js = home(); G = build(); LOG = []
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='on')
check(gids(G, INBOX) == [4, 5, 7, 12], 'во «Входящих» остались: непрочитанное с «Учтено», ждущее Т. В., письмо человека, неразобранная камера — ' + str(gids(G, INBOX)))
check(1 in gids(G, CAM) and '\\Seen' in G.m[1]['flags'], 'камера из «Входящих» → «Видеонаблюдение», прочитана')
check(2 in gids(G, DONE) and '\\Seen' in G.m[2]['flags'], 'учтённый отчёт → «Учтено на портале», прочитан')
check(3 in gids(G, DONE) and 6 in gids(G, NOP), 'прочитанные с ярлыком «Учтено» / «Не для портала» — убраны из «Входящих»')
check(G.m[4]['flags'] == set() and G.m[5]['flags'] == set() and G.m[12]['flags'] == set(), 'непрочитанные письма людей и неразобранная камера остались непрочитанными')
check(not any(c[0] in ('STORE', 'MOVE') and c[1] == INBOX and c[2] in ('4', '5', '7') for c in G.calls), 'письма людей без решения — ни STORE, ни MOVE')
check(gids(G, TRASH) == [8], 'в корзину — только камера старше 4 суток из реестра: ' + str(gids(G, TRASH)))
check(gids(G, CAM) == [1, 9, 10, 11], 'в «Видеонаблюдении» остались: свежая, не из реестра, 2 дня, письмо человека')
check(R['moved'] == {'Видеонаблюдение': 1, 'Учтено на портале': 2, 'Не для портала': 1} and R['trash']['n'] == 1 and R['trash']['mts'] == 0 and R['trash']['skip'] == 2, 'итог: ' + json.dumps(R, ensure_ascii=False))
check(R['left'] == 1 and R['wait'] == 2, 'итог: не тронуто 1 (без решения), ждут 2 (непрочитанное с «Учтено» и «Портал: в работе»; с 28.11 «в работе» — в «ждут»)')
check('mit@' not in json.dumps(R) and 'заказы' not in json.dumps(R, ensure_ascii=False), 'итог — только числа: без адресов и тем')
assert_safe(G, 'рабочий режим')
n1 = len(G.calls)
R2 = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW + 300, md='on')
check(len([c for c in G.calls[n1:] if c[0] in ('MOVE', 'STORE', 'FETCH')]) == 0, 'через 5 минут — не повторяет (раз в 10 минут с 09.12, корзина — раз в сутки)')
G.m[12]['labels'] = {INBOX}
R3 = IA.tidy_1c(G, FL, 'INBOX', 8, T, jl, js, lambda *a: LOG.append(a), now=NOW + 3700, md='on')
check(12 in gids(G, CAM), 'через час — камера, разобранная после первого прохода (отметка 8), тоже в «Видеонаблюдение»')

print('2) план и выключено')
T, S, jl, js = home(); G = build()
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='plan')
check(not any(c[0] in ('MOVE', 'STORE') for c in G.calls) and all(c[2] for c in G.calls if c[0] == 'SELECT'), 'plan: ящик открыт только для чтения, ничего не менялось')
check(R['moved'] == {'Видеонаблюдение': 1, 'Учтено на портале': 2, 'Не для портала': 1} and R['trash']['n'] == 1, 'plan: подсчёт тот же')
G = build(); R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='off')
check(not G.calls and R['mode'] == 'off', 'off: ящик не открывается')
T, S, jl, js = home(); G = build()
IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='plan')
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW + 300, md='plan')
check(R['moved'] == {} and R['last']['moved'] == {'Видеонаблюдение': 1, 'Учтено на портале': 2, 'Не для портала': 1} and R['last']['mode'] == 'plan',
      'plan: итог последнего полного прохода виден и в прогоне без прохода (через 5 мин): ' + json.dumps(R['last'], ensure_ascii=False))

print('3) старый imaplib (Python 3.6 < 3.6.7) и сбой переноса')
T, S, jl, js = home(); G = build(old_imaplib=True, move_fail={DONE})
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='on')
check(any(c[0] == 'RAW' and c[1] == 'UID' and c[2] == 'MOVE' for c in G.calls) and 1 in gids(G, CAM), 'MOVE неизвестен imaplib — команда UID MOVE напрямую, письмо перенесено')
check(R['err'] and 2 in gids(G, INBOX) and 3 in gids(G, DONE), 'один перенос отказан сервером — ошибка в итоге, письмо осталось во «Входящих»')
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW + 3700, md='on')
check(2 in gids(G, DONE) and 2 not in gids(G, INBOX), 'следующий проход (через час) — дожимает отказанное письмо')
assert_safe(G, 'старый imaplib')

print('4) предел за проход — продолжение с места')
T, S, jl, js = home(); G = build(); cap = IA.TIDY_CAP; IA.TIDY_CAP = 1
try:
    IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='on')
    c1 = S['tidy_1c.json'].get('cur')
    IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW + 60, md='on')
    for i in range(6): IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW + 120 + i, md='on')
finally: IA.TIDY_CAP = cap
check(c1 and gids(G, INBOX) == [4, 5, 7, 12] and not S['tidy_1c.json'].get('cur'), 'по одному письму за проход — дошёл до конца, итог тот же')

print('5) _file_1c (разбор нового письма) — старый imaplib')
G = build(old_imaplib=True)
n = IA._file_1c(G, 'INBOX', [(1, 'Видеонаблюдение')], lambda *a: LOG.append(a))
check(n == 1 and 1 in gids(G, CAM), '_file_1c: MOVE напрямую при старом imaplib')
G = build(move_fail={CAM})
n = IA._file_1c(G, 'INBOX', [(1, 'Видеонаблюдение')], lambda *a: LOG.append(a))
check(n == 0, '_file_1c: отказ сервера — в счёт «перенесено» не идёт')

print('6) режим из mail_cfg.json')
d = tempfile.mkdtemp(); p = os.path.join(d, 'mail_cfg.json')
for v, want in (('plan', 'plan'), ('off', 'off'), ('on', 'on'), (' ON ', 'on'), ('', 'off'), (None, 'off'), ('onn', 'off')):
    json.dump({'send': '1c', 'read': '1c'} if v is None else {'tidy_1c': v}, open(p, 'w'))
    assert IA._tidy_mode(p) == want, (v, IA._tidy_mode(p))
check(IA._tidy_mode('/nonexistent/x.json') == 'off', 'режим: plan / on — явно; нет файла, ключа или опечатка — выключено (28.11.2026)')
check(IA._labels('1 (X-GM-LABELS ("\\\\Inbox" "%s" Foo) UID 3)' % U7('Учтено на портале')) == {'\\Inbox', 'Учтено на портале', 'Foo'}, 'ярлыки X-GM-LABELS разбираются (кавычки, экранирование, UTF-7)')

print('7) 28.11.2026 — проверка на живом ящике: «Портал: в работе», звёздочка, отчёт-ответ человека')
SPEC = [
    (1, 'Сотрудник4 <user9@example.org>', 'Re:  ИНДОРС !!!!!!', 2, {INBOX, DONE, WORK}, {'\\Seen'}),   # как 26.11: «Учтено» + «в работе», открытый вопрос
    (2, 'Сотрудник12 <user23@example.org>', 'Re: план', 2, {INBOX, DONE}, {'\\Seen', '\\Flagged'}),    # звёздочка — не трогать
    (3, 'Сотрудник3 <user43@example.org>', 'Ответ: Продажи в разрезе типов', 1, {INBOX}, set()),     # отчёт учтён, но это ответ человека
    (4, 'Сотрудник3 <user43@example.org>', 'RE: Продажи в разрезе типов', 1, {INBOX, DONE}, {'\\Seen'}),   # тот же случай, Claude разобрал и поставил «Учтено»
    (5, 'Отчёт 1С <user2@example.org>', 'Re: Складские остатки', 1, {INBOX}, set()),               # рассылка 1С — по-прежнему сама
    (6, 'Сотрудник56 <user54@example.org>', 'Продажи в разрезе (без Re)', 1, {INBOX}, set()),        # учтённый отчёт не-ответ — как раньше
    (7, ME, 'Motion cam 1', 1, {INBOX}, set()),
]
R_GIDS = {3, 4, 5, 6}
T, S, jl, js = home(); G = build()
R = IA.tidy_1c(G, FL, 'INBOX', 7, T, jl, js, lambda *a: LOG.append(a), now=NOW, md='on')
check(gids(G, INBOX) == [1, 2, 3], 'во «Входящих» остались: «в работе», со звёздочкой, ответ человека без ярлыка — ' + str(gids(G, INBOX)))
check(G.m[1]['flags'] == {'\\Seen'} and G.m[2]['flags'] == {'\\Seen', '\\Flagged'} and G.m[3]['flags'] == set(), 'их флаги не менялись (ответ человека — непрочитан)')
check(not any(c[0] in ('STORE', 'MOVE') and c[1] == INBOX and c[2] in ('1', '2', '3') for c in G.calls), 'по ним ни STORE, ни MOVE')
check(4 in gids(G, DONE) and G.m[4]['flags'] == {'\\Seen'}, 'ответ человека с ярлыком «Учтено» и прочитан (решение Claude) — убран, флаги не менялись')
check(5 in gids(G, DONE) and '\\Seen' in G.m[5]['flags'] and 6 in gids(G, DONE), 'рассылка 1С (даже «Re:») и отчёт не-ответ — «Учтено», как раньше')
check(7 in gids(G, CAM), 'камера — «Видеонаблюдение»')
check(R['wait'] == 2 and R['left'] == 1 and R['last']['moved'] == {'Учтено на портале': 3, 'Видеонаблюдение': 1}, 'итог: ждут 2, не тронуто 1: ' + json.dumps(R['last'], ensure_ascii=False))
assert_safe(G, 'живой ящик')
check(IA._auto_done('user2@example.org', 'Re: x') and IA._auto_done('user45@example.org', 'RE: детализация') and IA._auto_done('user43@example.org', 'Продажи в разрезе')
      and not IA._auto_done('user43@example.org', 'Ответ: Продажи') and not IA._auto_done('user23@example.org', 'Re[2]: план') and IA._auto_done('user4@example.org', 'Fwd: Складские остатки'),
      '_auto_done: рассылки 1С/МТС и не-ответы — да; «Re:/Ответ:» людей — нет; пересылка — да')
print('test_tidy_1c: прошло', ok, '— ALL OK')
