"""30.10.2026, пользователь: «в отчёт писать вопросы на совещание в головной офис (если вопросов нет — писать нет вопросов) — совещание утром
следующего дня; вопросы из вечерних отчётов мне, Сотрудник4, Сотрудник8 + если кто-то конкретно отмечен — ему тоже его вопрос, к 8:45».
Проверка: разбор раздела вопросов, обязательность в форме, сводка к 08:45 (одно письмо троим + личные письма отмеченным, копия руководителю,
запрещённым — ничего), повторно в тот же день — ничего, on=false — только dry. Данные — выдуманные, почта — заглушка."""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mx_poll as P
ok_n = 0
def ok(c, m):
    global ok_n
    assert c, m; ok_n += 1; print('  ✓', m)

R1 = ('ОП Город 30.10 — Сотрудник1 А. С.\n1. ООО «Ромашка» — КП 30.10 — ответ до 03.11 — 50 000 руб.\n'
      'Вопросы на совещание: 1) когда на складе будет Самба BOX4 чёрная — Сотрудник6; 2) кто даст ткань ТК-1 — нужна Сотрудник5 заявка?; '
      '3) Сотрудник65 — сроки ТЗ по креслу; 4) М. И. Сотрудник4, согласуйте скидку 7%\nПлан на завтра: 3 встречи')
R2 = 'ООО «Лето» — оплата 30.10 — отгрузка 06.11 — 186 000 руб.\nВопросы на совещание: нет вопросов'
R3 = 'ООО «Лето» — оплата 30.10 — отгрузка 06.11 — 186 000 руб.'
ok(P.check_evening(R1, 'Анна', True) == [] and P.check_evening(R2, 'Сотрудник61', True) == [], 'форма: с вопросами и «нет вопросов» — по форме')
ok(P.check_evening(R3, 'Сотрудник61', True) == ['вопросов на совещание (или «нет вопросов»)'] and P.check_evening(R3, 'Сотрудник61', False) == [], 'форма: без раздела вопросов — не по форме (только с questions_from)')
q, nq = P.questions(R1)
ok(len(q) == 4 and q[0].startswith('когда на складе') and not nq, 'разбор: 4 вопроса')
ok(P.questions(R2) == ([], True), 'разбор: «нет вопросов»')

cfg = P.load_cfg(); cfg['on'] = True; cfg['questions_from'] = '2026-10-30'; cfg['morning_q'] = False; cfg['q_digest_at'] = '08:45'   # здесь — вопросы из вечерних отчётов (утренние — test_morning_q.py)
org = P.org_map()
D30, D02 = '2026-10-30', '2026-11-02'
def mk_st():
    return {'names': {'77': 'Сотрудник52 Сотрудник6'}, 'days': {D30: {'evening': {'t': D30 + 'T16:55', 'mid': 'p1', 'exec': {
        '11': {'n': 'Анна Сотрудник1', 'uid': 11}, '12': {'n': 'Сотрудник61 Петрова', 'uid': 12}, '13': {'n': 'Пётр Сидоров', 'uid': 13}},
        'ans': {'11': {'t': D30 + 'T17:10', 'ok': True, 'miss': [], 'mid': 'a1', 'n': 'Анна Сотрудник1', 'uid': 11, 'text': R1, 'ments': [77]},
                '12': {'t': D30 + 'T17:12', 'ok': True, 'miss': [], 'mid': 'a2', 'n': 'Сотрудник61 Петрова', 'uid': 12, 'text': R2, 'ments': []}}}}}}
MAIL = []
def mail_send(subj, text, to, cc): MAIL.append({'s': subj, 'x': text, 'to': to, 'cc': cc}); return 'ok (очередь)'
st = mk_st(); stp = '/tmp/claude_test_q_poll.json'
MSK = P.MSK
def call(st, h, m, day=D02, on=True, ms=mail_send):
    t = datetime.datetime.combine(datetime.date(*map(int, day.split('-'))), datetime.time(h, m), MSK)
    ctx = {'on': on, 'st': st, 't': t, 'res': {}, 'token': '', 'cid': ''}
    P.q_digest(ctx, cfg, org, st, t, t.date(), t.time(), P.MC.workday(t.date()), ms, stp); return ctx
call(st, 8, 30)
ok(not MAIL, '08:30 — ещё рано')
c = call(st, 8, 46)
dg = [x for x in MAIL if x['to'] == ['user1@example.org', 'user9@example.org', 'user17@example.org']]  # 03.12.2026 ревью п.B: Q_TO_DEF — 1c@, не itm@
ok(len(dg) == 1 and dg[0]['s'] == 'Вопросы на совещание 02.11 — вечерние отчёты за 30.10', 'сводка — одно письмо троим (%s)' % (dg[0]['s'] if dg else MAIL))
ok('Самба BOX4' in dg[0]['x'] and 'Нет вопросов: ' in dg[0]['x'] and 'отчёта нет' in dg[0]['x'], 'в сводке: вопросы, «нет вопросов», нет отчёта')
pers = {x['to'][0]: x for x in MAIL if x['s'].startswith('Вопрос к вам')}
ok('user49@example.org' in pers and 'Самба BOX4' in pers['user49@example.org']['x'] and 'ткань ТК-1' not in pers['user49@example.org']['x'], 'Сотрудник6 — только его вопрос (%s)' % list(pers))
gr = [k for k, v in pers.items() if 'ткань ТК-1' in v['x']]
ok(len(gr) == 1 and pers[gr[0]]['cc'] == ['user49@example.org'], 'Сотрудник5 — её вопрос, копия руководителю ОМТС (%s)' % gr)
ok(not any(k in pers for k in ('user36@example.org', 'user66@example.org', 'user9@example.org', 'user53@example.org')), 'Сотрудник65 (запрет) и Сотрудник4 (он в сводке) — личных писем нет')
ok(st['days'][D30]['evening'].get('qd') and D02 in st['qd_sent'], 'отметка: разослано')
n = len(MAIL); call(st, 9, 30)
ok(len(MAIL) == n, 'в тот же день повторно — ничего')
st2 = mk_st(); MAIL.clear(); c2 = call(st2, 8, 50, on=False)
ok(not MAIL and any(d['kind'] == 'mail:qdigest' for d in st2['dry']), 'on=false — только dry')
st3 = mk_st(); c3 = call(st3, 8, 50, ms=None)
ok('mail_send' in (c3['res'].get('q_err') or '') and not st3.get('qd_sent'), 'нет почты робота — ждём, не отмечаем')
call(mk_st(), 8, 50, day='2026-10-31')
ok(True, 'суббота — без ошибок')
print('test_questions: %d проверок — ALL OK' % ok_n)
