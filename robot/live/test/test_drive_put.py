"""Тест drive_put.py (29.10.2026): файл сайта → Диск 1c@ один раз; нет файла / ошибка Диска — не отмечается сделанным."""
import json, os, sys, tempfile
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
import drive_put as DP, gdrive_1c as GD
L, SITE = tempfile.mkdtemp(), tempfile.mkdtemp(); os.makedirs(os.path.join(SITE, 'st'))
open(os.path.join(SITE, 'st', 'exp_x.bin'), 'w').write('T14B1.abc')
jobs = [{'id': 'x', 'src': 'st/exp_x.bin', 'name': 'exp_x.bin', 'sub': 'Выгрузки'}, {'id': 'y', 'src': 'st/nope.bin'}, {'id': 'z', 'src': '../etc/passwd'}]
DP.HERE = tempfile.mkdtemp(); json.dump(jobs, open(os.path.join(DP.HERE, 'drive_put.json'), 'w'))
calls, store = [], {}
GD.put_file = lambda L_, name, data, mime='application/octet-stream', sub=None: calls.append((name, data, sub)) or {'ok': True, 'id': 'F1'}
jl = lambda n, d: store.get(n, d); js = lambda n, v: store.__setitem__(n, v)
r = DP.run(L, SITE, lambda *a: None, jl, js)
assert calls == [('exp_x.bin', b'T14B1.abc', 'Выгрузки')], calls; print('  ✓ файл ушёл на Диск в «Выгрузки»')
assert 'x' in store['drive_put.json']['done'] and 'y' not in store['drive_put.json']['done'] and 'z' not in store['drive_put.json']['done']; print('  ✓ нет файла и «..» — не отмечены сделанными')
DP.run(L, SITE, lambda *a: None, jl, js); assert len(calls) == 1; print('  ✓ повторно не отправляет')
GD.put_file = lambda *a, **k: {'ok': False, 'err': 'quota'}
jobs.append({'id': 'w', 'src': 'st/exp_x.bin'}); json.dump(jobs, open(os.path.join(DP.HERE, 'drive_put.json'), 'w'))
r = DP.run(L, SITE, lambda *a: None, jl, js); assert 'w' not in store['drive_put.json']['done'] and 'quota' in r['err']; print('  ✓ ошибка Диска — повтор в следующий раз')
# 28.11.2026 (задача №96): "tidy": true — после отправки на Диск файл переносится с сайта в ~/_удалить/drive_put-ГГГГММДД/ (не удаляется)
H2 = tempfile.mkdtemp(); L2 = os.path.join(H2, '.fabrika_live'); S2 = os.path.join(H2, 'www', 'site'); os.makedirs(L2); os.makedirs(os.path.join(S2, 'st'))
open(os.path.join(S2, 'st', 'exp_t.bin'), 'w').write('T14B2.secret')
open(os.path.join(S2, 'st', 'exp_keep.bin'), 'w').write('T14B2.keep')
jobs2 = [{'id': 't', 'src': 'st/exp_t.bin', 'sub': 'Выгрузки', 'tidy': True}, {'id': 'keep', 'src': 'st/exp_keep.bin'}]
json.dump(jobs2, open(os.path.join(DP.HERE, 'drive_put.json'), 'w'))
calls2, store2 = [], {}
GD.put_file = lambda L_, name, data, mime='application/octet-stream', sub=None: calls2.append(name) or {'ok': True, 'id': 'F2'}
jl2 = lambda n, d: store2.get(n, d); js2 = lambda n, v: store2.__setitem__(n, v)
DP.run(L2, S2, lambda *a: None, jl2, js2)
assert calls2 == ['exp_t.bin', 'exp_keep.bin'] and os.path.isfile(os.path.join(S2, 'st', 'exp_t.bin')), calls2; print('  ✓ tidy: сначала отправка на Диск, файл пока на сайте')
r = DP.run(L2, S2, lambda *a: None, jl2, js2)
day = 'drive_put-' + DP.time.strftime('%Y%m%d'); TD = os.path.join(os.fsencode(H2), '_удалить'.encode('utf-8'), day.encode()); moved = os.path.join(TD, b'exp_t.bin')   # байтами: тест идёт и при LC_ALL=C
assert not os.path.exists(os.path.join(S2, 'st', 'exp_t.bin')) and open(moved).read() == 'T14B2.secret', os.listdir(H2); print('  ✓ tidy: со второго прогона файл в ~/_удалить/' + day + ' (не удалён)')
assert os.path.isfile(os.path.join(S2, 'st', 'exp_keep.bin')); print('  ✓ задание без tidy — файл на месте')
assert store2['drive_put.json']['done']['t'].get('tidy') and r.get('tidy') == 1 and r['state'] == 'ok' and len(calls2) == 2, r; print('  ✓ отметка tidy в состоянии, повторной отправки нет')
r = DP.run(L2, S2, lambda *a: None, jl2, js2); assert r['state'] == 'ok' and 'tidy' not in r and len(calls2) == 2, r; print('  ✓ третий прогон — тихо')
store3 = {}; jl3 = lambda n, d: store3.get(n, d); js3 = lambda n, v: store3.__setitem__(n, v)
r = DP.run(L2, S2, lambda *a: None, jl3, js3); assert r['state'] == 'ok' and len(calls2) == 3, (r, calls2); print('  ✓ состояние потеряно: убранный файл без "make" — не ошибка, копия заново не делается (keep — отправлен снова, как раньше)')
open(os.path.join(S2, 'st', 'exp_t.bin'), 'w').write('T14B2.again'); store3['drive_put.json']['done']['t'] = {'t': 'x'}
DP.run(L2, S2, lambda *a: None, jl3, js3)
assert sorted(os.listdir(TD))[0] == b'exp_t.bin' and len(os.listdir(TD)) == 2; print('  ✓ имя занято — второй файл рядом с меткой времени, первый не перезаписан')
os.symlink('/etc/hostname', os.path.join(S2, 'st', 'exp_l.bin')); store3['drive_put.json']['done']['l'] = {'t': 'x'}
json.dump(jobs2 + [{'id': 'l', 'src': 'st/exp_l.bin', 'tidy': True}], open(os.path.join(DP.HERE, 'drive_put.json'), 'w'))
DP.run(L2, S2, lambda *a: None, jl3, js3); assert os.path.islink(os.path.join(S2, 'st', 'exp_l.bin')); print('  ✓ ссылка (symlink) не переносится')
print('ALL OK')
