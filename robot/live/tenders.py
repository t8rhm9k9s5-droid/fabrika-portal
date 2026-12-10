# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — тендеры: ежедневный поиск закупок мебели и оповещение (08.12.2026).
Критерии — ответы Сотрудник8 К. В. 07.12, утверждено Т. В.: 223-ФЗ (и 44-ФЗ, если находится тем же запросом — закон помечается); участник —
ООО «ФТС»; НМЦ от 10 млн ₽; вся РФ; ОКПД2 31.00 / 31.01 / 31.09 и слова в названии («мебель», «стулья», «кресла», «офисная мебель»);
исключить ремонт, аренду, медицинскую, школьную/ученическую, театральную мебель; срок подачи — не меньше 7 рабочих дней от сегодня (МСК,
производственный календарь mx_ctl.workday); реестр ПП 719 — не фильтр.

Источник — zakupki.gov.ru, расширенный поиск (HTML, параметры в адресе: searchString, fz223, fz44, af, priceFromGeneral, sortBy …).
Разметка карточки — «search-registry-entry-block» (по открытым парсерам ЕИС; НА ЖИВОЙ СТРАНИЦЕ С ХОСТИНГА НЕ ПРОВЕРЕНО — сначала probe).
Площадки (Сбербанк-АСТ, РТС-тендер, B2B-Center) — заготовка SOURCES, пока не подключены.

