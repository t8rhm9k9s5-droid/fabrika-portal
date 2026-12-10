# 19.11.2026: системные письма 1c@ → st/mreg.bin; служебки — только про качество/производство/поставки; сбой выкладки — повтор
import sys, os, json, tempfile, datetime; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mail_reg as MR
assert MR.kind('user2@example.org', 'Реестр заявок ОМТС от 19.11.2026') == 'omtsreg'
assert MR.kind('user56@example.org', 'аренда склада сч и акт') == 'opexp'
assert MR.kind('user63@example.org', 'Re[2]: Грузчики в Алмату') == 'export'
assert MR.kind('user9@example.org', 'Служебная записка на выделение дс командировка Екатеринбург') is None
assert MR.kind('user9@example.org', 'служебная записка на корректировку накладных Отчество46 С.В.') == 'memo_q'
assert MR.kind('user25@example.org', 'Fwd: Договор поставки ИП Хатин ЖПС') == 'mdog'
assert MR.kind('user43@example.org', 'Re: Замечания к типовым договорам') is None
L = tempfile.mkdtemp(); os.makedirs(L + '/state'); os.makedirs(L + '/arch/files')
open(L + '/arch/files/' + 'a' * 24 + '.pdf', 'wb').write(b'%PDF-1')
rows = [{'mid': 'm1', 't': '2026-11-19T10:00', 'fr': 'user56@example.org', 'n': 'Сотрудник91', 's': 'аренда склада сч и акт', 'a': [{'n': 'сч.pdf', 'sha': 'a' * 24, 'p': 1}]},
        {'mid': 'm2', 't': '2026-11-19T11:00', 'fr': 'user9@example.org', 'n': 'Сотрудник4', 's': 'Служебная записка 446 депремирование', 'a': []}]
open(L + '/state/arch_index.jsonl', 'w').write('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')
S = {}; jl = lambda n, d: json.loads(json.dumps(S.get(n, d))); js = lambda n, v: S.__setitem__(n, json.loads(json.dumps(v)))
pub = []; ok = [False]
def publish(n, o): pub.append((n, o)); return ok[0]
r = MR.run(L, print, jl, js, publish, lambda sha, raw: True, datetime.datetime(2026, 11, 19, 20, 0))
assert r['new'] == 1 and r['n'] == {'opexp': 1}, r
assert S['mreg.json'].get('dirty') and not S['mreg.json'].get('pub')
ok[0] = True; r = MR.run(L, print, jl, js, publish, lambda sha, raw: True, datetime.datetime(2026, 11, 19, 20, 10))
assert r['new'] == 0 and S['mreg.json'].get('pub') and not S['mreg.json'].get('dirty'), S['mreg.json']
assert pub[-1][1]['cats']['opexp'][0]['files'][0]['fid'] == 'a' * 24 and pub[-1][1]['cats']['opexp'][0]['of'] == 'Самара'
print('ALL OK 10')
