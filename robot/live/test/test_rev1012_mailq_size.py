"""10.12.2026 контроль к P4-31: очередь писем для бота не растёт больше MAIL_BYTES (15 МБ) — письмо с вложением сверх предела не принимается
(ответ «ошибка», как при «очередь полна»), мелкие письма идут. Запуск: cd live && python3 -I test/test_rev1012_mailq_size.py"""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bots_drive as BD
L = tempfile.mkdtemp(prefix='fabrika_mqs_')
p = lambda: os.path.join(L, 'state', BD.MAIL_FILE)
big = [('f.pdf', os.urandom(BD.MAX_ATT - 1000), 'application/pdf')]
ok = bad = 0
for i in range(30):
    r = BD.queue_mail(L, 'тяжёлое %d' % i, 'т', ['user176@example.org'], att=big)
    if r.startswith('ok'): ok += 1
    else: bad += 1
size = os.path.getsize(p())
assert size <= BD.MAIL_BYTES, 'очередь %d байт > %d' % (size, BD.MAIL_BYTES)
assert bad > 0 and ok > 0, (ok, bad)
assert BD.queue_mail(L, 'короткое', 'т', ['user178@example.org']).startswith('ok')   # мелкое письмо помещается
print('ALL OK (принято %d тяжёлых, отказано %d, файл %.1f МБ)' % (ok, bad, size / 1048576))
