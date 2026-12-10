# 10.12.2026 (рецензия обрезки реестра): номер поколения не повторяется после обрыва; мало места — обрезка не начинается
import sys, os, json, tempfile, shutil, datetime, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm_arch as IA
L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'state')); idx = os.path.join(L, 'state', 'arch_index.jsonl')
S = {}; jl = lambda n, d, peek=False: json.loads(json.dumps(S[n])) if n in S else d
def js(n, v): S[n] = v
def mk(n0, n):
    rows = []
    for i in range(n0, n0 + n):
        d = datetime.datetime(2026, 9, 1) + datetime.timedelta(hours=4 * i)
        rows.append({'fr': IA.CCTV_FROM if i % 2 else 'user2@example.org', 't': d.strftime('%Y-%m-%dT%H:%M'), 'mid': 'm%d' % i})
    return rows
rows = mk(0, 200)
with open(idx, 'w', encoding='utf-8') as f:
    for r in rows: f.write(json.dumps(r) + '\n')
end = os.path.getsize(idx)
# обрыв: поколение 1 записано (inode чужого файла), сам файл не заменён
json.dump({'gen': 1, 'sh': {'1': 999}, 'ino': {'1': 1}}, open(os.path.join(L, 'state', 'arch_index_gen.json'), 'w'))
f, pos, g = IA.idx_open(L, end, None); f.close()
assert (pos, g) == (end, 0), (pos, g)                      # несостоявшееся поколение не считается
# читатель (sales_day) успел сохранить позицию «конец» с поколением 1 (худший случай: номер несостоявшегося поколения)
S['tidy_1c.json'] = {'off': end, 'gen': 1}; S['sales_day_bf.json'] = {'pos': end, 'gen': 1}; S['rep_1c_bf.json'] = {'pos': end, 'gen': 1}
r = IA.compact_cams(L, lambda *a: None, jl, js, now=datetime.datetime(2026, 12, 11, 3, 0), force=True)
assert r['state'] == 'ok' and r['gen'] == 2, r            # новый номер — 2, не 1
p2, g2 = IA.idx_pos(L, end, 1)
assert p2 == os.path.getsize(idx) and g2 == 2, (p2, os.path.getsize(idx), g2)   # читатель с «поколением 1» получил сдвиг обрезки
# мало места — обрезка не начинается, реестр не тронут
before = open(idx, 'rb').read()
real = shutil.disk_usage; IA.shutil.disk_usage = lambda p: collections.namedtuple('U', 'total used free')(1, 1, 10)
r = IA.compact_cams(L, lambda *a: None, jl, js, now=datetime.datetime(2026, 12, 12, 3, 0), force=True)
IA.shutil.disk_usage = real
assert r['state'].startswith('мало места') and open(idx, 'rb').read() == before and not os.path.exists(idx + '.compact.tmp'), r
shutil.rmtree(L); print('ALL OK')
