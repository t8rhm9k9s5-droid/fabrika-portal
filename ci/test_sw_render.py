# 10.12.2026 (ревью P4-50): метки sw.js подставляются одной функцией для полной сборки (build_enc.py) и заплатки (tools/live_patch.py).
# Запуск: python3 -I fabrika/tools/ci/test_sw_render.py   (лёгкий, без сети)
import os, sys
_H = os.environ.get('FABRIKA_HOME') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
if not os.path.isdir(os.path.join(_H, 'app_build')): _H = '/home/claude'
A = os.path.join(_H, 'app_build'); sys.path.insert(0, A)
import sw_render as R
bad = []
def ok(c, t):
    print(('✓ ' if c else '✗ ') + t)
    if not c: bad.append(t)
tpl = open(os.path.join(A, 'enc', 'enc_sw.js'), encoding='utf-8').read()
off = open(os.path.join(A, 'sw_offline.js'), encoding='utf-8').read()
a = R.render_sw(tpl, '20991231ab', '{"n":7,"mb":3}', off)
ok(not R.MARK_RX.findall(a.replace(off, '')), 'шаблон: все метки подставлены')
ok("VERSION = '20991231ab'" in a and 'const OFF_PLAN = {"n":7,"mb":3};' in a, 'версия и размер загрузки на месте')
ok(R.offplan_of(a) == '{"n":7,"mb":3}', 'размер загрузки читается из готового sw.js (для заплатки)')
b = R.render_sw(tpl, '20991231cd', R.offplan_of(a), off)
ok(b.replace('20991231cd', '20991231ab') == a, 'заплатка воспроизводит действующий sw.js (то же, кроме версии)')
try: R.render_sw(tpl + '\n__NEWMARK__', '1', '{}', off); ok(False, 'неподставленная метка — ошибка')
except ValueError: ok(True, 'неподставленная метка — ошибка')
for f in (os.path.join(A, 'build_enc.py'), os.path.join(_H, 'fabrika', 'tools', 'live_patch.py')):
    t = open(f, encoding='utf-8').read()
    ok('render_sw(' in t and ".replace('__VERSION__'" not in t, 'зовёт общую функцию: ' + os.path.basename(f))
sys.exit(1 if bad else 0)
