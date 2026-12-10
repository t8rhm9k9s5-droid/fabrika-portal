# 03.12.2026 (ревью кода п.7, опрос Т. В. «быстрые правки 1–8»): пакет обновления и его подпись — «зашифровал — расшифровал», чужой ключ, испорченный байт.
# Ключи — случайные в тесте, настоящие не читаются. Запуск: python3 -I fabrika/tools/ci/test_crypto.py (из predeploy_check.sh, шаг 7)
import os, secrets, sys, io, zipfile, tempfile
# 10.12.2026 (ревью P4-52): пути — от расположения файла (fabrika/tools/ci → корень), либо FABRIKA_HOME; прежний /home/claude — запасной
_H = os.environ.get('FABRIKA_HOME') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
if not os.path.isdir(os.path.join(_H, 'app_build')): _H = '/home/claude'
sys.path.insert(0, os.path.join(_H, 'app_build')); sys.path.insert(0, os.path.join(_H, 'app_build', 'host', 'live'))
import drive_pack as DP, deploy as DEP
bad = []
def ok(c, t):
    print(('✓ ' if c else '✗ ') + t)
    if not c: bad.append(t)
k1, k2 = secrets.token_bytes(32), secrets.token_bytes(32)
data = os.urandom(5000) + 'Фабрика'.encode()
p = DP.pack(data, k1)
ok(DP.unpack(p, k1) == data, 'пакет: свой ключ — те же байты')
ok(DP.unpack(p, k2) != data, 'пакет: чужой ключ — не расшифровывается')
ok(p[:5] == b'T14Z1' and data not in p, 'пакет: в файле нет открытого текста')
name = 'fabrikant-update-900000102-2359.pkg'; st = {}
sig = DP.sig_v2(k1, name, p)
ok(DEP.verify(k1, name, p, sig, st)[0], 'подпись v2: верная принимается')
ok(not DEP.verify(k2, name, p, sig, st)[0], 'подпись v2: чужой ключ — отказ')
q = bytearray(p); q[100] ^= 1
ok(not DEP.verify(k1, name, bytes(q), sig, st)[0], 'подпись v2: испорченный байт — отказ')
ok(not DEP.verify(k1, name.replace('2359', '2358'), p, sig, st)[0], 'подпись v2: другое имя пакета — отказ')
ok(not DEP.verify(k1, name, p, DP.sig_v1(k1, p), st)[0], 'подпись v1 больше не принимается')
# 10.12.2026 (ревью P4-52): защита от отката и чужие пути в пакете
st_new = {'done': {'fabrikant-update-900000102-2359.pkg': {'files': 3}}}
ok(not DEP.verify(k1, name, p, sig, st_new)[0], 'откат: пакет с той же меткой, что уже установлена, — отказ')
old = 'fabrikant-update-900000102-2358.pkg'
ok(not DEP.verify(k1, old, p, DP.sig_v2(k1, old, p), st_new)[0], 'откат: пакет старее установленного — отказ')
def zbytes(names):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        for n in names: z.writestr(n, 'x')
    return b.getvalue()
for bad_name in ('../evil.php', 'code/../../evil.py', '/etc/passwd', 'code/live/../../x.py'):
    with tempfile.TemporaryDirectory() as L, tempfile.TemporaryDirectory() as site:
        try:
            DEP.install(zbytes([bad_name]), L, site, lambda *a: None, name='fabrikant-update-900000102-2359.pkg', verify_code=False)
            refused = False
        except Exception: refused = True
        ok(refused and not os.path.exists(os.path.join(site, 'evil.php')) and not os.path.exists(os.path.join(L, 'evil.py')), 'чужой путь в пакете (%s) — отказ, файл не создан' % bad_name)
sys.exit(1 if bad else 0)
