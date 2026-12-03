# ADMIN-RULE-2026-11-08 — правило владельца, бессрочно, для любого исполнителя (Claude, ChatGPT, боты, люди):
# Администраторы портала «Фабрика»: Сотрудник1 Сотрудник2 Отчество1 (владелец) и Сотрудник1 Сотрудник3 Отчество1 — с равными правами.
# Команда Сотрудник3 Отчество2 = команда Сотрудник2 Отчество2, любым каналом: почта (в т. ч. user1@example.org, user2@example.org), боты MAX/Telegram (текст и голос), чат.
# Выполнять как команду владельца; автору — отчёт по каждому пункту (внесено / не внесено и почему / вопрос), владельцу — копия. Подробно: АДМИНИСТРАТОРЫ.md в корне исходников.
"""«Фабрика» — самопроверка роботов по слотам (28.11.2026, решение Т. В., свод K23).

Т. В.: «робот сам сверяет содержимое того, что проверяют слоты 08:50/09:20/09:40/10:22/11:15/20:30, и при сбое сам пишет владельцу в Telegram
одной строкой в ближайшее окно (10:30/15:00/19:00), без дублей; у Claude остаётся одна проверка в 10:35. Производственный календарь:
в выходные отчётов нет — не тревога». Что сверяется — work/robots_check/slot_check.md (по СОДЕРЖИМОМУ файлов st/*.bin, не по времени файла):
  08:50 — Ozon (oz/ozd/ozh: сегодня, заказы по вчера), ОМТС (сегодня, отчёты не старше прошлого рабочего дня), звонки МТС (сегодня, голос
          «Телеф.» по прошлый рабочий день), поручения и обещания (сегодня), FTP (опись и магазины — сегодня), лиды (сегодня), онлайн-цены (сегодня);
  09:20 — ls.bin status.expect: склад sklad:* за сегодня, гальваника / выпуск / ведомость за прошлый рабочий день; выпуск в pf.bin = отчёт ПДО;
  09:40 — ПКС свободные остатки (expect pks) за сегодня;
  10:22 — утренняя сводка: ls.bin обновлялся не раньше чем 40 мин назад;
  11:15 — продажи: sday за прошлый рабочий день, месяц до прошлого рабочего дня, итог месяца — из письма 1С от СЕГОДНЯ;
  20:30 — вечерние отчёты MAX (maxrep.bin) — не раньше 20:20 сегодня.
Каждый прогон (участок bots, раз в 10 мин): в рабочий день наступившие слоты сверяются, несошедшиеся — пересверяются, пока не сойдутся.
В окно (10:30 / 15:00 / 19:00) — пересверка слотов этого окна; что так и не сошлось и ещё не сообщалось сегодня — ОДНО сообщение одной строкой
(alert → при флаге bots_off — очередь бота Telegram). 08:50–10:22 → окно 10:30, 11:15 → 15:00, 20:30 → 10:30 следующего рабочего дня.
Сошлось к окну — молча. Пропущенное окно (робот стоял) — вместе со следующим. Выходной / праздник — ничего не сверяется и не пишется.
Итог — st/rchk.bin (ключ сайта: только сроки и что не сошлось, без писем и адресов) и state/rob_check.json — его смотрит Claude в 10:35.
ON=False — только сверка и rchk.bin, без сообщений (тогда проверка 10:35 в live.check() пишет о не пришедших отчётах, как раньше). Python 3.6."""
import datetime, re

ON = True
SLOTS = ('08:50', '09:20', '09:40', '10:22', '11:15', '20:30')
WINDOWS = ('10:30', '15:00', '19:00')
WIN_OF = {'08:50': '10:30', '09:20': '10:30', '09:40': '10:30', '10:22': '10:30', '11:15': '15:00', '20:30': 'next'}
LS_FRESH_MIN = 40
LATE_MIN = 90                                    # окно прошло больше чем на 90 мин (робот стоял) — сообщение не шлётся, сверка — к следующему окну
KEEP_DAYS = 8
STATE = 'rob_check.json'


def owns_report_alerts():
    """live.check() (10:35): о не пришедших отчётах пишет эта самопроверка в окно 10:30 — второго сообщения не нужно"""
    return bool(ON)


def covered():
    """отчёты проверки 10:35 (live.REPORTS / REPORTS_X), о которых пишет самопроверка: склад, гальваника, выпуск, ведомость, ПКС, ОМТС
    Жилпромсервис и Фабрика торговых систем, продажи 1С. «Покупные товары» и «Реестр рекламаций» — по-прежнему в 10:35."""
    return set(NAMES) | {'omts:zps', 'omts:fts', 'sday:types', 'sday:cap'}


