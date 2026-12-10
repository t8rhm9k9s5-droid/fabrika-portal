# -*- coding: utf-8 -*-
"""Видеонаблюдение завода (Dahua) → портал и бот (19.11.2026, Т. В.: «вопрос по видеонаблюдению — Сотрудник1 всё прислал, надо делать»).
Источник — письма регистраторов с user39@example.org на 1c@ (тема «NVR ALERT» / «Тест»), реестр state/arch_index.jsonl (itm_arch.py:
у писем cctv@ — начало текста 'x' и снимки .jpg в arch/files, SVC_FROM / CCTV_FROM).
Что делает:
  1) st/cam.bin — события за 3 суток (камера, вид события, начало/конец, ночь/периметр), сводка по камерам и регистраторам;
  2) снимки событий периметра и ночные — зашифрованными файлами st/f/<sha>.bin (publish_file), не больше SNAP_MAX за прогон;
  3) ночью (20:00–07:00) движение/линия/вторжение на камерах периметра и ворот → alert(critical) → письмо, MAX, бот Telegram;
     не чаще раза в час на камеру и не больше NIGHT_MAX сообщений за ночь (в сообщении — сколько событий было с прошлого);
  4) «регистратор на связи»: регистратор молчит дольше SILENT_H часов → alert (раз в 6 ч, ночью — утром);
  5) системные события (потеря видео, сеть, диск) → alert.
  6) обход охраны (28.11.2026, №434): отметки «обход начал/закончил» из группы охраны MAX (state/obhod_from_bots.json) — окно, в котором
     камеры маршрута не тревожат (в ленте «обход»); без отметки — обходы и перерывы по графику GUARD; в cam.bin — блок obhod для страницы.
  7) тревоги обходов (28.11.2026, Т. В. «Только тревоги»): пропуск, опоздание > OBHOD_LATE_MIN, нет «закончил», отметки пропали —
     утром одним сообщением Сотрудник19 лично (state/obhod_dm.json → бот MAX; не подключён — письмом с 1c@), Т. В. — вечером, если были.
IP-адресов и паролей в публикуемых данных нет: регистраторы называются «Регистратор 1/2»."""
import json, os, re, datetime

FROM = 'user39@example.org'
DAYS = 3
NVR = {'249': 'Регистратор 1', '250': 'Регистратор 2'}      # по последнему числу адреса в письме; адрес на портал не идёт
PERIM = re.compile(r'ворот|периметр|проходн|собак|забор|парковк|перекр|гкз улица|гараж|арсенал|выход на погрузк', re.I)   # 10.12.2026, Т. В. (опрос ~21:05): гараж, хозарсенал, выход на погрузку — ночью тревожат как периметр; вагончики, курилка, часовня — только запись
SYS = re.compile(r'потер|видео ?сигн|сет|диск|hdd|disk|network|video ?loss|ip.?конфл', re.I)
SNAP_MAX = 40
SNAP_KEEP_H = 48                                 # 20.11.2026, Т. В.: «снимки на портале — 2 суток максимум, потом удаляются вообще»
NIGHT_MAX = 6
SILENT_H = 12
GAP_MIN = 60
# 19.11.2026, Т. В.: «ключевых событий не зафиксировано: пересечение периметра, проезд машин, в каких помещениях движение, в какое время,
#   соответствуют ли рабочему графику; не соответствует — оповещение Сотрудник19 и объяснение, почему там находились люди».
WORK_FROM, WORK_TO = '07:30', '20:00'            # рабочий график по умолчанию: пн–пт; сб, вс и вне этих часов — «вне графика»
IT_TO, IT_CC = ['user40@example.org'], ['user8@example.org']   # 19.11.2026: сисадмин Сотрудник45 И. В., копия — тех. директор; 28.11: itm@ в копию не ставим (Т. В. 16.11: ящик не трогаем)
IT_AT, IT_MIN_CAMS, IT_MAX = '08:30', 6, 3
SEC_TO = ['user10@example.org']               # начальник сторожевой службы Сотрудник19 С. В.
SEC_CC = ['user8@example.org']                    # Сотрудник20 А. В. — видеонаблюдение
SEC_AT = '07:40'                                 # утренняя сводка «вне графика» за ночь — раз в день
# 23.11.2026, Сотрудник45 И. В.: обходы охраны 21:00, 24:00, 4:00, 6:00 (25–30 мин) и перерывы 21:50–22:00, 01:50–02:00, 03:00–04:00, 06:20–06:30 —
#   «эти периоды нужно исключить из учёта»: в ленте событие остаётся (с пометкой), но тревог ночью и вопросов Сотрудник19 по нему нет
ROUNDS = [('21:00', '21:30'), ('00:00', '00:30'), ('04:00', '04:30'), ('06:00', '06:30')]   # обходы по графику
BREAKS = [('21:50', '22:00'), ('01:50', '02:00'), ('03:00', '04:00'), ('06:20', '06:30')]   # перерывы
GUARD = ROUNDS + BREAKS                          # то же, что до 28.11 (03:00–04:30 = перерыв 03:00–04:00 + обход 04:00)
# 28.11.2026, реестр №434: режим обхода по отметке охранника. В группе охраны MAX «обход начал» / «обход закончил» (или кнопка) → бот пишет
#   «От ботов»/obhod.json → bots_drive.py → state/obhod_from_bots.json. В окне отметки события камер МАРШРУТА — без ночных тревог и без вопросов
#   Сотрудник19, в ленте — «обход». Отметка «начал» в пределах часа от обхода по графику заменяет этот обход графика; отметки нет — работает график.
OBHOD_FILE = 'obhod_from_bots.json'
OBHOD_MAX_MIN = 60                               # «начал» без «закончил» — окно не дольше часа (забытая отметка не глушит камеры до утра)
OBHOD_SLACK_MIN = 60                             # насколько «начал» может отличаться от обхода по графику, чтобы заменить его
# 10.12.2026, Т. В.: камеры помещений (по списку камер портала) — только их глушит перерыв охраны. Вагончики, курилка, гараж, хозарсенал,
#   выход на погрузку, часовня, «канал N» — сомнительные: считаются периметром (перерыв их не глушит).
ROOM = re.compile(r'этаж|кресл|престиж|стул|диван|отдел кадров|склад|швейк|обивк|гальван|термопласт|ппу|сборк|мягк|столяр|шлифов|лесопил|'
                  r'покраск|самба|фанер|лазер|пресс|баччи|робомакс|пост|гефест|^0*12_гкз', re.I)
