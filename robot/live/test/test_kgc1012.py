# 10.12.2026 (аудит, п. 04): чистка лишних k/*.bin по k_keep.txt
import sys, os, tempfile, shutil, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deploy as D
L = tempfile.mkdtemp(); site = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'code')); os.makedirs(os.path.join(site, 'k'))
names = ['%024x.bin' % i for i in range(13)]
old = time.time() - 10 * 86400
for n in names:
    p = os.path.join(site, 'k', n); open(p, 'wb').write(b'x'); os.utime(p, (old, old))
open(os.path.join(site, 'k', 'README.txt'), 'w').write('x')
log = lambda *a: None
assert D.gc_keys(L, site, log) == (0, 0)                                         # нет k_keep.txt — ничего
open(os.path.join(L, 'code', 'k_keep.txt'), 'w').write('\n'.join(names[:3]))
assert D.gc_keys(L, site, log) == (0, 0) and len(os.listdir(os.path.join(site, 'k'))) == 14   # короткий список — ничего
fresh = os.path.join(site, 'k', names[12]); os.utime(fresh, None)              # свежий (моложе 3 суток) — не трогать
open(os.path.join(L, 'code', 'k_keep.txt'), 'w').write('\n'.join(names[:11]))
assert D.gc_keys(L, site, log) == (1, 12), D.gc_keys
left = sorted(os.listdir(os.path.join(site, 'k')))
assert left == sorted(names[:11] + [names[12], 'README.txt']), left
shutil.rmtree(L); shutil.rmtree(site); print('ALL OK')
