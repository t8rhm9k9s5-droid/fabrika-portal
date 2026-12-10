"""10.12.2026 ревью ROB-6: важный файл состояния отложен другим процессом (*.corrupt-…) и ещё не восстановлен — чтение ждёт, а не отдаёт «пусто».
Запуск: cd live && python3 -I test/test_rev1012_state.py [--old]"""
import os, sys, tempfile, threading, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
M = MH.make('smtp', 'imap', passwords=False)
if '--old' in sys.argv:                                              # проверка на копии до правки: должно упасть
    import shutil; shutil.copy(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'live.py.before-rev1012'), os.path.join(M['C'], 'live.py'))
LV = MH.load_live(M); LV.alert = lambda *a, **k: None
p = os.path.join(LV.STATE, 'recv.json')

open(p + '.corrupt-20261210-120000', 'w').write('{')
def restore(): time.sleep(1.2); open(p, 'w').write(json.dumps({'a': 1}))
threading.Thread(target=restore).start()
v = LV.jload('recv.json', {})
assert v == {'a': 1}, v
os.remove(p)
try: LV.jload('recv.json', {}); raise SystemExit('FAIL: должно быть StateCorrupt')
except LV.StateCorrupt: pass
assert LV.jload('status.json', {'d': 1}) == {'d': 1}                 # без следов восстановления — как раньше
print('ALL OK')
