"""«Фабрика»: доступ к порталу по группам (15.11.2026; tasks/access_launch.md).
   Страницы групп шифруются ключом набора групп (a «set»: «sales», «prod+sales», …) вместо ключа сайта.
   Ключ набора = HMAC-SHA256(gsec, «set:<набор>:<эпоха>»); gsec живёт только в enc_secret.json (наружу не уходит).
   Человек получает в k/<id>.bin ключ сайта и ключи всех наборов, где есть хоть одна его группа (с учётом implies).
   Уволенного блокируют: эпоха наборов его групп растёт → новые ключи → остальным они приходят в k/*.bin при следующей выкладке.
   Группы человека: keyring (поле g у пользователя, когда его заведёт «Управление») или access_people.json (id → группы) рядом."""
import os, json, hmac, hashlib, secrets, pathlib

MAP = os.environ.get('T14_ACCESS_MAP') or '/home/claude/build/access_map.json'
PEOPLE = os.environ.get('T14_ACCESS_PEOPLE') or '/home/claude/app_build/access_people.json'


def load_map():
    return json.loads(pathlib.Path(MAP).read_text(encoding='utf-8'))


def is_on(amap=None):
    if os.environ.get('T14_ACCESS') in ('0', '1'): return os.environ['T14_ACCESS'] == '1'
    return bool((amap or load_map()).get('on'))


def set_id(groups): return '+'.join(sorted(set(groups)))


def set_of(rel, amap):
    """набор групп для пути сайта или None (общий раздел — ключ сайта)"""
    g = amap.get('pages', {}).get(rel)
    if g: return set_id(g)
    # 10.12.2026 (ревью SITE-4): самый длинный подходящий префикс («docs/hr/» важнее «docs/»), а не первый по порядку в JSON
    for pre, g in sorted(amap.get('prefixes', {}).items(), key=lambda x: -len(x[0])):
        if rel.startswith(pre): return set_id(g)
    return None


def expand(groups, amap):
    out, todo = set(), list(groups or [])
    while todo:
        g = todo.pop()
        if g in out: continue
        out.add(g); todo.extend(amap.get('implies', {}).get(g, []))
    return out


def ensure_secret(S):
    """gsec и эпохи наборов в enc_secret.json; True — если S поменялся (вызывающий сохраняет)"""
    ch = False
    if not S.get('gsec_hex'): S['gsec_hex'] = secrets.token_hex(32); ch = True
    if not isinstance(S.get('gepoch'), dict): S['gepoch'] = {}; ch = True
    return ch


def set_key(S, sid):
    ep = int(S.get('gepoch', {}).get(sid, 0))
    return hmac.new(bytes.fromhex(S['gsec_hex']), ('set:%s:%d' % (sid, ep)).encode(), hashlib.sha256).digest()


def people_groups(kr):
    """id → группы: объединение поля g из keyring и access_people.json (ключи на «_» — пометки, не люди)"""
    local = {}
    if os.path.exists(PEOPLE):
        try: local = json.loads(pathlib.Path(PEOPLE).read_text(encoding='utf-8'))
        except Exception as e: print('access_people.json:', e)
    out = {}
    for u in (kr or {}).get('users', []):
        g = [x for x in (u.get('g') if isinstance(u.get('g'), list) else []) + (local.get(u.get('id')) if isinstance(local.get(u.get('id')), list) else []) if isinstance(x, str)]   # 10.12.2026 (аудит): пустое g на сервере («Пустить» заводит g:[]) больше не затирает группы из access_people.json — объединение
        if g: out[u['id']] = sorted(set(g))
    return out


def person_sets(groups, all_sets, amap):
    mine = expand(groups, amap)
    return sorted(s for s in all_sets if mine & set(s.split('+')))


def payload(M, groups, all_sets, S, amap):
    """содержимое k/<id>.bin: 32 байта ключа сайта, дальше JSON {набор: ключ hex} (старый формат — только 32 байта)"""
    if not groups: return M
    sets = {s: set_key(S, s).hex() for s in person_sets(groups, all_sets, amap)}
    return M + json.dumps(sets, separators=(',', ':')).encode() if sets else M


def block(S, groups_of_person, amap):
    """блокировка уволенного: новые эпохи всех наборов, которые он открывал"""
    mine = expand(groups_of_person, amap)
    for sid in {set_id(g) for g in list(amap.get('pages', {}).values()) + list(amap.get('prefixes', {}).values())}:
        if mine & set(sid.split('+')): S.setdefault('gepoch', {})[sid] = int(S['gepoch'].get(sid, 0)) + 1


def pull_keyring(path, timeout=40):
    """10.12.2026: личные входы с сервера (?op=keyring, адрес — push/push_config.json) → path (права 600) для build_enc (T14_KEYRING).
       shared всегда True: ключ сайта НЕ меняется, пока Т. В. не выключит общий пароль по плану (то, что сказал сервер, — в shared_server).
       Адрес и ключи не печатаются. Возврат: (True, строка для журнала) или (False, причина) — тогда файла нет и сборка идёт как раньше."""
    import urllib.request, time
    try:
        url = json.loads(pathlib.Path('/home/claude/push/push_config.json').read_text())['url']
        d = json.loads(urllib.request.urlopen(url + ('&' if '?' in url else '?') + 'op=keyring', timeout=timeout).read())
        if not (isinstance(d, dict) and d.get('ok') and isinstance(d.get('users'), list) and isinstance(d.get('now'), (int, float))): raise ValueError('ответ сервера не похож на список входов')
        if abs(time.time() * 1000 - d['now']) > 3600e3: raise ValueError('время сервера расходится больше чем на час')
        d['users'] = [u for u in d['users'] if isinstance(u, dict) and isinstance(u.get('id'), str) and isinstance(u.get('seal'), str)]
        d['shared_server'] = d.get('shared'); d['shared'] = True
        tmp = path + '.tmp'
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f: json.dump(d, f)
        os.chmod(tmp, 0o600); os.replace(tmp, path)
        return True, 'личные входы: %d с сервера (rev %s; на сервере общий пароль %s — ключ сайта не меняю)' % (len(d['users']), d.get('rev'), 'включён' if d['shared_server'] else 'выключен')
    except Exception as e:
        try: os.remove(path)
        except OSError: pass
        return False, 'личные входы: сервер недоступен (%s) — сборка как раньше, без k/*.bin' % type(e).__name__


if __name__ == '__main__':
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == 'pull':
        ok, msg = pull_keyring(sys.argv[2]); print(msg); sys.exit(0 if ok else 3)
    print(__doc__)
