"""10.12.2026 ревью P4-37: задание «сделать копию (make), отправить на Диск и убрать (tidy)» больше не отбрасывается до первого запуска.
Запуск: cd live && python3 -I test/test_rev1012_drive_put.py"""
import json, os, sys, tempfile, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import drive_put as DP
L = tempfile.mkdtemp(); SITE = tempfile.mkdtemp(); os.makedirs(os.path.join(SITE, 'st')); DP.HERE = tempfile.mkdtemp()
json.dump([{'id': 'srv1', 'src': 'st/exp_srv.bin', 'make': 'srv_copy', 'tidy': 1, 'name': 'srv.bin'}], open(os.path.join(DP.HERE, 'drive_put.json'), 'w'))
made = []
out_path = lambda l, src: os.path.join(l, 'exp', os.path.basename(src))
def make(site, l, j, log):
    os.makedirs(os.path.join(l, 'exp'), exist_ok=True); open(out_path(l, j['src']), 'wb').write(b'T14B1.x'); made.append(j['id']); return {'ok': True}
sys.modules['srv_copy'] = types.SimpleNamespace(make=make, out_path=out_path)
sys.modules['gdrive_1c'] = types.SimpleNamespace(put_file=lambda *a, **k: {'ok': True, 'id': 'd1'})
js = {}
r = DP.run(L, SITE, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v))
assert made == ['srv1'] and 'srv1' in js['drive_put.json']['done'], (r, made)
print('ALL OK')
