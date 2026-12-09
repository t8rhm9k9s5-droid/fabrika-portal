#!/usr/bin/env python3
"""30.11.2026, Т. В. (опрос): «зачем файлы и на диске, и на FTP» — в облаке держим только инфографику, которая стоит в карточках
(assort/info_all.json, info_add.json, photo_add.json). Остальные скачанные файлы /infographic/ удаляются, их путь и метка FTP —
в seen.json (fsu_ftp_fetch.py их больше не качает, пока файл на FTP не изменится). 
  python3 fsu_cache_prune.py <ftp idx.json> [--dry]"""
import sys, os, json, re, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import info_man as IM; MAN = IM.load(); n2 = b2 = 0
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, 'ftp_extra'); DRY = '--dry' in sys.argv
IDX = {x['p']: x.get('m') for x in json.load(open(sys.argv[1], encoding='utf-8'))['items'] if not x.get('d')}
keep = set()
for fn in ('info_all.json', 'info_add.json', 'photo_add.json'):
    p = os.path.join(H, 'assort', fn)
    if os.path.exists(p): keep |= {os.path.realpath(m) for m in re.findall(r'/home/claude/fabrika/work/fsu/ftp_extra/[^"\\\\]+', open(p, encoding='utf-8').read())}
SEENP = os.path.join(H, 'seen.json'); seen = json.load(open(SEENP, encoding='utf-8')) if os.path.exists(SEENP) else {}
root = os.path.join(OUT, 'infographic'); n = b = 0; now = time.time()
for d, _, fs in os.walk(root):
    for f in fs:
        fp = os.path.join(d, f); ftp = '/' + os.path.relpath(fp, OUT)
        if os.path.realpath(fp) in keep:
            # 07.12.2026, Т. В. (опрос «Место»: «Перевести и удалить»): и инфографику карточек — после обработки в кэш фото — удаляем, ключ в опись
            st = os.stat(fp); rp = os.path.realpath(fp)
            k = hashlib.md5(('%s|%d|%d' % (rp, st.st_size, int(st.st_mtime))).encode()).hexdigest()[:16]
            if not IM.in_cache(k): continue   # ещё не обработан сборкой — оставить
            MAN[rp] = {'k': k, 'h': int(open(os.path.join(IM.CACHE, 'h', k + 'v2')).read()), 'm': IDX.get(ftp)}
            n2 += 1; b2 += st.st_size
            if not DRY: os.remove(fp)
            continue
        sz = os.path.getsize(fp); n += 1; b += sz
        if not DRY:
            if ftp in IDX: seen[ftp] = IDX[ftp]
            os.remove(fp)
if not DRY:
    for d, ds, fs in sorted(os.walk(root), key=lambda t: -len(t[0])):
        if d != root and not os.listdir(d): os.rmdir(d)
    json.dump(seen, open(SEENP + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False); os.replace(SEENP + '.tmp', SEENP)
    IM.save(MAN)
print(json.dumps({'удалено' if not DRY else 'к удалению': n, 'МБ': b // 2 ** 20, 'в карточках': len(keep), 'seen': len(seen), 'карточных в кэш': n2, 'МБ карточных': b2 // 2 ** 20, 'в описи': len(MAN)}, ensure_ascii=False))
