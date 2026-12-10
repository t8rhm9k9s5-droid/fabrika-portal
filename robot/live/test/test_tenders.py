"""Проверка tenders.py без сети (08.12.2026): python3 -I test/test_tenders.py → «ALL OK».
Страница результатов — фикстура test/data/zakupki_sample.html (разметка ЕИС по открытым парсерам; НА ЖИВОЙ СТРАНИЦЕ НЕ ПРОВЕРЕНО);
сеть — подмена TN.http_get (журнал запросов), MAX — подмена MC.api, почта и владелец — заглушки; «сейчас» — подмена now(); паузы — без сна.
Сценарий: разбор карточек → фильтры (сумма, исключения, 7 рабочих дней с праздниками) → сухой режим (ищет, ничего не шлёт) → тихие часы,
выходной, до 09:30 → on: Сотрудник8 лично в MAX, Сотрудник14 (нет uid) — письмо со ссылкой на бот; владельцу строка ≥ 10:20, один раз →
дедупликация (повторный прогон, второй день, та же закупка в двух запросах) → новая закупка — только она → срок прошёл — expired →
403 и капча — стоп до завтра → проба (один запрос, статус) → tenders.bin."""
import atexit, copy, datetime, json, os, shutil, sys, tempfile, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
sys.path.insert(0, CODE)
import mx_ctl as MC, tenders as TN

MSK = MC.MSK
NOW = [datetime.datetime(2026, 12, 8, 9, 40, tzinfo=MSK)]
TN.now = lambda: NOW[0]
SLEPT = []
TN.sleep = lambda s: SLEPT.append(s)
fails = []; nok = [0]


def ok(c, what):
    if c: nok[0] += 1; print('  ✓', what)
    else: fails.append(what); print('  FAIL:', what)


def at(m, d, h, mi=0): return datetime.datetime(2026, m, d, h, mi, tzinfo=MSK)


SAMPLE = open(os.path.join(HERE, 'data', 'zakupki_sample.html'), encoding='utf-8').read()
W = tempfile.mkdtemp(prefix='tnd_'); atexit.register(shutil.rmtree, W, True); L = os.path.join(W, '.fabrika_live'); M = os.path.join(W, '.fabrika_max'); S = os.path.join(L, 'state')
for d in (L, M, S): os.makedirs(d)
json.dump({'token': 'x', 'owner': {'user_id': 1}, 'bot': {'user_id': 999}}, open(os.path.join(M, 'config.json'), 'w'))
json.dump({'100': {'on': True, 'title': 'Коммерческий отдел'}}, open(os.path.join(M, 'groups.json'), 'w'))
SRC = json.load(open(os.path.join(CODE, 'tenders.json'), encoding='utf-8'))
SRC['cfg']['owner_max'] = True   # 08.12: путь «владельцу в MAX» проверяется включённым; боевой — выключен (только Telegram)
DATA = os.path.join(W, 'tenders.json'); TN.DATA = DATA


def put(**cfg):
    D = copy.deepcopy(SRC); D['cfg'].update(cfg); json.dump(D, open(DATA, 'w'), ensure_ascii=False); return D


def jload(n, d):
    try: return json.load(open(os.path.join(S, n), encoding='utf-8'))
    except Exception: return d


def jsave(n, v): json.dump(v, open(os.path.join(S, n), 'w', encoding='utf-8'), ensure_ascii=False)


LOG, PUB, MAILS, OWNER, POSTS, REQ = [], {}, [], [], [], []
log = lambda *a: LOG.append(' '.join(str(x) for x in a))
publish = lambda name, obj: PUB.__setitem__(name, obj) or True
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M')
mail_send = lambda subj, text, to, cc: MAILS.append({'s': subj, 'x': text, 'to': to, 'cc': cc}) or 'ok (очередь)'
max_send = lambda text: OWNER.append(text) or 'ok'

# REDACTED_B64_1 сеть: страницы по запросу
EMPTY = '<html><body><div class="search-results"><p>Поиск не дал результатов</p></div></body></html>'
EXTRA = SAMPLE.split('<div class="search-registry-entry-block')[1]     # первая карточка (№ 900000115) — та же закупка во втором запросе
NET = {'mode': 'ok', 'pages': {'мебель': SAMPLE, 'стулья': '<html><div class="search-registry-entry-block' + EXTRA + '</html>'}}


