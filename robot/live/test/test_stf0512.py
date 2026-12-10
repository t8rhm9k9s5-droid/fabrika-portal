"""05.12.2026: disk_rep.stf_gc — удаляются только st/f, не упомянутые ни в одном состоянии робота и старше 7 суток. Запуск: cd live && python3 test/test_stf0512.py"""
import hashlib, json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import disk_rep as DR
H = tempfile.mkdtemp(); L = os.path.join(H, 'L'); S = os.path.join(H, 'site'); sd = os.path.join(L, 'state'); fd = os.path.join(S, 'st', 'f')
os.makedirs(sd); os.makedirs(fd)
old = time.time() - 10 * 86400
def f(fid, age=old):
    p = os.path.join(fd, fid + '.bin'); open(p, 'wb').write(b'x' * 100); os.utime(p, (age, age)); return p
live = ['%024x' % i for i in range(200)]
full = hashlib.sha256(b'doc').hexdigest()                    # в состоянии лежит полный sha, файл назван sha[:24]
json.dump({'pub': {x: '/p' for x in live}, 'gone_prev': ['%024x' % 999]}, open(os.path.join(sd, 'ftp_state.json'), 'w'))
json.dump({'docs': [{'sha': full}]}, open(os.path.join(sd, 'docs_cache.json'), 'w'))
for n in ('a', 'b', 'c'): json.dump({}, open(os.path.join(sd, n + '.json'), 'w'))
json.dump({'%024x' % 500: 1}, open(os.path.join(sd, 'pub_files.json'), 'w'))   # общий реестр не считается ссылкой
for x in live: f(x)
f(full[:24]); orphan = f('%024x' % 500); gone = f('%024x' % 999); fresh = f('%024x' % 777, time.time())
n, mb, keep = DR.stf_gc(L, S, lambda *a: None)
assert n == 2 and not os.path.exists(orphan) and not os.path.exists(gone), n
assert os.path.exists(os.path.join(fd, full[:24] + '.bin')) and os.path.exists(fresh) and keep == 202, keep
# мало ссылок — ничего не удалять
for p in os.listdir(sd): os.remove(os.path.join(sd, p))
for n_ in 'abcdef': json.dump({}, open(os.path.join(sd, n_ + '.json'), 'w'))
assert DR.stf_gc(L, S, lambda *a: None)[0] == 0
print('  ✓ st/f: удаляются только неупомянутые старые; полный sha = ссылка; мало ссылок — без удаления\nALL OK')
