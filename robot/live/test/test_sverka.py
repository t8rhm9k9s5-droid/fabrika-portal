"""Тест файла сверки (04.11.2026): note() → flush() → расшифровка читалкой Claude (fabrika/tasks/sverka.py) → «письмо видно на портале»."""
import datetime, importlib.util, json, os, secrets, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import sverka as SV

spec = importlib.util.spec_from_file_location('reader', '/home/claude/fabrika/tasks/sverka.py')
R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)

TODAY = datetime.datetime.now(SV.MSK).date()
D0, D1 = TODAY.isoformat(), (TODAY - datetime.timedelta(days=1)).isoformat()


def objs():
    return {
        'ls.bin': {'t': D0 + 'T08:40', 'out': {'date': D1, 'areas': {'3': {'lines': [{'n': 'Анри', 'day': {'plan': 200, 'fact': 150}, 'month': {'plan_to_date': 400, 'fact': 380}}]},
                                                                      '8': {'lines': [{'n': 'Траверсы', 'day': {'plan': None, 'fact': 0}, 'month': {}}]}}},
                   'brief': {'qty': 23093, 'date': D0, 'wh': 'Рязань', 'd_day': 12},
                   'stock': {'date': D0, 'pks': 1, 'total': {'qty': 23093}, 'allwh': {'date': D0}, 'groups': [{'n': 'секрет'}]},
                   'status': {'last': {'galv': {'date': D1, 'got': D0 + 'T08:51', 'none': True}, 'pks': {'date': D0, 'got': D0 + 'T09:35'},
                                       'sklad:Стулья': {'date': D0, 'got': D0 + 'T09:00'}},
                              'expect': [{'k': 'galv', 'want': D1, 'ok': True, 'none': True}, {'k': 'vypusk', 'want': D1, 'ok': False}],
                              'mail': 'ok', 'mail_t': D0 + 'T08:40', 'alert': None}},
        'sales.bin': {'t': D0 + 'T10:10', 'ops': [], 'sday': {'days': {D1: {'types': {'tot': [2412, 4956495.40], 'got': D0 + 'T10:00'},
                                                                          'cap': {'tot': [2412, 4956495.40], 'got': D0 + 'T10:00'}}}, 'months': {}}},
        'smvs.bin': {'t': D0 + 'T09:10', 'last': {'m': D0[:7], 'from': D0[:8] + '01', 'to': D1, 'tot': [41000, 500, 400, 41993.5], 'brak': [0, 0, 0, 1323.5],
                                                 'nw': 12, 'g': [['Рязань', 1, 2, 3, 23093], ['ОП', 1, 2, 3, 18900.5]]}},
        'omts.bin': {'t': D0 + 'T08:40', 'kinds': [{'k': 'zps', 'n': 'ЖПС', 't': D0 + 'T08:35', 'total': 57, 'p': {'n_items': 57, 'late': 12, 'who': 'Сотрудник1'}},
                                                   {'k': 'pok', 'n': 'Покупные', 't': D0 + 'T08:30', 'total': 310, 'p': {}}]},
        'recl.bin': {'open': {'asof': D1, 'n': 201, 'm': 97, 'list': [{'client': 'ООО Ромашка'}]}, 'all': {'n': 1200}},
        'tz1c.bin': {'asof': D1, 'n': 33, 'rows': [['секрет']]},
        'ozrev.bin': {'n': 141, 'avg': 4.8, 'unproc': 17, 'to': D1, 'rows': [{'name': 'покупатель'}]},
        'oz.bin': {'rev': {'ok': True, 'n': 141, 'new': 2, 'items': [{'author': 'покупатель'}]}},
    }


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.state = os.path.join(self.tmp, 'state'); self.code = os.path.join(self.tmp, 'code')
        os.makedirs(self.state); os.makedirs(self.code)
        self.key = secrets.token_hex(32)
        open(os.path.join(self.code, 'k_check.txt'), 'w').write(self.key)
        self.keyf = os.path.join(self.tmp, 'k_check_reader.txt'); open(self.keyf, 'w').write(self.key)
        self.sent = []

    def put(self, name, data, sub):
        self.sent.append((name, data, sub)); return {'ok': True, 'id': 'x%d' % len(self.sent)}

    def recv(self):
        return [{'k': 'sday:types', 'date': D1, 'got': D0 + 'T10:00', 'subj': 'Продажи в разрезе типов товаров от ' + D0, 'mid': 'a1', 'fr': 'user2@example.org'},
                {'k': 'galv', 'date': D1, 'got': D0 + 'T08:51', 'subj': '11_Гальваника НОЯБРЬ', 'mid': 'a2', 'fr': 'user21@example.org', 'none': True},
                {'k': 'pks', 'date': D0, 'got': D0 + 'T09:35', 'subj': 'ПКС свободные остатки', 'mid': 'a3', 'fr': 'user2@example.org'},
                {'k': 'vypusk', 'date': TODAY.isoformat(), 'got': D0 + 'T09:10', 'subj': 'Отчет', 'mid': 'a4', 'fr': 'user35@example.org'},
                {'k': 'recl', 'date': D1, 'got': '2020-01-01T10:00', 'subj': 'старое', 'mid': 'old'}]

    def test_flush_and_read(self):
        for n, o in objs().items(): self.assertTrue(SV.note(self.state, n, o), n)
        r = SV.flush(self.tmp, self.code, self.state, self.recv(), put=self.put)
        self.assertEqual(r['state'], 'ok'); self.assertEqual(len(self.sent), 1)
        name, data, sub = self.sent[0]
        self.assertEqual(sub, 'Сверка'); self.assertEqual(name, 'sverka-%s.bin' % D0.replace('-', ''))
        self.assertTrue(data.startswith(b'T14B1.'))
        p = os.path.join(self.tmp, name); open(p, 'wb').write(data)
        doc = R.load(p, self.keyf)
        txt = json.dumps(doc, ensure_ascii=False)
        for bad in ('секрет', 'Ромашка', 'покупатель', 'Сотрудник1'): self.assertNotIn(bad, txt)      # персональных данных и текстов нет
        self.assertEqual(len(doc['letters']), 4)                                                  # старое письмо (2020) не попало
        res = {L['k']: R.seen(doc, L) for L in doc['letters']}
        self.assertTrue(res['sday:types'][0]); self.assertIn('4956495.4', res['sday:types'][1])
        self.assertTrue(res['galv'][0]); self.assertIn('выпуска в 1С нет', res['galv'][1])
        self.assertTrue(res['pks'][0])
        self.assertFalse(res['vypusk'][0])                                                        # выпуска за этот день на портале нет
        S = doc['portal']
        self.assertEqual(S['smvs.bin']['sum']['tot']['end'], 41993.5)
        self.assertEqual(S['ls.bin']['sum']['areas']['3']['pct_day'], 75)
        self.assertEqual(S['recl.bin']['sum']['open']['n'], 201)
        # без изменений — повторно не отправляется
        r2 = SV.flush(self.tmp, self.code, self.state, self.recv(), put=self.put)
        self.assertEqual(r2['state'], 'без изменений'); self.assertEqual(len(self.sent), 1)
        # чужой ключ не открывает
        other = os.path.join(self.tmp, 'other.txt'); open(other, 'w').write(secrets.token_hex(32))
        with self.assertRaises(SystemExit): R.load(p, other)

    def test_no_key(self):
        os.remove(os.path.join(self.code, 'k_check.txt'))
        r = SV.flush(self.tmp, self.code, self.state, [], put=self.put)
        self.assertIn('нет code/k_check.txt', r['state']); self.assertEqual(self.sent, [])

    def test_put_error_retries_next_time(self):
        SV.note(self.state, 'tz1c.bin', objs()['tz1c.bin'])
        r = SV.flush(self.tmp, self.code, self.state, [], put=lambda *a: {'ok': False, 'err': 'quota'})
        self.assertTrue(r['state'].startswith('ошибка'))
        r = SV.flush(self.tmp, self.code, self.state, [], put=self.put)
        self.assertEqual(r['state'], 'ok')

    def test_unknown_and_bad(self):
        self.assertFalse(SV.note(self.state, 'mq.bin', {'x': 1}))       # файлы владельца не трогаем
        self.assertFalse(SV.note(self.state, 'ls.bin', None))


if __name__ == '__main__':
    unittest.main()
