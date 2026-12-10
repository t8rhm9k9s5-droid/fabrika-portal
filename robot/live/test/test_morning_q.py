"""30.10.2026, пользователь: «Начинаем с утренних вопросов в 8:45. Они хотя бы должны написать сами вопросы» — mx_poll: утренний опрос (morning_q)
«❓ Вопросы на совещание», разбор ответа (q_morning), сводка к 08:45 (q_digest) с утренними вопросами и списком «не написали»; «считаем с понедельника» (count_from)."""
import datetime, json, os, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import mx_ctl as MC, mx_poll as MP
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
MSK = MC.MSK
check(MP.q_morning('1) Когда будет Самба BOX4 чёрная — Сотрудник6\n2) Скидка 7% для Мебель-Профи?')[0] == ['Когда будет Самба BOX4 чёрная — Сотрудник6', 'Скидка 7% для Мебель-Профи?'], 'вопросы списком')
check(MP.q_morning('Нет вопросов') == ([], True) and MP.q_morning('вопросов нет, спасибо') == ([], True), '«нет вопросов»')
check(MP.q_morning('Вопросы на совещание:\n1) Цена на Изо для тендера') == (['Цена на Изо для тендера'], False), 'с заголовком «Вопросы на совещание»')
check(MP.q_morning('1) нет вопросов\n2) просроченных нет') == ([], True), 'старый формат: пункт 1 «нет вопросов», пункт 2 про просроченные — без вопросов')
check(MP.q_morning('') == ([], False), 'пусто — ни вопросов, ни «нет вопросов»')
cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'mx_poll_cfg.json'), encoding='utf-8'))
check(cfg['morning'] == '09:00' and cfg['morning_due'] == '09:15' and cfg['q_digest_at'] == '09:15' and cfg['morning_q'] and cfg['count_from'] == '2026-11-16' and cfg['evening_from'] == '2026-11-09' and cfg['soft_hints'], 'настройки: опрос 09:00 МСК, ответ и сводка 09:15; мягкий старт — вечерний отчёт с 09.11, считаем с 16.11')
ex = {'11': {'n': 'Сотрудник58 Сотрудник57', 'uid': 11}, '12': {'n': 'Сотрудник47', 'uid': 12}, '13': {'n': 'Сотрудник50 Сотрудник62', 'uid': 13}}
txt = MP.poll_text('morning', ex, datetime.datetime(2026, 11, 2, 9, 0, tzinfo=MSK), cfg)
check('Вопросы на совещание' in txt and 'до 09:15' in txt and 'нет вопросов' in txt, 'текст опроса: вопросы на совещание, до 09:15')
day = '2026-11-02'
st = {'days': {day: {'morning': {'t': day + 'T09:00', 'mid': 'mq1', 'dry': False, 'exec': ex, 'ans': {
    '11': {'t': day + 'T08:20', 'ok': True, 'text': '1) Когда будет Самба BOX4 чёрная, 120 шт к 10.11 — Сотрудник6\n2) Скидка 7% клиенту Мебель-Профи?', 'ments': []},
    '12': {'t': day + 'T08:30', 'ok': True, 'text': 'Нет вопросов', 'ments': []}}}},
    '2026-10-30': {'evening': {'t': '2026-10-30T16:55', 'mid': 'ev', 'exec': ex, 'ans': {'11': {'text': 'Вопросы на совещание: 1) старый вопрос'}}}}},
    'names': {}, 'qd_sent': []}
mails = []
ms = lambda subject, text, to=None, cc=None, att=None, html=None, reply_to=None: mails.append({'s': subject, 'x': text, 'to': list(to or []), 'cc': list(cc or [])}) or 'ok (test)'
tmp = tempfile.mkdtemp(); stp = os.path.join(tmp, 'poll.json')
ctx = {'on': True, 'st': st, 'res': {}, 't': datetime.datetime(2026, 11, 2, 9, 20, tzinfo=MSK)}
org = MP.org_map()
MP.q_digest(ctx, cfg, org, st, ctx['t'], datetime.date(2026, 11, 2), datetime.time(9, 10), True, ms, stp)
check(not mails, 'до 09:15 сводки нет')
MP.q_digest(ctx, cfg, org, st, ctx['t'], datetime.date(2026, 11, 2), datetime.time(9, 20), True, ms, stp)
dg = [m for m in mails if m['s'].startswith('Вопросы на совещание')]
check(len(dg) == 1 and sorted(dg[0]['to']) == sorted(x.lower() for x in cfg['q_digest_to']), 'сводка в 09:20 — владельцу, Сотрудник4, Сотрудник8')
x = dg[0]['x']
check('Самба BOX4' in x and 'Скидка 7%' in x, 'утренние вопросы в сводке')
check('Не написали вопросы к 09:15' in x and 'Сотрудник62' in x, 'кто не написал — отдельной строкой')
check('Нет вопросов' in x and 'старый вопрос' not in x, '«нет вопросов» учтено; отчёт за 30.10 (до questions_from 02.11) не берётся')
check(any(m['s'].startswith('Вопрос к вам на совещание') and 'user49@example.org' in m['to'] for m in mails), 'Сотрудник6 (отмечен фамилией) — его вопрос отдельно')
n = len(mails); MP.q_digest(ctx, cfg, org, st, ctx['t'], datetime.date(2026, 11, 2), datetime.time(9, 0), True, ms, stp)
check(len(mails) == n, 'второй раз за день не отправляется')
print('test_morning_q: %d проверок — ALL OK' % ok)
