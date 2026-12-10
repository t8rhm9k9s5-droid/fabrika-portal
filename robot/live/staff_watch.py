# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — еженедельная проверка штата коммерческого отдела (29.10.2026, пользователь: «проверка штатного расписания раз в неделю,
если человек уволен или вышел новый — куда ушёл функционал и у нового какой функционал»).

Раз в неделю (понедельник, с 09:00 МСК; вне очереди — файл ~/.fabrika_live/staff_watch_go) на хостинге, без Claude:
  1) список отдела code/ko_staff.json (его ведёт Claude по ответам руководителей и кадров: build/make_ko_staff.py) сравнивается
     со снимком прошлой проверки (state/staff_watch.json):
       • человек пропал из списка или стал «уволен» → «куда передан функционал»: его зоны и обязанности, вопрос руководителю;
       • новый человек → «какой функционал у нового сотрудника», вопрос руководителю;
  2) группа MAX «Коммерческий отдел» (~/.fabrika_max/poll.json → members, history_all.json): новый участник, которого нет в списке, —
     тоже «новый сотрудник?»; кто из списка не писал в группе 45 дней (и есть в группе только по списку) — «нет активности» (только на
     портал, без писем: отпуск, болезнь или увольнение — уточняется в отчёте владельцу);
  3) вопросы руководителям уходят письмом с itm@ (очередь mail_q, отдельный процесс) — по каждому изменению один раз, запреты
     mx_poll_cfg.json → ban соблюдаются; итог — st/staff.bin (портал: Продажи → Коммерческий отдел → «Изменения штата»).
