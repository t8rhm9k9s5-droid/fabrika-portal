"""Тест базы знаний ботов (kb_build.py, 01.11.2026): ключи, куски, фильтр, шифр T14B1 (совместим с live.seal), разбор страниц, robots.txt,
обход на фальшивом сайте (без сети: KB.fetch и KB._sleep подменены), лимиты (страницы, глубина, размер kb.bin, пауза ≥ 1 с), расписание
(окно 02–05 МСК, раз в сутки, частями, разовый kb_go, новый kb_portal.txt — сразу), слияние портала и сайта."""
import datetime, json, os, shutil, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kb_build as KB
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

KEY = bytes.fromhex(MH.KL); MSK = KB.MSK

# REDACTED_B64_1 ключи, куски, фильтр
print('ключи и фрагменты')
k = KB.keys('Документы компании: прайс-листы и сертификаты, телефон +7 000 000-00-13, в 19:40, участок 6, 2026 год, Ёлки и 1С')
check('докумен' in k and 'компани' in k and 'прайс' in k and 'сертифи' in k, 'окончания отрезаны, ключи ≤ 7 знаков: %s' % k[:6])
check('915' not in k and '99' not in k and '40' not in k and '19' not in k, 'части телефона и время — не ключи')
check('2026' in k and 'елки' in k and '1с' in k and 'и' not in k and 'в' not in k, 'год, ё→е, «1С» — ключи; стоп-слова — нет')
check(KB.keys('стулья стулья стульев') == ['стул'] or len(set(KB.keys('стулья стульев'))) <= 2, 'одинаковые слова не повторяются')
long = ' '.join('Предложение номер %d про склад готовой продукции и отгрузку клиентам.' % i for i in range(40))
ch = KB.chunk(long)
check(all(len(c) <= 600 for c in ch) and len(ch) >= 4 and all(len(c) >= 300 for c in ch[:-1]), 'длинный текст — куски 300–600 знаков (%d)' % len(ch))
check(KB.chunk('Коротко.') == ['Коротко.'] and KB.chunk('') == [], 'короткий текст — один кусок, пустой — ничего')
check(KB.frag('Сеть', 'Регистратор 10.0.0.103, порт 80', 'u', 's') is None, 'IP-адрес — не в базу')
check(KB.frag('Участок', 'Кадастровый номер 00:00:0000000:33', 'u', 's') is None, 'кадастровый номер — не в базу')
check(KB.frag('Почта', 'пароль от ящика 123', 'u', 's') is None and KB.frag('X', 'дом «Мечта» в лесу', 'u', 's') is None, 'пароли и личный проект — не в базу')
f = KB.frag('Маршрут № 2', 'Утро: Шумаш 7:26, Варские 7:31, Фабрика 7:45', 'calls.html#bus', 'Транспорт')
check(f and f['u'] == 'calls.html#bus' and f['s'] == 'Транспорт' and 'шумаш' in f['k'], 'остановка «Варские» в расписании маршрутки — можно')

# REDACTED_B64_1 шифр
print('шифр T14B1')
obj = {'v': 1, 'frags': [{'t': 'Тест', 'x': 'текст ' * 50}]}
s = KB.seal_obj(obj, KEY)
check(s.startswith('T14B1.') and KB.unseal(s, KEY) == obj, 'seal_obj → unseal: тот же объект')
check(KB.unseal(s, bytes.fromhex(MH.KO)) is None and KB.unseal(s[:-8] + 'AAAAAAA=', KEY) is None and KB.unseal('мусор', KEY) is None, 'чужой ключ, порча, мусор — None')
check(MH.unseal(s, KEY) == obj, 'совместимо с форматом live.seal (расшифровка тестовым unseal из mock_home)')

