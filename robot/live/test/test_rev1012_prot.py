"""10.12.2026 ревью P3-9: prot_mail — карточки сверх KEEP не разбираются и не выкладываются заново на каждом запуске (набор «уже видел» по sha).
Запуск: cd live && python3 -I test/test_rev1012_prot.py"""
import os, sys, json, tempfile, datetime, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import prot_mail as PM
from test_prot_mail import docx_from_lines
L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'state')); os.makedirs(os.path.join(L, 'arch', 'files'))
rows = []
for i in range(4):
    raw = docx_from_lines(['Протокол переговоров № %d' % (i + 1), 'от 0%d.12.2026' % (i + 1), 'Поставщик: ООО Ромашка %d' % i])
    sha = hashlib.sha256(raw).hexdigest()[:24]; p = os.path.join(L, 'arch', 'files', sha + '.docx')
    open(p, 'wb').write(raw)
    rows.append({'t': '2026-12-0%dT10:00' % (i + 1), 's': 'Протокол переговоров — ООО Ромашка %d' % i, 'fr': 'user182@example.org',
                 'a': [{'sha': sha, 'n': 'protokol%d.docx' % i, 'p': p, 'sz': len(raw)}]})
with open(os.path.join(L, 'state', 'arch_index.jsonl'), 'w', encoding='utf-8') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
S = {}
def jload(n, d): return json.loads(json.dumps(S[n])) if n in S else d
def jsave(n, o): S[n] = json.loads(json.dumps(o))
pf, pb = [], []
PM.KEEP = 2
now = datetime.datetime(2026, 12, 10, 12, 0)
r1 = PM.run(L, lambda *a: None, jload, jsave, lambda n, o: pb.append(n) or True, lambda s, b: pf.append(s) or True, now)
assert r1['new'] == 4 and len(S['prot.json']['items']) == 2, r1
pf.clear(); pb.clear()
r2 = PM.run(L, lambda *a: None, jload, jsave, lambda n, o: pb.append(n) or True, lambda s, b: pf.append(s) or True, now)
assert r2['new'] == 0 and r2['upd'] == 0 and not pf and not pb, (r2, pf, pb)
assert r2['n'] == 2, r2
print('ALL OK')
