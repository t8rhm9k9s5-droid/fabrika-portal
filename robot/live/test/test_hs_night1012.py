# 10.12.2026 аудит: hs.bin ночью — на Диск не чаще раза в час, днём — каждый раз, когда изменился
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bots_drive as BD
P = []
class G:
    @staticmethod
    def put_file(L, name, data, mime, folder): P.append(name); return {'ok': True, 'id': 'x'}
BD.GD = G
cnt = [0]
def src(L, SITE, name, kind):
    if name != 'hs.bin': return None
    cnt[0] += 1; return b'hs %d' % cnt[0]
BD._read_src = src; BD._queue_json = lambda L, q: None
st = {'sent': {}}; res = {'skipped': 0, 'err': []}
night = [True]; BD._night = lambda ts=None: night[0]
BD._upload('/tmp', '/tmp', st, res, time.time() + 60, print); assert P == ['hs.bin'], P
BD._upload('/tmp', '/tmp', st, res, time.time() + 60, print); assert P == ['hs.bin'], P            # ночью через 10 мин — нет
st['sent']['hs.bin']['ts'] -= 3700
BD._upload('/tmp', '/tmp', st, res, time.time() + 60, print); assert P == ['hs.bin'] * 2, P        # через час — да
night[0] = False
BD._upload('/tmp', '/tmp', st, res, time.time() + 60, print); assert P == ['hs.bin'] * 3, P        # днём — сразу
print('ALL OK')
