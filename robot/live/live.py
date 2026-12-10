#!/usr/bin/env python3
# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — хостинг сам забирает отчёты из почты и обновляет данные сайта и ботов (27.10.2026, пользователь:
«все отчёты должны забираться с почты скриптом и обновляться на сайте», «всё должно работать автоматически без твоего участия»).

Запуск — cron хостинга раз в 10 минут:  python3 -I ~/.fabrika_live/code/live.py        (--rebuild — пересчитать всё заново)
1) Почта. IMAP imap.gmail.com, ящик cfg.json → mail; пароль приложения Gmail — файл ~/.fabrika_live/gmail_app_password
   (его создаёт и вставляет сам пользователь). Письма с отчётами с даты cfg.json → since (01.10.2026):
     ПДО imm@ «Отчет ДД.ММ.ГГГГ» — выпуск (pdf) и ведомость (xls); ПЭО econom-2/3@ — «Гальваника»; 1С 1c@ — «Жилпромсервис отчеты»,
     «Складские остатки продукции», «ПКС свободные остатки»; пересылки ПКС и архив «Складские остатки.zip».
   Письмо читается только для чтения; в ящике ничего не меняется. Вложения — в ~/.fabrika_live (вне сайта).
2) Пересчёт тем же кодом, что и у Claude: build_output (выпуск по участкам), parse_1c (склад), stock_data (страница «Склад»), bot_parts (бот).
3) Публикация: st/lb.bin (Telegram-бот) и st/ls.bin (сайт) — шифр T14B1 (поток HMAC-SHA256 + подпись), ключ k_live из cfg.json.
   Открытого текста на сайте нет.
4) В 10:35 МСК (час после последнего по расписанию отчёта) по рабочим дням: каких отчётов за прошлый рабочий день нет →
   письмо на cfg.json → alert_to (через ту же почту), сообщение в MAX (если бот подключён) и пометка в lb.bin — её передаёт Telegram-бот.
0) Перед всем — обновления сайта с Google Диска (deploy.py), если задана папка cfg.json → drive_folder.
5) 27.10.2026: рабочий ящик user4@example.org (Mail.ru) — itm.py: отчёты оттуда же (Gmail больше не обязателен), уведомления о важных письмах
   и черновики ответов через бота (st/mq.bin → Google-скрипт → st/dr.php → «Черновики»). Пароль для внешнего приложения — ~/.fabrika_live/itm_app_password.
