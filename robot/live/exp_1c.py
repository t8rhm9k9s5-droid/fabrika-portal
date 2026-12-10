# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — выгрузка почты портального ящика user1@example.org для разбора Claude (12.11.2026).
Т. В. 12.11: «разбери почту за последние 2 недели на ящике user1@example.org. Проверь все файлы, сложи в облако, проанализируй их сам,
потом уже клади на портал»; «файлы максимум могут лежать 2–3 дня, дальше они должны удаляться с хостинга роботом».

По команде code/exp_1c_cmd.json {"id": "...", "since": "29-Oct-2026"} (каждый id — один раз), из live.py, без Claude; Python 3.6:
 • Gmail IMAP, папка «Вся почта» ([Gmail]/All Mail, флаг \\All) — ТОЛЬКО чтение (EXAMINE, BODY.PEEK): ничего не помечается и не перемещается;
 • заголовки всех писем с даты since; целиком (текст до 6000 знаков + вложения-документы до 15 МБ) — письма людей и по каждой
   рассылке-роботу (одна тема без дат и номеров) — 2 последних письма; остальные письма рассылок — только заголовки и начало текста;
 • публикует для владельца (ключ k_owner): st/exp_1c_idx.bin (письма) и st/exp_1c_<k>.bin (вложения base64, части до ~5 МБ);
 • через KEEP_DAYS дня после выгрузки робот сам удаляет свои файлы: ~/.fabrika_live/exp1c/ и st/exp_1c_*.bin (слово Т. В. 12.11).