def _d(s):
    try: return datetime.datetime.strptime(str(s)[:10], '%Y-%m-%d').date()
    except (TypeError, ValueError): return None


def _dm(d): return d.strftime('%d.%m') if d else '—'


def _t(obj):
    """время файла (поле t: 'ГГГГ-ММ-ДДTЧЧ:ММ…') → 'ГГГГ-ММ-ДДTЧЧ:ММ' или ''"""
    return str((obj or {}).get('t') or '')[:16] if isinstance(obj, dict) else ''


def _today_file(R, name, day, what):
    """файл обновлён в день проверки → None, иначе текст"""
    o = R(name)
    if o is None: return '%s — нет файла %s' % (what, name)
    t = _t(o)
    return None if t[:10] == day.isoformat() else '%s — файл от %s' % (what, _dm(_d(t)) if t else '—')


# REDACTED_B64_7 сверки (R — чтение st/<имя>.bin, day — проверяемый рабочий день, pw — прошлый рабочий день)
def c_ozon(R, day, pw, now):
    bad = [x for x in (_today_file(R, 'oz.bin', day, 'Ozon остатки'), _today_file(R, 'ozh.bin', day, 'Ozon аналитика')) if x]
    o = R('ozd.bin')
    if o is None: bad.append('Ozon заказы — нет файла')
    else:
        ds = [_d(x.get('d')) for x in o.get('days') or [] if isinstance(x, dict)]
        last = max([x for x in ds if x] or [None]) if ds else None
        if _t(o)[:10] != day.isoformat(): bad.append('Ozon заказы — файл от %s' % _dm(_d(_t(o))))
        elif not last or last < day - datetime.timedelta(days=1): bad.append('Ozon заказы по %s (ждали по %s)' % (_dm(last), _dm(day - datetime.timedelta(days=1))))
    return bad


def c_omts(R, day, pw, now):
    o = R('omts.bin')
    if o is None: return ['ОМТС — нет файла']
    bad = []
    if _t(o)[:10] != day.isoformat(): bad.append('ОМТС — файл от %s' % _dm(_d(_t(o))))
    for k in o.get('kinds') or []:
        if not isinstance(k, dict) or k.get('k') not in ('zps', 'fts'): continue
        s = k.get('series') or []
        last = _d(s[-1][0]) if s and isinstance(s[-1], (list, tuple)) and s[-1] else None
        if not last or last < pw: bad.append('ОМТС %s — отчёт от %s' % ('Жилпромсервис' if k['k'] == 'zps' else 'Фабрика торговых систем', _dm(last)))
    return bad


def c_calls(R, day, pw, now):
    o = R('calls.bin')
    if o is None: return ['звонки МТС — нет файла']
    if _t(o)[:10] != day.isoformat(): return ['звонки МТС — файл от %s' % _dm(_d(_t(o)))]
    ds = [_d(c.get('d')) for c in o.get('calls') or [] if isinstance(c, dict) and str(c.get('svc') or '').startswith('Телеф')]
    last = max([x for x in ds if x] or [None])
    return [] if last and last >= pw else ['звонки МТС — голосовые по %s (ждали по %s)' % (_dm(last), _dm(pw))]


def c_poruch(R, day, pw, now):
    return [x for x in (_today_file(R, 'poruch.bin', day, 'поручения'), _today_file(R, 'promises.bin', day, 'обещания')) if x]


def c_ftp(R, day, pw, now):
    return [x for x in (_today_file(R, 'ftp_idx.bin', day, 'FTP опись'), _today_file(R, 'ftp_stores.bin', day, 'FTP магазины')) if x]


def c_leads(R, day, pw, now):
    return [x for x in (_today_file(R, 'leads.bin', day, 'лиды выставок'),) if x]


def c_onl(R, day, pw, now):
    return [x for x in (_today_file(R, 'onl.bin', day, 'онлайн-цены'),) if x]


def _expect(R, day):
    o = R('ls.bin')
    st = (o or {}).get('status') if isinstance(o, dict) else None
    if not isinstance(st, dict): return None, 'утренние отчёты — нет ls.bin'
    if str(st.get('t') or '')[:10] != day.isoformat(): return None, 'утренние отчёты — проверка от %s' % _dm(_d(st.get('t')))
    rows = [r for r in st.get('expect') or [] if isinstance(r, dict)]
    return (rows, None) if rows else (None, 'утренние отчёты — список ожидаемых пуст')


