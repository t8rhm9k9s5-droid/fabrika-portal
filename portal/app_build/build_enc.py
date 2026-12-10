"""Encrypted build of the web app for a public static host (GitHub Pages).
   python3 build_enc.py [--base /t14/] [--out DIR]
   Input: the PWA build (pwa/terekhina14, made by build_pwa.py). Output: DIR with
     index.html, login.html, 404.html — the public sign-in page (no site data in it);
     sw.js — service worker that decrypts on the device; manifest.webmanifest, icons/ — public;
     m.bin — encrypted map (path -> blob, type) and the lists of files to save on the device; b/*.bin — encrypted files.
   Crypto: key = PBKDF2-SHA256(password, salt, ITER) -> AES-256-GCM; each blob = iv(12) || ciphertext+tag.
   The iv of a file is derived from its path and content, so unchanged files keep the same blob name between versions.
   The password and salt live in enc_secret.json (never published)."""
import os, re, sys, json, hmac, hashlib, secrets, shutil, time, mimetypes
import pathlib   # 14.11.2026: чтение/запись файлов с закрытием (CodeQL py/file-not-closed)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
B = '/home/claude/app_build'
STAND = bool(os.environ.get('T14_ENC_SRC'))   # стенд: рабочие файлы сборки (enc_map, release_state, news) не трогаем
SRC = os.environ.get('T14_ENC_SRC') or f'{B}/pwa/terekhina14'   # 15.11.2026: стенд доступа по группам собирает из своей малой копии
ENC = os.environ.get('T14_ENC_TPL') or f'{B}/enc'   # 21.11.2026: стенд проверяет шаблоны из своей папки
SECRET = os.environ.get('T14_ENC_SECRET') or f'{B}/enc_secret.json'
ITER = 250000
args = sys.argv[1:]
BASE = args[args.index('--base') + 1] if '--base' in args else '/t14/'
OUT = args[args.index('--out') + 1] if '--out' in args else f'{B}/enc_out'

sys.path.insert(0, B); import acct as ACCT
if os.path.exists(SECRET): S = json.loads(pathlib.Path(SECRET).read_text())
else:
    abc = 'abcdefghjkmnpqrstuvwxyz23456789'
    S = {'password': 't14-' + '-'.join(''.join(secrets.choice(abc) for _ in range(4)) for _ in range(3)), 'salt': secrets.token_hex(16), 'iter': ITER}
    ACCT.save_enc_secret(S, SECRET)
# personal logins (22.10.2026): the site key stays the shared-password key while the shared password is on;
# after an admin turns it off (or turns someone off), a fresh keyring answer makes a new random key — see acct.py
ACCT_ON = bool(os.environ.get('T14_ACCT_URL') or os.path.exists('/home/claude/push/acct_live'))
if not ACCT_ON and S.get('master_hex'): sys.exit('STOP: общий пароль выключен, а личные входы выключены — сайт никто не откроет')
KR = ACCT.load_keyring() if ACCT_ON else None
master, why = ACCT.plan_master(S, KR)
# the shared password is off: only personal keys open the site — they must be there before the old build is touched
if ACCT_ON and S.get('master_hex') and not ACCT.openable(KR): sys.exit('STOP: общий пароль выключен, а keyring пуст или ключи не открываются — сайт никто не откроет; сборку не трогаю')
if why != 'same key': ACCT.save_enc_secret(S, SECRET)
if KR and not KR.get('shared', True) and KR['_age'] >= ACCT.KEYRING_FRESH: print('ВНИМАНИЕ: keyring старше 3 ч — отключения не применены, новые люди без k/*.bin')
print('site key:', why, '| keyring:', 'none' if KR is None else '%d people, rev %s, shared %s, %.0f min old' % (len(KR.get('users', [])), KR.get('rev'), KR.get('shared'), KR['_age'] / 60))
ivkey = hmac.new(master, b'iv-derivation', hashlib.sha256).digest()
aes = AESGCM(master)
# 15.11.2026: доступ по группам (access.py, build/access_map.json) — страницы групп шифруются ключом набора групп, а не ключом сайта
import access as ACC
# 10.12.2026 (ревью SITE-5): нет карты доступа (новая среда) — сборка без групп; включены группы (T14_ACCESS=1), а карты нет — остановка с понятной причиной
AMAP = ACC.load_map() if os.path.exists(ACC.MAP) else {}
if not AMAP and os.environ.get('T14_ACCESS') == '1': sys.exit('STOP: T14_ACCESS=1, а карты доступа нет (' + ACC.MAP + ')')
if not AMAP: print('карта доступа не найдена (' + ACC.MAP + ') — сборка без групп')
ACC_ON = ACC.is_on(AMAP) if AMAP else False
if ACC_ON and ACC.ensure_secret(S): ACCT.save_enc_secret(S, SECRET)
SETK = {}
def set_aes(sid):
    if sid not in SETK:
        k = ACC.set_key(S, sid); SETK[sid] = (AESGCM(k), hmac.new(k, b'iv-derivation', hashlib.sha256).digest())
    return SETK[sid]
