# 10.12.2026 (аудит, пп. 04, 06): разовое удаление /gtest/ и лишних k/ по code/site_rm.json — макет www
import sys, os, tempfile, shutil, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deploy as D
L = tempfile.mkdtemp(); site = tempfile.mkdtemp(); out = tempfile.mkdtemp()
for d in ('code', 'state'): os.makedirs(os.path.join(L, d))
def put(rel, b=b'x'):
    p = os.path.join(site, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(b)
portal = ['index.html', 'sw.js', 'm.bin', 'b/%024x.bin' % 1, 'k/%024x.bin' % 1, 'k/%024x.bin' % 2, 'k/%024x.bin' % 3, 'menutest/index.html', 'st/lb.bin']
gt = ['gtest/index.html', 'gtest/login.html', 'gtest/sw.js', 'gtest/m.bin', 'gtest/b/%024x.bin' % 7, 'gtest/k/%024x.bin' % 8, 'gtest/icons/i192.png', 'gtest/manifest.webmanifest']
for r in portal + gt: put(r)
put('gtest/notes.php')                                            # чужой файл в gtest — не трогать
open(os.path.join(out, 'secret'), 'w').write('s'); os.symlink(out, os.path.join(site, 'gtest', 'b', 'lnk'))   # ссылка наружу — не ходить
log = lambda *a: None
assert D.site_rm(L, site, log) is None                            # нет команды — ничего
json.dump({'gtest': True, 'k': ['%024x.bin' % 2, '%024x.bin' % 3, '../index.html', 'zz.bin']}, open(os.path.join(L, 'code', 'site_rm.json'), 'w'))
open(os.path.join(L, 'code', 'k_keep.txt'), 'w').write('%024x.bin' % 3)   # в текущей сборке — не удалять
r = D.site_rm(L, site, log)
assert r == {'gtest': 8, 'gtest_left': 2, 'k': 1, 'k_skip': 3}, r
for x in portal:
    assert os.path.exists(os.path.join(site, x)) == (x != 'k/%024x.bin' % 2), x
assert os.path.exists(os.path.join(out, 'secret'))
assert sorted(os.listdir(os.path.join(site, 'gtest'))) == ['b', 'notes.php'], os.listdir(os.path.join(site, 'gtest'))
j = json.load(open(os.path.join(L, 'state', 'site_rm.json')))
assert 'notes.php' in j['gtest_left'] and j['k'] == ['%024x.bin' % 2]
assert not os.path.exists(os.path.join(L, 'code', 'site_rm.json')) and os.path.exists(os.path.join(L, 'code', 'site_rm.done.json'))
assert D.site_rm(L, site, log) is None                            # второй раз — ничего (команда разовая)
assert not D.SITE_FILES.match('gtest/index.html') and D.SITE_FILES.match('menutest/index.html') and not D.SITE_FILES.match('')
shutil.rmtree(L); shutil.rmtree(site); shutil.rmtree(out); print('ALL OK')
