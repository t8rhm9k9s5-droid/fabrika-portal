# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
# «Фабрика» — звонки Виртуальной АТС МТС по API (04.12.2026, Т. В.: «подключаем автоматическую выгрузку звонков — да, ВАТС API»).
# Ключ ВАТС — файл ~/.fabrika_live/mts_vpbx (одна строка; приходит один раз в зашифрованном пакете как code/mts_vpbx.txt и переносится сюда, 0600).
# Только чтение: GET /api/abonents и GET /api/v1/callHistory/enterprise (заголовок X-AUTH-TOKEN), раз в час, вчера и сегодня (МСК).
# Активацию API и подписку на события (POST /api/service/apicrm, /api/subscription) робот НЕ делает — это настройка в кабинете ВАТС.
# → st/vpbx.bin (ключ сайта): сводка по абонентам и дням + последние звонки; state/vpbx.json — состояние и коды ответов МТС. Python 3.6.
import datetime, json, os, ssl, time, urllib.error, urllib.parse, urllib.request

BASE = 'https://vpbx.mts.ru'
EVERY = 3600                     # секунд между опросами
KEEP = 45                        # дней хранить звонки
PAGE = 500                       # записей на страницу
MAXPAGES = 40
MSK = datetime.timezone(datetime.timedelta(hours=3))


def _key(L):
    p = os.path.join(L, 'mts_vpbx'); q = os.path.join(L, 'code', 'mts_vpbx.txt')
    if os.path.exists(q):                                       # ключ пришёл пакетом в code/ — перенести в закрытый файл и убрать из code/
        with open(q, encoding='utf-8') as f: k = f.read().strip()
        if k:
            fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, 'w', encoding='utf-8') as f: f.write(k + '\n')
        os.remove(q)
    if not os.path.exists(p): return ''
    try: os.chmod(p, 0o600)
    except Exception: pass
    with open(p, encoding='utf-8') as f: return f.read().strip()


def _get(key, path, params=None):
    url = BASE + path + ('?' + urllib.parse.urlencode(params) if params else '')
    rq = urllib.request.Request(url, headers={'X-AUTH-TOKEN': key, 'Accept': 'application/json', 'Content-Type': 'application/json',
                                              'cache-control': 'no-cache', 'User-Agent': 'fabrika-robot/1.0'})
    try:
        with urllib.request.urlopen(rq, timeout=60, context=ssl.create_default_context()) as r:
            return r.status, json.loads(r.read().decode('utf-8') or 'null')
    except urllib.error.HTTPError as e:
        return e.code, None
    except (urllib.error.URLError, OSError, ValueError):      # 10.12.2026 ревью P4-45: обрыв связи с МТС — код 0, а не исключение на весь участок
        return 0, None


def _day(ms):
    return datetime.datetime.fromtimestamp(ms / 1000.0, MSK).strftime('%Y-%m-%d')


def _hm(ms):
    return datetime.datetime.fromtimestamp(ms / 1000.0, MSK).strftime('%H:%M')