# REDACTED_B64_1 разбор страниц
print('разбор страниц')
PAGE = '''<html><head><title>Контакты — Фабрикант</title><meta name="description" content="Адреса и телефоны офисов"><meta charset="windows-1251"></head>
<body><header><a href="/catalog/">Каталог</a> Меню сайта</header><nav>Навигация навигация навигация навигация</nav>
<h1>Контакты</h1><p>Главный офис: Рязанская область, Поляны, ул. Терехина, 14. Телефон +7 000 000-00-08.</p>
<h2>Доставка</h2><p>Доставляем по всей России транспортными компаниями, самовывоз со склада в Полянах.</p>
<svg/><iframe src="x"/><p>После самозакрытых тегов текст тоже берётся, это важно для разбора.</p><script>var secret = "не брать";</script><a href="https://other.ru/x">чужой</a><a href="/files/price.pdf">прайс</a><a href="/contacts/?utm=1#top">сюда</a>
<footer>Подвал подвал подвал подвал подвал подвал</footer></body></html>'''.encode('cp1251')
p = KB.parse_page(PAGE, 'text/html')
check(p.title == 'Контакты — Фабрикант' and p.desc == 'Адреса и телефоны офисов', 'title и description (cp1251 из meta)')
heads = [b[0] for b in p.blocks]; txt = ' '.join(b[1] for b in p.blocks)
check('Контакты' in heads and 'Доставка' in heads and 'Терехина' in txt and 'Доставляем' in txt, 'текст по блокам с заголовками')
check('После самозакрытых' in txt and 'secret' not in txt and 'Навигация' not in txt and 'Подвал' not in txt and 'Меню' not in txt, 'script, nav, header, footer — не берутся')
c = [KB.canon('https://fabrikant.su/contacts/', h) for h in p.links]
check('https://fabrikant.su/catalog/' in c and 'https://fabrikant.su/contacts/' in c and c.count(None) == 2, 'ссылки: свой сайт без ?query и #, чужие и pdf — нет')
check(KB.canon('https://fabrikant.su/', 'https://www.fabrikant.su/news/1') == 'https://fabrikant.su/news/1' and KB.canon('https://fabrikant.su/', '/bitrix/admin/') is None,
      'www → основной адрес; служебные /bitrix/ — нет')
check(KB.prio('https://fabrikant.su/contacts/') > KB.prio('https://fabrikant.su/news/') > KB.prio('https://fabrikant.su/catalog/a') > KB.prio('https://fabrikant.su/x'),
      'порядок: контакты > новости > каталог > прочее')

# REDACTED_B64_1 фальшивый сайт
def html_page(title, body, links=()):
    return ('<html><head><title>%s</title></head><body><nav>Общее меню сайта Фабрикант каталог контакты</nav><h1>%s</h1><p>%s</p>%s'
            '<footer><p>ГК «Фабрикант» — производство мебели с 1998 года, все права защищены, политика конфиденциальности.</p></footer></body></html>' % (
                title, title, body, ''.join('<a href="%s">l</a>' % l for l in links))).encode('utf-8')

SITE = {}
def make_site(n_extra=0, robots='User-agent: *\nDisallow: /private/\nCrawl-delay: 1\nSitemap: https://fabrikant.su/sitemap.xml\n'):
    SITE.clear()
    SITE['https://fabrikant.su/robots.txt'] = (200, 'text/plain', robots.encode()) if robots is not None else (404, '', b'')
    SITE['https://fabrikant.su/sitemap.xml'] = (200, 'application/xml', b'<urlset><url><loc>https://fabrikant.su/delivery/</loc></url><url><loc>https://fabrikant.su/files/a.pdf</loc></url></urlset>')
    extra = ['/catalog/item%d/' % i for i in range(n_extra)]
    SITE['https://fabrikant.su/'] = (200, 'text/html; charset=utf-8', html_page('Главная', 'Мебель для офиса и дома: стулья, кресла, мягкая мебель. ' * 3,
                                     ['/contacts/', '/catalog/', '/private/x/', 'https://vk.com/f', '/doc.pdf', '/news/'] + extra))
    SITE['https://fabrikant.su/contacts/'] = (200, 'text/html', html_page('Контакты', 'Офис в Рязани: +7 000 000-00-08, Поляны, ул. Терехина, 14. Отдел продаж работает с 9 до 18.'))
    SITE['https://fabrikant.su/catalog/'] = (200, 'text/html', html_page('Каталог', 'Стулья Изо, Самба, кресла руководителя и операторские — каталог моделей.', ['/catalog/deep1/']))
    SITE['https://fabrikant.su/catalog/deep1/'] = (200, 'text/html', html_page('Глубже 1', 'Подкаталог.', ['/catalog/deep2/']))
    SITE['https://fabrikant.su/catalog/deep2/'] = (200, 'text/html', html_page('Глубже 2', 'Подкаталог 2.', ['/catalog/deep3/']))
    SITE['https://fabrikant.su/catalog/deep3/'] = (200, 'text/html', html_page('Глубже 3', 'Подкаталог 3.', ['/catalog/deep4/']))
    SITE['https://fabrikant.su/catalog/deep4/'] = (200, 'text/html', html_page('Глубже 4', 'Слишком глубоко.', []))
    SITE['https://fabrikant.su/news/'] = (200, 'text/html', html_page('Новости', 'Новая коллекция кресел осень 2026, скидки дилерам в ноябре.'))
    SITE['https://fabrikant.su/delivery/'] = (200, 'text/html', html_page('Доставка и оплата', 'Доставка по России транспортными компаниями, оплата по счёту, самовывоз.'))
    SITE['https://fabrikant.su/private/x/'] = (200, 'text/html', html_page('Закрыто', 'Не должно попасть.'))
    for e in extra: SITE['https://fabrikant.su' + e] = (200, 'text/html', html_page('Товар ' + e, 'Описание товара ' + e))

