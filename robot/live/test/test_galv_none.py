"""03.11.2026 (Т. В.: робот должен отличать «отчёт не пришёл» от «ПЭО сообщила, что выпуска в 1С нет»): письмо ПЭО «…Гальваника…» без PDF
с текстом «выпуск … за ДД.ММ(.ГГГГ) в 1С отсутствует / нет / не внесён / не проведён» → отчёт гальваники за дату считается пришедшим (none),
в оповещении 10:35 — отдельная строка «… по данным ПЭО выпуска в 1С нет (письмо ЧЧ:ММ)», а не «не пришли».
Запуск: cd live && unshare -n python3 -W ignore test/test_galv_none.py → «ALL OK»."""
import datetime, os, sys
from email.message import EmailMessage
import email.utils
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
_real = os.path.join(os.path.dirname(os.path.dirname(MH.HERE)), 'drive_pack.py')          # app_build/drive_pack.py
if not os.path.exists(MH.PACKER) and os.path.exists(_real): MH.PACKER = _real
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', passwords=False)
live = MH.load_live(M)
R = MH.Rec().hook(live)
MSK = live.MSK
SENT = datetime.datetime(2026, 11, 3, 8, 51, tzinfo=MSK)
REAL = ('Доброе утро!\nПо состоянию на 09:00 выпуск по участку гальванического покрытия за 02.11.2026 в 1С отсутствуют.\n\n'
        'Имя5 Сотрудник68\nНачальник планово-экономического отдела')
SUBJ = '11_Гальваника НОЯБРЬ 2026'

print('galv_none(): разбор текста')
g = live.galv_none
check(g('user21@example.org', SUBJ, REAL, SENT, False) == '2026-11-02', 'настоящее письмо 03.11 08:51 → за 02.11.2026 выпуска в 1С нет')
check(g('user22@example.org', 'Гальваника НОЯБРЬ 2026', 'Добрый день! За 02.11 выпуска в 1С нет.', SENT, False) == '2026-11-02', 'Сотрудник69, «за 02.11 выпуска в 1С нет» (без года)')
check(g('user21@example.org', SUBJ, 'Выпуск гальваники за 02.11.26 в 1С не внесён', SENT, False) == '2026-11-02', '«не внесён», год из двух цифр')
check(g('user21@example.org', SUBJ, 'Данные за 30.10.2026 в 1С не проведены', SENT, False) == '2026-10-30', '«не проведены»')
check(g('user21@example.org', SUBJ, 'Выпуск за 02.11.2026 отсутствует', SENT, False) == '2026-11-02', '«отсутствует» без «1С»')
check(g('user21@example.org', SUBJ, REAL, SENT, True) is None, 'есть PDF — это обычный отчёт, не «нет выпуска»')
check(g('user35@example.org', SUBJ, REAL, SENT, False) is None, 'другой отправитель — не ПЭО')
check(g('user21@example.org', 'Отчёт', REAL, SENT, False) is None, 'тема без «Гальваника» — не трогаем')
check(g('user21@example.org', SUBJ, 'Выпуск за 02.11.2026 во вложении.', SENT, False) is None, 'дата без слов «нет / отсутствует» — не «нет выпуска»')
check(g('user21@example.org', SUBJ, 'Выпуск за 05.11.2026 в 1С отсутствует', SENT, False) is None, 'дата в будущем — не берём')
check(g('user21@example.org', SUBJ, 'Выпуск за 31.02.2026 в 1С отсутствует', SENT, False) is None, 'несуществующая дата — не берём')

print('ingest_message(): письмо без вложения')
def raw_msg(text=REAL, frm='Сотрудник68 Имя5 <user21@example.org>', subj=SUBJ, sent=SENT, mid='<user167@example.org>'):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user1@example.org'; m['Subject'] = subj
    m['Date'] = email.utils.format_datetime(sent); m['Message-ID'] = mid; m.set_content(text)
    return m.as_bytes()
recv = []
got = live.ingest_message(raw_msg(), recv)
check(len(got) == 1 and got[0]['k'] == 'galv' and got[0]['date'] == '2026-11-02' and got[0].get('none'), 'письмо ПЭО → galv за 2026-11-02 с пометкой none')
live.ingest_message(raw_msg(), recv)
check(len(recv) == 1, 'повторное чтение того же письма ничего не добавляет')
check(live.ingest_message(raw_msg(text='Добрый день, вопрос по отпускам'), recv) == [] and len(recv) == 1, 'обычное письмо ПЭО о другом — не отчёт')

