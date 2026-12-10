"""30.10.2026, пользователь (опрос): «Сводка пересылок в группу» и «Важное — лично и персонально».
mx_poll: пересылки В группу «Коммерческий отдел» копятся в poll.json → fwd, по пятницам 17:30 — письмо владельцу; без пересылок — письма нет.
mx_ctl: личные сообщения бота несут незаметную метку получателя (zw_mark / find_mark)."""
import datetime, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'test_poll_remind.py'), encoding='utf-8').read()
G = {'__file__': os.path.join(HERE, 'test_poll_remind.py'), '__name__': 'harness'}
exec(compile(src[:src.index('\ndef scenario(')], 'harness', 'exec'), G)
MP, MC, NOW, MSK = G['MP'], G['MC'], G['NOW'], G['MSK']
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)
# метка
t = MC.zw_mark('План на ноябрь\n1) Рязань — 40 млн', 900000104)
check(MC.find_mark(t) == 900000104 and MC.find_mark('План на ноябрь') is None, 'метка получателя читается обратно, в чистом тексте её нет')
check(''.join(c for c in t if c not in '​‌⁠') == 'План на ноябрь\n1) Рязань — 40 млн', 'видимый текст не меняется')
check(MC.find_mark('Переслано: ' + t + ' — смотри') == 900000104, 'метка находится и в пересланном / вставленном тексте')
# пересылки
home, L, M, api = G['setup'](True)
cfg = json.load(open(os.path.join(os.path.dirname(HERE), 'mx_poll_cfg.json'), encoding='utf-8')); cfg['on'] = True
cp = os.path.join(home, 'mx_poll_cfg.json'); json.dump(cfg, open(cp, 'w'), ensure_ascii=False); MP.CFG_FILE = cp
store, mails = {}, []
ms_ = lambda subject, text, to=None, cc=None, att=None, html=None, reply_to=None: mails.append({'s': subject, 'x': text, 'to': list(to or [])}) or 'ok (test)'
def run(d, h, m):
    NOW[0] = datetime.datetime(2026, 11, d, h, m, tzinfo=MSK)
    r = MP.run(L, {}, lambda *a: None, lambda n, dd: store.get(n, dd), lambda n, v: store.__setitem__(n, v), lambda n, o: None, lambda t: t.strftime('%Y-%m-%dT%H:%M'), ms_)
    assert r.get('state') == 'ok', r
    return json.load(open(os.path.join(M, 'poll.json'), encoding='utf-8'))
ts = lambda d, h, m: int(datetime.datetime(2026, 11, d, h, m, tzinfo=MSK).timestamp() * 1000)
api.msgs['100'].append({'sender': {'user_id': 12, 'name': 'Сотрудник58 Сотрудник57', 'is_bot': False}, 'recipient': {'chat_id': 100, 'chat_type': 'chat'}, 'timestamp': ts(4, 11, 0),
                        'body': {'mid': 'f1', 'text': '', 'markup': []},
                        'link': {'type': 'forward', 'sender': {'user_id': 777, 'name': 'Клиент Ромашка'}, 'chat_id': 555, 'message': {'mid': 'x', 'text': 'Просим КП на 50 стульев, тел. +7 000 000-00-12'}}})
P = run(4, 11, 5)
check(P['fwd']['f1']['n'] == 'Сотрудник58 Сотрудник57' and P['fwd']['f1']['from'] == 'Клиент Ромашка' and '[тел.]' in P['fwd']['f1']['x'], 'пересылка в группу записана: кто, от кого, текст без телефона')
P = run(6, 17, 0)
check(not [m for m in mails if m['s'].startswith('Пересылки')], 'пятница до 17:30 — письма нет')
P = run(6, 17, 35)
fw = [m for m in mails if m['s'].startswith('Пересылки')]
check(len(fw) == 1 and fw[0]['to'] == ['user1@example.org'] and  # 03.12.2026 ревью: fwd_to — 1c@, не itm@
       'Сотрудник58 Сотрудник57 — 1' in fw[0]['x'] and 'Клиент Ромашка' in fw[0]['x'], 'пятница 17:35 — сводка пересылок владельцу (на 1c@)')
P = run(6, 18, 0)
check(len([m for m in mails if m['s'].startswith('Пересылки')]) == 1, 'одна сводка в неделю')
P = run(13, 17, 40)
check(len([m for m in mails if m['s'].startswith('Пересылки')]) == 1, 'неделя без пересылок — письма нет')
print('test_fwd_mark: %d проверок — ALL OK' % ok)
