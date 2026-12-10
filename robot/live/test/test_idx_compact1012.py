# 10.12.2026: обрезка строк камер в реестре — отстающий читатель после обрезки читает ровно те же строки (кроме вырезанных камер)
import sys, os, json, tempfile, shutil, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm_arch as IA
L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'state')); idx = os.path.join(L, 'state', 'arch_index.jsonl')
S = {}; jl = lambda n, d, peek=False: json.loads(json.dumps(S[n])) if n in S else d
def js(n, v): S[n] = v
rows = []
for i in range(300):
    d = datetime.datetime(2026, 10, 1) + datetime.timedelta(hours=8 * i)
    rows.append({'fr': IA.CCTV_FROM if i % 3 else 'user2@example.org', 't': d.strftime('%Y-%m-%dT%H:%M'), 's': 'NVR ALERT' if i % 3 else 'Продажи %d' % i, 'mid': 'm%d' % i})
with open(idx, 'w', encoding='utf-8') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')
def offs(k):
    o = 0
    for r in rows[:k]: o += len((json.dumps(r, ensure_ascii=False) + '\n').encode())
    return o
def read_from(pos, gen):
    f, p, g = IA.idx_open(L, pos, gen)
    with f: f.seek(p); return [json.loads(x)['mid'] for x in f if x.strip()], g
# три читателя: отстающий (строка 150), средний (200), свежий (300 = конец)
S['tidy_1c.json'] = {'off': offs(150)}; S['sales_day_bf.json'] = {'pos': offs(200)}; S['rep_1c_bf.json'] = {'pos': offs(300)}
want_lag = [r['mid'] for r in rows[150:]]; want_mid = [r['mid'] for r in rows[200:]]
# отстающий запомнил позицию ДО обрезки, сохранит её ПОСЛЕ (поколение 0)
now = datetime.datetime(2026, 12, 11, 3, 0)
r = IA.compact_cams(L, print, jl, js, now=now); print(r)
assert r and r['state'] == 'ok' and r['n'] > 0, r
kept = [json.loads(x)['mid'] for x in open(idx, encoding='utf-8')]
edge = (now - datetime.timedelta(days=30)).strftime('%Y-%m-%dT%H:%M')
assert all(not (rr['fr'] == IA.CCTV_FROM and rr['t'] < edge) or rr['mid'] in kept for rr in rows[150:]), 'после позиции отстающего ничего не вырезано'
assert any(rr['mid'] not in kept for rr in rows[:150]), 'старые камеры до позиции вырезаны'
got, g = read_from(S['tidy_1c.json']['off'], S['tidy_1c.json'].get('gen')); assert got == want_lag and g == 1, (got[:3], want_lag[:3])
got, g = read_from(S['sales_day_bf.json']['pos'], None); assert got == want_mid, got[:3]
got, g = read_from(S['rep_1c_bf.json']['pos'], 0); assert got == [], got
# повтор в ту же ночь — ничего; без читателя — ничего не вырезается
assert IA.compact_cams(L, print, jl, js, now=now) is None
del S['rep_1c_bf.json']; S.pop('arch_compact.json')
r2 = IA.compact_cams(L, print, jl, js, now=now + datetime.timedelta(days=1)); assert r2['state'] == 'нечего вырезать', r2
# замок занят (дописывание) — обрезка ждёт следующего прогона
lk = IA.idx_lock(L); S.pop('arch_compact.json'); S['rep_1c_bf.json'] = {'pos': offs(300)}
assert IA.compact_cams(L, print, jl, js, now=now + datetime.timedelta(days=2))['state'].startswith('занято'); lk.close()
# обрыв: поколение записано, а файл не заменён — сдвиг не применяется
g = IA.idx_gen(L); g['gen'] += 1; g['sh'][str(g['gen'])] = 999; g['ino'][str(g['gen'])] = -1
json.dump(g, open(os.path.join(L, 'state', 'arch_index_gen.json'), 'w'))
assert IA.idx_pos(L, 5000, 1) == (5000, 1), IA.idx_pos(L, 5000, 1)
shutil.rmtree(L); print('ALL OK')
