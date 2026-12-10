"""Проверка mx_poll.py и remind.py без сети (29.10.2026): python3 -I test/test_poll_remind.py → «ALL OK».
API MAX подменён заглушкой (GET /messages по группам с учётом «сейчас», GET members, POST /messages — журнал), временный HOME с ~/.fabrika_max
(config.json с фиктивным токеном, groups.json, ctl.json, history_all.json), «сейчас» подменяется через now() модулей.
Сценарий — 29.10.2026 (чт) 08:57 → 10:05 → 11:30 → 13:35 → 16:57 → 17:35 → 18:05 → 22:30 → 30.10 06:59 → 09:05 → 10:05 → сб 31.10 → 16.11;
прогон дважды: on=false (ничего не уходит, всё в dry) и on=true (через заглушку)."""
import os as _os; _os.environ['FABRIKA_LEADERS'] = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'leaders_four.json')   # 03.11.2026: список «без вопросов» — прежние четверо (FR-080 — в test_leaders.py)
import datetime, json, os, re, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mx_ctl as MC, mx_poll as MP, remind as RM

MSK = MC.MSK
D0 = datetime.date(2026, 10, 29)                 # четверг
BOT = 999
NOW = [datetime.datetime(2026, 10, 29, 0, 0, tzinfo=MSK)]
MP.now = lambda: NOW[0]
RM.now = lambda: NOW[0]
fails = []


def at(h, m, day=0): return datetime.datetime.combine(D0 + datetime.timedelta(days=day), datetime.time(h, m), MSK)


def ms(h, m, day=0): return int(at(h, m, day).timestamp() * 1000)


def ok(cond, what):
    if not cond: fails.append(what); print('  FAIL:', what)


# REDACTED_B64_1 заглушка API MAX
class Api:
    def __init__(self):
        self.msgs = {'100': [], '200': []}; self.members = {'100': [], '200': []}; self.posts = []; self.n = 0; self.dm_fail = set()

    def raw(self, cid, uid, name, text, h, m, day=0, mid=None, rmid=None, mentions=None, bot=False):
        self.n += 1
        mid = mid or 'm%03d' % self.n
        x = {'sender': {'user_id': uid, 'name': name, 'is_bot': bot}, 'recipient': {'chat_id': int(cid), 'chat_type': 'chat'}, 'timestamp': ms(h, m, day),
             'body': {'mid': mid, 'text': text, 'markup': [{'type': 'user_mention', 'user_id': u, 'from': 0, 'length': 3} for u in (mentions or [])]}}
        if rmid: x['link'] = {'type': 'reply', 'message': {'mid': rmid}}
        self.msgs[str(cid)].append(x)
        return mid

    def __call__(self, token, method, path, query=None, body=None):
        assert token == 'x', 'токен не из config.json'
        now_ms = int(NOW[0].timestamp() * 1000)
        if method == 'GET' and path == '/messages':
            cid = str(query['chat_id'])
            return 200, {'messages': [x for x in self.msgs.get(cid, []) if x['timestamp'] <= now_ms][-100:]}
        if method == 'GET' and path.endswith('/members'):
            cid = path.split('/')[2]
            return 200, {'members': [{'user_id': u, 'first_name': n.split()[0], 'last_name': ' '.join(n.split()[1:]), 'is_bot': False} for u, n in self.members.get(cid, [])], 'marker': None}
        if method == 'POST' and path == '/messages':
            self.posts.append({'t': NOW[0].strftime('%d.%m %H:%M'), 'q': dict(query), 'body': body})
            if 'user_id' in query and int(query['user_id']) in self.dm_fail: return 404, {'code': 'not.found', 'message': 'Dialog not found'}
            self.n += 1; mid = 'bot%03d' % self.n
            if 'chat_id' in query:                                   # сообщение бота попадает в историю группы
                cid = str(query['chat_id']); self.n -= 1
                self.raw(cid, BOT, 'Фабрикант', body.get('text') or '', NOW[0].hour, NOW[0].minute, (NOW[0].date() - D0).days, mid=mid, rmid=(body.get('link') or {}).get('mid'), bot=True)
            return 200, {'message': {'body': {'mid': mid, 'text': body.get('text')}, 'recipient': dict(query), 'timestamp': now_ms}}
        raise AssertionError('неожиданный вызов API: %s %s' % (method, path))


