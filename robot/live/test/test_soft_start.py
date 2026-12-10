"""30.10.2026, пользователь (опрос): «Мягкий старт 2 недели» — mx_poll: неделя 1 (02–06.11) только утренние вопросы, вечернего опроса нет;
неделя 2 (09–13.11) — вечерний отчёт, вместо «❌» одна подсказка 💡, без повторных напоминаний; с 16.11 — «❌» и повторы, как настроено.
Заглушка API MAX и временный HOME — из test_poll_remind.py (без его сценария)."""
import datetime, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'test_poll_remind.py'), encoding='utf-8').read()
G = {'__file__': os.path.join(HERE, 'test_poll_remind.py'), '__name__': 'harness'}
exec(compile(src[:src.index('\ndef scenario(')], 'harness', 'exec'), G)
MP, MC, NOW, MSK = G['MP'], G['MC'], G['NOW'], G['MSK']
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
home, L, M, api = G['setup'](True)
cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'mx_poll_cfg.json'), encoding='utf-8')); cfg['on'] = True
cp = os.path.join(home, 'mx_poll_cfg.json'); json.dump(cfg, open(cp, 'w'), ensure_ascii=False); MP.CFG_FILE = cp
store = {}
env = dict(log=lambda *a: None, jload=lambda n, d: json.loads(json.dumps(store.get(n, d))), jsave=lambda n, v: store.__setitem__(n, v),
           publish=lambda n, o: None, iso=lambda t: t.strftime('%Y-%m-%dT%H:%M'))
def run(d, h, m):
    NOW[0] = datetime.datetime(2026, 11, d, h, m, tzinfo=MSK)
    r = MP.run(L, {}, env['log'], env['jload'], env['jsave'], env['publish'], env['iso'], lambda *a, **k: 'ok (test)')
    assert r.get('state') == 'ok', r
    return json.load(open(os.path.join(M, 'poll.json'), encoding='utf-8'))
def posts_since(n): return [p['body'].get('text') or '' for p in api.posts[n:] if str(p['q'].get('chat_id')) == '100']
ms = lambda d, h, m: int(datetime.datetime(2026, 11, d, h, m, tzinfo=MSK).timestamp() * 1000)
def reply(d, h, m, uid, name, text, rmid):
    api.n += 1; mid = 'u%03d' % api.n
    api.msgs['100'].append({'sender': {'user_id': uid, 'name': name, 'is_bot': False}, 'recipient': {'chat_id': 100, 'chat_type': 'chat'}, 'timestamp': ms(d, h, m),
                            'body': {'mid': mid, 'text': text, 'markup': []}, 'link': {'type': 'reply', 'message': {'mid': rmid}}})
    return mid
# неделя 1: пн 02.11
P = run(2, 9, 1); D = P['days']['2026-11-02']
check(D['morning'].get('mid') and '❓' in D['morning']['text'], '02.11 09:01 — утренний опрос «❓ Вопросы на совещание»')
n0 = len(api.posts)
reply(2, 9, 8, 12, 'Сотрудник58 Сотрудник57', 'Добрый день', D['morning']['mid'])
P = run(2, 9, 12); out = posts_since(n0)
check(not any('❌' in x for x in out) and P['days']['2026-11-02']['morning']['ans']['12']['ok'], 'неделя 1 — ответ на утренний опрос засчитан, «❌» нет')
n0 = len(api.posts)
P = run(2, 17, 0); D = P['days']['2026-11-02']
check(D['evening'].get('skip', '').startswith('учебный режим') and not any('Вечерний отчёт' in x for x in posts_since(n0)), 'неделя 1 — вечернего опроса нет (учебный режим)')
n0 = len(api.posts)
P = run(2, 18, 30)
check(not any('не сдан' in x for x in posts_since(n0)), 'неделя 1 — без вечерних напоминаний')
# неделя 2: пн 09.11 — вечерний отчёт без оценки
n0 = len(api.posts)
P = run(9, 16, 56); D = P['days']['2026-11-09']
check(D['evening'].get('mid') and any('Вечерний отчёт' in x or '📊' in x for x in posts_since(n0)), '09.11 16:56 — вечерний отчёт пошёл')
n0 = len(api.posts)
reply(9, 17, 10, 12, 'Сотрудник58 Сотрудник57', 'Был у клиента', D['evening']['mid'])
P = run(9, 17, 20); out = posts_since(n0)
check(len(out) == 1 and out[0].startswith('💡 Сотрудник58, спасибо за отчёт') and 'учебный режим' in out[0], 'неполный отчёт — одна подсказка, «пока не оцениваются»')
n0 = len(api.posts)
for hh, mm in ((17, 40), (18, 15), (18, 50), (19, 25)): P = run(9, hh, mm)
check(not any('не сдан' in x for x in posts_since(n0)), 'неделя 2 — без повторов каждые 30 минут')
n0 = len(api.posts)
P = run(10, 9, 6)
check(not any('Не сданы вечерние отчёты' in x for x in posts_since(n0)), 'неделя 2 — без переносов на 09:05')
# с 16.11 — как настроено
n0 = len(api.posts)
P = run(16, 16, 56); D = P['days']['2026-11-16']
reply(16, 17, 10, 12, 'Сотрудник58 Сотрудник57', 'Был у клиента', D['evening']['mid'])
P = run(16, 17, 20); out = posts_since(n0)
check(any(x.startswith('❌ Сотрудник58') for x in out), '16.11 — неполный отчёт: «❌ некорректен»')
n0 = len(api.posts)
P = run(16, 17, 40)
check(any('не сдан' in x for x in posts_since(n0)), '16.11 17:40 — повторное напоминание')
print('test_soft_start: %d проверок — ALL OK' % ok)