ROUTE = PERIM                                    # камеры маршрута: периметр, ворота, проходная (план обхода, приказ № 50 от 05.05.2023)


def _guard(t):
    hm = (t or '')[11:16]
    return any(a <= hm < b for a, b in GUARD)


def _pd(t):
    t = str(t or '')
    for f, n in (('%Y-%m-%dT%H:%M:%S', 19), ('%Y-%m-%dT%H:%M', 16)):
        try: return datetime.datetime.strptime(t[:n], f)
        except Exception: pass
    return None


def _slot(d):
    """ближайшее начало обхода по графику (datetime) не дальше OBHOD_SLACK_MIN от d, иначе None"""
    best = None
    for a, _ in ROUNDS:
        for dd in (-1, 0, 1):
            s = datetime.datetime(d.year, d.month, d.day, int(a[:2]), int(a[3:])) + datetime.timedelta(days=dd)
            df = abs((d - s).total_seconds()) / 60
            if df <= OBHOD_SLACK_MIN and (best is None or df < best[0]): best = (df, s)
    return best[1] if best else None


def obhod_windows(marks, t_now):
    """отметки [{a: start|end, t, who, src}] → окна [{t0, t1, who, src, how: end|cap|open}] по времени.
    Повторное «начал» внутри открытого окна — то же окно; «закончил» без «начал» или позже предела — не окно."""
    ms = sorted((m for m in marks or [] if isinstance(m, dict) and m.get('a') in ('start', 'end') and _pd(m.get('t'))), key=lambda m: str(m['t']))
    lim = datetime.timedelta(minutes=OBHOD_MAX_MIN)
    W, cur = [], None
    for m in ms:
        d = _pd(m['t'])
        if cur and d > cur['t0'] + lim: cur['how'] = 'cap'; W.append(cur); cur = None
        if m['a'] == 'start':
            if not cur: cur = {'t0': d, 'who': str(m.get('who') or '')[:40], 'src': str(m.get('src') or '')[:10]}
        elif cur:
            cur['t1'], cur['how'], cur['who1'] = d, 'end', str(m.get('who') or '')[:40]; W.append(cur); cur = None
    if cur: cur['how'] = 'open' if (_pd(t_now) or cur['t0']) < cur['t0'] + lim else 'cap'; W.append(cur)
    for w in W: w.setdefault('t1', w['t0'] + lim)
    return W


def guard_src(t, name, W):
    """почему событие не тревога: 'm' — окно отметки охранника (камера маршрута), 'b' — перерыв, 's' — обход по графику; None — обычное"""
    d = _pd(t)
    if d is None: return None
    if ROUTE.search(name or '') and any(w['t0'] <= d < w['t1'] for w in W): return 'm'
    hm = t[11:16]
    # 10.12.2026, Т. В. (опрос ~22:05): перерыв охраны глушит только камеры помещений; периметр, ворота и сомнительные камеры — тревожат всегда
    if ROOM.search(name or '') and not PERIM.search(name or '') and any(a <= hm < b for a, b in BREAKS): return 'b'
    done = {_slot(w['t0']) for w in W}
    for a, b in ROUNDS:
        if a <= hm < b:
            s = datetime.datetime(d.year, d.month, d.day, int(a[:2]), int(a[3:]))
            return None if s in done else 's'
    return None


def _hm16(d): return d.strftime('%Y-%m-%dT%H:%M')


def obhod_now(W, t_now):
    """для страницы: {'now': окно отметки, открытое сейчас | None, 'plan': обход по графику сейчас, если его не заменила отметка | None}"""
    op = [w for w in W if w['how'] == 'open']
    now_ = {'t0': _hm16(op[-1]['t0']), 't1': _hm16(op[-1]['t1']), 'who': op[-1]['who'], 'src': op[-1]['src']} if op else None
    d, hm, plan = _pd(t_now), t_now[11:16], None
    done = {_slot(w['t0']) for w in W}
    for a, b in ROUNDS:
        if d and a <= hm < b:
            s = datetime.datetime(d.year, d.month, d.day, int(a[:2]), int(a[3:]))
            if s not in done: plan = {'t0': _hm16(s), 't1': t_now[:11] + b}
    return {'now': now_, 'plan': plan}


# 10.12.2026 ревью P4-46: publish_now (st/obhod.bin) удалена — её никто не вызывал, obhod.bin портал не читает («идёт обход» — в cctv.bin → obhod)


def _marks(jload):
    j = jload(OBHOD_FILE, {}) or {}
    return j if isinstance(j, dict) and isinstance(j.get('marks'), list) else {'marks': []}


PULL = None                                      # тесты подставляют свою функцию; по умолчанию — bots_drive.pull (один файл с Диска сейчас)


def _pull(L, jload, log):
    try:
        if PULL: return PULL(L, jload, log)
        import bots_drive as BD
        return BD.pull(L, 'obhod.json', jload, log)
    except Exception as ex:
        log('  ! камеры: отметка обхода с Диска', ex.__class__.__name__); return False


