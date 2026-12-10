"""10.12.2026 ревью P4-31: очередь писем робота для бота Google (bots_drive.queue_mail) — не теряет неотправленные, самые старые первыми,
полная — отказ, подтверждение бота (robot_mail_done.json) убирает отправленные; поля reply_to=1c@ и no_copy. Запуск: cd live && python3 -I test/test_rev1012_mailq.py"""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bots_drive as BD
L = tempfile.mkdtemp(prefix='fabrika_mq_')
def q(): return json.load(open(os.path.join(L, 'state', BD.MAIL_FILE), encoding='utf-8'))['items']
for i in range(40):
    r = BD.queue_mail(L, 'Резервы №%d' % i, 'текст %d' % i, ['user177@example.org' % i])
    assert r.startswith('ok'), r
it = q()
assert len(it) == 40, len(it)                                         # раньше оставались последние 30
assert [x['subject'] for x in it][:2] == ['Резервы №0', 'Резервы №1']  # самые старые первыми
assert all(x['reply_to'] == 'user1@example.org' and x['no_copy'] is True for x in it)
assert json.load(open(os.path.join(L, 'state', BD.MAIL_FILE), encoding='utf-8')).get('v') == 2
# подтверждение бота через «От ботов»
ok = BD._store(L, None, BD.MAIL_DONE, json.dumps({'t': 'x', 'ids': [x['id'] for x in it[:15]]}).encode('utf-8'), lambda *a: None)
assert ok and len(q()) == 25 and q()[0]['subject'] == 'Резервы №15', len(q())
assert not BD._store(L, None, BD.MAIL_DONE, b'{"ids": "plain"}', lambda *a: None)
# полная очередь — отказ, а не вытеснение
for i in range(BD.MAIL_KEEP - 25):
    assert BD.queue_mail(L, 'доп %d' % i, 'т', ['user178@example.org']).startswith('ok')
r = BD.queue_mail(L, 'лишнее', 'т', ['user179@example.org'])
assert r.startswith('ошибка') and len(q()) == BD.MAIL_KEEP and q()[0]['subject'] == 'Резервы №15', r
# срок: письма старше MAIL_TTL уходят из очереди при следующей записи
p = os.path.join(L, 'state', BD.MAIL_FILE); j = json.load(open(p, encoding='utf-8'))
for x in j['items'][:10]: x['ts'] = time.time() - BD.MAIL_TTL - 10
json.dump(j, open(p, 'w', encoding='utf-8'))
assert BD.queue_mail(L, 'после срока', 'т', ['user180@example.org']).startswith('ok') and len(q()) == BD.MAIL_KEEP - 9
assert BD.MAIL_DONE in BD.DOWN
print('ALL OK')
