"""10.12.2026 (аудит, правило Т. В.): письма робота на ящики владельца (itm@, owner@) не ставятся никогда; тревоги — Telegram/MAX.
Запуск: cd live && unshare -n python3 -W ignore test/test_owner_mail1012.py → «ALL OK»."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
M = MH.make('smtp', 'imap', passwords=False)
if os.path.exists(os.path.join(M['C'], 'bots_off.json')): os.remove(os.path.join(M['C'], 'bots_off.json'))
live = MH.load_live(M)
import mail_q as MQ
def q(): return [json.load(open(os.path.join(MQ.OUT, f), encoding='utf-8')) for f in MQ.pending()]
n0 = len(q())
r = live.mail_send('Фабрика: проба', 'т', ['user4@example.org']); assert r.startswith('пропущено'), r
r = live.mail_send('Фабрика: проба', 'т', ['user172@example.org ', 'user3@example.org']); assert r.startswith('пропущено'), r
assert len(q()) == n0, 'письмо владельцу поставлено в очередь'
r = live.mail_send('Проба сотруднику', 'т', ['user173@example.org', 'user4@example.org'], ['user4@example.org', 'user8@example.org']); assert r.startswith('ok'), r
it = [x for x in q() if x['subject'] == 'Проба сотруднику'][0]
assert 'user4@example.org' not in json.dumps(it), it
live.CFG['alert_to'] = ['user4@example.org']
r = live.mail_send('Фабрика: тревога', 'т'); assert r.startswith('пропущено'), r       # alert_to = itm@ — письма нет (оповещение — MAX/Telegram)
# режим «боты в Google» (bots_off): письмо только владельцу → тревога в Telegram (bots_alerts), в письма ботам — без itm@
import bots_drive as BD
L = tempfile.mkdtemp(); C = os.path.join(L, 'code'); os.makedirs(C); os.makedirs(os.path.join(L, 'state'))
json.dump({'off': True}, open(os.path.join(C, 'bots_off.json'), 'w'))
class Fake: CFG = {'alert_to': ['user1@example.org']}
f = Fake(); assert BD.install(f, L, C)
f.mail_send('Фабрика: камера', 'текст', ['user4@example.org'])
f.mail_send('Видеонаблюдение', 'текст', ['user10@example.org'], ['user8@example.org', 'user4@example.org'])
al = json.load(open(os.path.join(L, 'state', 'bots_alerts.json'), encoding='utf-8'))
ml = json.load(open(os.path.join(L, 'state', 'bots_mail.json'), encoding='utf-8'))
al = al.get('items', al) if isinstance(al, dict) else al; ml = ml.get('items', ml) if isinstance(ml, dict) else ml
assert any('камера' in json.dumps(a, ensure_ascii=False) for a in al), al
assert len(ml) == 1 and ml[0]['to'] == ['user10@example.org'] and ml[0]['cc'] == ['user8@example.org'], ml
print('ALL OK')