# 28.11.2026, решение Т. В. (опрос «Обходы охраны: куда их отправлять в MAX?» → «Только тревоги»): обычные обходы никуда не шлём — только
#   портал (cam.bin → obhod) и статус робота. Тревоги — пропуск обхода по графику, опоздание сверх нормы, обход без отметки «закончил»,
#   отметки перестали приходить — одним сообщением за ночь Сотрудник19 С. В. лично в бот MAX (state/obhod_dm.json → «Для ботов» → бот MAX,
#   DirectFile.gs; бот у него не подключён — бот шлёт то же письмом с 1c@ на security@ с советом подключить бот), без копий.
#   Т. В. — только вечером в Telegram (alert → бот Telegram), если тревоги были. Каждая тревога — один раз (st['obal']).
#   Режим включается сам с первой отметкой охранника: до неё и через OBHOD_ACTIVE_D суток без отметок — тревог о пропусках нет.
OBHOD_LATE_MIN = 15                              # норма: начать обход не позже 15 мин после времени по графику
OBHOD_ACTIVE_D = 3                               # отметок нет 3 суток — одна тревога «отметки не приходят», дальше молчим до новой отметки
OBHOD_DM_AT = '07:30'                            # итог ночи Сотрудник19: после обхода 06:00 (+60 мин на отметку, +доставка); бот пишет лично 08–20
OBHOD_EVE_AT, OBHOD_EVE_TO = '19:20', '20:00'    # Т. В. — вечером, до тихих часов бота Telegram
OBHOD_DM_FILE, OBHOD_DM_KEEP = 'obhod_dm.json', 10
OBHOD_KUL = {'name': 'Сотрудник19', 'label': 'Сотрудник19 С. В. (начальник охраны)', 'mail': 'user10@example.org'}
KIND_OB = {'miss': 'пропуск обхода', 'late': 'опоздание', 'open': 'обход не закрыт', 'stop': 'отметки не приходят'}


def _d2(d): return d.strftime('%d.%m')