print('access by groups:', 'ON' if ACC_ON else 'off')

MIME = {'.html': 'text/html; charset=utf-8', '.js': 'application/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
        '.webmanifest': 'application/manifest+json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp',
        '.pdf': 'application/pdf', '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf', '.txt': 'text/plain; charset=utf-8', '.mjs': 'application/javascript; charset=utf-8',
        '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.kml': 'application/vnd.google-earth.kml+xml', '.geojson': 'application/geo+json'}
def mime(p): return MIME.get(os.path.splitext(p)[1].lower()) or mimetypes.guess_type(p)[0] or 'application/octet-stream'

sw0 = pathlib.Path(f'{SRC}/sw.js').read_text(encoding='utf-8')
PRE = json.loads(re.search(r'const PRECACHE = (\[.*?\]);', sw0, re.S).group(1))
DOCS = list(json.loads(re.search(r'const DOC_H = (\{.*?\});', sw0, re.S).group(1)))   # pwa_sw.js: document path -> content hash
PUBLIC_DIRS = ('icons/',)
SKIP = {'sw.js', 'README.txt', 'manifest.webmanifest'}

# keep OUT/.git between publishes: the push then sends only the changed blobs (a new key changes every blob — history starts anew)
if os.path.exists(OUT):
    for n in os.listdir(OUT):
        if n != '.git': p = os.path.join(OUT, n); shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    gsz = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(f'{OUT}/.git') for f in fs) if os.path.isdir(f'{OUT}/.git') else 0
    if why != 'same key' or gsz > 600e6: shutil.rmtree(f'{OUT}/.git', ignore_errors=True)   # Pages repo stays well under 1 GB
