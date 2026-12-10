"""10.12.2026 ревью P4-45 (disk_rep.stf_gc): файлы документов, выложенные docs_sum в st/f, записаны в состоянии робота —
недельная чистка st/f их не удалит, когда в сводке документов включат виды кроме прайса. Запуск: cd live && python3 -I test/test_rev1012_stf.py"""
import os, sys, json, tempfile, hashlib, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import docs_sum as DS, disk_rep as DR
L = tempfile.mkdtemp(); sd = os.path.join(L, 'state'); os.makedirs(sd); os.makedirs(os.path.join(L, 'ytd', 'docs', 'kp'))
raw = b'%PDF-1.4 kp test ' * 50
open(os.path.join(L, 'ytd', 'docs', 'kp', 'kp1.pdf'), 'wb').write(raw)
fid = hashlib.sha256(raw).hexdigest()[:24]
with open(os.path.join(sd, 'ytd_docs.jsonl'), 'w') as f:
    f.write(json.dumps({'mid': '<1@x>', 't': '2026-12-10T09:00', 'k': 'kp', 'fr': 'user176@example.org', 's': 'КП', 'f': [{'n': 'kp1.pdf', 'p': 'kp/kp1.pdf', 'sz': len(raw)}]}) + '\n')
def jload(n, d):
    try: return json.load(open(os.path.join(sd, n)))
    except Exception: return d
def jsave(n, o): json.dump(o, open(os.path.join(sd, n), 'w'), ensure_ascii=False)
DS.SHOW = ('kp',)
pub = []
r = DS.run(L, lambda *a: None, jload, jsave, lambda n, o: True, lambda d: d.strftime('%Y-%m-%dT%H:%M'),
           lambda: datetime.datetime(2026, 12, 10, 12), publish_file=lambda f, b: pub.append(f) or True)
assert pub == [fid], pub
refs = DR.stf_refs(L, {24}) if len(os.listdir(sd)) >= 5 else None
if refs is None:                                    # stf_refs требует ≥5 файлов состояния — добавить пустые
    for i in range(5): jsave('x%d.json' % i, {})
    refs = DR.stf_refs(L, {24})
assert fid in refs, 'номер выложенного файла документа не записан в состоянии — недельная чистка st/f его удалит'
print('ALL OK')
