"""10.12.2026 ревью P4-30, P4-31 (часть робота), P4-32, P4-33 — rez_push.py. Обвязка (MAX, IMAP 1c@, «сейчас») — из test_rez_push.py.
Запуск: cd live && python3 -I test/test_rev1012_rez.py → «ALL OK»."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, 'test_rez_push.py'), encoding='utf-8').read()
src = src.split('# ================================================================== 1)')[0]
__file__ = os.path.join(HERE, 'test_rez_push.py')
exec(compile(src, 'test_rez_push_harness', 'exec'))

print('P4-30: ответ заранее (до срока своих строк) не теряется')
reset(); put_data(on=True)
go(at(8, 11, 0))
BOX.add('user54@example.org', 'Резервы — Сотрудник56', 'По резервам: всё отгружено, сниму остаток сегодня', at(8, 12, 0))
go(at(8, 12, 10))
ok('Сотрудник56' in st()['done'] and st()['done']['Сотрудник56']['via'] == 'mail', 'Сотрудник56 (строки с 18:00) ответила в 12:00 — засчитано')
m0 = len(MAILS); n0 = len(A.posts)
for h in (18, 19): go(at(8, h, 0) if h == 18 else at(8, 18, 30))
ok(not any(m['to'] == 'user54@example.org' or 'Сотрудник56' in m['s'] for m in MAILS[m0:]), 'после 18:00 ей и руководителю по ней писем нет')

print('P4-31: писем за прогон — не больше mail_run (по умолчанию 4)')
reset(); SRC['cfg'].pop('mail_run', None); put_data(on=True)
r = go(at(8, 11, 0))
ok(r['mail'] + r['lead'] == 4 and r.get('run_cap') == 4, 'прогон 11:00: %d + %d писем, предел %s' % (r['mail'], r['lead'], r.get('run_cap')))
r = go(at(8, 11, 10)); ok(r['mail'] + r['lead'] <= 4, 'следующий прогон — тоже не больше 4 (%d)' % (r['mail'] + r['lead']))

SRC['cfg']['mail_run'] = 100
print('P4-32: сбой чтения 1c@ — ошибка участка, пауза писем руководителям; битое письмо не останавливает чтение')
reset(); put_data(on=True)
real = RZ.imap_open
class Deny(FakeIMAP):
    def login(self, u, p): raise RZ.imaplib.IMAP4.error('AUTHENTICATIONFAILED')
RZ.imap_open = lambda: Deny()
rs = [go(at(9, 9, 0)), go(at(9, 9, 10)), go(at(9, 9, 20))]
ok(all(x['state'].startswith('ошибка') and 'чтение ответов 1c@' in x['state'] for x in rs), 'каждый прогон — состояние «ошибка» (тревога): ' + rs[0]['state'][:90])
ok(rs[2]['lead'] == 0 and rs[2].get('lead_pause'), '3-й сбой подряд — письма руководителям на паузе')
RZ.imap_open = real
BOX.add('user58@example.org', 'BROKEN', 'x', at(9, 9, 25))
BOX.add('user9@example.org', 'Резервы — Сотрудник4', 'По резервам: свои строки снял', at(9, 9, 26))
t0 = RZ._text
def bad(msg):
    if 'BROKEN' in str(msg['Subject']): raise ValueError('битое письмо')
    return t0(msg)
RZ._text = bad
r = go(at(9, 9, 30)); RZ._text = t0
ok('Сотрудник4' in st()['done'] and st()['imap']['last'] == BOX.m[-1][0], 'битое письмо пропущено, следующее прочитано, указатель сдвинут')
ok(st().get('mail_fail') == 0 and not r.get('lead_pause'), 'чтение снова идёт — пауза снята')

print('P4-33: проба → боевой режим: нумерация с №1')
reset(); put_data(on=False)
go(at(8, 11, 0)); go(at(8, 12, 0)); go(at(8, 13, 0))
ok(any(int(v.get('n_mail') or 0) >= 2 for v in st()['p'].values()), 'в пробе счётчики шли')
put_data(on=True); m0 = len(MAILS)
go(at(8, 13, 10))
ok(MAILS[m0:] and all('(№1)' in m['s'] for m in MAILS[m0:]), 'первые настоящие письма — №1: ' + (MAILS[m0]['s'] if MAILS[m0:] else '—'))
ok(st().get('mode') is True and st().get('mode_switch'), 'смена режима записана')

shutil.rmtree(W, True)
print('\n%d проверок' % nok[0])
if fails: print('FAILED:', len(fails), fails); sys.exit(1)
print('ALL OK')
