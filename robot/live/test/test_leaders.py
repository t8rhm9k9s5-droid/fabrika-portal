"""03.11.2026 — руководству бот вопросов не задаёт; «жду до …» руководителя — поручение адресату.
Т. В. Сотрудник20: «Мне вопросы бот не задаёт, так же не задаёт вопросы Сотрудник13, Сотрудник28 и Сотрудник7».
Ошибка: «⏰ Сотрудник33 М, контрольные точки — срок наступил: 1) Обновлённый отчёт по этим пяти клиентам жду до пятницы, 30 октября. —
срок 30.10 (ваше сообщение 27.10)» — срок из его сообщения бот приписал ему самому."""
import datetime, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import leaders as LD
import mx_ctl as MC
import mx_poll as MP

n_ok = 0; fails = []
def ok(c, m):
    global n_ok
    if c: n_ok += 1; print('  ✓', m)
    else: fails.append(m); print('  FAIL:', m)

print('--- опознание руководства (leaders.json)')
lead = {'Сотрудник33 М': 1, 'Сотрудник33 Сотрудник20': 1, 'Сотрудник33 Отчество1': 1, 'Сотрудник13': 1, 'Сотрудник89 Сотрудник13': 1, 'Сотрудник7 М.': 1, 'Сотрудник10 Сотрудник7': 1,
        'Сотрудник28 В. В.': 1, 'Сотрудник37 Сотрудник28': 1, 'Сотрудник37 Р.': 1,
        'Сотрудник20 Сотрудник63': 1, 'Сотрудник20 А. А.': 1, 'Сотрудник12 Ю. А.': 1, 'Сотрудник11 Сотрудник8': 1,   # FR-080 (03.11 ~10:30)
        'Сотрудник20 А. В.': 0, 'Сотрудник20 Сотрудник50': 0, 'Сотрудник7 О.': 0, 'ИП Сотрудник7 О.': 0, 'Сотрудник10 Сотрудник4': 0, 'Сотрудник28 Имя18': 0,
        'Сотрудник28 В. А.': 0, 'Сотрудник47': 0, 'Сотрудник11': 0, 'Коллеги': 0, 'Сотрудник33': 0}
for nm, want in lead.items():
    ok(bool(LD.is_lead(name=nm)) == bool(want), '%s → %s' % (nm, 'руководство' if want else 'нет'))
ok(LD.is_lead(mail='user44@example.org') and LD.is_lead(mail='user169@example.org') and LD.is_lead(mail='user50@example.org') and LD.is_lead(mail='user4@example.org'), 'почты руководства')
ok(not LD.is_lead(mail='user86@example.org') and not LD.is_lead(mail='user53@example.org') and not LD.is_lead(mail='user8@example.org'), 'технолог Сотрудник28 В. А., Сотрудник4, Сотрудник20 А. В. (mav@) — не в списке')
ok(LD.is_lead(mail='user23@example.org') and LD.is_lead(mail='user17@example.org') and LD.is_lead(mail='user6@example.org'), 'FR-080: kli@, rkv@, shop@ (Сотрудник20 А. А.) — в списке')
ok(LD.is_lead(uid=777, owner_uid=777) and not LD.is_lead(uid=778, owner_uid=777), 'владелец бота по id')
ok({'user4@example.org', 'user44@example.org', 'user50@example.org', 'user46@example.org'} <= LD.mails(), 'mails(): все почты')

print('--- контрольные точки (mx_ctl.checkpoints)')
EMPLOYEE4, SVETA, EMPLOYEE20, EMPLOYEE21 = 900, 11, 13, 14
names = {EMPLOYEE4: 'Сотрудник33 М', SVETA: 'Сотрудник47', EMPLOYEE20: 'Сотрудник10 Сотрудник4', EMPLOYEE21: 'Сотрудник34 Сотрудник39'}
d0 = datetime.date(2026, 10, 27)
TXT = 'Обновлённый отчёт по этим пяти клиентам жду до пятницы, 30 октября.'
sk = []
cps = MC.checkpoints({'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': TXT, 'mentions': []}, d0, names, sk)
ok(cps == [], 'сообщение Сотрудник33 без адресата — пункт НЕ создан (раньше: «⏰ Сотрудник33 М, … (ваше сообщение 27.10)»)')
ok(len(sk) == 1 and sk[0]['why'] == 'адресат не определён' and sk[0]['due'] == '2026-10-30', 'в журнал: «адресат не определён», срок 30.10')
cps = MC.checkpoints({'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': TXT, 'mentions': [], 'rmid': 'm-sveta', 'ruid': SVETA, 'rname': 'Сотрудник47'}, d0, names, [])
ok(len(cps) == 1 and cps[0]['who_uid'] == SVETA and cps[0]['who'] == 'Сотрудник47' and cps[0]['kind'] == 'req' and cps[0]['due'] == '2026-10-30',
   'ответ (reply) Сотрудник33 на отчёт Сотрудник115 — пункт на Сотрудник47, срок 30.10')
