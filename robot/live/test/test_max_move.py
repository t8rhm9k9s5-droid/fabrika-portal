"""Тест max_move.py (04.11.2026): копия состояния MAX на Диск — без секретов, зашифровано k_cmd, по частям, один раз."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import max_move as MM

KEY_HEX = 'ab' * 32


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); h = self.tmp
        self.L = os.path.join(h, '.fabrika_live'); self.CODE = os.path.join(self.L, 'code'); S = os.path.join(self.L, 'state')
        M = os.path.join(h, '.fabrika_max')
        for d in (self.CODE, S, os.path.join(M, 'hist'), os.path.join(M, 'polls')): os.makedirs(d)
        open(os.path.join(self.CODE, 'k_cmd.txt'), 'w').write(KEY_HEX)
        json.dump({'id': 'max-test'}, open(os.path.join(self.CODE, 'max_move.json'), 'w'))
        json.dump({'token': 'TOK-SECRET', 'secret': 'HOOK', 'key': 'K', 'owner_code': {'code': '123456'}, 'owner': {'user_id': 5, 'name': 'Сотрудник33'},
                   'mirror': True, 'settings': {'phrases': {'question': ['Спасибо']}, 'api_key2': 'x'}}, open(os.path.join(M, 'config.json'), 'w'))
        json.dump({'-1': {'title': 'Коммерческий отдел', 'on': True}}, open(os.path.join(M, 'groups.json'), 'w'), ensure_ascii=False)
        json.dump({'msgs': {'a': 1}}, open(os.path.join(M, 'history_all.json'), 'w'))
        json.dump([1, 2], open(os.path.join(M, 'hist', '-1.json'), 'w'))
        json.dump({'id': 'p1'}, open(os.path.join(M, 'polls', 'p1.json'), 'w'))
        open(os.path.join(M, 'groups.json.lock'), 'w').write('')
        open(os.path.join(M, 'config.json.bak-1'), 'w').write('{"token":"OLD"}')
        open(os.path.join(M, 'menu_job.json'), 'w').write('{"n":"x"}')
        json.dump({'x': 1}, open(os.path.join(S, 'unans.json'), 'w'))
        self.st = {}; self.up = {}

    def jl(self, n, d): return json.loads(json.dumps(self.st.get(n, d)))
    def js(self, n, v): self.st[n] = v
    def put_ok(self, name, data, sub): self.up[(sub, name)] = data; return {'ok': True, 'id': 'id-' + name}

    def run_(self, put=None, budget=60):
        return MM.run(self.L, self.CODE, None, self.jl, self.js, put=put or self.put_ok, home=self.tmp, budget=budget)

    def test_copy_all_no_secrets(self):
        r = self.run_()
        self.assertEqual(r['state'], 'готово', r)
        names = sorted(n for _, n in self.up)
        self.assertIn('max__config.json.bin', names); self.assertIn('max__hist__-1.json.bin', names); self.assertIn('state__unans.json.bin', names)
        self.assertIn('manifest.bin', names)
        self.assertFalse(any('lock' in n or 'bak' in n or 'menu_job' in n for n in names), names)
        key = bytes.fromhex(KEY_HEX)
        for (sub, n), blob in self.up.items():
            self.assertEqual(sub, 'Перенос MAX max-test')
            self.assertTrue(blob.startswith(b'T14B1.'))
            self.assertNotIn(b'TOK-SECRET', blob); self.assertNotIn(b'HOOK', blob)
        cfg = json.loads(MM.open_k(key, self.up[('Перенос MAX max-test', 'max__config.json.bin')]).decode('utf-8'))
        self.assertNotIn('token', cfg); self.assertNotIn('secret', cfg); self.assertNotIn('key', cfg); self.assertNotIn('owner_code', cfg)
        self.assertNotIn('api_key2', cfg['settings']); self.assertEqual(cfg['owner']['user_id'], 5); self.assertTrue(cfg['mirror'])
        man = json.loads(MM.open_k(key, self.up[('Перенос MAX max-test', 'manifest.bin')]).decode('utf-8'))
        self.assertEqual(len(man['files']), 6)
        self.assertIsNone(MM.open_k(b'\x00' * 32, self.up[('Перенос MAX max-test', 'manifest.bin')]))   # чужой ключ — не открывается

    def test_once_and_resume(self):
        calls = []
        def flaky(name, data, sub):
            calls.append(name)
            if len(calls) == 3: return {'ok': False, 'err': 'quota'}
            return self.put_ok(name, data, sub)
        r = self.run_(put=flaky)
        self.assertTrue(r['state'].startswith('ошибка'), r); self.assertEqual(r['done'], 2)
        r2 = self.run_()
        self.assertEqual(r2['state'], 'готово', r2)
        n_before = len(self.up)
        r3 = self.run_()
        self.assertEqual(r3['state'], 'готово'); self.assertEqual(len(self.up), n_before)   # второй раз ничего не шлёт

    def test_no_key_no_copy(self):
        os.remove(os.path.join(self.CODE, 'k_cmd.txt'))
        r = self.run_()
        self.assertTrue(r['state'].startswith('ошибка'), r); self.assertEqual(self.up, {})

    def test_bad_config_not_copied(self):
        open(os.path.join(self.tmp, '.fabrika_max', 'config.json'), 'w').write('{"token": "TOK-SECRET", ')
        r = self.run_()
        self.assertEqual(r['state'], 'готово')
        self.assertNotIn(('Перенос MAX max-test', 'max__config.json.bin'), self.up)
        self.assertFalse(any(b'TOK-SECRET' in b for b in self.up.values()))

    def test_budget_split(self):
        r = self.run_(budget=-1)
        self.assertEqual(r['state'], 'идёт'); self.assertEqual(self.up, {})


if __name__ == '__main__':
    unittest.main()
