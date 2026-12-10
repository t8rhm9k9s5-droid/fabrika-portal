"""Тест onl_sheet.py (28.11.2026, №420): Google Таблица цен → st/onl.bin роботом, без пакета Claude."""
import io, json, os, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
sys.path.append('/home/claude/app_build/host/live')          # gdrive_1c, safe_doc — когда тест лежит не рядом с ними
import openpyxl
import onl_sheet as ON

HD = ['Дата проверки', 'Модель, исполнение', 'ШК', 'Продавец', 'Тип площадки', 'Цена, ₽', 'Цена в прошлую проверку, ₽', 'Изменение, ₽',
      'РРЦ, ₽', 'Отклонение от РРЦ', 'Статус', 'Наличие', 'Как получена цена', 'Ссылка']


def book(rows, b2='28.11.2026, 09:41 МСК', b5=0.1):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Цены продавцов'; ws.append(HD)
    for r in rows: ws.append(r)
    sv = wb.create_sheet('Сводка')
    for r in (['Онлайн-продажи'], ['Обновлено', b2], ['Как обновляется', '…'], [], ['Порог', b5]): sv.append(r)
    wb.create_sheet('Продавцы').append(['Продавец'])
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def row(m, bc, s, p, r): return ['28.11.2026', m, bc, s, 'магазин', p, p, 0, r, '', '', 'есть', 'страница', 'https://x.ru/']


R1 = [row('Изо ТК-1 BL', "'900000105", 'ВсеИнструменты', 1795, 1965), row('Изо ТК-1 BL', '900000105', 'Онлайн Трейд', '1\xa0399', '1\xa0965'),
      row('Стандарт PV-1', 900000106, 'iRonGeek', '3 248,50', 1994), row('Самба AL', '900000110', 'СНАБС', 19999000, 6500),
      row('Атлант PL-1', '900000111', 'Hoff', 8000, None), [None] * 14]

L, CODE = tempfile.mkdtemp(), tempfile.mkdtemp()
BASE = {'v': 1, 't': '2026-11-19T09:22+03:00', 'thr': 0.15, 'arts': [{'ch': 'ВИ', 'n': 'Изо', 'q': [1, 2, 3], 's': [1, 2, 3]}], 'web': {'total': 371},
        'prices': [{'m': 'a', 'bc': '900000111', 's': 'x', 'p': 1, 'r': 7900}, {'m': 'b', 'bc': '2', 's': 'y', 'p': 2, 'r': 2},
                   {'m': 'c', 'bc': '3', 's': 'z', 'p': 3, 'r': 3}, {'m': 'd', 'bc': '4', 's': 'w', 'p': 4, 'r': 4}]}
po = os.path.join(CODE, 'online.json'); json.dump(BASE, open(po, 'w', encoding='utf-8'), ensure_ascii=False)
store, pub, logs = {'onl_pub.json': {'m': os.path.getmtime(po), 't': BASE['t']}}, [], []   # состояние как после выкладки 19.11
jl = lambda n, d: json.loads(json.dumps(store[n])) if n in store else d
js = lambda n, v: store.__setitem__(n, json.loads(json.dumps(v)))
publish = lambda name, obj: pub.append((name, json.loads(json.dumps(obj)))) or True
log = lambda *a: logs.append(' '.join(map(str, a)))


class FakeGD:
    url, resp, calls = 'https://script', None, 0
    @classmethod
    def _url(c): return c.url
    @classmethod
    def get_file(c, L_, fid):
        c.calls += 1; assert fid == ON.SHEET_ID
        return dict(c.resp)
ON.GD = FakeGD
run = lambda now: ON.run(L, CODE, log, jl, js, publish, now=now)

