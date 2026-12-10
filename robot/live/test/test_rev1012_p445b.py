# 10.12.2026 ревью P4-45 (остаток): rob_check — «сообщено» только если оповещение ушло;
# onl_find — «NaN»/«inf» не цена; строка робота, давно не подтверждённая (товар пропал из Ozon), не показывается.
# Запуск: python3 test/test_rev1012_p445b.py [каталог_с_модулями]  (по умолчанию — live; для проверки «падает на старом»
# каталог с rob_check.py/onl_find.py из копий *.before-rev1012)
import datetime, importlib.util, os, sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    sp = importlib.util.spec_from_file_location(name + '_t', os.path.join(D, name + '.py'))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


fails = []
def check(c, msg):
    print(('  ✓ ' if c else '  ✗ ') + msg)
    if not c: fails.append(msg)


# --- rob_check
RC = load('rob_check')
RC._run_slot = lambda R, slot, today, pw, now, log: [['oz', False, 'Ozon не обновился']] if slot == '08:50' else []
def run_once(alert_res, store):
    now = datetime.datetime(2026, 12, 10, 10, 31)
    return RC.run(now, lambda n: None, lambda d: True, lambda d: d - datetime.timedelta(days=1),
                  lambda k, t: alert_res, lambda n, dflt: store.get(n, dflt), lambda n, o: store.__setitem__(n, o),
                  lambda n, o: None, lambda *a: None, lambda t: t.strftime('%Y-%m-%dT%H:%M'))
st = {}
run_once('ошибка: сеть', st)
told = st['rob_check.json']['days']['2026-12-10']['told']
check(told == [], 'rob_check: оповещение не ушло — пункт не помечен «сообщено» (told=%s)' % told)
st = {}
run_once('MAX ok', st)
told = st['rob_check.json']['days']['2026-12-10']['told']
check(told == ['oz'], 'rob_check: оповещение ушло — пункт помечен «сообщено»')

# --- onl_find
OF = load('onl_find')
check(OF.num('NaN') is None and OF.num(float('nan')) is None and OF.num('inf') is None, 'onl_find.num: NaN/inf — не цена')
check(OF.num('1 234,50 ₽') == 1234.5, 'onl_find.num: обычная цена разбирается')
rows = {'1|Ozon': {'bc': '1', 's': 'Ozon', 'p': 100, 'add': True, 't': '2026-12-10T09:00'},
        '2|Ozon': {'bc': '2', 's': 'Ozon', 'p': 200, 'add': True, 't': '2026-11-20T09:00'}}
new = OF.apply({'prices': [], 't': '2026-12-10T08:00'}, {'rows': rows})
bcs = sorted(q['bc'] for q in new['prices'])
check(bcs == ['1'], 'onl_find.apply: давно не подтверждённая цена робота не показывается (%s)' % bcs)

print('ALL OK' if not fails else 'FAIL: %d' % len(fails))
sys.exit(1 if fails else 0)
