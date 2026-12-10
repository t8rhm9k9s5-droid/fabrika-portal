# 28.11.2026 (rep2811): участок reports прерывался по 540 с — FTP-превью без предела времени, прерванный прогон не сохранял ftp_state.json,
#   неужимаемые картинки скачивались и ужимались в каждом прогоне. Проверки: предел времени, запоминание «без превью», сохранение при прерывании.
import json, os, sys, tempfile, types, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ftp_sync as FS, ftp_shrink as FX


class FakeFTP:
    def __init__(self, files): self.files = dict(files); self.got = []
    def login(self, *a): pass
    def set_pasv(self, *a): pass
    def quit(self): pass
    def mlsd(self, root, facts=None):
        root = root.rstrip('/') or ''
        seen = set()
        for p, b in self.files.items():
            if not p.startswith(root + '/'): continue
            rest = p[len(root) + 1:]
            if '/' in rest:
                d = rest.split('/')[0]
                if d not in seen: seen.add(d); yield d, {'type': 'dir'}
            else:
                yield rest, {'type': 'file', 'size': str(len(b)), 'modify': '20261128000000'}
    def retrbinary(self, cmd, cb): self.got.append(cmd[5:]); cb(self.files[cmd[5:]])


class Stop(BaseException):
    """как LaneTimeout участка: BaseException"""


def run_sync(L, fake, js, publish_file=None):
    FS.ftplib = types.SimpleNamespace(FTP=lambda *a, **k: fake, error_perm=Exception)
    with open(os.path.join(L, 'ftp.json'), 'w') as f: json.dump({'host': 'h', 'user': 'u', 'pass': 'p'}, f)
    pub = {}
    jload = lambda n, d: js.get(n, d); jsave = lambda n, v: js.__setitem__(n, json.loads(json.dumps(v)))
    pf = publish_file or (lambda fid, raw: pub.__setitem__('f/' + fid, len(raw)) or True)
    r = FS.run(L, lambda *a: None, jload, jsave, lambda n, o: pub.__setitem__(n, o), pf, datetime.datetime(2026, 11, 28, 12, 0))
    return r, pub


def _files(n):
    return {'/catalog/products/%d/photos/main_%d.jpg' % (i, i): b'x' * (1000 + i) for i in range(n)}


def test_time_budget_cuts_and_saves():
    L = tempfile.mkdtemp(); clock = [1000.0]
    FS.time = types.SimpleNamespace(time=lambda: clock[0])
    real_thumb = FS._thumb
    def slow_thumb(raw, ext): clock[0] += 10; return raw            # каждое превью — 10 с
    FS._thumb = slow_thumb; FS.PUB_BUDGET, FS.FTP_BUDGET = 25, 40
    FX._pil = lambda st, log: True
    try:
        fake = FakeFTP(_files(6)); js = {}
        r, pub = run_sync(L, fake, js)
        assert r['state'] == 'ok' and r['cut'] is True and r['new'] == 3, r     # 0, 10, 20 с — успели; на 30 с — стоп
        assert len(js['ftp_state.json']['pub']) == 3 and js['ftp_state.json']['backlog'] == 3
        assert 'ftp_idx.bin' in pub, 'опись публикуется и при остановке по времени'
        assert r['shrink'].get('state', '').startswith('отложено'), 'на ужатие времени не осталось — не начинать'
        js['ftp_state.json']['t'] = ''
        r, pub = run_sync(L, fake, js)
        assert r['new'] == 3 and len(js['ftp_state.json']['pub']) == 6 and js['ftp_state.json']['backlog'] == 0, r
    finally:
        FS._thumb = real_thumb; FS.PUB_BUDGET, FS.FTP_BUDGET = 150, 240; FS.time = __import__('time')


def test_no_preview_remembered():
    L = tempfile.mkdtemp()
    big = b'z' * (FS.FILE_MAX + 100)                                   # не ужимается (не картинка для Pillow) — превью > 3 МБ
    fake = FakeFTP({'/infographic/A/big.png': big, '/infographic/A/small.jpg': b's' * 100}); js = {'ftp_shrink.json': {'off': 1}}   # ужатие — своя память ошибок
    r, _ = run_sync(L, fake, js)
    assert r['nopv'] == 1 and fake.got.count('/infographic/A/big.png') == 1
    js['ftp_state.json']['t'] = ''; fake.got = []
    r, _ = run_sync(L, fake, js)
    assert '/infographic/A/big.png' not in fake.got, 'неужимаемая картинка не скачивается в каждом прогоне'
    fake.files['/infographic/A/big.png'] = b'q' * 50                    # файл заменили (ужали) — другой fid, выкладывается
    js['ftp_state.json']['t'] = ''
    r, _ = run_sync(L, fake, js)
    assert r['nopv'] == 0 and r['new'] == 1, r


def test_interrupt_keeps_published():
    L = tempfile.mkdtemp(); n = [0]
    def pf(fid, raw):
        n[0] += 1
        if n[0] > 2: raise Stop()                                       # предел участка посреди выкладки
        return True
    fake = FakeFTP(_files(5)); js = {}
    try:
        run_sync(L, fake, js, pf); assert False, 'прерывание должно пройти дальше (участок отмечает «прервано»)'
    except Stop: pass
    st = js['ftp_state.json']
    assert len(st['pub']) == 2, st                                      # сделанное сохранено — следующий прогон не повторяет
    assert not st.get('t'), 'время прогона не отмечается — следующий прогон продолжит сразу'


def test_shrink_budget_param():
    js = {'ftp_shrink.json': {'left': 7}}
    r = FX.run(None, [], tempfile.mkdtemp(), lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), 't', budget=5)
    assert r['state'].startswith('отложено') and r['left'] == 7



def test_big_dir_not_previewed():
    L = tempfile.mkdtemp()
    fake = FakeFTP({'/Большие файлы/infographic/A/a.png': b'o' * 5000, '/infographic/A/a.jpg': b'j' * 100}); js = {'ftp_shrink.json': {'off': 1}}
    r, pub = run_sync(L, fake, js)
    assert fake.got == ['/infographic/A/a.jpg'] and r['new'] == 1, (fake.got, r)
    assert any(i['p'].startswith('/Большие файлы/') for i in pub['ftp_idx.bin']['items']), 'в описи FTP файл остаётся'

if __name__ == '__main__':
    test_time_budget_cuts_and_saves(); test_no_preview_remembered(); test_interrupt_keeps_published(); test_shrink_budget_param(); test_big_dir_not_previewed(); print('ok')
