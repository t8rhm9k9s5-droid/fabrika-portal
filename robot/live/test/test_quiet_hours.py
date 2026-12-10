"""Тихие часы для сотрудников: 19:00–07:00 МСК (03.12.2026). python3 -I test/test_quiet_hours.py → «ALL OK»."""
import datetime, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mx_ctl as MC, mx_poll as MP

MSK = MC.MSK
fails = []


def ok(cond, name):
    print(('  ✓ ' if cond else '  ✗ ') + name)
    if not cond: fails.append(name)


for hm, want in [('06:59', True), ('07:00', False), ('18:59', False), ('19:00', True), ('23:30', True), ('12:00', False)]:
    h, m = map(int, hm.split(':'))
    t = datetime.datetime(2026, 12, 4, h, m, tzinfo=MSK)
    ok(MP.quiet(t) == want, 'quiet(%s) == %s' % (hm, want))

print('\nALL OK' if not fails else '\nFAILED: %d\n%s' % (len(fails), '\n'.join(' - ' + f for f in fails)))
sys.exit(1 if fails else 0)
