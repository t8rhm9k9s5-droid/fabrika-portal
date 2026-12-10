"""10.12.2026 ревью (роботы, часть 1): NEW-6 — по-настоящему (заглушка ящика); ROB-5, ROB-7, NEW-7, NEW-10 — проверка текста кода
(на копиях *.before-rev1012 падает: запуск с ключом --old).
Запуск: cd live && python3 -I test/test_rev1012_rob1.py → «ALL OK»."""
import os, re, sys, types
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H)
OLD = '--old' in sys.argv
LP = '/home/claude/fabrika/tools/live_patch.py'
def src(p): return open(p + ('.before-rev1012' if OLD else ''), encoding='utf-8').read()
bad = 0
def chk(ok, msg):
    global bad
    print(('  ✓ ' if ok else '  ✗ ') + msg); bad += (not ok)

# NEW-6: сбой при работе с ящиком — id команды НЕ попадает в done_ids (повтор в следующий прогон)
if not OLD:
    import itm_unportal as U
    U._cmd = lambda: {'id': 'c1', 'mode': 'go'}
    U.IT.off = lambda: False; U.IT.password = lambda L: 'x'
    U.IT.imap_lock = lambda L, n: types.SimpleNamespace(close=lambda: None)
    def boom(*a, **k): raise OSError('обрыв связи')
    U.imaplib.IMAP4_SSL = boom
    S = {}
    r = U.run(None, {}, lambda *a: None, lambda n, d: S.get(n, d), lambda n, v: S.__setitem__(n, v))
    chk(r['state'].startswith('ошибка') and 'c1' not in S['itm_unportal.json'].get('done_ids', []), 'NEW-6: сбой — команда не помечена выполненной')
else:
    s = src(H + '/itm_unportal.py'); chk('not failed' in s, 'NEW-6 (текст): done_ids только без ошибки')

# ROB-5: история MAX сохраняется сразу после каждой отправки в группу и в личные
s = src(H + '/max_hist.py')
seg = s[s.find("code, j = MC.api(token, 'POST', '/messages', {'chat_id': cid}"):]; seg = seg[:seg.find("else: av['errs']")]
chk('_save_h(hp, H)' in seg and 'MC.unknown(code, j)' in seg, 'ROB-5: сохранение после каждой отправки в группу, «неизвестно» не повторяется')
seg = s[s.find("{'user_id': x['uid']}"):]; seg = seg[:seg.find('if ch:')]
chk('_save_h(hp, H)' in seg, 'ROB-5: сохранение после каждого личного напоминания')

# ROB-7: на шаге 0 письмо в очередь — только если его нет в qdone и в очереди (как на шаге 1)
s = src(H + '/itm_ytd.py')
adds = [l for l in s.splitlines() if "st['queue'].append([raw, r['u'], w" in l]
chk(len(adds) >= 2 and all('qdone' in l or ' not in qd ' in l for l in adds), 'ROB-7: обе постановки в очередь проверяют qdone и очередь')

# NEW-7: тела ждём только для писем, которые есть в ящике; промахи считаются (после 3 — gone)
s = src(H + '/exp_1c.py')
chk("bmiss" in s and "k in uset" in s and "need <= set(st['msgs'])" in s, 'NEW-7: промахи тела считаются, исчезнувшие письма не ждём')

# NEW-10: docs_registry.json и enc_map.json меняются только после успешного --send, через tmp + os.replace
s = src(LP)
i_send = s.find('if not send: return')
pre = s[:i_send]
chk(not re.search(r"json\.dump\(reg, open\(regp", pre) and "open(A + '/enc_map.json', 'w'" not in pre, 'NEW-10: до --send рабочие файлы не пишутся')
chk("os.replace(dst + '.tmp', dst)" in s[i_send:], 'NEW-10: запись после отправки — атомарная')
print('ALL OK' if not bad else 'FAILED %d' % bad); sys.exit(1 if bad else 0)