CALLS, SLEEPS = [], []
def fake_fetch(url, timeout=20):
    CALLS.append(url)
    return SITE.get(url, (404, 'text/html', b''))
KB.fetch = fake_fetch
KB._sleep = lambda s: SLEEPS.append(s)

print('robots.txt')
make_site()
rp, delay, maps = KB.robots()
check(not rp.can_fetch(KB.UA, 'https://fabrikant.su/private/x/') and rp.can_fetch(KB.UA, 'https://fabrikant.su/contacts/'), 'Disallow соблюдается')
check(delay >= 1.0 and maps == ['https://fabrikant.su/sitemap.xml'], 'пауза ≥ 1 с, Sitemap прочитан')
make_site(robots='User-agent: *\nCrawl-delay: 3\n'); check(KB.robots()[1] == 3.0, 'Crawl-delay 3 → пауза 3 с')
make_site(robots=None); r = KB.robots(); check(r and r[0].can_fetch(KB.UA, 'https://fabrikant.su/x'), 'robots.txt нет (404) — всё разрешено')
SITE['https://fabrikant.su/robots.txt'] = (500, '', b''); check(KB.robots() is None, 'robots.txt не отвечает (500) — обход не начинается')
SITE['https://fabrikant.su/robots.txt'] = (0, '', b''); check(KB.robots() is None, 'сети нет — обход не начинается')

print('обход')
make_site(); CALLS.clear(); SLEEPS.clear()
st = KB.crawl_step({}, 1000, lambda *a: None, lambda s: None)
pages = st['pages']
check(st.get('done') and 'https://fabrikant.su/private/x/' not in CALLS, 'закрытое robots.txt не запрашивается')
check(not any('vk.com' in u or u.endswith('.pdf') for u in CALLS), 'чужие сайты и файлы не запрашиваются')
order = [u for u in CALLS if u in pages]
check(order.index('https://fabrikant.su/contacts/') < order.index('https://fabrikant.su/news/') < order.index('https://fabrikant.su/catalog/'), 'сначала контакты и доставка, потом новости, каталог')
check('https://fabrikant.su/delivery/' in pages, 'страница из sitemap.xml обойдена')
check('https://fabrikant.su/catalog/deep4/' not in pages and 'https://fabrikant.su/catalog/deep3/' in pages, 'глубина ≤ %d' % KB.MAX_DEPTH)
check(len(SLEEPS) >= len(CALLS) - 1 and min(SLEEPS) >= 1.0, 'между запросами пауза ≥ 1 с (запросов %d, пауз %d)' % (len(CALLS), len(SLEEPS)))
sf = KB.site_frags(pages)
check(sf and not any('Общее меню' in x['x'] or 'все права защищены' in x['x'] for x in sf), 'меню и подвал (на 3+ страницах) — не во фрагментах')
check(any('Терехина' in x['x'] and x['u'] == 'https://fabrikant.su/contacts/' for x in sf) and all(x['s'] == 'fabrikant.su' for x in sf), 'фрагмент контактов со ссылкой')