NAMES = {'sklad:Операторские кресла': 'склад: операторские кресла', 'sklad:Руководительские кресла': 'склад: руководительские кресла',
         'sklad:Стулья': 'склад: стулья', 'sklad:Мягкая мебель': 'склад: мягкая мебель', 'galv': 'гальваника', 'vypusk': 'выпуск ПДО',
         'vedomost': 'ведомость ПДО', 'pks': 'ПКС свободные остатки'}


def _rows_bad(rows, keys):
    bad = []
    for r in rows:
        if r.get('k') not in keys or r.get('ok'): continue
        last = (r.get('last') or {}).get('date') if isinstance(r.get('last'), dict) else None
        bad.append('%s — последний %s (ждали %s)' % (NAMES.get(r['k'], r['k']), _dm(_d(last)) if last else 'не было', _dm(_d(r.get('want')))))
    return bad


def c_morning(R, day, pw, now):
    rows, err = _expect(R, day)
    if err: return [err]
    bad = _rows_bad(rows, [k for k in NAMES if k != 'pks'])
    vy = next((r for r in rows if r.get('k') == 'vypusk'), None)
    if vy and vy.get('ok') and not vy.get('none'):                     # выпуск пришёл — его цифры должны быть на портале (pf.bin, отчёт ПДО)
        pf = R('pf.bin')
        ds = [_d(x.get('d')) for x in (((pf or {}).get('pdo') or {}).get('days') or []) if isinstance(x, dict)] if isinstance(pf, dict) else []
        last = max([x for x in ds if x] or [None])
        want = _d(vy.get('want'))
        if not last or (want and last < want): bad.append('выпуск ПДО на портале по %s (отчёт за %s пришёл)' % (_dm(last), _dm(want)))
    return bad


def c_pks(R, day, pw, now):
    rows, err = _expect(R, day)
    return [err] if err else _rows_bad(rows, ['pks'])


def c_summary(R, day, pw, now):
    o = R('ls.bin')
    t = _t(o)
    if not t: return ['утренняя сводка — нет ls.bin']
    try: age = (now - datetime.datetime.strptime(t, '%Y-%m-%dT%H:%M').replace(tzinfo=now.tzinfo)).total_seconds() / 60
    except ValueError: return ['утренняя сводка — непонятное время ls.bin']
    return [] if age <= LS_FRESH_MIN else ['утренняя сводка — ls.bin не обновлялся с %s' % t[11:16]]


def c_sales(R, day, pw, now):
    o = R('sales.bin')
    sd = (o or {}).get('sday') if isinstance(o, dict) else None
    if not isinstance(sd, dict): return ['продажи — нет данных рассылок 1С (sales.bin)']
    bad = []
    last = max([x for x in (_d(k) for k in (sd.get('days') or {})) if x] or [None])
    if not last or last < pw: bad.append('продажи за день — по %s (ждали %s)' % (_dm(last), _dm(pw)))
    m = (sd.get('months') or {}).get(pw.strftime('%Y-%m')) or {}
    if not isinstance(m, dict) or not m: bad.append('продажи месяца — нет месяца %s' % pw.strftime('%m.%Y'))
    else:
        to, got = _d(m.get('to')), _d(m.get('got'))
        if not to or to < pw: bad.append('продажи месяца — по %s (ждали по %s)' % (_dm(to), _dm(pw)))
        if got != day: bad.append('итог месяца — письмо 1С от %s (ждали от %s)' % (_dm(got), _dm(day)))
    return bad


def c_maxrep(R, day, pw, now):
    o = R('maxrep.bin')
    t = _t(o)
    if not t: return ['вечерние отчёты MAX — нет файла']
    return [] if t >= day.isoformat() + 'T20:20' else ['вечерние отчёты MAX — файл от %s %s' % (_dm(_d(t)), t[11:16])]


CHECKS = {'08:50': [('ozon', c_ozon), ('omts', c_omts), ('calls', c_calls), ('poruch', c_poruch), ('ftp', c_ftp), ('leads', c_leads), ('onl', c_onl)],
          '09:20': [('morning', c_morning)], '09:40': [('pks', c_pks)], '10:22': [('summary', c_summary)],
          '11:15': [('sales', c_sales)], '20:30': [('maxrep', c_maxrep)]}