Python 3.6."""
import datetime, json, os, re
try:
    import leaders as LD     # 03.11.2026: кому бот вопросов не задаёт (leaders.json)
except Exception:
    class LD:
        @staticmethod
        def is_lead(name=None, uid=None, mail=None, owner_uid=None, people=None): return ''

HERE = os.path.dirname(os.path.abspath(__file__))
MSK = datetime.timezone(datetime.timedelta(hours=3))
QUIET_DAYS = 45
HEADS = {'ОП Рязань': ('Сотрудник12 Ю. А.', 'user23@example.org'), 'Сеть офисов продаж': ('Сотрудник4 М. И.', 'user9@example.org'),
         'e-commerce': ('Сотрудник20 А. А.', 'user6@example.org'), 'Fabrikant UZ': ('Сотрудник8 К. В.', 'user17@example.org'),
         'Маркетинг': ('Сотрудник20 Т. В.', ''), 'Руководство': ('Сотрудник20 Т. В.', '')}
IGNORE_MAX = re.compile(r'попов|джанова|фабрикант|бот|claude', re.I)          # не работают (Т. В. 28.10) и боты


def _jl(p, d=None):
    try:
        with open(p, encoding='utf-8') as _cg1_file_1:
            return json.load(_cg1_file_1)
    except Exception: return d


def _norm(n): return re.sub(r'[^а-яa-z]', '', (n or '').lower().replace('ё', 'е'))


def _match(name, people):
    """имя из MAX («Сотрудник60 Сотрудник59», «Сотрудник47») → человек из списка или None"""
    w = [_norm(x) for x in (name or '').split() if len(_norm(x)) > 2]
    for p in people:
        pw = [_norm(x) for x in p['name'].split()] + [_norm(x) for a in p.get('aliases') or [] for x in a.split()]
        if w and w[0] in pw[:1] or (len(w) > 1 and any(x in pw[:1] for x in w)): return p
    one = [p for p in people if len(w) == 1 and len(p['name'].split()) > 1 and w[0] == _norm(p['name'].split()[1])]
    return one[0] if len(one) == 1 else None                              # только имя («Сотрудник47») — если совпадение одно


def _banned(cfg, mail, name):
    today = datetime.datetime.now(MSK).date().isoformat()
    for b in (cfg or {}).get('ban') or []:
        if b.get('until') and b['until'] < today: continue
        if (b.get('mail') and mail and b['mail'].lower() == mail.lower()) or (b.get('surname') and b['surname'].lower() in (name or '').lower()): return True
    return False


def check(ko, prev, members, last_seen, now):
    """→ (changes, snap). Чистая функция — для тестов."""
    people = [p for p in ko.get('people') or []]
    gone_st = {p['name']: p for p in people if p.get('status') == 'уволен'}
    cur = {p['name']: p for p in people if p.get('status') != 'уволен' and p['name'] not in gone_st}   # 10.12.2026 ревью P4-21: запись «уволен» сильнее записи из исходного файла
    snap = {'names': sorted(cur), 't': now.strftime('%Y-%m-%dT%H:%M'), 'max': sorted(set(members.values())) if members else (prev or {}).get('max') or []}
    changes = []
    if prev and prev.get('names'):
        old = set(prev['names'])
        for n in sorted(old - set(cur)):
            p = gone_st.get(n) or next((x for x in (prev.get('people') or []) if x.get('name') == n), {'name': n})
            changes.append(_gone(p, ko))
        for n in sorted(set(cur) - old):
            changes.append(_new(cur[n]))
    if members and prev and prev.get('max') is not None:
        for nm in sorted(set(members.values()) - set(prev.get('max') or [])):
            if IGNORE_MAX.search(nm) or _match(nm, people): continue
            changes.append({'kind': 'new', 'name': nm, 'src': 'MAX', 'what': 'новый участник группы «Коммерческий отдел», в списке отдела его нет',
                            'ask': 'Кто это и какой у него функционал (должность, офис, зоны ответственности)?', 'group': 'ОП Рязань'})
    quiet = []
    if last_seen:
        for p in cur.values():
            if p.get('group') not in ('Сеть офисов продаж', 'ОП Рязань'): continue
            ts = last_seen.get(p['name'])
            if ts is not None and (now.timestamp() - ts) / 86400 > QUIET_DAYS:
                quiet.append({'kind': 'quiet', 'name': p['name'], 'what': 'не писал(а) в группе «Коммерческий отдел» больше %d дней (последнее — %s)' % (QUIET_DAYS, datetime.datetime.fromtimestamp(ts, MSK).strftime('%d.%m.%Y'))})
    snap['people'] = [{'name': p['name'], 'group': p.get('group'), 'zones': p.get('zones'), 'duties': (p.get('duties') or [])[:12]} for p in cur.values()]
    return changes, quiet, snap


def _gone(p, ko):
    zn = {z['n']: z['t'] for z in ko.get('zones') or []}
    zs = ['%d. %s' % (n, zn.get(n, '')) for n in p.get('zones') or []]
    du = (p.get('duties') or [])[:6]
    what = ('зоны: ' + '; '.join(zs) if zs else '') + (('; ' if zs else '') + 'обязанности: ' + '; '.join(du) if du else '')
    return {'kind': 'gone', 'name': p['name'], 'group': p.get('group'), 'what': what or 'функционал не описан',
            'ask': 'Кому передан функционал %s (зоны, клиенты, сделки, доступы)? С какой даты?' % p['name']}


def _new(p):
    return {'kind': 'new', 'name': p['name'], 'group': p.get('group'), 'what': (p.get('role') or '') + (' · ' + p['group'] if p.get('group') else ''),
            'ask': 'Какой функционал у %s: обязанности, зоны ответственности, кто замещает, с какой даты?' % p['name']}


def letter(c):
    head = HEADS.get(c.get('group') or '', ('', ''))
    if c['kind'] == 'gone':
        subj = 'Штат коммерческого отдела: куда передан функционал — %s' % c['name']
        body = ('Добрый день!\n\nПо еженедельной проверке штата коммерческого отдела: %s больше нет в списке сотрудников (уволен(а) или переведён(а)).\n\n'
                'Что за ним(ней) было закреплено: %s.\n\nПрошу ответить на это письмо: кому передан этот функционал — по каждой зоне и обязанности одно ФИО, '
                'с какой даты; переданы ли клиенты, сделки в работе, доступы (почта, 1С, маркетплейсы) и документы.\n\n'
                'Автоматическая проверка портала «Фабрика» по поручению Т. В. Сотрудник20.') % (c['name'], c['what'])
    else:
        subj = 'Штат коммерческого отдела: функционал нового сотрудника — %s' % c['name']
        body = ('Добрый день!\n\nПо еженедельной проверке штата коммерческого отдела: новый сотрудник — %s%s.\n\n'
                'Прошу ответить на это письмо: какой у него функционал (обязанности по пунктам), какие зоны ответственности за ним, '
                'кто его замещает в отпуск и болезнь, с какой даты он работает, его почта.\n\n'
                'Автоматическая проверка портала «Фабрика» по поручению Т. В. Сотрудник20.') % (c['name'], (' (' + c['what'] + ')') if c.get('what') else '')
    return head, subj, body


def run(L, log, jload, jsave, publish, mail_send=None, iso=None, force=False):
    ko = _jl(os.path.join(HERE, 'ko_staff.json'))
    if not ko: return {'state': 'нет списка отдела (code/ko_staff.json)'}
    st = jload('staff_watch.json', {})
    now = datetime.datetime.now(MSK)
    go = os.path.join(L, 'staff_watch_go')
    week = now.strftime('%G-W%V')
    due = force or os.path.exists(go) or (now.weekday() == 0 and now.hour >= 9 and st.get('week') != week) or not st.get('snap') \
          or (st.get('retry') and now.weekday() < 5 and 9 <= now.hour < 18)   # 05.12.2026: письмо не ушло — повтор в рабочее время, не через неделю
    if not due: return {'state': 'ok', 'week': st.get('week'), 'next': 'понедельник 09:00'}
    M = os.path.join(os.path.dirname(L), '.fabrika_max')
    members = (_jl(os.path.join(M, 'poll.json'), {}) or {}).get('members') or {}
    H = (_jl(os.path.join(M, 'history_all.json'), {}) or {}).get('msgs') or {}
    people = ko.get('people') or []
    last = {}
    for m in H.values():
        if m.get('bot'): continue
        p = _match(m.get('name'), people)
        if p: last[p['name']] = max(last.get(p['name'], 0), (m.get('ts') or 0) / 1000)
    changes, quiet, snap = check(ko, st.get('snap'), members, last, now)
    cfg = _jl(os.path.join(HERE, 'mx_poll_cfg.json'), {})
    asked = st.get('asked') or {}
    retry = st.get('retry') or {}                          # 05.12.2026: вопросы, письмо по которым не ушло, — повтор
    changes = changes + [{x: y for x, y in c.items() if x not in ('asked_t', 'via')} for k, c in retry.items() if k not in {x['kind'] + ':' + x['name'] for x in changes}]
    known = set(ko.get('known_gone') or [])                 # 02.11.2026: уход уже решён собственником (куда передан функционал известно) — письмо не нужно
    for c in changes:
        key = c['kind'] + ':' + c['name']
        c['to'] = HEADS.get(c.get('group') or '', ('', ''))[0]
        if key in asked: c.update({k: asked[key].get(k) for k in ('asked_t', 'via') if asked[key].get(k)}); continue
        if c['kind'] == 'gone' and c['name'] in known:
            c['known'] = True; asked[key] = {'what': c.get('what'), 'ask': 'решено собственником — письмо не отправлялось', 'to': c['to']}; continue
        head, subj, body = letter(c)
        if head[1] and LD.is_lead(name=head[0], mail=head[1]):          # 03.11.2026: список «бот вопросов не задаёт» — письма нет, только отчёт владельцу
            c['via'] = 'без вопроса: список «бот вопросов не задаёт»'
        elif mail_send and head[1] and not _banned(cfg, head[1], head[0]):
            r = mail_send(subj, body, [head[1]], None, None, None, 'user1@example.org')
            c['asked_t'] = now.strftime('%Y-%m-%dT%H:%M'); c['via'] = str(r)[:60]
            log('штат: вопрос', head[0], '—', subj[:80], r)
        if 'asked_t' in c and not str(c.get('via') or '').startswith('ok'):   # 05.12.2026 (проверка кода): письмо не ушло — не отмечать «спрошено»,
            c['tries'] = int((retry.get(key) or {}).get('tries') or 0) + 1      # 10.12.2026 ревью P4-46: не больше 3 повторов, потом — в отчёт как «не ушло»
            if c['tries'] < 3: retry[key] = c; continue                       #   повтор в следующий прогон (снимок штата уже другой — держим в retry)
        retry.pop(key, None)
        asked[key] = {k: c.get(k) for k in ('asked_t', 'via', 'what', 'ask', 'to')}
        if str(c.get('via') or '').startswith('ok'): st['asked'] = asked; jsave('staff_watch.json', st)   # 03.12.2026 ревью п.2a: состояние сохраняется сразу после отправки (при обрыве по времени письмо не уйдёт повторно)
    hist = (st.get('hist') or []) + ([{'t': snap['t'], 'changes': changes}] if changes else [])
    st.update({'week': week, 'snap': snap, 'asked': asked, 'retry': retry, 'hist': hist[-30:], 't': snap['t']})
    jsave('staff_watch.json', st)
    pend = [dict(v, name=k.split(':', 1)[1], kind=k.split(':', 1)[0]) for k, v in asked.items() if not v.get('answer')][-20:]
    publish('staff.bin', {'v': 1, 't': snap['t'], 'changes': changes or pend, 'quiet': quiet, 'n': len(snap['names'])})
    if os.path.exists(go):
        try: os.replace(go, go + '.done')
        except Exception: pass  # необязательный шаг: сбой не мешает работе робота
    log('штат коммерческого отдела:', len(snap['names']), 'человек; изменений', len(changes), '; без активности', len(quiet))
    return {'state': 'ok', 'week': week, 'people': len(snap['names']), 'changes': len(changes), 'quiet': len(quiet)}
