# 05.12.2026, Т. В.: «ФТП ты фотки не забрал, забирай все фотки» (отменяет «качать только нужное» 30.11 для фото).
# visual/, projects/, infographic/ (кроме папки Сотрудник63) — оригиналы в ftp_extra/<путь>;
# infographic/Сотрудник20 Сотрудник63 (9,6 тыс. файлов, 8 ГБ) — сжатые копии 1600 px WebP в ftp_small/<путь>.webp (диск облака ограничен).
import os, sys, json, subprocess, io, concurrent.futures as CF, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
src = open(os.path.join(HERE, 'fsu_ftp_fetch.py'), encoding='utf-8').read().split('IDX = json.load')[0]
ns = {'__file__': os.path.join(HERE, 'fsu_ftp_fetch.py'), '__name__': 'ff'}; exec(src, ns); unseal = ns['unseal']
from PIL import Image
IDX = json.load(open(os.path.join(HERE, 'ftp_idx/idx.json'), encoding='utf-8'))
COPY = '/home/claude/build/fsu/upload/als-1c'
img = [x for x in IDX['items'] if not x.get('d') and x.get('id') and x['p'].lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]
def small(p): return p.startswith('/infographic/Сотрудник20 Сотрудник63')
def dst(x): return os.path.join(HERE, 'ftp_small', x['p'].lstrip('/')) + '.webp' if small(x['p']) else os.path.join(HERE, 'ftp_extra', x['p'].lstrip('/'))
import info_man as _IM; _MAN = _IM.load()   # ревью 10.12 (P4-63): удалённое после обработки (опись) не качать снова, пока кэш на месте
want = [x for x in img if not os.path.exists(COPY + x['p']) and not os.path.exists(dst(x)) and not (os.path.realpath(dst(x)) in _MAN and _IM.in_cache(_MAN[os.path.realpath(dst(x))]['k']))]
want.sort(key=lambda x: small(x['p']))   # сначала visual/projects/прочая инфографика
def one(x):
    d = dst(x)
    for i in range(4):
        r = subprocess.run(['curl', '-s', '-f', '-m', '120', 'https://techfabrikant.ru/st/f/%s.bin' % x['id']], capture_output=True)
        if r.returncode == 0:
            try: b = unseal(r.stdout.decode())
            except Exception: return 'ошибка'
            os.makedirs(os.path.dirname(d), exist_ok=True)
            if small(x['p']):
                try:
                    im = Image.open(io.BytesIO(b)); im.thumbnail((1600, 1600))
                    if im.mode not in ('RGB', 'RGBA'): im = im.convert('RGB')
                    im.save(d + '.tmp', 'WEBP', quality=82); os.replace(d + '.tmp', d)
                except Exception: return 'не картинка'
            else:
                open(d + '.tmp', 'wb').write(b); os.replace(d + '.tmp', d)
            return 'скачан'
    return 'нет'
res = collections.Counter(); n = 0
with CF.ThreadPoolExecutor(6) as ex:
    for r in ex.map(one, want):
        res[r] += 1; n += 1
        if n % 500 == 0: print(n, '/', len(want), dict(res), flush=True)
print(json.dumps({'всего': len(want), **res}, ensure_ascii=False))