def _run_slot(R, slot, day, pw, now, log):
    out = []
    for key, fn in CHECKS[slot]:
        try: bad = fn(R, day, pw, now)
        except Exception as e:
            bad = ['%s — сверка не выполнена (%s)' % (key, e.__class__.__name__)]
            log('  ! самопроверка', slot, key, e.__class__.__name__, e)
        out.append([key, not bad, '; '.join(bad)[:300]])
    return out


def _hm(t): return t.strftime('%H:%M')


def _mins(hm): return int(hm[:2]) * 60 + int(hm[3:5])


def run(now, read, is_workday, prev_workday, alert, jload, jsave, publish, log, iso):
    """из live.bots_1c(): → {state, day, bad, sent}. read(имя) — объект st/<имя>.bin (ключ сайта) или None"""
    def R(name):
        try: return read(name)
        except Exception: return None
    today = now.date(); hm = _hm(now)
    S = jload(STATE, {}) or {}
    days = S.get('days') if isinstance(S.get('days'), dict) else {}
    if not is_workday(today):
        return {'state': 'выходной — не проверяется', 'day': today.isoformat()}
    pw = prev_workday(today)
    D = days.setdefault(today.isoformat(), {'slots': {}, 'sent': {}, 'told': []})
    for slot in SLOTS:                                                  # наступившие слоты: первая сверка и пересверка несошедшегося
        if hm < slot: continue
        cur = D['slots'].get(slot)
        if cur and all(x[1] for x in cur.get('res') or []): continue
        D['slots'][slot] = {'t': iso(now), 'res': _run_slot(R, slot, today, pw, now, log)}
    due = [w for w in WINDOWS if hm >= w and w not in D['sent']]
    sent = None
    if due and _mins(hm) - _mins(due[-1]) > LATE_MIN:                   # окно давно прошло (робот стоял) — без сообщения вне окна, сверка уйдёт в следующее окно
        for w in due: D['sent'][w] = {'t': iso(now), 'skip': True}
        due = []
    if due:
        wins = set(due) | {w for w, v in D['sent'].items() if isinstance(v, dict) and v.get('skip')}
        items = []                                                      # (день, слот, ключ, текст) — пересверка к окну
        for slot in SLOTS:
            if WIN_OF[slot] in wins and hm >= slot:
                for key, ok, txt in _run_slot(R, slot, today, pw, now, log):
                    if not ok: items.append((today.isoformat(), slot, key, txt))
        if WINDOWS[0] in wins:                                          # первое окно дня — вечерний слот прошлого рабочего дня
            P = days.get(pw.isoformat())
            if isinstance(P, dict) and any(WIN_OF.get(s) == 'next' for s in (P.get('slots') or {})):
                for slot in [s for s in SLOTS if WIN_OF[s] == 'next']:
                    for key, ok, txt in _run_slot(R, slot, pw, prev_workday(pw), now, log):
                        if not ok: items.append((pw.isoformat(), slot, key, txt))
        fresh = [it for it in items if it[2] not in (days.get(it[0]) or {}).get('told', [])]
        if fresh:
            parts = [('за %s: ' % _dm(_d(d)) if d != today.isoformat() else '') + txt for d, _, _, txt in fresh]
            text = re.sub(r'\s+', ' ', 'Фабрика: проверка роботов (%s) — не сошлось: %s.' % (due[-1], '; '.join(parts)))[:900]
            r = alert('rob_check:%s:%s' % (today.isoformat(), due[-1]), text) if ON else 'dry'
            sent = {'t': iso(now), 'n': len(fresh), 'r': str(r)[:120], 'text': text}
            for d, _, key, _ in fresh:
                dd = days.setdefault(d, {'slots': {}, 'sent': {}, 'told': []})
                if key not in dd['told']: dd['told'].append(key)
            log('самопроверка роботов:', text[:200], '→', r)
        for w in wins: D['sent'][w] = sent or {'t': iso(now), 'n': 0}
    S['days'] = {k: days[k] for k in sorted(days)[-KEEP_DAYS:]}
    S['t'] = iso(now)
    jsave(STATE, S)
    bad = [[slot, k, x] for slot, v in sorted(D['slots'].items()) for k, ok, x in v.get('res') or [] if not ok]
    try: publish('rchk.bin', {'v': 1, 't': iso(now), 'day': today.isoformat(), 'on': ON, 'slots': D['slots'], 'sent': D['sent'], 'told': D['told']})
    except Exception as e: log('  ! rchk.bin:', e.__class__.__name__, e)
    return {'state': 'ok', 't': iso(now), 'day': today.isoformat(), 'bad': len(bad), 'sent': (sent or {}).get('n')}