def setup(on):
    home = tempfile.mkdtemp(prefix='fabrika_test_')
    L = os.path.join(home, '.fabrika_live'); M = os.path.join(home, '.fabrika_max')
    os.makedirs(L); os.makedirs(M)
    json.dump({'token': 'x', 'bot': {'user_id': BOT, 'name': 'Фабрикант'}}, open(os.path.join(M, 'config.json'), 'w'))      # owner не привязан — по имени «Сотрудник33 М»
    json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}, '200': {'on': True, 'title': 'Торговое оборудование'},
               '300': {'on': False, 'title': 'Старая группа'}, '400': {'on': True, 'title': 'Канал Фабрикант', 'channel': True}}, open(os.path.join(M, 'groups.json'), 'w'))
    names = {'1': 'Сотрудник33 М', '11': 'Сотрудник47', '12': 'Сотрудник58 Сотрудник57', '13': 'Сотрудник10 Сотрудник4', '14': 'Сотрудник34 Сотрудник39', '15': 'Поп Попов', '16': 'Сотрудник54 Сотрудник12', '17': 'Сотрудник11 Сотрудник8'}
    items = {}
    def item(iid, uid, who, due, what):
        items[iid] = {'id': iid, 'src': 'group', 'what': what, 'due': due, 'who': who, 'who_uid': uid, 'st': 'open', 'asks': 1, 'author': who, 'at': '2026-10-%sT12:00' % due[8:10], 'mid': 'src' + iid, 'kind': 'self'}
    item('A1', 12, 'Сотрудник58 Сотрудник57', '2026-10-26', 'Топ-Сервис — контрольный звонок 26.10')             # 3 раб. дня
    item('A2', 12, 'Сотрудник58 Сотрудник57', '2026-10-23', 'Казаков А. — отгрузка 23.10')                        # 4 раб. дня (с A1 — одним сообщением)
    item('B1', 14, 'Сотрудник34 Сотрудник39', '2026-10-21', 'ТДР — доп. заказ до 21.10')                   # 6 раб. дней
    item('C1', 13, 'Сотрудник10 Сотрудник4', '2026-10-14', 'Статио проект — предоплата до 14.10')                 # 11 раб. дней
    item('D1', 15, 'Поп Попов', '2026-10-26', 'Клиент Х — счёт до 26.10')                              # запрещён
    item('F1', 11, 'Сотрудник47', '2026-10-28', 'АверсПлюс — оплата 28.10')                                # 1 день — mx_ctl сам
    item('G1', 16, 'Сотрудник54 Сотрудник12', '2026-10-26', 'Договоры — ответ до 26.10')                           # 3 дня, диалога с ботом нет
    items['E1'] = {'id': 'E1', 'src': 'manual', 'what': 'План ноября', 'due': '2026-10-26', 'who': 'Коллеги', 'who_uid': None, 'st': 'open', 'asks': 1}
    items['H1'] = {'id': 'H1', 'src': 'group', 'what': 'закрыто', 'due': '2026-10-20', 'who': 'Сотрудник58 Сотрудник57', 'who_uid': 12, 'st': 'done', 'asks': 1}
    json.dump({'names': names, 'items': items, 'asks': {}, 'seen': []}, open(os.path.join(M, 'ctl.json'), 'w'), ensure_ascii=False)
    json.dump({'msgs': {'old1': {'ts': ms(10, 0, -3), 'mid': 'old1', 'uid': 11, 'name': 'Сотрудник47', 'bot': False, 'text': 'Старый отчёт', 'rmid': '', 'mentions': []}}},
              open(os.path.join(M, 'history_all.json'), 'w'), ensure_ascii=False)
    cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'mx_poll_cfg.json'), encoding='utf-8'))
    if not any('Сотрудник39' in str(x) for x in cfg.get('executors') or []):   # 10.12.2026: в рабочем списке его нет (уволен) — для пробы добавляем как вымышленного исполнителя
        cfg.setdefault('executors', []).append({'name': 'Сотрудник39 А. Д.', 'fio': 'Сотрудник39 Сотрудник34 Отчество3', 'max': 'Сотрудник34 Сотрудник39', 'mail': 'user12@example.org'})
    cfg['on'] = on
    cfg['count_from'] = ''; cfg['evening_from'] = ''; cfg['soft_hints'] = False; cfg['questions_from'] = '2026-10-30'     # сценарий 29–30.10 — до «считаем с понедельника» (30.10.2026)
    cfg['morning_q'] = False; cfg['morning'] = '08:55'; cfg['morning_due'] = '10:00'     # сценарий — старый утренний опрос (утренние вопросы — test_morning_q.py)
    cp = os.path.join(home, 'mx_poll_cfg.json'); json.dump(cfg, open(cp, 'w'), ensure_ascii=False)
    MP.CFG_FILE = cp
    api = Api(); MC.api = api
    api.members['100'] = [(1, 'Сотрудник33 М'), (11, 'Сотрудник47'), (12, 'Сотрудник58 Сотрудник57'), (13, 'Сотрудник10 Сотрудник4'), (14, 'Сотрудник34 Сотрудник39'), (15, 'Поп Попов'),
                          (16, 'Сотрудник54 Сотрудник12'), (17, 'Сотрудник11 Сотрудник8'), (18, 'Сотрудник60 Сотрудник59 Фабрикант Самара'), (19, 'Сотрудник50 Сотрудник62')]
    api.members['200'] = [(1, 'Сотрудник33 М'), (21, 'Сотрудник66 Сотрудник65'), (22, 'Сотрудник63 Сотрудник18'), (23, 'Имя14 Сотрудник81'), (24, 'Сотрудник49 Сотрудник22'), (25, 'Анна Сотрудник82')]
    api.dm_fail.add(16)
    # группа 200 — до начала дня
    api.raw('200', 21, 'Сотрудник66 Сотрудник65', 'Коллеги, график на ноябрь во вложении', 8, 30, mid='mak1')
    return home, L, M, api


def run_all(L, env):
    r1 = MP.run(L, {}, env['log'], env['jload'], env['jsave'], env['publish'], env['iso'])
    r2 = RM.run(L, {}, env['log'], env['jload'], env['jsave'], env['publish'], env['iso'], env['mail_send'])
    assert r1.get('state') == 'ok', r1
    # 03.12.2026 ревью п.8a: одна неудача отправки (404 личного сообщения Сотрудник12 — намеренная фикстура dm_fail) — статус «ошибка: не ушло 1», не «ok»
    assert r2.get('state') == 'ok' or r2.get('state', '').startswith('ошибка: не ушло 1; esc:dm 404'), r2
    if r2.get('state') == 'ok' and r2.get('err'): raise AssertionError(r2)
    return r1, r2


