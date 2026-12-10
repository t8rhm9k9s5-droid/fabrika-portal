"""05.12.2026: disk_rep — подметание *.tmp, учёт st/f, тревога по месту. Запуск: cd live && python3 test/test_disk0512.py → ALL OK"""
import os, sys, tempfile, time, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import disk_rep as DR
H = tempfile.mkdtemp(); L = os.path.join(H, '.fabrika_live'); S = os.path.join(H, 'www', 'site')
for d in ('state', 'inbox'): os.makedirs(os.path.join(L, d))
os.makedirs(os.path.join(S, 'st', 'f')); os.makedirs(os.path.join(S, 'b'))
old = time.time() - 7200
for p in (os.path.join(L, 'state', 'a.json.123.tmp'), os.path.join(S, 'st', 'f', 'x.bin.9.tmp')):
    open(p, 'w').write('x'); os.utime(p, (old, old))
open(os.path.join(S, 'st', 'ls.bin.5.tmp'), 'w').write('fresh')            # свежий — не трогать
open(os.path.join(S, 'st', 'f', 'aaaaaaaaaaaaaaaa.bin'), 'wb').write(b'0' * 2 ** 20)
db = {}; al = []
jl = lambda n, d: db.get(n, d); js = lambda n, v: db.__setitem__(n, v)
now = lambda: datetime.datetime(2026, 12, 6, 0, 50)
r = DR.run(L, lambda *a: None, jl, js, now, site=S, alert=lambda k, t, critical=False: al.append((k, t, critical)))
assert r['tmp_swept'] == 2 and os.path.exists(os.path.join(S, 'st', 'ls.bin.5.tmp')), r['tmp_swept']
assert r['st_f'] == {'n': 1, 'mb': 1}, r['st_f']
assert not al, 'мало занято — без тревоги'
DR.WARN_MB = 0; db['disk_rep.json']['day'] = 'вчера'
DR.run(L, lambda *a: None, jl, js, now, site=S, alert=lambda k, t, critical=False: al.append((k, t, critical)))
assert not al, '10.12 ревью P4-39: ночью (00:50) замера нет — тревога не будит'
now = lambda: datetime.datetime(2026, 12, 6, 9, 10)
DR.run(L, lambda *a: None, jl, js, now, site=S, alert=lambda k, t, critical=False: al.append((k, t, critical)))
assert al and al[0][0] == 'disk' and al[0][2] is False, 'после 08:00 — тревога, не срочная (далеко от предела): %s' % al
DR.CRIT_MB = 0; db['disk_rep.json']['day'] = 'вчера'; al[:] = []
DR.run(L, lambda *a: None, jl, js, now, site=S, alert=lambda k, t, critical=False: al.append((k, t, critical)))
assert al and al[0][2] is True, 'близко к пределу — срочно'
print('  ✓ disk_rep: подметание tmp, st/f, тревога\nALL OK')
# 05.12.2026: копии писем — 3 дня
import shutil
M = tempfile.mkdtemp(); od = os.path.join(M, 'outbox', 'sent', '2026-11-20'); nd = os.path.join(M, 'outbox', 'sent', '2026-12-05'); gd = os.path.join(M, 'inbox_gas', 'done', '2026-11-01')
for d in (od, nd, gd): os.makedirs(d)
for p, a in ((os.path.join(od, 'a.json'), 10), (os.path.join(nd, 'b.json'), 0), (os.path.join(gd, 'c.json'), 30)):
    open(p, 'w').write('x'); tt = time.time() - a * 86400; os.utime(p, (tt, tt))
open(os.path.join(M, 'outbox', 'q.json'), 'w').write('в очереди'); os.utime(os.path.join(M, 'outbox', 'q.json'), (1, 1))
n, b = DR.prune_mail_copies(M)
assert n == 2 and not os.path.exists(od) and os.path.exists(os.path.join(nd, 'b.json')) and os.path.exists(os.path.join(M, 'outbox', 'q.json')), n
print('  ✓ копии писем: старше 3 дней удаляются, очередь и свежие — нет\nALL OK')