print('check(): оповещение 10:35')
import rob_check as RCK
RCK.ON = False                                              # 28.11.2026 (K23): прежнее поведение 10:35 — при выключенной самопроверке роботов
def full_recv(extra):
    r = [{'k': k, 'date': ('2026-11-02' if rule == 'prev' else '2026-11-03'), 'got': '2026-11-03T09:00:00+03:00', 'mid': 'x' + k}
         for k, _, _, rule in live.REPORTS if k != 'galv']
    r += [{'k': k, 'date': '2026-11-02', 'got': '2026-11-03T10:00:00+03:00', 'mid': 'x' + k}               # 03.11.2026, Р3: «Продажи», «Реестр рекламаций»
          for k, _, _, _, _ in live.REPORTS_X if not k.startswith('omts:')]
    return r + extra
live.omts_last = lambda: {'zps': '2026-11-03', 'fts': '2026-11-03', 'pok': '2026-11-03'}   # ОМТС пришли (Р3)
T = datetime.datetime(2026, 11, 3, 10, 40, tzinfo=MSK)
status = {'mail_t': '2026-11-03T10:30', 'mail': 'ok'}
alerts = {}
rows = live.expected(T.date(), live.last_by_kind(full_recv(recv)))
gr = [x for x in rows if x['k'] == 'galv'][0]
check(gr['ok'] and gr.get('none') and 'выпуска в 1С нет' in gr.get('note', ''), 'статус: гальваника за 02.11 — «пришло», пометка «выпуска в 1С нет»')
a = live.check(T, live.last_by_kind(full_recv(recv)), alerts, status)
check(a and a['miss'] == [] and a.get('none') == ['galv'], 'остальные отчёты пришли — в оповещении только гальваника без выпуска')
check('не пришли' not in a['text'] and '• ПЭО «Гальваника» (траверсы) за 02.11 — по данным ПЭО выпуска в 1С нет (письмо 08:51)' in a['text'],
      'текст: отдельная строка «по данным ПЭО выпуска в 1С нет (письмо 08:51)», без «не пришли»')
check(R.mail and R.mail[-1][0] == 'Фабрика: нет выпуска в 1С за 02.11.2026' and R.max and 'выпуска в 1С нет' in R.max[-1], 'тема письма и MAX')
n0 = len(R.mail); live.check(T, live.last_by_kind(full_recv(recv)), alerts, status)
check(len(R.mail) == n0, 'за день — одно оповещение')

alerts = {}
rr = [x for x in full_recv(recv) if x['k'] != 'vypusk']
a = live.check(T, live.last_by_kind(rr), alerts, status)
check(a['miss'] == ['vypusk'] and a.get('none') == ['galv'] and 'не пришли отчёты за 02.11' in a['text'] and
      'ПДО «Отчёт выпуска производства»' in a['text'] and 'по данным ПЭО выпуска в 1С нет' in a['text'], 'не пришёл выпуск ПДО — «не пришли» + отдельная строка про гальванику')
check(R.mail[-1][0] == 'Фабрика: не пришли отчёты за 02.11.2026', 'тема — «не пришли отчёты»')

alerts = {}
pdf = [{'k': 'galv', 'date': '2026-11-02', 'got': '2026-11-03T11:30:00+03:00', 'mid': 'pdf', 'file': 'Гальваника НОЯБРЬ 2026.pdf'}]
last = live.last_by_kind(full_recv(recv + pdf))
check(not last['galv'].get('none'), 'пришёл PDF за ту же дату позже — пометка «нет выпуска» снята')
n0 = len(R.mail); a = live.check(T, last, alerts, status)
check(a['miss'] == [] and not a.get('none') and len(R.mail) == n0, 'всё пришло — оповещения нет')

alerts = {}
n0 = len(R.mail); a = live.check(T, live.last_by_kind(full_recv([])), alerts, status)
check(a['miss'] == ['galv'] and 'ПЭО «Гальваника» (траверсы) — обычно в 08:50' in a['text'], 'письма ПЭО нет вовсе — как раньше, «не пришли»')