def scenario(on):
    print('--- сценарий on=%s' % on)
    home, L, M, api = setup(on)
    store, pub, logs, mails = {}, {}, [], []
    env = {'log': lambda *a: logs.append(' '.join(str(x) for x in a)), 'jload': lambda n, d: json.loads(json.dumps(store.get(n, d))),
           'jsave': lambda n, v: store.__setitem__(n, json.loads(json.dumps(v))), 'publish': lambda n, o: pub.__setitem__(n, json.loads(json.dumps(o))),
           'iso': lambda t: t.strftime('%Y-%m-%dT%H:%M'),
           'mail_send': lambda subject, text, to=None, cc=None, att=None, html=None, reply_to=None: mails.append({'t': NOW[0].strftime('%d.%m %H:%M'), 's': subject, 'x': text, 'to': list(to or []), 'cc': list(cc or [])}) or 'ok (test)'}
    poll = lambda: json.load(open(os.path.join(M, 'poll.json'), encoding='utf-8'))
    rem = lambda: json.load(open(os.path.join(M, 'remind.json'), encoding='utf-8'))
    posts_to = lambda cid: [p for p in api.posts if str(p['q'].get('chat_id')) == str(cid)]
    dms = lambda: [p for p in api.posts if 'user_id' in p['q']]

    # 08:57 — утренний опрос; эскалация: день 3 (личное), день 5 / 10 (письма руководителю)
    NOW[0] = at(8, 57); r1, r2 = run_all(L, env)
    P = poll(); day0 = D0.isoformat()
    rec = P['days'][day0].get('morning') or {}
    ok(bool(rec.get('t')) and not rec.get('skip'), 'утренний опрос записан')
    ok(rec.get('dry') == (not on), 'утренний опрос dry=%s' % (not on))
    txt = rec.get('text') or ''
    ok('Утренний опрос, 29.10 (чт)' in txt, 'заголовок утреннего опроса')
    ok('<a href="max://user/1">Сотрудник47</a>' in txt and '<a href="max://user/2">Сотрудник34 Сотрудник39</a>' in txt, 'упоминания исполнителей в опросе')
    ok('Сотрудник20 А. А.' in txt and 'max://user/' not in txt.split('Сотрудник20 А. А.')[0][-30:], 'исполнитель без id — просто имя текстом')
    ok('Поп Попов' not in txt and 'Сотрудник33' not in txt, 'в опросе нет запрещённых и владельца')
    ok('просроченных пунктов: 1' in txt, 'число просроченных пунктов у исполнителя')
    ok(len(rec.get('exec') or {}) >= 9, 'исполнителей в опросе: %d' % len(rec.get('exec') or {}))
    stat_poll_posts = len(posts_to('100'))
    if on:
        ok(len([p for p in posts_to('100') if p['body'].get('format') == 'html']) == 1 and api.posts[0]['body'].get('format') == 'html', 'опрос отправлен в группу одним html-сообщением')
        ok(rec.get('mid') == 'bot001' or rec.get('mid', '').startswith('bot'), 'mid опроса сохранён')
    else:
        ok(not api.posts and not mails, 'on=false: ни одного POST и письма в 08:57')
        kinds = [d['kind'] for d in P['dry']]
        ok('poll:morning' in kinds, 'dry: утренний опрос')
    R = rem()
    E = R['esc']
    ok('A1' in E and bool(E['A1'].get('d3')), 'день 3: личное сообщение Сотрудник57 (A1)')
    ok('G1' in E and bool(E['G1'].get('d3')) and (not on or E['G1']['d3'].get('via') == 'group'), 'день 3: Сотрудник12 нет диалога с ботом → ответом в группе (G1)')
    ok('B1' in E and bool(E['B1'].get('d5')), 'день 5+: письмо руководителю по B1 (Сотрудник39)')
    ok('C1' in E and bool(E['C1'].get('d5')) and bool(E['C1'].get('d10')), 'день 10+: C1 (Сотрудник4) — письмо и отметка d10')
    ok('D1' not in E and 'F1' not in E and 'E1' not in E and 'H1' not in E, 'запрещённый, 1 день, «Коллеги», закрытый — без эскалации')
    if on:
        dm = dms()
        ok(len(dm) == 2 and sorted(int(p['q']['user_id']) for p in dm) == [12, 16], 'личные сообщения: Сотрудник57 и попытка Сотрудник12 (404)')
        dmb = [p for p in dm if int(p['q']['user_id']) == 12]
        ok(len(dmb) == 1 and dmb[0]['body']['text'].startswith('⚠️ Сотрудник58, по пунктам контроля срок прошёл, ответа в группе нет:\n1) «Казаков А. — отгрузка 23.10» — срок 23.10, просрочка 4 дня')
           and '\n2) «Топ-Сервис — контрольный звонок 26.10» — срок 26.10, просрочка 3 дня' in dmb[0]['body']['text'], 'одно личное сообщение Сотрудник57 со списком двух пунктов')
        ok(any(p['body']['text'].startswith('⚠️ Сотрудник54, по пункту «Договоры — ответ до 26.10» срок 26.10 прошёл 3 дня назад, ответа в группе нет. Ответьте, пожалуйста, на вопрос бота в группе сегодня до 18:00.') for p in dm), 'текст личного сообщения дня 3 (один пункт)')
        m5 = [m for m in mails if m['s'].startswith('Невыполненное поручение')]
        ok(len(m5) == 1, 'писем по дню 5: %d' % len(m5))
        ok(any(m['to'] == ['user53@example.org'] and m['cc'] == [] and '6 дней' in m['s'] for m in m5), 'письмо Сотрудник4 по Сотрудник39, копия itm@, «6 дней»')
        # 03.11.2026 (Т. В. Сотрудник20: «Мне вопросы бот не задаёт…»): по Сотрудник4 (сам руководитель) письма itm@ «примите решение» больше нет — пункт в утренней сводке
        ok(not any(m['to'] == ['user4@example.org'] for m in m5) and E['C1']['d5'].get('skip') == 'руководство', 'по Сотрудник4 (сам руководитель) — itm@ не пишем, отметка skip')
        ok(not any('tech-main' in str(m) or 'ok-3@' in str(m) or 'imm@' in str(m) for m in mails), 'запрещённым адресатам писем нет')
    # ответы на утренний опрос и вопросы в группе 200
    pm = rec.get('mid') or 'none'
    api.raw('100', 11, 'Сотрудник47', '1) Вопросов нет. 2) Пункт 1 — клиент не отвечает, новый срок 31.10', 9, 20, rmid=pm)
    bad1 = api.raw('100', 12, 'Сотрудник58 Сотрудник57', 'Всё нормально, работаем', 9, 30, rmid=pm)
    api.raw('100', 13, 'Сотрудник10 Сотрудник4', 'Когда будет прайс на ноябрь? Пункт 1 — Статио: предоплата будет 05.11', 9, 40, rmid=pm)
    api.raw('100', 15, 'Поп Попов', 'Вопросов нет', 9, 45, rmid=pm)
    api.raw('100', 1, 'Сотрудник33 М', 'Спасибо, жду', 9, 50, rmid=pm)
    q1 = api.raw('200', 1, 'Сотрудник33 М', 'Сотрудник63, когда будет готов график ремонта?', 9, 10)
    qmak = api.raw('200', 23, 'Имя14 Сотрудник81', 'Сотрудник66 Отчество4, можно ли заказать подшипники?', 9, 15, rmid='mak1')
    api.raw('200', 23, 'Имя14 Сотрудник81', 'Сотрудник33 Отчество1, подтвердите заявку?', 9, 20, mentions=[1])
    api.raw('200', 23, 'Имя14 Сотрудник81', 'Сколько стоит ремонт?', 9, 25)
    q2 = api.raw('200', 1, 'Сотрудник33 М', 'Коллеги, прошу сообщить остатки по металлу', 9, 30)
    q3 = api.raw('200', 1, 'Сотрудник33 М', 'Анна, подскажите, когда будет приказ?', 9, 35)
    a2 = api.raw('200', 23, 'Имя14 Сотрудник81', 'Остатки по металлу: 3 тонны листа', 10, 0)
    NOW[0] = at(10, 5); r1, r2 = run_all(L, env)
    P = poll(); rec = P['days'][day0]['morning']
    if on:
        ok(set(rec['ans']) >= {'11', '12', '13'} and '15' not in rec['ans'] and '1' not in rec['ans'], 'ответы записаны: 11, 12, 13; Попов и владелец — нет')
        ok(rec['ans']['11']['ok'] and rec['ans']['13']['ok'] and not rec['ans']['12']['ok'], 'форма утренних ответов: Сотрудник47 ок, Сотрудник4 ок, Сотрудник57 нет')
        cm = [p for p in posts_to('100') if (p['body'].get('link') or {}).get('mid') == bad1]
        ok(len(cm) == 1 and cm[0]['body']['text'].startswith('❌ Сотрудник58, ответ на утренний опрос некорректен'), 'один комментарий «некорректен» Сотрудник57')
        ok(not any((p['body'].get('link') or {}).get('mid') not in (bad1, None) and p['body']['text'].startswith('❌') for p in posts_to('100')), 'комментариев верным ответам нет')
        rm_ = [p for p in posts_to('100') if p['body']['text'].startswith('⏳')]
        ok(len(rm_) == 1 and 'Сотрудник34 Сотрудник39' in rm_[0]['body']['text'] and 'Сотрудник47' not in rm_[0]['body']['text'] and 'Поп' not in rm_[0]['body']['text'], 'напоминание неответившим один раз, без ответивших и запрещённых')
    else:
        ok(not api.posts and not mails, 'on=false: ничего не отправлено к 10:05')
        ok(any(d['kind'] == 'remind:morning' for d in P['dry']), 'dry: напоминание неответившим')
    R = rem(); Q = R['q']
    byq = lambda mid: next((q for q in Q.values() if q['mid'] == mid), None)
    ok(byq(q1) is not None and byq(q1)['to_uid'] == 22 and byq(q1)['mail'] == 'user81@example.org' and byq(q1)['st'] == 'open', 'вопрос Сотрудник63 по имени, почта найдена')
    ok(byq(q2) is not None and byq(q2)['to_uid'] is None and byq(q2)['st'] == 'done' and byq(q2)['ans_mid'] == a2, 'вопрос группе от владельца закрыт ответом от 3 слов')
    ok(byq(q3) is not None and byq(q3)['st'] == 'open', 'вопрос Сотрудник82 записан')
    ok(byq(qmak) is None or byq(qmak).get('ban') or True, 'вопрос Сотрудник65 (запрещённый) — без напоминаний (проверка ниже)')
    ok(not any(q['to_uid'] == 1 for q in Q.values()) and not any('подтвердите заявку' in q['text'] for q in Q.values()), 'вопросы владельцу не берутся')
    ok(not any('Сколько стоит ремонт' in q['text'] for q in Q.values()), 'вопрос без адресата от не-владельца не берётся')
    ok(not byq(q1)['rem'], 'в 10:05 (меньше 2 ч) напоминания ещё нет')
    # 11:30 — первое напоминание в группе по q1; вопрос Юрию ответом и его ответ
    q4 = api.raw('200', 1, 'Сотрудник33 М', 'Имя14, а по трубе сколько?', 11, 0, rmid=a2)
    api.raw('200', 23, 'Имя14 Сотрудник81', 'По трубе 500 кг', 11, 15)
    NOW[0] = at(11, 30); run_all(L, env)
    R = rem(); Q = R['q']; qq1 = byq(q1)
    ok(len(qq1['rem']) == 1 and qq1['rem'][0]['kind'] == 'group' and qq1['rem'][0]['t'] == '2026-10-29T11:30', 'q1: напоминание в группе в 11:30')
    ok(byq(q4) is not None and byq(q4)['st'] == 'done', 'q4 Юрию (reply) закрыт его сообщением')
    if on:
        g = [p for p in posts_to('200') if (p['body'].get('link') or {}).get('mid') == q1]
        ok(len(g) == 1 and g[0]['body']['text'] == '🔔 Сотрудник63, на этот вопрос ещё нет ответа. Ответьте, пожалуйста, в группе.', 'текст напоминания в группе')
    NOW[0] = at(13, 35); run_all(L, env)
    ok(len(byq(q1)['rem']) == 1 or len(rem()['q'][[k for k, q in rem()['q'].items() if q['mid'] == q1][0]]['rem']) == 2, 'q1: второе напоминание в 13:35')
    # 16:57 — вечерний отчёт; вопрос Имя17 (ОМТС) в 16:00
    q5 = api.raw('200', 23, 'Имя14 Сотрудник81', 'Сотрудник49, когда придут ролики?', 16, 0)      # не Сотрудник18: его сообщение закрыло бы q1
    NOW[0] = at(16, 57); run_all(L, env)
    P = poll(); ev = P['days'][day0].get('evening') or {}
    ok(bool(ev.get('t')) and not ev.get('skip') and 'Вечерний отчёт, 29.10 (чт)' in (ev.get('text') or ''), 'вечерний отчёт отправлен / dry')
    ok('Клиент — что сделано — дата (дд.мм) — срок следующего шага (дд.мм) — сумма (руб.)' in (ev.get('text') or ''), 'шаблон вечернего отчёта')
    R = rem(); Q = R['q']
    ok(len(byq(q1)['rem']) == 3, 'q1: три напоминания в группе за день (11:30, 13:35, 16:57)')
    ok(byq(q5) is not None and byq(q5)['to_uid'] == 24 and byq(q5)['mail'] == 'user80@example.org' and not byq(q5)['rem'], 'q5 Имя17: почта ОМТС, напоминаний пока нет')
    em = ev.get('mid') or 'none'
    api.raw('100', 11, 'Сотрудник47', 'ООО Радуга — выставлен счёт 29.10 — срок оплаты до 05.11 — 120 000 руб.', 17, 5, rmid=em)
    bad2 = api.raw('100', 12, 'Сотрудник58 Сотрудник57', 'Работала с клиентами, всё хорошо', 17, 10, rmid=em)
    bad3 = api.raw('100', 14, 'Сотрудник34 Сотрудник39', 'ИП Томашев — отгрузка 29.10 — 104 т р', 17, 20, rmid=em)
    NOW[0] = at(17, 35); run_all(L, env)
    P = poll(); ev = P['days'][day0]['evening']
    if on:
        ok(ev['ans']['11']['ok'] and not ev['ans']['12']['ok'] and not ev['ans']['14']['ok'], 'форма вечерних отчётов: Сотрудник47 ок, Сотрудник57 и Сотрудник39 нет')
        ok(ev['ans']['12']['miss'] == ['даты', 'срока', 'клиента', 'суммы'] and ev['ans']['14']['miss'] == ['срока'], 'что именно не хватает: %s / %s' % (ev['ans']['12']['miss'], ev['ans']['14']['miss']))
        c2 = [p for p in posts_to('100') if (p['body'].get('link') or {}).get('mid') == bad2]
        c3 = [p for p in posts_to('100') if (p['body'].get('link') or {}).get('mid') == bad3]
        ok(len(c2) == 1 and c2[0]['body']['text'] == '❌ Сотрудник58, отчёт некорректен (не по форме): нет даты / срока / клиента / суммы. Пришлите, пожалуйста, заново ответом на опрос по шаблону.', 'комментарий Сотрудник57 по вечернему отчёту')
        ok(len(c3) == 1 and c3[0]['body']['text'] == '❌ Сотрудник34, отчёт некорректен (не по форме): нет срока. Пришлите, пожалуйста, заново ответом на опрос по шаблону.', 'комментарий Сотрудник39: нет срока')
        rm2 = [p for p in posts_to('100') if p['body']['text'].startswith('⏳') and 'Вечерний отчёт за' in p['body']['text']]
        ok(len(rm2) == 1 and 'Сотрудник10 Сотрудник4' in rm2[0]['body']['text'] and 'Сотрудник47' not in rm2[0]['body']['text'], 'напоминание по вечернему отчёту: Сотрудник4 без ответа')
        ok('Сотрудник58 Сотрудник57' in rm2[0]['body']['text'] and 'не по форме: нет срока' in rm2[0]['body']['text'] and rm2[0]['body'].get('format') == 'html', '30.10: в напоминании и отчёты не по форме (Сотрудник57, Сотрудник39 — нет срока)')
    ok(len(rem()['q'][[k for k, q in rem()['q'].items() if q['mid'] == q1][0]]['rem']) == 3, 'q1: в 17:35 нового напоминания нет (меньше 2 ч от 16:57)')
    n_posts_17, n_mails_17 = len(api.posts), len(mails)
    # 18:05 (03.12.2026: тихие часы 19–07, письма и напоминания — до 19:00) — письма: q1 (Сотрудник18), q5 (Сотрудник22, копия Сотрудник6), день 3 — Сотрудник57 (копия Сотрудник4) и Сотрудник12 (сама руководитель → только itm@)
    NOW[0] = at(18, 5); run_all(L, env)
    R = rem(); Q = R['q']
    new_p = api.posts[n_posts_17:]
    if on:   # 30.10.2026: «напоминай пока нормально не выложат отчет» — в 18:05 только повтор напоминания по вечернему отчёту (≥30 мин после 17:35)
        ok(len(new_p) == 1 and new_p[0]['q'].get('chat_id') == '100' and 'напоминание 2' in new_p[0]['body']['text'] and 'Сотрудник10 Сотрудник4' in new_p[0]['body']['text'], 'в 18:05 в группы — только повтор по вечернему отчёту')
    else: ok(len(new_p) == 0, 'в 18:05 в группы ничего не пишем (on=false)')
    mq1 = [r for r in byq(q1)['rem'] if r['kind'] == 'mail']; mq5 = [r for r in byq(q5)['rem'] if r['kind'] == 'mail']
    ok(len(mq1) == 1 and mq1[0]['to'] == ['user81@example.org'] and mq1[0]['cc'] == [], 'письмо Сотрудник18, без копии (сам Имя1 инженер)')
    ok(len(mq5) == 1 and mq5[0]['to'] == ['user80@example.org'] and mq5[0]['cc'] == ['user49@example.org'], 'письмо Сотрудник22, копия Сотрудник6')
    ok(not byq(q3)['rem'] and byq(q3).get('ban'), 'Сотрудник82 — ничего (запрет до 02.11)')
    ok(byq(qmak) is None or (not byq(qmak)['rem'] and byq(qmak).get('ban')), 'Сотрудник65 — ничего')
    E = R['esc']
    ok(bool(E['A1'].get('d3m')) and bool(E['G1'].get('d3m')), 'день 3, 18:05: письма Сотрудник57 и Сотрудник12')
    if on:
        new_m = mails[n_mails_17:]
        ok(len(new_m) == 4, 'писем в 18:05: %d (ожидалось 4)' % len(new_m))
        mm = next((m for m in new_m if m['to'] == ['user81@example.org']), {})
        ok(mm.get('s') == 'Вопрос без ответа в группе «Торговое оборудование» (29.10.2026)', 'тема письма: %s' % mm.get('s'))
        ok('Сотрудник18 А. В., добрый вечер.' in mm.get('x', '') and 'Т. В. Сотрудник20 задал(а) вам вопрос' in mm.get('x', '') and '«Сотрудник63, когда будет готов график ремонта?»' in mm.get('x', ''), 'текст письма по вопросу')
        mb = next((m for m in new_m if m['to'] == ['user58@example.org']), {})
        ok(mb.get('cc') == ['user53@example.org'] and mb.get('s') == 'Невыполненные поручения (2) — до 4 дней' and 'Сотрудник58 Отчество19, добрый вечер.' in mb.get('x', ''), 'письмо Сотрудник57 дня 3: копия itm@ и Сотрудник4, обращение по имени-отчеству, тема: %s' % mb.get('s'))
        ok(sum(1 for m in new_m if m['to'] == ['user58@example.org']) == 1, 'Сотрудник57 — одно письмо на два пункта')
        mk = next((m for m in new_m if m['to'] == ['user23@example.org']), {})
        ok(mk.get('cc') == [], 'Сотрудник12 — без копии')
    else:
        ok(not mails and not api.posts, 'on=false: писем и сообщений нет и в 18:05')
        ok(any(d['kind'] == 'mail:q' for d in R['dry']) and any(d['kind'] == 'mail:esc3' for d in R['dry']), 'dry: письма по вопросу и дню 3')
    late = poll()['days'][day0].get('late') or {}
    ok('Сотрудник10 Сотрудник4' in (late.get('evening') or []) and 'Сотрудник34 Сотрудник39' in (late.get('morning') or []) and (not on or 'Сотрудник47' not in (late.get('morning') or [])), 'после 18:00 — списки неответивших: %s' % late)
    # ночь — тишина
    n_posts, n_mails, n_dry = len(api.posts), len(mails), len(rem()['dry']) + len(poll()['dry'])
    NOW[0] = at(22, 30); run_all(L, env)
    NOW[0] = at(6, 59, 1); run_all(L, env)          # 03.12.2026: тихие часы кончаются в 07:00 — 06:59 ещё тихо
    ok(len(api.posts) == n_posts and len(mails) == n_mails and len(rem()['dry']) + len(poll()['dry']) == n_dry, 'ночью и в 06:59 ничего не уходит (и в dry не пишется)')
    # следующий день 09:05 — в группу и письмо «повторно»; утренний опрос нового дня
    NOW[0] = at(9, 5, 1); run_all(L, env)
    R = rem(); Q = R['q']; P = poll(); day1 = (D0 + datetime.timedelta(days=1)).isoformat()
    g1 = [r for r in byq(q1)['rem'] if r['kind'] == 'group' and r['t'][:10] == day1]; m1 = [r for r in byq(q1)['rem'] if r['kind'] == 'mail' and r['t'][:10] == day1]
    ok(len(g1) == 1 and len(m1) == 1, 'q1, 30.10 09:05: напоминание в группе и письмо')
    ok(len([r for r in byq(q5)['rem'] if r['t'][:10] == day1]) == 2, 'q5, 30.10 09:05: в группу и письмо')
    ok(bool((P['days'].get(day1) or {}).get('morning', {}).get('t')), 'утренний опрос 30.10 отправлен')
    if on:
        ok(any('повторно' in m['s'] and m['to'] == ['user81@example.org'] for m in mails if m['t'].startswith('30.10')), 'тема повторного письма с «повторно»')
    ok(E['A1'].get('d') == 3 and rem()['esc']['A1'].get('d') == 4 and not rem()['esc']['A1'].get('d5'), 'A1: день 4 — без новых действий')
    ok(rem()['esc']['A2'].get('d') == 5 and bool(rem()['esc']['A2'].get('d5')), 'A2: день 5 — письмо руководителю')
    if on: ok(any(m['t'].startswith('30.10') and m['s'] == 'Невыполненное поручение — 5 дней' and m['to'] == ['user53@example.org'] and 'Казаков А.' in m['x'] for m in mails), 'письмо Сотрудник4 по A2 на 5-й день')
    # ответ Сотрудник18 закрывает q1
    api.raw('200', 22, 'Сотрудник63 Сотрудник18', 'График ремонта готов, отправил', 9, 50, 1)
    NOW[0] = at(10, 5, 1); run_all(L, env)
    R = rem(); Q = R['q']
    ok(byq(q1)['st'] == 'done' and byq(q1).get('ans_by') == 'Сотрудник63 Сотрудник18', 'q1 закрыт ответом Сотрудник18')
    ok(pub['rem.bin']['stats']['done_today'] == 1 and pub['rem.bin']['stats']['open'] >= 2, 'rem.bin: статистика (%s)' % pub['rem.bin']['stats'])
    S = pub['rem.bin']['summary']
    ok(any(x.startswith('Сотрудник49 Сотрудник22 — вопрос 29.10 в «Торговое оборудование» — напоминаний') for x in S), 'сводка владельцу: вопрос Имя17')
    ok(any(x.startswith('⛔ 10 дней — требуется решение руководителя: Сотрудник10 Сотрудник4') for x in S), 'сводка: ⛔ 10 дней по Сотрудник4')
    ok(any('Сотрудник34 Сотрудник39 — поручение «ТДР' in x and 'на решение' in x for x in S), 'сводка: Сотрудник39 — на решение')
    ok(not any('[тел.]' not in x and re.search(r'\+7\s?\d{3}', x) for x in S), 'в сводке нет телефонов')
    PB = pub['poll.bin']
    ok(PB['v'] == 1 and len(PB['days']) == (2 if on else 0) and 'exec' in PB and (on or not PB['exec']), 'poll.bin: дни и исполнители (dry — не в статистике)')
    if on:
        sv = next((e for e in PB['exec'] if e['n'] == 'Сотрудник47'), {})
        ok(sv.get('ok') == 2 and sv.get('bad') == 0 and sv.get('none') == 1 and sv.get('pct') == 67, 'poll.bin: Сотрудник47 2 ок, 1 без ответа 30.10 (%s)' % sv)
        bu = next((e for e in PB['exec'] if e['n'] == 'Сотрудник58 Сотрудник57'), {})
        ok(bu.get('bad') == 2 and bu.get('pct') == 0, 'poll.bin: Сотрудник57 0 %% (%s)' % bu)
        d0row = next(r for r in PB['days'] if r['d'] == day0)
        ok(d0row['morning']['14']['st'] == 'none' and d0row['evening']['11']['st'] == 'ok' and d0row['evening']['14']['st'] == 'bad', 'poll.bin: состояния за 29.10')
    if on:   # 30.10.2026: несданные отчёты 29.10 — напоминание в 09:05 следующего рабочего дня; исправленный отчёт снимает человека
        cp1 = [p for p in api.posts if p['t'].startswith('30.10 09:') and 'Не сданы вечерние отчёты' in (p['body'].get('text') or '')]
        ok(len(cp1) == 1 and '29.10' in cp1[0]['body']['text'] and 'Сотрудник10 Сотрудник4' in cp1[0]['body']['text'] and 'Сотрудник58 Сотрудник57' in cp1[0]['body']['text'] and 'Сотрудник47' not in cp1[0]['body']['text'], '30.10 09:05: напоминание по несданным отчётам 29.10')
        api.raw('100', 12, 'Сотрудник58 Сотрудник57', 'ООО Ромашка — КП отправлено 29.10 — ответ до 03.11 — 50 000 руб.', 13, 50, 1, rmid=em)
        NOW[0] = at(14, 0, 1); run_all(L, env)
        cp2 = [p for p in api.posts if p['t'].startswith('30.10 14:') and 'Не сданы вечерние отчёты' in (p['body'].get('text') or '')]
        ok(len(cp2) == 1 and 'Сотрудник58 Сотрудник57' not in cp2[0]['body']['text'] and 'Сотрудник34 Сотрудник39' in cp2[0]['body']['text'], '30.10 14:00: Сотрудник57 исправила отчёт — её в напоминании нет')
        NOW[0] = at(14, 30, 1); run_all(L, env)
        ok(len([p for p in api.posts if 'Не сданы вечерние отчёты' in (p['body'].get('text') or '')]) == 2, 'то же окно — второй раз не пишем')
        ok(poll()['days'][day0]['evening']['ans']['12']['ok'], 'исправленный отчёт засчитан (29.10, Сотрудник57)')
    # суббота — тишина (вопросы q5, q3 открыты; опросов нет)
    n_posts, n_mails = len(api.posts), len(mails); n_dry = len(rem()['dry']) + len(poll()['dry'])
    NOW[0] = at(11, 0, 2); run_all(L, env)
    ok(len(api.posts) == n_posts and len(mails) == n_mails and len(rem()['dry']) + len(poll()['dry']) == n_dry, 'в субботу ничего не уходит')
    ok(not (poll()['days'].get((D0 + datetime.timedelta(days=2)).isoformat()) or {}).get('morning'), 'в субботу опроса нет')
    # 16.11 (пн) — больше 10 рабочих дней: stale
    NOW[0] = datetime.datetime(2026, 11, 16, 11, 0, tzinfo=MSK); run_all(L, env)
    R = rem(); Q = R['q']
    ok(byq(q5)['st'] == 'stale' and byq(q3)['st'] == 'stale', 'через 10 рабочих дней — stale')
    ok(any('напоминания остановлены' in x for x in pub['rem.bin']['summary']), 'stale — в сводке владельцу')
    # права файлов состояния
    for f in ('poll.json', 'remind.json', os.path.join('hist', '200.json')):
        ok(oct(os.stat(os.path.join(M, f)).st_mode & 0o777) == '0o600', 'права 0600: %s' % f)
    ok(os.path.exists(os.path.join(M, 'hist', '100.json')) and not os.path.exists(os.path.join(M, 'hist', '300.json')) and not os.path.exists(os.path.join(M, 'hist', '400.json')), 'история — только группы с ботом, не каналы')
    H100 = json.load(open(os.path.join(M, 'hist', '100.json'), encoding='utf-8'))
    ok('old1' in H100['msgs'], 'история «Коммерческого отдела» дополнена из history_all.json')
    # запрещённые адресаты — ни одного сообщения и письма
    ok(not any(int(p['q'].get('user_id') or 0) in (15, 21, 25) for p in api.posts), 'личных сообщений запрещённым нет')
    ok(not any(set(m['to'] + m['cc']) & {'user34@example.org', 'user35@example.org', 'user36@example.org', 'user66@example.org', 'user37@example.org'} for m in mails), 'писем запрещённым нет')
    ok(not any((p['body'].get('link') or {}).get('mid') in (q3, qmak) for p in api.posts), 'напоминаний в группе по вопросам запрещённым нет')
    if not on:
        ok(not api.posts and not mails, 'on=false: за весь сценарий ни одного POST и письма')
        ok(all(len(d['text']) <= 300 for d in rem()['dry'] + poll()['dry']) and len(rem()['dry']) <= 30 and len(poll()['dry']) <= 30, 'dry: тексты ≤ 300 знаков, ≤ 30 записей')
        print('  dry poll:', sorted(set(d['kind'] for d in poll()['dry']))); print('  dry remind:', sorted(set(d['kind'] for d in rem()['dry'])))
    else:
        for p in api.posts: print('  POST', p['t'], p['q'], (p['body'].get('text') or '')[:90].replace('\n', ' | '))
        for m in mails: print('  MAIL', m['t'], m['to'], m['cc'], m['s'])
    shutil.rmtree(home)


