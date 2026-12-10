"""Тест srv_copy.py + drive_put.py (28.11.2026, задача №96; перенесён из агента bezopasnost2): задание «make": "srv_copy"» на временном
«хостинге». Копия — только .htaccess/.user.ini/*.php сайта, без ссылок, каталогов блобов, глубины > 4 и файлов > 1 МБ; ~/.fabrika_live
(cfg.json, ключи) не попадает; из ~/.fabrika_stat — только csp_sum.json; файл — T14B2 ключом владельца (тем же форматом, что live.seal2);
задание — один раз; без k_owner.txt ничего не пишется; прежние задания drive_put работают как раньше. Диск 1c@ — заглушка, сети нет."""
import ast, base64, hashlib, hmac, json, os, secrets, shutil, sys, tempfile, types, zlib
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)

for f in ('srv_copy.py', 'drive_put.py'):
    with open(os.path.join(HERE, f), encoding='utf-8') as fh: ast.parse(fh.read(), feature_version=(3, 6))   # novermin — тест идёт в контейнере (Python 3.8+), код робота — 3.6
print('  ✓ srv_copy.py, drive_put.py: синтаксис Python 3.6')


def unseal2(text, key):                                  # как fabrika/work/agents/bezopasnost2/tools/srv_copy_open.py
    if not text.startswith('T14B2.'): raise ValueError('не T14B2')
    b = base64.b64decode(text[6:]); nonce, tag, ct = b[:16], b[16:48], b[48:]
    ke = hmac.new(key, b't14-enc', hashlib.sha256).digest(); km = hmac.new(key, b't14-mac', hashlib.sha256).digest()
    if not hmac.compare_digest(tag, hmac.new(km, nonce + ct, hashlib.sha256).digest()): raise ValueError('подпись не сходится')
    ks = b''.join(hmac.new(ke, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((len(ct) + 31) // 32))[:len(ct)]
    raw = (int.from_bytes(ct, 'big') ^ int.from_bytes(ks, 'big')).to_bytes(len(ct), 'big') if ct else b''
    return json.loads(zlib.decompress(raw).decode('utf-8'))


T = tempfile.mkdtemp(); HOME = os.path.join(T, 'u'); L = os.path.join(HOME, '.fabrika_live'); CODE = os.path.join(L, 'code')
SITE = os.path.join(HOME, 'www', 'techfabrikant.ru'); KEY = secrets.token_bytes(32); CFG_SECRET = 'cfgsecret' + secrets.token_hex(16)


def put(p, b):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'wb') as fh: fh.write(b if isinstance(b, bytes) else b.encode())


put(os.path.join(CODE, 'k_owner.txt'), KEY.hex() + '\n'); put(os.path.join(L, 'cfg.json'), '{"k_live": "%s"}' % CFG_SECRET)
for r, b in {'.htaccess': 'Header always set Content-Security-Policy-Report-Only "x"\n', 'st/.htaccess': 'Deny from all\n', 'st/csp.php': '<?php echo 1;',
             'max/lib.php': '<?php // lib', 'max/.htaccess': 'Options -Indexes', 'wx/f.php': '<?php', '.user.ini': 'display_errors=0',
             'b/evil.php': '<?php blob', 'st/f/a.php': '<?php f', 'a/b/c/d/e/deep.php': '<?php deep', 'index.html': '<html>', 'st/ls.bin': 'T14B1.x'}.items():
    put(os.path.join(SITE, r), b)
put(os.path.join(SITE, 'big.php'), b'<?php ' + b'x' * (1024 * 1024 + 10))
os.symlink(os.path.join(L, 'cfg.json'), os.path.join(SITE, 'link.php'))
put(os.path.join(SITE, 'st/exp_old.bin'), 'T14B1.old')
put(os.path.join(HOME, '.fabrika_stat', 'csp_sum.json'), '{"rows": []}'); put(os.path.join(HOME, '.fabrika_stat', 'ip.salt'), 'SALT' + secrets.token_hex(8))
jobs = [{"id": "old-1", "src": "st/exp_old.bin", "name": "exp_old.bin", "sub": "Выгрузки"},
        {"id": "srv-t", "make": "srv_copy", "src": "st/exp_srv-t.bin", "name": "exp_srv-t.bin", "sub": "Выгрузки", "stat": ["csp_sum.json", "ip.salt", "../.fabrika_live/cfg.json"]}]
put(os.path.join(CODE, 'drive_put.json'), json.dumps(jobs))
sent = []
sys.modules['gdrive_1c'] = types.SimpleNamespace(put_file=lambda L_, name, data, mime, sub: (sent.append((name, data, sub)), {'ok': True, 'id': 'd%d' % len(sent)})[1])
import drive_put as DP, srv_copy as SC
DP.HERE = CODE
STATE = {}
jload = lambda n, d: json.loads(json.dumps(STATE.get(n, d))); jsave = lambda n, v: STATE.__setitem__(n, v)
r = DP.run(L, SITE, lambda *a: None, jload, jsave)
assert r['sent'] == 2 and not r['err'], r; print('  ✓ оба задания выполнены (прежнее и новое «make»)')
assert [x[0] for x in sent] == ['exp_old.bin', 'exp_srv-t.bin'] and all(x[2] == 'Выгрузки' for x in sent), sent; print('  ✓ на Диск 1c@ ушли exp_old.bin и exp_srv-t.bin в «Выгрузки»')
exp = sent[1][1].decode()                                    # 10.12.2026 ревью P4-45: копия не в веб-папке, после отправки убрана с хостинга
assert not os.path.exists(os.path.join(SITE, 'st/exp_srv-t.bin')) and not os.path.exists(SC.out_path(L, 'st/exp_srv-t.bin')); print('  ✓ копии нет ни в веб-папке, ни (после отправки) на хостинге')
assert exp.startswith('T14B2.') and '<?php' not in exp and 'Header' not in exp; print('  ✓ копия — шифротекст T14B2, открытого текста нет')
assert sent[1][1].decode() == exp; print('  ✓ на Диск ушёл тот же шифротекст')
obj = unseal2(exp, KEY); got = set(obj['files'])
assert got == {'.htaccess', '.user.ini', 'st/.htaccess', 'st/csp.php', 'max/lib.php', 'max/.htaccess', 'wx/f.php'}, sorted(got); print('  ✓ в копии ровно серверные файлы сайта')
assert not got & {'link.php', 'b/evil.php', 'st/f/a.php', 'a/b/c/d/e/deep.php', 'big.php'}; print('  ✓ нет: ссылки, блобов b/, st/f/, глубже 4, больше 1 МБ')
assert base64.b64decode(obj['files']['st/csp.php']['b64']) == b'<?php echo 1;'; print('  ✓ содержимое файла открывается ключом владельца')
whole = json.dumps(obj)
assert CFG_SECRET not in whole and 'SALT' not in whole; print('  ✓ cfg.json робота и ip.salt в копию не попали')
assert set(obj['stat']) == {'csp_sum.json'}; print('  ✓ из ~/.fabrika_stat — только csp_sum.json')
assert 'index.html' in obj['root'] and 'st/' in obj['root']; print('  ✓ имена корня сайта записаны')
try: unseal2(exp, secrets.token_bytes(32)); raise AssertionError('чужой ключ открыл копию')
except ValueError: print('  ✓ чужой ключ — отказ (подпись не сходится)')
with open(os.path.join(HERE, 'live.py'), encoding='utf-8') as fh: src = fh.read()
ns = {}; exec(compile(ast.Module(body=[n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'seal2'], type_ignores=[]), 'live.py', 'exec'),
              {'zlib': zlib, 'json': json, 'hmac': hmac, 'hashlib': hashlib, 'secrets': secrets, 'base64': base64, 'KEY': KEY}, ns)
assert unseal2(ns['seal2']({'a': 1}, KEY), KEY) == {'a': 1} and unseal2(SC.seal2({'a': 1}, KEY), KEY) == {'a': 1}; print('  ✓ srv_copy.seal2 — тот же формат, что live.seal2')
sent.clear(); r = DP.run(L, SITE, lambda *a: None, jload, jsave)
assert r.get('sent', 0) == 0 and not sent; print('  ✓ второй прогон — задания не повторяются')
os.remove(os.path.join(CODE, 'k_owner.txt')); STATE.clear(); sent.clear()
r = DP.run(L, SITE, lambda *a: None, jload, jsave)
assert not os.path.exists(SC.out_path(L, 'st/exp_srv-t.bin')) and 'k_owner' in (r['err'] or '') and 'srv-t' not in STATE['drive_put.json']['done'], r
print('  ✓ без k_owner.txt — копия не пишется (ключом сайта нельзя), задание остаётся')
assert not SC.make(SITE, L, {"id": "x", "make": "srv_copy", "src": "st/../../etc.bin"})['ok']; print('  ✓ src вне st/exp_*.bin — отказ')
RJ = os.path.join(HERE, 'drive_put.json')               # в макете predeploy_check копируются только *.py — тогда проверка задания пропускается
if os.path.exists(RJ):
    with open(RJ, encoding='utf-8') as fh: real = json.load(fh)
    jb = [j for j in real if j.get('id') == 'srv-2811']
    assert len(jb) == 1 and jb[0].get('tidy') is True and 'make' not in jb[0], jb; print('  ✓ в пакете задание srv-2811: tidy=true, поля make нет (снято 28.11)')
else: print('  · drive_put.json рядом нет (макет) — проверка задания srv-2811 пропущена')
shutil.rmtree(T, ignore_errors=True)
print('ALL OK')
