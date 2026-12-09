# 03.12.2026 (ревью кода п.7, опрос Т. В. «быстрые правки 1–8»): пакет обновления и его подпись — «зашифровал — расшифровал», чужой ключ, испорченный байт.
# Ключи — случайные в тесте, настоящие не читаются. Запуск: python3 -I fabrika/tools/ci/test_crypto.py (из predeploy_check.sh, шаг 7)
import os, secrets, sys
sys.path.insert(0, '/home/claude/app_build'); sys.path.insert(0, '/home/claude/app_build/host/live')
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
name = 'fabrikant-update-20991231-2359.pkg'; st = {}
sig = DP.sig_v2(k1, name, p)
ok(DEP.verify(k1, name, p, sig, st)[0], 'подпись v2: верная принимается')
ok(not DEP.verify(k2, name, p, sig, st)[0], 'подпись v2: чужой ключ — отказ')
q = bytearray(p); q[100] ^= 1
ok(not DEP.verify(k1, name, bytes(q), sig, st)[0], 'подпись v2: испорченный байт — отказ')
ok(not DEP.verify(k1, name.replace('2359', '2358'), p, sig, st)[0], 'подпись v2: другое имя пакета — отказ')
ok(not DEP.verify(k1, name, p, DP.sig_v1(k1, p), st)[0], 'подпись v1 больше не принимается')
sys.exit(1 if bad else 0)
