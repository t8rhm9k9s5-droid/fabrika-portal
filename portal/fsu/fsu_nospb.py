"""10.12.2026 (решение Т. В.): офиса продаж в Санкт-Петербурге нет — склад «Санкт-Петербург» (остатки, saint-petersburg.xlsx) из копии сайта убираем.
clean(dir): правит index.html / old.html (карта запросов и строка склада), удаляет файл xlsx и его снимок ответа API. Повторный запуск безопасен."""
import os, re

_KEY = '/upload/als-1c/stores/saint-petersburg.xlsx'


def clean(d):
    n = 0
    for fn in ('index.html', 'old.html'):
        p = os.path.join(d, fn)
        if not os.path.isfile(p): continue
        t = open(p, encoding='utf-8').read(); t0 = t
        hs = re.findall(r'"[^"]*' + re.escape(_KEY) + r'[^"]*": "([0-9a-f]+)",? ?', t)
        t = re.sub(r'"[^"]*' + re.escape(_KEY) + r'[^"]*": "[0-9a-f]+",? ?', '', t)
        t = re.sub(r'\{"id":\d+,"name":"Санкт-Петербург","file":\{[^}]*saint-petersburg[^}]*\},"data":\[.*?\]\]\},', '', t, flags=re.S)
        if t != t0: open(p, 'w', encoding='utf-8').write(t); n += 1
        for h in hs:
            q = os.path.join(d, '_api', h + '.json')
            if os.path.isfile(q): os.remove(q)
    q = os.path.join(d, 'upload/als-1c/stores/saint-petersburg.xlsx')
    if os.path.isfile(q): os.remove(q); n += 1
    return n


if __name__ == '__main__':
    import sys
    print(clean(sys.argv[1]))
