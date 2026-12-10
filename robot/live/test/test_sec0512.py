"""05.12.2026: закрытые поля (SEC_SPLIT) и файлы владельца calls/vpbx — live.publish, sec_split, secsync. Запуск: cd live && python3 test/test_sec0512.py"""
import ast, base64, datetime, hashlib, hmac, json, os, re, secrets, sys, tempfile, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
src = open(os.path.join(HERE, 'live.py'), encoding='utf-8').read(); tree = ast.parse(src)
names = ('is_owner_bin', 'sec_split', 'publish', 'secsync', 'unseal1', 'seal', 'zname')
seg = [ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
for n in tree.body:   # OWNER_BINS, OWNER_BINS += …, SEC_SPLIT
    if isinstance(n, (ast.Assign, ast.AugAssign)):
        t = n.targets[0] if isinstance(n, ast.Assign) else n.target
        if isinstance(t, ast.Name) and t.id in ('OWNER_BINS', 'SEC_SPLIT'): seg.insert(0 if t.id == 'OWNER_BINS' and isinstance(n, ast.Assign) else len(seg), ast.get_source_segment(src, n))
seg.sort(key=lambda s: 0 if s.startswith('OWNER_BINS =') else 1 if s.startswith('OWNER_BINS +=') else 2 if s.startswith('SEC_SPLIT') else 3)
H = tempfile.mkdtemp(); S = os.path.join(H, 'site'); ST = os.path.join(H, 'state'); os.makedirs(os.path.join(S, 'st')); os.makedirs(ST)
KEY, KO = b'k' * 32, b'o' * 32
J = {}
ns = {'os': os, 're': re, 'json': json, 'secrets': secrets, 'base64': base64, 'hmac': hmac, 'hashlib': hashlib, 'SITE': S, 'STATE': ST, 'KEY': KEY, 'KEY_OWNER': KO,
      'ZNAMES': None, 'log': lambda *a: None, 'alert': lambda *a, **k: None, 'zput': lambda n, o: J.setdefault('z', []).append(n),
      '_rd': lambda p: open(p).read(), 'jload': lambda n, d: J.get(n, d), 'jsave': lambda n, v: J.__setitem__(n, v),
      'iso': lambda t: t.strftime('%Y-%m-%dT%H:%M'), 'now': lambda: datetime.datetime(2026, 12, 5, 21, 0)}
exec('\n\n'.join(seg), ns)
rd = lambda n, k: ns['unseal1'](open(os.path.join(S, 'st', n)).read(), k)
# 1) sec_split: поля вынимаются, исходник не меняется, «под-ключ» соблюдается
sales = {'t': '2026-12-05T20:00', 'ops': [{'k': 'msk', 'reports': [{'x': 'отчёт MAX'}], 'mail': [{'t': '1', 's': 'тема', 'x': 'текст', 'a': [], 'fr': 'f'}]}]}
pub, ov = ns['sec_split'](sales, *ns['SEC_SPLIT']['sales.bin'])
assert pub['ops'][0]['reports'][0]['x'] == 'отчёт MAX', 'отчёты MAX — открыты'
assert pub['ops'][0]['mail'][0] == {'t': '1', 'fr': 'f'} and sales['ops'][0]['mail'][0]['x'] == 'текст'
assert sorted(p[0][-1] for p in ov) == ['a', 's', 'x'] and ov[0][0][:4] == ['ops', 0, 'mail', 0]
# 2) publish: общий файл ключом сайта без полей + _sk, файл владельца с теми же _sk и полями
assert ns['publish']('sales.bin', sales)
P, K = rd('sales.bin', KEY), rd('sales_k.bin', KO)
assert 'x' not in P['ops'][0]['mail'][0] and P['_sk'] == K['_sk'] and K['of'] == 'sales.bin' and K['n'] == 3
assert rd('sales_k.bin', KEY) is None, 'файл владельца ключом сайта не открывается'
assert J['z'] == ['sales.bin'], 'сжатая копия — только общего'
# доливка как на странице: путь → значение
for p, v in K['ov']:
    o = P
    for k in p[:-1]: o = o[k]
    o[p[-1]] = v
P.pop('_sk'); assert P == sales
# 3) oz/recl: цены и суммы — везде, остатки и количество остаются
oz = {'t': 'x', 'prices': [{'sku': 1, 'p': 100, 'pd': 90, 'com': {'a': 1}, 'st': 5}], 'stocks': [{'fbs': {'present': 3}}], 'postings': [{'products': [{'price': '10', 'quantity': 1}]}]}
pub, ov = ns['sec_split'](oz, *ns['SEC_SPLIT']['oz.bin'])
assert pub['prices'][0] == {'sku': 1, 'st': 5} and pub['stocks'] == oz['stocks'] and pub['postings'][0]['products'][0] == {'quantity': 1}
rc = {'open': {'sum': 5, 'n': 2, 'docs': [{'no': '1', 'sum': 3, 'l': [{'sum': 1, 'q': 2}]}]}}
pub, ov = ns['sec_split'](rc, *ns['SEC_SPLIT']['recl.bin']); assert pub == {'open': {'n': 2, 'docs': [{'no': '1', 'l': [{'q': 2}]}]}} and len(ov) == 3
# 4) calls.bin — целиком ключом владельца, без сжатой копии
J['z'] = []; ns['publish']('calls.bin', {'calls': [{'o': '79000000000'}]})
assert rd('calls.bin', KEY) is None and rd('calls.bin', KO)['calls'][0]['o'] == '79000000000' and J['z'] == []
# 5) secsync: старые файлы (ключ сайта, с полями) → по новым правилам, один раз
open(os.path.join(S, 'st', 'vpbx.bin'), 'w').write(ns['seal']({'calls': [1]}, KEY))
open(os.path.join(S, 'st', 'recl.bin'), 'w').write(ns['seal'](rc, KEY))
os.remove(os.path.join(S, 'st', 'calls.bin'))   # нет файла — просто отметка
n = ns['secsync']()
assert n == 2, n   # vpbx и recl переписаны; sales уже с _sk — без перезаписи; calls, oz, ozd — нет файлов
assert rd('vpbx.bin', KEY) is None and rd('vpbx.bin', KO) == {'calls': [1]}
assert 'sum' not in rd('recl.bin', KEY)['open'] and rd('recl_k.bin', KO)['n'] == 3
assert set(J['secsync.json']) == {'calls.bin', 'vpbx.bin', 'oz.bin', 'ozd.bin', 'recl.bin', 'sales.bin'}
assert ns['secsync']() == 0
# 6) нет ключа владельца — общий файл всё равно без полей, файл владельца не пишется
ns['KEY_OWNER'] = None; os.remove(os.path.join(S, 'st', 'recl_k.bin'))
ns['publish']('recl.bin', rc); assert 'sum' not in rd('recl.bin', KEY)['open'] and not os.path.exists(os.path.join(S, 'st', 'recl_k.bin'))
assert ns['is_owner_bin']('oz_k.bin') and ns['is_owner_bin']('calls.bin') and not ns['is_owner_bin']('oz.bin')
print('  ✓ sec_split, publish (общий + _k), calls/vpbx владельца, secsync, без ключа владельца\nALL OK')