cps = MC.checkpoints({'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': TXT, 'mentions': [EMPLOYEE20]}, d0, names, [])
ok(len(cps) == 1 and cps[0]['who_uid'] == EMPLOYEE20, '@упоминание Сотрудник4 — пункт на Сотрудник4')
cps = MC.checkpoints({'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': 'Сотрудник34 Сотрудник39, отчёт по Магнату жду до 05.11, пожалуйста.', 'mentions': []}, d0, names, [])
ok(len(cps) == 1 and cps[0]['who_uid'] == EMPLOYEE21, 'имя в тексте — пункт на Сотрудник39')
cps = MC.checkpoints({'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': TXT, 'mentions': [], 'rmid': 'x', 'ruid': EMPLOYEE4, 'rname': 'Сотрудник33 М'}, d0, names, [])
ok(cps == [], 'ответ на своё же сообщение — адресата нет, пункта нет')
cps = MC.checkpoints({'uid': None, 'name': 'Сотрудник7 М.', 'text': 'Платёжный календарь на ноябрь жду до 05.11 от финансового отдела.', 'mentions': []}, d0, names, [])
ok(cps == [], 'Сотрудник7 — без адресата пункта нет')
sk = []
cps = MC.checkpoints({'uid': SVETA, 'name': 'Сотрудник47', 'text': 'Сотрудник33 Отчество1, прошу согласовать скидку 7% по Алещенко до 05.11.', 'mentions': [EMPLOYEE4]}, d0, names, sk)
ok(cps == [] and sk and sk[0]['why'] == 'адресат — руководство', 'просьба к Сотрудник90 Отчество38 — бот его не спрашивает')
cps = MC.checkpoints({'uid': SVETA, 'name': 'Сотрудник47', 'text': 'Сотрудник116 О.В. — тендерная заявка, КП пришлю до 05.11, сумма около 400 т. р.', 'mentions': []}, d0, names, [])
ok(len(cps) == 1 and cps[0]['who_uid'] == SVETA and cps[0]['kind'] == 'self', 'своё обещание сотрудника — как раньше, на него самого')
cps = MC.checkpoints({'uid': EMPLOYEE20, 'name': 'Сотрудник10 Сотрудник4', 'text': 'До 02.11 заполнить план работы, как минимум на две рабочие недели!', 'mentions': []}, d0, names, [])
ok(len(cps) == 1 and cps[0]['who'] == 'Коллеги', 'просьба Сотрудник4 группе без адресата — как раньше, «Коллеги»')

print('--- старые пункты (mx_ctl.lead_guard)')
tmp = tempfile.mkdtemp(prefix='leadg_')
json.dump({'msgs': {'m-t1': {'mid': 'm-t1', 'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': TXT, 'rmid': 'm-s1', 'mentions': []},
                    'm-s1': {'mid': 'm-s1', 'uid': SVETA, 'name': 'Сотрудник47', 'text': 'Отчёт: 1) Радуга … 5) Лидер ГК', 'rmid': '', 'mentions': []},
                    'm-t2': {'mid': 'm-t2', 'uid': EMPLOYEE4, 'name': 'Сотрудник33 М', 'text': 'Сводку по рекламациям жду до 30.10', 'rmid': '', 'mentions': []}}},
          open(os.path.join(tmp, 'history_all.json'), 'w', encoding='utf-8'), ensure_ascii=False)
st = {'names': {str(k): v for k, v in names.items()}, 'mauth': {}, 'items': {
    'a1': {'id': 'a1', 'src': 'group', 'mid': 'm-t1', 'what': TXT, 'due': '2026-10-30', 'who_uid': EMPLOYEE4, 'who': 'Сотрудник33 М', 'kind': 'self', 'author': 'Сотрудник33 М', 'st': 'open', 'asks': 2, 'last_ask': '2026-11-03T10:00'},
    'a2': {'id': 'a2', 'src': 'group', 'mid': 'm-t2', 'what': 'Сводку по рекламациям жду до 30.10', 'due': '2026-10-30', 'who_uid': EMPLOYEE4, 'who': 'Сотрудник33 М', 'kind': 'self', 'author': 'Сотрудник33 М', 'st': 'open', 'asks': 1},
    'a3': {'id': 'a3', 'src': 'manual', 'what': 'отчёт совету директоров', 'due': '2026-10-31', 'who_uid': None, 'who': 'Сотрудник13 А. В.', 'st': 'open', 'asks': 0},
    'a4': {'id': 'a4', 'src': 'group', 'mid': 'm-x', 'what': 'КП пришлю до 05.11', 'due': '2026-11-05', 'who_uid': SVETA, 'who': 'Сотрудник47', 'kind': 'self', 'author': 'Сотрудник47', 'st': 'open', 'asks': 0},
    'a5': {'id': 'a5', 'src': 'group', 'mid': 'm-y', 'what': 'план', 'due': '2026-10-29', 'who_uid': None, 'who': 'Коллеги', 'kind': 'req', 'author': 'Сотрудник10 Сотрудник4', 'st': 'open', 'asks': 3}}}
