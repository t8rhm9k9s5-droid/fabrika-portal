"""03.11.2026, Т. В. Сотрудник20: «Корягин и ПКС… выгрузка по качеству. Это тоже наша продажа Озона. Почему не взято в раздел?» →
e-commerce раз в неделю шлёт на 1c@ выгрузку отзывов Ozon («выгрузка отзывов <период> ПКС.xlsx» / «… ИП Корягин.xlsx»):
live.ingest_message → rev_oz.py → state/ozrev.json → st/ozrev.bin (k_live) → «Продажи → Отзывы покупателей» и плитка на главной.
Колонки — как в выгрузке кабинета Ozon. Данные — выдуманные."""
import datetime, io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

HEAD = ['Номер заказа', 'SKU', 'Артикул', 'Название товара', 'Текст отзыва', 'Дата публикации', 'Статус отзыва', 'Оценка',
        'Количество ответов на отзыв', 'Количество фото', 'Количество видео', 'Статус получения', 'Имя покупателя']
def xlsx(rows):
    import openpyxl
    wb = openpyxl.Workbook(); ws = wb.active; ws.append(HEAD)
    for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b); return b.getvalue()
D = datetime.datetime
W1 = xlsx([['111-1', 1001, 'ST-1', 'Стул тестовый', 'Отличный стул', D(2026, 10, 28, 10, 0), 'Обработан', 5, 1, 0, 0, 'Получен', 'Сотрудник1'],
           ['111-2', 1002, 'KR-2', 'Кресло тестовое', 'Скрипит, звоните +7 000 000-00-14', D(2026, 10, 29, 11, 0), 'Сотрудник2', 2, 0, 1, 0, 'Получен', 'Пётр'],
           ['111-3', 1001, 'ST-1', 'Стул тестовый', '', D(2026, 10, 30, 12, 0), 'Просмотрен', 4, 0, 0, 0, 'Получен', 'Анна']])
W2 = xlsx([['111-2', 1002, 'KR-2', 'Кресло тестовое', 'Скрипит, звоните +7 000 000-00-14', D(2026, 10, 29, 11, 0), 'Обработан', 2, 1, 1, 0, 'Получен', 'Пётр'],
           ['111-4', 1003, 'TB-3', 'Стол тестовый', 'Хороший', D(2026, 11, 4, 9, 0), 'Сотрудник2', 5, 0, 0, 0, 'Получен', 'Сотрудник66']])
K1 = xlsx([['222-1', 2001, 'K-1', 'Табурет тестовый', 'Норм', D(2026, 11, 3, 15, 0), 'Сотрудник2', 3, 0, 0, 0, 'Получен', 'Сотрудник49']])

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import rev_oz as ROZ
ROZ.SEED = '/nonexistent'                                   # без начала истории — только письма теста
check(ROZ.is_rev('выгрузка отзывов 27.10-02.11 ПКС.xlsx') and ROZ.is_rev('выгрузка отзывов Октябрь ИП Корягин.xlsx'), 'имя файла выгрузки узнаётся')
check(not ROZ.is_rev('Реестр рекламаций claude.xlsx', 'Реестр рекламаций от 02.11') and not ROZ.is_rev('выгрузка отзывов ПКС.pdf'), 'реестр 1С и не-xlsx — не отзывы')
sh, rows = ROZ.parse(W1, 'выгрузка отзывов 27.10-02.11 ПКС.xlsx')
check(sh == 'ООО «ПКС»' and len(rows) == 3 and rows[0]['d'] == '2026-10-28 10:00:00', 'магазин — по имени файла, дата — как в сборке портала')
check(all('Сотрудник1' not in json.dumps(r, ensure_ascii=False) and '111-' not in json.dumps(r) for r in rows), 'номер заказа и имя покупателя не берутся')
check('123-45-67' not in rows[1]['txt'], 'телефон в тексте отзыва скрыт')
import openpyxl
_wb = openpyxl.Workbook(); _wb.active.append(['Склад', 'Остаток']); _wb.active.append(['Рязань', 1]); _b = io.BytesIO(); _wb.save(_b)
check(ROZ.parse(_b.getvalue(), 'выгрузка отзывов ПКС.xlsx') == (None, []) and ROZ.parse(xlsx([]), 'выгрузка отзывов ПКС.xlsx')[1] == [], 'чужая таблица или пустая выгрузка — не отзывы')