def obhod_check(st, W, marks, t_now):
    """новые тревоги обходов → st['obal'] {id: {t, k, txt, found}}; → список новых id. Обычные обходы — ничего."""
    al = st.setdefault('obal', {})
    now_ = _pd(t_now)
    ts = sorted(str(m.get('t')) for m in marks or [] if isinstance(m, dict) and _pd(m.get('t')))
    for t in ts:                                 # первая отметка (или первая после перерыва > OBHOD_ACTIVE_D) — начало учёта пропусков
        pv = _pd(st.get('ob_last'))
        if not st.get('ob_since') or (pv and _pd(t) - pv > datetime.timedelta(days=OBHOD_ACTIVE_D)): st['ob_since'] = t[:16]
        if t[:16] > (st.get('ob_last') or ''): st['ob_last'] = t[:16]
    new = []
    def add(i, t, k, txt):
        if i in al: return
        al[i] = {'t': t, 'k': k, 'txt': txt, 'found': t_now[:16]}; new.append(i)
    last = _pd(st.get('ob_last'))
    if not last or not now_: return new
    if now_ - last > datetime.timedelta(days=OBHOD_ACTIVE_D):
        add('ob-stop-' + st['ob_last'].replace('-', '').replace('T', '').replace(':', ''), st['ob_last'], 'stop',
            'отметок обходов нет с %s %s — если обходы идут, охранники перестали их отмечать (или сбой бота); тревоги о пропусках до новой отметки не шлём'
            % (_d2(last), st['ob_last'][11:16]))
        return new
    lo = max(_pd(st['ob_since']), now_ - datetime.timedelta(days=3))
    by = {}
    for w in W:
        s = _slot(w['t0'])
        if s and (s not in by or w['t0'] < by[s]['t0']): by[s] = w
    d0 = lo.date()
    while d0 <= now_.date():
        for a, _ in ROUNDS:
            s = datetime.datetime(d0.year, d0.month, d0.day, int(a[:2]), int(a[3:]))
            # «начал» засчитывается до s + OBHOD_SLACK_MIN, отметка доходит до робота через Диск (~10–20 мин)
            if s < lo or s + datetime.timedelta(minutes=OBHOD_SLACK_MIN + 20) > now_: continue
            sid = s.strftime('%Y%m%d%H%M'); nd = s - datetime.timedelta(hours=12)
            nk = _d2(nd) + '→' + _d2(nd + datetime.timedelta(days=1))
            w = by.get(s)
            if not w:
                add('ob-%s-miss' % sid, _hm16(s), 'miss', 'ночь %s, обход %s — не отмечен (нет «обход начал» до %s)'
                    % (nk, a, (s + datetime.timedelta(minutes=OBHOD_SLACK_MIN)).strftime('%H:%M')))
                continue
            late = int((w['t0'] - s).total_seconds() // 60)
            if late > OBHOD_LATE_MIN:
                add('ob-%s-late' % sid, _hm16(s), 'late', 'ночь %s, обход %s — начат в %s, на %d мин позже (норма — до %d мин)%s'
                    % (nk, a, w['t0'].strftime('%H:%M'), late, OBHOD_LATE_MIN, (', отметил ' + w['who']) if w.get('who') else ''))
            if w.get('how') == 'cap':
                add('ob-%s-open' % sid, _hm16(s), 'open', 'ночь %s, обход %s — начат в %s%s, «обход закончил» не отмечено (окно закрыто через %d мин)'
                    % (nk, a, w['t0'].strftime('%H:%M'), (' (' + w['who'] + ')') if w.get('who') else '', OBHOD_MAX_MIN))
        d0 += datetime.timedelta(days=1)
    edge = (now_ - datetime.timedelta(days=7)).strftime('%Y-%m-%dT%H:%M')
    st['obal'] = {k: v for k, v in al.items() if (v.get('found') or '') >= edge}
    return new


def obhod_notify(st, t_now, alert, jload, jsave, res):
    """утром — итог ночи Сотрудник19 (запись в state/obhod_dm.json для бота MAX), вечером — Т. В. (alert), если тревоги были; каждое — один раз"""
    al = st.get('obal') or {}
    today, hm = t_now[:10], t_now[11:16]
    if hm >= OBHOD_DM_AT and st.get('ob_dm_day') != today:
        todo = sorted((k for k, v in al.items() if not v.get('dm')), key=lambda k: al[k]['t'])
        if todo:
            nights = {al[k]['txt'].split(',')[0] for k in todo if al[k]['txt'].startswith('ночь ')}
            allmiss = [n for n in nights if not any(al[k]['k'] != 'miss' for k in todo if al[k]['txt'].startswith(n + ','))
                       and sum(1 for k in todo if al[k]['txt'].startswith(n + ',')) >= len(ROUNDS)]
            txt = ('Сотрудник52 Отчество1, доброе утро.\n\nОбходы охраны — отклонения от графика (%s):\n\n%s\n%s\n'
                   'Подскажите, пожалуйста, что произошло. Обходы отмечаются в группе охраны в MAX: «обход начал» / «обход закончил».\n\n'
                   'Портал «Фабрика» (по поручению Т. В. Сотрудник20)'
                   % (', '.join(sorted(nights)) or 'за сутки', '\n'.join('• ' + al[k]['txt'] for k in todo),
                      ('\nЗа %s нет ни одной отметки — если обходы были, проверьте, отмечают ли их охранники (возможен сбой бота).\n' % ', '.join(sorted(allmiss))) if allmiss else ''))
            dm = jload(OBHOD_DM_FILE, []) or []
            if not isinstance(dm, list): dm = []
            did = 'obhod-' + today
            if not any(isinstance(x, dict) and x.get('id') == did for x in dm):
                at = max(today + 'T08:00', t_now[:16])
                dm.append(dict(OBHOD_KUL, id=did, at=at, text=txt, subj='Обходы охраны: отклонения от графика (%s)' % (today[8:10] + '.' + today[5:7])))
                jsave(OBHOD_DM_FILE, dm[-OBHOD_DM_KEEP:])
            for k in todo: al[k]['dm'] = did
            res['obhod_dm'] = {'id': did, 'n': len(todo)}
        st['ob_dm_day'] = today
    if OBHOD_EVE_AT <= hm < OBHOD_EVE_TO and st.get('ob_eve_day') != today:
        frm = st.get('ob_eve_t') or ''
        E = sorted((k for k, v in al.items() if (v.get('found') or '') > frm), key=lambda k: al[k]['t'])
        if E:
            D = (jload('mx_direct_from_bots.json', {}, peek=True) or {}).get('direct') or {}
            how = []
            for did in sorted({al[k].get('dm') for k in E if al[k].get('dm')}):
                r = D.get(did) or {}
                how.append({'sent': 'лично в MAX', 'dup': 'лично в MAX', 'mail': 'письмом на security@ (бот у него не подключён)'}.get(r.get('st'), 'ещё не доставлено' + (' (%s)' % str(r.get('err'))[:80] if r.get('err') else '')))
            txt = ('Фабрика: обходы охраны — тревоги за сутки (%d)\n%s\n\nСотрудник19 С. В.: %s.'
                   % (len(E), '\n'.join('• ' + al[k]['txt'] for k in E), ', '.join(how) if how else 'сообщение будет утром'))
            res['obhod_eve'] = str(alert('obhod_eve:' + today, txt))[:80]
        st['ob_eve_day'], st['ob_eve_t'] = today, t_now[:16]


NAME_SEED ={'250|52': '052_Ворота', '250|50': '050_Периметр', '249|2': '002_Гараж', '249|3': '003_Часовня', '250|16': '016_Сборка Престиж'}

X_RX = {
    'ev': re.compile(r'Трев\.\s*событие:\s*(.+?)\s*(?:/|№ входного|Имя канала|Начало|Окончание|Имя трев|$)'),
    'ch': re.compile(r'№ входного канала тревоги:\s*(\d+)'),
    'name': re.compile(r'Имя канала тревожного входа:\s*(.+?)\s*(?:/|Начало|Окончание|Имя трев|$)'),
    'beg': re.compile(r'Начало\([^)]*\)\)?:\s*(\d\d)/(\d\d)/(\d{4})\s+(\d\d):(\d\d):(\d\d)'),
    'end': re.compile(r'Окончание\([^)]*\)\)?:\s*(\d\d)/(\d\d)/(\d{4})\s+(\d\d):(\d\d):(\d\d)'),
    'ip': re.compile(r'IP адрес:\s*\d+\.\d+\.\d+\.(\d+)'),
}
SNAP_RX = re.compile(r'^ch(\d+)_(\d{8})_(\d{6})', re.I)


def _dt(m):
    d, mo, y, h, mi, s = m.groups()
    return '%s-%s-%sT%s:%s:%s' % (y, mo, d, h, mi, s)


def _kind(ev):
    e = ev.lower()
    if 'тест' in e or e == 'test': return 'test'
    if 'движ' in e or 'motion' in e: return 'motion'
    if 'линии' in e or 'tripwire' in e or 'cross' in e: return 'line'
    if 'вторж' in e or 'intrusion' in e or 'зон' in e: return 'zone'
    if 'чел' in e or 'human' in e or 'smd' in e: return 'human'
    if SYS.search(e): return 'sys'
    return 'other'


KIND_RU = {'motion': 'движение', 'line': 'пересечение линии', 'zone': 'вторжение в зону', 'human': 'человек/машина', 'sys': 'системное', 'test': 'проверка связи', 'other': 'событие'}


def parse(r):
    """строка реестра → событие или None"""
    x = r.get('x') or ''
    s = r.get('s') or ''
    ev = {'mt': r.get('t') or ''}
    m = X_RX['ev'].search(x)
    raw_ev = (m.group(1).strip() if m else s).strip()
    ev['end'] = bool(re.search(r'\b(clear|кон\.?|конец|stop)\b', raw_ev, re.I))
    raw_ev = re.sub(r'\s*\b(Clear|Кон\.?|Start|Начало)\s*$', '', raw_ev, flags=re.I).strip()
    ev['ev'] = raw_ev[:60]
    ev['k'] = 'test' if s.strip().lower() in ('тест', 'test') else _kind(raw_ev)
    m = X_RX['ch'].search(x); ev['ch'] = int(m.group(1)) if m else None
    m = X_RX['name'].search(x); ev['name'] = m.group(1).strip()[:60] if m else ''
    m = X_RX['beg'].search(x) or X_RX['end'].search(x); ev['t'] = _dt(m) if m else ''
    m = X_RX['ip'].search(x); ev['nvr'] = NVR.get(m.group(1), 'Регистратор ?') if m else ''
    snaps = [a for a in r.get('a') or [] if re.search(r'\.jpe?g$', a.get('n') or '', re.I)]
    if snaps:
        ev['snap'] = snaps[0].get('sha') if snaps[0].get('p') else None
        ev['snap_n'] = snaps[0].get('n')
        sm = SNAP_RX.match(snaps[0].get('n') or '')
        if sm:
            if ev['ch'] is None: ev['ch'] = int(sm.group(1))
            if not ev['t']:
                d, t = sm.group(2), sm.group(3)
                ev['t'] = '%s-%s-%sT%s:%s:%s' % (d[:4], d[4:6], d[6:], t[:2], t[2:4], t[4:])
    if not x and not snaps and ev['k'] != 'test': return None
    if not ev['t']: ev['t'] = (ev['mt'] + ':00') if len(ev['mt']) == 16 else ev['mt']
    if not ev['name'] and ev['ch'] is not None: ev['name'] = 'канал %d' % ev['ch']
    h = int(ev['t'][11:13]) if len(ev['t']) >= 13 else 12
    ev['night'] = h >= 20 or h < 7
    ev['perim'] = bool(PERIM.search(ev['name']))
    return ev


# 23.11.2026, Т. В. (опрос «Только ночь 23:00–05:00»), после ответа Сотрудник19 С. В.: у этих камер графика нет —
#   011 парковка (дорога общего пользования) и 003 часовня (срабатывает на фары) — не фиксировать совсем;
#   052 ворота и 002 гараж — «вне графика» только ночью 23:00–05:00 (любой день). Остальные камеры — как раньше.
CAM_SCHED = [(re.compile(r'^0*11(?!\d)|парковк', re.I), None), (re.compile(r'^0*3(?!\d)|часовн', re.I), None),
             (re.compile(r'^0*52(?!\d)|ворот', re.I), ('23:00', '05:00')), (re.compile(r'^0*2(?!\d)|гараж', re.I), ('23:00', '05:00'))]


def _off(t, name=''):
    try: d = datetime.datetime.strptime(t[:16], '%Y-%m-%dT%H:%M')
    except Exception: return False
    hm = t[11:16]
    for rx, win in CAM_SCHED:
        if name and rx.search(name):
            if win is None: return False
            return hm >= win[0] or hm < win[1]
    try:                                         # 10.12.2026 аудит: праздники (1–8 января и др.) — тоже вне графика; рабочая суббота — в графике
        import mx_ctl as _M
        iso = d.date().isoformat(); hol, wsat = iso in _M.HOLIDAYS, iso in _M.WORKSAT
    except Exception: hol = wsat = False
    return (d.weekday() >= 5 and not wsat) or hol or hm < WORK_FROM or hm >= WORK_TO


def _read(L, since):
    idx = os.path.join(L, 'state', 'arch_index.jsonl')
    out, seen = [], set()
    if not os.path.exists(idx): return out
    with open(idx, encoding='utf-8') as f:
        for ln in f:
            if FROM not in ln: continue
            try: r = json.loads(ln)
            except Exception: continue
            if (r.get('fr') or '').lower() != FROM or (r.get('t') or '') < since: continue
            k = r.get('mid') or (r.get('t'), r.get('s'), r.get('u'))
            if k in seen: continue
            seen.add(k)
            e = parse(r)
            if e: out.append(e)
    out.sort(key=lambda e: e['t'])
    return out


def _snap_path(L, sha, n):
    for ext in ('.jpg', '.jpeg'):
        p = os.path.join(L, 'arch', 'files', sha + ext)
        if os.path.exists(p): return p
    return None


def run(L, log, jload, jsave, publish, publish_file, alert, now, mail_send=None):
    st = jload('cctv.json', {}) or {}
    t_now = now.strftime('%Y-%m-%dT%H:%M:%S')
    since = (now - datetime.timedelta(days=DAYS)).strftime('%Y-%m-%dT%H:%M')
    evs = _read(L, since)
    res = {'t': t_now[:16], 'n': len(evs)}
    # — имена каналов: из писем, где имя есть; старые письма без текста получают имя по каналу
    nm = st.setdefault('names', dict(NAME_SEED))
    for e in evs:
        nv_ = (e.get('nvr') or '').replace('Регистратор 1', '249').replace('Регистратор 2', '250')
        if e['ch'] is not None and e['name'] and not e['name'].startswith('канал '): nm['%s|%s' % (nv_, e['ch'])] = e['name']
    byc = {}
    for k_, v_ in nm.items(): byc.setdefault(k_.split('|')[1], set()).add(v_)
    for e in evs:
        if e['ch'] is not None and e['name'].startswith('канал '):
            nv_ = (e.get('nvr') or '').replace('Регистратор 1', '249').replace('Регистратор 2', '250')
            v_ = nm.get('%s|%s' % (nv_, e['ch'])) or (list(byc[str(e['ch'])])[0] if len(byc.get(str(e['ch'])) or ()) == 1 else None)
            if v_:
                e['name'] = v_; e['perim'] = bool(PERIM.search(v_))
                if not e.get('nvr'): e['nvr'] = {'249': 'Регистратор 1', '250': 'Регистратор 2'}.get([k for k, x in nm.items() if x == v_][0].split('|')[0], '')
        e['off'] = _off(e['t'], e.get('name') or '')
        e['zone'] = 'perim' if e['perim'] else 'room'
    mk = _marks(jload)
    W = obhod_windows(mk['marks'], t_now)

    def _apply(W):
        for e in evs:
            e['gsrc'] = guard_src(e['t'], e.get('name') or '', W)
            e['guard'] = bool(e['gsrc'])
            e['key'] = (not e['end']) and e['k'] not in ('test', 'sys') and e['off'] and not e['guard']
    _apply(W)
    # отметка из MAX идёт на хостинг через Диск (участок bots, 10 мин), а камеры ночью разбираются раз в час: есть будущая ночная тревога
    #   маршрута около обхода по графику — забрать отметку с Диска сейчас (один раз за прогон), чтобы не поднять тревогу на самого охранника
    mark = st.get('mark') or t_now
    if any(e['t'] > mark and not e['end'] and e['k'] not in ('test', 'sys') and e['night'] and e['perim'] and not e['guard']
           and ROUTE.search(e['name']) and _pd(e['t']) and _slot(_pd(e['t'])) for e in evs) and _pull(L, jload, log):
        mk = _marks(jload); W = obhod_windows(mk['marks'], t_now); _apply(W); res['obhod_pull'] = True
    # — снимки: периметр и ночь, свежие первыми
    pubs = set(st.get('snaps') or [])
    edge = (now - datetime.timedelta(hours=SNAP_KEEP_H)).strftime('%Y-%m-%dT%H:%M')
    want = [e for e in reversed(evs) if e.get('snap') and e['t'][:16] >= edge and (e['perim'] or e['night'] or e.get('key'))][:SNAP_MAX]
    nsnap = 0
    for e in want:
        if e['snap'] in pubs: continue
        p = _snap_path(L, e['snap'], e.get('snap_n'))
        if not p: e['snap'] = None; continue
        try:
            with open(p, 'rb') as f: raw = f.read()
            if publish_file(e['snap'], raw): pubs.add(e['snap']); nsnap += 1
        except Exception as ex: log('  ! камеры: снимок', ex.__class__.__name__, ex)
    # 20.11.2026: снимок живёт на портале не дольше SNAP_KEEP_H часов от события — потом файл st/f/<id>.bin удаляется с хостинга
    snapt = st.get('snapt') or {}
    for e in evs:
        if e.get('snap') and e['snap'] in pubs and e['snap'] not in snapt: snapt[e['snap']] = e['t'][:16]
    dropped = 0
    try: fdir = os.path.join(publish_file.__globals__['SITE'], 'st', 'f')
    except Exception: fdir = None
    for fid in list(pubs):
        tt = snapt.get(fid)
        if tt is None or tt >= edge: continue
        if fdir and re.match(r'^[0-9a-f]{16,40}$', fid):
            try: os.remove(os.path.join(fdir, fid + '.bin'))
            except FileNotFoundError: pass
            except Exception as ex: log('  ! камеры: снимок не удалён', ex.__class__.__name__); continue
        pubs.discard(fid); snapt.pop(fid, None); dropped += 1
    for e in evs:
        if e.get('snap') and e['t'][:16] < edge: e['snap'] = None
    st['snapt'] = {k: v for k, v in snapt.items() if k in pubs}; res['snaps_dropped'] = dropped
    _ord = sorted(pubs, key=lambda f: snapt.get(f) or '')         # 05.12.2026: было list(set)[-400:] — случайные 400; лишние файлы оставались в st/f навсегда
    _cut = _ord[:-400] if len(_ord) > 400 else []
    if _cut:
        try: publish_file.__globals__['unpublish_files'](_cut)
        except Exception as ex: log('  ! камеры: старые снимки не удалены', ex.__class__.__name__)
    st['snaps'] = _ord[-400:]; pubs = set(st['snaps'])
    for e in evs:
        if e.get('snap') and e['snap'] not in pubs: e['snap'] = None
    res['snaps'] = nsnap
    # — регистраторы: последнее письмо и последняя проверка связи
    nv = st.setdefault('nvr', {})
    for e in evs:
        if not e.get('nvr'): continue
        n = nv.setdefault(e['nvr'], {})
        if e['mt'] > (n.get('last') or ''): n['last'] = e['mt']
        if e['k'] == 'test' and e['mt'] > (n.get('test') or ''): n['test'] = e['mt']
    for name, n in nv.items():
        try: age = (now.replace(tzinfo=None) - datetime.datetime.strptime(n['last'][:16], '%Y-%m-%dT%H:%M')).total_seconds() / 3600
        except Exception: age = None
        n['ok'] = age is not None and age < SILENT_H
        if age is not None and age >= SILENT_H:
            alert('cctv_silent:' + name, 'Фабрика: видеонаблюдение — %s не присылал писем %d ч (последнее %s МСК). Проверьте, на связи ли регистратор '
                  'и работает ли отправка почты (Сотрудник45 И. В.).' % (name, int(age), n['last'].replace('T', ' ')))
    # — оповещения: только новые события после отметки (первый запуск — без «хвоста»); mark — выше (до отметки обхода)
    night_day = (now - datetime.timedelta(hours=7)).strftime('%Y-%m-%d')
    if st.get('night_day') != night_day: st['night_day'], st['night_n'] = night_day, 0
    last_cam = st.setdefault('last_cam', {})
    pend = st.setdefault('pend', {})
    sent = []
    # 10.12.2026 аудит: раньше событие разбиралось, только если его время позже общей отметки mark (время последнего события). Письмо,
    #   пришедшее с опозданием, или событие второго регистратора, у которого часы отстают, оказывалось «раньше отметки» — и тревога
    #   молча пропадала. Теперь — список уже разобранных событий за 3 суток (seen): новое событие разбирается, если его не было и оно
    #   не старше 6 ч. Первый прогон после выкладки (seen ещё нет) — как раньше, по mark, без «хвоста».
    had_seen = isinstance(st.get('seen'), list)
    seen = set(st.get('seen') or [])
    lo6 = (now - datetime.timedelta(hours=6)).strftime('%Y-%m-%dT%H:%M:%S')
    for e in evs:
        if e['end'] or e['k'] == 'test': continue
        eid = '%s|%s|%s|%s' % (e.get('nvr') or '', e['name'], e['t'], e['ev'])
        if eid in seen: continue
        seen.add(eid)
        if e['t'] <= (lo6 if had_seen else mark): continue
        key = (e.get('nvr') or '') + '|' + e['name']
        if e['k'] == 'sys':
            alert('cctv_sys:%s:%s' % (key, e['ev']), 'Фабрика: видеонаблюдение — %s: %s (%s), %s МСК.' % (e['name'] or e.get('nvr') or 'регистратор', e['ev'], e.get('nvr') or '', e['t'][11:16]))
            continue
        if not (e['night'] and e['perim']) or e.get('guard'): continue
        pend[key] = (pend.get(key) or 0) + 1
        lt = last_cam.get(key) or ''
        try: gap = (datetime.datetime.strptime(e['t'][:19], '%Y-%m-%dT%H:%M:%S') - datetime.datetime.strptime(lt[:19], '%Y-%m-%dT%H:%M:%S')).total_seconds() / 60 if lt else 1e9
        except Exception: gap = 1e9
        if gap < GAP_MIN or st['night_n'] >= NIGHT_MAX: continue
        n = pend.pop(key, 1)
        last_cam[key] = e['t']; st['night_n'] += 1
        more = (' (событий с прошлого сообщения: %d)' % n) if n > 1 else ''
        txt = ('Фабрика: камера %s — %s в %s МСК%s. Снимок — на портале: «План» → камера %s.'
               % (e['name'], KIND_RU.get(e['k'], 'событие'), e['t'][11:16], more, e['name'].split('_')[0]))
        r = alert('cctv_night:%s:%s' % (key, e['t'][:16]), txt, critical=True)
        sent.append({'cam': e['name'], 't': e['t'][11:16], 'r': str(r)[:60]})
    if evs: st['mark'] = max(mark, evs[-1]['t'])
    elif not st.get('mark'): st['mark'] = t_now
    _cur = {'%s|%s|%s|%s' % (e.get('nvr') or '', e['name'], e['t'], e['ev']) for e in evs}
    st['seen'] = sorted(seen & _cur)                      # только события из окна 3 суток — список не растёт
    res['night_sent'] = sent
    # — сводка по камерам
    day_ago = (now - datetime.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M')
    cams = {}
    for e in evs:
        if e['k'] == 'test' or e['end']: continue
        c = cams.setdefault((e.get('nvr') or '') + '|' + e['name'], {'name': e['name'], 'nvr': e.get('nvr') or '', 'ch': e['ch'], 'n24': 0, 'n3': 0, 'night': 0, 'last': '', 'perim': e['perim']})
        c['n3'] += 1
        if e['t'] >= day_ago: c['n24'] += 1
        if e['night']: c['night'] += 1
        if e['t'] > c['last']: c['last'] = e['t']
    items = [{'t': e['t'], 'k': e['k'], 'ev': e['ev'], 'name': e['name'], 'ch': e['ch'], 'nvr': e.get('nvr') or '', 'night': e['night'],
              'perim': e['perim'], 'snap': e.get('snap'), 'off': e.get('off'), 'key': e.get('key'), 'guard': e.get('guard'), 'gsrc': e.get('gsrc')}
             for e in reversed(evs) if not e['end'] and e['k'] != 'test'][:400]
    # — обходы для страницы (№434): идёт ли обход сейчас (по отметке или по графику), окна отметок за 3 суток и сколько событий маршрута в каждом
    olist = []
    for w in W:
        if _hm16(w['t1']) < since: continue
        n_ = sum(1 for e in evs if not e['end'] and e['k'] not in ('test', 'sys') and ROUTE.search(e['name']) and _pd(e['t']) and w['t0'] <= _pd(e['t']) < w['t1'])
        olist.append({'t0': _hm16(w['t0']), 't1': _hm16(w['t1']), 'who': w['who'], 'who1': w.get('who1') or '', 'src': w['src'], 'how': w['how'], 'n': n_})
    obhod = dict(obhod_now(W, t_now), list=list(reversed(olist))[:40], rounds=ROUNDS, breaks=BREAKS, max_min=OBHOD_MAX_MIN,
                 route='периметр, ворота, проходная', marks_t=str(mk.get('t') or '')[:16])
    res['obhod'] = {'marks': len(mk['marks']), 'win': len(olist), 'now': bool(obhod['now']), 'plan': bool(obhod['plan'])}
    # — 28.11.2026, Т. В. «Только тревоги»: тревоги обходов — Сотрудник19 утром лично (бот MAX), Т. В. — вечером; обычные обходы — только здесь (портал)
    try:
        res['obhod']['al'] = len(obhod_check(st, W, mk['marks'], t_now))
        obhod_notify(st, t_now, alert, jload, jsave, res)
    except Exception as ex: log('  ! камеры: тревоги обходов', ex.__class__.__name__, ex)
    obhod['alerts'] = [{'t': v['t'], 'k': v['k'], 'kr': KIND_OB.get(v['k'], ''), 'txt': v['txt'], 'dm': bool(v.get('dm'))}
                       for v in sorted((st.get('obal') or {}).values(), key=lambda v: v['t'], reverse=True)][:40]
    # — утренняя сводка Сотрудник19: события вне рабочего графика с прошлой сводки (периметр и помещения), просьба объяснить
    kul = st.get('kul') or {}
    today = t_now[:10]
    if mail_send and t_now[11:16] >= SEC_AT and kul.get('day') != today:
        frm = kul.get('t') or (now - datetime.timedelta(hours=14)).strftime('%Y-%m-%dT%H:%M:%S')
        K = [e for e in evs if e.get('key') and frm < e['t'] <= t_now]
        if K:
            grp = {}
            for e in K: grp.setdefault(e['name'], []).append(e)
            L_ = []
            for name in sorted(grp, key=lambda n: grp[n][0]['t']):
                es = grp[name]; ts = ', '.join(sorted({x['t'][8:10] + '.' + x['t'][5:7] + ' ' + x['t'][11:16] for x in es})[:12])
                L_.append('• %s (%s): %d %s — %s' % (name, 'периметр/ворота' if es[0]['perim'] else 'помещение', len(es), 'событ.' , ts))
            txt = ('Добрый день!\n\nПо камерам завода вне рабочего графика (будни %s–%s, выходные — весь день) зафиксировано движение:\n\n%s\n\n'
                   'Подскажите, пожалуйста, ответом на это письмо: кто находился в этих местах в это время и по какой причине (обход охраны, смена, разгрузка, '
                   'посторонние). Снимки событий — на портале «Фабрика», раздел «Видеонаблюдение».\n\nСпасибо!\nПортал «Фабрика» (по поручению Т. В. Сотрудник20)'
                   % (WORK_FROM, WORK_TO, '\n'.join(L_)))
            r = mail_send('Видеонаблюдение: движение вне рабочего графика %s — нужно пояснение' % (today[8:10] + '.' + today[5:7]), txt, SEC_TO, SEC_CC)
            if str(r).startswith('ok'): st['kul'] = {'day': today, 't': t_now, 'n': len(K), 'cams': len(grp)}
            res['kul'] = str(r)[:60]
        else:
            st['kul'] = {'day': today, 't': t_now, 'n': 0, 'cams': 0}
    # — 19.11.2026, Т. В. «надо автоматизировать роботом»: ночные оповещения включает сисадмин; робот сам по утрам смотрит, сколько камер прислали
    #   события за ночь 20:00–07:00, и если меньше IT_MIN_CAMS — одно мягкое письмо Сотрудник1 (не чаще раза в рабочий день, всего не больше IT_MAX раз)
    it = st.get('it') or {}
    if mail_send and now.weekday() < 5 and t_now[11:16] >= IT_AT and it.get('day') != today:
        n0 = (now - datetime.timedelta(days=1)).strftime('%Y-%m-%d') + 'T20:00'; n1 = today + 'T07:00'
        ncams = sorted({e['name'] for e in evs if n0 <= e['t'] < n1 and e['k'] != 'test'})
        it.update({'day': today, 'cams': len(ncams)})
        if len(ncams) >= IT_MIN_CAMS: it['ok'] = today
        elif int(it.get('sent') or 0) < IT_MAX:
            txt = ('Сотрудник1, добрый день!\n\nЗа ночь (%s 20:00 — %s 07:00) события прислали только %d камер(ы)%s. Для ночного контроля нужны оповещения '
                   'о движении/пересечении линии 20:00–07:00 на всех камерах периметра, ворот и складов, письмом на ящик видеонаблюдения, как сейчас.\n\n'
                   'Подскажите, пожалуйста, когда получится включить, или что мешает — поможем.\n\nСпасибо!\nПортал «Фабрика» (по поручению Т. В. Сотрудник20)'
                   % (n0[8:10] + '.' + n0[5:7], today[8:10] + '.' + today[5:7], len(ncams), (': ' + ', '.join(ncams[:8])) if ncams else ''))
            r = mail_send('Видеонаблюдение: ночные оповещения пришли не со всех камер (%s)' % (today[8:10] + '.' + today[5:7]), txt, IT_TO, IT_CC)
            if str(r).startswith('ok'): it['sent'] = int(it.get('sent') or 0) + 1
            res['it'] = str(r)[:60]
        st['it'] = it
    publish('cam.bin', {'v': 2, 't': t_now[:16], 'days': DAYS, 'items': items, 'work': [WORK_FROM, WORK_TO], 'kul': st.get('kul'), 'it': st.get('it'), 'obhod': obhod,
                        'cams': sorted(cams.values(), key=lambda c: c['last'], reverse=True),
                        'nvr': [{'name': k, 'last': v.get('last'), 'test': v.get('test'), 'ok': v.get('ok')} for k, v in sorted(nv.items())]})
    jsave('cctv.json', st)
    res['state'] = 'ok'
    res['cams'] = len(cams)
    return res