print('check() при самопроверке роботов (K23, 28.11.2026): о складе, гальванике, выпуске, ПКС, ОМТС, продажах пишет rob_check в окно 10:30')
RCK.ON = True
alerts = {}
n0 = len(R.mail); a = live.check(T, live.last_by_kind(full_recv([])), alerts, status)
check(a['miss'] == [] and a.get('rob_check') == ['galv'] and len(R.mail) == n0, 'гальваники нет — 10:35 молчит (сообщит самопроверка роботов)')
alerts = {}
rr = [x for x in full_recv(recv) if x['k'] != 'vypusk']
n0 = len(R.mail); a = live.check(T, live.last_by_kind(rr), alerts, status)
check(a['miss'] == [] and a.get('none') == ['galv'] and len(R.mail) == n0 + 1 and 'не пришли' not in a['text'] and 'выпуска в 1С нет' in a['text'],
      'выпуска ПДО нет и ПЭО «выпуска в 1С нет» — 10:35 пишет только про ПЭО, выпуск — в самопроверке')

print('itm.report_like(): письмо без вложения')
import itm as IT
check(IT.report_like('user21@example.org', SUBJ, []), 'ПЭО, тема «Гальваника», без вложения — разбирать')
check(not IT.report_like('user21@example.org', 'Отпуск', []) and not IT.report_like('user35@example.org', 'Отчет 02.11', []), 'прочие письма без вложений — нет')
check(IT.report_like('user21@example.org', SUBJ, ['Гальваника НОЯБРЬ 2026.pdf']), 'обычный отчёт с PDF — как раньше')
check('11_Гальваника' in live.QUERY and '(Гальваника OR ' in live.QUERY and live.QUERY.count('has:attachment') == 1,
      'поиск Gmail: письмо ПЭО о гальванике — и без вложения; «NN_Гальваника» (Gmail считает её одним словом) — в запросе')
print('04.11: повтор разбора и HTML')
import itm_arch as IA
check(IA.REREAD_V >= 3 and any('Продажи в течение месяца' in q for q in IA.REREAD),
      'повтор разбора v3 (23.11) — окно продаж 1С; v2 (по отправителю ПЭО) уже отработал, механизм — test_reread')
from email.message import EmailMessage as _EM
_h = _EM(); _h['From'] = 'user21@example.org'; _h['Subject'] = SUBJ
_h.set_content('<p>Доброе утро! По состоянию на 09:00 выпуск по участку гальванического покрытия за&nbsp;02.11.2026&nbsp;в&nbsp;1С отсутствуют.</p>', subtype='html')
check(g('user21@example.org', SUBJ, live._body_text(_h), SENT, False) == '2026-11-02', 'письмо только в HTML с &nbsp; — дата и «отсутствуют» находятся')
check(IT.report_like('user21@example.org', SUBJ, []) and not IT.report_like('user21@example.org', 'Средние цены реализации', []) and
      not IT.report_like('user21@example.org', 'Винчи для Онлайн Трейд', ['расчёт.xlsx']), 'прочие письма ПЭО (не гальваника) повтор не берёт')
# 05.11.2026: «выпуска нет с/c ДД.ММ» — даты от ДД.ММ по день до письма (письмо Сотрудник68 05.11 09:00)
S5 = datetime.datetime(2026, 11, 5, 9, 0, tzinfo=MSK)
gs = live.galv_none_since
check(gs('user21@example.org', SUBJ, 'Добрый день! Выпуска по участку гальваники в 1С нет c 02.11.', S5, False) == ['2026-11-02', '2026-11-03', '2026-11-04'], '«нет c 02.11» (латинская c) — 02–04.11')
check(gs('user21@example.org', SUBJ, 'Выпуск в 1С отсутствует с 03.11.2026', S5, False) == ['2026-11-03', '2026-11-04'], '«отсутствует с 03.11.2026» — 03–04.11')
check(gs('user21@example.org', SUBJ, 'нет выпуска с 02.11', S5, True) == [] and gs('user21@example.org', SUBJ, 'Отчёт во вложении', S5, False) == [], 'с PDF или без «нет» — пусто')
_r5 = []; live.ingest_message(raw_msg(text='Выпуска по участку гальваники в 1С нет c 02.11.', sent=S5, mid='<user168@example.org>'), _r5)
check(sorted(r['date'] for r in _r5 if r.get('k') == 'galv' and r.get('none')) == ['2026-11-02', '2026-11-03', '2026-11-04'], 'ingest_message: «нет c 02.11» → три даты гальваники «выпуска нет»')
print('ALL OK (%d)' % ok)
