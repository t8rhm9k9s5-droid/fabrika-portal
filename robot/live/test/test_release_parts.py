# 16.11.2026 — R5-01 Рекса: выпуск из частей. Провал средней части — последняя (m.bin/sw.js) не ставится; все части — ставятся по порядку.
import io, json, os, sys, tempfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import deploy as D

def zpart(rid, i, n, extra):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z:
        z.writestr('code/release_part.json', json.dumps({'rid': rid, 'i': i, 'n': n}))
        for k, v in extra.items(): z.writestr(k, v)
    return b.getvalue()

def run(parts, bad_name=None):
    d = tempfile.mkdtemp(); files = {}
    for name, data in parts:
        open(os.path.join(d, name), 'wb').write(data); open(os.path.join(d, name[:-4] + '.sig'), 'wb').write(b'x')
        files[name] = ('mail', os.path.join(d, name)); files[name[:-4] + '.sig'] = ('mail', os.path.join(d, name[:-4] + '.sig'))
    st = {}; got = []
    D.g1c_listing = lambda L, st_: files; D.old_off = lambda: True; D.recover = lambda L, st_, log: []
    D.verify = lambda kb, name, zb, want, st_: (True, 'v2'); D.unpack = lambda zb, kb: zb
    def inst(zraw, L, site, log, name=None):
        if name == bad_name: raise D.DeployError('битый файл')
        got.append(name); return 1
    D.install = inst
    D.check({'k_deploy': '00' * 32}, d, d, lambda n, dflt: st.get(n, dflt), lambda n, v: st.__setitem__(n, v), lambda *a: None, alert=lambda *a: None)
    return got, st.get('deploy.json', {})

P = [('fabrikant-update-20261116-1001.pkg', zpart('r1', 1, 3, {'a.html': 'x'})), ('fabrikant-update-20261116-1002.pkg', zpart('r1', 2, 3, {'b.html': 'x'})),
     ('fabrikant-update-20261116-1003.pkg', zpart('r1', 3, 3, {'m.bin': 'x', 'sw.js': 'x'}))]
ok = 0
got, st = run(P)
assert got == [p[0] for p in P], got; ok += 1; print('✓ все части встали по порядку')
got, st = run(P, bad_name=P[1][0])
assert got == [P[0][0]], got; ok += 1; print('✓ средняя часть провалена — последняя (m.bin, sw.js) не установлена')
assert 'не ставлю' in st['done'][P[2][0]]['err'], st['done'][P[2][0]]; ok += 1; print('✓ в журнале — причина отказа последней части')
assert D.release_part(zpart('r-2', 2, 2, {})) == {'rid': 'r-2', 'i': 2, 'n': 2} and D.release_part(b'not zip') is None; ok += 1; print('✓ опись части читается, мусор — None')
print('ALL OK', ok)