def fake_get(url, cfg):
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
    REQ.append(q)
    if NET['mode'] == '403': return 403, 'Forbidden', ''
    if NET['mode'] == 'captcha': return 200, '<html><title>Проверка</title><body>Пройдите капчу (captcha)</body></html>', ''
    if NET['mode'] == 'down': return 0, '', 'URLError: refused'
    if q.get('pageNumber') != '1': return 200, EMPTY, ''
    return 200, NET['pages'].get(q.get('searchString'), EMPTY), ''


TN.http_get = fake_get


class Api:
    def __init__(self): self.code = {}; self.members = {}

    def __call__(self, token, method, path, query=None, body=None):
        assert token == 'x'
        if method == 'POST' and path == '/messages':
            POSTS.append({'t': NOW[0], 'q': dict(query), 'text': body['text']})
            c = self.code.get(query.get('user_id'), 200)
            return c, ({'message': {'body': {'mid': 'm%d' % len(POSTS)}}} if c == 200 else {'code': 'chat.not.found'})
        if method == 'GET' and path.endswith('/members'):
            return 200, {'members': [{'user_id': u, 'first_name': n.split()[0], 'last_name': n.split()[1]} for u, n in self.members.items()]}
        return 404, {}


API = Api(); MC.api = API


def run(t=None):
    if t: NOW[0] = t
    return TN.run(L, log, jload, jsave, publish, iso, max_send, mail_send)


def st(): return jload(TN.STN, {})


def reset():
    for f in os.listdir(S): os.remove(os.path.join(S, f))
    del LOG[:], MAILS[:], OWNER[:], POSTS[:], REQ[:], SLEPT[:]; PUB.clear()


print('— разбор страницы (фикстура; живая разметка не проверена)')
rows = TN.parse(SAMPLE)
R = {r['num']: r for r in rows}
ok(len(rows) == 7, 'карточек 7: %d' % len(rows))
a = R.get('900000115') or {}
ok(a.get('law') == '223' and a.get('nmc') == 12345678.9 and a.get('end') == '2026-12-25' and a.get('pub') == '2026-12-05', '223-ФЗ: НМЦ 12 345 678,90, окончание 25.12, размещено 05.12')
ok(a.get('cust') == 'АО "ТЕСТОВЫЙ ЗАКАЗЧИК"' and 'офисной мебели' in a.get('name', '') and '\xa0' not in a.get('name', ''), 'заказчик и объект закупки (&quot;, &nbsp; разобраны)')
ok(a.get('url') == 'https://zakupki.gov.ru/epz/order/notice/notice223/common-info.html?noticeInfoId=900000116', 'ссылка на карточку — полный адрес')
b = R.get('REDACTED_HEX_17') or {}
ok(b.get('law') == '44' and b.get('nmc') == 15000000.0, '44-ФЗ помечен законом (19-значный номер)')
c = R.get('900000117') or {}
ok(c.get('okpd') == '10.0.0.104' and c.get('region') == 'Рязанская обл', 'ОКПД2 и регион — если есть в карточке')
ok((R.get('900000118') or {}).get('nmc') is None, 'пустая НМЦ → None')
ok(TN.parse(EMPTY) == [] and TN.parse('') == [], 'пустая страница — без карточек')
ok(TN.money('1 234,5 ₽') == 1234.5 and TN.money('10 000 000') == 10000000.0 and TN.money('') is None, 'суммы: пробелы, запятая')

print('— фильтры')
cfg = dict(TN.DEF); cfg.update(SRC['cfg']); d0 = datetime.date(2026, 12, 8)
W_ = lambda r: TN.why_not(r, d0, cfg)
ok(W_(a) == '' and W_(c) == '', 'подходят: офисная мебель 12,3 млн; оборудование с ОКПД2 31.01 (без слова «мебель»)')
ok(W_(R['900000119']) == 'сумма', '9 999 999,99 ₽ — меньше 10 млн')
ok(W_(R['900000120']).startswith('исключение: ремонт') and W_(R['900000121']).startswith('исключение: медицин'), 'ремонт, медицинская — исключены')
for nm, w in (('Поставка ученической мебели', 'ученическ'), ('Поставка школьной мебели', 'школьн'), ('Аренда мебели для выставки', 'аренд'),
              ('Поставка театральных кресел', 'театральн'), ('Поставка кресел-колясок', 'коляс')):
    ok(W_(dict(a, name=nm)) == 'исключение: ' + w, 'исключено: %s' % nm)
