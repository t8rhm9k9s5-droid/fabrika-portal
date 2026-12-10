# «Фабрика» — место на хостинге reg.ru (30.11.2026, Т. В.: «проверим на хостинге, что можно удалить»).
# Раз в сутки (и по первому запуску после выкладки): размер папок домашнего каталога до глубины 3, самые крупные 40 + свободно/занято диска.
# Только считает — ничего не удаляет. Python 3.6.
# 05.12.2026 (04.12 кончилось место): + тревога владельцу (занято > WARN_MB или +GROW_MB за сутки), + подметание обрывков *.tmp старше часа
#   в служебных папках робота и сайта, + отдельная строка st/f (число файлов и МБ). Бюджет обхода 60 → 150 с (замер был неполным).
import json, os, re, shutil, time
WARN_MB = 35000                 # квота тарифа reg.ru: 04.12 робот встал при ~48 ГБ (команда quota её не показывает)
CRIT_MB = 44000                 # 10.12.2026 ревью P4-39: срочно (мимо ночной очереди) — только близко к пределу ~48 ГБ
MEASURE_FROM = 8                # ревью P4-39: замер раз в сутки — после 08:00 МСК (тревога не будит ночью)
GROW_MB = 3000
TMP_RE = re.compile(r'\.tmp$')

def _size(p, budget):
    tot = 0
    for root, dirs, files in os.walk(p, onerror=lambda e: None):
        if time.time() > budget: return tot, False
        for f in files:
            try: tot += os.lstat(os.path.join(root, f)).st_size
            except OSError: pass
    return tot, True

STF_MIN_AGE = 7 * 86400
HEX_RE = re.compile(r'[0-9a-f]{16,}')


def stf_refs(L, lens):
    """Все имена файлов st/f, упомянутые хоть где-то в состоянии робота (state/*.json, *.jsonl) — кроме общего реестра pub_files.json
    (там все когда-либо выложенные) и списка FTP «ждут удаления» (gone_prev). Упомянут — значит нужен."""
    refs, n = set(), 0
    sd = os.path.join(L, 'state')
    for e in os.scandir(sd):
        if not e.is_file() or not e.name.endswith(('.json', '.jsonl')) or e.name.startswith('pub_files'): continue
        try:
            with open(e.path, encoding='utf-8', errors='ignore') as f: txt = f.read()
        except OSError: return None                        # что-то не прочиталось — ничего не удалять
        if e.name == 'ftp_state.json':
            try:
                j = json.loads(txt); j.pop('gone_prev', None); txt = json.dumps(j)
            except ValueError: return None
        for h in HEX_RE.findall(txt):                      # sha целиком (64) — тоже ссылка на fid = sha[:24] и т. п.
            for k in lens:
                if len(h) >= k: refs.add(h[:k])
        n += 1
    return refs if n >= 5 else None


def stf_gc(L, site, log, now_t=None, min_age=STF_MIN_AGE):
    """05.12.2026 (st/f дорос до 15 ГБ): удалить st/f/<fid>.bin, которые не упомянуты ни в одном состоянии робота и старше 7 суток.
    Осторожно: нет состояния или ссылок подозрительно мало — не удаляет ничего → (удалено, МБ, оставлено)."""
    d = os.path.join(site, 'st', 'f')
    try: names = [e for e in os.scandir(d) if re.match(r'^[0-9a-f]{16,40}\.bin$', e.name)]
    except OSError: return 0, 0, -1
    refs = stf_refs(L, {len(e.name) - 4 for e in names})
    if refs is None or len(refs) < 100:
        log('  st/f: чистка пропущена — состояние робота не прочиталось или ссылок мало (%s)' % (len(refs) if refs else 0)); return 0, 0, -1
    t = now_t or time.time(); n = sz = keep = 0
    for e in names:
        m = re.match(r'^([0-9a-f]{16,40})\.bin$', e.name)
        try:
            s = e.stat()
            if m.group(1) in refs or t - s.st_mtime < min_age: keep += 1; continue
            os.remove(e.path); n += 1; sz += s.st_size
        except OSError: pass
    log('  st/f: удалено ненужных копий %d (%.0f МБ), оставлено %d' % (n, sz / 1e6, keep))
    return n, round(sz / 1e6), keep


MAIL_KEEP_DAYS = 3