# 1) таблица новее online.json → st/onl.bin: цены из таблицы, arts/web — из основы, порог и время — из «Сводки»
FakeGD.resp = {'ok': True, 'data': book(R1), 'mod': '2026-11-28T06:41:10.000Z'}
r = run(100000.0)
assert len(pub) == 1 and pub[0][0] == 'onl.bin', (r, logs); o = pub[0][1]
assert o['arts'] == BASE['arts'] and o['web'] == BASE['web'] and o['v'] == 1; print('  ✓ arts, web и прочее — из прежнего online.json')
assert o['t'] == '2026-11-28T09:41+03:00' and o['thr'] == 0.1 and r['t'] == o['t']; print('  ✓ t — «Сводка»!B2, thr — «Сводка»!B5, status.onl = t')
P = o['prices']; assert len(P) == 5, P
assert P[0] == {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'ВсеИнструменты', 'p': 1795, 'r': 1965, 'u': 'https://x.ru/'}, P[0]   # 29.11: + ссылка (u)
assert 'sp' not in o and store['onl_last.json']['sp'] == P and store['onl_last.json']['ts'] == o['t']; print('  ✓ цены таблицы (sp) и её время (ts) — в state, в onl.bin без sp')
assert P[1]['p'] == 1399 and P[1]['r'] == 1965 and P[2]['p'] == 3248.5 and P[2]['bc'] == '900000106'; print('  ✓ числа «1 399», «3 248,50», ШК с апострофом и числом')
assert P[3]['p'] is None and 'ошибок разбора 1' in r['state']; print('  ✓ цена 19 999 000 при РРЦ 6 500 — ошибка разбора, на портал не идёт')
assert P[4]['r'] == 7900; print('  ✓ пустая РРЦ — из прошлой выкладки по ШК')
# 2) раньше чем через 30 минут — Диск не трогается
c0 = FakeGD.calls; r = run(100000.0 + 600); assert FakeGD.calls == c0 and len(pub) == 1 and r['t'] == o['t']; print('  ✓ раз в 30 минут')
# 3) таблица не менялась (то же время изменения) — без публикации
r = run(100000.0 + 1900); assert FakeGD.calls == c0 + 1 and len(pub) == 1 and 'не менялась' in r['state'], r; print('  ✓ таблица не менялась — onl.bin не переписывается')
# 4) таблицу открывали, цены те же — без публикации
FakeGD.resp = {'ok': True, 'data': book(R1), 'mod': '2026-11-28T07:30:00.000Z'}
r = run(100000.0 + 3800); assert len(pub) == 1 and 'те же' in r['state'], r; print('  ✓ цены те же — без публикации')
# 5) цену поправили руками, «Сводка»!B2 прежняя — время берётся из изменения файла (страница примет: t новее)
R2 = [list(x) for x in R1]; R2[0][5] = 1700
FakeGD.resp = {'ok': True, 'data': book(R2), 'mod': '2026-11-28T08:05:00.000Z'}
r = run(100000.0 + 5700); assert len(pub) == 2 and pub[1][1]['prices'][0]['p'] == 1700 and pub[1][1]['t'] == '2026-11-28T11:05+03:00', (r, pub[-1][1]['t']); print('  ✓ правка без «Сводки» — t по времени файла')
# 6) лист почти пустой — не публикуется, ошибка в статусе
FakeGD.resp = {'ok': True, 'data': book(R1[:1], b2='29.11.2026, 09:41'), 'mod': '2026-11-29T06:41:00.000Z'}
r = run(100000.0 + 7600); assert len(pub) == 2 and r['state'].startswith('ошибка') and 'строк' in r['state'] and r['t'] == pub[1][1]['t'], r; print('  ✓ строк меньше половины — не публикуется')
# 7) ошибка Диска — ничего не публикуется, статус с ошибкой
FakeGD.resp = {'ok': False, 'err': 'export 500'}
r = run(100000.0 + 9500); assert len(pub) == 2 and 'ошибка веб-приложения' in r['state']; print('  ✓ ошибка Диска — прежние данные остаются')
# 8) Claude положил новый code/online.json (новые arts, старые цены) — arts новые, цены остаются из таблицы
NB = dict(BASE); NB['arts'] = [{'ch': 'Ozon', 'n': 'Самба', 'q': [0, 0, 1], 's': [0, 0, 9]}]; NB['t'] = '2026-11-20T09:00+03:00'
json.dump(NB, open(po, 'w', encoding='utf-8'), ensure_ascii=False); os.utime(po, (5, 5))
r = run(100000.0 + 9600); o = pub[-1][1]
assert len(pub) == 3 and o['arts'] == NB['arts'] and o['prices'][0]['p'] == 1700 and o['t'] == '2026-11-28T11:05+03:00', o; print('  ✓ новый online.json от Claude: arts новые, цены свежие из таблицы')
# 9) нет адреса веб-приложения — работает как раньше (только code/online.json)
FakeGD.url = ''; c0 = FakeGD.calls; r = run(100000.0 + 20000); assert FakeGD.calls == c0 and 'нет адреса' in r['state'] and r['t'] == o['t']; print('  ✓ без Диска — как раньше')
# 10) файл не xlsx — safe_doc / openpyxl не пускают, без публикации
FakeGD.url = 'https://script'; FakeGD.resp = {'ok': True, 'data': b'<html>not a book</html>', 'mod': '2026-11-30T06:00:00.000Z'}
r = run(100000.0 + 40000); assert len(pub) == 3 and r['state'].startswith('ошибка'); print('  ✓ не книга — ошибка, без публикации')
# 11) 29.11: цены робота (state/onl_find.json) поверх таблицы — новее таблицы заменяют цену, строки робота добавляются;
#     следующая таблица сравнивается со своим временем (ts), а не с t выкладки (оно позже из-за робота)
store['onl_find.json'] = {'rows': {'900000105|ВсеИнструменты': {'p': 1750, 't': '2026-11-30T09:00+03:00'},
                                   '900000105|Ozon (наш кабинет ПКС)': {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'Ozon (наш кабинет ПКС)', 'p': 1990, 'r': 1965, 'add': 1, 't': '2026-11-30T10:00+03:00'}}}
