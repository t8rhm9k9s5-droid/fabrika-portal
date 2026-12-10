"""10.12.2026 ревью P3-1…P3-6, P3-8: ftp_shrink.py / ftp_put.py. FTP — заглушка (550 на отсутствующий файл, как ProFTPD).
Запуск: cd live && python3 -I test/test_rev1012_ftp.py"""
import base64, ftplib, io, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ftp_shrink as FX, ftp_put as FP


class F:
    def __init__(self, files): self.files = dict(files); self.ascii = True; self.fail_rename_tp = False; self.cmds = []
    def voidcmd(self, c): self.cmds.append(c); self.ascii = (c != 'TYPE I')
    def retrbinary(self, cmd, cb): cb(self.files[cmd[5:]])
    def storbinary(self, cmd, bio): self.files[cmd[5:]] = bio.read()
    def size(self, p):
        if self.ascii: raise ftplib.error_perm('550 SIZE not allowed in ASCII mode')
        if p in self.files: return len(self.files[p])
        raise ftplib.error_perm('550 нет файла')
    def rename(self, a, b):
        if self.fail_rename_tp and (a.endswith('.shrinkpart') or getattr(self, 'dead', False)): self.dead = True; raise EOFError('связь оборвалась')
        self.files[b] = self.files.pop(a)
    def mkd(self, p): pass
    def delete(self, p): self.files.pop(p, None)


def go(fake, js, L):
    items = [{'p': p, 's': len(b), 'm': ''} for p, b in fake.files.items()]
    return FX.run(fake, items, L, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), '2026-12-10T12:00')


FX._pil = lambda st, log: True
FX.shrink_image_file = lambda path, ext, side=FX.SIDE, limit=FX.BIG: b'J' * 1000
big = b'x' * (FX.BIG + 10)
L = tempfile.mkdtemp()
# P3-1 + P3-5: тяжёлое DSC_0001.JPG — на том же месте, оригинал в «Большие файлы»; без TYPE I раньше SIZE падал
f = F({'/foto/DSC_0001.JPG': big, '/foto/b.jpeg': big}); js = {}
r = go(f, js, L)
assert 'TYPE I' in f.cmds
assert f.files.get('/foto/DSC_0001.JPG') == b'J' * 1000 and '/Большие файлы/foto/DSC_0001.JPG' in f.files, sorted(f.files)
assert f.files.get('/foto/b.jpeg') == b'J' * 1000 and '/foto/b.jpg' not in f.files, sorted(f.files)
print('  ✓ P3-1, P3-5: .JPG и .jpeg — то же имя, SIZE в двоичном режиме')
# P3-2: обрыв между переименованиями → следующий запуск доделывает
f = F({'/foto/c.jpg': big}); f.ascii = False; f.fail_rename_tp = True; js = {}
go(f, js, L)
assert '/foto/c.jpg' not in f.files and '/foto/c.jpg.shrinkpart' in f.files
st = js['ftp_shrink.json']; assert '/foto/c.jpg' in st.get('pend', {}), st
f.fail_rename_tp = False; f.dead = False; r = go(f, js, L)
assert f.files.get('/foto/c.jpg') == b'J' * 1000 and not js['ftp_shrink.json']['pend'], sorted(f.files)
print('  ✓ P3-2: прерванная подмена доделана на следующем запуске')
# P3-3: сетевой обрыв — выход из цикла без счёта ошибки файлу
f = F({'/v/a.jpg': big, '/v/b.jpg': big}); f.ascii = False; js = {}
def boom(cmd, cb): raise EOFError('обрыв')
f.retrbinary = boom
r = go(f, js, L)
assert not js['ftp_shrink.json']['err'] and js['ftp_shrink.json'].get('net'), js['ftp_shrink.json']
f2 = F({'/v/huge.mp4': b'v'}); f2.ascii = False; js = {}
r = FX.run(f2, [{'p': '/v/huge.mp4', 's': FX.VIDEO_MAX + 1, 'm': ''}], L, lambda *a: None, lambda n, d: js.get(n, d), lambda n, v: js.__setitem__(n, v), 't')
assert js['ftp_shrink.json']['err']['/v/huge.mp4']['perm'], js
print('  ✓ P3-3: обрыв связи — без ошибки файлу; огромное видео — «не трогаю»')
# P3-4: неужимаемая картинка переносится только рядом с выложенной с тем же именем; видео — никогда
f = F({'/i/a.psd': big, '/i/z.jpg': b'j' * 100, '/i/m.mp4': big}); f.ascii = False
js = {'ftp_shrink.json': {'err': {'/i/a.psd': {'e': 'RuntimeError', 'n': 1, 'perm': True}, '/i/m.mp4': {'e': 'RuntimeError', 'n': 1, 'perm': True}}}}
go(f, js, L)
assert '/i/a.psd' in f.files and '/i/m.mp4' in f.files, sorted(f.files)
print('  ✓ P3-4: без опубликованной картинки с тем же именем — не переносится')
# P3-6: новый тяжёлый файл по тому же пути ужимается снова
f = F({'/r/d.png': big + b'2'}); f.ascii = False
js = {'ftp_shrink.json': {'done': {'/r/d.png': {'to': '/Большие файлы/r/d.png', 's': len(big), 't': 'old', 'new': '/r/d.jpg', 'ns': 1000}}}}
go(f, js, L)
assert '/r/d.png' not in f.files, sorted(f.files)
print('  ✓ P3-6: тот же путь, другой размер — ужимается')
# ftp_put: P3-8 битое задание не останавливает очередь; P3-5 ошибка SIZE ≠ «файла нет»
os.makedirs(os.path.join(L, 'code'), exist_ok=True)
a = b'abc' * 10
json.dump({'id': 'j1', 'files': [{'p': '/x/bad.jpg', 's': 'много'}, {'p': '/x/a.jpg', 's': len(a), 'b64': base64.b64encode(a).decode()}]}, open(os.path.join(L, 'code', 'ftp_put_j1.json'), 'w'))
f = F({}); jsp = {}
r = FP.run(f, L, lambda *a: None, lambda n, d: jsp.get(n, d), lambda n, v: jsp.__setitem__(n, v), 't')
assert f.files.get('/x/a.jpg') == a and r['errors'] >= 1, (r, sorted(f.files))
f = F({'/y/a.jpg': b'old'}); f.ascii = False
f.size = lambda p: (_ for _ in ()).throw(ftplib.error_temp('421 timeout'))
json.dump({'id': 'j2', 'files': [{'p': '/y/a.jpg', 's': len(a), 'b64': base64.b64encode(a).decode()}]}, open(os.path.join(L, 'code', 'ftp_put_j2.json'), 'w'))
r = FP.run(f, L, lambda *a: None, lambda n, d: jsp.get(n, d), lambda n, v: jsp.__setitem__(n, v), 't')
assert f.files['/y/a.jpg'] == b'old', 'при ошибке SIZE чужой файл не перезаписан'
print('  ✓ P3-8, P3-5 (ftp_put)')
print('ALL OK')
