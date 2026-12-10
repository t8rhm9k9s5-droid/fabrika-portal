"""Тест поиска цен по ШК (29.11.2026): ozon.prices (Seller API v5 + v3), onl_find — разбор страниц, контроль D, Ozon/ВИ/страницы → onl.bin, Диск."""
import datetime, json, os, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
sys.path.append('/home/claude/app_build/host/live')
import ozon as OZ, onl_find as F
ok = 0
def check(c, m):
    global ok; assert c, m; ok += 1; print('  ✓', m)

# ---- 1) ozon.prices: v5 по cursor, v3 — ШК и SKU, остатки из stocks
seen = []
def call(cid, key, path, body, timeout=25):
    seen.append(path)
    if path == '/v5/product/info/prices':
        if not body.get('cursor'):
            return {'cursor': 'c2', 'total': 2, 'items': [{'offer_id': 'ИЗО-1', 'product_id': 11, 'acquiring': 0,
                    'price': {'price': '1990.0000', 'old_price': '2490', 'marketing_seller_price': '1890', 'min_price': '1700', 'currency_code': 'RUB'},
                    'commissions': {'sales_percent_fbs': 19, 'sales_percent_fbo': 17.5, 'fbs_deliv_to_customer_amount': 60, 'junk': 'x'},
                    'price_indexes': {'color_index': 'GREEN', 'ozon_index_data': {'min_price': 1750, 'price_index_value': 1.08},
                                      'external_index_data': {'min_price': '1650.00', 'price_index_value': 1.15}, 'self_marketplaces_index_data': {}}}]}
        return {'cursor': '', 'items': [{'offer_id': 'СТ-2', 'product_id': 12, 'price': {'price': '2500'}, 'price_indexes': {'price_index': 'WITHOUT_INDEX',
                'ozon_index_data': {'minimal_price': '', 'price_index_value': 0}}}]}
    if path == '/v3/product/info/list':
        assert body == {'offer_id': ['ИЗО-1', 'СТ-2']}, body
        return {'items': [{'offer_id': 'ИЗО-1', 'name': 'Стул Изо', 'barcodes': ['900000105'], 'sources': [{'sku': 777, 'source': 'sds'}]},
                          {'offer_id': 'СТ-2', 'name': 'Стандарт', 'barcode': '900000106', 'sku': 888}]}
    raise AssertionError(path)
OZ.call = call
P = OZ.prices('1', 'k', [{'offer_id': 'ИЗО-1', 'product_id': 11, 'fbs': {'present': 3, 'reserved': 0}, 'rfbs': {'present': 5, 'reserved': 1}}])
a, b = P
check(seen == ['/v5/product/info/prices', '/v5/product/info/prices', '/v3/product/info/list'], 'Ozon: v5 две страницы по cursor, затем v3 одним запросом')
check(a['p'] == 1990 and a['old'] == 2490 and a['pd'] == 1890 and a['mn'] == 1700 and a['cur'] == 'RUB', 'цена, до скидки, со скидкой продавца, минимальная')
check(a['com'] == {'sales_percent_fbs': 19, 'sales_percent_fbo': 17.5, 'fbs_deliv_to_customer_amount': 60}, 'комиссии — только числа из списка')
check(a['oz'] == {'p': 1750, 'i': 1.08} and a['ext'] == {'p': 1650, 'i': 1.15} and a['ci'] == 'GREEN', 'индексы цен: мин. у других продавцов на Ozon и на других площадках')
check(a['bc'] == ['900000105'] and a['sku'] == 777 and a['st'] == 8 and b['bc'] == ['900000106'] and b['sku'] == 888, 'ШК, SKU (sources / sku), остаток FBS+rFBS')
check(b['oz'] == {'p': None, 'i': None} and b['ci'] == 'WITHOUT_INDEX' and b['pd'] is None, 'старые имена полей (minimal_price, price_index) и пустые индексы')