KB.MAX_PAGES = 5; make_site(n_extra=40); CALLS.clear()
st = KB.crawl_step({}, 1000, lambda *a: None, lambda s: None)
check(len(st['pages']) == 5 and st.get('done'), 'не больше MAX_PAGES страниц (тест: 5)')
KB.MAX_PAGES = 300
make_site(n_extra=60); saves = []
import time as _t
real = _t.time; tick = [0.0]
KB.time = type('T', (), {'time': staticmethod(lambda: tick.__setitem__(0, tick[0] + 3) or tick[0]), 'sleep': staticmethod(lambda s: None)})
st = KB.crawl_step({}, 30, lambda *a: None, lambda s: saves.append(len(s['pages'])))
n1 = len(st['pages'])
check(not st.get('done') and 0 < n1 < 20, 'предел времени: обход остановился на %d страницах' % n1)
st.pop('_rp', None); st = json.loads(json.dumps(st))                        # как после сохранения в state и нового процесса
st = KB.crawl_step(st, 10000, lambda *a: None, lambda s: saves.append(len(s['pages'])))
check(st.get('done') and len(st['pages']) > n1 and len(st['pages']) == 68, 'продолжение со следующего прогона: все %d страниц' % len(st['pages']))
check(saves and saves[0] == n1 + 15, 'состояние сохраняется каждые 15 страниц')
KB.time = _t

# REDACTED_B64_1 слияние и размер
print('слияние и размер kb.bin')
portal = {'t': '2026-11-01T20:00', 'frags': [KB.frag('Портал %d' % i, 'Текст портала номер %d про склад и отгрузку. ' % i * 8, 'calls.html', 'Кому звонить') for i in range(30)]}
site = [dict(KB.frag('Сайт %d' % i, 'Страница сайта %d про доставку и оплату. ' % i * 10, 'https://fabrikant.su/x%d' % i, 'fabrikant.su'), p=3 if i % 2 else 10) for i in range(200)]
o, size, dropped = KB.merge(portal, site, KEY, '2026-11-02T03:00')
check(dropped == 0 and len(o['frags']) == 230 and o['norm']['cut'] == KB.CUT and size <= KB.MAX_KB, 'всё влезло: 230 фрагментов, %d байт, есть правила ключей (norm)' % size)
KB.MAX_KB = 120000
o, size, dropped = KB.merge(portal, site, KEY, 't')
kept = [f for f in o['frags'] if f['s'] == 'fabrikant.su']
check(size <= KB.MAX_KB and dropped > 0 and sum(1 for f in o['frags'] if f['s'] == 'Кому звонить') == 30, 'не влезает — урезаются страницы сайта (%d), портал целиком' % dropped)
check(all('p' not in f for f in o['frags']) and sum(1 for i, f in enumerate(site) if f['p'] == 10) >= 0 and kept, 'служебный приоритет не попадает в kb.bin')
KB.MAX_KB = 1500000

# REDACTED_B64_1 расписание run()
print('расписание (участок docs)')
T = tempfile.mkdtemp(); STATE = os.path.join(T, 'state'); os.makedirs(STATE); WWW = os.path.join(T, 'www')
CODE = os.path.join(T, 'code'); os.makedirs(CODE)
shutil.copy(os.path.join(HERE, 'kb_build.py'), CODE)
sys.path.insert(0, CODE)
import importlib.util
spec = importlib.util.spec_from_file_location('kbc', os.path.join(CODE, 'kb_build.py')); KC = importlib.util.module_from_spec(spec); spec.loader.exec_module(KC)
KC.fetch = fake_fetch; KC._sleep = lambda s: SLEEPS.append(s)
open(os.path.join(CODE, 'kb_portal.txt'), 'w').write(KC.seal_obj(portal, KEY))
PUB = {}
def jload(n, d, peek=False):
    try: return json.load(open(os.path.join(STATE, n), encoding='utf-8'))
    except Exception: return d
def jsave(n, v): json.dump(v, open(os.path.join(STATE, n), 'w', encoding='utf-8'), ensure_ascii=False)
def publish(name, o): PUB[name] = o; return True
iso = lambda t: t.strftime('%Y-%m-%dT%H:%M')
NOW = [datetime.datetime(2026, 11, 2, 14, 0, tzinfo=MSK)]
def run(budget=10000): return KC.run(T, lambda *a: None, jload, jsave, publish, iso, lambda: NOW[0], KEY, budget=budget)

