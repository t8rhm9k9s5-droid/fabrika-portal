"""03.11.2026 — просроченные пункты руководства (leaders.json) — в утреннюю сводку владельцу.
Т. В. Сотрудник20 (опрос): пункты Сотрудник8 (план продаж на ноябрь) и Сотрудник20 А. А. (отчёты по маркетплейсам), которые бот
больше не спрашивает, — «В мою утреннюю сводку»."""
import datetime, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import remind as RM

n_ok = 0; fails = []
def ok(c, m):
    global n_ok
    if c: n_ok += 1; print('  ✓', m)
    else: fails.append(m); print('  FAIL:', m)

MSK = RM.MSK
today = datetime.date(2026, 11, 5)          # четверг (04.11 — праздник, не рабочий день)
items = {
    'a': {'id': 'a', 'st': 'lead', 'who': 'Сотрудник11 Сотрудник8', 'what': 'План продаж на ноябрь по сотрудникам и НДС', 'due': '2026-10-30',
          'src': 'group', 'author': 'Сотрудник33 М', 'at': '2026-10-28T10:00'},
    'b': {'id': 'b', 'st': 'lead', 'who': 'Сотрудник20 А. А.', 'what': 'Отчёт по маркетплейсам: остатки Ozon', 'due': '2026-11-02',
          'src': 'group', 'author': 'Сотрудник33 М', 'at': '2026-10-29T10:00'},
    'c': {'id': 'c', 'st': 'lead', 'who': 'Сотрудник33 М', 'what': 'Обновлённый отчёт по пяти клиентам жду до пятницы', 'due': '2026-10-30',
          'src': 'group', 'author': 'Сотрудник33 М', 'at': '2026-10-27T10:00'},                       # ошибка «ваше сообщение» — не берём
    'd': {'id': 'd', 'st': 'lead', 'who': 'Сотрудник11 Сотрудник8', 'what': 'Жду от ОП Рязань суммы до пятницы', 'due': '2026-10-30',
          'src': 'group', 'author': 'Сотрудник11 Сотрудник8', 'at': '2026-10-27T10:00'},             # её же «жду до…» без адресата — не берём
    'e': {'id': 'e', 'st': 'open', 'who': 'Сотрудник34 Сотрудник39', 'what': 'Айс М: условия', 'due': '2026-10-30', 'src': 'group', 'author': 'Сотрудник33 М'},
    'f': {'id': 'f', 'st': 'lead', 'who': 'Сотрудник12 Ю. А.', 'what': 'График по Шеффилду', 'due': '2026-11-06', 'src': 'group', 'author': 'Сотрудник33 М'},   # срок впереди
    'g': {'id': 'g', 'st': 'lead', 'who': 'Сотрудник13', 'what': 'Старый пункт', 'due': '2026-09-01', 'src': 'group', 'author': 'Сотрудник33 М'},           # больше 20 р. д.
    'h': {'id': 'h', 'st': 'done', 'who': 'Сотрудник11 Сотрудник8', 'what': 'Сделано', 'due': '2026-10-30', 'src': 'group', 'author': 'Сотрудник33 М'},
}
ctl = {'items': items}

print('--- lead_overdue')
lst = RM.lead_overdue(ctl, today, owner_uid=None)
ids = sorted(it['id'] for it, who, D in lst)
ok(ids == ['a', 'b'], 'берутся только пункты Сотрудник8 и Сотрудник20 А. А. (а не владельца, не «жду до…» автора, не будущие, не старые): %s' % ids)
D = dict((it['id'], d) for it, w, d in lst)
ok(D.get('a') == 3 and D.get('b') == 2, 'просрочка в рабочих днях (04.11 — праздник): 30.10 → 05.11 = 3, 02.11 → 05.11 = 2 (%s)' % D)

print('--- overdue_summary (rem.bin → отчёт владельцу)')
lines = RM.overdue_summary(st={'q': {}, 'esc': {}, 'owner_uid': None}, ctl=ctl, today=today)
ok(len(lines) == 2 and all('обсудить на совещании' in x for x in lines), 'в сводке две строки руководства')
ok(any('Сотрудник11 Сотрудник8' in x and 'План продаж на ноябрь' in x and '30.10' in x for x in lines), 'строка Сотрудник8: что и срок')

print('--- lead_digest (письмо 08:45 только владельцу)')
sent = []
def mail_send(subj, text, to, cc):
    sent.append((subj, text, to, cc)); return 'ok 1'
def run_at(h, m, st, day=today):
    t = datetime.datetime(day.year, day.month, day.day, h, m, tzinfo=MSK)
    ctx = {'st': st, 'res': {}, 'on': True, 't': t}
    return RM.lead_digest(ctx, st, ctl, t, None, mail_send)

st = {}
ok(run_at(8, 30, st) == 0 and not sent, 'до 08:45 — ничего')
ok(run_at(8, 50, st) == 2 and len(sent) == 1, '08:50 — одно письмо, 2 пункта')
subj, text, to, cc = sent[0]
ok(to == ['user1@example.org'] and cc == [], 'только владельцу (на 1c@, не itm@), без копий')  # 03.12.2026 ревью п.B: ITM_FALLBACK
ok('Просроченные пункты руководителей — на совещание 05.11' == subj, 'тема: %s' % subj)
ok('Сотрудник11 Сотрудник8:' in text and 'Сотрудник20 А. А.:' in text and 'План продаж на ноябрь' in text, 'текст: по людям, что и срок')
ok('пяти клиентам' not in text, 'ошибочный пункт «ваше сообщение» владельца — не попал')
ok(run_at(9, 30, st) == 0 and len(sent) == 1, 'второй раз в тот же день — не шлём')
st2 = {}
ok(run_at(8, 50, st2, datetime.date(2026, 11, 7)) == 0 and run_at(8, 50, {}, datetime.date(2026, 11, 4)) == 0 and len(sent) == 1, 'суббота и праздник 04.11 — не шлём')
ctx_dry = {'st': {}, 'res': {}, 'on': False, 't': datetime.datetime(2026, 11, 5, 9, 0, tzinfo=MSK)}
n = RM.lead_digest(ctx_dry, ctx_dry['st'], ctl, ctx_dry['t'], None, mail_send)
ok(n == 2 and len(sent) == 1 and ctx_dry['st'].get('dry'), 'on=false — в dry, письма нет')
empty = {'items': {'c': items['c']}}
st3 = {}
t3 = datetime.datetime(2026, 11, 5, 9, 0, tzinfo=MSK)
ok(RM.lead_digest({'st': st3, 'res': {}, 'on': True, 't': t3}, st3, empty, t3, None, mail_send) == 0 and len(sent) == 1 and '2026-11-05' in st3.get('lead_sent', []),
   'нет пунктов — письма нет, день отмечен')

print('\n%d ok, %d fail' % (n_ok, len(fails)))
sys.exit(1 if fails else 0)