# ---- 2) разбор страницы без ИИ
LD = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"Product","gtin13":"900000105","offers":{"@type":"Offer","price":"1 849","availability":"https://schema.org/InStock"}}</script>'
check(F.parse_page('<html>%s</html>' % LD, '900000105') == {'p': 1849, 'how': 'разметка, ШК совпал', 'av': 'InStock'}, 'JSON-LD Product/Offer, gtin = наш ШК')
check(F.parse_page(LD, '4610000000000') == {'err': 'в разметке другой ШК'}, 'gtin другой — цену не берём')
G = '<script type="application/ld+json">[{"@type":"BreadcrumbList"},{"@graph":[{"@type":["Product"],"offers":[{"@type":"AggregateOffer","lowPrice":2100}]}]}]</script>'
check(F.parse_page(G + ' 900000105', '900000105')['p'] == 2100 and 'ШК на странице' in F.parse_page(G + ' 900000105', '900000105')['how'], '@graph, AggregateOffer lowPrice, ШК в тексте')
check(F.parse_page('<meta itemprop="price" content="1990.00"><span itemprop="price" content="1990">', '')['p'] == 1990, 'itemprop="price"')
check(F.parse_page('<meta property="product:price:amount" content="3 250">', '')['p'] == 3250, 'meta product:price:amount')
check(F.parse_page('<meta itemprop="price" content="1990"><meta itemprop="price" content="2990">', '') == {'err': 'несколько цен на странице'}, 'две цены — неоднозначно')
check(F.parse_page('<html>цена 1 990 ₽</html>', '') == {'err': 'нет разметки цены'}, 'без разметки цену из текста не угадываем')
check(F._ascii('https://вашофис.рф/стул?q=изо').startswith('https://xn--80adtxqq0a.xn--p1ai/%D1%81') and F._ascii('https://a.ru/b.html') == 'https://a.ru/b.html', 'адрес с кириллицей — IDNA и %-кодирование')
_rf = os.path.join(HERE, 'onl_find_rules.json'); _had = os.path.exists(_rf)
if not _had:
    json.dump({'shop.ru': r'class="price">\s*([\d\s]+)\s*₽'}, open(_rf, 'w', encoding='utf-8'))
    check(F.rule_price('<b class="price"> 4 496 ₽</b>', 'shop.ru') == 4496 and F.rule_price('<b class="price">1</b>', 'other.ru') is None, 'правило домена (code/onl_find_rules.json)')
    os.remove(_rf)
check(F.closed('https://www.ozon.ru/product/1/') and F.closed('https://www.vseinstrumenti.ru/x') and not F.closed('https://ofsystem.ru/x'), 'закрытые площадки не открываются')

# ---- 3) контроль качества (план D)
row = {'p': 2000}
check(F.accept(dict(row), 700, 2000, 0)[0] == 'bad' and F.accept(dict(row), 5100, 2000, 0)[0] == 'bad', 'цена вне 0,4–2,5 × РРЦ — ошибка разбора')
r1 = F.accept(dict(row), 1600, 2000, 1000)
check(r1[0] == 'wait' and r1[1]['p'] == 2000 and r1[1]['pend']['p'] == 1600, 'изменение больше 15 % — ждём повтора, цена прежняя')
check(F.accept(r1[1], 1600, 2000, 1000 + 1800)[0] == 'wait', 'повтор раньше часа — ещё ждём')
r3 = F.accept(r1[1], 1600, 2000, 1000 + 3700)
check(r3[0] == 'ok' and r3[1]['p'] == 1600 and r3[1]['prev'] == 2000 and 'pend' not in r3[1], 'повтор через час с той же ценой — принято')
check(F.accept({'p': 2000}, 2100, 2000, 0)[1]['p'] == 2100, 'небольшое изменение — сразу')

