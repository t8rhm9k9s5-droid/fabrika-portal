"""07.12.2026, Т. В. (опрос «Место»: «Перевести и удалить»): исходники инфографики (/infographic/ с FTP) в облаке не держим —
после обработки сборкой они живут только в кэше фото (work/fsu2/cache, ключ = md5(путь|размер|время)). Опись удалённых:
assort/info_cached.json {путь: {"k": ключ, "h": dhash, "m": метка FTP}} — по ней build_new берёт готовый кэш без файла,
fsu_info_all не качает файл заново (пока не изменился на FTP и кэш на месте)."""
import os, json
H = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(H, 'assort', 'info_cached.json')
CACHE = '/home/claude/fabrika/work/fsu2/cache'
def load():
    try: return json.load(open(P, encoding='utf-8'))
    except (OSError, ValueError): return {}
def save(d):
    json.dump(d, open(P + '.tmp', 'w', encoding='utf-8'), ensure_ascii=False); os.replace(P + '.tmp', P)
def in_cache(k):
    return all(os.path.exists(os.path.join(CACHE, s, k + 'v2.webp')) for s in ('i2', 'm2', 't2')) and os.path.exists(os.path.join(CACHE, 'h', k + 'v2'))
