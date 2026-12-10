# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — раздел «Продажи» портала: отчёты офисов продаж (27.10.2026).
Пользователь: «добавь раздел продажи, выложи там отчёты из группы MAX и моей основной почты, сводные по филиалам»;
основная почта — user4@example.org; период — с 01.10 и дальше каждый день.

Запуск — из live.py (cron хостинга раз в 10 минут), без Claude:
 1) группа MAX «Коммерческий отдел»: выгрузка за октябрь (~/.fabrika_max/export/<chat>_2026-10-01_2026-10-31.json) и каждый запуск —
    последние 100 сообщений через API MAX (токен — ~/.fabrika_max/config.json, никуда не выводится); всё — в ~/.fabrika_max/sales_msgs.json;
 2) ящик itm@ — только чтение (EXAMINE, BODY.PEEK): письма с адресов офисов продаж с 01.10, раз в 30 минут;
 3) по каждому офису продаж: ежедневные отчёты (вечернее сообщение менеджера со списком клиентов, правило группы с 07.10),
    сдача по рабочим дням, письма → st/sales.bin (зашифровано, как st/ls.bin)."""
import datetime, email, email.policy, email.utils, imaplib, json, os, re, ssl, time

def _sday_keep(days):
    """19.11.2026, Т. В.: «данные некорректные» — октябрь на портале 121,45 вместо 124,52: срез «последние 40 дней» выбросил 01.10.
    Держим все дни с 1-го числа прошлого месяца (месяц на портале — всегда целиком), но не больше 70 дней."""
    ks = sorted(days)
    if not ks: return {}
    y, m = int(ks[-1][:4]), int(ks[-1][5:7]); y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    start = '%04d-%02d-01' % (y, m)
    return dict((k, days[k]) for k in ks if k >= start and k in ks[-70:])

def _rd(p, mode='r', **kw):   # 14.11.2026: CodeQL py/file-not-closed — файл читается и сразу закрывается
    with open(p, mode, **kw) as _f: return _f.read()
import mx_ctl as MC, itm as IT

SINCE = datetime.date(2026, 10, 1)
RULE_FROM = datetime.date(2026, 10, 7)          # «где отчёты ежедневные» 06.10, правило М. Сотрудник4 — с 07.10
MSK = MC.MSK
# офис продаж: ключ, название, имя в MAX (рег. выражение), признаки в тексте, адреса почты
OPS = [
    ('ekb', 'ОП Екатеринбург', r'^Сотрудник47$|Сотрудник56', r'\bЕКБ\b|Екатеринбург', ('user54@example.org', 'user55@example.org')),
    ('sam', 'ОП Самара', r'Сотрудник59', r'\bСамар', ('user56@example.org', 'user57@example.org')),
    ('nn', 'ОП Нижний Новгород', r'Сотрудник57', r'\bНН\b|Нижн\w* Новгород', ('user58@example.org', 'user59@example.org')),
    ('krd', 'ОП Краснодар', r'Сотрудник39|Сотрудник23', r'склад\w* Краснодар|\bОП Краснодар', ('user60@example.org', 'user12@example.org')),
    ('sim', 'ОП Симферополь', r'Сотрудник62', r'Симферопол|\bКрым', ('user61@example.org', 'user62@example.org')),
    ('msk', 'ОП Москва', r'Сотрудник9', r'\bОП Москва', ('user25@example.org',)),
    # 02.11.2026, замечания Т. В.: «Узбекистан исключи из всего портала» — офис не показывается (исходная переписка не трогается)
    # ('uz', 'Узбекистан', r'Сотрудник53|Имя6|Fakhriddin|Employee6', r'Узбекистан|Ташкент', ('user63@example.org',)),
    ('net', 'Сеть офисов продаж', r'Сотрудник4', r'', ('user9@example.org', 'user53@example.org')),
]
MGR_RX = {k: re.compile(rx) for k, _, rx, _, _ in OPS}
# 10.12.2026, Т. В.: уволившиеся — не в строке менеджеров офиса и без фамилии в старых отчётах (дела переданы — кто ведёт).
#   Отчёты остаются в своём офисе (op_of по-прежнему узнаёт автора). Тот же список — build/former_staff.py
FORMER = [(re.compile(r'Сотрудник39'), 'уволившийся менеджер (дела ведёт Сотрудник4 М. И.)')]


def _who(name):
    for rx, lab in FORMER:
        if rx.search(name or ''): return lab
    return name or ''
HEAD_RE = re.compile(r'^\s*ОП\s+[А-ЯЁA-Z][\w\- ]{2,30}?\s+(\d{1,2})\.(\d{1,2})')
MAIL_EVERY = 30 * 60


def op_of(name, text):
    for k, title, nre, tre, _ in OPS:
        if nre and re.search(nre, name or '', re.I): return k
    for k, title, nre, tre, _ in OPS:
        if tre and re.search(tre, (text or '')[:400]): return k
    return None


def is_report(m):
    """вечернее сообщение менеджера ОП со списком клиентов: от 600 знаков после 15:00, строк от 6 (так считались отчёты за 07–26.10)"""
    t = (m.get('text') or '').strip()
    if m.get('bot') or len(t) < 300: return False
    if HEAD_RE.match(t): return True
    lines = [x for x in re.split(r'\n+', t) if x.strip()]
    hour = datetime.datetime.fromtimestamp(m['ts'] / 1000, MSK).hour
    return hour >= 15 and ((len(t) >= 600 and len(lines) >= 6) or (len(t) >= 450 and len(lines) >= 8))


def rep_day(m):
    """день отчёта: «ОП Симферополь 07.10» в начале — эта дата; утром до 10:00 — предыдущий рабочий день"""
    dt = datetime.datetime.fromtimestamp(m['ts'] / 1000, MSK)
    h = HEAD_RE.match(m.get('text') or '')
    if h:
        try:
            d = datetime.date(dt.year, int(h.group(2)), int(h.group(1)))
            if d <= dt.date(): return d
        except ValueError:
            # намеренно: неверная дата в заголовке заменяется расчётом даты по времени сообщения ниже.
            pass
    d = dt.date()
    if dt.hour < 10:
        d -= datetime.timedelta(days=1)
        while not MC.workday(d): d -= datetime.timedelta(days=1)
    return d


def max_part(L, st, res):
    home = os.path.dirname(L); M = os.path.join(home, '.fabrika_max')
    try:
        cfg = json.loads(_rd(os.path.join(M, 'config.json'), encoding='utf-8'))
    except Exception: res['max'] = 'нет настроек бота MAX'; return {}
    token = cfg.get('token') or ''
    try:
        with open(os.path.join(M, 'groups.json'), encoding='utf-8') as _cg1_file_2:
            groups = json.load(_cg1_file_2)
    except Exception: groups = {}
    cid = next((k for k, v in groups.items() if v.get('on') and MC.GROUP_TITLE.search(str(v.get('title') or ''))), None)
    if not token or not cid: res['max'] = 'нет токена или группы'; return {}
    ap = os.path.join(M, 'sales_msgs.json')
    try:
        with open(ap, encoding='utf-8') as _cg1_file_3:
            arch = json.load(_cg1_file_3)
    except Exception: arch = {}
    if not arch:
        for f in sorted(os.listdir(os.path.join(M, 'export'))) if os.path.isdir(os.path.join(M, 'export')) else []:
            if not f.startswith(str(cid) + '_'): continue
            try:
                with open(os.path.join(M, 'export', f), encoding='utf-8') as _cg2_file_1:
                    for x in json.load(_cg2_file_1).get('messages') or []:
                        mid = str(x.get('mid') or '')
                        if mid: arch[mid] = {'ts': int(x.get('ts') or 0), 'mid': mid, 'uid': x.get('uid'), 'name': x.get('from') or '', 'bot': bool(x.get('bot')), 'text': str(x.get('text') or '')}
            except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    code, j = MC.api(token, 'GET', '/messages', {'chat_id': cid, 'count': 100})
    if code == 200:
        for m in (j.get('messages') or []):
            x = MC.norm_msg(m)
            if x['mid']: arch[x['mid']] = {k: x[k] for k in ('ts', 'mid', 'uid', 'name', 'bot', 'text')}
        res['max'] = 'ok'
    else: res['max'] = 'MAX: %s' % code
    cut = int(datetime.datetime.combine(SINCE, datetime.time(0), MSK).timestamp() * 1000)
    arch = {k: v for k, v in arch.items() if v.get('ts', 0) >= cut}
    tmp = ap + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: json.dump(arch, f, ensure_ascii=False)
    os.chmod(tmp, 0o600); os.replace(tmp, ap)
    return arch


def mail_part(L, CFG, st, res, budget=60):
    """письма с адресов офисов продаж в itm@ с 01.10 — только чтение"""
    keep = st.setdefault('mail', {})
    if time.time() - (st.get('mail_ts') or 0) < MAIL_EVERY: return keep
    # 30.10.2026: read="1c" — письма офисов берутся из ящика 1c@ (туда их пересылает правило в itm@); itm@ не открывается
    box1c = IT.only_1c()
    if IT.gas(): res['mail'] = IT.OFF; return keep         # 29.10.2026: read="gas" — письма офисов из itm@ не читаются (остаются прежние)
    if box1c:
        import itm_arch as IA
        host, pw, me = 'imap.gmail.com', IA.pw_1c(L), (CFG.get('mail_1c') or 'user1@example.org').lower()
        if not pw: res['mail'] = 'нет пароля 1c@'; return keep
    else:
        if IT.off(): res['mail'] = IT.off_text(); return keep   # 03.12.2026 ревью п.1a: itm@ не открываем, если mail_cfg.json не прочитан или режим не задан
        host, pw, me = IT.HOST, IT.password(L), (CFG.get('itm_mail') or 'user4@example.org').lower()
        if not pw: res['mail'] = 'нет пароля itm@'; return keep
    addrs = {a: k for k, _, _, _, al in OPS for a in al}
    mids = {v.get('mid') for v in keep.values() if isinstance(v, dict) and v.get('mid')}
    skip1c = set(st.get('skip1c') or [])
    t0 = time.time()
    class _NoLock:
        def close(self): pass
    lk = _NoLock() if box1c else IT.imap_lock(L, 20)       # 30.10.2026 аудит P17: общий замок входа в ящик itm@ (1c@ — другой ящик)
    if lk is None: res['mail'] = IT.BUSY; return keep
    try: M = imaplib.IMAP4_SSL(host, 993, ssl_context=ssl.create_default_context())
    except BaseException:
        lk.close(); raise
    try:
        M.login(me, pw)
        for raw, name, flags in IT.folders(M):
            if any(f in flags for f in IT.SKIP_FLAGS) or IT.SKIP_NAMES.match(name.strip()): continue
            if box1c and raw.upper() != 'INBOX' and not name.startswith('Портал'): continue   # 1c@ (Gmail): «Входящие» и метки «Портал/…»
            if time.time() - t0 > budget: res['mail_partial'] = True; break
            typ, _ = M.select('"%s"' % raw, readonly=True)
            if typ != 'OK': continue
            for a in addrs:
                typ, data = M.uid('SEARCH', None, 'SINCE', SINCE.strftime('%d-%b-%Y'), 'FROM', '"%s"' % a)
                for u in (data[0] or b'').split() if typ == 'OK' else []:
                    key = ('1c:' if box1c else '') + '%s:%s' % (raw, u.decode())     # 30.10.2026: ключи 1c@ отдельно от itm@
                    if key in keep or key in skip1c: continue
                    typ, d = M.uid('FETCH', u, '(RFC822.SIZE BODY.PEEK[])')
                    full = next((x[1] for x in d or [] if isinstance(x, tuple)), None)
                    if not full or len(full) > 25 * 1024 * 1024: continue
                    msg = email.message_from_bytes(full, policy=email.policy.default)
                    n, frm = IT.addr(msg['From'])
                    if frm not in addrs: continue
                    mid = str(msg['Message-ID'] or '').strip()[:200]
                    if box1c and mid and mid in mids: skip1c.add(key); continue      # 30.10.2026: уже было из itm@ (до переключения) — второй раз не считать
                    try: t = email.utils.parsedate_to_datetime(msg['Date']).astimezone(MSK).strftime('%Y-%m-%dT%H:%M')
                    except Exception: t = ''
                    txt = IT.fresh_part(IT.body_text(msg) or '')
                    if mid: mids.add(mid)
                    keep[key] = {'k': addrs[frm], 't': t, 'fr': frm, 'n': n[:60], 's': IT.clean(msg['Subject']).strip()[:200], 'mid': mid,
                                 'x': re.sub(r'\n{3,}', '\n\n', txt).strip()[:4000], 'a': [x for x in IT.att_names(msg)][:12], 'f': name}
        res['mail'] = 'ok' + (' (1c@)' if box1c else '')
        st['mail_ts'] = time.time()
        if box1c: st['skip1c'] = sorted(skip1c)[-2000:]
    except imaplib.IMAP4.error as e:
        res['mail'] = ('1c@: ' if box1c else 'Mail.ru: ') + str(e)[:120]
    finally:
        try: M.logout()
        except Exception:
            # намеренно: ошибка завершения IMAP-сеанса не должна отменять уже обработанные письма.
            pass
        lk.close()
    return keep


def _cps(items, mid, today):
    """реперные точки (контроль сроков, mx_ctl) из одного сообщения: 28.10.2026, пользователь — «если есть реперные точки и по ним нет статуса, отобрази их количество»"""
    L = [it for it in items if it.get('src') == 'group' and it.get('mid') == mid]
    op = [it for it in L if it.get('st') == 'open']
    return {'n': len(L), 'open': len(op), 'late': sum(1 for it in op if (it.get('due') or '') < today),
            'l': [[re.sub(r'\s+', ' ', it.get('what') or '')[:140], it.get('due') or '', it.get('who') or ''] for it in sorted(op, key=lambda x: x.get('due') or '')[:6]]}


def build(arch, mail, today, items=None):
    items = list(items or [])
    days = []
    d = RULE_FROM
    while d <= today:
        if MC.workday(d): days.append(d.isoformat())
        d += datetime.timedelta(days=1)
    ops = {k: {'k': k, 'n': title, 'mgr': [], 'rep': {}, 'reports': [], 'mail': [], 'other': 0} for k, title, _, _, _ in OPS}
    for m in sorted(arch.values(), key=lambda x: x['ts']):
        if m.get('bot'): continue
        k = op_of(m.get('name'), m.get('text'))
        if not k: continue
        o = ops[k]
        # 11.11.2026, Т. В. (опрос): в строке менеджеров офиса — только менеджеры по структуре (рег. выражение имени в OPS), не все, кто писал в ветку
        if m.get('name') and m['name'] not in o['mgr'] and MGR_RX[k].search(m['name']) and _who(m['name']) == m['name']: o['mgr'].append(m['name'])
        if is_report(m):
            dd = rep_day(m).isoformat()
            dt = datetime.datetime.fromtimestamp(m['ts'] / 1000, MSK)
            tm = dt.strftime('%H:%M') if dt.date().isoformat() == dd else dt.strftime('%d.%m %H:%M')
            o['reports'].append({'d': dd, 't': tm, 'who': _who(m.get('name')), 'x': m['text'][:6000], 'mid': m['mid'], 'cp': _cps(items, m['mid'], today.isoformat())})
            if dd not in o['rep']: o['rep'][dd] = tm
        else: o['other'] += 1
    # 02.11.2026, ночное задание пользователя («убрать все дубли документов»): одно письмо лежит в двух папках ящика (Входящие и Архив,
    #   метки Gmail «Портал/…») — в выдачу идёт один раз (по Message-ID, без него — по времени, отправителю и теме); Входящие — первыми
    _seen = set()
    for v in sorted(mail.values(), key=lambda r: 0 if str(r.get('f', '')).upper() == 'INBOX' else 1):
        _k1, _k2 = v.get('mid') or None, ('k', v.get('t'), v.get('fr'), v.get('s'))
        if _k2 in _seen or (_k1 and _k1 in _seen): continue
        _seen.add(_k2)
        if _k1: _seen.add(_k1)
        if v.get('k') in ops: ops[v['k']]['mail'].append({kk: v[kk] for kk in ('t', 'fr', 'n', 's', 'x', 'a', 'f') if kk in v})
    out = []
    for k, title, _, _, _ in OPS:
        o = ops[k]
        o['reports'].sort(key=lambda r: (r['d'], r['t']), reverse=True)
        o['mail'].sort(key=lambda r: r.get('t', ''), reverse=True)
        due = [x for x in days if x < today.isoformat() or (x == today.isoformat() and datetime.datetime.now(MSK).hour >= 19)]
        o['stat'] = {'sent': sum(1 for x in due if x in o['rep']), 'of': len(due), 'last': o['reports'][0]['d'] if o['reports'] else None}
        if k == 'net': o['stat']['of'] = None                 # руководитель сети — не ежедневный отчёт
        o['cp'] = {'open': sum(r['cp']['open'] for r in o['reports']), 'late': sum(r['cp']['late'] for r in o['reports']), 'n': sum(r['cp']['n'] for r in o['reports'])}
        out.append(o)
    # 28.10.2026, пользователь: отчёты по реперным точкам — «через бота в группе MAX», ответы — в реестр на портале («Продажи» → «Реперные точки»)
    cut = (today - datetime.timedelta(days=60)).isoformat()
    cpl = [{'what': re.sub(r'\s+', ' ', it.get('what') or '')[:200], 'due': it.get('due') or '', 'who': it.get('who') or '', 'st': it.get('st') or 'open',
            'src': it.get('src') or '', 'author': it.get('author') or '', 'at': (it.get('at') or '')[:16], 'asks': it.get('asks') or 0, 'moved': it.get('moved') or 0,
            'ans': it.get('answer') or '', 'ans_by': it.get('ans_by') or '', 'ans_t': it.get('ans_t') or it.get('done_t') or ''}
           for it in items if (it.get('due') or '') >= cut or it.get('st') == 'open']
    # 08.12.2026 (Т. В., опрос «передать Сотрудник4»): передача открытых пунктов — ctl_reassign.json рядом с кодом [{"from","to","note"}]
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ctl_reassign.json'), encoding='utf-8') as _fr:
            _rea = json.load(_fr)
    except Exception: _rea = []
    for _r in _rea if isinstance(_rea, list) else []:
        _f, _t = (_r.get('from') or '').lower().replace('ё', 'е'), (_r.get('to') or '').strip()
        if not _f or not _t: continue
        for x in cpl:
            if x['st'] == 'open' and _f in x['who'].lower().replace('ё', 'е'):
                x['who_prev'] = x['who']; x['who'] = _t; x['reas'] = (_r.get('note') or '')[:80]
    cpl.sort(key=lambda x: (x['st'] != 'open', x['due']))
    return {'days': days, 'ops': out, 'cp': {'open': sum(o['cp']['open'] for o in out), 'late': sum(o['cp']['late'] for o in out), 'n': sum(o['cp']['n'] for o in out)}, 'cpl': cpl[:400]}


def run(L, CFG, log, jload, jsave, publish, iso):
    st = jload('sales.json', {})
    now = datetime.datetime.now(MSK)
    res = {'t': iso(now)}
    try: arch = max_part(L, st, res)
    except Exception as e: arch = {}; res['max'] = 'ошибка: %s' % str(e)[:120]
    try: mail = mail_part(L, CFG, st, res)
    except Exception as e: mail = st.get('mail') or {}; res['mail'] = 'ошибка: %s' % str(e)[:120]
    try:
        with open(os.path.join(os.path.dirname(L), '.fabrika_max', 'ctl.json'), encoding='utf-8') as _cg2_file_2:
            items = list((json.load(_cg2_file_2).get('items') or {}).values())
    except Exception: items = []
    data = build(arch, mail, now.date(), items)
    data.update({'v': 1, 't': res['t'], 'since': SINCE.isoformat(), 'rule_from': RULE_FROM.isoformat(), 'src': {'max': res.get('max'), 'mail': res.get('mail')}})
    try:                                                   # 30.10.2026: продажи за день — рассылки 1С (live.py → state/sales_day.json, sales_day.py)
        sd = jload('sales_day.json', {})
        if sd.get('days'): data['sday'] = {'src': sd.get('src') or 'рассылки 1С «Продажи в разрезе типов товаров» и «… мощностей производства»', 'days': _sday_keep(sd['days']),
                                          'months': {k: v for k, v in sorted((sd.get('months') or {}).items())[-3:]}}   # 30.10.2026: отчёт «за месяц» пришёл — сумма месяца по дням
        if sd.get('pmgr') and data.get('sday'): data['sday']['pmgr'] = sd['pmgr']   # 30.11.2026: «Выполнение плана по менеджерам» — факт с начала месяца
        res['sday'] = max(sd['days']) if sd.get('days') else None
    except Exception as e: res['sday'] = 'ошибка: %s' % str(e)[:80]
    try:                                                   # 28.11.2026, Т. В.: «Продано сегодня к 15:00» — рассылка 1С «Продажи на сегодняшний день», только за сегодня
        import sales_day as SDY
        td = SDY.today_pub(jload('sales_today.json', {}), now.date().isoformat())
        if td: data['today'] = td
        res['today'] = '%s %s' % (td['d'], td['at']) if td else None
    except Exception as e: res['today'] = 'ошибка: %s' % str(e)[:80]
    publish('sales.bin', data)
    jsave('sales.json', st)
    res.update({'reports': sum(len(o['reports']) for o in data['ops']), 'letters': sum(len(o['mail']) for o in data['ops'])})
    return res