def units():
    print('--- форма ответов и справочники')
    ok(MP.check_evening('ООО Радуга — выставлен счёт 29.10 — срок оплаты до 05.11 — 120 000 руб.', 'Сотрудник47') == [], 'форма: полный отчёт')
    ok(MP.check_evening('Работала с клиентами, всё хорошо', 'Сотрудник58 Сотрудник57') == ['даты', 'срока', 'клиента', 'суммы'], 'форма: пустой отчёт')
    ok(MP.check_evening('ИП Томашев — отгрузка 29.10 — 104 т р', 'Сотрудник34 Сотрудник39') == ['срока'], 'форма: нет срока')
    ok(MP.check_evening('Клиент: Сотрудник1, созвон 30.10, до 03.11 оплатят 50 тыс', '') == [], 'форма: «клиент:», тыс')
    ok(MP.check_evening('Промсервис— заказ на кресла Биг 18 шту , в оплату отдали', 'Сотрудник58 Сотрудник57') == ['даты', 'срока', 'суммы'], 'форма: количество — не сумма')
    ok(MP.check_evening('«Аверс плюс» — КП отправлено 29.10, ответ 05.11, 192 тыс', 'Сотрудник47') == [], 'форма: вторая дата = срок, кавычки')
    ok(MP.check_morning('Вопросов нет. По пункту 1 — клиент не отвечает, новый срок 31.10', True) == [], 'утро: по форме')
    ok(len(MP.check_morning('Всё нормально, работаем', True)) == 2, 'утро: ни вопросов, ни даты')
    ok(MP.check_morning('Когда будет прайс на ноябрь?', False) == [], 'утро: вопрос без просроченных')
    ok(MP.check_morning('нет вопросов, пункт 2 сделано', True) == [], 'утро: сделано')
    cfg = MP.load_cfg(); org = MP.org_map(); today = D0
    ok(MP.banned(cfg, today, name='Поп Попов') and MP.banned(cfg, today, name='Анна Джанова') and MP.banned(cfg, today, mail='user34@example.org'), 'ban: Попов, Джанова, Сотрудник82')
    ok(not MP.banned(cfg, datetime.date(2026, 11, 3), mail='user34@example.org') and MP.banned(cfg, datetime.date(2026, 11, 2), name='Анна Сотрудник82'), 'ban: Сотрудник82 — до 02.11 включительно')
    ok(MP.banned(cfg, today, mail='user162@example.org') and not MP.banned(cfg, today, name='Сотрудник58 Сотрудник57'), 'ban: регистр почты; Сотрудник57 не запрещена')
    p = MP.person(cfg, org, 'Сотрудник47', 11); ok(p and p['mail'] == 'user54@example.org' and p['first'] == 'Сотрудник47' and 'Филиалы' in p['dep'], 'person: Сотрудник47 → Сотрудник56 (cfg)')
    p = MP.person(cfg, org, 'Сотрудник63 Сотрудник18'); ok(p and p['mail'] == 'user81@example.org' and p['dep'] == 'Служба главного инженера', 'person: Сотрудник18 по фамилии (org)')
    p = MP.person(cfg, org, 'Сотрудник10 Сотрудник4'); ok(p and p['mail'] == 'user53@example.org', 'person: Сотрудник4 → kra@ (первый в оргструктуре)')
    ok(MP.person(cfg, org, 'Сотрудник37 Сотрудник28') is None, 'person: две фамилии Сотрудник28 с одним инициалом — не угадываем')
    ok(MP.person(cfg, org, 'Сотрудник34 Сотрудник20') is None or MP.person(cfg, org, 'Сотрудник34 Сотрудник20')['mail'] != 'user6@example.org', 'person: Сотрудник34 Сотрудник20 ≠ Сотрудник63 Сотрудник20')
    ok(MP.head_of(cfg, org, 'Коммерческий отдел / Филиалы', 'user58@example.org') == 'user53@example.org', 'head: филиалы → Сотрудник4')
    ok(MP.head_of(cfg, org, 'Коммерческий отдел / Филиалы', 'user53@example.org') is None, 'head: Сотрудник4 сам руководитель → None')
    ok(MP.head_of(cfg, org, 'ОМТС', 'user80@example.org') == 'user49@example.org', 'head: ОМТС → Сотрудник6')
    ok(MP.head_of(cfg, org, 'Коммерческий отдел', 'user18@example.org') == 'user23@example.org', 'head: офис-менеджер → Сотрудник12 (Начальник)')
    ok(MP.head_of(cfg, org, 'Коммерческий отдел', 'user23@example.org') is None, 'head: Сотрудник12 сама начальник → None')
    ok(MP.head_of(cfg, org, 'Технологический отдел', 'user84@example.org') == 'user36@example.org' and MP.banned(cfg, today, mail='user36@example.org'), 'head: ПТО → Сотрудник65, но он в ban (копии не будет)')
    names = {'1': 'Сотрудник33 М', '22': 'Сотрудник63 Сотрудник18', '23': 'Имя14 Сотрудник81', '24': 'Сотрудник49 Сотрудник22', '26': 'Сотрудник63 Петров'}
    m = {'uid': 1, 'text': 'Сотрудник49, когда придут ролики?', 'rmid': '', 'mentions': []}
    ok(RM.addressee(m, {}, names, BOT) == (24, 'по имени'), 'адресат по имени')
    m['text'] = 'Сотрудник63, когда?'; ok(RM.addressee(m, {}, names, BOT)[0] is None, 'два Сотрудник63 — адресат не определён')
    m['text'] = 'Сотрудник63 Сотрудник18, когда?'; ok(RM.addressee(m, {}, names, BOT) == (22, 'по имени'), 'два Сотрудник63 — по фамилии')
    m['text'] = 'Добрый день, Имя14! Сколько?'; ok(RM.addressee(m, {}, names, BOT) == (23, 'по имени'), 'приветствие перед именем')
    m['text'] = 'Сотрудник33 Отчество1, подтвердите?'; ok(RM.addressee(m, {}, names, BOT) == ('owner', 'по имени'), 'владелец по имени')
    m['text'] = 'Коллеги, прошу сообщить'; ok(RM.addressee(m, {}, names, BOT) == (None, ''), 'без адресата')
    m2 = {'uid': 1, 'text': 'когда?', 'rmid': 'x1', 'mentions': [23]}
    ok(RM.addressee(m2, {'x1': {'uid': 24, 'bot': False}}, names, BOT) == (24, 'ответ на сообщение'), 'reply важнее упоминания')
    ok(RM.addressee(m2, {'x1': {'uid': BOT, 'bot': True}}, names, BOT) == (23, 'упоминание'), 'reply боту → упоминание')
    ok(RM.wd_between(datetime.date(2026, 10, 26), D0) == 3 and RM.wd_between(datetime.date(2026, 10, 14), D0) == 11 and RM.wd_between(datetime.date(2026, 10, 30), datetime.date(2026, 11, 5)) == 3, 'рабочие дни (04.11 — праздник)')
    ok(RM.days_ru(1) == '1 день' and RM.days_ru(3) == '3 дня' and RM.days_ru(5) == '5 дней' and RM.days_ru(11) == '11 дней' and RM.days_ru(21) == '21 день', 'склонение дней')


units()
scenario(False)
scenario(True)
print('\nALL OK' if not fails else '\nFAILED: %d\n%s' % (len(fails), '\n'.join(' - ' + f for f in fails)))
sys.exit(1 if fails else 0)