ok(W_(dict(a, name='Поставка компьютеров')) == 'не мебель', 'не мебель и нет ОКПД2 31.0x — отсев')
ok(W_(R['900000118']) == 'нет НМЦ' and W_(dict(a, end='')) == 'нет срока' and W_(dict(a, cur='other')) == 'валюта', 'нет НМЦ / нет срока / валюта')
ok(W_(dict(a, law='615')) == 'закон', 'чужой закон — отсев')
ok(TN.workdays_left(d0, datetime.date(2026, 12, 17)) == 7 and W_(dict(a, end='2026-12-17')) == '', '08.12 → 17.12: ровно 7 рабочих дней — подходит')
ok(TN.workdays_left(d0, datetime.date(2026, 12, 16)) == 6 and W_(b) == 'срок', '08.12 → 16.12: 6 рабочих дней — отсев (44-ФЗ стулья)')
ok(TN.workdays_left(datetime.date(2026, 12, 28), datetime.date(2027, 1, 11)) == 3, 'праздники: 28.12 → 11.01 — 3 рабочих дня (31.12 и 1–8.01 выходные)')
ok(TN.workdays_left(datetime.date(2027, 2, 19), datetime.date(2027, 2, 24)) == 2, 'перенос: 20.02.2027 рабочая суббота, 22–23.02 выходные')

print('— сухой режим (on=false): ищет, считает, ничего не шлёт')
reset(); put(on=False, probe=False)
r = run(at(12, 8, 9, 40))
s = st()
ok(set(s['items']) == {'900000115', '900000117'}, 'в состоянии 2 подходящие: %s' % sorted(s['items']))
ok(all(it['status'] == 'new' for it in s['items'].values()), 'статус new')
ok(r['cards'] == 7 and r['new'] == 2, 'карточек 7 (дубль из второго запроса не считается), новых 2: %s' % {k: r.get(k) for k in ('cards', 'new')})
ok(s['last']['stat'].get('сумма') == 1 and s['last']['stat'].get('срок') == 1, 'отсев посчитан: %s' % s['last']['stat'])
ok(not POSTS and not MAILS and not OWNER, 'никому ничего не отправлено')
ok(len([x for x in s['dry'] if x['kind'] in ('max', 'mail')]) == 2, 'в dry — что ушло бы двоим')
ok(any('900000115' in x['text'] and 'Сотрудник11 Отчество13' in x['text'] and '⚙️ Фабрика · сама, по графику' in x['text'] for x in s['dry']), 'текст: обращение, № закупки, подпись')
ok(len(REQ) == 3 and len(SLEPT) == 2 and all(q.get('fz223') == 'on' and q.get('fz44') == 'on' and q.get('priceFromGeneral') == '10000000' and q.get('af') == 'on' for q in REQ),
   'запросы: 3 слова (вторая страница — только если первая полная), паузы между ними, 223+44, от 10 млн, этап подачи заявок (%d запросов, %d пауз)' % (len(REQ), len(SLEPT)))
ok(PUB.get('tenders.bin') and len(PUB['tenders.bin']['rows']) == 2 and PUB['tenders.bin']['rows'][0]['num'] == '900000117', 'tenders.bin: 2 строки, по сроку подачи')
n0 = len(REQ); run(at(12, 8, 10, 30))
ok(len(REQ) == n0, 'второй прогон в тот же день — без запросов к сайту')
ok(not OWNER and any(x['kind'] == 'owner' for x in st()['dry']), 'владельцу — только запись в dry (≥ 10:20)')
nd = len(st()['dry']); run(at(12, 8, 11, 0))
ok(len(st()['dry']) == nd, 'dry не повторяется в тот же день')

print('— тихие часы, выходной, до 09:30')
reset(); put(on=True, probe=False)
for t, what in ((at(12, 8, 9, 10), 'до 09:30'), (at(12, 8, 19, 30), '19:30 (тихие часы)'), (at(12, 12, 10, 0), 'суббота'), (at(12, 31, 10, 0), '31.12 (праздник)')):
    run(t); ok(not REQ and not POSTS and not MAILS and not OWNER, '%s — ни запросов, ни сообщений' % what)