6) 29.10.2026, пользователь: «убери почту с хостинга работай напрямую через gmail и mail.ru» (и отправку, и чтение; письма — «с itm@ через Gmail»).
   code/mail_cfg.json {"send": "bot", "read": "gas"} (спецификация — fabrika/notes/mail_via_gmail.md; нет файла — как раньше):
   send="bot" — очередь outbox/ отдаётся скрипту бота в st/mo.bin (mail_q.bot_work), подтверждения — st/mo.php → outbox/acks/;
   read="gas" — ни imap.gmail.com, ни imap.mail.ru: отчёты приносит скрипт бота (st/in.php → ~/.fabrika_live/inbox_gas/*.json),
   участок reports разбирает их тем же ingest_message, что письма из Gmail (gas_inbox); блоки itm@, которым нужен IMAP, — «отключено»."""
import zlib
import base64, datetime, email, email.header, email.policy, email.utils, fcntl, hashlib, hmac, imaplib, json, os, re, secrets, smtplib, socket, ssl, sys, time
def _rd(p, mode='r', **kw):   # 14.11.2026: CodeQL py/file-not-closed — файл читается и сразу закрывается
    with open(p, mode, **kw) as _f: return _f.read()

L = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # ~/.fabrika_live
CODE = os.path.join(L, 'code')
with open(os.path.join(L, 'cfg.json'), encoding='utf-8') as _cf: CFG = json.load(_cf)
OUTD, STKD, STATE, LOGD = os.path.join(L, 'out'), os.path.join(L, 'stock'), os.path.join(L, 'state'), os.path.join(L, 'log')
for _d in (OUTD, os.path.join(OUTD, 'raw'), STKD, os.path.join(STKD, 'raw'), STATE, LOGD): os.makedirs(_d, exist_ok=True)
os.environ.update({'FABRIKA_OUT_DIR': OUTD, 'FABRIKA_OUT_JSON': os.path.join(STATE, 'output.json'), 'FABRIKA_PDF': 'pypdf'})
sys.path[:0] = [os.path.join(L, 'py'), CODE]
import build_output as BO, ingest as IG, parse_1c as P1, stock_data as SD, bot_parts as BP
import safe_doc as SAFE                 # 04.11.2026 аудит 29.10 (Ж4, В7): проверка вложений до разбора — размер, zip-бомба, DOCTYPE/ENTITY, архив в архиве

MSK = datetime.timezone(datetime.timedelta(hours=3))
SITE = CFG.get('site') or os.path.join(os.path.dirname(L), 'www', 'techfabrikant.ru')
KEY = bytes.fromhex(CFG['k_live'])
# 29.10.2026, аудит безопасности (К1): k_live есть у каждого вошедшего на сайт (assets/live.js), а им же шифровались файлы только для
# владельца (почта itm@ — mq.bin, вопросы без ответа — ua.bin, переписка групп — grp.bin, выгрузки exp_*.bin, напоминания rem/poll, diag).
# Теперь у владельческих файлов свой ключ k_owner = HMAC(BOT_KEY, 'fabrika-owner-v1'): его знают только скрипт бота и хостинг
# (code/k_owner.txt, 0600, приходит зашифрованным пакетом); пока файла нет — старый ключ (ничего не ломается, но и защиты нет).
def _key_file(name, default):
    try:
        h = _rd(os.path.join(L, 'code', name), encoding='utf-8').strip()
        return bytes.fromhex(h) if re.fullmatch(r'[0-9a-f]{64}', h) else default
    except Exception: return default
# 30.10.2026 аудит P13 (DESIGN 5): без корректного k_owner.txt файлы владельца НЕ публикуются (раньше — ключом сайта k_live, который есть у всех
# вошедших на портал); publish() шлёт оповещение владельцу. ИЗМЕНЕНИЕ ПОВЕДЕНИЯ: нет ключа — mq/ua/grp/diag/rem/poll/gl/mo.bin и exp_* не обновляются.
KEY_OWNER = _key_file('k_owner.txt', None)
OWNER_BINS = ('ua.bin', 'grp.bin', 'mq.bin', 'diag.bin', 'rem.bin', 'poll.bin', 'gl.bin',   # gl.bin — ТК ГЛОНАСС, «Только я» (29.10.2026)
              'mo.bin', 'grpp.bin', 'mxsurvey.bin', 'glm.bin')   # glm.bin — ГЛОНАСС за месяц для сверки путевых листов (11.11.2026)         # mxsurvey.bin — опросы в группах MAX с именами отвечавших (03.11.2026, mx_survey.py)
              # grpp.bin — группа MAX «Производство» (02.11.2026); mo.bin — исходящие письма для скрипта бота (send="bot", 29.10.2026)
OWNER_BINS += ('rez.bin',)   # 08.12.2026: резервы — кто не ответил, ответы сотрудников (rez_push.py) — только ключом владельца
OWNER_BINS += ('calls.bin', 'vpbx.bin')   # 05.12.2026, Т. В. (опрос): звонки МТС (номера, ФИО) — только ключом владельца, страница берёт их у бота (op 'sec')
# 05.12.2026, Т. В. (опрос): «цены и комиссии Ozon, суммы ущерба и тексты писем офисов — закрыть ключом владельца». В этих файлах закрытые поля
#   вынимаются: st/<имя> — без них (его открывают все вошедшие на портал), сами поля — st/<имя без .bin>_k.bin ключом владельца, списком [путь, значение].
#   Их отдаёт бот (SecPortal.gs, part 'ov_<имя>') владельцу и тем, кому он нажал «Пустить»; страница доливает поля, если совпала метка _sk.
#   (под-ключ, поля): поля вынимаются только внутри под-ключа (None — везде). sales.bin: тексты отчётов MAX (reports.x) остаются — закрыты письма.
SEC_SPLIT = {'oz.bin': (None, ('p', 'old', 'pd', 'mn', 'com', 'ci', 'oz', 'ext', 'self', 'price')),
             'ozd.bin': (None, ('fin',)), 'recl.bin': (None, ('sum',)), 'sales.bin': ('mail', ('x', 's', 'a'))}


def is_owner_bin(name):
    return name in OWNER_BINS or name.startswith('exp_') or name.endswith('_k.bin')


def sec_split(obj, under, keys):
    """05.12.2026: → (копия obj без закрытых полей, [[путь, значение], …]); obj не меняется"""
    pub = json.loads(json.dumps(obj, ensure_ascii=False)); ov = []
    def walk(o, path, inside):
        if isinstance(o, dict):
            for k in list(o):
                if inside and k in keys: ov.append([path + [k], o.pop(k)])
                else: walk(o[k], path + [k], inside or k == under)
        elif isinstance(o, list):
            for i, v in enumerate(o): walk(v, path + [i], inside)
    walk(pub, [], under is None)
    return pub, ov
socket.setdefaulttimeout(90)

# what comes every working day (for the previous working day) and when — the user's mail, 20–26.10.2026
#   kind, name, usual time МСК, 'prev' — the report is for the previous working day; 'same' — dated today (1С: the balance at 0:00)
REPORTS = [
    ('sklad:Операторские кресла', '1С «Жилпромсервис отчеты» — операторские кресла', '08:30', 'same'),
    ('sklad:Руководительские кресла', '1С «Жилпромсервис отчеты» — руководительские кресла', '08:30', 'same'),
    ('galv', 'ПЭО «Гальваника» (траверсы)', '08:50', 'prev'),
    ('sklad:Стулья', '1С «Складские остатки продукции» — стулья', '09:00', 'same'),
    ('sklad:Мягкая мебель', '1С «Складские остатки продукции» — мягкая мебель', '09:00', 'same'),
    ('vypusk', 'ПДО «Отчёт выпуска производства»', '09:15', 'prev'),
    ('vedomost', 'ПДО «Ведомость по заказам на производство» (сдано на склад)', '09:15', 'prev'),
    ('pks', '1С «ПКС свободные остатки склада»', '09:35', 'same'),
]
CHECK_AT = CFG.get('check_at') or '10:35'
# 04.11.2026: Gmail считает «11_Гальваника» одним словом — «Гальваника» в запросе такое письмо не находит; перечисляем «01_…12_Гальваника».
GALV_Q = '(Гальваника OR ' + ' OR '.join('%02d_Гальваника' % m for m in range(1, 13)) + ')'
QUERY = ('(((from:user35@example.org subject:Отчет) OR ((from:user22@example.org OR from:user21@example.org) ' + GALV_Q + ')'
         ' OR (from:user2@example.org (subject:"Складские остатки" OR subject:"Жилпромсервис отчеты" OR subject:"ПКС свободные остатки"))'
         ' OR ((from:user4@example.org OR from:user3@example.org) (subject:"ПКС свободные остатки" OR subject:"Складские остатки"))'
         ' OR (from:user37@example.org filename:zip)'
         ' OR ((from:user6@example.org OR from:user42@example.org) filename:xlsx (отзывов OR отзывы))) has:attachment'   # 03.11.2026: выгрузка отзывов Ozon (А. Сотрудник20, e-commerce) шла в owner@ — st/ozrev.bin не появлялся
         ' OR ((from:user22@example.org OR from:user21@example.org) ' + GALV_Q + ')) after:')   # 03.11.2026: письмо ПЭО «выпуска в 1С нет» — без вложения
GALV_FROM = ('user22@example.org', 'user21@example.org')
GALV_DATE = re.compile(r'за\s+(\d{1,2})\.(\d{1,2})(?:\.(\d{4}|\d{2}))?(?!\d)', re.I)
GALV_NO = re.compile(r'отсутству\w*|\bнет\b|не\s+внес[её]н\w*|не\s+провед[её]н\w*|не\s+заведен\w*|не\s+заведён\w*', re.I)
GALV_WHAT = re.compile(r'выпуск\w*|данн\w*|1\s*[СC]\b', re.I)
GALV_SINCE = re.compile(r'(?<![А-Яа-яЁёA-Za-z])(?:начиная\s+)?[сc]\s+(\d{1,2})\.(\d{1,2})(?:\.(\d{4}|\d{2}))?(?!\d)', re.I)   # 05.11.2026: «выпуска нет с 02.11» (с — кириллица или латиница)


def galv_none(frm, subj, text, sent, has_pdf):
    """03.11.2026 (Т. В.: робот должен отличать «отчёт не пришёл» от «ПЭО сообщила, что выпуска в 1С нет»): письмо ПЭО с темой «…Гальваника…»
    без PDF, где сказано, что выпуск за дату в 1С отсутствует / нет / не внесён / не проведён → дата 'ГГГГ-ММ-ДД' (за неё отчёт считается пришедшим,
    выпуска нет), иначе None. Пример: 03.11 08:51 Сотрудник68 «11_Гальваника НОЯБРЬ 2026»: «…выпуск по участку гальванического покрытия
    за 02.11.2026 в 1С отсутствуют»."""
    if has_pdf or (frm or '').lower() not in GALV_FROM or 'гальваник' not in (subj or '').lower(): return None
    t = re.sub(r'\s+', ' ', text or '')
    for m in GALV_DATE.finditer(t):
        win = t[max(0, m.start() - 160): m.end() + 160]
        if not (GALV_NO.search(win) and GALV_WHAT.search(win)): continue
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if y: y = int(y) + (2000 if len(y) == 2 else 0)
        else: y = sent.year - (1 if mo > sent.month + 1 else 0)          # без года: ближайшая прошедшая дата
        try: dt = datetime.date(y, mo, d)
        except ValueError: continue
        if dt > sent.date() or (sent.date() - dt).days > 40: continue
        return dt.isoformat()
    return None


def galv_none_since(frm, subj, text, sent, has_pdf):
    """05.11.2026 (сверка 15:05: письмо Сотрудник68 05.11 09:00 «выпуска нет c 02.11» не распознано — galv_none понимает только «за ДД.ММ»,
    из-за этого ушло ложное «гальваника за 03.11 не пришла»): «выпуска в 1С нет с ДД.ММ» → все даты от ДД.ММ по день до письма
    (за них отчёт считается пришедшим, выпуска нет); иначе []. Те же условия, что у galv_none: ПЭО, тема «…Гальваника…», без PDF."""
    if has_pdf or (frm or '').lower() not in GALV_FROM or 'гальваник' not in (subj or '').lower(): return []
    t = re.sub(r'\s+', ' ', text or '')
    for m in GALV_SINCE.finditer(t):
        win = t[max(0, m.start() - 160): m.end() + 160]
        if not (GALV_NO.search(win) and GALV_WHAT.search(win)): continue
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if y: y = int(y) + (2000 if len(y) == 2 else 0)
        else: y = sent.year - (1 if mo > sent.month + 1 else 0)
        try: dt = datetime.date(y, mo, d)
        except ValueError: continue
        last = sent.date() - datetime.timedelta(days=1)
        if dt > last or (sent.date() - dt).days > 40: continue
        out = []
        while dt <= last: out.append(dt.isoformat()); dt += datetime.timedelta(days=1)
        return out
    return []


def _body_text(msg):
    try:
        b = msg.get_body(preferencelist=('plain', 'html'))
        s = b.get_content() if b is not None else ''
    except Exception: s = ''
    if s and '<' in s and '>' in s: s = re.sub(r'<[^>]+>', ' ', s)
    if s and '&' in s:                                     # 04.11.2026: «за&nbsp;02.11» — сущности HTML мешали galv_none
        import html as _html
        s = _html.unescape(s).replace('\xa0', ' ')
    return s[:20000]


def now(): return datetime.datetime.now(MSK)
def iso(t): return t.strftime('%Y-%m-%dT%H:%M')


def log(*a):
    f = os.path.join(LOGD, 'live.log')
    if os.path.exists(f) and os.path.getsize(f) > 1000000: os.replace(f, f + '.1')
    try:                                                   # 05.12.2026: полный диск — лог не пишется, но робот не падает и тревога уходит
        with open(f, 'a', encoding='utf-8') as h: h.write(now().strftime('%d.%m %H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')
    except OSError: pass


# 30.10.2026 аудит P8: файлы состояния, без которых робот шлёт повторы (письма, пакеты, оповещения) или ложные «не пришли»: битый JSON больше
# НЕ считается пустым. Битый → <файл>.corrupt-<время> + оповещение; есть хорошая копия <файл>.bak (её пишет jsave после каждой записи) —
# восстановление из неё; нет — StateCorrupt: зависимый блок пропускается (fail closed), пока не убрать state/<файл>.corrupt (см. INSTALL_py.md).
CRIT_STATE = ('deploy.json', 'mail_out.json', 'recv.json', 'status.json', 'alerts.json', 'stock_mail.json')


class StateCorrupt(Exception):
    """30.10.2026 аудит P8: файл состояния повреждён и не восстановлен из .bak — зависимый блок не выполняется"""


def _jread(p):
    with open(p, encoding='utf-8') as f: return json.load(f)


def _jwrite(p, v):
    """30.10.2026 аудит P9: запись через свой временный файл + fsync + os.replace (обрыв посередине не портит прежний файл)"""
    tmp = '%s.%d.tmp' % (p, os.getpid())                                # 29.10.2026: свой временный файл у каждого процесса
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(v, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, p)


def _fixing(p):
    """10.12.2026 ревью ROB-6: файл только что отложен как испорченный (*.corrupt-<время> моложе минуты) — его восстанавливает другой процесс"""
    import glob
    try: return any(time.time() - os.path.getmtime(x) < 60 or time.time() - os.path.getctime(x) < 60 for x in glob.glob(glob.escape(p) + '.corrupt-*'))
    except Exception: return False


def jload(n, d, peek=False, _again=True):
    """peek=True — только посмотреть (без переименований и оповещений; при любой ошибке — d)"""
    p = os.path.join(STATE, n)
    crit = n in CRIT_STATE
    try: return _jread(p)
    except FileNotFoundError:
        if crit and not peek and _fixing(p):                            # 10.12.2026 ревью ROB-6: другой процесс сейчас восстанавливает файл из .bak —
            for _ in range(8):                                          #   подождать и прочитать заново, а не вернуть «пусто» (дубли писем, ложные «не получен»)
                time.sleep(0.5)
                try: return _jread(p)
                except FileNotFoundError: continue
                except Exception: break
            raise StateCorrupt(n)
        if crit and not peek and os.path.exists(p + '.corrupt'):         # 30.10.2026 аудит P8: файл был битым и не восстановлен — блок стоит
            alert('state:' + n, 'Фабрика: файл состояния %s повреждён, резервной копии нет — зависимый блок робота остановлен (чтобы не было повторов '
                  'писем и пакетов). Разобрать: ~/.fabrika_live/state/%s.corrupt (см. INSTALL_py.md, «Повреждённые файлы состояния»).' % (n, n), critical=True)
            raise StateCorrupt(n)
        return d
    except Exception as e:
        if peek: return d
        err = e
    ts = time.strftime('%Y%m%d-%H%M%S'); ev = '%s.corrupt-%s' % (p, ts)
    try: os.replace(p, ev)
    except OSError:                                                     # другой процесс уже разбирается с этим файлом — прочитать заново
        return jload(n, d, peek, False) if _again else d
    log('  ! файл состояния повреждён:', n, '→', os.path.basename(ev), err.__class__.__name__, str(err)[:100])
    if not crit:
        alert('state:' + n, 'Фабрика: файл состояния %s был повреждён (%s) — отложен как %s, участок начал его заново.' % (n, err.__class__.__name__, os.path.basename(ev)))
        return d
    try:
        v = _jread(p + '.bak'); _jwrite(p, v)
        alert('state_bak:' + n, 'Фабрика: файл состояния %s был повреждён — восстановлен из резервной копии %s.bak (последняя удачная запись); '
              'испорченный — %s.' % (n, n, os.path.basename(ev)))
        log('  файл состояния', n, 'восстановлен из .bak')
        return v
    except Exception: pass
    if not os.path.exists(p + '.corrupt'): os.replace(ev, p + '.corrupt')
    alert('state:' + n, 'Фабрика: файл состояния %s повреждён, резервной копии нет — зависимый блок робота остановлен (чтобы не было повторов писем '
          'и пакетов). Разобрать: ~/.fabrika_live/state/%s.corrupt (см. INSTALL_py.md, «Повреждённые файлы состояния»).' % (n, n), critical=True)
    raise StateCorrupt(n)


def jsave(n, v):
    p = os.path.join(STATE, n)
    _jwrite(p, v)
    if n in CRIT_STATE:                                                 # 30.10.2026 аудит P8: .bak — копия последней удачной записи
        try: _jwrite(p + '.bak', v)
        except Exception as e: log('  ! .bak', n, e.__class__.__name__, e)


# REDACTED_B64_1 30.10.2026 аудит P12 (DESIGN 7): оповещения владельцу
# alert(key, text, critical=False): не чаще раза в 6 ч на ключ (state/alerts_sent.json, атомарно, под замком — участки параллельны);
# некритичные с 20:00 до 08:00 МСК копятся и уходят в 08:00 одним сообщением (alert_flush — в конце каждого участка); критичные — сразу.
# Каналы — прежние: max_send (владельцу в MAX) и mail_send (cfg.json → alert_to, как проверка 10:35). Сотрудник2 адресатов нет.
ALERT_EVERY = 6 * 3600


def _alerts_io(fn):
    p = os.path.join(STATE, 'alerts_sent.json')
    lk = open(os.path.join(STATE, 'alerts_sent.lock'), 'a+')
    try:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try: S = _jread(p)
        except FileNotFoundError: S = None
        except Exception:                                               # сам журнал оповещений битый — заново (без оповещения о нём: иначе петля)
            try: os.replace(p, p + '.corrupt-' + time.strftime('%Y%m%d-%H%M%S'))
            except OSError: pass  # необязательный шаг: сбой не мешает работе робота
            S = None
        if not isinstance(S, dict): S = {}
        if not isinstance(S.get('k'), dict): S['k'] = {}
        if not isinstance(S.get('q'), list): S['q'] = []
        out = fn(S)
        _jwrite(p, S)
        return out
    finally: lk.close()


def _quiet(t): return not ('08:00' <= t.strftime('%H:%M') < '20:00')


def _alert_outcome(r1, r2):
    """14.11.2026 (ревью Рекса, CG-10 п. 5): 'ok' — хотя бы один канал принял; 'unknown' — исход неизвестен (таймаут после отправки:
    не повторять вслепую); 'fail' — оба канала явно отказали (можно повторить)"""
    rs = [str(r1), str(r2)]
    if any(r.startswith('ok') for r in rs): return 'ok'
    if any('неизвестно' in r for r in rs): return 'unknown'
    return 'fail'


def _alert_send(subject, text, outcome=None):
    r1 = mail_send(subject, text); r2 = max_send(text)
    log('оповещение:', subject[:90], '; письмо', r1, '; MAX', r2)
    if outcome is not None: outcome.append(_alert_outcome(r1, r2))
    return 'письмо: %s; MAX: %s' % (r1, r2)


def alert(key, text, critical=False):
    """→ что сделано: 'письмо …; MAX …' / 'повтор …' / 'отложено до 08:00' / ошибка"""
    t = now(); ts = time.time(); key = str(key)[:120]
    def step(S):
        if ts - float(S['k'].get(key) or 0) < ALERT_EVERY: return 'повтор: не чаще раза в 6 ч'
        S['k'][key] = ts
        S['k'] = {k: v for k, v in S['k'].items() if ts - float(v or 0) < 7 * 86400}
        if not critical and _quiet(t):
            S['q'] = (S['q'] + [{'t': iso(t), 'key': key, 'text': str(text)[:1500]}])[-60:]
            return 'отложено до 08:00'
        return None
    try: r = _alerts_io(step)
    except Exception as e:
        log('  ! оповещение', key, e.__class__.__name__, e)
        if critical and now().minute < 10:                 # 05.12.2026: журнал не пишется (полный диск) — критичное всё равно в MAX, раз в час (без журнала дублей)
            try: return 'без журнала: MAX %s' % max_send(str(text))
            except Exception as e2: return 'ошибка журнала оповещений: %s; MAX: %s' % (e.__class__.__name__, e2.__class__.__name__)
        return 'ошибка журнала оповещений: %s' % e.__class__.__name__
    if r: log('оповещение', key + ':', r); return r
    first = str(text).split('\n')[0]
    subj = first if first.startswith('Фабрика') else 'Фабрика: ' + first
    oc = []
    res = _alert_send(subj if len(subj) <= 150 else subj[:147].rstrip() + '…', str(text), oc)
    if oc and oc[0] == 'fail':                             # оба канала явно отказали — не глушить повтор на 6 ч
        def undo(S):
            if S['k'].get(key) == ts: S['k'].pop(key, None)
        try: _alerts_io(undo)
        except Exception as e: log('  ! оповещение', key, 'откат отметки:', e.__class__.__name__, e)
    return res


def alert_flush():
    """Ночные оповещения после 08:00: один целый пакет на проход, без параллельных отправок."""
    if _quiet(now()): return None
    # Отдельный межпроцессный замок: обычные alert() могут дополнять очередь во время отправки.
    try:
        with open(os.path.join(STATE, 'alerts_flush.lock'), 'a+') as lk:
            try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError: return None
            return _alert_flush_locked()
    except Exception as e:
        log('  ! оповещения за ночь:', e.__class__.__name__, e)
        return None


def _alert_flush_locked():
    # 14.11.2026 (ревью Рекса, CG-10 п. 5): очередь не очищается до отправки. Убираем ровно отправленные записи, если канал принял
    #   или исход неизвестен (без слепого повтора); при явном отказе обоих каналов записи остаются до следующего прохода.
    try: q = _alerts_io(lambda S: list(S['q']))
    except Exception as e: log('  ! оповещения за ночь:', e.__class__.__name__, e); return None
    if not q: return None
    # MAX обрезает текст до 3990 символов. Даже если принял только MAX, весь пакет должен поместиться.
    # Берём целые записи; остаток остаётся в очереди, а не теряется после text[:12000].
    batch, parts = [], []
    for x in q:
        part = '• %s — %s' % (x.get('t', '')[11:16], x.get('text'))
        candidate = 'Фабрика: оповещения робота с 20:00 до 08:00 (%d):\n\n' % (len(batch) + 1) + '\n\n'.join(parts + [part])
        if len(candidate) > 3990: break
        batch.append(x); parts.append(part)
    if not batch:
        log('  ! оповещения за ночь: первая запись превышает лимит; очередь сохранена')
        return None
    text = 'Фабрика: оповещения робота с 20:00 до 08:00 (%d):\n\n' % len(batch) + '\n\n'.join(parts)
    oc = []
    res = _alert_send('Фабрика: оповещения за ночь (%d)' % len(batch), text, oc)
    if oc and oc[0] != 'fail':
        def drop(S):
            # Удаляем только взятые в пакет экземпляры, сохраняя добавленные во время отправки.
            for x in batch:
                try: S['q'].remove(x)
                except ValueError: pass   # намеренно: это оповещение уже убрал из очереди другой проход
        try: _alerts_io(drop)
        except Exception as e: log('  ! оповещения за ночь: очистка очереди:', e.__class__.__name__, e)
        if oc[0] == 'unknown': log('  ! оповещения за ночь: исход отправки неизвестен — повторно не шлём')
    else: log('  ! оповещения за ночь: оба канала отказали — очередь сохранена до следующего прохода')
    return res


def is_workday(d):
    """30.10.2026 аудит P21: рабочий день — по build_output и по общему списку праздников mx_ctl.HOLIDAYS (один список на робота)"""
    try:
        import mx_ctl as MCT
        if d.isoformat() in MCT.HOLIDAYS: return False
    except Exception:
        # намеренно: если список mx_ctl недоступен, рабочий день определяет BO.is_workday ниже.
        pass
    return BO.is_workday(d)


def prev_workday(d):
    d -= datetime.timedelta(days=1)
    while not is_workday(d): d -= datetime.timedelta(days=1)
    return d


# REDACTED_B64_1 1) mail
# 04.11.2026, Т. В. Сотрудник20: «user3@example.org — лично мой ящик… Почту ты пока читаешь, пока не перестанет туда служебная почта приходить.
# Во всём остальном owner@ не используешь вообще». Поэтому: ЧТЕНИЕ отчётов из Gmail владельца (cfg.json → mail) — пока остаётся (OWNER_GMAIL_READ),
# выключить — когда служебная почта перестанет туда приходить (False + пакет кода); ОТПРАВКА с Gmail владельца (запасной SMTP) — выключена совсем,
# запасной путь — служебный ящик 1c@.
OWNER_GMAIL_READ = True
OWNER_GMAIL_SEND = False
OWNER_GMAIL_MSG = 'отключено: ящик владельца owner@ не читается; почта — 1c@ и itm@'


def app_password():
    p = os.path.join(L, 'gmail_app_password')
    try: os.chmod(p, 0o600)                                 # 27.10.2026: the file is made in ISPmanager with 644
    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    try: return re.sub(r'\s+', '', _rd(p, encoding='utf-8'))
    except Exception: return ''


def all_mail(M):
    typ, data = M.list()
    for line in data or []:
        line = line.decode('utf-8', 'replace') if isinstance(line, bytes) else str(line)
        if '\\All' in line:
            m = re.search(r'"([^"]+)"\s*$', line) or re.search(r'(\S+)\s*$', line)
            if m: return m.group(1)
    return 'INBOX'


def fetch_mail(seen, limit=60, budget=200):
    """new report messages → [(uid, raw bytes)], oldest first; returns (messages, status text)"""
    import mail_q as MQ
    if not OWNER_GMAIL_READ: return [], OWNER_GMAIL_MSG     # 04.11.2026: выключатель чтения ящика владельца (когда служебная почта туда перестанет приходить)
    if MQ.read_gas(): return [], MQ.OFF                     # 29.10.2026: read="gas" — imap.gmail.com не открывается, письма приносит бот (gas_inbox)
    if MQ.read_off(): return [], 'отключено: ' + (MQ.mode().get('err') or 'режим почты не задан')   # 01.11.2026, замечание 05: ящик владельца не открываем
    if MQ.read_1c(): return [], MQ.OFF_1C                   # 30.10.2026: read="1c" — Gmail cfg.json → mail (ящик владельца) не открывается; отчёты — из 1c@ (run_1c)
    pw = app_password()
    if not pw: return [], 'нет пароля приложения Gmail'
    t0 = time.time()
    M = imaplib.IMAP4_SSL('imap.gmail.com', 993, ssl_context=ssl.create_default_context())   # 3.6: without a context the certificate is not checked
    try:
        M.login(CFG['mail'], pw)
        box = all_mail(M)
        typ, _ = M.select('"%s"' % box, readonly=True)
        if typ != 'OK': return [], 'не открылась папка «Вся почта»'
        uv = (M.untagged_responses.get('UIDVALIDITY') or [b''])[0]
        uv = uv.decode() if isinstance(uv, bytes) else str(uv)
        if seen.get('uv') != uv: seen['uv'], seen['uids'] = uv, []
        M.literal = (QUERY + CFG.get('since', '2026-10-01').replace('-', '/')).encode('utf-8')
        typ, data = M.uid('SEARCH', 'CHARSET', 'UTF-8', 'X-GM-RAW')
        if typ != 'OK': return [], 'поиск писем не прошёл'
        uids = [u.decode() for u in (data[0] or b'').split()]
        old = set(seen.get('uids') or [])
        out = []
        for u in sorted((u for u in uids if u not in old), key=int)[:limit]:
            typ, d = M.uid('FETCH', u, '(RFC822)')
            raw = next((x[1] for x in d if isinstance(x, tuple)), None)
            if raw: out.append((u, raw))
            if time.time() - t0 > budget: break
        return out, 'ok'
    finally:
        try: M.logout()
        except Exception:
            # намеренно: ошибка завершения IMAP-сеанса не должна отменять уже обработанные письма.
            pass


KNOWN_EXT = ('pdf', 'xls', 'xlsx', 'xlsm', 'xlsb', 'zip', 'rar', '7z', 'doc', 'docx', 'csv', 'txt', 'odt', 'ods', 'jpg', 'jpeg', 'png', 'rtf', 'xml')


def decode_name(fn):
    try: fn = str(email.header.make_header(email.header.decode_header(fn)))
    except Exception:
        # намеренно: при ошибке декодирования MIME-заголовка сохраняем исходное имя.
        pass
    fn = re.sub(r'[\t\r\n]+', '', fn)          # 27.10: Mail.ru переносит имя файла посреди слова (CRLF+TAB) — TAB убираем
    m = re.match(r'^(.*)\.([A-Za-z0-9 ]{2,8})$', fn)     # 27.10: перенос с пробелом ломает расширение: «Гальваника ОКТЯБРЬ 2026.p df»
    if m and ' ' in m.group(2) and m.group(2).replace(' ', '').lower() in KNOWN_EXT: fn = m.group(1) + '.' + m.group(2).replace(' ', '')
    return fn


class IngestRetry(Exception):
    """30.10.2026 аудит P16: вложение отчёта не легло из-за среды (диск, права — OSError) — письмо разобрать ещё раз в следующий прогон"""


INGEST_WARN = []        # 30.10.2026 аудит P16: вложения отчётов, которые не разобрались (формат) — участок reports сообщает владельцу
SALES_DAY_SUBJ = re.compile(r'Продажи в разрезе|Продажи в течение месяца|Продажи за вчера-месяц', re.I)   # 23.11.2026: + скользящее окно 1С (sales_day.parse_roll)
# было: SALES_DAY_SUBJ = re.compile(r'Продажи в разрезе', re.I)   # 30.10.2026: ежедневные рассылки 1С о продажах (sales_day.py)
SALES_TODAY_SUBJ = re.compile(r'Продажи\s+на\s+сегодняшн', re.I)   # 28.11.2026: «Продажи на сегодняшний день» (10:00, 15:00) — неполный день, отдельно (sales_day.merge_today)
QUAR_TRIES = 3          # 30.10.2026 аудит P16: столько попыток разбора письма, дальше — карантин и оповещение


def ingest_message(raw, recv):
    """attachments → out/raw/ДАТА (выпуск, гальваника, ведомость) and stock/raw/ДАТА (1С); → list of received items"""
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    subj, frm = str(msg['Subject'] or ''), str(msg['From'] or '')
    try: sent = email.utils.parsedate_to_datetime(msg['Date']).astimezone(MSK)
    except Exception: sent = now()
    mid = hashlib.sha256(str(msg['Message-ID'] or subj + str(sent)).encode('utf-8')).hexdigest()[:16]
    sdate = P1._date_from_text(subj) or sent.date().isoformat()
    got, names, oserr = [], [], []
    for part in msg.walk():
        fn = part.get_filename()
        if not fn: continue
        fn = decode_name(fn); data = part.get_payload(decode=True) or b''
        names.append('%s (%d Б)' % (fn[:60], len(data)))
        if not data: continue
        bad = SAFE.check_attachment(fn, data)              # 04.11.2026 аудит 29.10 (Ж4, В7): не прошло — файл не разбирается, владельцу — оповещение
        if bad:
            log('  ! вложение не разобрано (проверка безопасности):', fn[:60], bad)
            INGEST_WARN.append({'mid': mid, 'subj': subj[:120], 'from': frm[:80], 'file': fn[:80], 'err': ('небезопасный файл: ' + bad)[:160]})
            continue
        low = fn.lower()
        k = d = None; last_e = None                        # 30.10.2026 аудит P16: ошибка последнего подходящего разборщика этого вложения
        if low.endswith('.xlsx') and SALES_TODAY_SUBJ.search(subj):
            # 28.11.2026, Т. В.: «Продажи на сегодняшний день» (1С, 10:00 и 15:00) — продажи текущего дня нарастающим итогом → state/sales_today.json
            #   → sales.bin today («Продано сегодня к 15:00»). В итоги дня и месяца (sales_day.json) не идёт; пустой отчёт (выходные) не пишется.
            try:
                import sales_day as SDY
                rec = SDY.parse(data)
                if rec:
                    tdj = jload('sales_today.json', {})
                    put = SDY.merge_today(tdj, rec, iso(sent), SDY.today_slot(sent), fn[:80])
                    if put: jsave('sales_today.json', tdj)
                    log('  продажи на сегодня:', rec['kind'], rec['date'], SDY.today_slot(sent), rec['tot'], 'записано' if put else 'не записано (пусто, не сегодня или старее)')
                    got.append({'k': 'stoday:' + rec['kind'], 'date': rec['date'], 'file': fn})
                    continue
            except Exception as e: log('  ! продажи на сегодня:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith('.xlsx') and re.search(r'по\s+менеджерам', subj + ' ' + fn, re.I):
            # 30.11.2026, Т. В. («Данные корректны?» → «Исправляй робота»): 1С «Отчёт по менеджерам в разрезе офисов продаж» (10:00) —
            #   отгружено с начала месяца нарастающим итогом → state/sales_day.json pmgr → sales.bin sday.pmgr → карточка «Продажи» (metrics salesMonth)
            try:
                import sales_day as SDY
                pr = SDY.parse_pmgr(data, iso(sent))
                if pr:
                    sdj = jload('sales_day.json', {})
                    if SDY.merge_pmgr(sdj, pr, fn): jsave('sales_day.json', sdj)
                    log('  план по менеджерам:', pr['ym'], pr['asof'], round(pr['fact']), 'из', round(pr['plan']))
                    got.append({'k': 'pmgr', 'date': pr['asof'], 'file': fn})
                    continue
            except Exception as e: log('  ! план по менеджерам:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith('.xlsx') and (SALES_DAY_SUBJ.search(subj) or SALES_DAY_SUBJ.search(fn)) and not SALES_TODAY_SUBJ.search(subj):   # 03.11.2026: тема ответа может быть любой — смотрим и имя файла; 28.11: «на сегодняшний день» — не итог дня
            # 30.10.2026, пользователь: «собери отчеты по продажам - отобрази на сайте» → «Свежие продажи из 1С»: ежедневные рассылки 1С
            #   «Продажи в разрезе типов товаров / мощностей производства» (продажи за день) → state/sales_day.json → sales.bin (sales_rep.py) → «Продажи»
            try:
                import sales_day as SDY
                rec = SDY.parse(data)
                if rec:
                    sdj = jload('sales_day.json', {})
                    SDY.merge(sdj, rec, iso(sent), fn[:80])
                    SDY.lock(sdj, fn[:80])                       # 02.11.2026: закрытые месяцы — из снимков (period_lock.py)
                    sdj['days'] = dict(sorted(sdj.get('days', {}).items())[-60:])
                    jsave('sales_day.json', sdj)
                    got.append({'k': 'sday:' + rec['kind'], 'date': rec['date'], 'file': fn})
                    continue
                mr = SDY.parse_month(data)                   # 30.10.2026: отчёт 1С «Продажи» за месяц по дням (В. В. Сотрудник3) — все дни + сумма месяца
                if mr:
                    sdj = jload('sales_day.json', {})
                    SDY.merge_month(sdj, mr, iso(sent), fn[:80])
                    SDY.lock(sdj, fn[:80])
                    sdj['days'] = dict(sorted(sdj.get('days', {}).items())[-60:])
                    sdj['months'] = dict(sorted((sdj.get('months') or {}).items())[-6:])
                    jsave('sales_day.json', sdj)
                    got.append({'k': 'smon:' + mr['kind'], 'date': max(mr['days']), 'file': fn})
                    continue
                rr = SDY.parse_roll(data)                    # 23.11.2026: «Продажи в течение месяца … (вчера-месяц)» — окно ~30 дней, правит прошлые дни
                if rr:
                    sdj = jload('sales_day.json', {})
                    nr = SDY.merge_roll(sdj, rr, iso(sent), fn[:80])
                    SDY.lock(sdj, fn[:80])
                    sdj['days'] = dict(sorted(sdj.get('days', {}).items())[-60:])
                    sdj['months'] = dict(sorted((sdj.get('months') or {}).items())[-6:])
                    jsave('sales_day.json', sdj)
                    log('  продажи окном:', rr['kind'], rr['from'], '…', rr['to'], 'дней записано', nr)
                    got.append({'k': 'smon:' + rr['kind'], 'date': rr['to'], 'file': fn})
                    continue
            except Exception as e: log('  ! продажи за день:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith('.xlsx') and re.search(r'запас\w*\s*гп|товары\s+на\s+складах', fn + ' ' + subj, re.I):
            # 03.11.2026 (Т. В.: «Возьми отчет от Сотрудник7, используй его как базу… движение по складу в разрезе филиалов… склады брака
            #   внутри отчета… на главной — общее количество согласно того отчета»): 1С «Товары на складах» («Запасы ГП», ежедневно на 1c@ —
            #   запрошено у В. В. Сотрудник3 03.11) → state/stock_mv.json → st/smv.bin, st/smvs.bin (stock_mv.py)
            try:
                import stock_mv as SMV
                rd = SMV.ingest(fn, data, iso(sent), jload, jsave, log)
                if rd:
                    got.append({'k': 'smv', 'date': rd, 'file': fn})
                    continue
            except Exception as e: log('  ! движение по складам:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith('.xlsx') and re.search(r'выгрузк\w*\s+отзыв', fn + ' ' + subj, re.I):
            # 03.11.2026 (Т. В.: «Корягин и ПКС… выгрузка по качеству… почему не взято в раздел?»): еженедельная выгрузка отзывов Ozon
            #   от e-commerce на 1c@ («выгрузка отзывов <период> ПКС.xlsx» / «… ИП Корягин.xlsx») → state/ozrev.json → st/ozrev.bin (rev_oz.py)
            try:
                import rev_oz as ROZ
                rd = ROZ.ingest(fn, data, iso(sent), jload, jsave, log)
                if rd:
                    got.append({'k': 'ozrev', 'date': rd, 'file': fn})
                    continue
            except Exception as e: log('  ! отзывы Ozon:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith('.xlsx') and re.search(r'Реестр\s+рекламаций|ТЗ\s+в\s+работе', subj, re.I) and not SALES_DAY_SUBJ.search(fn):   # 03.11.2026: файлы «Продажи в разрезе…» в письме с «Реестр рекламаций» в теме — не реестр
            # 02.11.2026 (Т. В.: «забыл письма с браками… разбери всю почту»): рассылки 1С на 1c@ «Реестр рекламаций» и «ТЗ в работе» → rep_1c.py
            try:
                import rep_1c as R1C
                rk = R1C.ingest(subj, fn, data, sent.date().isoformat(), jload, jsave, log)
                if rk:
                    got.append({'k': rk[0], 'date': rk[1], 'file': fn})
                    continue
            except Exception as e: log('  ! 1С реестр:', fn, e.__class__.__name__, e); last_e = e
        if low.endswith(('.pdf', '.xls', '.xlsx')):
            try: k, d = IG.store(fn, data, sent.date())
            except Exception as e: log('  ! выпуск:', fn, e.__class__.__name__, e); last_e = e
        if k:
            got.append({'k': k.split('.')[0], 'date': d, 'file': fn})
            continue
        if low.endswith(('.xls', '.xlsx', '.zip')):
            last_e = None
            try:
                for (dd, kind, name, new) in P1._ingest_attachment(os.path.join(STKD, 'raw'), fn, data, sdate,
                                                                   {'subject': subj, 'from': frm, 'date_header': str(msg['Date'] or ''), 'mid': mid}):
                    if kind == 'sklad': got.append({'k': 'sklad:' + re.split(r'\s*\(диаграмма\)', name)[0].strip(), 'date': dd, 'file': name})
                    elif kind == 'pks': got.append({'k': 'pks', 'date': dd, 'file': name})
            except Exception as e: log('  ! склад:', fn, e.__class__.__name__, e); last_e = e
        if last_e is not None:
            if isinstance(last_e, OSError): oserr.append('%s: %s' % (fn[:60], last_e))
            else: INGEST_WARN.append({'mid': mid, 'subj': subj[:120], 'from': frm[:80], 'file': fn[:80], 'err': ('%s %s' % (last_e.__class__.__name__, last_e))[:160]})
    if not any(g['k'] == 'galv' for g in got):              # 03.11.2026: ПЭО — «выпуска за дату в 1С нет» (письмо без PDF)
        gd = galv_none(email.utils.parseaddr(frm)[1], subj, _body_text(msg), sent, any('.pdf' in n.lower() for n in names))
        if gd: got.append({'k': 'galv', 'date': gd, 'file': '', 'none': True})
        else:                                                # 05.11.2026: «нет с ДД.ММ» — по каждой дате до письма
            for gd2 in galv_none_since(email.utils.parseaddr(frm)[1], subj, _body_text(msg), sent, any('.pdf' in n.lower() for n in names)):
                got.append({'k': 'galv', 'date': gd2, 'file': '', 'none': True})
    have = {(r.get('k'), r.get('date'), r.get('mid')) for r in recv}
    for g in got:
        g.update({'got': iso(sent), 'subj': subj[:120], 'mid': mid, 'fr': email.utils.parseaddr(frm)[1][:80]})   # 04.11.2026: отправитель — для файла сверки (sverka.py)
        if (g['k'], g['date'], mid) not in have: recv.append(g)      # 27.10.2026: a re-read of the same letter adds nothing
    log('письмо', iso(sent), subj[:80], '→', ', '.join('%s %s' % (g['k'], g['date']) for g in got) or ('отчётов нет; вложения: ' + ('; '.join(names) or 'нет')))
    if oserr: raise IngestRetry('; '.join(oserr)[:300])   # 30.10.2026 аудит P16: уже разобранное — в recv (повтор ничего не задвоит), письмо — ещё раз
    return got


# 29.10.2026, read="gas" (code/mail_cfg.json): отчёты из Gmail приносит скрипт бота — st/in.php кладёт письмо в
# ~/.fabrika_live/inbox_gas/<id>.json: {"id", "msgid", "from", "to", "subject", "date" (RFC 2822), "text", "att": [{"name", "mime", "b64"}]}
# (формат — fabrika/notes/mail_via_gmail.md, «Интерфейс 2»). Письмо собирается обратно в RFC 822 — те же байты, что FETCH RFC822 из
# imap.gmail.com, — и идёт в тот же ingest_message; потом файл → inbox_gas/done/<день>/ (ничего не удаляется).
GAS_IN = os.path.join(L, 'inbox_gas')
GAS_FILE = re.compile(r'^[0-9A-Za-z_-]{1,64}\.json$')
MIME_RE = re.compile(r'^[\w.+-]+/[\w.+-]+$')


def gas_raw(j):
    """письмо из inbox_gas (dict) → bytes RFC 822"""
    from email.message import EmailMessage
    s_ = lambda v: str(v or '').encode('utf-8', 'replace').decode('utf-8')      # JSON может принести одиночные суррогаты — без них
    m = EmailMessage()
    for k, h in (('from', 'From'), ('to', 'To'), ('subject', 'Subject'), ('date', 'Date'), ('msgid', 'Message-ID')):
        v = re.sub(r'[\r\n\t]+', ' ', s_(j.get(k))).strip()[:2000]
        if not v: continue
        try: m[h] = v
        except Exception:                                   # кривой заголовок (адрес, дата) — без него, разбор отчёта от этого не зависит
            log('  ! письмо от бота: заголовок', h, 'не разобран')
    m.set_content(s_(j.get('text')))
    for a in j.get('att') or []:
        if not isinstance(a, dict): continue
        data = base64.b64decode(a.get('b64') or '')
        mt = str(a.get('mime') or '').strip().lower()
        mt = mt if MIME_RE.match(mt) and not mt.startswith(('multipart/', 'message/')) else 'application/octet-stream'
        name = re.sub(r'[\r\n\t]+', '', s_(a.get('name') or 'file'))[:200] or 'file'
        m.add_attachment(data, maintype=mt.split('/', 1)[0], subtype=mt.split('/', 1)[1], filename=name)
    return m.as_bytes()


GAS_DONE_DAYS = 60                                          # 10.12.2026, Т. В. (опрос): копии писем от бота — 60 дней (оригиналы — в почте 1c@)


def gas_done_gc(now_=None):
    """раз в сутки ночью (00:00–06:00 МСК): папки inbox_gas/done/ГГГГ-ММ-ДД старше GAS_DONE_DAYS — удалить; в журнал «удалено N» → N или None"""
    import shutil
    t = now_ or now(); today = t.strftime('%Y-%m-%d')
    if t.hour >= 6: return None
    g = jload('gas_done_gc.json', {}) or {}
    if g.get('day') == today: return None
    edge = (t - datetime.timedelta(days=GAS_DONE_DAYS)).strftime('%Y-%m-%d'); n = 0
    d0 = os.path.join(GAS_IN, 'done')
    for x in sorted(os.listdir(d0)) if os.path.isdir(d0) else []:
        if re.match(r'^\d{4}-\d\d-\d\d$', x) and x < edge:
            p = os.path.join(d0, x)
            try: n += len(os.listdir(p)); shutil.rmtree(p)
            except OSError as e: log('  ! inbox_gas/done:', x, e.__class__.__name__)
    jsave('gas_done_gc.json', {'day': today, 'n': n, 'edge': edge})
    log('копии писем от бота старше %d дней (до %s): удалено %d' % (GAS_DONE_DAYS, edge, n))
    return n


def gas_inbox(recv, limit=30, budget=150):
    """inbox_gas/*.json → ingest_message (как письма Gmail); пакет обновления («Фабрика: пакет fabrikant-update-…») — mail_pkg, как по почте.
    → состояние {'t', 'new', 'reports', 'pkg', 'bad', 'left'}"""
    t0 = time.time(); today = now().strftime('%Y-%m-%d')
    res = {'t': iso(now()), 'new': 0, 'reports': 0, 'pkg': 0, 'bad': 0}; took = 0
    try: names = sorted((f for f in os.listdir(GAS_IN) if GAS_FILE.match(f)), key=lambda f: os.path.getmtime(os.path.join(GAS_IN, f)))
    except OSError: names = []
    try: gas_done_gc()
    except Exception as e: log('  ! очистка inbox_gas/done:', e.__class__.__name__, e)
    tries = jload('gas_in_tries.json', {})                 # 30.10.2026 аудит P16: письмо, разбор которого упал, — ещё 2 попытки, потом карантин bad/
    for i, f in enumerate(names):
        if i >= limit or time.time() - t0 > budget: break
        p = os.path.join(GAS_IN, f); sub = os.path.join('done', today)
        try:
            with open(p, encoding='utf-8') as _cg1_file_4:
                j = json.load(_cg1_file_4)
            if not isinstance(j, dict): raise ValueError('не объект')
            raw = gas_raw(j)
        except Exception as e:
            log('  ! письмо от бота', f, e.__class__.__name__, str(e)[:120]); res['bad'] += 1; sub = 'bad'; raw = None
            res.setdefault('bad_list', []).append('%s: %s' % (f, e.__class__.__name__))
        if raw is not None:
            res['new'] += 1
            try:
                res['reports'] += len(ingest_message(raw, recv)); tries.pop(f, None)
            except Exception as e:
                log('  ! письмо от бота', f, e.__class__.__name__, e)
                tries[f] = int(tries.get(f) or 0) + 1
                if tries[f] < QUAR_TRIES:                  # 30.10.2026 аудит P16: файл остаётся в inbox_gas — повтор в следующий прогон
                    jsave('gas_in_tries.json', tries); continue
                sub = 'bad'; res['bad'] += 1; tries.pop(f, None)
                res.setdefault('bad_list', []).append('%s: %s %s' % (f, e.__class__.__name__, str(e)[:80]))
            try:
                import mail_pkg as MKP
                msg = email.message_from_bytes(raw, policy=email.policy.default)
                if MKP.SUBJ.search(str(msg['Subject'] or '')): res['pkg'] += MKP.from_msg(L, CFG, msg, log, jload, jsave)
            except Exception as e: log('  ! пакет от бота', f, e.__class__.__name__, e)
        d = os.path.join(GAS_IN, sub); os.makedirs(d, exist_ok=True)
        os.replace(p, os.path.join(d, f)); took += 1
        jsave('gas_in_tries.json', tries)
    res['left'] = len(names) - took
    if res['new'] or res['bad']: log('письма от бота (Gmail):', res['new'], '; отчётов', res['reports'], '; пакетов', res['pkg'], '; не разобрано', res['bad'])
    return res


# REDACTED_B64_1 2) counting
def stock_days(D, sraw, ds):
    """01.11.2026, пользователь: «Во всех отчетах нужны данные за вчера, за прошлую неделю и за прошлый месяц». parse_1c хранит историю
    остатков только за текущий месяц (wh_hist, free_hist) — копим её в state/stock_days.json: дата → {'w': склад → группа → шт, 'f': ПКС «Доступно»
    по столбцам}. Прошлый месяц, если его ещё нет, один раз дособирается из raw (тот же parse_1c.build за последний день того месяца).
    На портал — с 1-го числа прошлого месяца."""
    S = jload('stock_days.json', {})
    def put(X):
        for h in (X or {}).get('wh_hist') or []:
            if h.get('date') and h.get('wh'): S.setdefault(h['date'], {})['w'] = h['wh']
        for h in (X or {}).get('free_hist') or []:
            if h.get('date') and h.get('cols'): S.setdefault(h['date'], {})['f'] = h['cols']
    put(D)
    dt = D.get('date') or ''
    if not re.match(r'\d{4}-\d\d-\d\d$', dt): return {}
    y, m = int(dt[:4]), int(dt[5:7])
    pm = '%04d-%02d' % ((y, m - 1) if m > 1 else (y - 1, 12))
    if not S.get('_bf' + pm) and not any(k[:7] == pm for k in S):
        prev = sorted(d for d in ds if d[:7] == pm)
        if prev:
            try: put(P1.build(os.path.join(sraw, prev[-1]), sraw, os.path.join(STATE, 'stock_prev.json')))
            except (Exception, SystemExit) as e: log('  ! склад по дням: прошлый месяц', pm, e.__class__.__name__, str(e)[:80])
        S['_bf' + pm] = 1
    try:                                                     # 02.11.2026: закрытие месяца — дни закрытых месяцев из снимков (period_lock.py)
        import period_lock as PL
        S = PL.hold_days('stock', S, 'остатки 1С')
    except Exception as e: log('  ! закрытие месяца (остатки):', e.__class__.__name__, e)
    keep = set(sorted(k for k in S if not k.startswith('_'))[-130:])
    S = {k: v for k, v in S.items() if k.startswith('_') or k in keep}
    jsave('stock_days.json', S)
    return {k: S[k] for k in sorted(S) if not k.startswith('_') and k >= pm + '-01'}


def build_all():
    """everything the site and the bots show, from what is in out/ and stock/"""
    parts = {}
    days = sorted(d for d in os.listdir(os.path.join(OUTD, 'raw')) if re.match(r'\d{4}-\d\d-\d\d$', d)
                  and os.path.exists(os.path.join(OUTD, 'raw', d, 'vypusk.pdf')))
    for d in days:                                         # every day with an output report goes into history.json (the month total); the last one → output.json
        BO.main(d)
    if days:
        with open(os.environ['FABRIKA_OUT_JSON'], encoding='utf-8') as _cg1_file_5:
            O = json.load(_cg1_file_5)
        parts['out'] = O
        parts['bot_output'] = BP.output_part(O)
        try: parts['vyp'] = BP.vyp_part(O, BO, os.path.join(OUTD, 'raw', O['date'], 'vypusk.pdf'))
        except Exception as e: log('  ! выпуск по форме ПДО:', e)
    sraw = os.path.join(STKD, 'raw')
    ds = [d for d, (s, p) in P1.find_dates(sraw).items() if s or p]
    if ds:
        D = P1.build(os.path.join(sraw, max(ds)), sraw, os.path.join(STATE, 'stock.json'))
        try:
            with open(os.path.join(STKD, 'avg_sales.json'), encoding='utf-8') as _cg1_file_6:
                PR = json.load(_cg1_file_6)
        except Exception: PR = None
        data, brief = SD.build(D, PR, None)
        try: data['days'] = stock_days(D, sraw, ds)     # 01.11.2026: остатки по дням за прошлый и текущий месяц (вчера / неделя / месяц на портале)
        except Exception as e: log('  ! склад по дням:', e.__class__.__name__, e)
        parts['stock'], parts['brief'] = data, brief
        parts['bot_stock'] = BP.stock_part(data, brief)
        parts['stock_notes'] = D.get('notes') or []
    return parts


# REDACTED_B64_1 3) status and publishing
def last_by_kind(recv):
    last = {}
    for r in recv:
        k = r['k']
        if k not in last or (r['date'], r['got']) > (last[k]['date'], last[k]['got']):
            last[k] = {'date': r['date'], 'got': r['got']}
            if r.get('none'): last[k]['none'] = True       # 03.11.2026: «выпуска в 1С нет» (ПЭО) — отчёт пришёл, данных нет
    return last


def expected(day, last):
    """what should have come by now for the working day «day» → list of rows"""
    rows = []
    if not is_workday(day): return rows                     # 30.10.2026 аудит P21: общий список праздников
    p = prev_workday(day).isoformat()
    for k, n, due, rule in REPORTS:
        want = p if rule == 'prev' else day.isoformat()
        L_ = last.get(k)
        row = {'k': k, 'n': n, 'due': due, 'rule': rule, 'want': want, 'ok': bool(L_ and L_['date'] >= want), 'last': L_}
        if L_ and L_.get('none') and L_['date'] >= want: row['none'] = True; row['note'] = 'выпуска в 1С нет (по данным ПЭО)'
        rows.append(row)
    return rows


# 03.11.2026, Т. В. (опрос Р3 «Добавить в робота»): проверка 10:35 знает и про рассылки 1С «Продажи» 10:00 (оба письма, каждый день — за вчера),
# ОМТС (просрочки Жилпромсервиса и ФТС 08:35 пн–пт, «Покупные товары» 08:30 пн/ср/пт) и «Реестр рекламаций» (не было с прошлого рабочего дня).
#   kind, name, usual time, rule: 'day1' — за вчерашний календарный день; 'same' — письмо сегодня; 'pwd' — не старше прошлого рабочего дня; days: 'all' | 'mwf'
REPORTS_X = [
    ('sday:types', '1С «Продажи в разрезе типов товаров»', '10:00', 'day1', 'all'),
    ('sday:cap', '1С «Продажи в разрезе мощностей производства»', '10:00', 'day1', 'all'),
    ('omts:zps', '1С «Жилпромсервис Заявки снабжения: просроченные даты поставки»', '08:35', 'same', 'all'),
    ('omts:fts', '1С «ФТС Заявки снабжения: просроченные даты поставки»', '08:35', 'same', 'all'),
    ('omts:pok', '1С «Покупные товары»', '08:30', 'same', 'mwf'),
    ('recl', '1С «Реестр рекламаций»', 'по понедельникам', 'same', 'mon'),   # 12.11.2026, Сотрудник3 В. В.: «ТЗ в работе» и «Реестр рекламаций» — раз в неделю, по понедельникам
]


def omts_last():
    """последняя дата письма 1С по видам ОМТС (zps, fts, pok) — из архива ящиков state/arch_index.jsonl, как его читает omts.py"""
    out = {}
    p = os.path.join(STATE, 'arch_index.jsonl')
    if not os.path.exists(p): return out
    try:
        import omts as OM
        kinds = [(k, rx) for k, _, rx in OM.KINDS]
    except Exception: return out
    with open(p, encoding='utf-8') as f:
        for ln in f:
            if 'user2@example.org' not in ln: continue
            try: r = json.loads(ln)
            except Exception: continue
            if r.get('fr') != 'user2@example.org': continue
            s, d = r.get('s') or '', (r.get('t') or '')[:10]
            for k, rx in kinds:
                if not rx.search(s): continue
                if k == 'pok' and not any('покупн' in (a.get('n') or '').lower() for a in r.get('a') or []): break
                if d > out.get(k, ''): out[k] = d
                break
    return out


def expected_x(day, last):
    """REPORTS_X → строки как у expected(); только для проверки 10:35 (status.expect не меняется)"""
    rows = []
    if not is_workday(day): return rows
    om = None
    for k, n, due, rule, days in REPORTS_X:
        if days == 'mwf' and day.weekday() not in (0, 2, 4): continue
        if days == 'mon' and day.weekday() != 0: continue
        want = ((day - datetime.timedelta(days=1)) if rule == 'day1' else prev_workday(day) if rule == 'pwd' else day).isoformat()
        L_ = last.get(k)
        if k.startswith('omts:'):
            if om is None:
                try: om = omts_last()
                except Exception as e: log('  ! проверка ОМТС:', e.__class__.__name__, e); om = {}
            d = om.get(k[5:]); L_ = {'date': d, 'got': d} if d else None
        elif k == 'recl':                                   # реестр мог прийти дочиткой архива (rep_1c_backfill) — дата из state/recl_1c.json
            try: a = ((jload('recl_1c.json', {}, peek=True) or {}).get('open') or {}).get('asof')
            except Exception: a = None
            if a and (not L_ or a > L_['date']): L_ = {'date': a, 'got': a}
        rows.append({'k': k, 'n': n, 'due': due, 'rule': rule, 'want': want, 'ok': bool(L_ and L_['date'] >= want), 'last': L_})
    return rows


# 21.11.2026 (аудит): T14B2 — JSON сжат zlib до шифрования (живые файлы в ~10 раз меньше), ключи потока и подписи разделены.
#   Шаг 2 выкладки: включается файлом zlive.on рядом с роботом, когда у всех страницы с поддержкой T14B2 (live.js от 21.11).
ZLIVE = not os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'zlive.off'))   # 21.11.2026, Т. В. «доустанавливай всё»: шаг 2 включён; выключить — файл zlive.off
#   Сжатая копия — ДОПОЛНИТЕЛЬНЫЙ файл st/z/<имя>: прежний st/<имя> (T14B1) пишется как раньше — его читают боты, PHP, сверка и старые страницы.
# 28.11.2026 (агент szhatie, вопрос 1 skorost: 8,3 → 1,1 МБ): ZNAMES = None — сжатая копия у ВСЕХ файлов ключом сайта (не владельца, не exp_*);
#   прежний список из 6 файлов — вернуть кортеж ('ls.bin', 'pf.bin', 'sales.bin', 'cam.bin', 'omts.bin', 'smvs.bin').
ZNAMES = None


def zname(name):
    return ZNAMES is None or name in ZNAMES


def zput(name, obj):
    """st/z/<имя> — сжатая копия (T14B2). Не вышло или zlive.off — старая копия удаляется: страницы возьмут прежний st/<имя>, а не вчерашнюю копию"""
    pz = os.path.join(SITE, 'st', 'z', name); tz = '%s.%d.tmp' % (pz, os.getpid())
    if ZLIVE:
        try:
            os.makedirs(os.path.dirname(pz), exist_ok=True)
            with open(tz, 'w') as f: f.write(seal2(obj, KEY))
            os.chmod(tz, 0o644); os.replace(tz, pz)
            return True
        except Exception as e: log('  ! сжатая копия %s:' % name, e.__class__.__name__, e)
    for x in (tz, pz):
        try: os.remove(x)
        except OSError: pass
    return False


def secsync():
    """05.12.2026: первый прогон после выкладки — переписать по новым правилам файлы, выложенные до закрытия (calls/vpbx — целиком ключом
    владельца, oz/ozd/recl/sales — без закрытых полей), не ждать, пока каждый обновится сам. Отметка — state/secsync.json. Старые сжатые
    копии calls/vpbx (st/z/) убирает zsync(): у файлов владельца копий нет."""
    if KEY_OWNER is None: return 0
    done = jload('secsync.json', {}); n = 0; ch = False
    for name in ('calls.bin', 'vpbx.bin') + tuple(SEC_SPLIT):
        if done.get(name): continue
        p = os.path.join(SITE, 'st', name)
        try:
            obj = unseal1(_rd(p), KEY) if os.path.exists(p) else None
            if obj is not None and not (name in SEC_SPLIT and isinstance(obj, dict) and '_sk' in obj):
                if not publish(name, obj): continue
                n += 1
            done[name] = iso(now()); ch = True
        except Exception as e: log('  ! закрытие полей %s:' % name, e.__class__.__name__, e)
    if ch: jsave('secsync.json', done)
    return n


def unseal1(text, key):
    """T14B1 → объект; не тот формат или чужой ключ (подпись не сошлась) — None"""
    if not text.startswith('T14B1.'): return None
    b = base64.b64decode(text[6:]); nonce, tag, ct = b[:16], b[16:48], b[48:]
    if not hmac.compare_digest(tag, hmac.new(key, nonce + ct, hashlib.sha256).digest()): return None
    ks = b''.join(hmac.new(key, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((len(ct) + 31) // 32))[:len(ct)]
    return json.loads(((int.from_bytes(ct, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(len(ct), 'big') if ct else b'').decode('utf-8'))


def zsync():
    """28.11.2026 (szhatie): сжатые копии для файлов st/*.bin, у которых копии нет или она старее самого файла: файл положил не publish()
    (poruch.bin — с Диска, bots_drive.py) или первый прогон после выкладки (копии сразу у всех, не ждать, пока каждый файл обновится).
    Файлы владельца и чужой ключ (kb.bin, ev.bin) — без копии. Файл поменялся, пока делалась копия, — копия удаляется (следующий прогон)."""
    d = os.path.join(SITE, 'st'); dz = os.path.join(d, 'z'); n = 0
    def ok(name): return ZLIVE and re.match(r'^[a-z0-9_]+\.bin$', name) and not is_owner_bin(name) and zname(name)
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not ok(name): continue
        p, pz = os.path.join(d, name), os.path.join(dz, name)
        try:
            m0 = os.path.getmtime(p)
            if os.path.exists(pz) and os.path.getmtime(pz) >= m0: continue
            obj = unseal1(_rd(p), KEY)
            if obj is None or not zput(name, obj): continue
            if os.path.getmtime(p) != m0: os.remove(pz)
            else: n += 1
        except Exception as e: log('  ! сжатая копия %s:' % name, e.__class__.__name__, e)
    for name in os.listdir(dz) if os.path.isdir(dz) else []:   # копия без своего файла, вне ZNAMES или при zlive.off — убрать: страницы читали бы старую
        if name.endswith('.bin') and not (ok(name) and os.path.exists(os.path.join(d, name))):
            try: os.remove(os.path.join(dz, name))
            except OSError: pass
    return n


def seal2(obj, key=None):
    key = key or KEY
    raw = zlib.compress(json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8'), 9)
    ke = hmac.new(key, b't14-enc', hashlib.sha256).digest(); km = hmac.new(key, b't14-mac', hashlib.sha256).digest()
    nonce = secrets.token_bytes(16)
    ks = b''.join(hmac.new(ke, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((len(raw) + 31) // 32))[:len(raw)]
    ct = (int.from_bytes(raw, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(len(raw), 'big') if raw else b''
    tag = hmac.new(km, nonce + ct, hashlib.sha256).digest()
    return 'T14B2.' + base64.b64encode(nonce + tag + ct).decode()


def seal(obj, key=None):
    key = key or KEY
    raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    nonce = secrets.token_bytes(16)
    ks = bytearray(); i = 0
    while len(ks) < len(raw):
        ks += hmac.new(key, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest(); i += 1
    ct = bytes(a ^ b for a, b in zip(raw, ks))
    tag = hmac.new(key, nonce + ct, hashlib.sha256).digest()
    return 'T14B1.' + base64.b64encode(nonce + tag + ct).decode()


def seal_bytes(raw):
    """28.10.2026: файл (прайс, реестр, буфер) — тот же поток HMAC-SHA256, что и seal(), но без JSON; XOR целыми числами — быстро на больших файлах"""
    nonce = secrets.token_bytes(16)
    ks = b''.join(hmac.new(KEY, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((len(raw) + 31) // 32))[:len(raw)]
    ct = (int.from_bytes(raw, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(len(raw), 'big') if raw else b''
    tag = hmac.new(KEY, nonce + ct, hashlib.sha256).digest()
    return 'T14B1.' + base64.b64encode(nonce + tag + ct).decode()


def publish_file(fid, raw):
    """st/f/<fid>.bin — зашифрованный файл для портала (T14Live.file); уже есть с тем же содержимым — не переписывать.
    30.10.2026 аудит P19: документ по тому же адресу (тот же fid) изменился — файл переписывается: sha256 содержимого — в state/pub_files.json
    (вне сайта; для старых файлов без записи — один раз переписывается)."""
    if not re.match(r'^[0-9a-f]{16,40}$', fid): return False
    d = os.path.join(SITE, 'st', 'f'); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, fid + '.bin')
    h = hashlib.sha256(raw).hexdigest()[:32]
    idx = jload('pub_files.json', {})
    if os.path.exists(p) and idx.get(fid) == h: return True
    tmp = '%s.%d.tmp' % (p, os.getpid())
    with open(tmp, 'w') as f: f.write(seal_bytes(raw))
    with open(tmp, 'rb+') as f: f.flush(); os.fsync(f.fileno())   # 03.12.2026 ревью п.8b: сброс на диск до os.replace
    os.chmod(tmp, 0o644); os.replace(tmp, p)
    idx[fid] = h; jsave('pub_files.json', idx)
    return True


def unpublish_files(fids):
    """05.12.2026 (04.12 кончилось место на хостинге): убрать st/f/<fid>.bin и их записи в state/pub_files.json — одним сохранением.
    Вызывает модуль-владелец только для СВОИХ файлов, которых больше нет в его списке (ftp_sync, cctv) → (удалено, байт)."""
    d = os.path.join(SITE, 'st', 'f'); n = sz = 0; idx = jload('pub_files.json', {}); ch = False
    for fid in fids or []:
        if not re.match(r'^[0-9a-f]{16,40}$', str(fid)): continue
        p = os.path.join(d, fid + '.bin')
        try: sz += os.path.getsize(p); os.remove(p); n += 1
        except FileNotFoundError: pass
        except OSError as e: log('  ! st/f: не удалён', fid, e.__class__.__name__); continue
        if idx.pop(fid, None) is not None: ch = True
    if ch: jsave('pub_files.json', idx)
    return n, sz


def publish(name, obj, _full=None):
    if name in SEC_SPLIT and _full is None:                 # 05.12.2026: закрытые поля — отдельным файлом владельца (SEC_SPLIT выше), сначала он, потом общий
        pub, ov = sec_split(obj, *SEC_SPLIT[name])
        if isinstance(pub, dict):
            sk = secrets.token_hex(6); pub['_sk'] = sk
            publish(name[:-4] + '_k.bin', {'v': 1, 't': obj.get('t') if isinstance(obj, dict) else None, 'of': name, '_sk': sk, 'n': len(ov), 'ov': ov})
        return publish(name, pub, _full=obj)               # нет ключа владельца — общий всё равно без закрытых полей (они не утекают)
    d = os.path.join(SITE, 'st'); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    owner = is_owner_bin(name)                              # 29.10: файлы только для владельца — ключ k_owner (см. выше); 05.12: + *_k.bin
    if owner and KEY_OWNER is None:                         # 30.10.2026 аудит P13: без k_owner.txt — не публиковать ключом сайта, сообщить владельцу
        log('  ! %s не опубликован: нет корректного code/k_owner.txt' % name)
        alert('k_owner', 'Фабрика: нет корректного ключа владельца (~/.fabrika_live/code/k_owner.txt) — файлы только для владельца (почта itm@, '
              'вопросы без ответа, переписка групп, ГЛОНАСС, очередь писем для бота mo.bin, выгрузки) НЕ публикуются, чтобы их не открыл '
              'любой пользователь портала. Нужно положить k_owner.txt пакетом кода (см. INSTALL_py.md).', critical=True)
        return False
    tmp = '%s.%d.tmp' % (p, os.getpid())                    # 29.10.2026: процессы работают параллельно — у каждого свой временный файл
    with open(tmp, 'w') as f: f.write(seal(obj, KEY_OWNER if owner else KEY))
    with open(tmp, 'rb+') as f: f.flush(); os.fsync(f.fileno())   # 03.12.2026 ревью п.8b: сброс на диск до os.replace   # 21.11.2026 (Рекс CG-56): прежний формат остаётся на месте — старые страницы и боты читают его
    os.chmod(tmp, 0o644); os.replace(tmp, p)
    if not owner and zname(name): zput(name, obj)           # сжатая копия T14B2 — st/z/<имя>, её берут новые страницы (live.js), при сбое — прежний файл
    try:                                                    # 04.11.2026, Т. В. «Файл сверки на Диске»: итоги того же объекта → state/sverka/<name>.json (sverka.py)
        import sverka as SV
        SV.note(STATE, name, obj if _full is None else _full)
    except Exception as e: log('  ! сверка (итоги %s):' % name, e.__class__.__name__, e)
    return True


# REDACTED_B64_1 4) the 10:35 check
def max_send(text):
    """to the owner in MAX, if the MAX bot is set up (token and /owner in ~/.fabrika_max/config.json)"""
    try:
        c = json.loads(_rd(os.path.join(os.path.dirname(L), '.fabrika_max', 'config.json'), encoding='utf-8'))
    except Exception: return 'бот MAX не подключён'
    tok, uid = c.get('token'), (c.get('owner') or {}).get('user_id')
    if not tok or not uid: return 'бот MAX не подключён'
    body = json.dumps({'text': text[:3990]}, ensure_ascii=False).encode('utf-8')
    err = ''
    import urllib.error
    for base in ('https://platform-api2.max.ru', 'https://platform-api.max.ru'):
        try:
            rq = urllib.request.Request(base + '/messages?user_id=%s' % uid, data=body, method='POST',
                                        headers={'Authorization': tok, 'Content-Type': 'application/json', 'Accept': 'application/json'})
            with urllib.request.urlopen(rq, timeout=20) as r: return 'ok' if 200 <= r.status < 300 else 'MAX %s' % r.status
        except urllib.error.HTTPError as e: return 'MAX %s' % e.code       # 30.10.2026 аудит P10: сервер ответил — второй адрес не пробуем
        except urllib.error.URLError as e: err = str(e)[:120]             # не соединились (запрос не ушёл целиком) — второй адрес можно
        except Exception as e:                                             # 30.10.2026 аудит P10: таймаут/обрыв ПОСЛЕ отправки — сообщение могло уйти: без повтора
            return 'MAX: неизвестно, ушло ли (%s)' % (str(e)[:100] or e.__class__.__name__)
    return 'MAX: ' + err


# 10.12.2026 (аудит, правило Т. В.): тревоги владельцу — только Telegram (запасной — личный MAX), на его ящики — никогда.
#   Ящики владельца вычёркиваются из «кому» и «копии» любого письма робота; если адресатов не осталось — письмо не ставится.
OWNER_BOXES = ('user4@example.org', 'user3@example.org')


def no_owner(xs): return [x for x in (xs or []) if str(x).strip().lower() not in OWNER_BOXES]


def mail_send(subject, text, to=None, cc=None, att=None, html=None, reply_to=None):
    """29.10.2026: прогон не отправляет сам — письмо уходит в очередь outbox/, отправляет отдельная задача mail_q.py
    (пользователь: письма не должны задерживать сайт, отчёты и обновления). Ответ 'ok (очередь)' — письмо принято к отправке."""
    rcpt = no_owner(to or CFG.get('alert_to') or ['user1@example.org'])   # 03.12.2026 ревью п.1b: запасной адрес — не itm@
    if not rcpt: return 'пропущено: ящики владельца — не адресаты писем робота (тревоги — Telegram/MAX)'
    try:
        import mail_q as MQ
        return MQ.enqueue(subject, text, rcpt, no_owner(cc), att, html, reply_to)
    except Exception as e:
        return 'почта: очередь недоступна: %s %s' % (e.__class__.__name__, str(e)[:100])


def _smtp_send(subject, text, to=None, cc=None, att=None, html=None, reply_to=None, headers=None, from_name=None, _hybrid=False):
    """to — список адресов (28.10: письмо «Остатки на …» только на itm@); по умолчанию — alert_to.
    28.10.2026: по очереди — itm@ через Mail.ru (пользователь: «да, научи бота писать отсюда»), затем Gmail, затем sendmail хостинга;
    первая удачная попытка —
    ответ «ok (…)», иначе — все ошибки через «; » (10:00 28.10 Gmail ответил «Connection unexpectedly closed»).
    29.10.2026: send="bot" (code/mail_cfg.json) — сюда не доходит (участок mail вызывает mail_q.bot_work); на всякий случай — без сети.
    30.10.2026 аудит P3: цепочка останавливается, как только send_message() вернулся (ошибки QUIT/закрытия после этого — не в счёт);
    обрыв или таймаут ВО ВРЕМЯ send_message — «неизвестно…» (сервер мог принять письмо): следующий сервер не пробуется, очередь
    (mail_q) не повторяет сразу. Явный отказ сервера (код SMTP) — письмо не принято, можно следующий путь.
    DESIGN 14: _hybrid=True — режим send="bot", письма с вложениями > 200 КБ остаются хостингу (SMTP)."""
    try:
        import mail_q as MQ
        if MQ.send_bot() and not _hybrid: return 'почта: отключено — send="bot", письма отправляет скрипт бота через Gmail'
        if MQ.send_off(): return 'почта: отключено — ' + (MQ.mode().get('err') or 'режим отправки не задан')   # 01.11.2026, замечание 05
        only1c = MQ.send_1c()
    except Exception: only1c = False
    from email.message import EmailMessage
    rcpt = ', '.join(to or CFG.get('alert_to') or ['user1@example.org'])   # 03.12.2026 ревью п.1b
    ccs = ', '.join(cc or [])
    pw = app_password()
    if only1c:                                              # 30.10.2026: send="1c" — ни itm@, ни Gmail cfg.json → mail (ящики владельца)
        pw = ''
        try:
            import itm_arch as IA
            pw1c = IA.pw_1c(L)
        except Exception: pw1c = ''
    errs = []
    def msg(frm):
        m = EmailMessage(); m['From'], m['To'], m['Subject'] = frm, rcpt, subject
        if ccs: m['Cc'] = ccs
        if reply_to: m['Reply-To'] = reply_to
        for hk, hv in (headers or {}).items():              # 29.10.2026: ответ в той же цепочке (In-Reply-To, References, Message-ID)
            if hk in ('In-Reply-To', 'References', 'Message-ID', 'X-Fabrika-Draft') and hv: m[hk] = str(hv)
        if not m['Date']: m['Date'] = email.utils.formatdate(localtime=True)
        m.set_content(text)
        if html: m.add_alternative(html, subtype='html')
        for a in att or []:                                    # 28.10.2026: вложения [(имя, bytes, mime)] — отчёты по поручению пользователя
            mt = (a[2] if len(a) > 2 else 'application/octet-stream').split('/', 1)
            m.add_attachment(a[1], maintype=mt[0], subtype=mt[1], filename=a[0])
        return m

    def via(label, make, user, pwd, frm):
        """30.10.2026 аудит P3: одна попытка → 'ok (…)' / 'неизвестно: …' (стоп цепочки) / None (не принято — следующий путь)"""
        s = None; stage = 'вход'
        try:
            s = make(); s.login(user, pwd)
            m = msg(frm); stage = 'отправка'
            s.send_message(m)
            stage = 'отправлено'
        except smtplib.SMTPResponseException as e:              # сервер ответил кодом отказа — письмо не принято
            errs.append('%s: %s' % (label, str(e)[:100]))
        except Exception as e:
            if stage == 'отправка': return 'неизвестно: %s: обрыв во время отправки (%s) — сервер мог принять письмо' % (label, (str(e)[:100] or e.__class__.__name__))
            errs.append('%s: %s' % (label, str(e)[:100] or e.__class__.__name__))
        finally:
            if s is not None:
                try: s.quit()                                    # ошибка закрытия после удачной отправки — не ошибка письма
                except Exception:
                    try: s.close()
                    except Exception:
                        # намеренно: ошибка закрытия SMTP-соединения не меняет уже установленный результат отправки.
                        pass
        return 'ok (%s)' % label if stage == 'отправлено' else None

    def _ssl465():
        return smtplib.SMTP_SSL('smtp.mail.ru', 465, timeout=15, context=ssl.create_default_context())

    def _tls587():
        s = smtplib.SMTP('smtp.mail.ru', 587, timeout=15)
        try: s.starttls(context=ssl.create_default_context())
        except Exception:
            try: s.close()
            except Exception:
                # намеренно: ошибка закрытия SMTP-соединения не подменяет исходную ошибку starttls.
                pass
            raise
        return s
    if only1c:
        if from_name: return 'почта: ответ от имени владельца с itm@ отключён (send="1c" — хостинг не пишет из ящиков владельца)'
        m1c = (CFG.get('mail_1c') or 'user1@example.org')
        if pw1c:
            r = via('1c@', lambda: smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=15, context=ssl.create_default_context()), m1c, pw1c, 'Фабрика <%s>' % m1c)
            if r: return r
        else: errs.append('нет пароля 1c@')
    # 03.12.2026 ревью п.1c: путь itm@ через smtp.mail.ru удалён — робот не отправляет из ящика владельца никогда
    if from_name:                                            # 29.10.2026: ответ от имени владельца — только с его ящика itm@ (не с Gmail и не с noreply хостинга); не вышло — повтор позже
        return 'почта: ' + ('; '.join(errs) if errs else 'ответ от имени владельца не отправлен: путь itm@ отключён')   # 03.12.2026 ревью п.1c
    if pw and CFG.get('mail') and OWNER_GMAIL_SEND:          # 04.11.2026: с Gmail владельца робот не отправляет
        r = via('gmail', lambda: smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=15, context=ssl.create_default_context()), CFG['mail'], pw, 'Фабрика <%s>' % CFG['mail'])
        if r: return r
    if not only1c:                                           # 04.11.2026: вместо Gmail владельца запасной путь — служебный ящик 1c@ (письма портала, не от имени владельца)
        try:
            import itm_arch as IA
            pw1c_ = IA.pw_1c(L)
        except Exception: pw1c_ = ''
        if pw1c_:
            m1c_ = (CFG.get('mail_1c') or 'user1@example.org')
            r = via('1c@', lambda: smtplib.SMTP_SSL('smtp.gmail.com', 465, timeout=15, context=ssl.create_default_context()), m1c_, pw1c_, 'Фабрика <%s>' % m1c_)
            if r: return r
    sm = next((x for x in ('/usr/sbin/sendmail', '/usr/lib/sendmail') if os.path.exists(x)), None)
    if sm:
        try:
            import subprocess
            r = subprocess.run([sm, '-t', '-oi'], input=msg('Фабрика <user51@example.org>').as_bytes(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=40)
            if r.returncode == 0: return 'ok (sendmail)'
            errs.append('sendmail: %s %s' % (r.returncode, r.stderr[:100].decode('utf-8', 'replace')))
        except Exception as e: errs.append('sendmail: ' + str(e)[:100])
    return 'почта: ' + ('; '.join(errs) if errs else 'нет ни пароля, ни sendmail')


def check(t, last, alerts, status):
    day = t.date()
    if not is_workday(day) or t.strftime('%H:%M') < CHECK_AT: return None   # 30.10.2026 аудит P21
    if not status.get('mail_t'): return None                # the mail has never been read yet (no app password) — nothing to check
    did = day.isoformat()
    if did in alerts: return alerts[did]
    rows = expected(day, last)
    try: rows += expected_x(day, last)                      # 03.11.2026, Р3: «Продажи», ОМТС, «Реестр рекламаций»
    except Exception as e: log('  ! проверка 10:35 (доп. отчёты):', e.__class__.__name__, e)
    miss = [r for r in rows if not r['ok']]
    nodata = [r for r in rows if r['ok'] and r.get('none') and r['last'] and r['last']['date'] == r['want']]   # 03.11.2026: ПЭО — «выпуска в 1С нет»
    try:                                                    # 28.11.2026 (K23): о том, что сверяет самопроверка роботов, она пишет одной строкой в окно 10:30 — здесь без второго сообщения
        import rob_check as RCK
        cov = RCK.covered() if RCK.owns_report_alerts() else set()
    except Exception: cov = set()
    told = [r['k'] for r in miss if r['k'] in cov]
    miss = [r for r in miss if r['k'] not in cov]
    if not miss and not nodata: alerts[did] = {'t': iso(t), 'miss': [], 'rob_check': told}; return alerts[did]
    p = prev_workday(day)
    dm = lambda s: '.'.join(list(reversed(s.split('-')))[:2])
    rule = {k: ru for k, _, _, ru in REPORTS}
    rule.update({k: ru for k, _, _, ru, _ in REPORTS_X})
    za = lambda k: rule.get(k) == 'prev' or k.startswith('sday:')       # «за 02.11» — данные за день; «от 03.11» — дата письма/отчёта
    lines = ['%s — обычно %s%s; последний: %s' % (r['n'], '' if r['due'][:1].isalpha() else 'в ', r['due'], (('за ' if za(r['k']) else 'от ') + dm(r['last']['date']) if r['last'] else 'не было'))
             for r in miss]
    hm = lambda s: (s or '')[11:16]
    notes = ['%s за %s — по данным ПЭО выпуска в 1С нет%s' % (r['n'], dm(r['last']['date']), (' (письмо %s)' % hm(r['last'].get('got')) if hm(r['last'].get('got')) else ''))
             for r in nodata]
    head = ('Фабрика: к %s не пришли отчёты за %s (%s):\n' % (CHECK_AT, p.strftime('%d.%m'), 'прошлый рабочий день') if miss else
            'Фабрика: к %s по отчётам за %s (%s):\n' % (CHECK_AT, p.strftime('%d.%m'), 'прошлый рабочий день'))
    text = (head + '\n'.join('• ' + x for x in lines + notes) +
            ('\n\nПочта: ' + status['mail'] if status.get('mail') != 'ok' else '') +
            '\nСайт и боты показывают последние пришедшие данные. Проверка — хостинг techfabrikant.ru, автоматически.')
    a = {'t': iso(t), 'id': did, 'miss': [r['k'] for r in miss], 'text': text}
    if nodata: a['none'] = [r['k'] for r in nodata]
    subj = ('Фабрика: не пришли отчёты за ' if miss else 'Фабрика: нет выпуска в 1С за ') + p.strftime('%d.%m.%Y')
    a['mail'] = mail_send(subj, text)
    a['max'] = max_send(text)
    alerts[did] = a
    log('проверка', CHECK_AT, ':', len(miss), 'не пришло;', len(nodata), 'без выпуска в 1С; письмо', a['mail'], '; MAX', a['max'])
    return a


def watch(t, alerts, status):
    """27.10.2026, сторож: Google-скрипт бота раз в 10 минут отмечается в state/gas_hb.json (st/hb.php). Нет отметки дольше 30 минут
    (06:30–22:50 МСК) — оповещение владельцу (Telegram через бота, запасной — MAX; на itm@ — никогда, 10.12.2026); отметки снова пошли — ещё одно сообщение. До первой отметки — молчит."""
    hb = jload('gas_hb.json', None)
    if not hb or not hb.get('t'): return None
    age = int(time.time() - float(hb['t'])) // 60
    seen = datetime.datetime.fromtimestamp(float(hb['t']), MSK).strftime('%H:%M')
    status['gas'] = {'seen': seen, 'age': age}
    w = alerts.get('gas') or {}
    if age > 30 and not w.get('down') and '06:30' <= t.strftime('%H:%M') <= '22:50':
        text = ('Фабрика: Google-скрипт бота не отмечался %d мин (последний раз в %s МСК). Бот Telegram, погода и оповещения могут не работать.\n'
                'Проверить: script.google.com → проект «Фабрика — уведомления» → «Триггеры» (идёт ли poll, не в корзине ли проект).\n'
                'Проверка — хостинг techfabrikant.ru, автоматически.') % (age, seen)
        w = {'down': iso(t), 'mail': mail_send('Фабрика: бот не отвечает (сторож)', text), 'max': max_send(text)}
        alerts['gas'] = w; log('сторож: скрипт бота молчит', age, 'мин; письмо', w['mail'], '; MAX', w['max'])
    elif w.get('down') and age <= 15:
        text = 'Фабрика: Google-скрипт бота снова работает (отметка в %s МСК); перерыв — с %s.' % (seen, w['down'][11:])
        alerts['gas'] = {'up': iso(t), 'was': w['down'], 'mail': mail_send('Фабрика: бот снова работает (сторож)', text), 'max': max_send(text)}
        log('сторож: скрипт бота снова отмечается')
    try: watch_d(t, hb, alerts, status)                     # 30.10.2026 DESIGN 6: расширенный сигнал «жив»
    except Exception as e: log('  ! сторож (сигнал d):', e.__class__.__name__, e)
    return alerts.get('gas')


# 30.10.2026 DESIGN 6 (G1, G10, P12): скрипт бота шлёт в st/hb.php ещё d = {"v","lu","q","fe","crit":[…]} (подпись s2). hb.php кладёт в
# state/gas_hb.json рядом с t и gas_t поля v, lu, q, fe, crit, d_t (когда пришли), q_t (с какого времени очередь непрерывно > 0), а при неверных
# d/s2 — d_err. Сторож: crit не пуст — сразу оповещение (критичное); q > 0 дольше 20 минут — тоже; d_err — предупреждение.
CRIT_TEXT = {'tg_hook': 'бот Telegram не принимает сообщения: пропал секрет вебхука (tg_hook)',
             'vapid_lost': 'пропали ключи уведомлений (VAPID) — уведомления на телефоны не работают, прежние подписки не восстановить',
             'tg_users_lost': 'пропал список людей бота (tg_users), резервной копии нет — работает только владелец',
             'props_restored': 'свойства скрипта были стёрты и восстановлены из резервной копии — проверьте бота'}
GAS_Q_MIN = 20


def _num(v): return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def watch_d(t, hb, alerts, status):
    d = hb.get('d')                                         # на случай, если d придёт вложенным объектом (или строкой JSON)
    if isinstance(d, str):
        try: d = json.loads(d)
        except ValueError: d = None
    if not isinstance(d, dict): d = hb                       # так пишет hb.php: поля на верхнем уровне gas_hb.json
    now_ = time.time()
    out = {}
    if hb.get('d_err'):                                     # расширенные данные пришли с неверной подписью или форматом
        out['d_err'] = alert('gas_d_err', 'Фабрика: сигнал «жив» от Google-скрипта бота пришёл с неверными расширенными данными (%s) — отметка принята, '
                             'но очередь и критичные сбои скрипта сторож не видит. Проверить ключ k_cmd в скрипте и code/k_cmd.txt на хостинге.' % str(hb['d_err'])[:20])
    dt = _num(d.get('d_t')) or _num(hb.get('d_t')) or (float(hb.get('t') or 0) if 'q' in d or 'crit' in d else 0)
    if not dt or now_ - dt > 30 * 60: return out             # расширенных данных нет или они старые — об отметке говорит основной сторож
    crit = sorted(set(str(x)[:40] for x in d.get('crit') or [] if x)) if isinstance(d.get('crit'), list) else []
    q = _num(d.get('q')) or 0
    fe = _num(d.get('fe'))
    if isinstance(status.get('gas'), dict): status['gas']['d'] = {'v': str(d.get('v') or '')[:20], 'q': q, 'fe': fe, 'crit': crit, 'q_t': _num(d.get('q_t'))}
    if crit:
        text = ('Фабрика: Google-скрипт бота сообщает о серьёзном сбое:\n' + '\n'.join('• ' + CRIT_TEXT.get(c, c) for c in crit) +
                '\n(версия скрипта %s; ошибок шагов за час: %s)\nПроверка — хостинг techfabrikant.ru, автоматически.' % (str(d.get('v') or '?')[:20], fe if fe is not None else '?'))
        out['crit'] = alert('gas_crit:' + ','.join(crit), text, critical=True)
    w = alerts.get('gas_q') if isinstance(alerts.get('gas_q'), dict) else {}
    if q > 0:
        since = _num(d.get('q_t')) or float(w.get('since') or now_)    # q_t — от hb.php; нет — считаем сами (по прогонам сторожа)
        alerts['gas_q'] = {'since': since, 'q': q, 't': iso(t)}
        mins = int(now_ - since) // 60
        if mins >= GAS_Q_MIN:
            out['q'] = alert('gas_queue', 'Фабрика: у Google-скрипта бота очередь сообщений Telegram не разбирается уже %d мин (в очереди %s). '
                             'Бот может не отвечать людям. Проверить: script.google.com → проект «Фабрика» → «Выполнения» (ошибки poll).\n'
                             'Проверка — хостинг techfabrikant.ru, автоматически.' % (mins, q), critical=True)
    else: alerts.pop('gas_q', None)
    return out


# REDACTED_B64_1 run
# 29.10.2026, пользователь: «Работа хостинга не должна никак зависеть от почтовых рассылок… Хостинг — это портал в первую очередь…
# нужны 2-3-10 процессов параллельных». cron раз в 10 минут запускает live.py → main() только РАЗДАЁТ работу: каждый участок —
# отдельный процесс (python3 live.py --lane <имя>) со своим замком и пределом времени; завис один — остальные работают,
# следующий запуск того же участка просто пропускается, пока не кончится предыдущий. Участки:
#   portal  — обновления портала (пакеты с Диска и по почте) — Имя1, в нём больше ничего нет;
#   reports — отчёты из почты Gmail / itm@ / 1c@ → данные портала (st/ls.bin, lb.bin), сторож бота, проверка 10:35;
#   bots    — группы MAX: контроль сроков, вопросы без ответа, опросы, напоминания, команды письмом на 1c@;
#   history — тяжёлое по MAX: вся история и обещания, продажи из отчётов, выгрузки переписки;
#   ozon    — Ozon: остатки, отправления, вчера и сегодня (заказы, продажи) — лёгкое, каждые 10–30 минут;
#   ozon_hist — Ozon: вся история с 01.07, SKU по месяцам, финансы — тяжёлое, раз в сутки;
#   docs    — документы: копии fabrikant.su, раскладка itm@, почта с начала года, ОМТС, документы из почты;
#   mail    — письма по поручению и «Остатки на …» — только постановка в очередь; отправляет mail_q.py (тоже отдельный процесс);
#             29.10.2026, send="bot" (code/mail_cfg.json) — без SMTP: очередь → st/mo.bin, письма отправляет скрипт бота через Gmail.
# Состояние участков — state/lane_<имя>.json и st/hs.bin; в st/ls.bin → status.lanes. Python 3.6.
import signal, subprocess


class LaneTimeout(BaseException):
    """предел времени участка: BaseException — не глотается обычными except Exception внутри блоков"""


def lane_portal():
    status = {}
    try:                                                   # пакеты обновлений по почте itm@ (mail_pkg.py) — сначала забрать, потом поставить
        import mail_pkg as MKP
        status['mail_pkg'] = MKP.run(L, CFG, log, jload, jsave)
    except Exception as e:
        status['mail_pkg'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! пакеты по почте:', e.__class__.__name__, e)
    try:                                                    # updates of the site from the Google Drive folder (deploy.py; off until cfg.json has drive_folder)
        import deploy as DP
        ds = DP.check(CFG, L, SITE, jload, jsave, log, alert=alert)          # 30.10.2026 аудит P5/P6/P12: ошибки пакетов — владельцу
        if ds: status['deploy'] = {k: ds.get(k) for k in ('t', 'last', 'err')}
        status['ver_ping'] = ver_ping()                       # 15.11.2026: версия сайта сменилась — пуш о ней сразу (скрипт бота, op claude vernow)
    except Exception as e:
        status['deploy'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}         # 30.10.2026 аудит P12: виден в hs.bin и считается сбоем блока
        log('  ! выкладка:', e.__class__.__name__, e)
    try:                                                    # 13.11.2026, Т. В.: «тепловые карты, где человек запутался» — сводка событий интерфейса (ux_sum.py → st/ux.bin)
        import ux_sum as UXS
        status['ux'] = UXS.run(L, log, jload, jsave, publish)
    except Exception as e:
        status['ux'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! сводка интерфейса:', e.__class__.__name__, e)
    return status


def ver_ping():
    """15.11.2026, Т. В.: «если версия прилетела, почему портал пуш сразу не присылает?» (опрос: «Сразу после установки»). Раньше скрипт бота
    сам смотрел sw.js раз в 10 минут и ждал ещё 11 (остаток от кэша GitHub Pages) — пуш приходил через 20–30 минут после «Обновить».
    Теперь: VERSION в sw.js сменилась → подписанный op claude {do: vernow} (ключ code/k_cmd.txt, адрес — code/mail_cmd.json gas).
    Тихие часы и «не чаще раза в день» решает скрипт. Сбой — повтор на следующем прогоне (версия не отмечается)."""
    import urllib.request
    try:
        with open(os.path.join(SITE, 'sw.js'), encoding='utf-8') as f: m = re.search(r"const VERSION = '([^']+)'", f.read())
        if not m: return 'нет версии'
        st = jload('ver_ping.json', {})
        if st.get('v') == m.group(1): return 'та же'
        if not st.get('v'): jsave('ver_ping.json', {'v': m.group(1), 't': int(time.time())}); return 'начало'
        with open(os.path.join(CODE, 'k_cmd.txt'), encoding='utf-8') as f: k = f.read().strip()
        with open(os.path.join(CODE, 'mail_cmd.json'), encoding='utf-8') as f: url = json.load(f).get('gas')
        if not k or not url: return 'нет ключа или адреса'
        body = json.dumps({'items': [{'do': 'vernow'}]}, separators=(',', ':')); t = int(time.time())
        sig = hmac.new(k.encode('utf-8'), ('claude:%d:%s' % (t, body)).encode('utf-8'), hashlib.sha256).hexdigest()
        rq = urllib.request.Request(url, data=json.dumps({'op': 'claude', 't': t, 'body': body, 'sig': sig}).encode('utf-8'),
                                    headers={'Content-Type': 'text/plain;charset=utf-8'})
        with urllib.request.urlopen(rq, timeout=60) as r: ans = r.read().decode('utf-8', 'replace')[:200]
        # 16.11.2026 (R5-08 Рекса): ответ бота — «команда принята», а не «пуш отправлен» (тихие часы и «раз в день» решает бот) — так и пишем
        if '"vernow"' in ans: jsave('ver_ping.json', {'v': m.group(1), 't': int(time.time()), 'state': 'принято ботом; отправку решает бот'}); return 'принято: ' + ans[:60]
        if 'vernow:' in ans: return 'бот занят — повтор на следующем прогоне: ' + ans[:60]
        return 'ответ: ' + ans[:80]
    except Exception as e:
        log('  ! пуш о версии:', e.__class__.__name__, str(e)[:120]); return 'ошибка: %s' % (str(e)[:80] or e.__class__.__name__)


def _auth_gate(raw, where, warn):
    """30.10.2026 аудит P14: подлинность отправителя отчёта (SPF/DKIM/DMARC из Authentication-Results приёмного сервера).
    05.12.2026 решение Т. В.: cfg.json → auth_strict по умолчанию ВКЛЮЧЕНА — неподтверждённый отчёт на портал не идёт.
    10.12.2026 ревью P4-41: cfg.json → auth_allow — адреса, чьи отчёты владелец разрешил принимать и без подтверждения;
    отклонённое письмо не теряется: копия в state/auth_hold/ (до 30 дней), после добавления адреса в auth_allow принимается
    следующим прогоном (_auth_replay). → True, если отчёт брать."""
    import itm as IT
    msg = email.message_from_bytes(raw, policy=email.policy.default)
    _, frm = IT.addr(msg['From'])
    ok_a, why = IT.authentic(msg, frm)
    if ok_a: return True
    if (frm or '').lower() in [str(x).strip().lower() for x in CFG.get('auth_allow') or []]:
        log('  отчёт без подтверждения подлинности', where, frm, '— принят: адрес в auth_allow (разрешение владельца)'); return True
    strict = bool(CFG.get('auth_strict', True))           # 05.12.2026 решение Т. В.: неподтверждённый отчёт на портал не идёт (было: принимался)
    warn.append({'from': frm, 's': IT.clean(msg['Subject'])[:100], 'why': why[:100], 'where': where, 'taken': not strict,
                 'mid': str(msg['Message-ID'] or '')[:120]})
    log('  ! отчёт без подтверждения подлинности', where, frm, why[:80], '— не принят, отложен (auth_strict)' if strict else '— принят')
    if strict:
        try:
            d = os.path.join(STATE, 'auth_hold'); os.makedirs(d, exist_ok=True)
            p = os.path.join(d, hashlib.sha256(raw).hexdigest()[:20] + '.eml')
            if not os.path.exists(p) and len(os.listdir(d)) < 300:
                with open(p + '.tmp', 'wb') as f: f.write(raw)
                os.chmod(p + '.tmp', 0o600); os.replace(p + '.tmp', p)
        except OSError as e: log('  ! auth_hold:', e.__class__.__name__)
    return not strict


def _auth_replay(recv):
    """10.12.2026 ревью P4-41: отложенные неподтверждённые отчёты (state/auth_hold/) — отправитель теперь в auth_allow → принять; старше 30 дней — убрать"""
    import itm as IT
    d = os.path.join(STATE, 'auth_hold'); n = 0
    allow = [str(x).strip().lower() for x in CFG.get('auth_allow') or []]
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        p = os.path.join(d, f)
        try:
            if time.time() - os.path.getmtime(p) > 30 * 86400: os.remove(p); continue
            if not allow: continue
            with open(p, 'rb') as fh: raw = fh.read()
            _, frm = IT.addr(email.message_from_bytes(raw, policy=email.policy.default)['From'])
            if (frm or '').lower() in allow:
                n += len(ingest_message(raw, recv) or []); os.remove(p)
        except Exception as e: log('  ! auth_hold', f, e.__class__.__name__)
    return n


def _report_alerts(auth_warn, quar):
    """30.10.2026 аудит P14/P16: оповещения участка reports — одно сообщение на прогон для каждого вида"""
    if auth_warn:
        key = 'auth:' + hashlib.sha256('|'.join(sorted(w.get('mid') or w.get('s') for w in auth_warn)).encode('utf-8')).hexdigest()[:16]
        lines = ['• %s — «%s» (%s; %s) — %s' % (w['from'], w['s'], w['where'], w['why'], 'ПРИНЯТ' if w['taken'] else 'не принят') for w in auth_warn[:15]]
        alert(key, 'Фабрика: отчёт(ы) с неподтверждённым отправителем (нет SPF/DKIM/DMARC pass) — %d:\n' % len(auth_warn) + '\n'.join(lines) +
              '\nНе принятые отчёты отложены (30 дней). Если отправитель свой — добавьте его адрес в cfg.json → auth_allow: отложенные письма '
              'примутся следующим прогоном, новые — сразу. Если таких писем вы не ждали — возможна подделка, ничего не делайте.')
    if quar:
        key = 'quar:' + hashlib.sha256('|'.join(sorted(quar)).encode('utf-8')).hexdigest()[:16]
        alert(key, 'Фабрика: письма с отчётами не разобрались после %d попыток — отложены (карантин), данные из них не попали на портал:\n' % QUAR_TRIES +
              '\n'.join('• ' + q for q in quar[:15]) + '\nЖурнал — ~/.fabrika_live/log/live.log.')
    warn = INGEST_WARN[:]; del INGEST_WARN[:]
    if warn:
        key = 'ingest:' + hashlib.sha256('|'.join(sorted(w['mid'] + w['file'] for w in warn)).encode('utf-8')).hexdigest()[:16]
        alert(key, 'Фабрика: вложения отчётов не разобрались (формат?) — %d:\n' % len(warn) +
              '\n'.join('• %s — %s: %s' % (w['subj'] or w['from'], w['file'], w['err']) for w in warn[:15]))


def _recv_fresh(minutes=20):
    try: return time.time() - os.path.getmtime(os.path.join(STATE, 'recv.json')) <= minutes * 60
    except OSError: return False


BF_V = 2


def period_lock_run():
    """02.11.2026, пользователь: «до 5 числа их фиксируем и оставляем как есть» — на каждом запуске: месяц, срок которого прошёл, замораживается
    в state/locked/ (period_lock.py), даже если писем за день не было. Остатки, выпуск и гальваника замораживаются там, где считаются."""
    import period_lock as PL, sales_day as SDY
    sdj = jload('sales_day.json', {}, peek=True)
    if sdj:
        before = json.dumps(sdj, sort_keys=True, ensure_ascii=False)
        if SDY.lock(sdj, 'плановое закрытие') and json.dumps(sdj, sort_keys=True, ensure_ascii=False) != before: jsave('sales_day.json', sdj)
    return dict(PL.summary(), state='ok')


def sales_day_backfill():
    """30.10.2026: письма 1С «Продажи в разрезе…», пришедшие в 1c@ до установки разборщика (sales_day.py), уже лежат в архиве ящика
    (state/arch_index.jsonl + arch/files/<sha24>.xlsx) — дочитать их в state/sales_day.json. Дальше — только новые строки архива
    (позиция в state/sales_day_bf.json), поэтому прогон дешёвый. Более позднее письмо за тот же день заменяет прежнее (SDY.merge)."""
    import sales_day as SDY
    try:   # 03.11.2026: отчёт 1С «за месяц» пришёл не в 1c@ (Т. В., 02.11) — месяц из сборки: code/sales_month_seed.json, один раз на запись
        sp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sales_month_seed.json')
        if os.path.exists(sp):
            with open(sp, encoding='utf-8') as _cg1_file_8:
                seed = json.load(_cg1_file_8)
            sd0 = jload('sales_day.json', {}) or {}
            ch = 0
            sdn = sd0.setdefault('seeded', {})
            for rec in seed.get('recs') or []:
                key = rec['month'] + ':' + rec['kind']
                if sdn.get(key) == rec['got']: continue
                mm = (sd0.get('months') or {}).get(rec['month']) or {}
                if (mm.get('got') or '') <= rec['got'] or mm.get('src') == rec.get('src'): SDY.merge_month(sd0, rec, rec['got'], rec.get('src') or 'sales_month_seed')
                sdn[key] = rec['got']; ch += 1
            if ch:
                SDY.lock(sd0, 'sales_month_seed'); sd0['days'] = dict(sorted(sd0.get('days', {}).items())[-60:])
                jsave('sales_day.json', sd0); log('продажи за день: месяц из сборки', ch)
    except Exception as e: log('  ! продажи за день (месяц из сборки):', e.__class__.__name__, e)
    idx = os.path.join(L, 'state', 'arch_index.jsonl')
    if not os.path.exists(idx): return {'state': 'нет архива'}
    mk = jload('sales_day_bf.json', {}) or {}
    import itm_arch as _IA                                               # 10.12.2026: позиция — с учётом обрезки строк камер в реестре
    _f, pos, _gen = _IA.idx_open(L, mk.get('pos'), mk.get('gen')); size = os.fstat(_f.fileno()).st_size
    if pos > size or mk.get('v') != BF_V: pos = 0                       # 30.10.2026 ~18:50: v2 — отчёт «за месяц» (parse_month): архив перечитать один раз —
                                                                          # письмо Сотрудник3 30.10 17:30 пришло до установки разборщика месяца, позиция ушла дальше
    if pos == size: _f.close(); return {'state': 'ok', 'n': 0}
    sdj, n = None, 0
    with _f as f:
        f.seek(pos)
        while True:
            line = f.readline()
            if not line: break
            if not line.endswith(b'\n'): break                          # строка ещё дописывается — дочитать в следующий раз
            pos = f.tell()
            try: row = json.loads(line.decode('utf-8'))
            except Exception: continue
            if not (SALES_DAY_SUBJ.search(row.get('s') or '') or any(SALES_DAY_SUBJ.search(a.get('n') or '') for a in row.get('a') or [])): continue   # 03.11: или имя файла
            if SALES_TODAY_SUBJ.search(row.get('s') or ''): continue          # 28.11.2026: «Продажи на сегодняшний день» — неполный день, в итоги дня не идёт
            for a in row.get('a') or []:
                nm = a.get('n') or ''
                if not (a.get('p') and nm.lower().endswith('.xlsx') and a.get('sha')): continue
                fp = os.path.join(L, 'arch', 'files', a['sha'] + '.xlsx')
                if not os.path.exists(fp): continue
                bad = SAFE.check_file(fp)                  # 04.11.2026 аудит 29.10 (Ж4): файлы архива писем — та же проверка, что у вложений
                if bad: log('  ! архив 1c@: файл не разобран (проверка безопасности):', nm[:60], bad); continue
                try:
                    with open(fp, 'rb') as g: rec = SDY.parse(g.read())
                except Exception as e:
                    log('  ! продажи за день (архив):', nm[:60], e.__class__.__name__, e); continue
                if sdj is None: sdj = jload('sales_day.json', {}) or {}
                if rec:
                    if SDY.merge(sdj, rec, row.get('t') or None, nm[:80]): n += 1
                    continue
                try:
                    with open(fp, 'rb') as g: mr = SDY.parse_month(g.read())
                except Exception: mr = None
                if mr: n += SDY.merge_month(sdj, mr, row.get('t') or None, nm[:80])
    if sdj is not None and n:
        SDY.lock(sdj, 'архив 1c@')
        sdj['days'] = dict(sorted(sdj.get('days', {}).items())[-60:]); sdj['months'] = dict(sorted((sdj.get('months') or {}).items())[-6:])
        jsave('sales_day.json', sdj)
        log('продажи за день: из архива 1c@ дочитано', n)
    jsave('sales_day_bf.json', {'pos': pos, 'gen': _gen, 't': iso(now()), 'v': BF_V})
    return {'state': 'ok', 'n': n}


REP_BF_V = 1
REP_BF_FROM = ('user2@example.org', 'user43@example.org', 'user37@example.org')


def rep_1c_backfill(budget=40):
    """03.11.2026 ~20:40, Т. В.: «Отчёты из ящика 1c@ не забраны, на портале не отображены». Рассылки 1С «Реестр рекламаций» и «ТЗ в работе»
    пришли в 1c@ 02.11 (14:44 и 06:00) раньше, чем их стал пропускать фильтр отчётов (itm.report_like, 03.11): ящик эти письма уже прошёл,
    разбора не было — st/recl.bin и st/tz1c.bin на сайте так и не появились. Дочитать такие письма из архива ящика (state/arch_index.jsonl +
    arch/files/<sha24>.xlsx): один проход по всему архиву, дальше — только новые строки (позиция в state/rep_1c_bf.json).
    Письма, которые уже разобраны при чтении ящика (в строке архива есть 'r'), пропускаются; rep_1c.ingest не затирает более новый файл старым."""
    import rep_1c as R1C
    idx = os.path.join(L, 'state', 'arch_index.jsonl')
    if not os.path.exists(idx): return {'state': 'нет архива'}
    mk = jload('rep_1c_bf.json', {}) or {}
    import itm_arch as _IA                                               # 10.12.2026: позиция — с учётом обрезки строк камер в реестре
    _f, pos, _gen = _IA.idx_open(L, mk.get('pos'), mk.get('gen')); size = os.fstat(_f.fileno()).st_size
    if pos > size or mk.get('v') != REP_BF_V: pos = 0
    if pos == size: _f.close(); return {'state': 'ok', 'n': 0}
    n, t0, more = 0, time.time(), False
    with _f as f:
        f.seek(pos)
        while True:
            if time.time() - t0 > budget: more = True; break
            line = f.readline()
            if not line or not line.endswith(b'\n'): break                # строка ещё дописывается — дочитать в следующий раз
            pos = f.tell()
            txt = line.decode('utf-8', 'replace')
            if not (R1C.RECL_SUBJ.search(txt) or R1C.TZ_SUBJ.search(txt)): continue   # дёшево: без разбора JSON
            try: row = json.loads(txt)
            except Exception: continue
            s = row.get('s') or ''
            if row.get('r') or (row.get('fr') or '').lower() not in REP_BF_FROM or not (R1C.RECL_SUBJ.search(s) or R1C.TZ_SUBJ.search(s)): continue
            for a in row.get('a') or []:
                nm = a.get('n') or ''
                if not (a.get('p') and a.get('sha') and nm.lower().endswith('.xlsx')) or SALES_DAY_SUBJ.search(nm): continue
                fp = os.path.join(L, 'arch', 'files', a['sha'] + '.xlsx')
                if not os.path.exists(fp): continue
                bad = SAFE.check_file(fp)                  # 04.11.2026 аудит 29.10 (Ж4): файлы архива писем — та же проверка, что у вложений
                if bad: log('  ! архив 1c@: файл не разобран (проверка безопасности):', nm[:60], bad); continue
                try:
                    with open(fp, 'rb') as g: rk = R1C.ingest(s, nm, g.read(), (row.get('t') or iso(now()))[:10], jload, jsave, log)
                except Exception as e:
                    log('  ! 1С реестр (архив):', nm[:60], e.__class__.__name__, e); continue
                if rk: n += 1
    jsave('rep_1c_bf.json', {'pos': pos, 'gen': _gen, 't': iso(now()), 'v': REP_BF_V})
    if n: log('1С реестр: из архива 1c@ дочитано', n)
    return {'state': 'идёт' if more else 'ok', 'n': n}


def lane_reports():
    t = now()
    seen = jload('seen.json', {'uv': None, 'uids': []})
    # 30.10.2026 аудит P8: recv/alerts/status битые и не восстановлены из .bak — None: зависимые блоки пропускаются (fail closed)
    def _crit(n, d):
        try: return jload(n, d)
        except StateCorrupt: return None
    recv, alerts, status = _crit('recv.json', []), _crit('alerts.json', {}), _crit('status.json', {})
    status_ok = status is not None
    if status is None: status = {}
    first_mail = not status.get('mail_t')                # 27.10: почта читается впервые — проверку 10:35 сегодня не делать (иначе ложное «не пришло»)
    new = 0
    a = None; checked = False
    auth_warn, quar = [], []
    # 30.10.2026 аудит P11: сторож бота и проверка 10:35 — ДО медленной почты (раньше стояли в конце и не успевали при 520 с из 540).
    # Проверка — по данным прошлого прогона (recv.json сохраняется после каждого блока почты), если он был не раньше 20 минут назад;
    # иначе (хостинг стоял) — как раньше, после чтения почты.
    if alerts is not None:
        try: watch(t, alerts, status)
        except Exception as e: log('  ! сторож:', e.__class__.__name__, e)
        if recv is not None and status_ok and _recv_fresh():
            try: a = check(t, last_by_kind(recv), alerts, status); checked = True
            except Exception as e: log('  ! проверка %s:' % CHECK_AT, e.__class__.__name__, e)
        jsave('alerts.json', alerts)                        # 30.10.2026 аудит P10: сразу после внешнего действия
    import mail_q as MQ
    status['mail_mode'] = MQ.mode()
    if status['mail_mode'].get('err'):                      # 01.11.2026, замечание 05: настройки почты не прочитаны — в статус (портал, «сторож» бота) и журнал
        status['mail_cfg_err'] = 'почта остановлена: ' + status['mail_mode']['err']
        log('  ! почта остановлена:', status['mail_mode']['err'])
    if recv is None:
        status['mail'] = 'ошибка: state/recv.json повреждён — почта не разбирается'          # 30.10.2026 аудит P8
    elif MQ.read_gas():                                     # 29.10.2026: read="gas" — IMAP не трогаем, письма из Gmail приносит скрипт бота (st/in.php)
        try:
            gs = gas_inbox(recv)
            status['gas_in'] = gs; new += gs['reports']
            quar += ['письмо от бота ' + x for x in gs.get('bad_list') or []]
            hb = jload('gas_hb.json', None) or {}
            age = int(time.time() - float(hb.get('t') or 0)) // 60
            # почта «работает», пока скрипт бота жив (отмечается в st/hb.php) или письма от него пришли в этот прогон
            status['mail'] = 'ok' if gs['new'] or age <= 30 else 'письма из Gmail не приходят: скрипт бота не отмечался %s' % (
                '%d мин' % age if hb.get('t') else 'ни разу')
            if status['mail'] == 'ok': status['mail_t'] = iso(t)
            status['arch'] = {'t': iso(t), 'state': MQ.OFF}
            jsave('recv.json', recv[-3000:])
        except Exception as e:
            status['mail'] = 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)
            log('  ! письма от бота:', e.__class__.__name__, e)
    else:
        try:
            msgs, st = fetch_mail(seen)
            status['mail'] = st
            if st == 'ok': status['mail_t'] = iso(t)
            fails = seen.setdefault('fail', {})
            for uid, raw in msgs:
                # 30.10.2026 аудит P16: письмо отмечается разобранным только после удачного разбора; упало — ещё попытки, потом карантин
                try:
                    if _auth_gate(raw, 'Gmail', auth_warn): new += len(ingest_message(raw, recv))
                    fails.pop(uid, None)
                except Exception as e:
                    log('  ! письмо', uid, e.__class__.__name__, e)
                    fails[uid] = int(fails.get(uid) or 0) + 1
                    if fails[uid] < QUAR_TRIES: continue
                    fails.pop(uid, None); quar.append('Gmail uid %s: %s %s' % (uid, e.__class__.__name__, str(e)[:80]))
                    seen.setdefault('quar', []).append(uid); seen['quar'] = seen['quar'][-200:]
                seen['uids'].append(uid)
            jsave('seen.json', seen); jsave('recv.json', recv[-3000:])
        except Exception as e:
            status['mail'] = 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)
            log('  ! почта:', e.__class__.__name__, e)
    if recv is not None:
        try:                                                    # 27.10.2026: ящик itm@ (Mail.ru) — отчёты, уведомления, черновики (itm.py); read="gas" — только ответы владельца в очередь
            import itm as IT
            ist = IT.run(L, CFG, lambda raw: ingest_message(raw, recv), log, jload, jsave, publish)
            status['itm'] = {k: ist.get(k) for k in ('t', 'mail', 'new', 'reports', 'notes', 'dreq', 'drafts', 'sent', 'scopied', 'old_sent', 'old_diag', 'drafts_wait',
                                                     'auth_warn', 'quar', 'tidy')}   # 12.11.2026: + итог разбора «Входящих» itm@ (itm_tidy)
            auth_warn += ist.get('auth_list') or []; quar += ist.get('quar_list') or []
            new += ist.get('reports') or 0
            if ist.get('mail') == 'ok':
                status['mail_t'] = iso(t)
                if status.get('mail') != 'ok': status['mail'] = 'ok'          # отчёты читаются из itm@ — пароль Gmail не нужен
            jsave('recv.json', recv[-3000:])
        except Exception as e:
            status['itm'] = {'t': iso(t), 'mail': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! itm:', e.__class__.__name__, e)
    if recv is not None and (status.get('itm') or {}).get('mail') == 'ok':      # 27.10.2026: архив отчётов itm@ с 01.08 — «экономика», «производство», «ОМТС» (itm_arch.py)
        try:
            import itm_arch as IA
            # 30.10.2026 аудит P14: архив itm@ — те же письма, что у itm.py (оповещение даёт он); здесь — только строгий режим auth_strict
            ast = IA.run(L, CFG, lambda raw: ingest_message(raw, recv) if _auth_gate(raw, 'архив itm@', []) else [], log, jload, jsave)
            status['arch'] = ast
            new += ast.get('reports') or 0; quar += ast.pop('quar_list', None) or []
            jsave('recv.json', recv[-3000:])
        except Exception as e:
            status['arch'] = {'t': iso(t), 'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! архив:', e.__class__.__name__, e)
    if recv is not None and os.path.exists(os.path.join(L, 'imap_1c')):        # 28.10.2026: ящик user1@example.org (Google Workspace) — отчёты 1С; пароль приложения в ~/.fabrika_live/imap_1c
        try:
            import itm_arch as IA
            a1 = IA.run_1c(L, CFG, lambda raw: ingest_message(raw, recv) if _auth_gate(raw, '1c@', auth_warn) else [], log, jload, jsave)
            status['arch_1c'] = a1
            if MQ.read_1c() or (not OWNER_GMAIL_READ and status.get('mail') != 'ok'):   # 30.10.2026: read="1c" — «почта» = ящик 1c@; 04.11: чтение Gmail владельца выключено — так же
                status['mail'] = 'ok' if a1.get('state') in ('готово', 'идёт') else 'ящик 1c@: %s' % (a1.get('state') or '?')
                if status['mail'] == 'ok': status['mail_t'] = iso(t)
            new += a1.get('reports') or 0; quar += a1.pop('quar_list', None) or []
            try: new += _auth_replay(recv)                     # 10.12.2026 ревью P4-41: отложенные отчёты разрешённых отправителей
            except Exception as e: log('  ! auth_hold:', e.__class__.__name__, e)
            jsave('recv.json', recv[-3000:])
        except Exception as e:
            status['arch_1c'] = {'t': iso(t), 'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! ящик 1c@:', e.__class__.__name__, e)
        try:                                                           # 13.11.2026: письма служб (расходы транспорта, обходы охраны) → st/svc.bin
            import svc_mail as SVC
            status['svc'] = SVC.publish_all(L, publish, log)
        except Exception as e:
            status['svc'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! письма служб:', e.__class__.__name__, e)
        try:                                                           # 19.11.2026, Т. В.: видеонаблюдение (письма регистраторов cctv@ → st/cam.bin, ночной периметр → бот)
            import cctv as CC
            status['cctv'] = CC.run(L, log, jload, jsave, publish, publish_file, alert, now(), mail_send)
        except Exception as e:
            status['cctv'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! камеры:', e.__class__.__name__, e)
        try:                                                           # 19.11.2026, Т. В.: детализация звонков МТС (user45@example.org → st/calls.bin), особый контроль корпоративных номеров
            import mts as MT
            status['mts'] = MT.run(L, log, jload, jsave, publish, now())
        except Exception as e:
            status['mts'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! звонки МТС:', e.__class__.__name__, e)
        try:                                                           # 04.12.2026, Т. В.: звонки ВАТС МТС по API (mts_vpbx.py → st/vpbx.bin), раз в час
            import mts_vpbx as MV
            status['vpbx'] = MV.run(L, log, jload, jsave, publish, now())
        except Exception as e:
            status['vpbx'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! ВАТС МТС:', e.__class__.__name__, e)
        try:                                                           # 19.11.2026, Т. В.: FTP сайта fabrikant.su → раздел портала и обмен отчётами (ftp_sync.py; доступ — ~/.fabrika_live/ftp.json)
            import ftp_sync as FS
            status['ftp'] = FS.run(L, log, jload, jsave, publish, publish_file, now(), mail_send)
        except Exception as e:
            status['ftp'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! FTP:', e.__class__.__name__, e)
        try:                                                           # 30.11.2026, Т. В.: место на хостинге — раз в сутки (disk_rep.py, только счёт)
            import disk_rep as DR
            status['disk'] = DR.run(L, log, jload, jsave, now, site=SITE, alert=alert)
        except Exception as e:
            status['disk'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        try:                                                           # 19.11.2026, Т. В.: протоколы переговоров ОМТС из 1c@ → «Документы» (prot_mail.py)
            import prot_mail as PM
            status['prot'] = PM.run(L, log, jload, jsave, publish, publish_file, now())
        except Exception as e:
            status['prot'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! протоколы:', e.__class__.__name__, e)
        try:                                                           # 19.11.2026, Т. В.: системная информация из 1c@ (реестр ОМТС, расходы ОП, экспорт, договоры) → «Документы» (mail_reg.py)
            import mail_reg as MR
            status['mreg'] = MR.run(L, log, jload, jsave, publish, publish_file, now())
        except Exception as e:
            status['mreg'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! почта → документы:', e.__class__.__name__, e)
        try: status['sday_bf'] = sales_day_backfill()                  # 30.10.2026: «Продажи в разрезе…» из архива 1c@ (пришли до разборщика)
        except Exception as e:
            status['sday_bf'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! продажи за день (архив):', e.__class__.__name__, e)
        try: status['rep_bf'] = rep_1c_backfill()                      # 03.11.2026: «Реестр рекламаций» и «ТЗ в работе» из архива 1c@ (пришли до фильтра)
        except Exception as e:
            status['rep_bf'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! 1С реестр (архив):', e.__class__.__name__, e)
    try:                                                               # 12.11.2026 Т. В.: письмо 3+ дня подряд без разборщика — вопрос «куда класть»
        import mail_recur as MR
        status['mail_recur'] = MR.run(L, CODE, jload, jsave, log)
    except Exception as e:
        status['mail_recur'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! ежедневные рассылки:', e.__class__.__name__, e)
    try: status['period_lock'] = period_lock_run()                     # 02.11.2026: закрытие месяца до 5-го — снимок продаж, даже если писем нет
    except Exception as e:
        status['period_lock'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! закрытие месяца:', e.__class__.__name__, e)
    if os.path.exists(os.path.join(CODE, 'gdrive_1c.json')):
        try:                                               # 28.10.2026: Google Диск 1c@ через скрипт Google от имени 1c@ (gdrive_1c.py)
            import gdrive_1c as GD
            status['gdrive_1c'] = GD.run(L, log, jload, jsave, iso)
        except Exception as e:
            status['gdrive_1c'] = {'t': iso(t), 'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! диск 1c@:', e.__class__.__name__, e)
    try:                                                   # 28.11.2026 (№420): онлайн-цены — робот сам берёт Google Таблицу цен (Диск 1c@) → st/onl.bin,
        import onl_sheet as ONS                            #   без пересборки сайта и без пакета Claude; code/online.json (если положат) — основа для arts/web
        _on = ONS.run(L, CODE, log, jload, jsave, publish)
        status['onl'] = _on.get('t'); status['onl_sheet'] = _on   # status.onl — как с 19.11: время данных на портале
    except Exception as e:
        status['onl_sheet'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! онлайн-цены:', e.__class__.__name__, e)
    try: _report_alerts(auth_warn, quar)
    except Exception as e: log('  ! оповещения reports:', e.__class__.__name__, e)
    if recv is None:                                         # 30.10.2026 аудит P8: без recv.json данные портала и проверка 10:35 не считаются
        if alerts is not None: jsave('alerts.json', alerts)
        jsave('status.json', status)
        return {'mail': status.get('mail'), 'itm': None, 'state': 'ошибка: state/recv.json повреждён'}
    parts = jload('parts.json', None)
    if new or parts is None or '--rebuild' in sys.argv:
        try:
            parts = build_all(); jsave('parts.json', parts)
            log('пересчёт: выпуск', (parts.get('out') or {}).get('date'), '; склад', (parts.get('brief') or {}).get('date'), (parts.get('brief') or {}).get('qty'))
        except Exception as e:
            import traceback; log('  ! пересчёт:', traceback.format_exc()[-600:])
            parts = parts or {}
        # 19.11.2026, Т. В.: «выложил, но не отобразил во всех карточках» — pf.bin (главная, «Производство», гальваника) пересчитывался только
        # участком docs раз в час, а ls.bin — сразу. Сотрудник2 отчёт → pf.bin в этом же прогоне (summary_only сверяет подпись, без изменений — выход сразу).
        if new and (jload('status.json', {}, peek=True).get('itm') or {}).get('mail') != 'ok':
            try:
                import itm_ytd as IY
                status['ytd_now'] = IY.summary_only(L, BO, OUTD, log, jload, jsave, publish)
            except Exception as e:
                status['ytd_now'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! выпуск и план-факт сразу:', e.__class__.__name__, e)
        # 19.11.2026: продажи 1С за день приходят в 10:00, а «Продажи» (sales.bin) собирал участок history раз в час — на портале к 11:10.
        # Пришли новые продажи — history вне очереди на ближайшем cron (lane_go.json, как разовый прогон по слову владельца).
        try:
            sdm = os.path.getmtime(os.path.join(STATE, 'sales_day.json'))
            hts = float((jload('lane_history.json', {}, peek=True) or {}).get('ts') or 0)
            if sdm > hts:
                gp = os.path.join(CODE, 'lane_go.json')
                try:
                    with open(gp, encoding='utf-8') as _f: go = json.load(_f) or {}
                except Exception: go = {}
                go['history'] = iso(now())
                with open(gp + '.tmp', 'w', encoding='utf-8') as _f: json.dump(go, _f)
                os.replace(gp + '.tmp', gp)
                status['sales_go'] = go['history']
        except Exception as e: log('  ! продажи сразу:', e.__class__.__name__, e)
    last = last_by_kind(recv)
    status.update({'t': iso(t), 'expect': expected(t.date(), last), 'last': last, 'check_at': CHECK_AT})
    if alerts is not None and status_ok:
        if first_mail and status.get('mail_t') and t.date().isoformat() not in alerts:
            alerts[t.date().isoformat()] = {'t': iso(t), 'miss': [], 'skip': 'первое чтение почты'}
        if not checked: a = check(t, last, alerts, status)   # прошлый прогон был давно — проверка после почты (как раньше)
        jsave('alerts.json', alerts)
    jsave('status.json', status)
    lp, lz, lm = jload('lane_portal.json', {}), jload('lane_ozon.json', {}), jload('lane_mail.json', {})
    status['deploy'], status['ozon'], status['mail_out'] = lp.get('deploy'), lz.get('ozon'), lm.get('mail_out')
    _of = lz.get('onl_find') or {}                         # 29.11.2026: итог поиска цен по ШК (onl_find.py) — только числа и состояние
    status['onl_find'] = {k: _of.get(k) for k in ('t', 'state', 'pos', 'ozon', 'vi', 'pages', 'stale', 'pub', 'up', 'serp')} if _of else None
    try:
        import mail_q as MQ
        status['mail_q'] = MQ.state()
    except Exception as e: status['mail_q'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
    if parts is not None:                                  # 12.11.2026, Т. В.: «сборщики отчётов автономны» — сводка выпуска в Telegram (вместо облачной проверки 11:10)
        try:
            import vyp_note as VN
            status['vyp_note'] = VN.run(parts.get('out'), status.get('expect'), alert, now(), is_workday, prev_workday, jload, jsave)
        except Exception as e: status['vyp_note'] = {'state': 'ошибка: %s' % e.__class__.__name__}; log('  ! сводка выпуска:', e.__class__.__name__, e)
        try:                                               # 12.11.2026, Т. В.: «если к 12-00 на портале нет свежих данных — уведомление от портала минуя тебя в бота»
            import fresh12 as F12
            status['fresh12'] = F12.run(status.get('expect'), parts.get('out'), SITE, alert, now(), is_workday, prev_workday, jload, jsave)
        except Exception as e: status['fresh12'] = {'state': 'ошибка: %s' % e.__class__.__name__}; log('  ! свежесть 12:00:', e.__class__.__name__, e)
    try:                                                   # 12.11.2026: проба — открывается ли vseinstrumenti.ru с хостинга (перенос цен ВИ с Claude на робота)
        import probe_vi as PVI
        status['probe_vi'] = PVI.run(jload, jsave, iso, now())
    except Exception as e: status['probe_vi'] = {'err': e.__class__.__name__}
    st_pub = {k: status.get(k) for k in ('t', 'mail', 'mail_t', 'expect', 'last', 'check_at', 'deploy', 'gas', 'itm', 'ozon', 'mail_q', 'mail_out',
                                         'mail_mode', 'gas_in', 'period_lock', 'vyp_note', 'probe_vi', 'fresh12', 'cctv', 'mts', 'ftp', 'onl', 'prot', 'mreg', 'maxrep', 'onl_find', 'onl_sheet', 'disk')}   # 19.11.2026: итоги камер, звонков МТС и FTP — для проверки выкладки   # 29.10.2026: режим почты и письма от бота (read="gas"); 02.11: закрытие месяца — порталу
    st_pub['lanes'] = lanes_status()
    _a1 = status.get('arch_1c') or {}                     # 28.11.2026 (реестр №137): итог разбора и раскладки ящика 1c@ — только числа (без тем и адресов)
    st_pub['arch_1c'] = {k: _a1.get(k) for k in ('t', 'state', 'new', 'reports', 'moved', 'tidy')} if _a1 else None
    st_pub['arch_prune'] = status.get('arch_prune') or (status.get('arch') or {}).get('prune') or (status.get('arch_1c') or {}).get('prune')   # 13.11.2026: итог очистки вложений (сколько удалилось бы / удалено) — для проверки перед включением
    st_pub['alert'] = a if a and (a.get('miss') or a.get('none')) else None
    try:                                                   # 28.11.2026, Т. В.: «Продано сегодня к 15:00» — боту (сводка 15:00) из lb.bin: только {d, t, at, qty, sum}, без строк групп
        import sales_day as SDY
        _td = SDY.today_pub(jload('sales_today.json', {}, peek=True), now().date().isoformat())
        st_pub['stoday'] = {k: _td.get(k) for k in ('d', 't', 'at', 'qty', 'sum')} if _td else None
    except Exception as e: log('  ! продажи на сегодня (статус):', e.__class__.__name__, e)
    try:                                                   # 13.11.2026, Т. В.: раз в сутки — целостность портала и документов по реестру (docs_check.py)
        import docs_check as DCK
        _dc = DCK.run(SITE, jload, jsave, log)
        if _dc: st_pub['docs'] = {k: _dc.get(k) for k in ('t', 'state', 'n', 'docs', 'bad_n', 'bad_docs', 'm_ok', 'reg_t')}
        _da = DCK.alert_of(_dc)
        if _da:
            if st_pub['alert']: _da = dict(st_pub['alert'], id=str(st_pub['alert'].get('id')) + '+' + _da['id'], text=str(st_pub['alert'].get('text') or '') + '\n' + _da['text'])
            st_pub['alert'] = _da
    except Exception as e:
        st_pub['docs'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! проверка портала:', e.__class__.__name__, e)
    try:                                                   # 02.11.2026: «Реестр рекламаций» и «ТЗ в работе» из 1С → st/recl.bin, st/tz1c.bin (rep_1c.py)
        import rep_1c as R1C
        status['rep_1c'] = R1C.publish_all(jload, jsave, publish, lambda bn: os.path.exists(os.path.join(SITE, 'st', bn)))
    except Exception as e: log('  ! 1С реестр (публикация):', e.__class__.__name__, e)
    try:                                                   # 03.11.2026: 1С «Товары на складах» (движение по складам, филиалы) → st/smv.bin, st/smvs.bin (stock_mv.py)
        import stock_mv as SMV
        status['smv'] = SMV.publish_all(jload, jsave, publish, lambda bn: os.path.exists(os.path.join(SITE, 'st', bn)))
    except Exception as e: log('  ! движение по складам (публикация):', e.__class__.__name__, e)
    try:                                                   # 03.11.2026: еженедельная выгрузка отзывов Ozon на 1c@ → st/ozrev.bin (rev_oz.py)
        import rev_oz as ROZ
        status['ozrev'] = ROZ.publish_all(jload, jsave, publish, lambda bn: os.path.exists(os.path.join(SITE, 'st', bn)))
    except Exception as e: log('  ! отзывы Ozon (публикация):', e.__class__.__name__, e)
    if parts is not None:                                  # even with no data yet: the bot shows what has not come and relays the alert
        publish('lb.bin', {'v': 1, 't': iso(t), 'stock': parts.get('bot_stock'), 'output': parts.get('bot_output'), 'vyp': parts.get('vyp'), 'status': st_pub})
        publish('ls.bin', {'v': 1, 't': iso(t), 'out': parts.get('out'), 'stock': parts.get('stock'), 'brief': parts.get('brief'), 'status': st_pub})


    # 30.10.2026 аудит P12: чтение почты не работает несколько прогонов подряд — блок «mail_read» с ошибкой → оповещение (run_lane)
    mr = 'ok' if status.get('mail') == 'ok' else str(status.get('mail') or '')
    return {'mail': status.get('mail'), 'itm': (status.get('itm') or {}).get('mail'),
            'mail_read': {'state': mr if mr == 'ok' or mr.startswith('ошибка') or mr == MQ.OFF else 'ошибка: ' + mr}}


# 30.10.2026 DESIGN 7: PHP пишет отказы строками JSON в ~/.fabrika_max/fail.jsonl ({"t","src","area","key","crit","msg"}; > 200 КБ —
# переименование в fail.jsonl.1 и новый файл). Участок bots читает новые строки (позиция и inode — state/fail_jsonl.json) и шлёт alert().
FAIL_JSONL = os.path.join(os.path.dirname(L), '.fabrika_max', 'fail.jsonl')


def _fail_read(p, off):
    with open(p, 'rb') as f:
        f.seek(off); data = f.read(512 * 1024)
    end = data.rfind(b'\n') + 1                            # только целые строки; недописанная — в следующий раз
    return data[:end], off + end


def php_fails():
    S = jload('fail_jsonl.json', {})
    try: stt = os.stat(FAIL_JSONL)
    except OSError: return {'state': 'нет файла'}
    first = not S.get('ino')
    chunks = []; off = int(S.get('off') or 0)
    if not first and S.get('ino') != stt.st_ino:           # файл переименован в .1 — дочитать хвост прежнего, новый — с начала
        try:
            if os.stat(FAIL_JSONL + '.1').st_ino == S.get('ino'): chunks.append(_fail_read(FAIL_JSONL + '.1', off)[0])
        except OSError: pass  # необязательный шаг: сбой не мешает работе робота
        off = 0
    if off > stt.st_size: off = 0
    data, off = _fail_read(FAIL_JSONL, off)
    chunks.append(data)
    groups = {}; n = 0
    for line in b''.join(chunks).splitlines():
        if not line.strip(): continue
        try: j = json.loads(line.decode('utf-8', 'replace'))
        except ValueError: j = {'area': 'php', 'msg': line.decode('utf-8', 'replace')[:300]}
        if not isinstance(j, dict): continue
        try: tj = float(j.get('t') or 0)
        except (TypeError, ValueError): tj = 0
        if first and tj and time.time() - tj > 86400: continue          # первый запуск: старше суток — не тревожить
        n += 1
        k = str(j.get('key') or ('php:' + str(j.get('area') or 'php')))[:80]
        g = groups.setdefault(k, {'crit': False, 'lines': []})
        g['crit'] = g['crit'] or bool(j.get('crit'))
        g['lines'].append('%s %s' % (datetime.datetime.fromtimestamp(tj, MSK).strftime('%d.%m %H:%M') if tj else '', str(j.get('msg') or j.get('err') or '')[:300]))
    for k, g in groups.items():
        alert(k, 'Фабрика: сбой на хостинге (%s), записей %d:\n' % (k, len(g['lines'])) + '\n'.join('• ' + x for x in g['lines'][-5:]) +
              '\nЖурнал — ~/.fabrika_max/fail.jsonl.', critical=g['crit'])
    jsave('fail_jsonl.json', {'ino': stt.st_ino, 'off': off, 't': iso(now())})
    return {'state': 'ok', 'new': n, 'keys': sorted(groups)[:10]}


def lane_bots():
    status = {}
    if os.path.exists(os.path.join(CODE, 'max_move.json')):
        try:                                               # 04.11.2026, шаг 0 переноса ботов в Google 1c@: копия состояния MAX на Диск 1c@ (max_move.py) — каждое id один раз.
            import max_move as MMV                         # 05.11.2026 (switch P5/P8/D2): ПЕРВЫМ, до флага bots_off — финальный снимок снимается и после остановки участка (max_move только читает хостинг)
            status['max_move'] = MMV.run(L, CODE, log, jload, jsave)
        except Exception as e:
            status['max_move'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! перенос MAX на Диск:', e.__class__.__name__, e)
    try:                                                   # 05.11.2026 шаг 4: обмен с Диском 1c@ («Для ботов» / «От ботов», bots_drive.py); флаг code/bots_off.json — остальной участок выключен (боты в Google)
        import bots_drive as BD
        status['bots_drive'] = BD.run(L, CODE, SITE, log, jload, jsave, iso)
        try: status['secsync'] = secsync()                 # 05.12.2026: закрытые поля — сразу после выкладки
        except Exception as e: log('  ! secsync:', e.__class__.__name__, e)
        try: status['zsync'] = zsync()                     # 28.11.2026 (szhatie): сжатые копии st/z/ — poruch.bin с Диска и всё, у чего копии нет
        except Exception as e: log('  ! сжатые копии:', e.__class__.__name__, e)
        if BD.off(CODE):
            status['bots_off'] = True
            bots_1c(status)                                # 28.11.2026 (K22/K23): «без ответа», контроль sales@ (копии itm@ в 1c@), самопроверка роботов — и при ботах в Google
            return status
    except Exception as e:
        status['bots_drive'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! обмен с Диском 1c@:', e.__class__.__name__, e)
    try:                                                   # 30.10.2026 DESIGN 7: отказы PHP (бот MAX, точки st/) из ~/.fabrika_max/fail.jsonl → владельцу; первым — лёгкое
        status['fail_php'] = php_fails()
    except Exception as e:
        status['fail_php'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! fail.jsonl:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: общий ключ скрипта бота и MAX после потери свойств скрипта (max_key_sync.py)
        import max_key_sync as MKS
        status['max_key'] = MKS.run(L, log, jload, jsave)
    except Exception as e:
        status['max_key'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
    try:                                                   # 27.10.2026: контроль сроков в группе MAX «Коммерческий отдел» (mx_ctl.py)
        import mx_ctl as MC
        status['ctl'] = MC.run(L, log, jload, jsave, iso)
    except Exception as e:
        status['ctl'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! контроль сроков:', e.__class__.__name__, e)
    bots_1c(status)                                        # «без ответа» (unans.py), контроль sales@ (sales_ctl.py), самопроверка роботов (rob_check.py)
    try:                                                   # 29.10.2026: ежедневные опросы исполнителей в группе MAX 08:55 / 16:55 и проверка формы ответов (mx_poll.py; пока on=false в mx_poll_cfg.json — только dry)
        import mx_poll as MP
        status['poll'] = MP.run(L, CFG, log, jload, jsave, publish, iso, mail_send)   # 30.10.2026: + письма — сводка вопросов на совещание к 08:45
    except Exception as e:
        status['poll'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! опросы MAX:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: напоминания о вопросах без ответа в группах MAX и эскалация поручений (remind.py; письма — mail_send; on=false — dry)
        import remind as RM
        status['remind'] = RM.run(L, CFG, log, jload, jsave, publish, iso, mail_send)
    except Exception as e:
        status['remind'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! напоминания MAX:', e.__class__.__name__, e)
    try:                                                   # 03.11.2026: опросы в группах MAX — итоги владельцу после срока и st/mxsurvey.bin (mx_survey.py)
        import mx_survey as MSV
        status['survey'] = MSV.run(L, log, jload, jsave, publish, iso, now, max_send)
    except Exception as e:
        status['survey'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! опросы в группах MAX:', e.__class__.__name__, e)
    if os.path.exists(os.path.join(L, 'imap_1c')) and os.path.exists(os.path.join(CODE, 'mail_cmd.json')):
        t = now()
        try:                                               # 28.10.2026: команды ботам письмом на 1c@ (mail_cmd.py) — пользователь: «Дай права моему брату писать команды ботам через почту 1c@»
            import itm_arch as IA, mail_cmd as MC
            status['mail_cmd'] = MC.run(L, CFG, log, jload, jsave, mail_send, IA.pw_1c(L))
        except Exception as e:
            status['mail_cmd'] = {'t': iso(t), 'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! письма-команды 1c@:', e.__class__.__name__, e)
    return status


def bots_1c(status):
    """28.11.2026, решения Т. В. (свод K22, K23): блоки участка bots, которые работают и при флаге bots_off (боты в Google 1c@) —
    «вопросы без ответа» (unans.py, задача №18) и контроль sales@ (sales_ctl.py, 30.10) по копиям писем itm@ в ящике 1c@ (itm@ не открывается);
    самопроверка роботов по слотам (rob_check.py): сверка содержимого st/*.bin и одно сообщение владельцу в окно 10:30/15:00/19:00."""
    try:                                                   # 28.10.2026: вопросы сотрудников без ответа — почта (копии itm@ в 1c@) и группы MAX (unans.py); задача №18 пользователя
        import unans as UA
        status['unans'] = UA.run(L, CFG, log, jload, jsave, publish, iso)
    except Exception as e:
        status['unans'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! без ответа:', e.__class__.__name__, e)
    try:                                                   # 30.10.2026, пользователь: «user52@example.org — на особый контроль»; опрос «Робот: напоминание и вам сводка» (sales_ctl.py)
        import sales_ctl as SCT
        status['sales_ctl'] = SCT.run(L, CFG, log, jload, jsave, iso, mail_send)
    except Exception as e:
        status['sales_ctl'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! контроль sales@:', e.__class__.__name__, e)
    try:                                                   # 28.11.2026 (K23): самопроверка роботов по слотам (work/robots_check/slot_check.md)
        import rob_check as RCK
        status['rob_check'] = RCK.run(now(), lambda n: unseal1(_rd(os.path.join(SITE, 'st', n)), (KEY_OWNER or KEY) if is_owner_bin(n) else KEY), is_workday, prev_workday,   # 05.12: calls.bin — ключ владельца
                                      alert, jload, jsave, publish, log, iso)
    except Exception as e:
        status['rob_check'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! самопроверка роботов:', e.__class__.__name__, e)
    return status


def lane_history():
    status = {}
    try:                                                   # 29.10.2026: еженедельная проверка штата коммерческого отдела (staff_watch.py → st/staff.bin, вопросы руководителям — очередь писем)
        import staff_watch as SW
        status['staff'] = SW.run(L, log, jload, jsave, publish, mail_send, iso)
    except Exception as e:
        status['staff'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! штат:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: разовые передачи файлов хостинга на Диск 1c@ (drive_put.py, задания — code/drive_put.json)
        import drive_put as DPU
        status['drive_put'] = DPU.run(L, SITE, log, jload, jsave)
    except Exception as e:
        status['drive_put'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! на Диск 1c@:', e.__class__.__name__, e)
    try:                                                   # 28.10.2026: вся история группы MAX и обещанные визиты / звонки — выполнены ли (max_hist.py)
        import max_hist as MH
        status['promises'] = MH.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['promises'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! история MAX:', e.__class__.__name__, e)
    try:                                                   # 19.11.2026, Т. В.: повторяющееся из групп MAX → отчёты (визиты, машины, поставки, отсутствующие, деньги UZ, объекты)
        import max_rep as MXR
        status['maxrep'] = MXR.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['maxrep'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! отчёты MAX:', e.__class__.__name__, e)
    try:                                                   # 27.10.2026: раздел «Продажи» — отчёты офисов продаж из группы MAX и itm@ (sales_rep.py)
        import sales_rep as SR
        status['sales'] = SR.run(L, CFG, log, jload, jsave, publish, iso)
    except Exception as e:
        status['sales'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! продажи:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: выгрузка переписки группы MAX по заданию code/mx_export_cmd.json (mx_export.py)
        import mx_export as MX
        status['mx_export'] = MX.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['mx_export'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! выгрузка MAX:', e.__class__.__name__, e)
    try:                                                   # 13.11.2026, Т. В.: лиды выставок — на особый контроль, ход работы публиковать (leads_prog.py → st/leads.bin, только счётчики)
        import leads_prog as LP
        status['leads'] = LP.run(L, log, jload, jsave, publish)
    except Exception as e:
        status['leads'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! лиды выставок:', e.__class__.__name__, e)
    return status


def lane_ozon():
    status = {}
    try:                                                   # 27.10.2026: Ozon ПКС (FBS), только чтение — ключ в ~/.fabrika_live/ozon_pks вписывает пользователь
        import ozon as OZ
        status['ozon'] = OZ.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['ozon'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! ozon:', e.__class__.__name__, e)
    try:                                                   # 29.11.2026, Т. В.: «Поиск цен по артикулам — это надо. Seller API работает» — цены по нашим ШК:
        import onl_find as ONF                             #   Ozon Seller API, файл ВИ, страницы продавцов (разметка), SerpApi по ключу → st/onl.bin поверх таблицы
        status['onl_find'] = ONF.run(L, log, jload, jsave, publish)
    except Exception as e:
        status['onl_find'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! поиск цен по ШК:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: Ozon — вчера и сегодня: заказы и продажи, раз в 30 минут (ozon_day.py → st/ozd.bin)
        import ozon_day as OD
        status['ozon_day'] = OD.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['ozon_day'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! ozon вчера/сегодня:', e.__class__.__name__, e)
    try:                                                   # 13.11.2026, Т. В.: «давай подключим mp stat» — MPStats (WB и Ozon) раз в сутки → st/mps.bin; токен — ~/.fabrika_live/mpstats
        import mpstats as MPS
        status['mpstats'] = MPS.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['mpstats'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! mpstats:', e.__class__.__name__, e)
    _warn_alert('ozon', status)                            # 30.10.2026 аудит P15: было не пусто, стало пусто — прежние данные оставлены, владельцу — сообщение
    return status


def _warn_alert(area, status):
    """30.10.2026 аудит P15: блоки возвращают 'warn' (список), когда подозрительно пустой ответ не затёр прежние данные"""
    for k, v in status.items():
        w = v.get('warn') if isinstance(v, dict) else None
        if w: alert('empty:%s:%s' % (area, k), 'Фабрика: %s (%s) — подозрительно пустой ответ, на портале оставлены прежние данные:\n' % (area, k) +
                    '\n'.join('• ' + str(x)[:200] for x in (w if isinstance(w, list) else [w])[:10]))


def lane_glonass():
    status = {}
    try:                                                   # 29.10.2026: ТК ГЛОНАСС (пользователь: «надо подключить»; видит «Только я») — glonass.py → st/gl.bin ключом владельца
        import glonass as GL
        status['glonass'] = GL.run(L, log, jload, jsave, publish, iso,
                                   lambda subj, text, to, cc=None: {'mail': mail_send(subj, text, to=to, cc=cc), 'max': max_send(text)})   # 29.10: отчёт по неработающим трекерам; 30.10: копия (DEV_CC)
    except Exception as e:
        status['glonass'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! глонасс:', e.__class__.__name__, e)
    _warn_alert('ГЛОНАСС', status)                         # 30.10.2026 аудит P15
    return status


def lane_glm():
    status = {}
    try:                                                   # 11.11.2026, Т. В.: путевые листы за октябрь против треков — архив ГЛОНАСС за месяц (glonass_month.py → st/glm.bin)
        import glonass_month as GM
        status['glm'] = GM.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['glm'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! глонасс месяц:', e.__class__.__name__, e)
    return status


def lane_rez():
    status = {}
    try:                                                   # 08.12.2026, Т. В.: резервы — напоминания не ответившим и их руководителям, пока не ответят (rez_push.py, данные rez_push.json; on=false — dry)
        import rez_push as RZP
        status['rez'] = RZP.run(L, log, jload, jsave, publish, iso, mail_send)
    except Exception as e:
        status['rez'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! резервы:', e.__class__.__name__, e)
    return status


def lane_tenders():
    status = {}
    try:                                                   # 08.12.2026, Т. В. (критерии — Сотрудник8 07.12): тендеры — мебель на zakupki.gov.ru раз в рабочий день, новые — Сотрудник8 и Сотрудник14 (tenders.py, tenders.json; on=false — dry, probe — проба сайта)
        import tenders as TND
        status['tenders'] = TND.run(L, log, jload, jsave, publish, iso, max_send, mail_send)
    except Exception as e:
        status['tenders'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! тендеры:', e.__class__.__name__, e)
    return status


def lane_ozon_hist():
    status = {}
    try:                                                   # 28.10.2026: история продаж Ozon с 01.07 — динамика и прогноз (раз в сутки или по ozon_hist_go)
        import ozon_hist as OH
        status['ozon_hist'] = OH.run(L, log, jload, jsave, iso, publish)     # 28.10: + st/ozh.bin для «Продажи → Маркетплейсы»
    except Exception as e:
        status['ozon_hist'] = {'state': 'ошибка', 'err': (str(e)[:160] or e.__class__.__name__)}
        log('  ! ozon история:', e.__class__.__name__, e)
    return status


def lane_docs():
    status = {}
    try:                                                   # 29.10.2026: копии открытых документов fabrikant.su на хостинге (pub_fetch.py → st/f/<fid>.bin, st/pub.bin)
        import pub_fetch as PF
        status['pub'] = PF.run(L, log, jload, jsave, publish, publish_file, iso)
    except Exception as e:
        status['pub'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! документы fabrikant.su:', e.__class__.__name__, e)
    try:                                                   # 27.10.2026: раскладка itm@ по папкам «Портал/…»: план, перенос — по файлу itm_sort_go (itm_sort.py)
        import itm_sort as IS
        status['sort'] = IS.run(L, CFG, log, jload, jsave)
    except Exception as e:
        status['sort'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! раскладка itm@:', e.__class__.__name__, e)
    if (jload('status.json', {}, peek=True).get('itm') or {}).get('mail') == 'ok':   # 30.10.2026 аудит P8: только посмотреть (битый — не здесь разбирать)      # 28.10.2026: вся почта itm@ с 01.01 — план-факт выпуска, гальваника, ТЗ ПТО → ПЭО (itm_ytd.py, после MAX — не задерживает объявления)
        try:
            import itm_ytd as IY
            status['ytd'] = IY.run(L, CFG, IG, BO, OUTD, log, jload, jsave, publish)
        except Exception as e:
            status['ytd'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! почта с начала года:', e.__class__.__name__, e)
        try:                                               # 12.11.2026, Т. В.: «разрешаю зайти именно в этот ящик, именно в эту папку» — только «Планы» itm@, чтение (itm_plans.py)
            import itm_plans as IPL
            status['plans'] = IPL.run(L, CFG, log, jload, jsave, publish)
        except Exception as e:
            status['plans'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! папка «Планы» itm@:', e.__class__.__name__, e)
        try:                                               # 13.11.2026, Т. В.: «поковыряйся в папке «Реклама»… ничего не трогай, данные забери» — только «реклама» itm@, чтение, разово (itm_reklama.py)
            import itm_reklama as IRK
            status['reklama'] = IRK.run(L, CFG, log, jload, jsave, publish)
        except Exception as e:
            status['reklama'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! папка «реклама» itm@:', e.__class__.__name__, e)
    else:                                                  # 17.11.2026: itm@ отключён (16.11) — «Выпуск и план-факт» (pf.bin) считается из отчётов 1c@ (OUTD/raw)
        try:
            import itm_ytd as IY
            status['ytd'] = IY.summary_only(L, BO, OUTD, log, jload, jsave, publish)
        except Exception as e:
            status['ytd'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
            log('  ! выпуск и план-факт из 1c@:', e.__class__.__name__, e)
    try:                                                   # 12.11.2026, Т. В.: «разбери почту за 2 недели на 1c@… файлы максимум 2–3 дня» — выгрузка 1c@ для Claude по команде (exp_1c.py)
        import exp_1c as EX1
        status['exp_1c'] = EX1.run(L, SITE, CFG, log, jload, jsave, publish)
    except Exception as e:
        status['exp_1c'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! выгрузка 1c@:', e.__class__.__name__, e)
    try:                                                   # 28.10.2026: раздел ОМТС — просроченные заявки снабжения и покупные товары из архива itm@ (omts.py)
        import omts as OM
        status['omts'] = OM.run(L, log, jload, jsave, publish, iso)
    except Exception as e:
        status['omts'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! ОМТС:', e.__class__.__name__, e)
    try:                                                   # 28.10.2026: документы из почты itm@ — рекламации, прайс, акции, КП, буфер заказов (docs_sum.py)
        import docs_sum as DS
        status['docs'] = DS.run(L, log, jload, jsave, publish, iso, now, publish_file)
    except Exception as e:
        status['docs'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! документы из почты:', e.__class__.__name__, e)
    try:                                                   # 01.11.2026, пользователь: «База знаний за вс–пн» — st/kb.bin для ботов (kb_build.py): портал (code/kb_portal.txt)
        import kb_build as KB                              # + открытые страницы fabrikant.su ночью 02–05 МСК частями (предел KB.BUDGET с на прогон)
        status['kb'] = KB.run(L, log, jload, jsave, publish, iso, now, KEY)
    except Exception as e:
        status['kb'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! база знаний:', e.__class__.__name__, e)
    return status


def lane_mail():
    status = {}
    parts = jload('parts.json', None)
    try:                                                   # 28.10.2026: письма по поручению пользователя — code/mail_out.json (Claude кладёт пакетом кода), каждое один раз, 08:00–20:00
        mo = []                                            # 29.10.2026: + code/mail_out_*.json (старый общий прогон читает только mail_out.json — новые письма ему не видны)
        for fn in ['mail_out.json'] + sorted(f for f in os.listdir(CODE) if re.match(r'^mail_out_[\w-]+\.json$', f)):
            try:
                with open(os.path.join(CODE, fn), encoding='utf-8') as _cg1_file_9:
                    x = json.load(_cg1_file_9)
                if not isinstance(x, list): raise ValueError('не список')         # 30.10.2026 аудит P1
                mo += x
            except Exception as e: log('  ! письма по поручению, файл', fn, e.__class__.__name__, e)
        _now = now()                                       # now — функция (как в stock_mail)
        ms = jload('mail_out.json', {'sent': {}})          # 30.10.2026 аудит P8: битый и без .bak — StateCorrupt, блок не шлёт ничего (fail closed)
        if not isinstance(ms.get('sent'), dict): ms['sent'] = {}
        if not isinstance(ms.get('tries'), dict): ms['tries'] = {}
        _t0 = time.time(); took, bad = set(), 0
        for it in mo:
            # 30.10.2026 аудит P1: кривой элемент больше не обрывает цикл до сохранения отметок (было: письма уходили каждые 20 минут);
            # отметка — сразу после постановки письма в очередь; один id — одно письмо (id в двух файлах, число и строка — одно и то же)
            try:
                if not isinstance(it, dict): raise ValueError('элемент — не объект')
                iid = str(it.get('id') or '')
                if not iid or iid in ms['sent'] or iid in took or not (8 <= _now.hour < 19): continue   # 10.12.2026 ревью P4-44: тихие часы сотрудников с 19:00 (как mx_poll.quiet)
                if int(ms['tries'].get(iid, 0)) >= 6: continue
                if time.time() - _t0 > 60: break           # 29.10.2026 (было 240 — «не грузить работу сайта»): не держать прогон — 13 писем по 4 попытки × 40 с занимали весь цикл, следующие прогоны стояли (run.lock)
                took.add(iid)
                att = [(a['name'], base64.b64decode(a['b64']), a.get('mime') or 'application/octet-stream') for a in it.get('att') or []]
                r = mail_send(it['subject'], it['text'], it.get('to'), it.get('cc'), att, it.get('html'), it.get('reply_to'))
                log('письмо «%s»:' % str(it['subject'])[:60], r)
                if r.startswith('ok'):
                    ms['sent'][iid] = {'t': iso(_now), 'via': r}; jsave('mail_out.json', ms)      # 30.10.2026 аудит P1/P10: сразу
                else:
                    ms['tries'][iid] = int(ms['tries'].get(iid, 0)) + 1; ms.setdefault('err', {})[iid] = r[:200]; jsave('mail_out.json', ms)
                    break                                  # 29.10.2026: почта не уходит — остальные письма в следующий прогон, а не 13 × 160 с подряд
            except Exception as e:
                bad += 1; log('  ! письмо по поручению: элемент пропущен:', e.__class__.__name__, str(e)[:120])
                try:
                    iid = str(it.get('id') or '') if isinstance(it, dict) else ''
                    if iid and iid not in ms['sent']:
                        ms['tries'][iid] = int(ms['tries'].get(iid, 0)) + 1; ms.setdefault('err', {})[iid] = ('%s %s' % (e.__class__.__name__, e))[:200]
                except Exception: pass  # необязательный шаг: сбой не мешает работе робота
        jsave('mail_out.json', ms); status['mail_out'] = {'n': len(mo), 'sent': len(ms['sent'])}
        if bad:
            status['mail_out']['bad'] = bad
            alert('mail_out_bad', 'Фабрика: в письмах по поручению (code/mail_out*.json) %d элемент(ов) с ошибкой — пропущены, остальные письма уходят.' % bad)
    except Exception as e:
        status['mail_out'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}; log('  ! письма по поручению:', e.__class__.__name__, e)
    try:                                                   # 28.10.2026: письмо «Остатки на …» на itm@ по будням с 10:00 (stock_mail.py; раньше собирал Claude)
        import stock_mail as SM
        status['stock_mail'] = SM.run(L, now, jload, jsave, mail_send, log, (parts or {}).get('brief'))
    except Exception as e:
        status['stock_mail'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
        log('  ! письмо об остатках:', e.__class__.__name__, e)
    try:                                                   # 29.10.2026: очередь писем отправляет сам участок «mail» (фоновый отправщик молча не работал: «в очереди 15, отправлено 0»)
        import mail_q as MQ
        if MQ.send_off():                                  # 01.11.2026, замечание 05: режим отправки не прочитан — письма ждут в очереди
            status['mail_q'] = {'state': 'остановлено: ' + (MQ.mode().get('err') or 'режим не задан'), 'pending': len(MQ.pending())}
        elif MQ.send_bot():                                # 29.10.2026, «убери почту с хостинга»: send="bot" — без SMTP и сети: подтверждения бота + очередь → st/mo.bin
            status['mail_q'] = MQ.bot_work(publish, list(CFG.get('alert_to') or ['user1@example.org']), log)   # 03.12.2026 ревью п.1b
            # 30.10.2026 DESIGN 14: письма с вложениями больше 200 КБ скрипт бота не берёт — их отправляет хостинг по SMTP, как раньше
            if MQ.big_pending():
                status['mail_q_smtp'] = MQ.work(lambda *a, **k: _smtp_send(*a, _hybrid=True, **k), log, budget=120, only=MQ.is_big)
        else:
            status['mail_q'] = MQ.work(_smtp_send, log, budget=120)   # 29.10.2026: было 360 — «не грузить работу сайта»
    except Exception as e:
        status['mail_q'] = {'state': 'ошибка: %s' % (str(e)[:160] or e.__class__.__name__)}
    try: _mail_alerts(status)                              # 30.10.2026 аудит P12: письма в failed/ и с неизвестной судьбой — владельцу
    except Exception as e: log('  ! оповещения почты:', e.__class__.__name__, e)
    return status


def _mail_alerts(status):
    for k in ('mail_q', 'mail_q_smtp'):
        r = status.get(k) or {}
        if not isinstance(r, dict): continue
        for f in r.get('failed_list') or []:
            alert('mail_failed:' + f.get('id', '?'), 'Фабрика: письмо НЕ отправлено и отложено в ~/.fabrika_live/outbox/failed/: «%s» — %s' % (
                f.get('subject', '')[:120], f.get('why', '')[:200]))
        for f in r.get('bad_list') or []:
            alert('mail_bad:' + f, 'Фабрика: файл письма в очереди не читается — отложен в ~/.fabrika_live/outbox/bad/%s (письмо не ушло).' % f[:80])


# 30.10.2026 аудит P2: участок mail — 420 с (было 240): предел одного письма mail_q.SEND_LIMIT = 150 с больше худшей цепочки SMTP (~85 с),
# и письмо не обрывается сигналом участка посреди отправки. Имена и состав участков — прежние.
try:                                                       # 05.11.2026 шаг 4: при флаге code/bots_off.json max_send/mail_send не шлют сами — оповещения и письма ботам через Диск 1c@ (bots_drive.install)
    import bots_drive as _BD; _BD.install(sys.modules[__name__], L, CODE)
except Exception as _e: log('  ! bots_drive.install:', _e.__class__.__name__, _e)
LANES = [('portal', lane_portal, 480), ('reports', lane_reports, 540), ('bots', lane_bots, 540), ('history', lane_history, 1500),
         ('ozon', lane_ozon, 540), ('ozon_hist', lane_ozon_hist, 1500), ('docs', lane_docs, 1500), ('mail', lane_mail, 420),
         ('glonass', lane_glonass, 300), ('glm', lane_glm, 240), ('rez', lane_rez, 240),   # 08.12.2026: rez — резервы (rez_push.py)
         ('tenders', lane_tenders, 300)]   # 08.12.2026: тендеры 223-ФЗ (tenders.py); поиск — раз в рабочий день с 09:30, сам участок решает, пора ли
LANE_FAILS = 3          # 30.10.2026 аудит P12: столько сбоев подряд (участок или блок) — одно оповещение (дальше — не чаще раза в 6 ч)
# 30.10.2026, пользователь (reg.ru: 29.10 нагрузка CPU 20% при лимите тарифа Host-0 5,5%, грозит блокировка) — «Режим экономии»:
# участок запускается не на каждом cron (раз в 10 мин), а раз в N минут: (днём, ночью), ночь — 21:00–07:00 МСК. 10 — как раньше.
# Обновления портала, боты, почта — 10 мин; отчёты — 20 мин днём, 60 ночью (рабочий день: за 15 мин до проверки 10:35 и 25 после — 10 мин);
# транспорт — 15/60; Ozon — 30/60; история, Ozon-история, документы — 60. Плюс счётчик процессора по участкам (cpu, cpu_day → st/hs.bin).
LANE_EVERY = {'glm': (10, 10), 'portal': (10, 10), 'bots': (10, 10), 'mail': (10, 10), 'reports': (20, 60), 'glonass': (15, 60),
              'ozon': (30, 60), 'ozon_hist': (60, 60), 'history': (60, 60), 'docs': (60, 60), 'rez': (10, 10), 'tenders': (30, 60)}
NIGHT = (21, 7)


def lane_every(name, t=None):
    """интервал участка в минутах сейчас (режим экономии 30.10.2026)"""
    t = t or now()
    d, n = LANE_EVERY.get(name, (10, 10))
    ev = n if (t.hour >= NIGHT[0] or t.hour < NIGHT[1]) else d
    if name == 'reports':
        try:
            if is_workday(t.date()):
                hh, mm = (int(x) for x in str(CHECK_AT).split(':')[:2])
                dt = (t - t.replace(hour=hh, minute=mm, second=0, microsecond=0)).total_seconds()
                if -15 * 60 <= dt <= 25 * 60: ev = 10            # проверка «всё ли пришло» не съезжает
        except Exception:
            # намеренно: если уточнение окна CHECK_AT недоступно, сохраняем дневной или ночной интервал ev.
            pass
    return ev


def lane_due(name, t=None):
    """пора ли запускать участок: прошло ≥ интервала (с запасом 90 с на неровный cron) от прошлого запуска"""
    ev = lane_every(name, t)
    if ev <= 10: return True
    try: s = jload('lane_%s.json' % name, None) or {}
    except Exception: return True
    # 30.10.2026, пользователь: «Сейчас всё проверь и обнови» — code/lane_go.json {"участок": "ГГГГ-ММ-ДДTЧЧ:ММ"} (приходит пакетом):
    # участок запускается вне очереди один раз — если последний запуск был раньше этого времени (режим экономии не мешает разовому прогону)
    try:
        with open(os.path.join(CODE, 'lane_go.json'), encoding='utf-8') as _cg1_file_10:
            go = json.load(_cg1_file_10)
        g = str((go or {}).get(name) or '')
        if g and str(s.get('t') or '') < g <= (t or now()).strftime('%Y-%m-%dT%H:%M'): return True
    except Exception:
        # намеренно: если разовое указание lane_go недоступно, ниже применяется обычный интервал участка.
        pass
    ts = s.get('ts')
    if not ts:
        try: ts = datetime.datetime.strptime(s['t'], '%Y-%m-%dT%H:%M').replace(tzinfo=MSK).timestamp()
        except Exception: return True
    return time.time() - float(ts) >= ev * 60 - 90


def lanes_status():
    out = {}
    for n, _, _ in LANES:
        s = jload('lane_%s.json' % n, None)
        if s: out[n] = {k: s.get(k) for k in ('t', 'secs', 'state', 'err', 'detail', 'cpu', 'every', 'cpu_day')}
    return out


def _block_bad(v):
    """30.10.2026 аудит P12: блок участка сообщил об ошибке (state «ошибка…»)"""
    return isinstance(v, dict) and str(v.get('state') or '').startswith('ошибка')


def _lane_alerts(name, st, prev):
    """30.10.2026 аудит P12: счётчик сбоев подряд — участка и каждого блока; на LANE_FAILS-м — оповещение владельцу"""
    st['fails'] = 0 if st['state'] == 'ok' else int(prev.get('fails') or 0) + 1
    if st['fails'] >= LANE_FAILS:
        alert('lane:' + name, 'Фабрика: участок робота «%s» не работает %d прогонов подряд: %s%s\nОстальные участки работают. Журнал — ~/.fabrika_live/log/live.log.' % (
            name, st['fails'], st['state'], (' — ' + st['err']) if st.get('err') else ''))
    pb = prev.get('bfails') if isinstance(prev.get('bfails'), dict) else {}
    bf = {}
    for k, v in (st.get('_res') or {}).items():
        if not _block_bad(v): continue
        bf[k] = int(pb.get(k) or 0) + 1
        if bf[k] >= LANE_FAILS:
            alert('block:%s:%s' % (name, k), 'Фабрика: участок «%s», блок «%s» — ошибка %d прогонов подряд: %s' % (
                name, k, bf[k], (str(v.get('state')) + ' ' + str(v.get('err') or ''))[:300]))
    if st['state'] != 'ok': bf = pb                         # участок упал целиком — счётчики блоков не трогаем
    st['bfails'] = bf


def run_lane(name):
    fn, budget = next(((f, b) for n, f, b in LANES if n == name), (None, 0))
    if not fn: log('  ! нет такого участка:', name); return None
    # 15.11.2026 CodeQL py/file-not-closed: замок участка — в with (держится до конца участка, закрывается и при ошибке)
    with open(os.path.join(L, 'lane_%s.lock' % name), 'w') as lk:
        try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError: return None                        # прошлый запуск этого участка ещё идёт — остальным не мешает
        return _run_lane(name, fn, budget)


def _run_lane(name, fn, budget):
    t0 = time.time(); st = {'t': iso(now()), 'ts': round(t0, 1), 'state': 'идёт', 'pid': os.getpid()}
    c0 = (0, 0, 0, 0) if '--lane' in sys.argv else os.times()      # отдельный процесс участка — с запуска Python (импорты тоже нагрузка)
    prev = jload('lane_%s.json' % name, {}) or {}
    jsave('lane_%s.json' % name, dict(prev, t=st['t'], ts=st['ts'], state='идёт', pid=os.getpid()))
    def _alarm(sig, frm): raise LaneTimeout()
    signal.signal(signal.SIGALRM, _alarm); signal.alarm(budget)
    res = {}
    try:
        res = fn() or {}; st.update(res); st['state'] = 'ok'
        # 29.10.2026: краткое состояние каждого блока участка — для st/hs.bin (видно, какой блок что сделал, без больших данных)
        st['detail'] = {k: ({kk: (str(v.get(kk))[:120] if v.get(kk) is not None else None) for kk in ('state', 'err', 't') if kk in v} if isinstance(v, dict) else str(v)[:120]) for k, v in res.items()}
    except LaneTimeout:
        st['state'] = 'прервано: дольше %d с' % budget; log('  ! участок', name, 'прерван по времени (%d с)' % budget)
    except Exception as e:
        import traceback
        st['state'] = 'ошибка'; st['err'] = (str(e)[:160] or e.__class__.__name__); log('  ! участок', name, traceback.format_exc()[-600:])
    finally:
        signal.alarm(0)
    st['secs'] = int(time.time() - t0)
    try:                                                    # 30.10.2026 режим экономии: процессорное время участка (сам + дочерние процессы)
        c1 = os.times()
        cpu = round((c1[0] - c0[0]) + (c1[1] - c0[1]) + (c1[2] - c0[2]) + (c1[3] - c0[3]), 2)
        st['cpu'] = cpu; st['every'] = lane_every(name)
        cd = dict(prev.get('cpu_day') or {}) if isinstance(prev.get('cpu_day'), dict) else {}
        d = now().date().isoformat(); x = cd.get(d) if isinstance(cd.get(d), list) else [0, 0]
        cd[d] = [round(float(x[0]) + cpu, 1), int(x[1]) + 1]
        st['cpu_day'] = {k: cd[k] for k in sorted(cd)[-8:]}
    except Exception as e: log('  ! счётчик процессора:', e.__class__.__name__, e)
    try:
        st['_res'] = res; _lane_alerts(name, st, prev)
    except Exception as e: log('  ! оповещение об участке:', e.__class__.__name__, e)
    st.pop('_res', None)
    jsave('lane_%s.json' % name, st)
    if name in ('reports', 'history', 'docs', 'ozon') and os.path.exists(os.path.join(CODE, 'k_check.txt')):
        try:                                                # 04.11.2026: файл сверки для Claude → Диск 1c@ «Фабрика — портал/Сверка» (только если изменился)
            import sverka as SV
            SV.flush(L, CODE, STATE, jload('recv.json', [], peek=True) or [], log)
        except Exception as e: log('  ! сверка:', e.__class__.__name__, e)
    try:
        import mail_q as MQ
        publish('hs.bin', {'v': 1, 't': iso(now()), 'lanes': lanes_status(), 'mail_q': MQ.state()})
    except Exception as e: log('  ! hs.bin:', e.__class__.__name__, e)
    try: alert_flush()                                     # 30.10.2026 аудит P12: накопленное за ночь — после 08:00
    except Exception as e: log('  ! оповещения за ночь:', e.__class__.__name__, e)
    return st


def lanes_watch():
    """30.10.2026 аудит P12: участок упал, не дописав состояние (падение при импорте, нехватка памяти, kill), или давно не запускался —
    раздатчик (main) отмечает это как сбой и после LANE_FAILS подряд сообщает владельцу"""
    out = {}
    mt = jload('main.json', {}) or {}
    cron_ok = time.time() - float(mt.get('ts') or 0) < 900   # прошлый раздатчик был недавно (иначе стоял сам cron/хостинг — не про участки)
    jsave('main.json', {'ts': time.time(), 't': iso(now())})
    for n, _, budget in LANES:
        s = jload('lane_%s.json' % n, None)
        if not isinstance(s, dict) or not s.get('t'): continue
        if s.get('state') == 'идёт':
            lk = open(os.path.join(L, 'lane_%s.lock' % n), 'a+')
            try:
                try: fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError: continue                    # работает — его дело (предел времени у него свой)
                s = jload('lane_%s.json' % n, None) or {}   # пока брали замок, участок мог успеть закончить
                if s.get('state') != 'идёт': continue
                s['state'] = 'упал: нет записи о завершении (pid %s)' % s.get('pid'); s['fails'] = int(s.get('fails') or 0) + 1
                jsave('lane_%s.json' % n, s); out[n] = s['state']
                log('  ! участок', n, s['state'])
                if s['fails'] >= LANE_FAILS:
                    alert('lane:' + n, 'Фабрика: участок робота «%s» падает, не завершившись (%d раз подряд) — см. ~/.fabrika_live/log/lanes.err.' % (n, s['fails']))
            finally: lk.close()
            continue
        try: age = time.time() - datetime.datetime.strptime(s['t'], '%Y-%m-%dT%H:%M').replace(tzinfo=MSK).timestamp()
        except (TypeError, ValueError): continue
        if cron_ok and age > max(budget, 600, lane_every(n) * 60) + 1800:     # 30.10.2026 режим экономии: часовым участкам — по их интервалу
            out[n] = 'не запускался %d мин' % (age // 60)
            alert('lane_stale:' + n, 'Фабрика: участок робота «%s» не запускался %d мин (последний запуск %s МСК). Возможно, участок падает при запуске '
                  'или его держит старый процесс — см. ~/.fabrika_live/log/lanes.err.' % (n, age // 60, s['t'][11:16]))
    return out


def old_run_busy():
    """старый прогон (до 29.10, один процесс на всё) ещё держит run.lock — участок «mail» не запускать, чтобы письма не ушли дважды"""
    try:
        lk = open(os.path.join(L, 'run.lock'), 'w')
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB); fcntl.flock(lk, fcntl.LOCK_UN); lk.close(); return False
    except OSError: return True


DISK_ERR = (28, 122)                                       # ENOSPC, EDQUOT («Disk quota exceeded» — квота тарифа reg.ru)


def emergency_free():
    """05.12.2026 (04.12 23:30 квота кончилась — робот встал на 17 часов, ни одной тревоги): аварийно освободить место тем, что точно не нужно:
    пакеты и части загрузок старше 6 ч, обрывки *.tmp старше часа, копии отката кроме последней, повёрнутые логи, старые файлы портала b/
    (по спискам b_keep, как при выпуске) → освобождено байт."""
    import shutil
    t = time.time(); fr = 0
    def rm(p):
        nonlocal fr
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                for r, _, fs in os.walk(p):
                    for f in fs:
                        try: fr += os.path.getsize(os.path.join(r, f))
                        except OSError: pass
                shutil.rmtree(p, ignore_errors=True)
            else: fr += os.path.getsize(p); os.remove(p)
        except OSError: pass
    for d, age, test in ((os.path.join(L, 'inbox'), 6 * 3600, lambda n: True), (os.path.join(L, 'inbox_up'), 6 * 3600, lambda n: True),
                         (STATE, 3600, lambda n: n.endswith('.tmp')), (CODE, 3600, lambda n: n.endswith('.tmp')),
                         (os.path.join(SITE, 'st'), 3600, lambda n: n.endswith('.tmp')), (os.path.join(SITE, 'st', 'z'), 3600, lambda n: n.endswith('.tmp')),
                         (os.path.join(SITE, 'st', 'f'), 3600, lambda n: n.endswith('.tmp')), (os.path.join(SITE, 'b'), 3600, lambda n: n.endswith('.tmp')),
                         (LOGD, 0, lambda n: n.endswith(('.1', '.2', '.old')))):
        try: ents = list(os.scandir(d))
        except OSError: continue
        for e in ents:
            try:
                if test(e.name) and e.is_file(follow_symlinks=False) and t - e.stat().st_mtime > age: rm(e.path)
            except OSError: pass
    bak = os.path.join(L, 'deploy_bak')
    try:
        for n in sorted(os.listdir(bak), key=lambda n: os.path.getmtime(os.path.join(bak, n)))[:-1]: rm(os.path.join(bak, n))
    except OSError: pass
    try:
        import deploy as _DP
        if os.path.exists(os.path.join(L, 'code', 'b_keep.txt')): fr += _DP.gc_blobs(L, SITE, lambda *a: None)[1] * 1000000
    except Exception: pass
    return fr


def disk_guard():
    """Каждый запуск cron: пробная запись 256 КБ. Не пишется (полный диск/квота) — аварийная очистка и тревога владельцу в MAX
    (раз в час, без журнала — журнал на полном диске не пишется) → None, если места хватает, иначе текст."""
    probe = os.path.join(STATE, '.wprobe')
    try:
        with open(probe, 'wb') as f: f.write(b'\0' * 262144); f.flush(); os.fsync(f.fileno())
        os.remove(probe); return None
    except OSError as e:
        try: os.remove(probe)
        except OSError: pass
        if e.errno not in DISK_ERR: return None
    fr = emergency_free()
    try:
        with open(probe, 'wb') as f: f.write(b'\0' * 262144)
        os.remove(probe); ok = True
    except OSError: ok = False
    txt = 'Фабрика: на хостинге кончилось место (квота). Робот сам освободил %.0f МБ — %s.' % (fr / 1e6, 'работаю дальше' if ok else 'НЕ ХВАТАЕТ, нужна чистка в панели')
    if now().minute < 10:                                  # раз в час (журнала дублей на полном диске нет)
        try: max_send(txt)
        except Exception: pass
    log(txt)
    return txt


def main():
    if '--lane' in sys.argv: return run_lane(sys.argv[sys.argv.index('--lane') + 1])
    if '--seq' in sys.argv:                                # запасной режим: все участки по очереди в одном процессе
        for n, _, _ in LANES: run_lane(n)
        return None
    cl = os.path.join(LOGD, 'cron.log')
    if os.path.exists(cl) and os.path.getsize(cl) > 2000000: os.replace(cl, cl + '.1')
    busy = old_run_busy()
    ef = os.path.join(LOGD, 'lanes.err')
    if os.path.exists(ef) and os.path.getsize(ef) > 1000000: os.replace(ef, ef + '.1')
    try: disk_guard()                                      # 05.12.2026: полный диск — самоочистка и тревога до любых участков
    except Exception as e: log('  ! проверка места:', e.__class__.__name__, e)
    try: lanes_watch()                                     # 30.10.2026 аудит P12: упавшие и давно не запускавшиеся участки
    except Exception as e: log('  ! проверка участков:', e.__class__.__name__, e)
    started = []
    for n, _, _ in LANES:
        if n == 'mail' and busy: log('участок mail пропущен: старый прогон ещё идёт'); continue
        if '--rebuild' not in sys.argv and '--all' not in sys.argv:            # 30.10.2026 режим экономии: не время — пропуск (без записи в журнал)
            try:
                if not lane_due(n): continue
            except Exception as e: log('  ! интервал участка', n, e.__class__.__name__, e)
        try:
            with open(ef, 'ab') as err:
                subprocess.Popen([sys.executable, os.path.abspath(__file__), '--lane', n] + (['--rebuild'] if '--rebuild' in sys.argv else []),
                                 cwd=CODE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err, start_new_session=True, close_fds=True)
            started.append(n)
        except Exception as e: log('  ! участок', n, 'не запустился:', e.__class__.__name__, e)
    return started


if __name__ == '__main__':
    main()