R3 = [list(x) for x in R1]; R3[1][5] = 1450
FakeGD.resp = {'ok': True, 'data': book(R3, b2='30.11.2026, 08:00 МСК'), 'mod': '2026-11-30T05:00:00.000Z'}
r = run(100000.0 + 60000); o = pub[-1][1]
assert len(pub) == 4 and o['prices'][0]['p'] == 1750 and o['prices'][0]['src'] == 'робот' and o['prices'][1]['p'] == 1450, o['prices'][:2]
assert o['prices'][-1]['s'] == 'Ozon (наш кабинет ПКС)' and o['t'] == '2026-11-30T10:00+03:00' and store['onl_last.json']['ts'] == '2026-11-30T08:00+03:00'; print('  ✓ цены робота поверх таблицы, t — самое свежее, ts — время таблицы')
R4 = [list(x) for x in R3]; R4[2][5] = 3300
FakeGD.resp = {'ok': True, 'data': book(R4, b2='30.11.2026, 09:30 МСК'), 'mod': '2026-11-30T06:30:00.000Z'}
r = run(100000.0 + 62000); assert len(pub) == 5 and pub[-1][1]['prices'][2]['p'] == 3300, r; print('  ✓ таблица 09:30 позже своей прошлой (08:00), хотя раньше t выкладки (10:00) — публикуется')
# 12) строк робота много (Ozon по каждому ШК) — проверка «строк меньше половины» считает только строки таблицы
store['onl_find.json']['rows'].update({'%d|Ozon-%d' % (i, i): {'m': 'x', 'bc': str(i), 's': 'Ozon-%d' % i, 'p': 9, 'add': 1, 't': '2026-11-30T10:00+03:00'} for i in range(20)})
R5 = [list(x) for x in R4]; R5[2][5] = 3310
FakeGD.resp = {'ok': True, 'data': book(R5, b2='30.11.2026, 11:30 МСК'), 'mod': '2026-11-30T08:30:00.000Z'}
r = run(100000.0 + 64000); assert len(pub) == 6 and len(store['onl_last.json']['prices']) > 2 * len(store['onl_last.json']['sp']), r
FakeGD.resp = {'ok': True, 'data': book(R5, b2='30.11.2026, 12:30 МСК'), 'mod': '2026-11-30T09:30:00.000Z'}
R5[2][5] = 3320; FakeGD.resp['data'] = book(R5, b2='30.11.2026, 12:30 МСК')
r = run(100000.0 + 66000); assert len(pub) == 7, r; print('  ✓ строки робота не мешают проверке «меньше половины»')
assert ON.parse_t('13.11.2026, 9:55 МСК') == '2026-11-13T09:55+03:00' and ON.mod_t('2026-11-28T21:30:00.000Z') == '2026-11-29T00:30+03:00'; print('  ✓ разбор времени')
# 13) 29.11.2026 (агент ceny): как на хостинге — таблица с 19.11 не менялась, основа без ссылок (разобрана до «Ссылки»):
#     новая версия разбора читает таблицу заново и дописывает ссылки в onl_last.json без новой выкладки
for q in store['onl_last.json']['sp'] + store['onl_last.json']['prices']: q.pop('u', None)
st13 = store['onl_pub.json']; st13.pop('pv', None); st13['ts'] = 0; n13 = len(pub)
FakeGD.resp = {'ok': True, 'data': FakeGD.resp['data'], 'mod': st13['mod']}            # тот же файл, то же время изменения
r = run(100000.0 + 70000)
L13 = store['onl_last.json']
assert len(pub) == n13 and 'ссылки дописаны' in r['state'] and all(q.get('u') == 'https://x.ru/' for q in L13['sp']), (r, L13['sp'][:2])
assert store['onl_pub.json']['pv'] == ON.PV; print('  ✓ прежняя версия разбора: таблица читается заново, ссылки — в onl_last.json, без выкладки')
c13 = FakeGD.calls; r = run(100000.0 + 72000); assert FakeGD.calls == c13 + 1 and 'не менялась' in r['state'] and len(pub) == n13, r; print('  ✓ дальше — как раньше: «таблица не менялась»')
print('ALL OK')
