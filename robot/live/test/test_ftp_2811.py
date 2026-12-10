# 28.11.2026: FTP — лимит превью по размеру превью и только по файлам, что есть на FTP; неужимаемые картинки рядом с выложенными — в «Большие файлы»
import io, json, os, sys, tempfile, types, datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ftp_sync as FS, ftp_shrink as FX


class FakeFTP:
    def __init__(self, files): self.files = dict(files)          # путь → байты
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
    def retrbinary(self, cmd, cb): cb(self.files[cmd[5:]])
    def storbinary(self, cmd, bio): self.files[cmd[5:]] = bio.read()
    def size(self, p):
        if p in self.files: return len(self.files[p])
        import ftplib; raise ftplib.error_perm('550 нет такого файла')   # 10.12.2026 ревью P3-5: как настоящий сервер
    def rename(self, a, b): self.files[b] = self.files.pop(a)
    def mkd(self, p): pass
    def cwd(self, p): pass
    def delete(self, p): self.files.pop(p, None)


def run_sync(L, files, state=None):
    fake = FakeFTP(files)
    FS.ftplib = types.SimpleNamespace(FTP=lambda *a, **k: fake, error_perm=Exception)
    with open(os.path.join(L, 'ftp.json'), 'w') as f: json.dump({'host': 'h', 'user': 'u', 'pass': 'p'}, f)
    js = {'ftp_state.json': state or {}}; pub = {}
    jload = lambda n, d: js.get(n, d); jsave = lambda n, v: js.__setitem__(n, v)
    r = FS.run(L, lambda *a: None, jload, jsave, lambda n, o: pub.__setitem__(n, o), lambda fid, raw: pub.__setitem__('f/' + fid, len(raw)) or True,
               datetime.datetime(2026, 11, 28, 12, 0))
    return r, js, pub, fake


def test_budget_counts_only_current_files_and_preview_size():
    L = tempfile.mkdtemp()
    files = {'/catalog/products/1/photos/main_a.jpg': b'x' * 1000, '/catalog/products/2/photos/main_b.jpg': b'y' * 1000}
    old = {'pub': {'deadbeef' * 3: '/gone.jpg'}, 'psz': {'deadbeef' * 3: 10 ** 9}, 'bytes': 10 ** 10}   # убранный файл держал «лимит»
    FS.TOTAL_MAX = 1500                                             # хватает на одно превью из двух
    r, js, pub, _ = run_sync(L, files, old)
    st = js['ftp_state.json']
    assert 'deadbeef' * 3 not in st['pub'], 'превью убранного файла не должно занимать лимит'
    assert len(st['pub']) == 1 and st['bytes'] == 1000 and st['full'] is True, st
    FS.TOTAL_MAX = 12000 * 1024 * 1024; st['t'] = ''
    r, js, pub, _ = run_sync(L, files, st)
    assert len(js['ftp_state.json']['pub']) == 2 and js['ftp_state.json']['bytes'] == 2000


def test_unconvertible_moved_only_next_to_shown():
    L = tempfile.mkdtemp(); big = b'p' * (FX.BIG + 10)
    files = {'/infographic/A/a.psd': big, '/infographic/A/a.jpg': b'j' * 100, '/infographic/B/b.psd': big, '/infographic/C/c.7z': big}
    fake = FakeFTP(files); items = []
    for p, b in files.items(): items.append({'p': p, 's': len(b), 'm': ''})
    js = {'ftp_shrink.json': {'err': {'/infographic/A/a.psd': {'e': 'RuntimeError: не ужалось', 'n': 1, 'perm': True},
                                      '/infographic/B/b.psd': {'e': 'RuntimeError: не ужалось', 'n': 1, 'perm': True}}}}
    FX._pil = lambda st, log: True
    r = FX.run(fake, items, L, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), '2026-11-28T12:00')
    assert '/Большие файлы/infographic/A/a.psd' in fake.files and '/infographic/A/a.psd' not in fake.files, 'рядом есть выложенная картинка — переносим'
    assert '/infographic/B/b.psd' in fake.files, 'единственный экземпляр картинки — не трогаем'
    assert '/Большие файлы/infographic/C/c.7z' in fake.files, '7z — переносом'
    assert any('b.psd' in e[0] for e in r['err_list'])


def test_ftp_put_uploads_and_removes_job():
    import base64, hashlib, ftp_put as FP
    L = tempfile.mkdtemp(); os.makedirs(os.path.join(L, 'code'))
    a, b = b'jpg-a' * 10, b'jpg-b' * 7
    job = {'id': 'visual-1', 'files': [{'p': '/visual/Адель/a.jpg', 's': len(a), 'sha': hashlib.sha256(a).hexdigest(), 'b64': base64.b64encode(a).decode()},
                                        {'p': '/visual/Амби/b.jpg', 's': len(b), 'sha': hashlib.sha256(b).hexdigest(), 'b64': base64.b64encode(b).decode()}]}
    jp = os.path.join(L, 'code', 'ftp_put_visual-1.json'); json.dump(job, open(jp, 'w'), ensure_ascii=False)
    fake = FakeFTP({'/visual/Амби/b.jpg': b'other'}); js = {}
    r = FP.run(fake, L, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), '2026-11-28T12:00')
    assert fake.files['/visual/Адель/a.jpg'] == a
    assert fake.files['/visual/Амби/b.jpg'] == b'other', 'чужой файл не перезаписывается'
    assert not os.path.exists(jp) and 'visual-1' in js['ftp_put.json']['done'], 'чужой файл — ошибка в отчёте, задание закрыто'
    assert any('b.jpg' in e[0] for e in r['err_list'])


if __name__ == '__main__':
    test_budget_counts_only_current_files_and_preview_size(); test_unconvertible_moved_only_next_to_shown(); test_ftp_put_uploads_and_removes_job(); print('ok')
