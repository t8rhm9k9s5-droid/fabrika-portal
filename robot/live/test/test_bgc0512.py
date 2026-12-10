"""05.12.2026: deploy.gc_blobs — чистка b/*.bin старых версий (переполнение хостинга 04.12). Запуск: cd live && python3 test/test_bgc0512.py → ALL OK"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deploy as DP
T = tempfile.mkdtemp(); L = os.path.join(T, 'L'); S = os.path.join(T, 'site')
for d in ('code', 'state'): os.makedirs(os.path.join(L, d))
os.makedirs(os.path.join(S, 'b'))
nm = lambda i: '%024x.bin' % i
old = time.time() - 5 * 86400
def mk(i, age=old):
    p = os.path.join(S, 'b', nm(i)); open(p, 'wb').write(b'x' * 10); os.utime(p, (age, age))
for i in range(3000): mk(i)                 # версия 1: 0..1999, версия 2: 1000..2999, орфаны 3000..3099, свежий 3100
for i in range(3000, 3100): mk(i)
mk(3100, time.time()); open(os.path.join(S, 'b', 'readme.txt'), 'w').write('x')
lg = []
def keep(r): open(os.path.join(L, 'code', 'b_keep.txt'), 'w').write('\n'.join(nm(i) for i in r))
# 1) маленький список — ничего не трогать
keep(range(10)); n, _ = DP.gc_blobs(L, S, lg.append); assert n == 0 and len(os.listdir(os.path.join(S, 'b'))) == 3102, 'мало имён — без удаления'
# 2) первая версия со списком: prev нет → оставить v1 + свежий; удалить 2000..3099
keep(range(0, 2000)); n, mb = DP.gc_blobs(L, S, lg.append)
left = set(os.listdir(os.path.join(S, 'b'))); assert n == 1100, n
assert nm(1999) in left and nm(3100) in left and 'readme.txt' in left and nm(2500) not in left
# 3) новая версия 1000..2999 (часть файлов заново загружена) → оставить v1 ∪ v2
for i in range(2000, 3000): mk(i)
keep(range(1000, 3000)); n, _ = DP.gc_blobs(L, S, lg.append); assert n == 0, n
# 4) третья версия 1500..3499 → v2 ∪ v3 остаются, 0..999 удаляются
for i in range(3000, 3500): mk(i)
keep(range(1500, 3500)); n, _ = DP.gc_blobs(L, S, lg.append); left = set(os.listdir(os.path.join(S, 'b')))
assert n == 1000 and nm(999) not in left and nm(1000) in left and nm(3499) in left, n
print('  ✓ gc_blobs: мало имён, первая версия, смена версий, свежие и чужие файлы\nALL OK')
