# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — онлайн-цены на портал роботом, без пересборки сайта и без пакета Claude (28.11.2026, задача №420).

Раньше (19.11): st/onl.bin обновлялся, только когда Claude клал code/online.json пакетом кода (задание online_portal).
Теперь робот сам раз в EVERY секунд берёт Google Таблицу «Фабрикант — онлайн-продажи: артикулы, продавцы и цены»
(Диск 1c@, gdrive_1c.get_file → выгрузка xlsx со значениями формул) и публикует st/onl.bin:
  • лист «Цены продавцов» → prices [{m, bc, s, p, r}] (столбцы ищутся по заголовку: «Модель…», «ШК», «Продавец», «Цена, ₽», «РРЦ…»);
  • «Сводка»!B2 («ДД.ММ.ГГГГ, ЧЧ:ММ МСК» — когда задание цен обновило таблицу) → t; «Сводка»!B5 — порог → thr;
  • остальные поля (arts, months, web, src, …) — из прошлой выкладки (state/onl_last.json) или из code/online.json.
code/online.json по-прежнему принимается (если Claude его положит) — как основа для полей кроме цен; цены берутся более свежие.
Проверки: файл xlsx — safe_doc; строк меньше половины прошлых — не публикуется; цена вне 0,2–5 × РРЦ — «ошибка разбора», цена пустая.
Ничего не пишет в таблицу и на Диск. Python 3.6."""
import datetime, hashlib, io, json, os, re, time

SHEET_ID = 'REDACTED_ID_4'
EVERY = 30 * 60                       # раз в 30 минут (live.py — каждые 10 минут)
PV = 2                                 # 29.11.2026 (агент ceny): версия разбора листа (2 — со «Ссылкой»); другая версия — таблица читается заново,
                                       #   даже если файл не менялся: иначе ссылки не попадают в onl_last.json и onl_find.py не проверяет страницы
MSK = datetime.timezone(datetime.timedelta(hours=3))
GD = None                              # модуль gdrive_1c (подставляется в тестах)


def _gd():
    global GD
    if GD is None:
        import gdrive_1c as G
        GD = G
    return GD


def num(v):
    """1889 / '1\xa0889' / '1 690,06' / '-3,9%' → float; пусто или не число → None"""
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, (int, float)): return float(v)
    s = re.sub(r'[\s\xa0 ₽]', '', str(v)).replace(',', '.').lstrip("'")
    pc = s.endswith('%')
    try: x = float(s.rstrip('%'))
    except ValueError: return None
    return x / 100 if pc else x


def _bc(v):
    if isinstance(v, float) and v.is_integer(): v = int(v)
    return str(v if v is not None else '').strip().lstrip("'")


def _p(x):
    return int(x) if x is not None and float(x).is_integer() else (round(x, 2) if x is not None else None)


def parse_t(v):
    """«13.11.2026, 09:55 МСК» или дата-время ячейки → '2026-11-13T09:55+03:00'"""
    if isinstance(v, datetime.datetime): return v.strftime('%Y-%m-%dT%H:%M') + '+03:00'
    m = re.search(r'(\d\d)\.(\d\d)\.(\d{4})\D+(\d\d?):(\d\d)', str(v or ''))
    return '%s-%s-%sT%02d:%s+03:00' % (m.group(3), m.group(2), m.group(1), int(m.group(4)), m.group(5)) if m else ''


def mod_t(iso):
    """время изменения файла Диска (UTC, '2026-11-28T06:31:12.345Z') → МСК 'ГГГГ-ММ-ДДTЧЧ:ММ+03:00'"""
    try: d = datetime.datetime.strptime(str(iso)[:19], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc)
    except ValueError: return ''
    return d.astimezone(MSK).strftime('%Y-%m-%dT%H:%M') + '+03:00'


def parse_book(raw, old_prices=()):
    """xlsx таблицы → {'prices': [...], 't': ..., 'thr': ..., 'bad': n}"""
    try:
        import safe_doc as SAFE
        SAFE.check_ooxml(raw, 'книга')
    except ImportError: pass
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    if 'Цены продавцов' not in wb.sheetnames: raise ValueError('нет листа «Цены продавцов»')
    rows = list(wb['Цены продавцов'].iter_rows(values_only=True))
    hd = [str(h or '').strip() for h in (rows[0] if rows else [])]

    def col(*pref):
        for i, h in enumerate(hd):
            if any(h == p or (p.endswith('…') and h.startswith(p[:-1])) for p in pref): return i
        raise ValueError('нет столбца «%s»' % pref[0].rstrip('…'))
    cm, cb, cs, cp, cr = col('Модель…'), col('ШК'), col('Продавец'), col('Цена, ₽', 'Цена'), col('РРЦ…')
    try: cu = col('Ссылка')                                # 29.11.2026: ссылка на страницу продавца — по ней робот проверяет цену (onl_find.py)
    except ValueError: cu = None
    old_r = {str(q.get('bc')): q.get('r') for q in old_prices or () if q.get('r')}
    out, bad = [], 0
    for r in rows[1:]:
        r = list(r) + [None] * (len(hd) - len(r))
        m, s = str(r[cm] or '').strip(), str(r[cs] or '').strip()
        if not m or not s: continue
        bc, p, rr = _bc(r[cb]), num(r[cp]), num(r[cr])
        if rr is None or rr <= 0: rr = old_r.get(bc)
        if p is not None and (p <= 0 or (rr and not (0.2 * rr <= p <= 5 * rr))): p, bad = None, bad + 1
        q = {'m': m[:160], 'bc': bc[:20], 's': s[:80], 'p': _p(p), 'r': _p(rr)}
        u = str(r[cu] or '').strip() if cu is not None else ''
        if re.match(r'^https?://\S+$', u): q['u'] = u[:400]
        out.append(q)
    res = {'prices': out, 'bad': bad, 't': '', 'thr': None}
    if 'Сводка' in wb.sheetnames:
        sv = list(wb['Сводка'].iter_rows(min_row=1, max_row=5, max_col=2, values_only=True))
        if len(sv) >= 2 and len(sv[1]) >= 2: res['t'] = parse_t(sv[1][1])
        if len(sv) >= 5 and len(sv[4]) >= 2:
            th = num(sv[4][1])
            if th is not None and th > 1: th = th / 100
            if th is not None and 0 < th < 1: res['thr'] = th
    return res


def _h(prices): return hashlib.sha256(json.dumps(prices, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()[:24]


def _robot(new, jload):
    """29.11.2026: цены робота (onl_find.py: Ozon Seller API, файл ВИ, страницы продавцов) поверх цен таблицы.
    new['sp'] — цены таблицы, new['ts'] — время таблицы; в onl.bin поле sp не идёт. Сбой — выкладка без цен робота."""
    new.setdefault('sp', new.get('prices') or []); new.setdefault('ts', new.get('t'))
    try:
        import onl_find as ONF
        new = ONF.apply(new, jload('onl_find.json', {}) or {})
    except Exception: pass  # цены робота — дополнение: без них таблица публикуется как раньше
    return new, {k: v for k, v in new.items() if k != 'sp'}


def _lock(L):
    try:
        import onl_find as ONF
        return ONF.onl_lock(L)
    except Exception:
        import contextlib
        return contextlib.suppress()


def run(L, CODE, log, jload, jsave, publish, now=None):
    """из live.py раз в 10 минут; возвращает {'t': время данных на портале, 'state': …, …}"""
    now = time.time() if now is None else now
    st = jload('onl_pub.json', {}) or {}
    last = jload('onl_last.json', None)
    if not isinstance(last, dict) or not last.get('arts'): last = None
    res = {}
    # 1) Claude положил code/online.json пакетом (как с 19.11) — основа для всех полей; цены — более свежие из двух
    po = os.path.join(CODE, 'online.json')
    if os.path.exists(po) and st.get('m') != os.path.getmtime(po):
        try:                                               # 28.11 (Рекс r019): битый online.json не мешает чтению таблицы
            with open(po, encoding='utf-8') as f: oj = json.load(f)
            if isinstance(oj, dict) and oj.get('arts'):
                new = dict(oj)
                if last and str(last.get('ts') or last.get('t') or '') > str(oj.get('t') or ''):
                    for k in ('prices', 'sp', 't', 'ts', 'thr', 'psrc'):
                        if k in last: new[k] = last[k]
                else: new['sp'], new['ts'] = new.get('prices') or [], new.get('t')
                new, out = _robot(new, jload)
                with _lock(L):                             # 10.12.2026 ревью P4-36: общий замок с onl_find.py
                    if publish('onl.bin', out): last = new; jsave('onl_last.json', new); res['code'] = new.get('t'); st['m'] = os.path.getmtime(po)   # ревью P3-7: только после выкладки
                    else: st['err'] = 'code/online.json: st/onl.bin не записан — повтор'
            else: st['m'] = os.path.getmtime(po)               # не основа (нет arts) — повторять незачем
        except Exception as e:
            st['err'] = 'code/online.json: ' + e.__class__.__name__; log('  ! онлайн-цены (code/online.json):', e.__class__.__name__)
            if isinstance(e, ValueError): st['m'] = os.path.getmtime(po)   # битый JSON — до нового файла не повторять
        jsave('onl_pub.json', st)
    # 2) Google Таблица цен — раз в EVERY
    gd = _gd()
    if gd._url() and now - (st.get('ts') or 0) >= EVERY:
        st['ts'] = now
        base = last
        try:
            if base is None and os.path.exists(po):            # 10.12.2026 ревью P3-7: битый online.json — ошибка участка, а не падение модуля
                with open(po, encoding='utf-8') as f: base = json.load(f)
            r = gd.get_file(L, SHEET_ID)
            if not r.get('ok'): raise RuntimeError('Диск: ошибка веб-приложения')   # 28.11 (Рекс r019): текст ответа Диска в статус не выносим
            if r.get('mod') and r.get('mod') == st.get('mod') and st.get('h') and st.get('pv') == PV: res['state'] = 'таблица не менялась'   # 29.11.2026 (агент ceny): + версия разбора
            elif not isinstance(base, dict) or not base.get('arts'): raise RuntimeError('нет основы online.json (arts)')
            else:
                sp0 = base.get('sp') if isinstance(base.get('sp'), list) else base.get('prices')   # 29.11: без строк робота (onl_find.py)
                b = parse_book(r['data'], sp0)
                P, n_old = b['prices'], len(sp0 or [])
                if not P or len(P) < n_old / 2: raise RuntimeError('в «Ценах продавцов» %d строк (было %d) — не публикую' % (len(P), n_old))
                h, t = _h(P), b['t'] or mod_t(r.get('mod'))
                bt = str(base.get('ts') or base.get('t') or '')    # 29.11: время таблицы (t в onl.bin может быть позже — цены робота)
                if h != st.get('h') and t <= bt: t = max(mod_t(r.get('mod')), t)   # цены правили руками, «Сводка»!B2 не меняли
                if h == st.get('h') or t <= bt:
                    res['state'] = 'цены те же'
                    # 29.11.2026 (агент ceny): цены те же, но в прежней основе нет ссылок («Ссылка» стали читать 29.11, таблица с 19.11 не менялась) —
                    #   ссылки дописываются в onl_last.json без новой выкладки (onl_find.py проверяет страницы по ним)
                    lk = {(q.get('bc'), q.get('s')): q['u'] for q in P if q.get('u')}
                    nu = 0
                    for arr in (base.get('sp'), base.get('prices')):
                        for q in arr if isinstance(arr, list) else ():
                            u = lk.get((q.get('bc'), q.get('s')))
                            if u and q.get('u') != u: q['u'] = u; nu += 1
                    if nu: last = base; jsave('onl_last.json', base); res['state'] = 'цены те же, ссылки дописаны (%d)' % nu
                else:
                    new = dict(base); new.update({'prices': P, 'sp': P, 't': t, 'ts': t, 'psrc': 'таблица'})
                    if b['thr'] is not None: new['thr'] = b['thr']
                    new, out = _robot(new, jload)
                    with _lock(L):                         # 10.12.2026 ревью P4-36
                        if not publish('onl.bin', out): raise RuntimeError('st/onl.bin не записан')
                        last = new; jsave('onl_last.json', new); st['h'] = h
                    res['state'] = 'опубликовано: %d цен, ошибок разбора %d' % (len(P), b['bad'])
                    log('онлайн-цены: таблица → st/onl.bin, %d цен (ошибок разбора %d), данные на %s' % (len(P), b['bad'], t))
                st['mod'] = r.get('mod'); st['pv'] = PV; st.pop('err', None)   # 29.11.2026 (агент ceny): версия разбора
        except Exception as e:
            st['err'] = (str(e)[:160] or e.__class__.__name__); res['state'] = 'ошибка: ' + st['err']
            log('  ! онлайн-цены (таблица):', e.__class__.__name__, e)
        jsave('onl_pub.json', st)
    elif not gd._url(): res['state'] = 'нет адреса веб-приложения Диска 1c@'
    else: res['state'] = st.get('err') and 'ошибка: ' + st['err'] or 'ждёт (раз в %d мин)' % (EVERY // 60)
    res['t'] = (last or {}).get('t') or st.get('t')
    return res