os.makedirs(f'{OUT}/b')
files = {}
import gzip   # 29.11.2026 (агент skorost): сжатые копии блоков (map.z)
GZ_ON = os.environ.get('FABRIKA_GZ') != '0'
GZ_EXT = {'.html', '.js', '.mjs', '.css', '.json', '.svg', '.txt', '.webmanifest', '.geojson', '.kml', '.xml', '.csv'}
ZMAP = {}
for root, _, names in os.walk(SRC):
    for n in names:
        rel = os.path.relpath(os.path.join(root, n), SRC).replace(os.sep, '/')
        if rel in SKIP or rel.startswith(PUBLIC_DIRS): continue
        if re.search(r'\.before[-_]|\.(bak|orig)$|\.(html|js|css|json)\.(?!gz$|br$)\w+$', n) or n.startswith('_mock') or re.search(r'(^|/)_before', rel): continue   # 10.12.2026 (аудит): и «_before0812.html», папки «_before_…/»   # 21.11.2026 (аудит): резервные копии и макеты не публикуются
        data = pathlib.Path(os.path.join(root, n)).read_bytes()
        if not data: continue   # пустой файл — не публикуем
        if n.endswith('.html') and b'applink.js' not in data:   # 21.11.2026 (аудит): строка «Приложение для Android» — при сборке, а не в Service Worker на каждом переходе
            _i = data.rfind(b'</body>'); _tag = b'<script src="applink.js?v=20261025" defer></script>'
            if _i >= 0 and data.rfind(b'<script', 0, _i) > data.rfind(b'</script', 0, _i): _i = -1   # 10.12.2026: «</body>» внутри кода скрипта (t/b3d) — вставка ломала скрипт; тогда в конец
            data = data[:_i] + _tag + data[_i:] if _i >= 0 else data + _tag
        sid = ACC.set_of(rel, AMAP) if ACC_ON else None
        fa, fiv = set_aes(sid) if sid else (aes, ivkey)
        iv = hmac.new(fiv, rel.encode() + b'\0' + hashlib.sha256(data).digest(), hashlib.sha256).digest()[:12]
        blob = iv + fa.encrypt(iv, data, None)
        name = hashlib.sha256(blob).hexdigest()[:24] + '.bin'
        pathlib.Path(f'{OUT}/b/{name}').write_bytes(blob)
        files[rel] = [name, mime(rel), len(data)] + ([sid] if sid else [])
        # 29.11.2026 (агент skorost, Т. В.: «на 1–2 Мбит/с должно летать»): рядом — сжатая копия (gzip, mtime 0 — то же содержимое даёт тот же блок).
        #   Зашифрованное хостинг не сжимает: sales.html 1,3 МБ → 0,23 МБ, весь сайт для телефона ~16 → ~4 МБ текста. Сотрудник2 Service Worker берёт
        #   сжатый блок (map.z), прежний — как раньше f[0]. Выключить: FABRIKA_GZ=0.
        if GZ_ON and len(data) > 1024 and os.path.splitext(n)[1].lower() in GZ_EXT:
            zd = gzip.compress(data, compresslevel=9, mtime=0)
            if len(zd) < len(data) * 0.85:
                ziv = hmac.new(fiv, rel.encode() + b'\0gz\0' + hashlib.sha256(data).digest(), hashlib.sha256).digest()[:12]
                zblob = ziv + fa.encrypt(ziv, zd, None)
                zname = hashlib.sha256(zblob).hexdigest()[:24] + '.bin'
                pathlib.Path(f'{OUT}/b/{zname}').write_bytes(zblob)
                ZMAP[rel] = zname
pre = [p for p in PRE if p in files]
# 13.11.2026, Т. В.: «раз в сутки проверка целостности портала и всех документов по реестру» — карта путь → блок для реестра (docs_registry.py; наружу не уходит)
if not STAND:
    with open('/home/claude/app_build/enc_map.json', 'w', encoding='utf-8') as _em: json.dump(files, _em, ensure_ascii=False)
docs = [p for p in DOCS if p in files]
_H8 = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:8]
# 28.10.2026: уведомления всем — только «крупный выпуск» (решает build_pwa.py → release_state.json → last.public). Скрипт уведомлений шлёт пуш всем,
#   когда меняется хвост VERSION (после «-»), поэтому для обычной сборки хвост остаётся прежним (enc_pub), а метка времени меняется — sw.js обновляется тихо.
# 16.11.2026 (R5-05 Рекса): тот же порядок, что в build_pwa — блокировка, копия .bak, атомарная запись, повреждённый файл не превращается в «{}»
import fcntl as _fcntl, shutil as _sh
_RSP = '/home/claude/app_build/release_state.json'
_rs_lock = open(_RSP + '.lock', 'w'); _fcntl.flock(_rs_lock, _fcntl.LOCK_EX)
_RS = None
for _p in (_RSP, _RSP + '.bak'):
    if os.path.exists(_p):
        try: _RS = json.loads(pathlib.Path(_p).read_text(encoding='utf-8')); break
        except Exception: continue
if _RS is None:
    if os.path.exists(_RSP): sys.exit('release_state.json повреждён (и .bak) — сборку не продолжаю')
    _RS = {}
