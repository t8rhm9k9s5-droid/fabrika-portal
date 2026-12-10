# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — архив отчётов из ящика user4@example.org (Mail.ru), 27.10.2026.
Пользователь: «по почтовому боту — пусть переберёт особенно папки экономика и производство и ОМТС, там много отчётов, их можно собрать
и систематизировать, период с 1 августа, чтобы собрать статистику».

Запуск — из live.py после помощника itm.py (cron хостинга), без Claude; за один запуск — не дольше ~2 минут, дальше — в следующий.
 • Папки открываются ТОЛЬКО для чтения (EXAMINE, BODY.PEEK): ничего не помечается, не удаляется и не перемещается.
 • Каждое письмо с 01.08.2026 → строка реестра state/arch_index.jsonl: папка, дата, отправитель, тема, вложения (имя, размер, sha256).
 • Вложения-документы (pdf, xls/xlsx, csv, doc/docx, odt/ods, zip/rar/7z, txt, xml) → ~/.fabrika_live/arch/files/<sha>.<расширение>
   (вне сайта, одинаковые файлы — один раз), не больше ARCH_CAP байт всего.
 • Известные отчёты (выпуск, ведомость, гальваника, склад, ПКС — те же правила, что у помощника) → ingest() из live.py: история на сайте.
Сотрудник2 письма в этих папках архив тоже подбирает (по UID после последнего)."""
import datetime, shutil, email, email.header, email.policy, email.utils, hashlib, imaplib, json, os, re, ssl, time
def _rd(p, mode='r', **kw):   # 14.11.2026: CodeQL py/file-not-closed — файл читается и сразу закрывается
    with open(p, mode, **kw) as _f: return _f.read()
import itm as IT

SINCE = datetime.date(2026, 8, 1)
FOLDERS = re.compile(r'^(экономика|производство|омтс)$', re.I)
DOC_EXT = ('.pdf', '.xls', '.xlsx', '.xlsm', '.xlsb', '.csv', '.doc', '.docx', '.odt', '.ods', '.zip', '.rar', '.7z', '.txt', '.xml', '.rtf')
ARCH_CAP = 3 * 1024 ** 3
MAX_MSG = 30 * 1024 * 1024
# 03.11.2026 ~21:00, Т. В.: «Отчёты из ящика 1c@ не забраны». Письмо ПЭО «11_Гальваника НОЯБРЬ 2026» (03.11 08:51, без вложения: «выпуск …
# за 02.11.2026 в 1С отсутствуют») ящик 1c@ прошёл раньше, чем робот научился читать такие письма (live.galv_none, 03.11) — за 02.11 гальваника
# числилась «не пришла». Ящик Gmail (1c@): письма по этим запросам, которые уже пройдены, один раз ставятся на повторный разбор (как при сбое
# разбора, fs['retry']): строка архива не задваивается, recv — тоже (повтор того же письма ничего не добавляет). Сотрудник2 запрос — новая версия.
# 04.11.2026: Gmail режет «11_Гальваника» как одно слово — запрос subject:Гальваника письмо ПЭО «11_Гальваника НОЯБРЬ 2026» НЕ находил, повтор
#   (REREAD_V=1) прошёл мимо него, за 02.11 «выпуска в 1С нет» не легло. Теперь — по отправителю; лишние письма ПЭО отсекает itm.report_like
#   (нужно «гальваник» в теме/имени файла — подстрокой, «11_Гальваника» подходит). Новая версия — повтор ещё раз.
REREAD_V = 3   # 23.11.2026: «Продажи в течение месяца» (окно 1С с 20.11) — робот их не разбирал (sales_day.parse_roll), разобрать один раз
REREAD = ['subject:"Продажи в течение месяца" after:2026/11/19']
# было (REREAD_V = 2): REREAD = ['from:(user22@example.org OR user21@example.org) after:2026/11/01']


def _ext(n):
    e = os.path.splitext(n.lower())[1]
    return e if re.match(r'^\.[a-z0-9]{1,5}$', e) else ''


# 12.11.2026, Т. В.: «файлы сами у себя не собирал и не мусорил… максимум 2–3 дня, дальше удаляются с хостинга роботом».
# Реестр (state/arch_index.jsonl: дата, от кого, тема, вложения) остаётся навсегда; сами вложения в arch/files — KEEP_DAYS дня.
# Не трогаются: KEEP_LAST последних писем каждой рассылки (отправитель + тема без чисел и месяцев) — по ним портал показывает
# «последний отчёт». Разобранное уже лежит в кэшах модулей (omts_cache2/omts_hist_cache, ytd_cache…), поэтому старый файл не нужен.
# Первые сутки — только подсчёт (PRUNE_DRY): что удалилось бы; удаление включается после проверки.
KEEP_DAYS = 3
SVC_FROM = {'user10@example.org': 'Сторожевая служба (Сотрудник19 С. В.)', 'user39@example.org': 'Видеонаблюдение (регистраторы Dahua)'}
CCTV_LABEL, DONE_LABEL = 'Видеонаблюдение', 'Учтено на портале'   # 19.11.2026: ярлыки ящика 1c@ (созданы вручную)


def _file_1c(M, raw, mv, log):
    """19.11.2026, Т. В.: разобранное из «Входящих» 1c@ — в свою папку, прочитанным. Сбой — не страшно: письмо уже в реестре, повторим в следующий проход."""
    n = 0
    try:
        typ, _ = M.select('"%s"' % raw, readonly=False)
        if typ != 'OK': return 0
        for u, lab in mv:
            try:
                M.uid('STORE', str(u), '+FLAGS', '(\\Seen)')
                typ, _ = _move(M, u, '"%s"' % IT.utf7_encode(lab))      # 19.11.2026: Gmail — MOVE в ярлык = из «Входящих» в папку (снять \\Inbox при выбранной INBOX нельзя)
                if typ != 'OK':                                         # 28.11.2026 (№137): не перенеслось — в счёт не идёт; остаток подберёт tidy_1c
                    M.uid('STORE', str(u), '+X-GM-LABELS', '("%s")' % IT.utf7_encode(lab)); continue
                n += 1
            except Exception as e: log('  ! 1c@: не перенёс письмо', u, lab, e.__class__.__name__)
    except Exception as e: log('  ! 1c@: перенос писем по папкам', e.__class__.__name__, e)
    return n


MTS_FROM = 'user45@example.org'   # 20.11.2026: детализации МТС (mts.py берёт .xls из arch/files) — после сохранения вложения в «Учтено на портале»
CCTV_FROM = 'user39@example.org'   # 19.11.2026: письма регистраторов — снимки .jpg тоже в arch/files (cctv.py → портал)   # 13.11.2026, Т. В.: «расходы транспорта и обходы охраны — выводить на портал»


# 28.11.2026, реестр №137 «Робот: раскладывать ящик 1c@ сам после разбора». Почему ящик не разбирался:
#  • _file_1c переносил письмо ОДИН раз — в момент первого разбора; сбой переноса (или письмо, разобранное до 19.11) — навсегда во «Входящих»;
#  • письма с ярлыком «Учтено на портале» / «Не для портала» (их ставит Claude после внесения на портал) из «Входящих» никто не убирал;
#  • itm_sort / itm_tidy раскладывают только itm@ (Mail.ru) и при read=1c выключены — для 1c@ они не работают;
#  • письма камер старше 4 дней в корзину носил Claude руками (вечерний цикл), робот — нет; итога раскладки в status не было.
# tidy_1c — в том же сеансе IMAP, после разбора (run_box). Только перенос по ярлыкам Gmail (MOVE из «Входящих» = снять \\Inbox), без \\Deleted
# и EXPUNGE. Единственное удаление — письма cctv@ в «Видеонаблюдении» старше 4 дней → в корзину Gmail (решение Т. В. 27.11), раз в сутки.
#   1) раз в час «Входящие» (только уже разобранные письма, UID ≤ отметки архива): от cctv@ → «Видеонаблюдение»; отчёт учтён (в реестре
#      есть r) или МТС с сохранённой детализацией → «Учтено на портале» (прочитанными, как _file_1c);
#      ПРОЧИТАННЫЕ письма с ярлыком «Учтено на портале» / «Не для портала» → из «Входящих» в этот ярлык (флаги не меняются);
#      остальное (письма людей, ждущие решения, непрочитанные) — не трогается;
#   2) раз в сутки «Видеонаблюдение»: от cctv@ (адрес точно), дата письма старше 4 суток и письмо есть в реестре → в корзину (папка с флагом \\Trash).
# Режим — code/mail_cfg.json → "tidy_1c": "off" (выключено) | "plan" (только подсчёт) | иначе — работает.
NOPORTAL_LABEL = 'Не для портала'
HAND_LABELS = (DONE_LABEL, NOPORTAL_LABEL)
# 28.11.2026 (проверка плана tidy_1c на живом ящике): письмо «Re: ИНДОРС» (Сотрудник4, 26.11, открытый вопрос) — прочитано, с ярлыками
#   «Учтено на портале» И «Портал: в работе»; раскладка унесла бы его из «Входящих». Не трогаются (считаются «ждут»):
#   ярлык «Портал: в работе» (данные ещё вносятся), звёздочка (\\Flagged). Отчёт-ответ человека («Re:/Ответ:» не от рассылки 1С/МТС)
#   прочитанным и в «Учтено» робот сам не кладёт — в ответе может быть вопрос; такое письмо разбирает Claude (ярлык руками).
HOLD_LABELS = ('Портал: в работе',)
AUTO_FROM = ('user2@example.org', 'user45@example.org')
# 29.11.2026 (агент pochta, хвост «Почему ящик 1c@ не разобран»): на 29.11 во «Входящих» 80 писем, из них 38 — ПРОЧИТАННЫЕ с ярлыком
#   «Служебные» (их разобрал Claude 27.11: внёс на портал, ответил, прочитал) и 12 — наши же уведомления FetchMeter (user1@example.org → 1c@).
#   Раскладка их не трогала: убирала только «Учтено на портале» / «Не для портала». Теперь прочитанное с тематическим ярлыком Claude
#   (FILED_LABELS) уходит из «Входящих» в этот ярлык (флаги не меняются), прочитанные FetchMeter — в «Не для портала».
#   Непрочитанное, «Портал: в работе» и звёздочка — по-прежнему не трогаются.
FILED_LABELS = ('Служебные', 'Коммерческий отдел', 'Поручения', '1С — отчёты')
SELF_FROM = 'user1@example.org'
_SELF_NOTE = re.compile(r'^\s*FetchMeter\b', re.I)
_REPLY = re.compile(r'^\s*(?:re|aw|ответ|отв)\s*(?:\[\d+\])?\s*:', re.I)


def _auto_done(frm, subj):
    """учтённый роботом отчёт можно сделать прочитанным и убрать в «Учтено»: рассылка (1С, МТС) или не ответ человека"""
    return (frm or '').lower() in AUTO_FROM or not _REPLY.match(subj or '')
TIDY_EVERY, TIDY_CAP, TIDY_BUDGET = 600, 300, 25   # 09.12.2026, Т. В.: «опять с утра засыпается» — «Входящие» 1c@ разбираются раз в 10 минут (было раз в час)
TRASH_DAYS, TRASH_CAP = 4, 500
MTS_TRASH_DAYS = 3   # 09.12.2026, Т. В.: детализации МТС — данные разобраны на портал, письма ценности не имеют: «до 3 суток и на помойку»
_HDR = 'BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE MESSAGE-ID)]'


def _move(M, u, box):
    """UID MOVE (RFC 6851). imaplib Python 3.6 до 3.6.7 не знает MOVE в uid() → команда напрямую (как itm_rules.uid_move)"""
    try: return M.uid('MOVE', str(u), box)
    except imaplib.IMAP4.error as e:
        if 'unknown' not in str(e).lower(): raise
        return M._simple_command('UID', 'MOVE', str(u), box)


def _mid(msg, frm, subj, t):
    """ключ письма в реестре arch_index.jsonl (тот же, что у строки run_box)"""
    return hashlib.sha256(str(msg['Message-ID'] or (frm + subj + t)).encode('utf-8')).hexdigest()[:16]


def _head(x):
    """ответ FETCH (кортеж) → (uid, флаги, ярлыки Gmail, дата письма (эпоха) или None, mid, отправитель, тема)"""
    meta = x[0].decode('utf-8', 'replace') if isinstance(x[0], bytes) else str(x[0])
    mu = re.search(r'UID (\d+)', meta)
    fl = (re.search(r'FLAGS \(([^)]*)\)', meta) or [0, ''])[1]
    idate = None
    try:
        tt = imaplib.Internaldate2tuple(meta.encode('utf-8'))
        if tt: idate = time.mktime(tt)
    except Exception: pass  # нет даты — письмо не удаляется
    msg = email.message_from_bytes(x[1] or b'', policy=email.policy.default)
    _n, frm = IT.addr(msg['From']); subj = IT.clean(msg['Subject']).strip()
    try: t = email.utils.parsedate_to_datetime(msg['Date']).astimezone(IT.MSK).strftime('%Y-%m-%dT%H:%M')
    except Exception: t = ''
    return (int(mu.group(1)) if mu else None), fl, _labels(meta), idate, _mid(msg, frm, subj, t), frm, subj


def _labels(meta):
    """X-GM-LABELS (…) → множество имён ярлыков (раскодированы из modified UTF-7)"""
    i = meta.find('X-GM-LABELS (')
    if i < 0: return set()
    i += len('X-GM-LABELS ('); out = []
    while i < len(meta) and meta[i] != ')':
        c = meta[i]
        if c == ' ': i += 1; continue
        if c == '"':
            j, buf = i + 1, ''
            while j < len(meta) and meta[j] != '"':
                if meta[j] == '\\' and j + 1 < len(meta): j += 1
                buf += meta[j]; j += 1
            out.append(buf); i = j + 1; continue
        j = i
        while j < len(meta) and meta[j] not in ' )': j += 1
        out.append(meta[i:j]); i = j
    return set(IT.utf7_decode(x) for x in out)


def _fetch(M, uids, what):
    for i in range(0, len(uids), 100):
        typ, d = M.uid('FETCH', ','.join(str(u) for u in uids[i:i + 100]), what)
        for x in (d or []) if typ == 'OK' else []:
            if isinstance(x, tuple): yield x


def _tidy_mode(path=None):
    """28.11.2026: включается только явным "tidy_1c": "on"; нет файла / ключа / опечатка — выключено (раньше — работало)"""
    p = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mail_cfg.json')
    try: v = str((json.loads(_rd(p, encoding='utf-8')) or {}).get('tidy_1c') or '').strip().lower()
    except Exception: v = ''
    return v if v in ('on', 'plan') else 'off'


def _idx_scan(L, ts):
    """реестр писем → ts['rep'] (mid учтённых: отчёт разобран / МТС сохранена), ts['cam'] (mid писем камер); читается с прошлого места"""
    p = os.path.join(L, 'state', 'arch_index.jsonl')
    rep, cam = list(ts.get('rep') or []), list(ts.get('cam') or [])
    try: size = os.path.getsize(p)
    except Exception: return set(rep), set(cam)
    f, off, ts['gen'] = idx_open(L, ts.get('off'), ts.get('gen'))     # 10.12.2026: позиция — с учётом обрезки строк камер
    size = os.fstat(f.fileno()).st_size
    if off > size: off, rep, cam = 0, [], []                       # реестр пересоздан — с начала
    with f:
        f.seek(off)
        for ln in f:
            if not ln.endswith(b'\n'): break                          # строка дописывается — в следующий раз
            off += len(ln)
            try: r = json.loads(ln.decode('utf-8'))
            except Exception: continue
            fr, mid = str(r.get('fr') or ''), r.get('mid')
            if not mid: continue
            if r.get('r') or (fr == MTS_FROM and any(a.get('p') for a in r.get('a') or [])): rep.append(mid)
            if fr == CCTV_FROM: cam.append(mid)
    ts['off'], ts['rep'], ts['cam'] = off, rep[-40000:], cam[-40000:]
    return set(ts['rep']), set(ts['cam'])


# 10.12.2026, Т. В. (опрос): строки писем камер (cctv@) в реестре arch_index.jsonl — 30 дней, остальные — навсегда.
#   Три участка читают реестр с запомненной позиции (tidy_1c.json 'off', sales_day_bf.json и rep_1c_bf.json 'pos'). Поэтому:
#   — вырезаются только строки камер ДО самой ранней из трёх позиций → все позиции сдвигаются на одно и то же число байт;
#   — сдвиг записан в state/arch_index_gen.json по «поколениям» (gen → байт, inode нового файла); читатель хранит рядом с позицией gen
#     и при чтении вычитает сдвиги поколений новее своего (idx_pos) — даже если сохранил позицию уже после обрезки;
#   — общий замок state/arch_index.lock: дописывание и открытие на чтение — общий (SH), обрезка — исключительный (EX, без ожидания).
CAM_KEEP_DAYS = 30
COMPACT_ON = True


def idx_lock(L, ex=False, nb=False):
    import fcntl
    fh = open(os.path.join(L, 'state', 'arch_index.lock'), 'a')
    try: fcntl.flock(fh, (fcntl.LOCK_EX if ex else fcntl.LOCK_SH) | (fcntl.LOCK_NB if nb else 0))
    except OSError: fh.close(); return None
    return fh


def idx_gen(L):
    """{'gen': n, 'sh': {gen: байт}, 'ino': {gen: inode}}; поколение, чей файл так и не встал (обрыв до замены), не считается"""
    p = os.path.join(L, 'state', 'arch_index_gen.json')
    try:
        with open(p, encoding='utf-8') as f: g = json.load(f)
    except Exception: g = {}
    g = {'gen': int(g.get('gen') or 0), 'sh': dict(g.get('sh') or {}), 'ino': dict(g.get('ino') or {}), 'top': int(g.get('top') or g.get('gen') or 0)}
    if g['gen']:
        try: cur = os.stat(os.path.join(L, 'state', 'arch_index.jsonl')).st_ino
        except OSError: cur = None
        if g['ino'].get(str(g['gen'])) not in (None, cur):
            g['sh'].pop(str(g['gen']), None); g['ino'].pop(str(g['gen']), None); g['gen'] -= 1
    return g


def idx_pos(L, pos, gen):
    """позиция, сохранённая для поколения gen (None — запись до первой обрезки = поколение 0) → (позиция в текущем файле, текущее поколение)"""
    g = idx_gen(L); cur = g['gen']
    gen = 0 if gen is None else int(gen)                                   # запись без поколения — до первой обрезки (поколение 0)
    pos = int(pos or 0)
    for k in range(gen + 1, cur + 1): pos -= int(g['sh'].get(str(k)) or 0)
    return max(0, pos), cur


def idx_open(L, pos, gen):
    """под общим замком: пересчитать позицию и открыть реестр (обрезка не встанет между ними) → (файл 'rb', позиция, поколение)"""
    lk = idx_lock(L)
    try:
        pos, g = idx_pos(L, pos, gen)
        f = open(os.path.join(L, 'state', 'arch_index.jsonl'), 'rb')
    finally:
        if lk: lk.close()
    return f, pos, g


READERS = (('tidy_1c.json', 'off'), ('sales_day_bf.json', 'pos'), ('rep_1c_bf.json', 'pos'))


def compact_cams(L, log, jload, jsave, now=None, force=False):
    """раз в сутки ночью (00:00–06:00 МСК): строки писем камер старше CAM_KEEP_DAYS — из реестра (только до самой ранней позиции читателей)"""
    if not COMPACT_ON: return None
    t = now or (datetime.datetime.utcnow() + datetime.timedelta(hours=3))
    st = jload('arch_compact.json', {}) or {}
    today = t.strftime('%Y-%m-%d')
    if not force and (t.hour >= 6 or st.get('day') == today): return None
    idx = os.path.join(L, 'state', 'arch_index.jsonl')
    if not os.path.exists(idx): return None
    lk = idx_lock(L, ex=True, nb=True)
    if lk is None: return {'state': 'занято — в следующий прогон'}
    try:
        g = idx_gen(L); poss = []
        for fn, key in READERS:
            v = jload(fn, None)
            if not isinstance(v, dict) or key not in v: poss.append(0); continue      # читателя нет — ничего не вырезаем перед ним
            poss.append(idx_pos(L, v.get(key), v.get('gen'))[0])
        # 10.12.2026 (рецензия): копия реестра пишется рядом — места должно хватать с запасом, иначе не начинаем (диск хостинга уже кончался 04.12)
        _need = os.path.getsize(idx) + 200 * 1048576
        if shutil.disk_usage(os.path.dirname(idx)).free < _need: return {'state': 'мало места для обрезки — пропущено'}
        minpos = min(poss); edge = (t - datetime.timedelta(days=CAM_KEEP_DAYS)).strftime('%Y-%m-%dT%H:%M')
        tmp = idx + '.compact.tmp'; cut = n = 0; off = 0
        with open(idx, 'rb') as src, open(tmp, 'wb') as dst:
            while off < minpos:
                ln = src.readline()
                if not ln or not ln.endswith(b'\n'): break
                if off + len(ln) > minpos: src.seek(off); break                      # позиция внутри строки — дальше не трогаем
                off += len(ln)
                if CCTV_FROM.encode() in ln:
                    try: r = json.loads(ln.decode('utf-8'))
                    except Exception: r = None
                    if isinstance(r, dict) and (r.get('fr') or '').lower() == CCTV_FROM and (r.get('t') or '') < edge:
                        cut += len(ln); n += 1; continue
                dst.write(ln)
            src.seek(off)
            while True:
                b = src.read(1 << 20)
                if not b: break
                dst.write(b)
            dst.flush(); os.fsync(dst.fileno())
        if not cut:
            os.remove(tmp); res = {'state': 'нечего вырезать', 'n': 0}
        else:
            # 10.12.2026 (рецензия): номер поколения не повторяется (top) — после обрыва между записью поколения и заменой файла читатель
            #   мог сохранить позицию с несостоявшимся номером; повтори его новая обрезка — её сдвиг этому читателю не вычелся бы (пропуск строк).
            ng = max(g['gen'], g['top']) + 1; g['gen'] = ng; g['top'] = ng; g['sh'][str(ng)] = cut; g['ino'][str(ng)] = os.stat(tmp).st_ino
            gp = os.path.join(L, 'state', 'arch_index_gen.json')
            with open(gp + '.tmp', 'w', encoding='utf-8') as f: json.dump(g, f); f.flush(); os.fsync(f.fileno())
            os.replace(gp + '.tmp', gp)                                               # сначала поколение (с inode нового файла), потом файл
            os.replace(tmp, idx)
            res = {'state': 'ok', 'n': n, 'mb': round(cut / 1048576, 1), 'gen': ng}
        log('реестр писем: строк камер старше %d дней удалено %d (%.1f МБ)' % (CAM_KEEP_DAYS, n, cut / 1048576))
        jsave('arch_compact.json', dict(res, day=today, t=t.strftime('%Y-%m-%dT%H:%M')))
        return res
    finally:
        try: os.remove(idx + '.compact.tmp')
        except OSError: pass
        lk.close()


def tidy_1c(M, all_fl, inbox_raw, inbox_last, L, jload, jsave, log, budget=TIDY_BUDGET, now=None, md=None):
    """→ итог для status: {'t', 'mode', 'moved': {ярлык: n}, 'left', 'wait', 'trash': {...}, 'err'} (только числа — без тем и адресов)"""
    md = md or _tidy_mode()
    now = now or time.time()
    res = {'t': IT._now().strftime('%Y-%m-%dT%H:%M'), 'mode': md, 'moved': {}, 'err': []}
    if md == 'off': return res
    t0 = time.time()
    ts = jload('tidy_1c.json', {}) or {}
    rep, cam = _idx_scan(L, ts)
    names = {name: raw for raw, name, flags in all_fl or []}
    # 1) «Входящие»: раз в час (или продолжить прошлый проход)
    if inbox_last and (now - float(ts.get('sweep_ts') or 0) >= TIDY_EVERY or ts.get('cur')):
        typ, _ = M.select('"%s"' % inbox_raw, readonly=(md != 'on'))
        if typ == 'OK':
            cur = int(ts.get('cur') or 0)
            typ, d = M.uid('SEARCH', None, 'UID', '%d:%d' % (cur + 1, int(inbox_last)))
            uids = sorted(int(u) for u in (d[0] or b'').split() if cur < int(u) <= int(inbox_last)) if typ == 'OK' else []
            left = int(ts.get('left_run') or 0) if cur else 0
            wait = int(ts.get('wait_run') or 0) if cur else 0
            mv_run = dict(ts.get('moved_run') or {}) if cur else {}
            done_all, n = True, 0
            for x in _fetch(M, uids, '(FLAGS X-GM-LABELS %s)' % _HDR):
                u, fl, labs, _d, mid, frm, subj = _head(x)
                if u is None: continue
                if time.time() - t0 > budget or n >= TIDY_CAP: done_all = False; break
                seen = '\\Seen' in fl
                lab, mark = None, False
                if frm == CCTV_FROM: lab, mark = CCTV_LABEL, True              # разобрано роботом (камеры)
                elif any(h in labs for h in HOLD_LABELS) or '\\flagged' in fl.lower(): wait += 1   # 28.11: «Портал: в работе» / звёздочка — не трогать
                elif mid in rep and _auto_done(frm, subj): lab, mark = DONE_LABEL, True   # отчёт учтён роботом (не ответ человека)
                else:
                    hand = [h for h in HAND_LABELS if h in labs]
                    filed = [h for h in FILED_LABELS if h in labs]            # 29.11.2026 (агент pochta): тематический ярлык Claude
                    if hand and seen: lab = hand[0]                           # учтено / не для портала — решение уже принято
                    elif hand: wait += 1                                      # ярлык есть, но не прочитано — ждёт человека
                    elif filed and seen: lab = filed[0]                       # 29.11.2026: прочитано и разложено Claude по теме — убрать из «Входящих»
                    elif seen and frm == SELF_FROM and _SELF_NOTE.match(subj or ''): lab = NOPORTAL_LABEL   # 29.11.2026: наши уведомления FetchMeter
                    else: left += 1
                if lab and lab not in names:
                    res['err'].append('нет ярлыка ' + lab); lab = None; left += 1
                if lab:
                    n += 1; mv_run[lab] = mv_run.get(lab, 0) + 1
                    if md == 'on':
                        try:
                            if mark and not seen: M.uid('STORE', str(u), '+FLAGS', '(\\Seen)')
                            typ_, _ = _move(M, u, '"%s"' % names[lab])
                            if typ_ == 'OK': res['moved'][lab] = res['moved'].get(lab, 0) + 1
                            else: res['err'].append('MOVE ' + lab)
                        except Exception as e:
                            res['err'].append('MOVE %s: %s' % (lab, e.__class__.__name__)); log('  ! 1c@ раскладка:', u, lab, e.__class__.__name__)
                    else: res['moved'][lab] = res['moved'].get(lab, 0) + 1
                cur = u
            if done_all:             # 28.11.2026: итог последнего полного прохода хранится — в plan его видно в любом прогоне, не только в часовом
                ts.update({'cur': 0, 'sweep_ts': now, 'left': left, 'wait': wait,
                           'last': {'t': res['t'], 'mode': md, 'moved': mv_run, 'left': left, 'wait': wait}})
                for k in ('left_run', 'wait_run', 'moved_run'): ts.pop(k, None)
            else: ts.update({'cur': cur, 'left_run': left, 'wait_run': wait, 'moved_run': mv_run})
        else: res['err'].append('INBOX не открывается')
    res['left'], res['wait'], res['last'] = ts.get('left'), ts.get('wait'), ts.get('last')
    # 2) раз в сутки → корзина Gmail (хранит 30 дней), только письма, разобранные роботом (есть в реестре):
    #    камеры cctv@ в «Видеонаблюдении» старше 4 суток (Т. В. 27.11); детализации МТС в «Учтено на портале» старше 3 суток (Т. В. 09.12)
    today = IT._now().strftime('%Y-%m-%d'); trashed = 0
    if ts.get('trash_day') != today and time.time() - t0 < budget:
        tr = {'day': today, 'n': 0, 'skip': 0, 'mts': 0}
        trash = next((raw for raw, name, flags in all_fl or [] if '\\trash' in (flags or '').lower()), None)
        ok_all = True
        for label, sender, days, known, key in ((CCTV_LABEL, CCTV_FROM, TRASH_DAYS, cam, 'n'), (DONE_LABEL, MTS_FROM, MTS_TRASH_DAYS, rep, 'mts')):
            box = names.get(label)
            if not box or not trash: tr['err'] = 'нет папки «%s» или корзины' % label; ok_all = False; continue
            cut = now - days * 86400
            typ, _ = M.select('"%s"' % box, readonly=(md != 'on'))
            typ, d = M.uid('SEARCH', None, 'FROM', '"%s"' % sender, 'BEFORE', time.strftime('%d-%b-%Y', time.localtime(cut))) if typ == 'OK' else ('NO', [b''])
            uids = sorted(int(u) for u in (d[0] or b'').split()) if typ == 'OK' else []
            full = len(uids) <= TRASH_CAP
            for x in _fetch(M, uids[:TRASH_CAP], '(INTERNALDATE %s)' % _HDR):
                u, _fl, _l, idate, mid, frm, _s = _head(x)
                if time.time() - t0 > budget: full = False; break
                if u is None or frm != sender or not idate or idate >= cut or mid not in known: tr['skip'] += 1; continue
                if md != 'on': tr[key] += 1; continue
                try:
                    typ_, _ = _move(M, u, '"%s"' % trash)                 # MOVE в [Gmail]/Корзина: Gmail хранит 30 дней; EXPUNGE / \\Deleted — нет
                    if typ_ == 'OK': tr[key] += 1
                    else: tr['err'] = 'MOVE в корзину: ' + str(typ_)
                except Exception as e: tr['err'] = 'MOVE в корзину: ' + e.__class__.__name__
            ok_all = ok_all and full
        if ok_all and not tr.get('err'): ts['trash_day'] = today
        ts['trash'] = tr; trashed = tr['n'] + tr['mts']
    res['trash'] = ts.get('trash')
    res['err'] = res['err'][:5]
    jsave('tidy_1c.json', ts)
    if res['moved'] or trashed:
        log('1c@ раскладка:', ', '.join('%s %d' % kv for kv in res['moved'].items()) or '—', '; в корзину (камеры + МТС)', trashed)
    return res
KEEP_LAST = 2
# 28.11.2026 (№421): протоколы переговоров ОМТС часто присылают фото скана с телефона — снимки .jpg/.png из таких писем тоже в arch/files
#   (prot_mail.py выкладывает их в «Документы → Протоколы переговоров»); от 40 КБ — логотипы и картинки подписи мельче; остальные картинки из почты, как и раньше, не сохраняются
PROT_SUBJ = re.compile(r'протокол\w*\s+(переговор|разноглас|согласовани)', re.I)
PRUNE_DRY = False   # 13.11.2026 ~13:45, Т. В. (опрос): «Да, включай» — удаление вложений старше 3 дней включено
_MON = re.compile(r'(январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр)[а-яё]*')


def _skey(r):
    s = re.sub(r'^(?:\s*(?:re|fw|fwd|отв|пересл)\s*:\s*)+', '', (r.get('s') or '').lower())
    s = _MON.sub('M', re.sub(r'\d+', '#', s))
    return (r.get('fr') or '') + '|' + re.sub(r'\s+', ' ', s).strip()


def prune(L, log, jload, jsave, keep_days=KEEP_DAYS):
    """раз в сутки: вложения старше keep_days удаляются (кроме последних писем каждой рассылки); реестр остаётся"""
    st = jload('arch_prune.json', {}) or {}
    today = IT._now().strftime('%Y-%m-%d')
    if st.get('day') == today and st.get('dry') == PRUNE_DRY: return st.get('last')
    root = os.path.join(L, 'arch', 'files'); idx = os.path.join(L, 'state', 'arch_index.jsonl')
    if not os.path.isdir(root): return None
    groups = {}
    if os.path.exists(idx):
        _fi = open(idx, encoding='utf-8')               # 10.12.2026 аудит: построчно — реестр растёт, весь файл в память не грузим
        for ln in _fi:
            try: r = json.loads(ln)
            except Exception: continue
            ks = [a['sha'] + _ext(a.get('n') or '') for a in r.get('a') or [] if a.get('sha')]
            if ks: groups.setdefault(_skey(r), []).append((r.get('t') or '', ks))
        _fi.close()
    keep = set()
    for g in groups.values():
        for _t, ks in sorted(g)[-KEEP_LAST:]: keep.update(ks)
    lim = time.time() - keep_days * 86400; n = b = total = 0
    for f in os.listdir(root):
        p = os.path.join(root, f)
        try: sz = os.path.getsize(p)
        except Exception: continue
        if f.endswith('.tmp') or f in keep or os.path.getmtime(p) >= lim: total += sz; continue
        n += 1; b += sz
        if PRUNE_DRY: total += sz; continue
        try: os.remove(p)
        except Exception: total += sz
    if not PRUNE_DRY:
        for name in ('arch.json', 'arch_1c.json'):                # потолок ARCH_CAP — по фактическому месту
            s = jload(name, None)
            if s: s['bytes'] = total; jsave(name, s)
    last = {'t': IT._now().strftime('%Y-%m-%dT%H:%M'), 'dry': PRUNE_DRY, 'files': n, 'mb': round(b / 1048576, 1),
            'left_mb': round(total / 1048576, 1), 'kept_last': len(keep), 'groups': len(groups)}
    st.update({'day': today, 'dry': PRUNE_DRY, 'last': last}); jsave('arch_prune.json', st)
    log('архив вложений: %s %d файлов, %.1f МБ; осталось %.1f МБ' % ('удалилось бы' if PRUNE_DRY else 'удалено', n, b / 1048576, total / 1048576))
    return last


def run(L, CFG, ingest, log, jload, jsave, budget=110, limit=150):
    return run_box(L, ingest, log, jload, jsave, IT.HOST, (CFG.get('itm_mail') or 'user4@example.org').lower(), IT.password(L),
                   lambda fl: [(raw, name) for raw, name, flags in fl if FOLDERS.match(name.strip())], 'arch.json', None, 'itm@', budget, limit)


# 28.10.2026, пользователь: ящик user1@example.org (Google Workspace «TechFabrikant») — сюда 1С присылает отчёты; «к порталу: IMAP + пароль приложения».
#   Пароль приложения — файл ~/.fabrika_live/imap_1c (делает пользователь в ISPmanager, никуда не выводится). Только чтение: «Входящие» (INBOX).
def pw_1c(L):
    p = os.path.join(L, 'imap_1c')
    try: os.chmod(p, 0o600)
    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    try:
        return re.sub(r'\s+', '', _rd(p, encoding='utf-8'))
    except Exception: return ''


# 18.11.2026, Т. В.: «сделай разбор всех папок роботом, без твоего участия». Копии писем itm@ бот раскладывает по ярлыкам «ИТМ/…» мимо «Входящих» —
# отчёт ПДО за 17.11 («ИТМ/производство») робот не видел, бот сообщил «нет отчёта по выпуску». Теперь 1c@ читается целиком: «Входящие» и все ярлыки.
# Не читаются только служебные папки Gmail: «Вся почта» (дубли всех писем), «Отправленные», «Черновики», «Корзина», «Спам», «Важное», «Помеченные».
# Сотрудник2 ярлык начинается с писем за последние NEW_DAYS дней (не с 01.08), чтобы свежие отчёты пришли сразу, а не после долгого разбора архива.
SKIP_1C = ('\\all', '\\sent', '\\drafts', '\\trash', '\\junk', '\\important', '\\flagged', '\\noselect')
NEW_DAYS = 10


def _pick_1c(fl):
    inbox = [(raw, name) for raw, name, flags in fl if raw.upper() == 'INBOX' or name.strip().lower() in ('inbox', 'входящие')][:1] or [('INBOX', 'INBOX')]
    rest = [(raw, name) for raw, name, flags in fl
            if (raw, name) not in inbox and not any(x in (flags or '') for x in SKIP_1C) and not raw.startswith('[Gmail]') and raw.upper() != 'INBOX']
    return inbox + rest


def run_1c(L, CFG, ingest, log, jload, jsave, budget=60, limit=120):
    login = (CFG.get('mail_1c') or 'user1@example.org').lower()
    return run_box(L, ingest, log, jload, jsave, 'imap.gmail.com', login, pw_1c(L),
                   _pick_1c,
                   'arch_1c.json', 'ящик 1c@', '1c@', budget, limit)


def run_box(L, ingest, log, jload, jsave, host, me, pw, pick, stname, label, who, budget=110, limit=150):
    st = jload(stname, {'folders': {}, 'n': 0, 'files': 0, 'bytes': 0, 'reports': 0})
    res = {'t': IT._now().strftime('%Y-%m-%dT%H:%M'), 'new': 0, 'files': 0, 'reports': 0}
    if host == IT.HOST and IT.off(): res['state'] = IT.off_text(); return res   # 03.12.2026 ревью п.A: любой вход в itm@ (раньше — только arch.json)   # 29.10.2026: read="gas" (code/mail_cfg.json) — IMAP itm@ не открывается;
    # 1c@ (Google Workspace, imap.gmail.com) читается и в режиме gas — пользователь 29.10 ~18:00: «на почте 1c@ все данные только для сайта,
    # если что то новое тоже бери в работу и думай куда интегрировать». Бот (owner@) ящик 1c@ не видит; зависала только отправка через mail.ru.
    if not pw: res['state'] = 'нет пароля ' + who; return res
    if stname != 'arch.json':                                 # общий потолок места на диске — по основному архиву
        try: st['bytes'] = max(st.get('bytes') or 0, (jload('arch.json', {}) or {}).get('bytes') or 0)
        except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    try: res['prune'] = prune(L, log, jload, jsave)            # 12.11.2026: файлы — не дольше KEEP_DAYS дней
    except Exception as e: res['prune'] = {'err': e.__class__.__name__}
    try: res['compact'] = compact_cams(L, log, jload, jsave)   # 10.12.2026, Т. В.: строки камер в реестре — 30 дней (ночью, раз в сутки)
    except Exception as e: res['compact'] = {'err': e.__class__.__name__}; log('  ! реестр писем, обрезка:', e.__class__.__name__, e)
    root = os.path.join(L, 'arch', 'files'); os.makedirs(root, exist_ok=True)
    try: os.chmod(os.path.join(L, 'arch'), 0o700)
    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    idx = os.path.join(L, 'state', 'arch_index.jsonl')
    t0 = time.time()
    lk = IT.imap_lock(L, 30) if host == IT.HOST else None   # 30.10.2026 аудит P17: общий замок входа в itm@ (1c@ — другой ящик, без замка)
    if host == IT.HOST and lk is None: res['state'] = IT.BUSY; return res
    try: M = imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context())
    except BaseException:
        if lk: lk.close()
        raise
    try:
        M.login(me, pw)
        all_fl = IT.folders(M)                                # 28.11.2026 (№137): полный список с флагами — для раскладки 1c@ (корзина — по флагу \\Trash)
        fl = pick(all_fl)
        res['folders'] = [n for _, n in fl]
        pending = 0
        _ilk = idx_lock(L)                                     # 10.12.2026: дописывание — под общим замком (обрезка реестра ждёт)
        with open(idx, 'a', encoding='utf-8') as out:
            for raw, name in fl:
                if time.time() - t0 > budget or res['new'] >= limit: pending += 1; continue
                typ, _ = M.select('"%s"' % raw, readonly=True)
                mv = [] if (stname == 'arch_1c.json' and host == 'imap.gmail.com' and raw.upper() == 'INBOX') else None
                if typ != 'OK': continue
                uv = (M.untagged_responses.get('UIDVALIDITY') or [b''])[0]
                uv = uv.decode() if isinstance(uv, bytes) else str(uv)
                fs = st['folders'].get(raw) or {}
                if fs.get('uv') != uv: fs = {'uv': uv, 'last': 0, 'name': name, 'n': 0}
                if stname == 'arch_1c.json' and raw.upper() != 'INBOX' and not fs.get('since'):      # 18.11.2026: новый ярлык 1c@ — с NEW_DAYS дней назад
                    fs['since'] = (IT._now().date() - datetime.timedelta(days=NEW_DAYS)).isoformat()
                since_d = datetime.date(*map(int, fs['since'].split('-'))) if fs.get('since') else SINCE
                typ, data = M.uid('SEARCH', None, 'UID', '%d:*' % (int(fs['last']) + 1), 'SINCE', since_d.strftime('%d-%b-%Y'))
                todo = sorted(int(u) for u in (data[0] or b'').split() if int(u) > int(fs['last'])) if typ == 'OK' else []
                rt = fs.setdefault('retry', {})             # 30.10.2026 аудит P16: отчёты, разбор которых упал, — ещё попытки (строка реестра — один раз)
                if host == 'imap.gmail.com' and fs.get('rr') != REREAD_V:   # 03.11.2026: повторный разбор (REREAD); ящик с нуля — и так читается впервые
                    for q in (REREAD if int(fs.get('last') or 0) else []):
                        try:
                            M.literal = q.encode('utf-8')
                            typ_, dat_ = M.uid('SEARCH', 'CHARSET', 'UTF-8', 'X-GM-RAW')
                            for x in (dat_[0] or b'').split() if typ_ == 'OK' else []:
                                if int(x) <= int(fs['last']): rt.setdefault(str(int(x)), 0)
                        except Exception as e: log('  ! архив: повторный разбор', who, e.__class__.__name__, e)
                    fs['rr'] = REREAD_V
                todo = sorted(set(todo) | set(int(x) for x in rt))
                for u in todo:
                    if time.time() - t0 > budget or res['new'] >= limit: pending += 1; break
                    typ, d = M.uid('FETCH', str(u), '(RFC822.SIZE INTERNALDATE BODY.PEEK[HEADER])')
                    hdr = next((x[1] for x in d or [] if isinstance(x, tuple)), b'')
                    head = b' '.join(x[0] if isinstance(x, tuple) else x for x in d or [] if x)
                    size = int((re.search(rb'RFC822\.SIZE (\d+)', head) or [0, b'0'])[1])
                    full = None
                    if size < MAX_MSG:
                        typ, d = M.uid('FETCH', str(u), '(BODY.PEEK[])')
                        full = next((x[1] for x in d or [] if isinstance(x, tuple)), None)
                        if full is None and hdr:                   # 19.11.2026 (Рекс №44): письмо не скачалось — не отмечать разобранным, повторить
                            fr = fs.setdefault('fetch_retry', {}); k = str(u); fr[k] = int(fr.get(k) or 0) + 1
                            if fr[k] < IT.QUAR_TRIES:
                                log('  ! архив: письмо не скачалось, повтор', name, u); pending += 1; break
                            fr.pop(k, None)                        # после нескольких попыток — как большое письмо (только заголовок)
                    msg = email.message_from_bytes(full or hdr, policy=email.policy.default)
                    fname, frm = IT.addr(msg['From'])
                    subj = IT.clean(msg['Subject']).strip()
                    try: t = email.utils.parsedate_to_datetime(msg['Date']).astimezone(IT.MSK).strftime('%Y-%m-%dT%H:%M')
                    except Exception: t = ''
                    row = {'f': label or name, 'u': u, 't': t, 'fr': frm, 'n': fname[:80], 's': subj[:240], 'sz': size, 'a': [],
                           'mid': _mid(msg, frm, subj, t)}
                    if full is None: row['big'] = True
                    if full and frm in SVC_FROM:                   # 13.11.2026: письма служб (расходы транспорта, обходы охраны) — начало текста для портала (svc_mail.py)
                        try:
                            b_ = msg.get_body(preferencelist=('plain', 'html'))
                            tx = b_.get_content() if b_ else ''
                            tx = re.sub(r'<[^>]+>', ' ', tx) if b_ is not None and b_.get_content_subtype() == 'html' else tx
                            tx = re.sub(r'(?im)^\s*(отправлено из|--\s*$|sent from).*', '', tx)
                            row['x'] = re.sub(r'\s+', ' ', tx).strip()[:400]
                        except Exception: pass  # необязательный шаг: сбой не мешает работе робота
                    for p in msg.walk():
                        fn = p.get_filename()
                        if not fn: continue
                        fn = IT.clean(fn)
                        try: fn = str(email.header.make_header(email.header.decode_header(fn)))
                        except Exception:
                            # намеренно: при ошибке декодирования MIME-заголовка сохраняем исходное имя.
                            pass
                        fn = IT.fix_ext(IT.clean(fn))
                        data_ = p.get_payload(decode=True) or b''
                        sha = hashlib.sha256(data_).hexdigest()
                        a = {'n': fn[:160], 'sz': len(data_), 'sha': sha[:24]}
                        ext = _ext(fn)
                        if data_ and (ext in DOC_EXT or (frm == CCTV_FROM and ext in ('.jpg', '.jpeg') and len(data_) <= 2 * 1024 * 1024)
                                      or (ext in ('.jpg', '.jpeg', '.png') and PROT_SUBJ.search(subj) and 40 * 1024 <= len(data_) <= 8 * 1024 * 1024)):
                            dst = os.path.join(root, sha[:24] + ext)
                            if os.path.exists(dst): a['p'] = 1
                            elif st['bytes'] + len(data_) <= ARCH_CAP:
                                with open(dst + '.tmp', 'wb') as f: f.write(data_)
                                os.chmod(dst + '.tmp', 0o600); os.replace(dst + '.tmp', dst)
                                st['bytes'] += len(data_); st['files'] += 1; res['files'] += 1; a['p'] = 1
                        row['a'].append(a)
                    again = str(u) in rt
                    if again and not hdr: rt.pop(str(u), None); continue          # письма уже нет
                    mids = st.setdefault('mids', []) if stname == 'arch_1c.json' else None   # 18.11.2026: одно письмо в нескольких ярлыках 1c@ — разбирается один раз
                    if mids is not None and row['mid'] in mids and not again: row['dup'] = 1; out.write(json.dumps(row, ensure_ascii=False) + '\n'); fs['last'] = max(int(fs['last']), u); st['folders'][raw] = fs; continue
                    if mids is not None: mids.append(row['mid']); del mids[:-4000]
                    if full and IT.report_like(frm, subj, [a['n'] for a in row['a']]):
                        try:
                            got = ingest(full) or []
                            row['r'] = ['%s %s' % (g.get('k'), g.get('date')) for g in got]
                            res['reports'] += len(got); st['reports'] += len(got); rt.pop(str(u), None)
                        except Exception as e:
                            log('  ! архив: отчёт', name, u, e.__class__.__name__, e)
                            rt[str(u)] = int(rt.get(str(u)) or 0) + 1                # 30.10.2026 аудит P16
                            if rt[str(u)] >= IT.QUAR_TRIES:
                                rt.pop(str(u), None)
                                res.setdefault('quar_list', []).append('%s %s uid %s «%s»: %s %s' % (who, name[:30], u, subj[:80], e.__class__.__name__, str(e)[:80]))
                    if mv is not None:                              # 19.11.2026, Т. В.: письма камер — в «Видеонаблюдение», учтённые отчёты — в «Учтено на портале»
                        if frm == CCTV_FROM: mv.append((u, CCTV_LABEL))
                        elif (row.get('r') and _auto_done(frm, subj)) or (frm == MTS_FROM and any(x.get('p') for x in row['a'])): mv.append((u, DONE_LABEL))   # 28.11: ответ человека с отчётом — не прятать
                    if again: continue                                              # повтор разбора — строка реестра и счётчики уже есть
                    out.write(json.dumps(row, ensure_ascii=False) + '\n'); out.flush()
                    fs['last'] = max(int(fs['last']), u); fs['n'] = int(fs.get('n') or 0) + 1
                    res['new'] += 1; st['n'] += 1
                    st['folders'][raw] = fs
                st['folders'][raw] = fs
                if mv: res['moved'] = res.get('moved', 0) + _file_1c(M, raw, mv, log)
        if _ilk: _ilk.close()                                   # 10.12.2026: дописали — общий замок реестра отпущен
        if stname == 'arch_1c.json' and host == 'imap.gmail.com' and fl:   # 28.11.2026 (№137): раскладка 1c@ после разбора — тот же сеанс; сбой не мешает разбору
            try: res['tidy'] = tidy_1c(M, all_fl, fl[0][0], (st['folders'].get(fl[0][0]) or {}).get('last'), L, jload, jsave, log)
            except Exception as e:
                res['tidy'] = {'t': res['t'], 'err': ['%s: %s' % (e.__class__.__name__, str(e)[:120])]}; log('  ! 1c@ раскладка:', e.__class__.__name__, e)
        res['state'] = 'идёт' if pending else 'готово'
    except imaplib.IMAP4.error as e:
        res['state'] = ('Mail.ru: ' if host == IT.HOST else host + ': ') + str(e)[:160]
    finally:
        try: M.logout()
        except Exception:
            # намеренно: ошибка завершения IMAP-сеанса не должна отменять уже обработанные письма.
            pass
        if lk: lk.close()
    try: os.chmod(idx, 0o600)
    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    st['t'] = res['t']; st['state'] = res.get('state')
    jsave(stname, st)
    res.update({'total': st['n'], 'stored': st['files'], 'mb': round(st['bytes'] / 1048576, 1),
                'by_folder': {v.get('name', k): v.get('n', 0) for k, v in st['folders'].items()}})
    if res['new']: log('архив ' + who + ': писем', res['new'], '; файлов', res['files'], '; отчётов', res['reports'], '; всего', st['n'], ';', res['state'])
    return res