M = MH.make('1c', '1c', cfg={'mail_1c': 'user1@example.org'})
live = MH.load_live(M)
sys.modules['rev_oz'].SEED = '/nonexistent'
from email.message import EmailMessage
def mail(fn, data, mid, date, frm='user42@example.org'):
    m = EmailMessage(); m['From'] = frm; m['To'] = 'user1@example.org'; m['Subject'] = 'Отзывы'
    m['Date'] = date; m['Message-ID'] = mid; m.set_content('Выгрузка отзывов за неделю')
    m.add_attachment(data, maintype='application', subtype='vnd.openxmlformats-officedocument.spreadsheetml.sheet', filename=fn)
    return m.as_bytes()
recv = []
g = live.ingest_message(mail('выгрузка отзывов 27.10-02.11 ПКС.xlsx', W1, '<r1@shop>', 'Mon, 02 Nov 2026 14:28:00 +0300'), recv)
check([x['k'] for x in g] == ['ozrev'] and g[0]['date'] == '2026-10-30', 'робот: письмо e-commerce разобрано, дата — последний отзыв')
S = lambda n: json.load(open(os.path.join(M['FL'], 'state', n), encoding='utf-8'))
o = S('ozrev.json')
check(o['n'] == 3 and o['unproc'] == 2 and o['neg_unproc'] == 1 and o['asof'] == '2026-11-02T14:28', 'state/ozrev.json: 3 отзыва, 2 не обработаны, плохой без ответа 1')
live.ingest_message(mail('выгрузка отзывов 03.11-09.11 ПКС.xlsx', W2, '<r2@shop>', 'Mon, 09 Nov 2026 10:00:00 +0300'), recv)
live.ingest_message(mail('выгрузка отзывов 03.11-09.11 ИП Корягин.xlsx', K1, '<r3@shop>', 'Mon, 09 Nov 2026 10:01:00 +0300'), recv)
o = S('ozrev.json')
check(o['n'] == 5 and o['to'] == '2026-11-04' and o['from'] == '2026-10-28', 'вторая неделя: отзывы копятся, тот же отзыв не задваивается')
check(o['unproc'] == 3 and o['neg_unproc'] == 1 and sorted(o['shops']) == ['ИП Корягин', 'ООО «ПКС»'], 'новый статус («Обработан») заменил старый; два магазина')
check(o['shops']['ООО «ПКС»']['n'] == 4 and o['shops']['ИП Корягин']['n'] == 1 and o['list'][0]['d'] == '2026-11-04 09:00:00', 'по магазинам и список — свежие сверху')
check(json.dumps(o, ensure_ascii=False).count('1c@') == 0 and 'shop@' not in json.dumps(o), 'в данных нет пометок о почте')
sys.path.insert(0, M['C'])
import itm as IT
check(IT.report_like('user42@example.org', 'Отзывы', ['выгрузка отзывов Октябрь ПКС.xlsx']), 'itm/1c@: письмо e-commerce с выгрузкой — отчёт для разбора')
check(not IT.report_like('user42@example.org', 'Отзывы', ['фото.jpg']) and not IT.report_like('user174@example.org', 'Отзывы', ['выгрузка отзывов ПКС.xlsx']), 'без выгрузки или чужой отправитель — нет')
check(IT.report_like('user2@example.org', 'Реестр рекламаций от 02.11.2026', ['Реестр рекламаций claude.xlsx']) and IT.report_like('user2@example.org', 'ТЗ в работе от 02.11.2026', ['РеестрТехЗаданийClaude.xlsx']),
      'itm/1c@: рассылки 1С «Реестр рекламаций» и «ТЗ в работе» доходят до разбора (rep_1c.py)')
R = ROZ.publish_all(live.jload, live.jsave, live.publish, lambda bn: os.path.exists(os.path.join(M['SITE'], 'st', bn)))
p = os.path.join(M['SITE'], 'st', 'ozrev.bin')
check(R == ['ozrev.bin'] and os.path.exists(p), 'st/ozrev.bin опубликован')
b = MH.unseal(open(p).read(), bytes.fromhex(MH.KL))
check(b and b['n'] == 5 and b['shops']['ИП Корягин']['n'] == 1, 'ozrev.bin — ключом k_live (как sales.bin), те же данные')
check(ROZ.publish_all(live.jload, live.jsave, live.publish, lambda bn: True) == [], 'без нового файла — не переписывается')
check(b'\xd0' not in open(p, 'rb').read() and 'Скрипит' not in open(p, encoding='utf-8', errors='ignore').read(), 'на сайте — без открытого текста')
print('OK', ok)