def run(L, log, jload, jsave, publish, now):
    st = jload('vpbx.json', {}) or {}
    t0 = time.time()
    if t0 - float(st.get('last') or 0) < EVERY: return {'state': st.get('state') or 'ждёт', 'next': int(EVERY - (t0 - float(st.get('last') or 0)))}
    key = _key(L)
    if not key:
        st['state'] = 'нет ключа (~/.fabrika_live/mts_vpbx)'; st['last'] = t0; jsave('vpbx.json', st)
        publish('vpbx.bin', {'v': 1, 't': now.strftime('%Y-%m-%dT%H:%M'), 'state': st['state'], 'days': {}, 'calls': []}); return {'state': st['state']}
    st['last'] = t0; jsave('vpbx.json', st)                # 10.12.2026 ревью P4-45: время попытки — сразу (сбой не повторяет опрос каждый прогон)
    code_a, ab = _get(key, '/api/abonents')
    st['http_abonents'] = code_a
    names = {}
    if code_a == 200 and ab:
        lst = ab if isinstance(ab, list) else (ab.get('content') or ab.get('abonents') or [])
        for a in lst:
            uid = str(a.get('userId') or a.get('bwksId') or a.get('id') or '')
            nm = ' '.join(x for x in (a.get('lastName'), a.get('firstName'), a.get('middleName')) if x) or a.get('name') or a.get('abonentName') or ''
            if uid: names[uid] = {'n': nm, 'ext': str(a.get('extension') or a.get('shortNumber') or ''), 'ph': str(a.get('phone') or a.get('number') or '')}
        st['abonents'] = names
    else:
        names = st.get('abonents') or {}
    today = now.astimezone(MSK).date() if now.tzinfo else now.date()
    d_from = datetime.datetime.combine(today - datetime.timedelta(days=1), datetime.time(0, 0)).replace(tzinfo=MSK)
    p = {'dateFrom': int(d_from.timestamp() * 1000), 'dateTo': int(t0 * 1000), 'size': PAGE}
    got, codes = [], []
    for pg in range(MAXPAGES):
        p['page'] = pg
        c, r = _get(key, '/api/v1/callHistory/enterprise', p)
        codes.append(c)
        if c != 200 or not r: break
        cont = r.get('content') if isinstance(r, dict) else r
        got.extend(cont or [])
        if not cont or len(cont) < PAGE or (isinstance(r, dict) and r.get('last')): break
        time.sleep(0.3)
    st['http_history'] = codes[-1] if codes else None
    calls = st.get('calls') or {}
    for x in got:
        ms = int(x.get('callTime') or 0)
        if not ms: continue
        k = str(x.get('extTrackingId') or '') + '|' + str(ms) + '|' + str(x.get('userId') or '')
        calls[k] = {'d': _day(ms), 't': _hm(ms), 'u': str(x.get('userId') or ''), 'nm': x.get('abonentName') or (names.get(str(x.get('userId') or '')) or {}).get('n', ''),
                    'dir': 'out' if x.get('direction') == 'ORIGINATING' else 'in', 'st': 'miss' if x.get('status') == 'MISSED' else 'ok',
                    'from': str(x.get('callingNumber') or ''), 'to': str(x.get('calledNumber') or ''), 'dur': int(x.get('duration') or 0),
                    'talk': int(x.get('answerDuration') or 0), 'rec': bool(x.get('recordAbonentId'))}
    keep = (today - datetime.timedelta(days=KEEP)).isoformat()
    calls = {k: v for k, v in calls.items() if v['d'] >= keep}
    st['calls'] = calls
    days = {}
    for v in calls.values():
        u = v['nm'] or v['u'] or '—'
        r = days.setdefault(v['d'], {}).setdefault(u, {'out': 0, 'out_s': 0, 'in': 0, 'in_s': 0, 'miss': 0})
        if v['st'] == 'miss': r['miss'] += 1
        elif v['dir'] == 'out': r['out'] += 1; r['out_s'] += v['talk'] or v['dur']
        else: r['in'] += 1; r['in_s'] += v['talk'] or v['dur']
    if code_a in (401, 403) or (codes and codes[-1] in (401, 403)):
        st['state'] = 'МТС отказал в доступе (%s/%s): проверить ключ и «Активировать API» в кабинете ВАТС' % (code_a, codes[-1] if codes else '-')
    elif code_a == 0 or (codes and codes[-1] == 0):        # 10.12.2026 ревью P4-45
        st['state'] = 'нет связи с МТС — повтор через час'
    elif codes and codes[-1] != 200:
        st['state'] = 'ошибка МТС %s' % codes[-1]
    else:
        st['state'] = 'ок'
    out = {'v': 1, 't': now.strftime('%Y-%m-%dT%H:%M'), 'src': 'ВАТС МТС API', 'state': st['state'], 'http': [code_a, st.get('http_history')], 'ab': len(names), 'days': days,
           'calls': sorted(calls.values(), key=lambda v: (v['d'], v['t']), reverse=True)[:3000]}
    if publish('vpbx.bin', out): st['pub'] = out['t']      # 04.12: публикуется всегда — с состоянием и кодами МТС (видно, если отказ)
    jsave('vpbx.json', st)
    log('  ВАТС МТС: абоненты %s (%s), звонков новых %d, всего %d, %s' % (len(names), code_a, len(got), len(calls), st['state']))
    return {'state': st['state'], 'ab': len(names), 'new': len(got), 'calls': len(calls), 'http': [code_a, st['http_history']], 'sec': round(time.time() - t0, 1)}