print('— включено (on=true): лично в MAX, письмо без uid, строка владельцу')
reset(); put(on=True, probe=False); API.members = {}
r = run(at(12, 8, 9, 40))
ok(len(POSTS) == 1 and POSTS[0]['q'] == {'user_id': 900000114}, 'Сотрудник8 — одно личное сообщение в MAX: %s' % [p['q'] for p in POSTS])
tx = POSTS[0]['text'] if POSTS else ''
ok('900000115' in tx and '900000117' in tx and '12,35 млн ₽' in tx and 'подача до 25.12' in tx and tx.endswith('⚙️ Фабрика · сама, по графику'), 'сообщение: обе закупки, НМЦ, срок, подпись')
ok(len(MAILS) == 1 and MAILS[0]['to'] == ['user24@example.org'] and MAILS[0]['cc'] == [] and 'max.ru' in MAILS[0]['x'], 'Сотрудник14 (uid нет, в группе не найдена) — письмо без копий, со ссылкой на бот')
ok(all(it['status'] == 'sent' and sorted(it['to']) == ['Сотрудник8', 'Сотрудник14'] for it in st()['items'].values()), 'закупки — sent, кому — обе')
ok(not OWNER, 'владельцу до 10:20 — ничего')
run(at(12, 8, 10, 20))
ok(len(OWNER) == 1 and 'новых закупок мебели 2' in OWNER[0] and 'Сотрудник8' in OWNER[0], 'владельцу в 10:20 — одна строка: %s' % (OWNER[:1]))
run(at(12, 8, 10, 40)); run(at(12, 8, 15, 0))
ok(len(OWNER) == 1 and len(POSTS) == 1 and len(MAILS) == 1, 'повторные прогоны в тот же день — без повторов')

print('— дедупликация и новые на следующий день')
NET['pages']['кресла'] = SAMPLE.replace('900000115', '900000122').replace('900000116', '900000123')   # третья закупка
REQ[:] = []
run(at(12, 9, 9, 35))
ok(len(REQ) == 3, 'среда 09:35 — новый поиск (3 запроса)')
ok(len(POSTS) == 2 and '900000122' in POSTS[1]['text'] and '900000115' not in POSTS[1]['text'], 'второй день: Сотрудник8 — только новая закупка')
ok(len(MAILS) == 2 and '900000122' in MAILS[1]['x'] and '900000117' not in MAILS[1]['x'], 'Сотрудник14 — только новая')
run(at(12, 9, 10, 25))
ok(len(OWNER) == 2 and 'новых закупок мебели 1' in OWNER[1], 'владельцу — строка за 09.12 только о новой')
run(at(12, 10, 9, 35))
ok(len(POSTS) == 2 and len(MAILS) == 2 and len(OWNER) == 2, 'четверг: новых нет — никому ничего')
del NET['pages']['кресла']

print('— Сотрудник14 нашлась в группе; бот не может написать — письмо')
reset(); put(on=True, probe=False); API.members = {'555': 'Сотрудник47 Сотрудник14', '900000114': 'Сотрудник11 Сотрудник8'}
run(at(12, 8, 9, 40))
ok(sorted(str(p['q']['user_id']) for p in POSTS) == ['900000114', '555'] and not MAILS, 'uid Сотрудник14 — по имени в «Коммерческом отделе», обеим лично в MAX')
reset(); put(on=True, probe=False); API.members = {}; API.code = {900000114: 403}
run(at(12, 8, 9, 40))
ok(sorted(m['to'][0] for m in MAILS) == ['user17@example.org', 'user24@example.org'], 'MAX 403 — письмо на рабочий адрес (Сотрудник8 — rkv@)')
API.code = {}

print('— сроки: прошёл — expired; за 7 рабочих дней до конца — уже не шлётся')
s = st(); s['items']['900000115']['end'] = '2026-12-07'; jsave(TN.STN, s)
run(at(12, 8, 12, 0))
ok(st()['items']['900000115']['status'] == 'expired' and all(x['num'] != '900000115' for x in PUB['tenders.bin']['rows']), 'окончание 07.12 — expired, на портале нет')

