"""10.12.2026 ревью ROB-3/ROB-4: POST в MAX без ответа (таймаут) — «неизвестно»: без повтора на второй адрес, опрос/объявление считаются отправленными.
Запуск: cd live && python3 -I test/test_rev1012_unknown.py"""
import datetime, os, socket, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mx_ctl as MC, mx_poll as MP
calls = []
def fake(req, timeout=None, context=None):
    calls.append((req.get_method(), req.full_url)); raise socket.timeout('timed out')
urllib.request.urlopen = fake
code, j = MC.api('t', 'POST', '/messages', {'chat_id': 1}, {'text': 'x'})
assert code == 0 and MC.unknown(code, j) and len(calls) == 1, (code, j, calls)
calls.clear(); code, j = MC.api('t', 'GET', '/messages', {'chat_id': 1})
assert code == 0 and not MC.unknown(code, j) and len(calls) == len(MC.API), calls
ctx = {'t': datetime.datetime(2026, 12, 10, 10, 0, tzinfo=MC.MSK), 'on': True, 'st': {}, 'res': {}, 'token': 't'}
MP.quiet = lambda t: False
r = MP.send(ctx, 'poll', 1, 'опрос')
assert r == 'sent' and ctx['res']['err'], (r, ctx['res'])          # раньше '' → через 10 минут опрос уходил снова
print('ALL OK')
