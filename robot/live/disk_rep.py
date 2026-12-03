# «Фабрика» — место на хостинге reg.ru (30.11.2026, Т. В.: «проверим на хостинге, что можно удалить»).
# Раз в сутки (и по первому запуску после выкладки): размер папок домашнего каталога до глубины 3, самые крупные 40 + свободно/занято диска.
# Только считает — ничего не удаляет. Python 3.6.
import os, shutil, time

def _size(p, budget):
    tot = 0
    for root, dirs, files in os.walk(p, onerror=lambda e: None):
        if time.time() > budget: return tot, False
        for f in files:
            try: tot += os.lstat(os.path.join(root, f)).st_size
            except OSError: pass
    return tot, True

def run(L, log, jload, jsave, now):
    st = jload('disk_rep.json', {})
    if st.get('day') == now().strftime('%Y-%m-%d') and st.get('top'): return {k: st.get(k) for k in ('t', 'free_mb', 'used_mb', 'top', 'full')}
    home = os.path.dirname(L); budget = time.time() + 60; rows = []; full = True
    try: du = shutil.disk_usage(home); free, used = du.free // 2 ** 20, du.used // 2 ** 20
    except Exception: free = used = None
    def walk(p, depth):
        nonlocal full
        try: ents = [e for e in os.scandir(p) if e.is_dir(follow_symlinks=False)]
        except OSError: return
        for e in ents:
            s, ok = _size(e.path, budget); full = full and ok
            rows.append([os.path.relpath(e.path, home), s // 2 ** 20])
            if depth < 3 and s > 50 * 2 ** 20: walk(e.path, depth + 1)
    walk(home, 1)
    rows.sort(key=lambda r: -r[1])
    st = {'day': now().strftime('%Y-%m-%d'), 't': now().strftime('%Y-%m-%dT%H:%M'), 'free_mb': free, 'used_mb': used, 'top': rows[:40], 'full': full}
    jsave('disk_rep.json', st); log('место на хостинге: занято', used, 'МБ, свободно', free, 'МБ')
    return {k: st.get(k) for k in ('t', 'free_mb', 'used_mb', 'top', 'full')}
