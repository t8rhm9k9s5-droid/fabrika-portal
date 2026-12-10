# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — резервы: напоминания тем, кто не ответил, пока не ответят (08.12.2026).
Т. В. Сотрудник20 08.12.2026: «Все, кто не ответил по резервам, пиши и в бота, и в чат групповой, списки в чат раз в час, в бота каждые 10 минут,
и на почту… пока не ответят по резервам. Их руководителям… с просьбой либо остановить это всё и дать письменное объяснение, либо устранить
данные замечания». Опрос: почта — не больше 30 % дневного лимита Google (весь робот ≤ 450 писем/сутки, этот участок ≤ cfg.mail_cap = 300);
руководителям — настойчиво; B1 (резерв > 30 дней) — сразу, B2 (8–30 дней) — после срока 08.12 18:00 (lines[].from); тихие часы 19:00–07:00 МСК,
выходные и праздники (mx_ctl.workday) — пауза. Этому участку явно разрешено писать Сотрудник12 и Сотрудник8 (leaders.py здесь не действует).

Данные — rez_push.json рядом с кодом (делает rez_push_make.py из трекера; приходит пакетом): cfg и people[] (ФИО, uid MAX, почта, руководитель,
открытые строки). Каждый прогон (live.py, участок rez, раз в 10 мин), только в рабочее время:
 1) кто ответил (после cfg.start / people[].start): письмо с его адреса в ящик 1c@ со словом «резерв» (тема или текст; автоответы — нет) —
    IMAP «Вся почта» только чтение, с прошлого UID; его сообщение со словом «резерв» в группе «Коммерческий отдел»; любое его сообщение
    в личном чате с ботом после нашего; фамилия в rez_push_stop.json (ведёт Claude). Письмо или сообщение руководителя со словом «резерв»
    и фамилией сотрудника — тоже ответ за него. Ответил — ему и руководителю по нему больше ничего; ответ — в state и st/rez.bin (разбирает Claude);
 2) личное сообщение MAX — раз в cfg.dm_every мин (только dm_uid: кому бот уже писал лично — допуск Т. В. / А. В.); нет допуска или диалога —
    ответом на его последнее сообщение в группе, раз в cfg.fb_every мин;
 3) группа «Коммерческий отдел» — раз в cfg.grp_every мин один пост: фамилии и число строк без ответа;
 4) письма: должнику — интервал I = оставшиеся рабочие минуты × W / оставшиеся письма (W = Σ: 1 за почту должника + 2 за почту руководителя),
    не чаще cfg.mail_min; руководителю — I/2, не чаще cfg.lead_min. Своё число писем за сутки ≥ cfg.mail_cap — письма до завтра стоп,
    MAX и группа идут дальше. Копий нет (itm@ — никогда). Подпись — cfg.sig.
 cfg.on=false — ничего не отправляется: что было бы — в state → dry (кто, что, когда); чтение (почта, группа) — как обычно.
 Состояние — ~/.fabrika_live/state/rez_push_st.json; портал — st/rez.bin (ключ владельца); строка для утренней сводки — res['line']."""
import datetime, email, email.policy, email.utils, html, imaplib, json, os, re, ssl

import mx_ctl as MC
try:
    import mx_poll as MP                      # запреты адресатов (mx_poll_cfg.json → ban), тихие часы
except Exception:                             # без него — только тихие часы 19–07
    MP = None

MSK = MC.MSK
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'rez_push.json')
STOP = os.path.join(HERE, 'rez_push_stop.json')
STN = 'rez_push_st.json'
IMAP_HOST = 'imap.gmail.com'
LOGIN_1C = 'user1@example.org'
OWNER_MAILS = ('user4@example.org', 'user3@example.org')
RZ = re.compile(r'резерв', re.I)
AUTO = re.compile(r'^\s*(автоответ|auto(matic)?\s*reply|autoreply|out of (the )?office|нет на месте|отсутствую|undeliver|delivery status)', re.I)
MAX_HDR = 400                                 # заголовков 1c@ за прогон (дальше — в следующий)
MAX_BODY = 3 * 1024 * 1024
DRY_KEEP = 200


def now(): return datetime.datetime.now(MSK)


def iso_(t): return t.strftime('%Y-%m-%dT%H:%M')


def p_iso(s): return datetime.datetime.strptime(str(s)[:16], '%Y-%m-%dT%H:%M').replace(tzinfo=MSK)   # Python 3.6: fromisoformat нет


def nn(s): return str(s or '').lower().replace('ё', 'е')


def stem(sn):
    """фамилия в любом падеже: «Сотрудник57/Сотрудник57/Сотрудник57» → «сотрудник9»"""
    s = nn(sn)
    return s[:-1] if len(s) > 5 and s[-1] in 'аяйь' else s


def rd_json(p, d):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except Exception: return d


def work_time(t, cfg):
    h0, h1 = (cfg.get('work') or [7, 19])[:2]
    return MC.workday(t.date()) and h0 <= t.hour < h1


def quiet(t):
    return MP.quiet(t) if MP else not (7 <= t.hour < 19)


def banned(pc, t, mail=None, name=None):
    if not MP or not pc: return False
    try: return MP.banned(pc, t.date(), mail=mail, name=name)
    except Exception: return False


def ddmm(s): return '%s.%s' % (s[8:10], s[5:7]) if s and len(s) >= 10 else str(s or '')


def lines_ru(n):
    n = int(n); r10, r100 = n % 10, n % 100
    return '%d %s' % (n, 'строка' if r10 == 1 and r100 != 11 else 'строки' if 2 <= r10 <= 4 and not 12 <= r100 <= 14 else 'строк')


def lines_gen(n):
    """«по 1 строке», «по 5 строкам»"""
    n = int(n)
    return '%d %s' % (n, 'строке' if n % 10 == 1 and n % 100 != 11 else 'строкам')


# REDACTED_B64_1 кто в работе
def active(P, t, cfg, st):
    """→ [(person, открытые строки сейчас)]: строки с from ≤ t, человек не ответил после своего start"""
    out = []
    for p in P:
        ls = [l for l in p.get('lines') or [] if p_iso(l.get('from') or '2000-01-01T00:00') <= t]
        if not ls: continue
        if answered(p, cfg, st): continue
        out.append((p, ls))
    return out


def p_start(p, cfg): return max(str(cfg.get('start') or ''), str(p.get('start') or ''))


def answered(p, cfg, st):
    d = (st.get('done') or {}).get(p['key'])
    return bool(d) and str(d.get('start') or '') == p_start(p, cfg)


def roles_hit(roles, text, subj=''):
    """кого закрывает ответ: руководитель — того, чья фамилия есть в тексте; свои строки — если в ответе нет фамилии его должника
    (Сотрудник4 пишет «по Сотрудник59…» — это ответ за Сотрудник59, не за себя) или в теме своя фамилия (ответ на своё письмо «Резервы — Сотрудник4»)"""
    tx = nn(subj + ' ' + text)
    lead = [p for role, p in roles if role == 'lead' and stem(p['key']) in tx]
    out = [('lead', p) for p in lead]
    for role, p in roles:
        if role == 'self' and (not lead or stem(p['key']) in nn(subj)): out.append(('self', p))
    return out


def mark_done(st, p, cfg, via, t, who='', x='', when=None):
    if answered(p, cfg, st): return False
    st.setdefault('done', {})[p['key']] = {'start': p_start(p, cfg), 'via': via, 't': when or iso_(t), 'seen': iso_(t), 'who': who[:80], 'x': str(x or '')[:600],
                                           'n': len(p.get('lines') or [])}
    return True


# REDACTED_B64_1 ответы: почта 1c@ (только чтение)
def pw_1c(L):
    try:
        with open(os.path.join(L, 'imap_1c'), encoding='utf-8') as f: return re.sub(r'\s+', '', f.read())
    except Exception: return ''


def imap_open():                              # тесты подменяют
    return imaplib.IMAP4_SSL(IMAP_HOST, 993, ssl_context=ssl.create_default_context())


def _all_mail(M):
    """папка Gmail «Вся почта» (флаг \\All) — письма, которые робот уже разложил по ярлыкам, тоже там; нет — INBOX"""
    typ, data = M.list()
    for line in data or []:
        s = line.decode('utf-8', 'replace') if isinstance(line, bytes) else str(line)
        m = re.match(r'\((?P<fl>[^)]*)\)\s+(?:"[^"]*"|NIL)\s+(?P<n>.+)$', s)
        if m and '\\all' in m.group('fl').lower():
            n = m.group('n').strip()
            return n[1:-1] if n.startswith('"') and n.endswith('"') else n
    return 'INBOX'


def _text(msg):
    try:
        b = msg.get_body(preferencelist=('plain', 'html'))
        tx = b.get_content() if b is not None else ''
        if b is not None and b.get_content_subtype() == 'html': tx = html.unescape(re.sub(r'<[^>]+>', ' ', tx))
        return re.sub(r'\s+', ' ', tx).strip()
    except Exception: return ''


def mail_scan(L, st, watch, since, res, log=lambda *a: None):
    """новые письма ящика 1c@ от адресов watch → [{'fr','t','s','x','rz'}]; st['imap'] = {'uv','last'} — с прошлого UID"""
    pw = pw_1c(L)
    if not pw: res['mail_read'] = 'нет пароля 1c@'; return []
    hits = []; S = st.setdefault('imap', {})
    M = imap_open()
    try:
        M.login(LOGIN_1C, pw)
        box = _all_mail(M)
        typ, _ = M.select('"%s"' % box, readonly=True)
        if typ != 'OK': res['mail_read'] = 'папка не открылась'; return []
        uv = (M.untagged_responses.get('UIDVALIDITY') or [b''])[0]
        uv = uv.decode() if isinstance(uv, bytes) else str(uv)
        if S.get('uv') != uv: S.clear(); S['uv'] = uv; S['last'] = 0
        last = int(S.get('last') or 0)
        if last: typ, d = M.uid('SEARCH', None, 'UID', '%d:*' % (last + 1))
        else: typ, d = M.uid('SEARCH', None, 'SINCE', since.strftime('%d-%b-%Y'))
        uids = sorted(int(u) for u in ((d or [b''])[0] or b'').split() if int(u) > last) if typ == 'OK' else []
        more = len(uids) > MAX_HDR; uids = uids[:MAX_HDR]
        want = []
        for i in range(0, len(uids), 100):
            typ, d = M.uid('FETCH', ','.join(str(u) for u in uids[i:i + 100]), '(UID RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE AUTO-SUBMITTED X-AUTOREPLY)])')
            for x in (d or []) if typ == 'OK' else []:
                if not isinstance(x, tuple): continue
                meta = x[0].decode('utf-8', 'replace') if isinstance(x[0], bytes) else str(x[0])
                mu = re.search(r'UID (\d+)', meta); sz = re.search(r'RFC822\.SIZE (\d+)', meta)
                h = email.message_from_bytes(x[1] or b'', policy=email.policy.default)
                fr = email.utils.parseaddr(str(h['From'] or ''))[1].lower()
                if mu and fr in watch: want.append((int(mu.group(1)), int(sz.group(1)) if sz else 0, h, fr))
        upto = uids[-1] if uids else 0
        for u, sz, h, fr in want:
            try:                                # 10.12.2026 ревью P4-32: сбой разбора одного письма не останавливает чтение остальных
                subj = re.sub(r'\s+', ' ', str(h['Subject'] or '')).strip()
                try: t = email.utils.parsedate_to_datetime(str(h['Date'])).astimezone(MSK)
                except Exception: t = None
                auto = AUTO.match(subj) or str(h['Auto-Submitted'] or 'no').lower() not in ('', 'no') or h['X-Autoreply']
                if auto: continue
                tx = ''
                if sz < MAX_BODY:
                    typ, d = M.uid('FETCH', str(u), '(BODY.PEEK[])')
                    raw = next((x[1] for x in d or [] if isinstance(x, tuple)), None) if typ == 'OK' else None
                    if raw: tx = _text(email.message_from_bytes(raw, policy=email.policy.default))
                hits.append({'fr': fr, 't': iso_(t) if t else '', 's': subj[:200], 'x': tx[:2000], 'rz': bool(RZ.search(subj) or RZ.search(tx)), 'u': u})
            except (imaplib.IMAP4.abort, OSError):  # связь оборвалась — указатель до этого письма, оно прочитается в следующий прогон
                upto = u - 1; res['mail_read'] = '1c@: обрыв связи на письме %d' % u; break
            except Exception as e:
                res.setdefault('mail_skip', []).append('%d: %s' % (u, e.__class__.__name__))
        if uids: S['last'] = max(int(S.get('last') or 0), upto)
        if str(res.get('mail_read') or '').startswith('1c@: обрыв'): return hits
        res['mail_read'] = 'ещё есть' if more else 'ok'
    except imaplib.IMAP4.error as e:
        res['mail_read'] = '1c@: %s' % str(e)[:120]
    finally:
        try: M.logout()
        except Exception: pass                # ошибка выхода не отменяет прочитанное
    return hits


# REDACTED_B64_1 MAX
def max_cfg(L):
    M = os.path.join(os.path.dirname(L), '.fabrika_max')
    c = rd_json(os.path.join(M, 'config.json'), {}) or {}
    g = rd_json(os.path.join(M, 'groups.json'), {}) or {}
    cid = next((k for k, v in g.items() if isinstance(v, dict) and v.get('on') and not v.get('channel') and MC.GROUP_TITLE.search(str(v.get('title') or ''))), None)
    return M, c.get('token') or '', (c.get('owner') or {}).get('user_id'), (c.get('bot') or {}).get('user_id'), cid


def group_msgs(token, cid, M, st, res):
    """последние 100 сообщений группы (каждый прогон) + раз в день история max_hist.py — для «последнего сообщения человека»"""
    out = []
    code, j = MC.api(token, 'GET', '/messages', {'chat_id': cid, 'count': 100})
    if code == 200 and isinstance(j, dict): out = [MC.norm_msg(x) for x in j.get('messages') or []]
    else: res.setdefault('err', []).append('группа: MAX %s' % code)
    day = now().date().isoformat()
    if st.get('ha_day') != day:
        H = rd_json(os.path.join(M, 'history_all.json'), {}) or {}
        lo = int((now() - datetime.timedelta(days=60)).timestamp() * 1000)
        out += [m for m in (H.get('msgs') or {}).values() if int(m.get('ts') or 0) >= lo]
        st['ha_day'] = day
    lm = st.setdefault('last_mid', {})
    for m in out:
        u = str(m.get('uid') or '')
        if not u or m.get('bot') or not m.get('mid'): continue
        if int(m.get('ts') or 0) > int((lm.get(u) or [0])[0]): lm[u] = [int(m['ts']), m['mid']]
    return out


def send(ctx, kind, q, text, reply=None, fmt=None):
    """сообщение MAX; on=false — только dry. → (код, ответ) ; тихие часы — (0, None)"""
    t = ctx['t']
    if quiet(t): return 0, None
    if not ctx['on']:
        dry(ctx['st'], t, kind, json.dumps(q, ensure_ascii=False), text); return 200, {'dry': True}
    body = {'text': text[:3990]}
    if fmt: body['format'] = fmt
    if reply: body['link'] = {'type': 'reply', 'mid': reply}
    code, j = MC.api(ctx['token'], 'POST', '/messages', q, body)
    if fmt and code == 400:                                   # разметка не принята — тот же текст без тегов
        body.pop('format', None); body['text'] = re.sub(r'<[^>]+>', '', text)[:3990]
        code, j = MC.api(ctx['token'], 'POST', '/messages', q, body)
    if not (code and 200 <= code < 300) and code not in (403, 404):
        ctx['res'].setdefault('err', []).append('%s: MAX %s' % (kind, code))
    return code, j


def dry(st, t, kind, to, text):
    st.setdefault('dry', []).append({'t': iso_(t), 'kind': kind, 'to': str(to)[:120], 'text': str(text)[:1000]})
    st['dry'] = st['dry'][-DRY_KEEP:]


# REDACTED_B64_1 тексты
def _l1(l):
    return '%s от %s · %s · %s · %s шт.' % (l.get('doc'), ddmm(l.get('date')), (l.get('nom') or '')[:40].strip(), (l.get('ka') or '—')[:40], ('%g' % float(l.get('q') or 0)))


def dm_text(p, ls, cfg):
    k = int(cfg.get('dm_lines') or 5)
    hi = '%s, добрый день' % p['first'] if p.get('first') else 'Добрый день'
    rows = '\n'.join('%d) %s%s' % (i, _l1(l), (' — ' + l['ask']) if l.get('st') == 'непонятно' and l.get('ask') else '') for i, l in enumerate(ls[:k], 1))
    more = ('\n…и ещё %s — полный список в письме.' % lines_ru(len(ls) - k)) if len(ls) > k else ''
    return ('⚠️ %s. По резервам нет ответа по %s:\n%s%s\n\nПо каждой строке нужен ответ: «отгружено ДД.ММ», «снять резерв» или «отгрузка ДД.ММ, оплата есть».\n'
            'Сообщения будут приходить каждые %d минут, пока не придёт ответ. Ответить: письмом на %s с темой «Резервы — %s», '
            'в группе «Коммерческий отдел» со словом «резерв» или здесь.\n\n%s'
            % (hi, lines_gen(len(ls)), rows, more, int(cfg.get('dm_every') or 10), cfg.get('answer_to'), p['key'], cfg.get('sig')))


def fb_text(p, ls, cfg):
    nm = (p.get('first') or '').split()[0] if p.get('first') else p['key']
    return ('⚠️ %s, по резервам нет ответа по %s (список — в письме на вашу почту). Ответьте, пожалуйста, здесь со словом «резерв» '
            'или письмом на %s с темой «Резервы — %s». Напоминание — каждые %d минут, пока нет ответа.\n%s'
            % (nm, lines_gen(len(ls)), cfg.get('answer_to'), p['key'], int(cfg.get('fb_every') or 10), cfg.get('sig')))


def grp_text(act, t, cfg):
    rows = '\n'.join('• <b>%s</b> — %s' % (html.escape(p['short']), lines_ru(len(ls))) for p, ls in sorted(act, key=lambda x: -len(x[1])))
    return ('📋 Резервы без ответа на %s:\n%s\n\nКаждому — личное сообщение раз в %d минут и письма, руководителям — письма, пока нет ответа. '
            'Ответ — письмом на %s с темой «Резервы — фамилия» или здесь со словом «резерв».\n%s'
            % (t.strftime('%d.%m %H:%M'), rows, int(cfg.get('dm_every') or 10), html.escape(cfg.get('answer_to') or ''), html.escape(cfg.get('sig') or '')))


def _full(ls):
    return '\n'.join('%d) [%s] %s от %s · %s%s · %s · %s · %s шт. — %s'
                     % (i, 'больше 30 дней' if l.get('cat') == 'B1' else '8–30 дней', l.get('doc'), ddmm(l.get('date')), (l.get('nom') or '').strip(),
                        (' (%s)' % l['ch'].strip()) if l.get('ch') else '', l.get('ka') or '—', (l.get('wh') or '').strip(), '%g' % float(l.get('q') or 0), l.get('ask'))
                     for i, l in enumerate(ls, 1))


def mail_text(p, ls, cfg, n):
    hi = '%s, добрый день.' % p['first'] if p.get('first') else 'Добрый день.'
    return ('%s\n\nПо поручению Т. В. Сотрудник20: по резервам в 1С от вас нет ответа по %s (напоминание №%d). По каждой строке нужен ответ: '
            '«отгружено ДД.ММ», «снять резерв» (и снять его в 1С) или «отгрузка ДД.ММ, оплата есть».\n\n%s\n\n'
            'Ответьте, пожалуйста, на это письмо (на %s, тема «Резервы — %s») или в группе «Коммерческий отдел» со словом «резерв». '
            'Пока ответа нет, напоминания приходят сюда и в MAX%s.\n\n%s'
            % (hi, lines_gen(len(ls)), n, _full(ls), cfg.get('answer_to'), p['key'], ', письма — вашему руководителю' if (p.get('lead') or {}).get('mail') else '', cfg.get('sig')))


def lead_text(p, ls, cfg, n):
    ld = p['lead']
    return ('%s, добрый день.\n\nНевыполненное поручение Т. В. Сотрудник20 по резервам: %s не ответил(а) по %s (письмо №%d вам по этому сотруднику). '
            'Напоминания сотруднику уходят каждые 10 минут в MAX и письмами — ответа нет.\n\nПрошу сегодня одно из двух:\n'
            '1) письменное объяснение — почему строки не закрыты, и план закрытия по каждой строке (дата), — ответом на это письмо;\n'
            '2) или закрыть строки: подойти к сотруднику, снять резерв или отгрузить и ответить по каждой строке.\n'
            'И сделать так, чтобы это не повторялось.\n\nЛюбой ответ на это письмо (на %s, со словом «резерв» и фамилией сотрудника) '
            'останавливает напоминания по нему.\n\nСтроки:\n%s\n\n%s'
            % (ld.get('first') or ld.get('short'), p.get('fio') or p['short'], lines_gen(len(ls)), n, cfg.get('answer_to'), _full(ls), cfg.get('sig')))


# REDACTED_B64_1 почта: интервал и потолок
def mail_plan(act, st, t, cfg, on):
    """→ (интервал должнику, интервал руководителю) в минутах; None — писем больше нет (потолок или нет адресов)"""
    md = st.setdefault('mail_day', {})
    if md.get('d') != t.date().isoformat(): md.clear(); md.update({'d': t.date().isoformat(), 'on': 0, 'dry': 0})
    left = int(cfg.get('mail_cap') or 300) - int(md.get('on' if on else 'dry') or 0)
    W = sum((1 if p.get('mail') else 0) + (2 if (p.get('lead') or {}).get('mail') else 0) for p, _ in act)
    if left <= 0 or not W: return None
    h1 = (cfg.get('work') or [7, 19])[1]
    rem = max(10.0, (t.replace(hour=h1, minute=0, second=0, microsecond=0) - t).total_seconds() / 60.0)
    I = rem * W / float(left)
    return max(float(cfg.get('mail_min') or 10), I), max(float(cfg.get('lead_min') or 5), I / 2.0)


def due(last, every, t):
    return not last or (t - p_iso(last)).total_seconds() >= every * 60 - 90         # 90 с — запас на неровный cron


def put_mail(ctx, mail_send, kind, subj, text, to):
    """письмо в очередь (mail_q) — по одному адресату, без копий; счётчик суток. → True, если ушло (или dry)"""
    st, t, cfg = ctx['st'], ctx['t'], ctx['cfg']
    md = st['mail_day']; k = 'on' if ctx['on'] else 'dry'
    if int(md.get(k) or 0) >= int(cfg.get('mail_cap') or 300):
        md.setdefault('cap_t', iso_(t)); return False
    if quiet(t) or not to or to.lower() in OWNER_MAILS: return False
    if not ctx['on']:
        dry(st, t, kind, to, subj + '\n' + text); md['dry'] = int(md.get('dry') or 0) + 1; return True
    if mail_send is None: ctx['res'].setdefault('err', []).append('%s: нет mail_send' % kind); return False
    r = str(mail_send(subj, text, [to], []))
    if r.startswith('ok'):                                    # 10.12.2026 ревью P4-40: «ok (очередь, уже есть)» — то же письмо ждёт отправки: не ставить его каждый прогон
        if 'уже' not in r: md['on'] = int(md.get('on') or 0) + 1
        return True
    if r.startswith('дубль'): return True                    # ревью P4-40: то же письмо уже отправлено за последние часы — ушло, не ошибка и не новое в счётчике
    ctx['res'].setdefault('err', []).append('%s: %s' % (kind, r[:100])); return False


# REDACTED_B64_1 прогон
def run(L, log, jload, jsave, publish, iso, mail_send=None):
    D = rd_json(DATA, None)
    if not isinstance(D, dict) or not D.get('people'): return {'state': 'нет rez_push.json'}
    cfg = D.get('cfg') or {}; P = D['people']; on = bool(cfg.get('on'))
    t = now(); res = {'t': iso(t), 'on': on}
    st = jload(STN, {}) or {}
    for k, d in (('p', {}), ('done', {}), ('dry', [])): st.setdefault(k, d)
    # 10.12.2026 ревью P4-33: смена пробный ↔ боевой — счётчики, отметки времени и номера писем по людям начинаются заново
    #   (иначе первое настоящее письмо выходит с «№6», а отметка первого сообщения из пробы засчитывает ответом более старое сообщение)
    if 'mode' in st and bool(st['mode']) != on:
        st['p'] = {}; st.pop('grp', None); st.pop('n_grp', None); st['mode_switch'] = iso_(t)
    st['mode'] = on
    save = lambda: jsave(STN, st)
    ctx = {'st': st, 't': t, 'on': on, 'res': res, 'cfg': cfg, 'token': ''}
    pc = MP.load_cfg() if MP else {}
    # стоп-список Claude (фамилии) — в любое время
    for x in (rd_json(STOP, {}) or {}).get('stop') or []:
        sn = x.get('who') if isinstance(x, dict) else x
        p = next((q for q in P if nn(q['key']) == nn(sn)), None)
        if p and mark_done(st, p, cfg, 'claude', t, 'Claude', (x.get('why') if isinstance(x, dict) else '') or 'rez_push_stop.json'): res.setdefault('stopped', []).append(p['key'])
    if not work_time(t, cfg):
        res['state'] = 'ok'; res['pause'] = 'выходной' if not MC.workday(t.date()) else 'тихие часы'
        res.update(summary(P, st, t, cfg, on)); save(); return res
    act = active(P, t, cfg, st)
    # 10.12.2026 ревью P4-30: ответ читаем от всех, кто ещё не ответил, — и от тех, чьи строки ещё не наступили (ответ заранее не теряется)
    pend = [(p, None) for p in P if not answered(p, cfg, st)]
    # 1) ответы: почта 1c@
    watch = {}
    for p, _ in pend:
        for m in p.get('mails') or ([p['mail']] if p.get('mail') else []): watch.setdefault(m.lower(), []).append(('self', p))
        lm = (p.get('lead') or {}).get('mail')
        if lm: watch.setdefault(lm.lower(), []).append(('lead', p))
    if watch:
        since = p_iso(cfg.get('start') or iso_(t))
        try: hits = mail_scan(L, st, set(watch), since, res, log)
        except Exception as e: hits = []; res['mail_read'] = 'ошибка: %s %s' % (e.__class__.__name__, str(e)[:100])
        # 10.12.2026 ревью P4-32: сбой чтения 1c@ — в ошибки участка (тревога), счёт сбоев подряд; после cfg.mail_fail_pause сбоев — письма руководителям на паузе
        if res.get('mail_read') in ('ok', 'ещё есть'): st['mail_fail'] = 0
        else:
            st['mail_fail'] = int(st.get('mail_fail') or 0) + 1
            res.setdefault('err', []).append('чтение ответов 1c@: %s (сбой подряд №%d)' % (str(res.get('mail_read'))[:100], st['mail_fail']))
        for h in hits:
            if not h.get('rz'): continue
            for role, p in roles_hit(watch.get(h['fr'], []), h['x'], h['s']):
                if h['t'] and h['t'] < p_start(p, cfg): continue
                if mark_done(st, p, cfg, 'mail' if role == 'self' else 'mail_lead', t, h['fr'], h['s'] + ' | ' + h['x'][:500], h['t']):
                    res.setdefault('stopped', []).append(p['key'])
    # 2) ответы: группа и личные чаты (MAX)
    M, token, owner, bot, cid = max_cfg(L)
    ctx['token'] = token
    if token and cid:
        G = group_msgs(token, cid, M, st, res)
        luid = {}
        for p, _ in pend:                                    # 10.12.2026 ревью P4-30: все, кто ещё не ответил
            for u in p.get('uids') or []: luid.setdefault(str(u), []).append(('self', p))
        for p, _ in pend:
            lp = next((q for q in P if q['key'] == (p.get('lead') or {}).get('key')), None)
            for u in (lp or {}).get('uids') or []: luid.setdefault(str(u), []).append(('lead', p))
        for m in sorted(G, key=lambda z: int(z.get('ts') or 0)):
            if m.get('bot') or not RZ.search(m.get('text') or ''): continue
            for role, p in roles_hit(luid.get(str(m.get('uid') or ''), []), m.get('text') or ''):
                tm = iso_(datetime.datetime.fromtimestamp(int(m['ts']) / 1000, MSK))
                if tm < p_start(p, cfg): continue
                if mark_done(st, p, cfg, 'group' if role == 'self' else 'group_lead', t, m.get('name') or '', m.get('text'), tm):
                    res.setdefault('stopped', []).append(p['key'])
        for p, _ in pend:                                    # личный чат с ботом: любое сообщение человека после нашего
            ps = st['p'].get(p['key']) or {}
            if not ps.get('dlg') or answered(p, cfg, st): continue
            code, j = MC.api(token, 'GET', '/messages', {'chat_id': ps['dlg'], 'count': 20})
            if code != 200 or not isinstance(j, dict): continue
            for m in sorted((MC.norm_msg(x) for x in j.get('messages') or []), key=lambda z: z['ts']):
                tm = iso_(datetime.datetime.fromtimestamp(int(m['ts']) / 1000, MSK))
                if m.get('bot') or str(m.get('uid')) not in [str(u) for u in p.get('uids') or []]: continue
                if tm < max(p_start(p, cfg), ps.get('dm1') or '') or (m.get('text') or '').strip().startswith('/') or not (m.get('text') or '').strip(): continue
                if mark_done(st, p, cfg, 'dm', t, m.get('name') or '', m.get('text'), tm): res.setdefault('stopped', []).append(p['key'])
                break
    else: res['max'] = 'нет токена или группы «Коммерческий отдел»'
    save()
    act = active(P, t, cfg, st)
    act = [(p, ls) for p, ls in act if not banned(pc, t, p.get('mail'), p.get('max') or p['key'])]
    res['n'] = len(act)
    n_dm = n_fb = n_mail = n_lead = 0
    # 3) MAX: лично / ответом в группе
    if token or not on:
        for p, ls in act:
            ps = st['p'].setdefault(p['key'], {})
            u = p.get('dm_uid')
            can = bool(u) and str(u) != str(owner) and not ps.get('dm_off')
            if can and due(ps.get('dm'), int(cfg.get('dm_every') or 10), t):
                code, j = send(ctx, 'dm', {'user_id': u}, dm_text(p, ls, cfg))
                if code and 200 <= code < 300:
                    ps['dm'] = iso_(t); ps['n_dm'] = int(ps.get('n_dm') or 0) + 1; ps.setdefault('dm1', iso_(t)); n_dm += 1
                    rc = ((((j or {}).get('message') or {}).get('recipient') or {}).get('chat_id'))
                    if rc: ps['dlg'] = rc
                    save()
                elif code in (403, 404): ps['dm_off'] = 1; ps['dm_err'] = 'MAX %s — нет диалога с ботом' % code; can = False
            if can: continue                                 # лично — да; ответом в группе — только тем, кому лично нельзя
            mid = next((st['last_mid'][str(x)][1] for x in sorted(p.get('uids') or [], key=lambda x: -int((st.get('last_mid') or {}).get(str(x), [0])[0]))
                        if str(x) in (st.get('last_mid') or {})), None)
            if mid and cid and due(ps.get('fb'), int(cfg.get('fb_every') or 10), t):
                code, j = send(ctx, 'group_reply', {'chat_id': cid}, fb_text(p, ls, cfg), reply=mid)
                if code and 200 <= code < 300: ps['fb'] = iso_(t); ps['n_fb'] = int(ps.get('n_fb') or 0) + 1; n_fb += 1; save()
        # 4) группа: список раз в час
        if act and cid and due(st.get('grp'), int(cfg.get('grp_every') or 60), t):
            code, j = send(ctx, 'group', {'chat_id': cid}, grp_text(act, t, cfg), fmt='html')
            if code and 200 <= code < 300: st['grp'] = iso_(t); st['n_grp'] = int(st.get('n_grp') or 0) + 1; save()
    # 5) письма
    plan = mail_plan(act, st, t, cfg, on)
    run_cap = int(cfg.get('mail_run') or 4)                  # 10.12.2026 ревью P4-31: писем за прогон не больше (бот Google берёт 5 за проход)
    lead_pause = int(st.get('mail_fail') or 0) >= int(cfg.get('mail_fail_pause') or 3)   # ревью P4-32: ответы не читаются — руководителям не пишем
    if lead_pause: res['lead_pause'] = 'письма руководителям на паузе: ответы из 1c@ не читаются %d прогонов подряд' % st['mail_fail']
    if plan:
        Im, Il = plan; res['every'] = [round(Im), round(Il)]
        for p, ls in act:
            if n_mail + n_lead >= run_cap: res['run_cap'] = run_cap; break
            ps = st['p'].setdefault(p['key'], {})
            if p.get('mail') and due(ps.get('mail'), Im, t):
                n = int(ps.get('n_mail') or 0) + 1
                if put_mail(ctx, mail_send, 'mail', 'Резервы — %s: нет ответа по %s (№%d)' % (p['key'], lines_gen(len(ls)), n), mail_text(p, ls, cfg, n), p['mail']):
                    ps['mail'] = iso_(t); ps['n_mail'] = n; n_mail += 1; save()
            ld = p.get('lead') or {}
            if n_mail + n_lead >= run_cap: res['run_cap'] = run_cap; break
            if ld.get('mail') and not lead_pause and not banned(pc, t, ld['mail'], ld.get('short')) and due(ps.get('lead'), Il, t):
                n = int(ps.get('n_lead') or 0) + 1
                if put_mail(ctx, mail_send, 'lead', 'Невыполненное поручение по резервам: %s, %s (№%d)' % (p.get('fio') or p['short'], lines_ru(len(ls)), n),
                            lead_text(p, ls, cfg, n), ld['mail']):
                    ps['lead'] = iso_(t); ps['n_lead'] = n; n_lead += 1; save()
    res.update({'dm': n_dm, 'fb': n_fb, 'mail': n_mail, 'lead': n_lead})
    res.update(summary(P, st, t, cfg, on))
    save()
    try: publish('rez.bin', rez_bin(P, st, t, cfg, on))
    except Exception as e: res.setdefault('err', []).append('rez.bin: %s' % e.__class__.__name__)
    res['state'] = 'ok' if not res.get('err') else 'ошибка: %s' % '; '.join(res['err'])[:200]
    if n_dm or n_fb or n_mail or n_lead or res.get('stopped'):
        log('резервы:', 'лично', n_dm, '; в группе', n_fb, '; писем', n_mail, '+ руководителям', n_lead, '; ответили', ', '.join(res.get('stopped') or []) or '—', '' if on else '(dry)')
    return res


def summary(P, st, t, cfg, on):
    act = active(P, t, cfg, st)
    md = st.get('mail_day') or {}
    k = 'on' if on else 'dry'
    sent = int(md.get(k) or 0) if md.get('d') == t.date().isoformat() else 0
    done = [p['key'] for p in P if answered(p, cfg, st)]
    line = 'Резервы%s: без ответа %d (%s строк)%s; ответили %d%s; писем сегодня %d из %d%s' % (
        '' if on else ' (проверка, ничего не отправлено)', len(act), sum(len(ls) for _, ls in act),
        (' — ' + ', '.join('%s %d' % (p['key'], len(ls)) for p, ls in sorted(act, key=lambda x: -len(x[1])))) if act else '',
        len(done), (' (%s)' % ', '.join(done)) if done else '', sent, int(cfg.get('mail_cap') or 300),
        ('; потолок писем достигнут в %s — до завтра только MAX' % md['cap_t'][11:16]) if md.get('cap_t') and md.get('d') == t.date().isoformat() else '')
    return {'line': line, 'open': len(act), 'answered': len(done), 'mail_today': sent}


def rez_bin(P, st, t, cfg, on):
    """для портала и сводки владельцу: кто в работе, сколько ушло, кто ответил (ответ — разбирает Claude)"""
    A = dict((p['key'], ls) for p, ls in active(P, t, cfg, st))
    rows = []
    for p in P:
        ps = (st.get('p') or {}).get(p['key']) or {}
        d = (st.get('done') or {}).get(p['key']) if answered(p, cfg, st) else None
        rows.append({'who': p['short'], 'lines': len(A.get(p['key']) or []), 'all': len(p.get('lines') or []), 'lead': (p.get('lead') or {}).get('short') or 'Т. В.',
                     'dm': int(ps.get('n_dm') or 0), 'fb': int(ps.get('n_fb') or 0), 'mail': int(ps.get('n_mail') or 0), 'lead_mail': int(ps.get('n_lead') or 0),
                     'ids': [l['id'] for l in A.get(p['key']) or []], 'no_mail': not p.get('mail'), 'no_max': not p.get('uids'), 'dm_off': bool(ps.get('dm_off')) or not p.get('dm_uid'),
                     'ans': ({'via': d['via'], 't': d['t'], 'who': d.get('who'), 'x': re.sub(r'(\+7|\b8)[\s(-]*\d{3}[\s)-]*\d{3}[\s-]*\d{2}[\s-]*\d{2}\b', '[тел.]', d.get('x') or '')[:400]} if d else None)})
    return {'v': 1, 't': iso_(t), 'on': on, 'start': cfg.get('start'), 'rows': rows, 'mail_day': st.get('mail_day'), 'grp': st.get('grp'),
            'line': summary(P, st, t, cfg, on)['line']}
