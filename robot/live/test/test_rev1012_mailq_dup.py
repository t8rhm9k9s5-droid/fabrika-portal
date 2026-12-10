"""10.12.2026 ревью P4-40: mail_q — дубль с отправленным считается только за последние SENT_DUP_H часов и отвечает не «ok».
Запуск: cd live && python3 -I test/test_rev1012_mailq_dup.py"""
import datetime, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail_q as MQ
d = tempfile.mkdtemp(); MQ.L = d; MQ.OUT = os.path.join(d, 'outbox'); os.makedirs(MQ.OUT)
NOW = [datetime.datetime(2026, 12, 10, 12, 0)]; MQ._now = lambda: NOW[0]
r = MQ.enqueue('Напоминание', 'Текст', ['user176@example.org']); assert r == 'ok (очередь)', r
f = MQ.pending()[0]; sd = os.path.join(MQ.OUT, 'sent', '2026-12-10'); os.makedirs(sd); os.replace(os.path.join(MQ.OUT, f), os.path.join(sd, f))
NOW[0] = datetime.datetime(2026, 12, 10, 13, 0)
r = MQ.enqueue('Напоминание', 'Текст', ['user176@example.org']); assert r.startswith('дубль') and not r.startswith('ok'), r
NOW[0] = datetime.datetime(2026, 12, 11, 9, 0)
r = MQ.enqueue('Напоминание', 'Текст', ['user176@example.org']); assert r == 'ok (очередь)', 'через сутки то же напоминание — снова письмо: ' + r
print('ALL OK')
