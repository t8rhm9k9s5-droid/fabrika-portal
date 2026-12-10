"""28.11.2026 (агент szhatie): сжатые копии st/z/ для ВСЕХ файлов данных (live.py ZNAMES = None, zput, zsync). Без сети, тестовые ключи.
Запуск (Python 3.6+): python3 -W ignore out/code/test/test_zall.py — собирает макет кода робота во временной папке:
модули из /home/claude/app_build/host/live (только чтение), поверх — out/code/live.py; mock_home.py — из app_build/host/live/test."""
import base64, hashlib, hmac, json, os, shutil, sys, tempfile, time, zlib

SRC = '/home/claude/app_build/host/live'
MINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # out/code
W = tempfile.mkdtemp(prefix='zall_'); import atexit; atexit.register(shutil.rmtree, W, True)
CODE = os.path.join(W, 'live')
shutil.copytree(SRC, CODE, ignore=shutil.ignore_patterns('*.before*', '__pycache__', 'data'))
shutil.copy(os.path.join(MINE, 'live.py'), os.path.join(CODE, 'live.py'))
sys.path.insert(0, os.path.join(CODE, 'test'))
import mock_home as MH
assert MH.HERE == CODE, MH.HERE

ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', passwords=False)
live = MH.load_live(M)
assert os.path.dirname(live.__file__) == M['C'], live.__file__                # live.py — из макета (наша правка)
MH.Rec().hook(live)
KL, KO = bytes.fromhex(MH.KL), bytes.fromhex(MH.KO)
ST = os.path.join(M['SITE'], 'st'); Z = os.path.join(ST, 'z')
rd = lambda p: open(p).read()
def st(n): return MH.unseal(rd(os.path.join(ST, n)), KL)
def z(n): return MH.unseal(rd(os.path.join(Z, n)), KL)
ex = lambda *p: os.path.exists(os.path.join(*p))
nsk = lambda o: {k: v for k, v in o.items() if k != '_sk'}   # 05.12.2026: sales/recl — метка пары с файлом владельца (SEC_SPLIT)
big = {'v': 1, 't': '2026-11-28T12:00', 'items': [{'p': '/Склад/Отчёт %d.xlsx' % i, 's': 1000 + i, 'd': '2026-11-%02d' % (i % 28 + 1)} for i in range(3000)]}

print('1. publish: сжатая копия у всех файлов ключом сайта, прежний st/<имя> на месте')
check(live.ZNAMES is None and live.ZLIVE, 'ZNAMES = None (все), ZLIVE включён')
for n in ('ls.bin', 'sales.bin', 'ftp_idx.bin', 'recl.bin', 'smv.bin', 'promises.bin', 'hs.bin'):
    assert live.publish(n, big) is True
    assert rd(os.path.join(ST, n)).startswith('T14B1.') and nsk(st(n)) == big, n
    assert rd(os.path.join(Z, n)).startswith('T14B2.') and nsk(z(n)) == big, n
check(True, 'ls, sales, ftp_idx, recl, smv, promises, hs: st/ — T14B1 = данные, st/z/ — T14B2 = те же данные')
a, b = os.path.getsize(os.path.join(ST, 'ftp_idx.bin')), os.path.getsize(os.path.join(Z, 'ftp_idx.bin'))
check(b * 5 < a, 'сжатая копия меньше в %.0f раз (%d → %d байт)' % (a / b, a, b))
check(oct(os.stat(os.path.join(Z, 'ftp_idx.bin')).st_mode & 0o777) == '0o644', 'права копии 644 (как у st/<имя>)')
check(not [x for x in os.listdir(Z) if x.endswith('.tmp')], 'временных файлов не осталось')

print('2. файлы владельца и выгрузки — без сжатой копии (ключ владельца, страницы их не читают)')
live.publish('gl.bin', {'x': 1}); live.publish('exp_1c_test.bin', {'x': 2})
check(MH.unseal(rd(os.path.join(ST, 'gl.bin')), KO) == {'x': 1} and MH.unseal(rd(os.path.join(ST, 'gl.bin')), KL) is None, 'gl.bin — ключом владельца')
check(not ex(Z, 'gl.bin') and not ex(Z, 'exp_1c_test.bin'), 'st/z/gl.bin и st/z/exp_1c_test.bin нет')

print('3. копия не записалась — старая удаляется (страницы берут прежний файл, а не вчерашнюю копию)')
s2 = live.seal2
live.seal2 = lambda *a, **k: (_ for _ in ()).throw(OSError(28, 'No space left on device'))
check(live.publish('sales.bin', {'new': 1}) is True and nsk(st('sales.bin')) == {'new': 1}, 'сбой сжатия — publish всё равно True, st/sales.bin новый')
check(not ex(Z, 'sales.bin') and not [x for x in os.listdir(Z) if x.endswith('.tmp')], 'st/z/sales.bin (старый) удалён, .tmp нет')
live.seal2 = s2