# 28.10.2026 20:05: хвост меняется ОДИН раз на крупный выпуск (метка enc_for = last.t). Раньше каждая следующая сборка build_host после крупного
#   выпуска давала новый хвост → пуш всем повторялся (28.10: 18:30 и 19:50, с устаревшим текстом news.txt от 26.10).
_last = _RS.get('last') or {}
if not STAND and (not _RS.get('enc_pub') or (_last.get('public') and _RS.get('enc_for') != _last.get('t'))):
    _RS['enc_pub'] = _H8; _RS['enc_for'] = _last.get('t')
    if os.path.exists(_RSP): _sh.copy2(_RSP, _RSP + '.bak')
    pathlib.Path(_RSP + '.tmp').write_text(json.dumps(_RS, ensure_ascii=False, indent=1), encoding='utf-8'); os.replace(_RSP + '.tmp', _RSP)
VERSION = time.strftime('%Y%m%d%H%M%S') + '-' + (_RS.get('enc_pub') or 'stand')
NEWS = f'{B}/news.txt'                    # «что нового» for the push notification text (private: lives only inside m.bin)
news = pathlib.Path(NEWS).read_text(encoding='utf-8').strip()[:300] if os.path.exists(NEWS) else ''
# 28.10.2026: news.txt больше не обновлялся (auto_news.py жил в старой публикации GitHub) — в пуше висел текст от 26.10. Теперь текст пуша —
#   то, что вошло в портал за сегодня (журнал версий assets/version.js), а склад и выпуск обновляются с хостинга без пушей.
try:
    _vj = pathlib.Path('/home/claude/site/assets/version.js').read_text(encoding='utf-8'); _vj = json.loads(_vj[_vj.index('{'):_vj.rindex('}') + 1])
    _today = time.strftime('%d.%m.%Y', time.gmtime(time.time() + 3 * 3600))
    _its = [i for e in _vj.get('log', []) if e.get('date') == _today for i in e.get('items', [])]
    if _its and not STAND:
        news = ('Что нового на портале\n' + '; '.join(re.sub(r'\s*\(\d+\)$', '', i) for i in _its[:4]))[:300]
        pathlib.Path(NEWS).write_text(news + '\n', encoding='utf-8')
except Exception as _e: print('news:', _e)
# 21.11.2026 (аудит, шаг 2 деления карты; Т. В. «доустанавливай всё»): карта 1,2 МБ, из них 93 % — копия «Сайта». Разделы «Сайт» (mf.bin) и
#   «Документы»/«Архив» (ml.bin) — отдельными картами: Service Worker (need) догружает их при первом открытии раздела. Файлы предзагрузки остаются в m.bin.
#   Выключить: FABRIKA_MAPSPLIT=0.
PARTS = {} if os.environ.get('FABRIKA_MAPSPLIT') == '0' else {'fsu/': 'mf.bin', 'library/': 'ml.bin', 'archive/': 'ml.bin'}
_pre = set(pre); _pm = {}
for _p in list(files):
    _k = next((x for x in PARTS if _p.startswith(x)), None)
    if _k and _p not in _pre: _pm.setdefault(PARTS[_k], {})[_p] = files.pop(_p)
for _nm in sorted(set(PARTS.values())):
    _zp = {k: ZMAP[k] for k in _pm.get(_nm, {}) if k in ZMAP}   # 29.11.2026 (агент skorost): сжатые копии — в той же части карты
    _b = json.dumps({'v': VERSION, 'files': _pm.get(_nm, {}), **({'z': _zp} if _zp else {})}, ensure_ascii=False).encode(); _iv = secrets.token_bytes(12)
    pathlib.Path(f'{OUT}/{_nm}').write_bytes(_iv + aes.encrypt(_iv, _b, None))
