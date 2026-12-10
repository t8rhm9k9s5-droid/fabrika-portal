# 19.11.2026: разобранное из «Входящих» 1c@ переносится в свою папку прочитанным; сбой одного письма не мешает остальным
import sys, os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm, itm_arch
class M:
    def __init__(s, bad=()): s.calls = []; s.bad = set(bad)
    def select(s, raw, readonly=True): s.calls.append(('select', raw, readonly)); return 'OK', [b'1']
    def uid(s, *a):
        if a[1] in s.bad: raise OSError('x')
        s.calls.append(a); return 'OK', []
m = M(bad={'7'}); log = []
n = itm_arch._file_1c(m, 'INBOX', [(5, 'Видеонаблюдение'), (7, 'Учтено на портале'), (9, 'Учтено на портале')], lambda *a: log.append(a))
assert n == 2, n
assert m.calls[0] == ('select', '"INBOX"', False)
assert ('MOVE', '5', '"%s"' % itm.utf7_encode('Видеонаблюдение')) in m.calls
assert ('STORE', '9', '+FLAGS', '(\\Seen)') in m.calls and ('MOVE', '9', '"%s"' % itm.utf7_encode('Учтено на портале')) in m.calls
assert log and log[0][1] == 7
for t in ('Видеонаблюдение', 'Учтено на портале', '1С — отчёты', 'A&B'): assert itm.utf7_decode(itm.utf7_encode(t)) == t
print('ALL OK 5')