res = {}
mv, cl = MC.lead_guard(st, tmp, None, 1, '2026-11-03T10:30', res)
I = st['items']
ok(I['a1']['who_uid'] == SVETA and I['a1']['who'] == 'Сотрудник47' and I['a1']['st'] == 'open' and I['a1']['asks'] == 0 and I['a1']['lead_fix'] == 'moved',
   '«Сотрудник33 М — отчёт по пяти клиентам» → переназначен Сотрудник47 (ответ Сотрудник33 был на её отчёт), счётчик вопросов сброшен')
ok(I['a2']['st'] == 'lead' and I['a2']['lead_fix'] == 'closed', 'без адресата — закрыт (st=lead), не удалён')
ok(I['a3']['st'] == 'lead', 'ручной пункт на Сотрудник13 — закрыт')
ok(I['a4']['st'] == 'open' and 'lead_fix' not in I['a4'] and I['a5']['st'] == 'open', 'пункты сотрудников и «Коллеги» не тронуты')
ok((mv, cl) == (1, 2) and res == {'lead_moved': 1, 'lead_closed': 2}, 'итог: переназначен 1, закрыто 2')
ok(len(st['lead_log']) == 3 and st['lead_log'][0]['act'] == 'переназначен' and st['lead_log'][0]['to'] == 'Сотрудник47', 'журнал lead_log')
mv2, cl2 = MC.lead_guard(st, tmp, None, 1, '2026-11-03T10:40', {})
ok((mv2, cl2) == (0, 0), 'повторный прогон — ничего не меняет')
shutil.rmtree(tmp, ignore_errors=True)

print('--- опрос исполнителей (mx_poll.executors)')
ctl = {'items': {'x1': {'st': 'open', 'due': '2026-10-30', 'who_uid': EMPLOYEE4, 'who': 'Сотрудник33 М'},
                 'x2': {'st': 'open', 'due': '2026-10-30', 'who_uid': SVETA, 'who': 'Сотрудник47'},
                 'x3': {'st': 'open', 'due': '2026-10-30', 'who_uid': 950, 'who': 'Сотрудник7 М.'}}}
cfg = {'executors': [{'name': 'Сотрудник7 М. М.', 'fio': 'Сотрудник7 Сотрудник10 Отчество23', 'max': 'Сотрудник7 М.', 'mail': 'user44@example.org'}]}
nm = {str(EMPLOYEE4): 'Сотрудник33 М', str(SVETA): 'Сотрудник47', '950': 'Сотрудник7 М.'}
ex = MP.executors(cfg, ctl, nm, datetime.date(2026, 11, 3), None, 1)
ok(sorted(ex) == [str(SVETA)], 'в опросе только Сотрудник47: Сотрудник33 М и Сотрудник7 (из контроля и из списка исполнителей) — нет')

cfg2 = {'executors': [{'name': 'Сотрудник12 Ю. А.', 'fio': 'Сотрудник12 Сотрудник54 Отчество14', 'max': '', 'mail': 'user23@example.org'},
                      {'name': 'Сотрудник20 А. А.', 'fio': 'Сотрудник20 Сотрудник63 Отчество21', 'max': '', 'mail': 'user6@example.org'},
                      {'name': 'Сотрудник56 С. В.', 'fio': 'Сотрудник56 Сотрудник47 Отчество18', 'max': 'Сотрудник47', 'mail': 'user54@example.org'}]}
nm2 = {'21': 'Сотрудник12 Ю. А.', '22': 'Сотрудник20 Сотрудник63', str(SVETA): 'Сотрудник47', '23': 'Сотрудник11 Сотрудник8'}
ctl2 = {'items': {'y1': {'st': 'open', 'due': '2026-10-30', 'who_uid': 23, 'who': 'Сотрудник11 Сотрудник8'}}}
ex2 = MP.executors(cfg2, ctl2, nm2, datetime.date(2026, 11, 3), None, 1)
ok(sorted(ex2) == [str(SVETA)], 'FR-080: утренний опрос 09:15 — без Сотрудник12, Сотрудник20 А. А. и Сотрудник8 (ни по списку, ни по контролю)')

print('test_leaders: %d проверок — %s' % (n_ok + len(fails), 'ALL OK' if not fails else 'FAILED: %d' % len(fails)))
for f in fails: print('  -', f)
sys.exit(1 if fails else 0)