# ---- 4) прогон: Ozon + ВИ + страницы → onl.bin поверх таблицы; Диск
L = tempfile.mkdtemp()
SP = [{'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'ВсеИнструменты', 'p': 1795, 'r': 1965, 'u': 'https://www.vseinstrumenti.ru/p/1'},
      {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'ofsystem.ru', 'p': 1690, 'r': 1965, 'u': 'https://ofsystem.ru/izo'},
      {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'Закрытый', 'p': 1700, 'r': 1965, 'u': 'https://shut.ru/izo'},
      {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'Закрытый-2', 'p': 1710, 'r': 1965, 'u': 'https://shut.ru/izo2'},
      {'m': 'Изо ТК-1 BL', 'bc': '900000105', 's': 'Онлайн Трейд', 'p': 1399, 'r': 1965, 'u': 'https://www.onlinetrade.ru/x'}]
BASE = {'v': 1, 't': '2026-11-28T09:41+03:00', 'ts': '2026-11-28T09:41+03:00', 'arts': [1], 'prices': SP, 'sp': SP}
store = {'onl_last.json': BASE, 'ozon_data.json': {'t': '2026-11-30T08:40', 'prices': [dict(a)]}}
pub, logs = [], []
jl = lambda n, d: json.loads(json.dumps(store[n])) if n in store else d
js = lambda n, v: store.__setitem__(n, json.loads(json.dumps(v)))
publish = lambda name, obj: pub.append((name, json.loads(json.dumps(obj)))) or True
log = lambda *x: logs.append(' '.join(map(str, x)))

class FakeGD:
    puts, calls = [], []
    @staticmethod
    def _url(): return 'https://script'
    @classmethod
    def call(c, L_, op, a=None, timeout=90):
        c.calls.append((op, a)); raise AssertionError('04.12: робот не читает файл ВИ с Диска')
        return {'ok': True, 'items': [{'id': 'v1', 'name': 'vi_2026-11-29.json'}, {'id': 'v2', 'name': 'vi_2026-11-30.json'}, {'id': 'x', 'name': 'other.json'}]}
    @classmethod
    def get_file(c, L_, fid):
        c.calls.append(('get', fid)); raise AssertionError('04.12: робот не читает файл ВИ')
        return {'ok': True, 'data': json.dumps({'date': '2026-11-30', 'fabrikant': {'900000105': {'price': 1759, 'stock': 'есть', 'url': 'https://vi/1'}}}).encode()}
    @classmethod
    def put_file(c, L_, name, data, mime='', sub=None):
        c.puts.append((name, json.loads(data.decode('utf-8')))); return {'ok': True}
F.GD = FakeGD
F.time.sleep = lambda s: None
pages = {'https://ofsystem.ru/izo': (200, '<html>%s</html>' % LD.replace('1 849', '1749'))}
fetched = []
def fetch(u, timeout=20):
    fetched.append(u)
    return pages.get(u, (403, None))
F.fetch = fetch
T0 = datetime.datetime(2026, 11, 30, 7, 0, tzinfo=F.MSK).timestamp()
r = F.run(L, log, jl, js, publish, now=T0)
check(fetched == [] and 'vi' not in r and r['ozon'] == 3 and 'нет ключа' not in r.get('serp', ''), 'до 08:30 — только Ozon (данные уже есть), сайты и Диск не трогаются')
o = pub[-1][1]
oz = [q for q in o['prices'] if q['s'].startswith('Ozon') or q['s'].startswith('Другие')]
check([q['p'] for q in oz] == [1890, 1750, 1650] and all(q['src'] == 'робот' and q['r'] == 1965 for q in oz), 'Ozon: наша цена со скидкой, мин. у других продавцов, на других площадках — строки робота')
check('sp' not in o and o['t'] == '2026-11-30T08:40+03:00' and store['onl_last.json']['ts'] == BASE['ts'], 'onl.bin без sp, t — время данных Ozon, ts таблицы прежнее')
n_pub = len(pub)
r = F.run(L, log, jl, js, publish, now=T0 + 600)
check('ozon' not in r and len(pub) == n_pub, 'те же данные Ozon — без повторной выкладки')
T1 = datetime.datetime(2026, 11, 30, 9, 0, tzinfo=F.MSK).timestamp()
r = F.run(L, log, jl, js, publish, now=T1)
check(r['vi'] == 'ВИ — вручную браузером' and r['pages'] == 1 and FakeGD.calls == [], 'после 08:30: страница продавца; ВИ — вручную, файл ВИ с Диска не читается')
check(fetched == ['https://ofsystem.ru/izo', 'https://shut.ru/izo'], 'ВИ и Онлайн Трейд не открываются; закрытый домен — один запрос, второй адрес не трогаем')
rows = store['onl_find.json']['rows']
check(rows['900000105|Закрытый']['res'] == 'закрыт' and rows['900000105|Закрытый-2']['res'] == 'закрыт' and 'shut.ru' in r['closed'], 'закрыт до завтра — без обхода')
o = pub[-1][1]; by = {q['s']: q for q in o['prices']}
check(by['ВсеИнструменты']['p'] == 1795 and 'src' not in by['ВсеИнструменты'] and by['ofsystem.ru']['p'] == 1749 and by['Закрытый']['p'] == 1700 and by['Онлайн Трейд']['p'] == 1399, 'цены робота поверх таблицы; ВИ и остальные — из таблицы (ВИ роботом не меняются)')
check(FakeGD.puts and FakeGD.puts[-1][0] == 'onl_find.json' and any(x['s'] == 'ofsystem.ru' and x['p'] == 1749 and x['prev'] == 1690 for x in FakeGD.puts[-1][1]['rows']), 'файл onl_find.json на Диск — строки для таблицы (prev — прежняя цена)')
check('выключено' in r['serp'] and r['state'] == 'ok', 'поиск новых продавцов выключен, прогон без ошибки')
n_get = sum(1 for x in FakeGD.calls if x[0] == 'get'); n_put = len(FakeGD.puts); fetched.clear()
r = F.run(L, log, jl, js, publish, now=T1 + 1800)
check(fetched == [] and sum(1 for x in FakeGD.calls if x[0] == 'get') == n_get and len(FakeGD.puts) == n_put, 'через 30 мин: страницы проверены сегодня, ВИ — раз в 2 ч, Диск — раз в 2 ч')
# скачок цены > 15 % — повтор через час
pages['https://ofsystem.ru/izo'] = (200, LD.replace('1 849', '1300'))
T2 = datetime.datetime(2026, 12, 1, 9, 0, tzinfo=F.MSK).timestamp()
F.run(L, log, jl, js, publish, now=T2); rw = store['onl_find.json']['rows']['900000105|ofsystem.ru']
check(rw['p'] == 1749 and rw['pend']['p'] == 1300, 'скачок −26 %: цена прежняя, повтор позже')
F.run(L, log, jl, js, publish, now=T2 + 3700); rw = store['onl_find.json']['rows']['900000105|ofsystem.ru']
check(rw['p'] == 1300 and {q['s']: q for q in pub[-1][1]['prices']}['ofsystem.ru']['p'] == 1300, 'повтор через час подтвердил — на портале новая цена')
# ключ SerpApi, даже если файл лежит, не читается и сеть поиска не трогается
open(os.path.join(L, 'serpapi'), 'w').write('a' * 64)
asked = []
def uo(u, timeout=40, context=None):
    asked.append(u); raise AssertionError('сеть не должна трогаться: ' + u)
F.urllib.request.urlopen = uo
r = F.run(L, log, jl, js, publish, now=T2 + 7400)
check(asked == [] and r['state'] == 'ok' and 'выключено' in r['serp'] and not store['onl_find.json'].get('new'), 'файл ключа есть — поиск всё равно не идёт, кандидатов нет')
check('aaaa' not in json.dumps(store, ensure_ascii=False), 'ключ нигде не сохранён')
os.remove(os.path.join(L, 'serpapi'))
r = F.run(L, log, jl, js, publish, now=T2 + 90000)
check(asked == [] and r['state'] == 'ok', 'без ключа — не падает, без запросов')
# прежние строки ВИ от файла в состоянии — убираются
store['onl_find.json']['rows']['900000105|ВсеИнструменты'] = {'m': 'x', 'bc': '900000105', 's': 'ВсеИнструменты', 'p': 1, 't': '2099-01-01T00:00+03:00', 'add': 1}
r = F.run(L, log, jl, js, publish, now=T2 + 2 * 90000)
check('900000105|ВсеИнструменты' not in store['onl_find.json']['rows'] and all(x['s'] != 'ВсеИнструменты' for x in FakeGD.puts[-1][1]['rows']), 'старые строки ВИ из состояния и из файла для таблицы убраны')
# ---- 5) нет первой выкладки — ничего не делаем
L2 = tempfile.mkdtemp()
check('ждёт' in F.run(L2, log, lambda n, d: d, js, publish, now=T1)['state'], 'без onl_last.json и code/online.json — ждёт')
os.makedirs(os.path.join(L2, 'code')); json.dump({'t': '2026-11-19T09:22+03:00', 'arts': [1], 'prices': SP[:2]}, open(os.path.join(L2, 'code', 'online.json'), 'w'))
st2 = {'ozon_data.json': store['ozon_data.json']}; n0 = len(pub)
r = F.run(L2, log, lambda n, d: json.loads(json.dumps(st2[n])) if n in st2 else d, lambda n, v: st2.__setitem__(n, v), publish, now=T0)
check(len(pub) == n0 + 1 and st2['onl_last.json']['ts'] == '2026-11-19T09:22+03:00' and len(pub[-1][1]['prices']) == 5, 'основа — code/online.json (таблица ещё не выкладывалась): цены Ozon сразу на портал')

# ---- 6) 29.11.2026 (агент ceny): комплекты Ozon → цена за штуку
check(F.pack('Офисный стул комплект 4 шт. Самба Фабрикант') == 4 and F.pack('стулья для кухни ОСЛО, комплект 2 шт., велюр') == 2 and
      F.pack('стулья для кухни ОСЛО 1 шт., велюр') == 1 and F.pack('Компьютерное кресло Бун CH') == 1 and F.pack('кресло, нагрузка 120 кг, 1.5 шт') == 1, 'число штук в комплекте — из названия Ozon')
rw3 = {}
oz3 = {'prices': [{'bc': ['900000107'], 'name': 'Офисный стул комплект 4 шт. Самба Фабрикант', 'sku': 5, 'pd': 46000, 'oz': {'p': None}, 'ext': {'p': 11815.15}, 'st': 25}]}
n3 = F.from_ozon({'900000107': {'m': 'Самба BOX4', 'r': 4990}}, oz3, '2026-11-29T21:40+03:00', rw3, 0)
a3, e3 = rw3['900000107|Ozon (наш кабинет ПКС)'], rw3['900000107|Другие площадки — мин. (данные Ozon)']
check(n3 == 2 and a3['p'] == 11500 and a3['n'] == 4 and 'комплект 4 шт: 46000 ₽ за комплект' in a3['how'] and e3['p'] == 2953.79 and a3['av'] == 'остаток 25 шт',
      'Ozon «комплект 4 шт»: 46 000 → 11 500 ₽ за штуку (раньше — «ошибка разбора»), индекс 11 815 → 2 954 ₽')
rw4 = {'900000107|Другие площадки — мин. (данные Ozon)': {'m': 'Самба BOX4', 'bc': '900000107', 's': 'Другие площадки — мин. (данные Ozon)', 'p': 11815.15, 'r': 4990, 'add': 1}}
F.from_ozon({'900000107': {'m': 'Самба BOX4', 'r': 4990}}, oz3, '2026-11-29T22:10+03:00', rw4, 0)
check(rw4['900000107|Другие площадки — мин. (данные Ozon)']['p'] == 2953.79 and 'prev' not in rw4['900000107|Другие площадки — мин. (данные Ozon)'],
      'прежняя цена «за комплект» в состоянии — заменяется сразу, без «скачка» и без prev')
PPR = '<script type="application/ld+json">{"@type":"Product","sku":"900000071","offers":{"@type":"Offer","price":5289}}</script> ...-900000108.html'
check(F.gtin_ok('900000108') and not F.gtin_ok('900000071') and not F.gtin_ok('900000109') and
      F.parse_page(PPR, '900000108') == {'p': 5289, 'how': 'разметка, ШК на странице', 'av': ''}, 'внутренний код магазина в sku (ППР Маркет) — не «другой ШК»: цена берётся')
r = F.run(tempfile.mkdtemp(), log, lambda n, d: (json.loads(json.dumps(BASE)) if n == 'onl_last.json' else d), js, publish, now=T1)
check(r['state'] == 'ok' and 'нет данных Ozon' in r['ozon'], 'нет данных Ozon (ключей нет) — источник пропущен с пометкой, без падения')
print('ALL OK', ok)
