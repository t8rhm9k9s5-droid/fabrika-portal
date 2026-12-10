"""07.12.2026 (Т. В.: «да, удали старый кэш»): удалить из кэша фото work/fsu2/cache файлы, на которые не ссылается текущая сборка build/fsu (данные n/d).
Сайт на хостинге не затрагивается. python3 prune_cache.py [--go]"""
import os, re, glob, sys
B = '/home/claude/build/fsu'; C = '/home/claude/fabrika/work/fsu2/cache'
used = set()
for f in glob.glob(B + '/n/d/**/*.json', recursive=True):
    used.update(re.findall(r'[0-9a-f]{16}(?:v2)?', open(f, encoding='utf-8', errors='ignore').read()))
# ревью 10.12 (P4-63): кэш инфографики из описи (исходник удалён, assort/info_cached.json) — единственная копия: не удалять
sys.path.insert(0, '/home/claude/fabrika/work/fsu'); import info_man as IM
used.update(v['k'] + 'v2' for v in IM.load().values())
if len(used) < 5000: sys.exit('мало ключей в сборке (%d) — не чищу' % len(used))
n = sz = 0
for d in os.scandir(C):
    if not d.is_dir(): continue
    for f in os.scandir(d.path):
        if f.name.split('.')[0] not in used:
            n += 1; sz += f.stat().st_size
            if '--go' in sys.argv: os.remove(f.path)
print('ключей в сборке', len(used), '| лишних файлов', n, '| ГБ', round(sz / 1e9, 2), '| удалено' if '--go' in sys.argv else '| проба')