def prune_mail_copies(L, days=MAIL_KEEP_DAYS, now_t=None):
    """05.12.2026 решение Т. В.: копии писем на хостинге (отправленные, неудачные, принятые отчёты, черновики) — хранить 3 дня.
    Сами письма остаются в почте 1c@. Удаляются файлы старше N суток и опустевшие папки дней → (файлов, байт)."""
    t = now_t or time.time(); n = b = 0
    for sub in ('outbox/sent', 'outbox/failed', 'outbox/bad', 'outbox/acks/done', 'inbox_gas/done', 'inbox_gas/bad', 'drafts/done', 'drafts/lost'):
        root = os.path.join(L, sub)
        if not os.path.isdir(root): continue
        for r, ds, fs in os.walk(root, topdown=False):
            for f in fs:
                p = os.path.join(r, f)
                try:
                    st = os.stat(p)
                    if t - st.st_mtime > days * 86400: os.remove(p); n += 1; b += st.st_size
                except OSError: pass
            if r != root:
                try: os.rmdir(r)                           # только пустые папки дней
                except OSError: pass
    return n, b


def sweep_tmp(dirs, age=3600):
    n = 0; t = time.time()
    for d in dirs:
        try: ents = list(os.scandir(d))
        except OSError: continue
        for e in ents:
            try:
                if TMP_RE.search(e.name) and e.is_file(follow_symlinks=False) and t - e.stat().st_mtime > age: os.remove(e.path); n += 1
            except OSError: pass
    return n

def run(L, log, jload, jsave, now, site=None, alert=None):
    st = jload('disk_rep.json', {})
    if site and st.get('stf_day') != now().strftime('%Y-%m-%d'):   # 05.12.2026: ненужные копии st/f — раз в сутки (первый раз — сразу после выпуска)
        try: st['stf_gc'] = list(stf_gc(L, site, log)); st['stf_day'] = now().strftime('%Y-%m-%d'); jsave('disk_rep.json', st)
        except Exception as e: log('  ! st/f чистка:', e.__class__.__name__, e)
    if (st.get('day') == now().strftime('%Y-%m-%d') and st.get('top')) or (now().hour < MEASURE_FROM and st.get('top')):   # 10.12.2026 ревью P4-39
        return {k: st.get(k) for k in ('t', 'free_mb', 'used_mb', 'top', 'full', 'home_mb', 'st_f', 'tmp_swept', 'stf_gc')}
    prev = st
    home = os.path.dirname(L); budget = time.time() + 150; rows = []; full = True
    dirs = [os.path.join(L, x) for x in ('state', 'inbox', 'inbox_up', 'code', 'out')]
    if site: dirs += [os.path.join(site, x) for x in ('st', 'st/z', 'st/f', 'b')]
    swept = sweep_tmp(dirs)
    try: mail_pr = prune_mail_copies(L)
    except Exception: mail_pr = None
    try: du = shutil.disk_usage(home); free, used = du.free // 2 ** 20, du.used // 2 ** 20
    except Exception: free = used = None
    def walk(p, depth):
        nonlocal full
        try: ents = [e for e in os.scandir(p) if e.is_dir(follow_symlinks=False)]
        except OSError: return
        for e in ents:
            s, ok = _size(e.path, budget); full = full and ok
            rows.append([os.path.relpath(e.path, home), s // 2 ** 20])
            if depth < 3 and s > 50 * 2 ** 20: walk(e.path, depth + 1)
    walk(home, 1)
    rows.sort(key=lambda r: -r[1])
    sf = None
    if site:
        try:
            fs = [e.stat().st_size for e in os.scandir(os.path.join(site, 'st', 'f')) if e.is_file()]
            sf = {'n': len(fs), 'mb': sum(fs) // 2 ** 20}
        except OSError: pass
    home_mb = sum(r[1] for r in rows if '/' not in r[0])
    st = {'day': now().strftime('%Y-%m-%d'), 't': now().strftime('%Y-%m-%dT%H:%M'), 'free_mb': free, 'used_mb': used, 'top': rows[:40], 'full': full,
          'home_mb': home_mb, 'st_f': sf, 'tmp_swept': swept, 'stf_gc': prev.get('stf_gc'), 'stf_day': prev.get('stf_day'), 'mail_pruned': mail_pr}
    grow = (home_mb - int(prev.get('home_mb') or home_mb)) if prev.get('full') else 0
    if alert and full and (home_mb > WARN_MB or grow > GROW_MB):
        top = ', '.join('%s %.1f ГБ' % (r[0], r[1] / 1024) for r in rows[:4])
        try: alert('disk', 'Фабрика: место на хостинге — занято %.1f ГБ (за сутки %+.1f ГБ). Крупнее всего: %s.' % (home_mb / 1024, grow / 1024, top), critical=home_mb > CRIT_MB)
        except Exception as e: log('  ! тревога по месту:', e)
    jsave('disk_rep.json', st); log('место на хостинге: занято', used, 'МБ, свободно', free, 'МБ')
    return {k: st.get(k) for k in ('t', 'free_mb', 'used_mb', 'top', 'full', 'home_mb', 'st_f', 'tmp_swept', 'stf_gc')}