print('4. zsync: копии для файлов, которые положил не publish(), и для «догнать» после выкладки')
open(os.path.join(ST, 'poruch.bin'), 'w').write(live.seal({'poruch': [1, 2, 3]}, KL))        # как bots_drive._store (файл с Диска, T14B1)
open(os.path.join(ST, 'kb.bin'), 'w').write(live.seal({'kb': 1}, bytes.fromhex('55' * 32)))   # чужой ключ (бот)
open(os.path.join(ST, 'ev.bin'), 'w').write(live.seal({'ev': 1}, KO))                         # ключ владельца
open(os.path.join(ST, 'broken.bin'), 'w').write('не T14')
n = live.zsync()
check(z('poruch.bin') == {'poruch': [1, 2, 3]}, 'poruch.bin → st/z/poruch.bin (= данные)')
check(nsk(z('sales.bin')) == {'new': 1}, 'sales.bin, у которого копия пропала в п. 3, — копия восстановлена')
check(not ex(Z, 'kb.bin') and not ex(Z, 'ev.bin') and not ex(Z, 'broken.bin') and not ex(Z, 'gl.bin'), 'чужой ключ, ключ владельца, не T14 — без копии, без ошибки')
check(n == 2, 'сделано 2 копии (poruch, sales): %s' % n)
check(live.zsync() == 0, 'второй прогон — 0: копии свежие')
time.sleep(0.05); open(os.path.join(ST, 'poruch.bin'), 'w').write(live.seal({'poruch': [4]}, KL))
check(live.zsync() == 1 and z('poruch.bin') == {'poruch': [4]}, 'poruch.bin обновился с Диска — копия переделана')
# файл поменялся, пока делалась копия — копия удаляется (её сделает следующий прогон)
time.sleep(0.05); open(os.path.join(ST, 'poruch.bin'), 'w').write(live.seal({'poruch': [5]}, KL))
zp = live.zput
def zput_race(name, obj):
    r = zp(name, obj); time.sleep(0.02); open(os.path.join(ST, name), 'w').write(live.seal({'poruch': [6]}, KL)); return r
live.zput = zput_race
check(live.zsync() == 0 and not ex(Z, 'poruch.bin'), 'файл сменился во время копии — копия удалена')
live.zput = zp
check(live.zsync() == 1 and z('poruch.bin') == {'poruch': [6]}, 'следующий прогон — копия нового файла')

print('5. уборка: копия без файла, вне ZNAMES, при zlive.off — удаляется')
os.remove(os.path.join(ST, 'promises.bin')); live.zsync()
check(not ex(Z, 'promises.bin'), 'st/promises.bin удалён — st/z/promises.bin тоже')
live.ZNAMES = ('ls.bin', 'pf.bin', 'sales.bin', 'cam.bin', 'omts.bin', 'smvs.bin')           # откат к прежнему списку
live.publish('recl.bin', {'r': 1})
check(nsk(st('recl.bin')) == {'r': 1}, 'откат: publish пишет st/recl.bin как раньше')
live.zsync()
check(not ex(Z, 'recl.bin'), 'откат: zsync (участок bots, раз в 10 мин) убрал копию recl.bin — вчерашней не останется')
check(sorted(x for x in os.listdir(Z) if x.endswith('.bin')) == ['ls.bin', 'sales.bin'], 'откат: zsync оставил копии только из списка 6 файлов: %s' % sorted(os.listdir(Z)))
live.ZNAMES = None; live.zsync()
check(ex(Z, 'recl.bin') and ex(Z, 'ftp_idx.bin') and ex(Z, 'poruch.bin'), 'снова ZNAMES = None — zsync вернул копии всех')
live.ZLIVE = False
live.publish('ls.bin', {'off': 1})
check(st('ls.bin') == {'off': 1} and not ex(Z, 'ls.bin'), 'zlive.off: publish пишет st/ls.bin и удаляет st/z/ls.bin')
check(live.zsync() == 0 and not [x for x in os.listdir(Z) if x.endswith('.bin')], 'zlive.off: zsync убрал все копии (страницы читают st/)')
live.ZLIVE = True; live.zsync()

print('6. участок bots вызывает zsync сразу после обмена с Диском (и при флаге bots_off)')
class BD:
    @staticmethod
    def run(*a): open(os.path.join(ST, 'poruch.bin'), 'w').write(live.seal({'poruch': [7]}, KL)); return {'state': 'ok'}
    @staticmethod
    def off(code): return True
sys.modules['bots_drive'] = BD
time.sleep(0.05)
r = live.lane_bots()
check(r.get('bots_off') and r.get('zsync') == 1 and z('poruch.bin') == {'poruch': [7]}, 'lane_bots: status.zsync = 1, st/z/poruch.bin свежий')

print('7. формат T14B2 читается тем же способом, что live.js (zlib deflate, ключи t14-enc / t14-mac)')
t = rd(os.path.join(Z, 'ftp_idx.bin')); bb = base64.b64decode(t[6:]); nonce, tag, ct = bb[:16], bb[16:48], bb[48:]
ke = hmac.new(KL, b't14-enc', hashlib.sha256).digest(); km = hmac.new(KL, b't14-mac', hashlib.sha256).digest()
ks = b''.join(hmac.new(ke, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((len(ct) + 31) // 32))
raw = bytes(x ^ y for x, y in zip(ct, ks))
check(hmac.compare_digest(hmac.new(km, nonce + ct, hashlib.sha256).digest(), tag) and raw[:1] == b'\x78', 'подпись ключом t14-mac, внутри zlib (0x78…) — DecompressionStream("deflate")')
check(json.loads(zlib.decompress(raw).decode('utf-8')) == big, 'распаковка = данные')

print('ok', ok)