reset(); put(on=False, probe=False); run(at(12, 8, 9, 40))
s = st(); s['items']['900000117']['end'] = '2026-12-16'; jsave(TN.STN, s)
put(on=True, probe=False); run(at(12, 8, 11, 0))
ok(len(POSTS) == 1 and '900000115' in POSTS[0]['text'] and '900000117' not in POSTS[0]['text'], 'после сухого режима включили: шлются накопленные new, но не те, где до конца подачи < 7 рабочих дней')

print('— защита сайта: 403, капча, сеть')
for mode in ('403', 'captcha'):
    reset(); put(on=True, probe=False); NET['mode'] = mode
    r = run(at(12, 8, 9, 40))
    ok(len(REQ) == 1 and r.get('blocked') and st().get('stop_day') == '2026-12-08' and not POSTS, '%s: один запрос, стоп до завтра (%s)' % (mode, r.get('blocked')))
    run(at(12, 8, 10, 30)); ok(len(REQ) == 1, '%s: в тот же день больше не ходим' % mode)
    NET['mode'] = 'ok'; run(at(12, 9, 9, 40)); ok(len(REQ) == 4, '%s: на следующий рабочий день — снова поиск' % mode)
    ok(any('закрыл доступ' in x for x in LOG), '%s: запись в журнал' % mode)
reset(); put(on=True, probe=False, tries=2); NET['mode'] = 'down'
r1 = run(at(12, 8, 9, 40)); r2 = run(at(12, 8, 10, 10)); r3 = run(at(12, 8, 10, 40))
ok(len(REQ) == 2 and str(r1['state']).startswith('ошибка') and 'URLError' in r1['state'], 'сеть недоступна: до cfg.tries попыток в день (2), ошибка в статусе')
NET['mode'] = 'ok'

print('— проба (probe=true)')
reset(); put(on=False, probe=True)
r = run(at(12, 8, 22, 0))
p = r.get('probe_res') or {}
ok(len(REQ) == 1 and p.get('code') == 200 and p.get('cards') == 7 and p.get('ok') and p['first']['num'] == '900000115', 'один запрос в любое время: код 200, карточек 7, ok')
ok(os.path.getsize(os.path.join(L, 'log', 'tenders_probe.html')) > 1000 and not st().get('items'), 'сырая страница — log/tenders_probe.html; поиска и рассылки нет')
run(at(12, 8, 23, 0)); ok(len(REQ) == 1, 'повтор в тот же день — нет')
put(on=False, probe=True, queries=['стулья']); run(at(12, 8, 23, 10)); ok(len(REQ) == 2, 'правка cfg — проба сразу заново')
NET['mode'] = '403'; put(on=False, probe=True, queries=['кресла']); p = run(at(12, 8, 23, 20))['probe_res']
ok(p['code'] == 403 and p['blocked'] and not p['ok'], 'проба: 403 — видно в статусе')
NET['mode'] = 'ok'
reset(); put(on=False, probe=True); NET['pages']['мебель'] = '<html><title>Что-то другое</title><body>новая вёрстка</body></html>'
p = run(at(12, 8, 12, 0))['probe_res']
ok(p['code'] == 200 and p['cards'] == 0 and not p['ok'] and p['title'] == 'Что-то другое', 'проба: 200, но карточек нет и не «ничего не найдено» — ok=false (разметка?)')
NET['pages']['мебель'] = SAMPLE

print('— нет tenders.json')
TN.DATA = os.path.join(W, 'nope.json'); ok(run(at(12, 8, 9, 40)).get('state') == 'нет tenders.json', 'без файла настроек — ничего не делает'); TN.DATA = DATA

print('— адрес поиска')
u = TN.search_url('мебель', 2, dict(TN.DEF, laws=['223']))
q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(u).query))
ok(u.startswith('https://zakupki.gov.ru/epz/order/extendedsearch/results.html?') and q.get('fz223') == 'on' and 'fz44' not in q and q.get('pageNumber') == '2'
   and q.get('recordsPerPage') == '_50' and q.get('searchString') == 'мебель', 'только 223-ФЗ, страница 2, по 50')

if fails:
    print('FAILED: %d' % len(fails)); sys.exit(1)
print('ALL OK', nok[0])
