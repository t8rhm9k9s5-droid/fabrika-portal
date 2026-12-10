"""05.12.2026: live.disk_guard/emergency_free и deploy.space_ok — робот не встаёт при полной квоте. Запуск: cd live && python3 test/test_guard0512.py"""
import ast, datetime, errno, os, sys, tempfile, time, builtins
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
src = open(os.path.join(HERE, 'live.py'), encoding='utf-8').read(); tree = ast.parse(src)
code = '\n'.join(ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('emergency_free', 'disk_guard'))
H = tempfile.mkdtemp(); L = os.path.join(H, 'L'); S = os.path.join(H, 'site')
ns = {'os': os, 'time': time, 'DISK_ERR': (28, 122), 'L': L, 'STATE': os.path.join(L, 'state'), 'CODE': os.path.join(L, 'code'), 'SITE': S,
      'LOGD': os.path.join(L, 'log'), 'now': lambda: datetime.datetime(2026, 12, 5, 16, 5), 'sent': []}
ns['log'] = lambda *a: None; ns['max_send'] = lambda t: ns['sent'].append(t)
exec(code, ns)
for d in ('state', 'code', 'log', 'inbox', 'inbox_up', 'deploy_bak/a', 'deploy_bak/b'): os.makedirs(os.path.join(L, d), exist_ok=True)
for d in ('st/f', 'st/z', 'b'): os.makedirs(os.path.join(S, d), exist_ok=True)
old = time.time() - 8 * 3600
def mk(p, n=1000, age=old):
    open(p, 'wb').write(b'x' * n); os.utime(p, (age, age))
mk(os.path.join(L, 'inbox', 'x.pkg'), 5000); mk(os.path.join(L, 'inbox', 'new.pkg'), 10, time.time())
mk(os.path.join(L, 'state', 'a.json.1.tmp')); mk(os.path.join(L, 'state', 'keep.json'))
mk(os.path.join(S, 'st', 'f', 'q.bin.5.tmp')); mk(os.path.join(S, 'st', 'f', 'aaaaaaaaaaaaaaaa.bin'))
mk(os.path.join(L, 'log', 'live.log.1')); mk(os.path.join(L, 'log', 'live.log'))
os.utime(os.path.join(L, 'deploy_bak', 'a'), (old, old))
fr = ns['emergency_free']()
left = lambda *p: os.path.exists(os.path.join(*p))
assert not left(L, 'inbox', 'x.pkg') and left(L, 'inbox', 'new.pkg'), 'старый пакет — удалить, свежий — оставить'
assert not left(L, 'state', 'a.json.1.tmp') and left(L, 'state', 'keep.json')
assert not left(S, 'st', 'f', 'q.bin.5.tmp') and left(S, 'st', 'f', 'aaaaaaaaaaaaaaaa.bin'), 'живые st/f не трогать'
assert not left(L, 'log', 'live.log.1') and left(L, 'log', 'live.log')
assert not left(L, 'deploy_bak', 'a') and left(L, 'deploy_bak', 'b'), 'копия отката — оставить последнюю'
assert fr >= 5000, fr
# disk_guard: место есть — ничего
assert ns['disk_guard']() is None and not ns['sent']
# полная квота: первая запись падает EDQUOT
real = builtins.open; calls = {'n': 0}
def fake(p, *a, **k):
    if str(p).endswith('.wprobe') and calls['n'] == 0:
        calls['n'] += 1; raise OSError(errno.EDQUOT, 'Disk quota exceeded')
    return real(p, *a, **k)
ns['open'] = fake
t = ns['disk_guard'](); assert t and 'работаю дальше' in t and len(ns['sent']) == 1, (t, ns['sent'])
ns['now'] = lambda: datetime.datetime(2026, 12, 5, 16, 25); calls['n'] = 0; ns['sent'].clear(); ns['disk_guard']()
assert not ns['sent'], 'тревога — не чаще раза в час'
# deploy.space_ok
import deploy as DP
ok, mb = DP.space_ok(L, 5 << 20); assert ok and mb == 5 and not left(L, 'state', '.space_probe')
print('  ✓ аварийная очистка, проба записи, тревога раз в час, проба места перед установкой\nALL OK')