_zm = {k: ZMAP[k] for k in files if k in ZMAP}
if ZMAP: print('сжатые копии: %d файлов (в m.bin %d)' % (len(ZMAP), len(_zm)))
m = json.dumps({'v': VERSION, 'files': files, 'pre': pre, 'docs': docs, 'news': news, **({'parts': PARTS} if PARTS else {}), **({'z': _zm} if _zm else {})}, ensure_ascii=False).encode()
iv = secrets.token_bytes(12)
pathlib.Path(f'{OUT}/m.bin').write_bytes(iv + aes.encrypt(iv, m, None))
if PARTS: print('map split: m.bin %d KB, %s' % (len(m) // 1024, ', '.join('%s %d файлов' % (k, len(v)) for k, v in sorted(_pm.items()))))

# public part
login = pathlib.Path(f'{ENC}/login.html').read_text(encoding='utf-8').replace('__SALT__', S['salt']).replace('__ITER__', str(S['iter']))
# personal logins: switched on once the script has the accounts part (touch /home/claude/push/acct_live)
ACFG = None
if ACCT_ON:
    ACFG = {'url': os.environ.get('T14_ACCT_URL') or json.loads(pathlib.Path('/home/claude/push/push_config.json').read_text())['url'], 'pub': ACCT.keys()['pub'], 'salt': S['salt'], 'iter': S['iter'], 'shared': not S.get('master_hex')}
login = login.replace('__ACCT_CFG__', json.dumps(ACFG)).replace('/*__ACCT_CORE__*/', pathlib.Path('/home/claude/build/acct/acct_core.js').read_text(encoding='utf-8'))
_core = pathlib.Path('/home/claude/build/acct/acct_core.js').read_text(encoding='utf-8')   # 12.11 CodeQL: проверка не внутри assert (python -O её выкидывает)
if '__ACCT' in login or '</script' in _core.lower(): raise SystemExit('build_enc: в странице входа остался __ACCT или </script в acct_core.js')
_ALLF = list(files.values()) + [v for _d in _pm.values() for v in _d.values()]
_SETS = sorted({f[3] for f in _ALLF if len(f) > 3}); _PG = ACC.people_groups(KR) if ACC_ON else {}
# 10.12.2026 (ревью P3-22): Service Worker принимает id набора только вида «sales», «prod+sales» (validSetId в enc_sw.js) — иное он молча отбросит
_BADSET = [x for x in _SETS if not re.fullmatch(r'[a-z0-9_]+(\+[a-z0-9_]+)*', x) or len(x) > 120]
if _BADSET: sys.exit('STOP: имена групп в карте доступа — только латиница a-z, цифры и «_» (иначе телефоны не откроют разделы): ' + ', '.join(_BADSET))
nk = ACCT.write_keyring(OUT, master, KR, (lambda uid: ACC.payload(master, _PG.get(uid), _SETS, S, AMAP)) if ACC_ON else None) if ACFG else 0
if ACC_ON: print('group sets:', _SETS, '| people with groups:', len(_PG))
print('personal keys k/*.bin:', nk)
login = login.replace('<head>\n', f'<head>\n<base href="{BASE}">\n', 1)
for n in ('index.html', 'login.html', '404.html'): pathlib.Path(f'{OUT}/{n}').write_text(login, encoding='utf-8')
# 27.11.2026: действующая страница входа (вход через MAX, личные входы) — app_build/public_live; полная сборка её не затирает (26.11 затёрла)
# 10.12.2026 (ревью P3-18): только в настоящей сборке (не стенд, base «/», личные входы включены) — стенды и сборки с другим base получают
#   собранную страницу (свой пароль, свой base). В живую страницу заново вставляются текущие acct_core.js, соль и настройки входа —
#   правки входа доходят до неё сами (раньше копия жила своей жизнью). Якорь не нашёлся — копия как раньше и предупреждение.
_PL = pathlib.Path('/home/claude/app_build/public_live')
def _live_login(L):
    _c0 = '/* «Фабрика» — личные входы на телефоне (22.10.2026)'; _c1 = '})(window);'
    if L.count(_c0) != 1 or not _core.startswith(_c0) or _core.count(_c1) != 1: return None
    i = L.index(_c0); j = L.index(_c1, i) + len(_c1); L = L[:i] + _core.rstrip() + L[j:]
    L, n1 = re.subn(r"var SALT = '[0-9a-f]+', ITER = \d+,", lambda m: "var SALT = '%s', ITER = %d," % (S['salt'], int(S['iter'])), L)
    L, n2 = re.subn(r'<script>window\.T14_ACCT_CFG = \{.*?\};</script>', lambda m: '<script>window.T14_ACCT_CFG = ' + json.dumps(ACFG) + ';</script>', L)
    L, n3 = re.subn(r'<base href="[^"]*">', lambda m: '<base href="%s">' % BASE, L, count=1)
    return L if (n1, n2, n3) == (1, 1, 1) else None
if (_PL / 'login.html').is_file() and b'mxreq' in (_PL / 'login.html').read_bytes():
    # 10.12.2026 (контроль сайта): личные входы в этой сборке выключены (build_host.sh: сервер входов не ответил на pull → нет T14_ACCT_URL) —
    #   живая страница копируется КАК ЕСТЬ (в ней свои настройки личных входов и вход через MAX); собранная без ACFG оставила бы людей без входа
    _LL = _live_login(pathlib.Path(_PL / 'login.html').read_text(encoding='utf-8')) if (not STAND and BASE == '/' and ACFG) else None
    if _LL:
        for n in ('index.html', 'login.html', '404.html'): pathlib.Path(f'{OUT}/{n}').write_text(_LL, encoding='utf-8')
        print('страница входа: из public_live (вход через MAX), acct_core.js и настройки входа — текущие')
    elif not STAND and BASE == '/':
        for n in ('index.html', 'login.html', '404.html'): shutil.copy2(_PL / 'login.html', f'{OUT}/{n}')
        print(('ВНИМАНИЕ: в public_live/login.html не нашлись якоря' if ACFG else 'личные входы в этой сборке выключены (нет связи с сервером входов)')
              + ' — страница входа из public_live скопирована как есть (acct_core.js в ней может быть старым)')
    else: print('страница входа: собранная (стенд или base ' + BASE + ') — public_live не подставляется')
# 09.12.2026: «Загрузить на устройство» — общий кусок sw_offline.js (как в pwa_sw.js) и размер полной загрузки (всё, кроме fsu/; данные st/ — ещё ≈5 МБ)
_OP = [v for k, v in list(files.items()) + [(k, v) for _d in _pm.values() for k, v in _d.items()] if not k.startswith('fsu/')]
OFFPLAN = json.dumps({'n': len(_OP), 'mb': round(sum(v[2] for v in _OP) / 1e6)})
import sw_render as _SWR   # 10.12.2026 (ревью P4-50): метки sw.js подставляет общая функция — её же зовёт tools/live_patch.py
pathlib.Path(f'{OUT}/sw.js').write_text(_SWR.render_sw(pathlib.Path(f'{ENC}/enc_sw.js').read_text(encoding='utf-8'), VERSION, OFFPLAN, pathlib.Path(f'{B}/sw_offline.js').read_text(encoding='utf-8')), encoding='utf-8')
shutil.copy(f'{SRC}/manifest.webmanifest', f'{OUT}/manifest.webmanifest')
shutil.copytree(f'{SRC}/icons', f'{OUT}/icons')
pathlib.Path(f'{OUT}/.nojekyll').write_text('')
shutil.copy(f'{ENC}/applink.js', f'{OUT}/applink.js')   # 24–25.10.2026: «Приложение для Android» в меню + окно «как приложение» (sw.js вставляет его в страницы)
APK = f'{B}/apk/fabrika.apk'             # 4.0 (24.10.2026): открывает https://techfabrikant.ru/?app=apk; собран вне этого контейнера, хранится как есть
if not os.path.exists(APK): APK = f'{B}/out/Terekhina14.apk'          # the online shell (build_app.py online): no site data inside, safe to publish
if os.path.exists(APK) and os.path.getsize(APK) < 8e6: shutil.copy(APK, f'{OUT}/fabrika.apk')   # the link on the sign-in page saves it as «Фабрика.apk»
pathlib.Path(f'{OUT}/robots.txt').write_text('User-agent: *\nDisallow: /\n')
pathlib.Path(f'{OUT}/README.md').write_text('# Фабрика\n\nЗашифрованная сборка веб-приложения (AES-256-GCM). Открывается по паролю: ' + (f'https://owner.github.io{BASE}' if BASE != '/' else 'https://techfabrikant.ru/') + '\n', encoding='utf-8')
tot = sum(v[2] for v in _ALLF)
print('files', len(files), 'pre', len(pre), 'docs', len(docs), f'{tot / 1e6:.1f} MB', 'version', VERSION, 'base', BASE, '->', OUT)