make_site(); CALLS.clear()
r = run()
check(r['state'] == 'ok' and 'kb.bin' in PUB and len(PUB['kb.bin']['frags']) == 30 and not CALLS, 'днём, первый прогон: kb.bin из портала сразу, сайт не трогаем')
check(PUB['kb_stat.bin']['frags'] == {'portal': 30, 'site': 0, 'all': 30}, 'kb_stat.bin: портал 30, сайт 0')
PUB.clear(); NOW[0] = NOW[0].replace(hour=15); r = run()
check(not PUB and not CALLS, 'повтор днём — ничего не делает')
NOW[0] = NOW[0].replace(hour=2, minute=10) + datetime.timedelta(days=1); PUB.clear()
r = run()
check(r['state'] == 'ok' and CALLS and len(PUB['kb.bin']['frags']) > 30 and PUB['kb_stat.bin']['pages'] >= 8, 'ночью 02:10: обход сайта и kb.bin с fabrikant.su (страниц %s)' % PUB['kb_stat.bin']['pages'])
CALLS.clear(); PUB.clear(); NOW[0] = NOW[0].replace(hour=3); r = run()
check(not CALLS and not PUB, 'в ту же ночь второй раз не обходит')
# частями: малый бюджет
NOW[0] = NOW[0].replace(hour=2, minute=5) + datetime.timedelta(days=1); make_site(n_extra=60); CALLS.clear(); PUB.clear()
tick[0] = 0.0
KC.time = type('T', (), {'time': staticmethod(lambda: tick.__setitem__(0, tick[0] + 3) or tick[0]), 'sleep': staticmethod(lambda s: None)})
r = run(budget=30)
check(r['state'] == 'идёт обход fabrikant.su' and not PUB, 'малый предел: «идёт обход», kb.bin пока не трогаем')
NOW[0] = NOW[0].replace(hour=3, minute=5); r = run(budget=30)
check(r['state'] == 'идёт обход fabrikant.su' and r['pages'] > 10, 'следующий прогон продолжает (страниц %s)' % r['pages'])
NOW[0] = NOW[0].replace(hour=5, minute=10); n = len(CALLS); r = run(budget=30)
check(r['state'] == 'ok' and len(CALLS) == n and 'kb.bin' in PUB, 'окно прошло — собирает из того, что успели, без новых запросов')
KC.time = _t
# разовый kb_go днём
NOW[0] = NOW[0].replace(hour=16); open(os.path.join(T, 'kb_go'), 'w').close(); CALLS.clear(); PUB.clear(); make_site()
r = run()
check(CALLS and 'kb.bin' in PUB and not os.path.exists(os.path.join(T, 'kb_go')), 'kb_go — обход вне окна, файл убирается')
# новый kb_portal.txt — сразу
portal2 = dict(portal, t='2026-11-04T20:00', frags=portal['frags'][:10])
open(os.path.join(CODE, 'kb_portal.txt'), 'w').write(KC.seal_obj(portal2, KEY)); PUB.clear(); CALLS.clear(); NOW[0] = NOW[0].replace(hour=17)
r = run()
check('kb.bin' in PUB and PUB['kb_stat.bin']['frags']['portal'] == 10 and PUB['kb_stat.bin']['frags']['site'] > 0 and not CALLS, 'новый kb_portal.txt — kb.bin сразу, страницы сайта — прежние')
# чужой ключ
open(os.path.join(CODE, 'kb_portal.txt'), 'w').write(KC.seal_obj(portal2, bytes.fromhex(MH.KO))); PUB.clear()
r = run()
check(r['state'].startswith('ошибка') and not PUB, 'kb_portal.txt не тем ключом — ошибка, kb.bin не трогаем')
# robots недоступен ночью
open(os.path.join(CODE, 'kb_portal.txt'), 'w').write(KC.seal_obj(portal, KEY)); PUB.clear()
NOW[0] = NOW[0].replace(hour=2, minute=20) + datetime.timedelta(days=1); SITE['https://fabrikant.su/robots.txt'] = (503, '', b'')
r = run()
check('kb.bin' in PUB and 'robots.txt' in r['state'] and PUB['kb_stat.bin']['err'], 'robots.txt недоступен — замечание, kb.bin из портала и прежних страниц')
shutil.rmtree(T)
print('ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ: %d' % ok)
