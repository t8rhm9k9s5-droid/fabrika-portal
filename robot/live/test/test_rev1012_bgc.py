"""10.12.2026 ревью P4-38: deploy.gc_blobs — повторный вызов с тем же списком не удаляет прежнюю версию; на полном диске удаление идёт.
Запуск: cd live && python3 -I test/test_rev1012_bgc.py"""
import builtins, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deploy as DP
def blobs(tag, n): return ['%s%022x.bin' % (tag, i) for i in range(n)]
L = tempfile.mkdtemp(); S = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'code')); os.makedirs(os.path.join(L, 'state')); B = os.path.join(S, 'b'); os.makedirs(B)
old = time.time() - 10 * 86400
def put(names):
    for x in names:
        p = os.path.join(B, x); open(p, 'w').write('x'); os.utime(p, (old, old))
def keep(names): open(os.path.join(L, 'code', 'b_keep.txt'), 'w').write('\n'.join(names))
v1, v2, v3 = blobs('a1', 1000), blobs('b2', 1000), blobs('c3', 1000)
put(v1); keep(v1); DP.gc_blobs(L, S, lambda *a: None)
put(v2); keep(v2); DP.gc_blobs(L, S, lambda *a: None)
have = set(os.listdir(B)); assert set(v1) <= have and set(v2) <= have, 'v2 установлена: v1 — прежняя, цела'
DP.gc_blobs(L, S, lambda *a: None); DP.gc_blobs(L, S, lambda *a: None)
have = set(os.listdir(B)); assert set(v1) <= have, 'повторные вызовы (аварийная чистка) прежнюю версию не удаляют: осталось %d из 1000' % len(set(v1) & have)
put(v3); keep(v3)
real = builtins.open
def full(p, *a, **k):
    if str(p).endswith('.tmp'): raise OSError(28, 'No space left on device')
    return real(p, *a, **k)
DP.open = full
n, mb = DP.gc_blobs(L, S, lambda *a: None)
del DP.open
have = set(os.listdir(B)); assert n == 1000 and not (set(v1) & have) and set(v2) <= have, (n, len(have))
print('ALL OK')
