# 16.11.2026 — R5-03 Рекса (остаток F4-06): «OK» с неполным ответом FETCH не даёт «готово»; трижды пропавшее письмо — в gone; ошибка удаления — не «очищено».
import os, sys, json, tempfile, unittest, email.utils
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import exp_1c as X


class FakeM:
    def __init__(self, uids, drop): self.uids, self.drop = uids, set(drop)
    def login(self, *a): return 'OK', []
    def select(self, *a, **k): return 'OK', [b'2']
    def logout(self): pass
    def uid(self, cmd, *a):
        if cmd == 'SEARCH': return 'OK', [' '.join(map(str, self.uids)).encode()]
        spec = a[0]; out = []
        for u in [int(x) for x in spec.split(',')]:
            if u in self.drop: continue
            if 'HEADER.FIELDS' in a[1]:
                hdr = ('From: Ivan <user166@example.org>\r\nSubject: T%d\r\nDate: %s\r\nMessage-ID: <%d@x>\r\n\r\n' % (u, email.utils.formatdate(), u)).encode()
                out.append((('%d (UID %d RFC822.SIZE 100 BODY[HEADER.FIELDS] {%d}' % (u, u, len(hdr))).encode(), hdr)); out.append(b')')
            else:
                out.append((('%d (UID %d BODY[] {5}' % (u, u)).encode(), b'Body\r\n')); out.append(b')')
        return 'OK', out


class T(unittest.TestCase):
    def setUp(self):
        self.L = tempfile.mkdtemp(); self.SITE = tempfile.mkdtemp(); self.st = {}; self.pub = {}
        self.here0 = X.HERE; X.HERE = tempfile.mkdtemp()      # своя команда выгрузки — рабочую code/exp_1c_cmd.json не трогаем
        with open(os.path.join(X.HERE, 'exp_1c_cmd.json'), 'w') as f: json.dump({'id': 't1', 'since': '01-Nov-2026'}, f)
        X.IA.pw_1c = lambda L: 'pw'; X.IT.folders = lambda M: [('[Gmail]/All Mail', 'All Mail', '\\all')]
    def tearDown(self): X.HERE = self.here0
    def run_once(self, M):
        X.imaplib.IMAP4_SSL = lambda *a, **k: M
        jl = lambda n, d: json.loads(json.dumps(self.st)) if self.st else d
        def js(n, v): self.st = json.loads(json.dumps(v))
        return X.run(self.L, self.SITE, {}, lambda *a: None, jl, js, lambda n, d: self.pub.__setitem__(n, d) or True, budget=60)
    def test_partial_fetch_not_done(self):
        r = self.run_once(FakeM([1, 2], drop=[2]))
        self.assertNotIn('done_t', self.st); self.assertNotIn('exp_1c_idx.bin', self.pub); self.assertEqual(r['state'], 'идёт')
        self.run_once(FakeM([1, 2], drop=[2])); r = self.run_once(FakeM([1, 2], drop=[2]))   # третий раз — письмо признано исчезнувшим
        self.assertIn('2', self.st.get('gone', {}))
        self.run_once(FakeM([1, 2], drop=[2]))
        self.assertIn('exp_1c_idx.bin', self.pub); self.assertEqual(self.pub['exp_1c_idx.bin']['gone'], ['2'])
    def test_full_fetch_done(self):
        self.run_once(FakeM([1, 2], drop=[])); self.run_once(FakeM([1, 2], drop=[]))
        self.assertIn('done_t', self.st); self.assertEqual(len(self.pub['exp_1c_idx.bin']['msgs']), 2)
    def test_cleanup_error_not_marked(self):
        st = {'done_t': '2000-01-01T00:00', 'id': 'x'}; os.makedirs(os.path.join(self.SITE, 'st'))
        open(os.path.join(self.SITE, 'st', 'exp_1c_0.bin'), 'w').close()
        real = X.os.remove; X.os.remove = lambda p: (_ for _ in ()).throw(PermissionError('no'))
        try: ok = X._cleanup(self.L, self.SITE, st, lambda *a: None)
        finally: X.os.remove = real
        self.assertFalse(ok); self.assertNotIn('cleaned', st); self.assertIn('clean_err', st)
        self.assertTrue(X._cleanup(self.L, self.SITE, st, lambda *a: None)); self.assertIn('cleaned', st)


if __name__ == '__main__': unittest.main()