"""
import base64, datetime, email, email.header, email.policy, email.utils, hashlib, imaplib, json, os, re, shutil, ssl, time
import itm as IT
import itm_arch as IA

HERE = os.path.dirname(os.path.abspath(__file__))
DOC_EXT = ('.xls', '.xlsx', '.xlsm', '.xlsb', '.csv', '.pdf', '.doc', '.docx', '.ods', '.odt', '.zip', '.rar', '.7z', '.txt', '.rtf', '.xml', '.jpg', '.jpeg', '.png')
ROBOT = re.compile(r'^(1c|noreply|no-reply|no_reply|donotreply|mailer-daemon|postmaster|notifications?|notify|robot|news|newsletter|calendar-notification|drive-shares-dm-noreply)@', re.I)
MAX_MSG = 30 * 1024 * 1024
MAX_ATT = 15 * 1024 * 1024
PART = 5 * 1024 * 1024
KEEP_DAYS = 3
BUDGET = 240   # 12.11 19:20: разовая выгрузка за 2 недели — к утру 13.11 (IMAP — сеть, не процессор)


def _ext(fn):
    m = re.search(r'(\.[A-Za-z0-9]{1,5})$', fn or '')
    return m.group(1).lower() if m else ''


def _subj_key(frm, s):
    s = re.sub(r'(?i)^(re|fwd?|ответ|пересл)\s*:\s*', '', s or '').strip().lower()
    s = re.sub(r'\d+', '#', s)
    return (frm or '').lower() + '|' + re.sub(r'\s+', ' ', s)[:120]


def _text(msg):
    try:
        b = msg.get_body(preferencelist=('plain', 'html'))
        t = b.get_content() if b else ''
        if b is not None and b.get_content_type() == 'text/html':
            t = re.sub(r'<[^>]+>', ' ', re.sub(r'(?is)<(script|style).*?</\1>', ' ', t))
        return re.sub(r'[ \t\r\f\v]+', ' ', re.sub(r'\n\s*\n+', '\n', t)).strip()
    except Exception:
        return ''


def _lst(msg, h):
    try: return [a.lower() for n, a in email.utils.getaddresses([IT.clean(msg.get(h, ''))]) if a][:20]
    except Exception: return []


def _cleanup(L, SITE, st, log):
    """через KEEP_DAYS после завершения выгрузки — удалить свои файлы (каталог робота и части на сайте)"""
    if not st.get('done_t') or st.get('cleaned'): return False
    try: done = datetime.datetime.strptime(st['done_t'][:10], '%Y-%m-%d').date()
    except Exception: return False
    if (IT._now().date() - done).days < KEEP_DAYS: return False
    # 16.11.2026 (R5-03 Рекса, остаток F4-06): ошибка удаления не помечает очистку завершённой — повтор в следующий прогон
    bad = []
    shutil.rmtree(os.path.join(L, 'exp1c'), ignore_errors=True)
    if os.path.exists(os.path.join(L, 'exp1c')): bad.append('exp1c/')
    d = os.path.join(SITE, 'st')
    for f in os.listdir(d) if os.path.isdir(d) else []:
        if re.match(r'^exp_1c_[\w]+\.bin$', f):
            try: os.remove(os.path.join(d, f))
            except Exception: bad.append(f)
    if bad:
        st['clean_err'] = {'t': IT._now().strftime('%Y-%m-%dT%H:%M'), 'left': bad[:20]}
        log('выгрузка 1c@: удалить не удалось (%s) — повтор в следующий прогон' % ', '.join(bad[:5]))
        return False
    st.pop('clean_err', None)
    st['cleaned'] = IT._now().strftime('%Y-%m-%dT%H:%M')
    log('выгрузка 1c@: файлы удалены через %d дня (%s)' % (KEEP_DAYS, st.get('id')))
    return True


def run(L, SITE, CFG, log, jload, jsave, publish, budget=BUDGET):
    st = jload('exp_1c.json', {})
    res = {'t': IT._now().strftime('%Y-%m-%dT%H:%M')}
    if _cleanup(L, SITE, st, log): jsave('exp_1c.json', st); res['state'] = 'файлы удалены'; return res
    p = os.path.join(HERE, 'exp_1c_cmd.json')
    try:
        with open(p, encoding='utf-8') as _cg1_file_1:
            cmd = json.load(_cg1_file_1)
    except Exception: res['state'] = st.get('state') or 'нет команды'; return res
    if not cmd.get('id'): res['state'] = 'нет id в команде'; return res
    if st.get('id') != cmd['id']:
        if st.get('id') and not st.get('cleaned') and st.get('done_t'):            # прежняя выгрузка ещё лежит — удалить её сразу
            st['done_t'] = '2000-01-01T00:00'; _cleanup(L, SITE, st, log)
        st = {'id': cmd['id'], 'since': cmd.get('since') or '29-Oct-2026', 'hdr': {}, 'full_done': [], 'msgs': {}, 'last': {}, 'part_of': {}, 'part_sz': {}}
    if st.get('done_t'): res['state'] = 'выгрузка %s готова %s' % (st['id'], st['done_t']); return res
    pw = IA.pw_1c(L)
    if not pw: res['state'] = 'нет пароля 1c@'; return res
    root = os.path.join(L, 'exp1c', 'files'); os.makedirs(root, exist_ok=True)
    try: os.chmod(os.path.join(L, 'exp1c'), 0o700)
    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    t0 = time.time(); pending = False
    login = (CFG.get('mail_1c') or 'user1@example.org').lower()
    M = imaplib.IMAP4_SSL('imap.gmail.com', 993, ssl_context=ssl.create_default_context())
    try:
        M.login(login, pw)
        allf = IT.folders(M)                                   # флаги — строка в нижнем регистре (itm.folders)
        fl = [(raw, name) for raw, name, flags in allf if '\\all' in flags.split()]
        fl += [('[Gmail]/All Mail', 'All Mail'), ('[Gmail]/&BBIEQQRP- &BD8EPgRHBEIEMA-', 'Вся почта')]
        typ = 'NO'
        for raw, name in fl:
            try: typ, _ = M.select('"%s"' % raw, readonly=True)
            except Exception: typ = 'NO'
            if typ == 'OK': break
        if typ != 'OK':
            res['state'] = 'папка «Вся почта» не открылась'; res['folders'] = [n for _, n, _ in allf][:30]; return res
        res['folder'] = name
        typ, data = M.uid('SEARCH', None, 'SINCE', st['since'])
        # 15.11.2026 (F4-06, реестр Рекса): отказ поиска — не «писем нет»: выгрузку не завершаем, повтор в следующий прогон
        if typ != 'OK':
            res['state'] = 'Gmail: поиск не удался — повтор в следующий прогон'; jsave('exp_1c.json', st); return res
        uids = sorted(int(u) for u in (data[0] or b'').split())
        res['total'] = len(uids)
        # 1) заголовки
        todo = [u for u in uids if str(u) not in st['hdr']]
        while todo and time.time() - t0 < budget * 0.4:
            part, todo = todo[:150], todo[150:]
            typ, d = M.uid('FETCH', ','.join(map(str, part)), '(RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM TO CC DATE SUBJECT MESSAGE-ID)])')
            if typ != 'OK': todo = part + todo; break        # F4-06: отказ — не пустой ответ; эти письма — в следующий прогон
            cur = None
            for x in d or []:
                if not isinstance(x, tuple): continue
                head = x[0].decode('latin-1', 'replace')
                mu = re.search(r'UID (\d+)', head); ms = re.search(r'RFC822\.SIZE (\d+)', head)
                if not mu: continue
                msg = email.message_from_bytes(x[1] or b'', policy=email.policy.default)
                fname, frm = IT.addr(msg['From'])
                try: t = email.utils.parsedate_to_datetime(IT.clean(msg['Date'])).astimezone(IT.MSK).strftime('%Y-%m-%dT%H:%M')
                except Exception: t = ''
                st['hdr'][mu.group(1)] = {'u': int(mu.group(1)), 't': t, 'fr': frm, 'n': fname[:80], 'to': _lst(msg, 'To'), 'cc': _lst(msg, 'Cc'),
                                          's': IT.clean(msg['Subject']).strip()[:300], 'sz': int(ms.group(1)) if ms else 0,
                                          'mid': hashlib.sha256(str(msg['Message-ID'] or '').encode()).hexdigest()[:16]}
            # 16.11.2026 (R5-03, остаток F4-06): ответ «OK» не значит, что пришли все запрошенные заголовки — сверяем ожидаемые UID с полученными.
            #   Недостающие — в следующий прогон; письмо, которое трижды не вернулось (удалено из ящика), — в st['gone'] и в индекс отдельно.
            miss = st.setdefault('miss', {})
            for u in part:
                if str(u) in st['hdr'] or str(u) in st.get('gone', {}): miss.pop(str(u), None); continue
                miss[str(u)] = miss.get(str(u), 0) + 1
                if miss[str(u)] >= 3: st.setdefault('gone', {})[str(u)] = res['t']; miss.pop(str(u), None)
                else: pending = True
        if todo: pending = True
        # 2) кого скачать целиком: люди — все; рассылки — 2 последних письма каждой темы
        if not pending:
            groups = {}
            for k, h in st['hdr'].items():
                if ROBOT.match(h['fr'] or ''): groups.setdefault(_subj_key(h['fr'], h['s']), []).append(h)
            full = set(k for k, h in st['hdr'].items() if not ROBOT.match(h['fr'] or ''))
            for g in groups.values():
                for h in sorted(g, key=lambda h: h['t'])[-2:]: full.add(str(h['u']))
            uset = set(str(u) for u in uids)                 # 10.12.2026 ревью NEW-7: письма, которых уже нет в ящике (нет в поиске), не ждём
            want = sorted((int(k) for k in st['hdr'] if k not in st['msgs'] and k in uset and k not in st.get('gone', {})), reverse=True)
            bmiss = st.setdefault('bmiss', {})
            for u in want:
                if time.time() - t0 > budget: pending = True; break
                h = st['hdr'][str(u)]
                if str(u) in full and h['sz'] < MAX_MSG: typ, d = M.uid('FETCH', str(u), '(BODY.PEEK[])')
                else: typ, d = M.uid('FETCH', str(u), '(BODY.PEEK[TEXT]<0.20000>)')
                got = next((x[1] for x in d or [] if isinstance(x, tuple)), None)
                if typ != 'OK' or got is None:                # F4-06: письмо не пришло — не записываем пустым, повтор позже
                    bmiss[str(u)] = bmiss.get(str(u), 0) + 1      # 10.12.2026 ревью NEW-7: как на шаге 1 — после 3 промахов письмо считается исчезнувшим
                    if bmiss[str(u)] >= 3: st.setdefault('gone', {})[str(u)] = res['t']; bmiss.pop(str(u), None)
                    else: pending = True
                    continue
                bmiss.pop(str(u), None)
                body = got or b''
                row = dict(h, a=[], full=str(u) in full)
                if str(u) in full and h['sz'] < MAX_MSG:
                    msg = email.message_from_bytes(body, policy=email.policy.default)
                    row['x'] = _text(msg)[:6000]
                    for prt in msg.walk():
                        fn = prt.get_filename()
                        if not fn: continue
                        fn = IT.clean(fn)
                        try: fn = str(email.header.make_header(email.header.decode_header(fn)))
                        except Exception:
                            # намеренно: при ошибке декодирования MIME-заголовка сохраняем исходное имя.
                            pass
                        fn = IT.fix_ext(IT.clean(fn))
                        data_ = prt.get_payload(decode=True) or b''
                        ext = _ext(fn); sha = hashlib.sha256(data_).hexdigest()[:24]
                        a = {'n': fn[:200], 'sz': len(data_), 'sha': sha}
                        if data_ and ext in DOC_EXT and len(data_) <= MAX_ATT and not (ext in ('.jpg', '.jpeg', '.png') and len(data_) < 30000):
                            k = sha + ext; dst = os.path.join(root, k)
                            if not os.path.exists(dst):
                                with open(dst + '.tmp', 'wb') as f: f.write(data_)
                                os.chmod(dst + '.tmp', 0o600); os.replace(dst + '.tmp', dst)
                            a['k'] = k
                        row['a'].append(a)
                else:
                    row['x'] = re.sub(r'\s+', ' ', body.decode('utf-8', 'replace'))[:1500]
                st['msgs'][str(u)] = row
            # 16.11.2026 (R5-03): «собрано» — только если каждый найденный поиском UID есть в заголовках (или признан исчезнувшим) и у каждого заголовка есть письмо
            want_all = set(str(u) for u in uids) - set(st.get('gone', {}))
            need = (set(st['hdr']) & want_all)                # 10.12.2026 ревью NEW-7: тело нужно только для писем, которые ещё есть в ящике
            if not pending and want_all <= set(st['hdr']) and need <= set(st['msgs']): st['fetched'] = res['t']
            elif not pending: pending = True
        res['state'] = 'идёт' if pending else 'письма собраны'
    except imaplib.IMAP4.error as e:
        res['state'] = 'Gmail: ' + str(e)[:160]
    finally:
        try: M.logout()
        except Exception:
            # намеренно: ошибка завершения IMAP-сеанса не должна отменять уже обработанные письма.
            pass
    # 3) публикация частей (только дописываются) и индекса
    pmap, sizes, dirty = st['part_of'], st['part_sz'], set(st.get('dirty') or [])
    for row in st['msgs'].values():
        for a in row.get('a') or []:
            k = a.get('k')
            if not k or k in pmap or not os.path.exists(os.path.join(root, k)): continue
            cur = max([int(x) for x in sizes] or [0]); sz = os.path.getsize(os.path.join(root, k))
            if sizes.get(str(cur), 0) and sizes.get(str(cur), 0) + sz > PART: cur += 1
            pmap[k] = cur; sizes[str(cur)] = sizes.get(str(cur), 0) + sz; dirty.add(cur)
    if st.get('fetched'):
        for p_ in sorted(dirty):
            if time.time() - t0 > budget + 60: break
            files = {}
            for k, n in pmap.items():
                if n == p_:
                    try:
                        with open(os.path.join(root, k), 'rb') as _cg1_file_2:
                            files[k] = base64.b64encode(_cg1_file_2.read()).decode()
                    except Exception: pass  # необязательный шаг: сбой не мешает работе робота
            if publish('exp_1c_%d.bin' % p_, {'part': p_, 'files': files}): dirty.discard(p_)
        st['dirty'] = sorted(dirty)
        if not dirty:
            ok = publish('exp_1c_idx.bin', {'id': st['id'], 't': res['t'], 'since': st['since'], 'msgs': sorted(st['msgs'].values(), key=lambda r: r.get('t') or ''),
                                            'part_of': pmap, 'parts': len(sizes), 'keep_days': KEEP_DAYS, 'gone': sorted(st.get('gone', {}))})
            if ok: st['done_t'] = res['t']; res['state'] = 'готово: %d писем, частей %d' % (len(st['msgs']), len(sizes))
            else: res['state'] = 'индекс не опубликован — повтор в следующий прогон'   # F4-06: без опубликованного индекса выгрузка не готова
    else: st['dirty'] = sorted(dirty)
    jsave('exp_1c.json', st)
    res.update({'hdr': len(st['hdr']), 'msgs': len(st['msgs'])})
    return res