Участок live.py «tenders» (днём раз в 30 мин, ночью раз в 60): поиск — раз в рабочий день, не раньше cfg.at (09:30 МСК) и не в тихие часы
(19:00–07:00); вежливые паузы cfg.pause между запросами, обычный User-Agent браузера, без обхода защиты: 403/429/капча — запись в журнал
и стоп до завтра; сеть/5xx — до cfg.tries попыток за день.
Состояние — state/tenders_st.json: items {№ извещения: {status new/sent/expired, …}}. Сотрудник2 — одним сообщением лично в бот MAX
каждому из people[] (tenders.json); нет uid или диалога с ботом — письмо (cfg.mail_fb) со ссылкой на бот; владельцу — одна строка в день
(не раньше cfg.owner_at, только если были новые) через max_send робота (при bots_off — в Telegram через бота). Сотрудник2 нет — ничего не шлётся.
cfg.on=false — сухой режим: всё ищется и считается, что ушло бы — в state → dry, никому ничего не отправляется.
cfg.probe=true — только проба: один запрос, код ответа, размер, есть ли карточки/капча → status и state; сырая страница — log/tenders_probe.html;
повтор пробы — раз в день или сразу после правки cfg. Портал — st/tenders.bin (ключ сайта: данные открытые). Python 3.6."""
import datetime, hashlib, html, json, os, random, re, ssl, time, urllib.error, urllib.parse, urllib.request

import mx_ctl as MC
try:
    import mx_poll as MP                      # запреты адресатов (mx_poll_cfg.json → ban), тихие часы
except Exception:
    MP = None

MSK = MC.MSK
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'tenders.json')
STN = 'tenders_st.json'
BASE = 'https://zakupki.gov.ru'
SEARCH = BASE + '/epz/order/extendedsearch/results.html'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/10.0.0.102 Safari/537.36'
MAX_PAGE = 3 * 1024 * 1024
DRY_KEEP, KEEP_DAYS = 200, 90
BLOCK_RE = re.compile(r'captcha|капч|доступ\s+(?:ограничен|запрещ)|подозрительн\w*\s+активн|too many requests', re.I)
EMPTY_RE = re.compile(r'ничего не найдено|не найдено ни одной|по вашему запросу|поиск не дал результатов', re.I)
DEF = {'on': False, 'probe': False, 'at': '09:30', 'owner_at': '10:20', 'work': [7, 19], 'laws': ['223', '44'], 'price_min': 10000000,
       'min_workdays': 7, 'queries': ['мебель', 'стулья', 'кресла'], 'pages': 2, 'per_page': 50, 'pause': [6, 12], 'budget_s': 200, 'tries': 3,
       'okpd2': ['31.00', '31.01', '31.09'], 'okpd2_url': {'ids': '', 'codes': ''}, 'words': r'мебел|стул|кресл|кресел',
       'exclude': ['ремонт', 'аренд', 'медицин', 'школьн', 'ученическ', 'театральн'], 'msg_max': 12, 'mail_fb': True,
       'bot_link': '', 'cafile': '', 'sources': ['zakupki'], 'bidder': 'ООО «ФТС»', 'sig': '⚙️ Фабрика · сама, по графику'}


def now(): return datetime.datetime.now(MSK)


def iso_(t): return t.strftime('%Y-%m-%dT%H:%M')


def rd_json(p, d):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except Exception: return d


def hm(s):
    h, m = (int(x) for x in str(s or '0:0').split(':')[:2]); return h * 60 + m


def quiet(t): return MP.quiet(t) if MP else not (7 <= t.hour < 19)


def banned(pc, t, mail=None, name=None):
    if not MP or not pc: return False
    try: return MP.banned(pc, t.date(), mail=mail, name=name)
    except Exception: return False


def workdays_left(d0, d1):
    """рабочих дней после d0 до d1 включительно (день окончания подачи считается, сегодняшний — нет)"""
    n, d = 0, d0
    while d < d1:
        d += datetime.timedelta(days=1)
        if MC.workday(d): n += 1
    return n


def dry(st, t, kind, to, text):
    st.setdefault('dry', []).append({'t': iso_(t), 'kind': kind, 'to': str(to)[:120], 'text': str(text)[:1500]})
    st['dry'] = st['dry'][-DRY_KEEP:]


# REDACTED_B64_1 сеть (тесты подменяют http_get)
def http_get(url, cfg):
    """→ (код, текст, ошибка); 0 — не соединились. Обычный браузерный User-Agent, без cookies и обхода защиты"""
    rq = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html,application/xhtml+xml;q=0.9,*/*;q=0.8',
                                              'Accept-Language': 'ru-RU,ru;q=0.9,en;q=0.5'})
    ctx = ssl.create_default_context(cafile=cfg.get('cafile') or None)    # сертификат проверяется всегда; cafile — если нужен корневой НУЦ Минцифры
    try:
        with urllib.request.urlopen(rq, timeout=30, context=ctx) as r:
            return r.status, r.read(MAX_PAGE).decode('utf-8', 'replace'), ''
    except urllib.error.HTTPError as e:
        try: body = e.read(200000).decode('utf-8', 'replace')
        except Exception: body = ''
        return e.code, body, ''
    except Exception as e:
        return 0, '', '%s: %s' % (e.__class__.__name__, str(e)[:160])


def sleep(s): time.sleep(s)                   # тесты подменяют


def search_url(q, page, cfg, okpd=None):
    p = [('searchString', q), ('morphology', 'on'), ('search-filter', 'Дате размещения'), ('pageNumber', page), ('sortDirection', 'false'),
         ('recordsPerPage', '_%d' % int(cfg.get('per_page') or 50)), ('showLotsInfoHidden', 'false'), ('sortBy', 'PUBLISH_DATE')]
    laws = [str(x) for x in cfg.get('laws') or []]
    if '44' in laws: p.append(('fz44', 'on'))
    if '223' in laws: p.append(('fz223', 'on'))
    p += [('af', 'on'), ('priceFromGeneral', int(cfg.get('price_min') or 0)), ('currencyIdGeneral', '-1')]
    if okpd and okpd.get('ids'):                                          # внутренние id справочника ЕИС — не проверено, по умолчанию пусто
        p += [('okpd2IdsWithNested', 'on'), ('okpd2Ids', okpd['ids']), ('okpd2IdsCodes', okpd.get('codes') or '')]
    return SEARCH + '?' + urllib.parse.urlencode(p)


def blocked(code, text):
    return code in (403, 429) or bool(code == 200 and BLOCK_RE.search(text[:200000]) and 'search-registry-entry-block' not in text)


# REDACTED_B64_1 разбор страницы результатов
_BLK = re.compile(r'<div[^>]+class="[^"]*\bsearch-registry-entry-block\b[^"]*"', re.I)


def tx(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    return re.sub(r'\s+', ' ', html.unescape(s).replace('\xa0', ' ')).strip()


def _inner(b, cls, start=0):
    """текст первого элемента с классом cls (до его первого </div>) → (текст, конец) или ('', -1)"""
    m = re.compile(r'class="[^"]*\b' + re.escape(cls) + r'\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I).search(b, start)
    return (m.group(1), m.end()) if m else ('', -1)


def _pairs(b, tcls, vcls):
    out = {}
    for m in re.finditer(r'class="[^"]*\b' + re.escape(tcls) + r'\b[^"]*"[^>]*>(.*?)</div>', b, re.S | re.I):
        v = re.compile(r'class="[^"]*\b(?:' + vcls + r')\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I).search(b, m.end())
        k = tx(m.group(1))
        if k and v and k not in out: out[k] = tx(v.group(1))
    return out


def money(s):
    s = re.sub(r'[^\d,\.]', '', (s or '').replace('\xa0', ''))
    if not s: return None
    if ',' in s: s = s.replace('.', '').replace(',', '.')
    try: return float(s)
    except ValueError: return None


def ddate(s):
    m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', s or '')
    try: return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None
    except ValueError: return None


def parse_block(b):
    raw, _ = _inner(b, 'registry-entry__header-mid__number')
    href = re.search(r'href="([^"]+)"', raw or '')
    num = re.search(r'\d{11,19}', tx(raw))
    if not num: return None
    num = num.group(0); href = html.unescape(href.group(1)) if href else ''
    top = tx(_inner(b, 'registry-entry__header-top__title')[0])
    lm = re.search(r'(44|223)\s*-?\s*ФЗ', top)
    law = lm.group(1) if lm else ('223' if 'notice223' in href or len(num) == 11 else '44' if len(num) == 19 else '')
    body = _pairs(b, 'registry-entry__body-title', 'registry-entry__body-value|registry-entry__body-href')
    get = lambda *ks: next((v for k, v in body.items() for w in ks if w.lower() in k.lower()), '')
    data = _pairs(b, 'data-block__title', 'data-block__value')
    dget = lambda *ks: next((v for k, v in data.items() for w in ks if w.lower() in k.lower()), '')
    pv = tx(_inner(b, 'price-block__value')[0])
    cur = 'RUB' if (not re.search(r'[$€¥£]|USD|EUR|CNY', pv)) else 'other'
    okpd = re.search(r'ОКПД\s*2?\D{0,40}?(\d{2}\.\d{2}(?:\.\d{1,3}){0,3})', tx(b))
    end = ddate(dget('окончание', 'подачи')); pub = ddate(dget('размещено'))
    return {'num': num, 'law': law, 'how': re.sub(r'^\s*(44|223)\s*-?\s*ФЗ\s*', '', top)[:120],
            'stage': tx(_inner(b, 'registry-entry__header-mid__title')[0])[:80],
            'name': get('объект закупки', 'наименование')[:400], 'cust': get('заказчик', 'организация', 'размещ')[:200],
            'region': get('регион', 'субъект', 'место поставки')[:120], 'nmc': money(pv), 'cur': cur,
            'pub': pub.isoformat() if pub else '', 'end': end.isoformat() if end else '',
            'okpd': okpd.group(1) if okpd else '', 'url': (BASE + href) if href.startswith('/') else href}


def parse(page):
    """страница результатов → [карточки]; разметка ЕИС «search-registry-entry-block» (на живой странице с хостинга не проверено)"""
    st = [m.start() for m in _BLK.finditer(page or '')]
    out = []
    for i, s in enumerate(st):
        r = parse_block(page[s:st[i + 1] if i + 1 < len(st) else len(page)])
        if r: out.append(r)
    return out


# REDACTED_B64_1 фильтры
def why_not(it, today, cfg):
    """'' — подходит; иначе причина отсева"""
    if str(it.get('law')) not in [str(x) for x in cfg.get('laws') or []]: return 'закон'
    if re.search(r'отмен|заверш|не состоял', it.get('stage') or '', re.I): return 'этап'
    if it.get('nmc') is None: return 'нет НМЦ'
    if it.get('cur') != 'RUB': return 'валюта'
    if it['nmc'] < float(cfg.get('price_min') or 0): return 'сумма'
    name = (it.get('name') or '').lower().replace('ё', 'е')
    ok_okpd = any(str(it.get('okpd') or '').startswith(str(p)) for p in cfg.get('okpd2') or [])
    if not (re.search(cfg.get('words') or DEF['words'], name) or ok_okpd): return 'не мебель'
    for w in cfg.get('exclude') or []:
        if w and w.lower().replace('ё', 'е') in name: return 'исключение: %s' % w
    if not it.get('end'): return 'нет срока'
    d1 = datetime.datetime.strptime(it['end'], '%Y-%m-%d').date()
    if workdays_left(today, d1) < int(cfg.get('min_workdays') or 7): return 'срок'
    return ''


# REDACTED_B64_1 поиск
def src_zakupki(cfg, st, res, log, t0):
    """→ (карточки, стоп_на_сегодня). Запросы cfg.queries × до cfg.pages страниц (+ запрос по ОКПД2, если заданы id)"""
    qs = [(q, None) for q in cfg.get('queries') or []]
    if (cfg.get('okpd2_url') or {}).get('ids'): qs.append(('', cfg['okpd2_url']))
    found, n, first = [], 0, True
    for q, ok in qs:
        for pg in range(1, int(cfg.get('pages') or 1) + 1):
            if time.time() - t0 > float(cfg.get('budget_s') or 200): res['cut'] = 'время участка'; return found, False
            if not first: sleep(random.uniform(*[float(x) for x in (cfg.get('pause') or [6, 12])[:2]]))
            first = False
            code, page, err = http_get(search_url(q, pg, cfg, ok), cfg); n += 1
            res['req'] = n; res['last_code'] = code
            if blocked(code, page):
                res['blocked'] = 'zakupki.gov.ru: %s' % ('капча/защита' if code == 200 else 'HTTP %s' % code)
                log('  ! тендеры: сайт закрыл доступ (%s) — стоп до завтра' % res['blocked']); return found, True
            if code != 200:
                res.setdefault('err', []).append('zakupki: %s' % (err or 'HTTP %s' % code)); return found, False
            rows = parse(page)
            if not rows and not EMPTY_RE.search(page) and 'registry-entry' not in page:
                res['markup'] = 'разметка не распознана (страница %d байт)' % len(page)
            found += rows
            if len(rows) < int(cfg.get('per_page') or 50): break
    return found, False


SOURCES = {'zakupki': src_zakupki}            # заготовка: 'sberbank_ast', 'rts', 'b2b_center' — пока не подключены (нет функций — пропуск)


def _title(page):
    m = re.search(r'<title[^>]*>(.*?)</title>', page or '', re.S | re.I)
    return tx(m.group(1))[:120] if m else ''


def probe(L, cfg, st, t, log):
    code, page, err = http_get(search_url((cfg.get('queries') or ['мебель'])[0], 1, cfg), cfg)
    rows = parse(page) if code == 200 else []
    p = {'t': iso_(t), 'code': code, 'bytes': len(page or ''), 'cards': len(rows), 'blocked': blocked(code, page or ''),
         'title': _title(page),
         'err': err, 'cfg': st.get('probe_cfg')}
    p['ok'] = code == 200 and not p['blocked'] and (bool(rows) or bool(EMPTY_RE.search(page or '')))
    p['first'] = {k: rows[0].get(k) for k in ('num', 'law', 'name', 'nmc', 'end')} if rows else None
    try:
        os.makedirs(os.path.join(L, 'log'), exist_ok=True)
        with open(os.path.join(L, 'log', 'tenders_probe.html'), 'w', encoding='utf-8') as f: f.write((page or err or '')[:1500000])
    except OSError: pass
    log('тендеры: проба zakupki.gov.ru — код', code, ', байт', p['bytes'], ', карточек', p['cards'], ', защита' if p['blocked'] else '', err)
    return p


# REDACTED_B64_1 тексты
def mln(x): return ('%.2f' % (x / 1e6)).replace('.', ',') + ' млн ₽'


def _row(i, it, today):
    d1 = datetime.datetime.strptime(it['end'], '%Y-%m-%d').date()
    w = ' · '.join(x for x in ((it.get('cust') or '')[:90], it.get('region') or '', 'НМЦ ' + mln(it['nmc'])) if x)
    return '%d) %s-ФЗ · № %s · подача до %s (%d раб. дн.)\n%s\n%s\n%s' % (
        i, it['law'], it['num'], d1.strftime('%d.%m'), workdays_left(today, d1), (it.get('name') or '')[:200], w, it.get('url') or '')


LIMIT = 3990


def msg_pack(p, its, cfg, today, mail=False):
    """→ (текст, сколько закупок вошло). 10.12.2026 ревью P4-34: строки набираются, пока текст с хвостом и подписью помещается в предел MAX;
    остальные — следующим сообщением (отметку «отправлено» получают только вошедшие)"""
    k = int(cfg.get('msg_max') or 12)
    hi = '%s, добрый день!' % p['first'] if p.get('first') else 'Добрый день!'
    laws = '/'.join('%s-ФЗ' % x for x in cfg.get('laws') or [])
    head = ('%s\nНашлись новые закупки мебели (%s, НМЦ от %s, подача не раньше чем через %d рабочих дней) — для участия %s:\n\n'
            % (hi, laws, mln(float(cfg.get('price_min') or 0)), int(cfg.get('min_workdays') or 7), cfg.get('bidder') or ''))
    tail = '\n\nПосмотрите, пожалуйста, интересны ли они.'
    if mail and cfg.get('bot_link'): tail += '\n\nТакие сообщения удобнее получать в MAX — подключите бот «Фабрикант»: %s' % cfg['bot_link']
    tail += '\n\n' + (cfg.get('sig') or '')
    rows, n = [], 0
    for i, it in enumerate(its[:k], 1):
        r = _row(i, it, today)
        more = '\n\n…и ещё %d — пришлю следующим сообщением.' % (len(its) - i) if len(its) > i else ''
        if n and len(head + '\n\n'.join(rows + [r]) + more + tail) > LIMIT: break
        rows.append(r); n = i
    more = ('\n\n…и ещё %d — пришлю следующим сообщением.' % (len(its) - n)) if len(its) > n else ''
    return (head + '\n\n'.join(rows) + more + tail)[:LIMIT], n


def msg_text(p, its, cfg, today, mail=False):
    return msg_pack(p, its, cfg, today, mail)[0]


def owner_text(n, its, to):
    top = max((it['nmc'] for it in its), default=0)
    return 'Тендеры: новых закупок мебели %d (крупнейшая — %s)%s.' % (
        n, mln(top), (' — отправлено: ' + ', '.join(to)) if to else ' — никому не доставлено, см. статус участка')


# REDACTED_B64_1 MAX
def max_cfg(L):
    M = os.path.join(os.path.dirname(L), '.fabrika_max')
    c = rd_json(os.path.join(M, 'config.json'), {}) or {}
    g = rd_json(os.path.join(M, 'groups.json'), {}) or {}
    cid = next((k for k, v in g.items() if isinstance(v, dict) and v.get('on') and not v.get('channel') and MC.GROUP_TITLE.search(str(v.get('title') or ''))), None)
    return c.get('token') or '', (c.get('owner') or {}).get('user_id'), cid


def uid_of(p, st, token, cid, today):
    """uid из tenders.json; нет — по имени среди участников «Коммерческого отдела» (раз в день, MC.uid_by_name: два совпадения — нет)"""
    if p.get('uid'): return p['uid']
    U = st.setdefault('uids', {})
    if U.get(p['key']): return U[p['key']]
    if token and cid and st.get('uid_day', {}).get(p['key']) != today:
        st.setdefault('uid_day', {})[p['key']] = today
        try: u = MC.uid_by_name(MC.group_members(token, cid), p.get('max') or p.get('fio') or '')
        except Exception: u = None
        if u: U[p['key']] = u; return u
    return None


# REDACTED_B64_1 прогон
def run(L, log, jload, jsave, publish, iso, max_send=None, mail_send=None):
    D = rd_json(DATA, None)
    if not isinstance(D, dict): return {'state': 'нет tenders.json'}
    cfg = dict(DEF); cfg.update(D.get('cfg') or {}); P = [p for p in D.get('people') or [] if isinstance(p, dict) and p.get('key')]
    on = bool(cfg.get('on')); t = now(); today = t.date(); td = today.isoformat(); t0 = time.time()
    res = {'t': iso(t), 'on': on, 'probe': bool(cfg.get('probe'))}
    st = jload(STN, {}) or {}
    for k, d in (('items', {}), ('dry', [])): st.setdefault(k, d)
    save = lambda: jsave(STN, st)
    # 0) проба сайта — вместо поиска, раз в день или после правки cfg
    if cfg.get('probe'):
        h = hashlib.sha256(json.dumps(cfg, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:12]
        if st.get('probe_day') != td or st.get('probe_cfg') != h:
            st['probe_day'], st['probe_cfg'] = td, h
            st['probe'] = probe(L, cfg, st, t, log); save()
        res['probe_res'] = st.get('probe'); res['state'] = 'ok'
        return res
    # 1) сроки: окончание подачи прошло — expired; старые — из состояния вон
    ch = False
    for k, it in list(st['items'].items()):
        if it.get('end') and it['end'] < td and it.get('status') != 'expired': it['status'] = 'expired'; ch = True
        if it.get('end') and it['end'] < (today - datetime.timedelta(days=KEEP_DAYS)).isoformat(): st['items'].pop(k); ch = True
    work = MC.workday(today) and hm(cfg.get('at')) <= t.hour * 60 + t.minute and t.hour < int((cfg.get('work') or [7, 19])[1]) and not quiet(t)
    # 2) поиск — раз в рабочий день
    if work and st.get('day') != td and st.get('stop_day') != td:
        tr = st.get('tries') if (st.get('tries') or {}).get('d') == td else {'d': td, 'n': 0}
        tr['n'] += 1; st['tries'] = tr
        found, stop = [], False
        for s in cfg.get('sources') or []:
            fn = SOURCES.get(s)
            if not fn: res.setdefault('skip', []).append(s); continue
            f, stop = fn(cfg, st, res, log, t0); found += f
            if stop: break
        if stop: st['stop_day'] = td; st['blocked'] = {'t': iso_(t), 'why': res.get('blocked')}
        elif not res.get('err') or tr['n'] >= int(cfg.get('tries') or 3): st['day'] = td
        seen, stat, new = set(), {}, 0
        for it in found:
            if it['num'] in seen: continue
            seen.add(it['num'])
            w = why_not(it, today, cfg)
            stat[w or 'ok'] = stat.get(w or 'ok', 0) + 1
            if w: continue
            old = st['items'].get(it['num'])
            if old: old.update({k: v for k, v in it.items() if v not in ('', None)}); old['seen'] = td; continue
            it.update({'status': 'new', 'first': td, 'seen': td, 'to': []}); st['items'][it['num']] = it; new += 1
        st['last'] = {'t': iso_(t), 'cards': len(seen), 'new': new, 'stat': stat, 'req': res.get('req', 0), 'err': res.get('err'), 'markup': res.get('markup')}
        res.update({'cards': len(seen), 'new': new}); ch = True
        log('тендеры: карточек', len(seen), '; подходят', stat.get('ok', 0), '; новых', new, '; отсев', ', '.join('%s %d' % kv for kv in sorted(stat.items()) if kv[0] != 'ok') or '—',
            '' if on else '(сухой режим)', ('; ' + res['blocked']) if res.get('blocked') else '')
        save()
    # 3) рассылка: новые (ещё ≥ min_workdays) — каждому одним сообщением; в тихие часы и выходные — нет
    sent_to = []
    if work:
        pend = lambda p: sorted((it for it in st['items'].values() if it.get('status') != 'expired' and p['key'] not in (it.get('to') or [])
                                 and not why_not(it, today, cfg)), key=lambda x: (x['end'], -x['nmc']))
        token, owner, cid = max_cfg(L)
        pc = MP.load_cfg() if MP else {}
        tries = st.setdefault('try', {})
        for p in P:
            its = pend(p)
            if not its or banned(pc, t, p.get('mail'), p.get('max') or p['key']): continue
            tp = tries.get(p['key']) if (tries.get(p['key']) or {}).get('d') == td else {'d': td, 'n': 0}
            if tp['n'] >= int(cfg.get('tries') or 3): continue
            tp['n'] += 1; tries[p['key']] = tp
            ok = False
            txt, k_in = msg_pack(p, its, cfg, today)
            if not on:
                if st.get('dry_day', {}).get(p['key']) != td:
                    dry(st, t, 'max' if (p.get('uid') or (st.get('uids') or {}).get(p['key'])) else 'mail', p.get('uid') or p.get('mail') or p['key'],
                        msg_text(p, its, cfg, today)); st.setdefault('dry_day', {})[p['key']] = td
                res['dry'] = res.get('dry', 0) + 1
                continue
            u = uid_of(p, st, token, cid, td)
            if u and token and str(u) != str(owner):
                code, j = MC.api(token, 'POST', '/messages', {'user_id': u}, {'text': txt})
                ok = bool(code and 200 <= code < 300)
                if not ok: res.setdefault('err', []).append('%s: MAX %s' % (p['key'], code))
            if not ok and cfg.get('mail_fb') and p.get('mail') and mail_send:
                if st.get('mail_day', {}).get(p['key']) != td:
                    mtxt, k_in = msg_pack(p, its, cfg, today, mail=True)
                    r = str(mail_send('Сотрудник2 закупки мебели: %d' % k_in, mtxt, [p['mail']], []))
                    ok = r.startswith('ok')
                    if ok and k_in >= len(its): st.setdefault('mail_day', {})[p['key']] = td   # 10.12.2026 ревью P4-34: остаток — следующим письмом в тот же день
                    else: res.setdefault('err', []).append('%s: почта %s' % (p['key'], r[:80]))
            if not ok and not u and not p.get('mail'):          # 10.12.2026 ревью P4-35: адресату нечем доставить — в ошибки, а не молча
                res.setdefault('err', []).append('%s: нет ни id MAX, ни почты — тендеры не доставлены' % p['key'])
            if ok:
                for it in its[:k_in]: it.setdefault('to', []).append(p['key']); it['status'] = 'sent'; it.setdefault('sent', iso_(t))   # ревью P4-34: только вошедшие
                sent_to.append(p['key']); ch = True; tp['n'] = 0
            save()
        if sent_to:
            o = st.get('owner') if (st.get('owner') or {}).get('d') == td else {'d': td, 'n': 0, 'to': [], 'nums': []}
            o['to'] = sorted(set(o['to']) | set(sent_to))
            o['nums'] = sorted(set(o['nums']) | set(k for k, it in st['items'].items() if it.get('sent', '')[:10] == td))
            st['owner'] = o
        elif on and any(it.get('first') == td for it in st['items'].values()):   # 10.12.2026 ревью P4-35: новые есть, а доставить не удалось — строка всё равно
            o = st.get('owner') if (st.get('owner') or {}).get('d') == td else {'d': td, 'n': 0, 'to': [], 'nums': []}
            o['nums'] = sorted(set(o.get('nums') or []) | set(k for k, it in st['items'].items() if it.get('first') == td)); st['owner'] = o
        elif not on and st.get('last', {}).get('new') and st.get('day') == td:
            st['owner'] = st.get('owner') if (st.get('owner') or {}).get('d') == td else {'d': td, 'nums': [k for k, it in st['items'].items() if it.get('first') == td], 'to': [], 'dry': True}
    # 4) владельцу — одна строка в день, не раньше owner_at, только если были новые
    o = st.get('owner') or {}
    if work and o.get('d') == td and o.get('nums') and not o.get('done') and t.hour * 60 + t.minute >= hm(cfg.get('owner_at')):
        its = [st['items'][k] for k in o['nums'] if k in st['items']]
        txt = owner_text(len(its), its, [x for x in o.get('to') or []])
        if not on: dry(st, t, 'owner', 'Т. В.', txt); o['done'] = iso_(t)
        elif max_send and cfg.get('owner_max'):   # 08.12: владельцу — только Telegram (правило Т. В.); строку забирает окно Claude из tenders.bin
            r = str(max_send(txt)); o['done'] = iso_(t); o['r'] = r[:80]
        else: o['done'] = iso_(t); o['r'] = 'для окна Telegram'; o['txt'] = txt[:600]
        st['owner'] = o; ch = True
    save()
    if ch or not st.get('pub'):
        try: publish('tenders.bin', tenders_bin(st, t, cfg, on)); st['pub'] = iso_(t); save()
        except Exception as e: res.setdefault('err', []).append('tenders.bin: %s' % e.__class__.__name__)
    res.update(summary(st, today, cfg, on))
    if sent_to: log('тендеры: отправлено —', ', '.join(sent_to))
    if st.get('stop_day') == td: res['blocked'] = (st.get('blocked') or {}).get('why')
    res['state'] = 'ok' if not res.get('err') else 'ошибка: %s' % '; '.join(res['err'])[:200]
    return res


def summary(st, today, cfg, on):
    td = today.isoformat()
    op = [it for it in st['items'].values() if it.get('status') != 'expired']
    nw = [it for it in op if it.get('first') == td]
    e = min((it['end'] for it in op if it.get('end')), default='')
    line = 'Тендеры%s: открытых %d, новых сегодня %d%s%s' % (
        '' if on else ' (проверка, ничего не отправлено)', len(op), len(nw), ('; ближайший срок подачи %s.%s' % (e[8:10], e[5:7])) if e else '',
        '; сайт закрыл доступ — до завтра' if st.get('stop_day') == td else '')
    return {'line': line, 'open': len(op), 'new_today': len(nw)}


def tenders_bin(st, t, cfg, on):
    """для портала: открытые закупки (по сроку), последний поиск, проба; адресаты — только фамилии"""
    rows = sorted((it for it in st['items'].values() if it.get('status') != 'expired'), key=lambda x: (x.get('end') or '', -(x.get('nmc') or 0)))
    keep = ('num', 'law', 'how', 'name', 'cust', 'region', 'nmc', 'end', 'pub', 'okpd', 'url', 'status', 'first', 'to')
    return {'v': 1, 't': iso_(t), 'on': on, 'crit': {k: cfg.get(k) for k in ('laws', 'price_min', 'min_workdays', 'okpd2', 'exclude', 'bidder')},
            'last': st.get('last'), 'probe': st.get('probe'), 'blocked': st.get('blocked'),
            'owner': {k: (st.get('owner') or {}).get(k) for k in ('d', 'txt', 'done', 'r')} if (st.get('owner') or {}).get('txt') else None,   # 10.12.2026 ревью P4-35: строку владельцу забирает окно
            'rows': [{k: it.get(k) for k in keep} for it in rows[:300]]}
