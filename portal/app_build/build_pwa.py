"""Web app (PWA) «Фабрика» for iPhone (and any phone): the offline site + manifest, icons, service worker.
   python3 build_pwa.py -> /home/claude/app_build/pwa/terekhina14  and  /mnt/user-data/outputs/Фабрика — сайт со всеми документами.zip
   Put the folder on any HTTPS web server; on the iPhone: Safari -> Поделиться -> На экран «Домой»."""
from _cg1_file_io import read_file as _cg1_read_file, load_json as _cg1_load_json
import pathlib   # 14.11.2026: чтение/запись файлов с закрытием (CodeQL py/file-not-closed)
import os, re, sys, json, shutil, glob, time, zipfile, hashlib


def _rd(*a, **k):   # CodeQL py/file-not-closed: файл закрывается сразу (15.11.2026)
    with open(*a, **k) as _f:
        return _f.read()


def _wr(_d, *a, **k):
    with open(*a, **k) as _f:
        return _f.write(_d)


B = '/home/claude/app_build'
SITE = os.environ.get('T14_SITE') or '/home/claude/site_zip'
OUT = os.environ.get('T14_PWA_OUT') or f'{B}/pwa/terekhina14'   # 09.12.2026: T14_SITE / T14_PWA_OUT / T14_RS — пробная сборка в свою папку, не трогая выложенную и release_state.json
STAMP = time.strftime('%Y%m%d%H%M')
# 10.12.2026 (P4-28, п. 6): перед удалением папки — убедиться, что это папка сборки (ошибка в T14_PWA_OUT не должна стереть чужое)
_o = os.path.realpath(OUT); _b = os.path.realpath(f'{B}/pwa')
if not (_o.startswith(_b + os.sep) or (len([x for x in _o.split(os.sep) if x]) >= 3 and re.search(r'pwa|terekhina14', os.path.basename(_o)) and not os.path.realpath(SITE).startswith(_o + os.sep) and not os.path.realpath(B).startswith(_o + os.sep))):
    sys.exit(f'build_pwa: папка сборки {OUT!r} не внутри {B}/pwa и в имени нет «pwa» — не удаляю. Укажите T14_PWA_OUT внутри {B}/pwa/.')
if os.path.exists(OUT): shutil.rmtree(OUT)
# 10.12.2026 (аудит места, решение Т. В.): библиотека документов — ОДНА копия. fsu, library, maxdocs (≈2,3 ГБ) не копируются, а связываются жёсткими ссылками с site_zip;
#   ни одна ступень дальше (build_pwa, overlay_live, build_enc, csp_pub) в эти файлы не пишет — только читает (проверка — precheck «ссылки на библиотеку»).
#   Другая файловая система → обычная копия. Выключить: T14_NOLINK=1.
_LINK = ('fsu', 'library', 'maxdocs')
def _lnk(s, d):
    try: os.link(s, d)
    except OSError: shutil.copy2(s, d)
shutil.copytree(SITE, OUT, ignore=lambda d, n: [x for x in _LINK if x in n] if os.path.abspath(d) == os.path.abspath(SITE) and not os.environ.get('T14_NOLINK') else (['fsu'] if os.path.abspath(d) == os.path.abspath(SITE) else []))
for _d in _LINK:
    if os.path.isdir(f'{SITE}/{_d}') and not os.path.isdir(f'{OUT}/{_d}'): shutil.copytree(f'{SITE}/{_d}', f'{OUT}/{_d}', copy_function=_lnk)
os.remove(f'{OUT}/README.txt')
shutil.copytree(f'{B}/fonts_www', f'{OUT}/fonts', dirs_exist_ok=True)   # the local fonts (@fontsource, OFL) — app_build/fonts_www; с 29.10 их же кладёт build_site.py (один набор на сайт)

# archive: phone copies, fetched when opened and kept for offline use
h = _cg1_read_file(f'{SITE}/archive.html', encoding='utf-8')
ARCH = json.loads(re.search(r'<script id="arch-data" type="application/json">(.*?)</script>', h, re.S).group(1))
os.makedirs(f'{OUT}/archive', exist_ok=True)   # 26.11.2026: после восстановления папки archive в основе может не быть
for d in ARCH['docs']: shutil.copy(f'{B}/arch_small/{d["file"]}', f'{OUT}/archive/{d["file"]}')
DOC_FILES = ['archive/' + d['file'] for d in ARCH['docs']]
# camera photos: relative path with an extension, so the site works from any folder of the server
by_asset = {d['asset']: d for d in ARCH['docs'] if d.get('asset')}
ids = set(re.findall(r'"photo":\s*"([0-9a-f]{32})"', _cg1_read_file(f'{SITE}/data/edits.json', encoding='utf-8')))
ids |= set(re.findall(r'"photo":\s*"([0-9a-f]{32})"', _cg1_read_file(f'{SITE}/index.html', encoding='utf-8')))
# 29.10.2026, пользователь: «убери дубли файлов на портале» — фото камер больше не копируются в _blob/<id>.jpg (8 файлов, 2,4 МБ повторяли
# archive/kadr_*.jpg): страницы получают карту id → archive/<файл> (window.T14_BLOB) и берут фото из архива
BLOB = {i: 'archive/' + by_asset[i]['file'] for i in sorted(ids) if i in by_asset}   # 29.11.2026 (noov2911b): порядок постоянный — иначе index.html каждый раз другой
for i in ids:
    if i not in by_asset: print('photo without a file:', i)                 # an edit from a phone may name a photo the archive does not have
if os.path.isdir(f'{OUT}/_blob'): shutil.rmtree(f'{OUT}/_blob')

# icons: the Fabrikant lion (brand/brand_icon.py, logo from fabrikant.su)
sys.path.insert(0, f'{B}/brand'); from brand_icon import icon as brand
os.makedirs(f'{OUT}/icons', exist_ok=True)
# «Фабрика», variant A (22.10.2026): red glass tile, flat white lion — brand/variants.py
import variants as VV
from PIL import Image as _I
_t = lambda W, **k: VV.tile('A', W * 4, **k).resize((W, W), _I.LANCZOS)
_t(180, mask=False).convert('RGB').save(f'{OUT}/icons/apple-touch-icon.png')          # iOS draws its own rounded shape and glass
_t(192).save(f'{OUT}/icons/icon-192.png'); _t(512).save(f'{OUT}/icons/icon-512.png')    # the squircle on transparent (Android «any», login page)
_t(512, mask=False, glyph=.46).convert('RGB').save(f'{OUT}/icons/icon-maskable-512.png') # full bleed, the lion inside the safe circle
_t(32).save(f'{OUT}/icons/favicon-32.png')
brand(96, .86, bg=None, color=(255, 255, 255)).save(f'{OUT}/icons/badge-96.png')        # Android status-bar badge (only the shape is used)
# notifications: the Apps Script «Фабрика — уведомления» (url) and its VAPID public key; served encrypted on GitHub Pages
PUSH = '/home/claude/push/push_config.json'
if os.path.exists(PUSH): shutil.copy(PUSH, f'{OUT}/push.json')
# shared edits: the same Apps Script, a write token and the AES key for the edits (both only inside the encrypted site)
SYNC = '/home/claude/push/sync_secret.json'
# switched on once the Apps Script accepts edits (op 'edits'): touch /home/claude/push/sync_live
if os.path.exists(SYNC) and os.path.exists('/home/claude/push/sync_live'):
    _sc = json.loads(pathlib.Path(SYNC).read_text(encoding='utf-8'))
    pathlib.Path(f'{OUT}/sync.json').write_text(json.dumps({'url': _sc['url'], 'tok': _sc['tok'], 'key': _sc['key']}), encoding='utf-8')
# personal logins, chat, «Управление», the assistant: the server and Claude's public key (22.10.2026); on once /home/claude/push/acct_live exists
if os.environ.get('T14_ACCT_URL') or os.path.exists('/home/claude/push/acct_live'):
    import sys as _sys; _sys.path.insert(0, B); import acct as _ACCT
    _SEC = os.environ.get('T14_ENC_SECRET') or f'{B}/enc_secret.json'; _S = json.loads(pathlib.Path(_SEC).read_text())
    _M, _why = _ACCT.plan_master(_S, _ACCT.load_keyring())      # a new site key is decided here, so acct.json already says «shared: false»
    if _why != 'same key': _ACCT.save_enc_secret(_S, _SEC); print('site key:', _why)
    _wr(json.dumps({'url': os.environ.get('T14_ACCT_URL') or json.loads(pathlib.Path(PUSH).read_text())['url'], 'pub': _ACCT.keys()['pub'], 'salt': _S['salt'], 'iter': _S['iter'], 'shared': not _S.get('master_hex')}), f'{OUT}/acct.json', 'w', encoding='utf-8')
_cg1_json_value_63 = {'name': 'Фабрика', 'short_name': 'Фабрика', 'description': 'Портал «Фабрика»: карта производства, производство, склад, документы, изделия и чат', 'lang': 'ru', 'start_url': './home.html', 'scope': './',
           'display': 'standalone', 'background_color': '#141A26', 'theme_color': '#242528',
           'icons': [{'src': 'icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png'}, {'src': 'icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png'},
                     {'src': 'icons/icon-maskable-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'maskable'}]}
with open(f'{OUT}/manifest.webmanifest', 'w', encoding='utf-8') as _cg1_json_output_63:
    json.dump(_cg1_json_value_63,
              _cg1_json_output_63, ensure_ascii=False, indent=1)

# pages
HEAD = ('<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials"><link rel="apple-touch-icon" href="icons/apple-touch-icon.png"><link rel="icon" type="image/png" sizes="32x32" href="icons/favicon-32.png">'
        '<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">'
        '<meta name="apple-mobile-web-app-title" content="Фабрика">'   # 24.10.2026 (пользователь: «блюр убирай»): без black-translucent — строка с часами непрозрачная, iOS 26 не размывает верх страницы; iOS читает это при добавлении на экран «Домой»   # the map under the clock too (user, 24.10.2026)
        '<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">'   # 15.11.2026 ~17:20, Т. В.: проба «полный экран» (тест menutest/full — меню 18 px); «откат» — default, см. RULES.md
          # 15.11.2026, Т. В.: «начало сайта должно быть под часами» — окно iOS начинается под строкой часов и доходит до низа экрана (с black-translucent iOS 27 отдавал окно на ~60 pt короче — меню висело над пустой полосой)
          # 26.10.2026 (пользователь): модель на весь экран, как в «Картах» — содержимое под строкой с часами; страницы .ios отступают на safe-area; своего размытия нет, на модели — лёгкая тень сверху
        '<meta name="theme-color" content="#2f3034">')   # 27.10.2026, портал: графитовая тема по умолчанию
GF = re.compile(r'<link[^>]+fonts\.(googleapis|gstatic)\.com[^>]*>')
shutil.copy(f'{B}/pwa_glue.js', f'{OUT}/assets/pwa.js')
shutil.copy(f'{B}/app_glue.js', f'{OUT}/assets/app.js')        # Android shell (online APK): saving files, the Back button; does nothing in a browser
for page in glob.glob(f'{OUT}/*.html'):
    s = _cg1_read_file(page, encoding='utf-8')
    cut = s.find('<script'); head, rest = s[:cut], s[cut:]
    # 28.10.2026: ссылки на fonts.googleapis.com вырезались только до первого <script>, а с 28.10 страницы начинаются со скрипта темы —
    # plan.html, archive.html и index.html снова ждали Google Fonts (блокирующий <link>, без интернета — долгий белый экран). Вырезаем везде,
    # кроме содержимого <script> (в index.html ссылка внутри строки JS для «сайта одним файлом» — там она с media="print", безвредна).
    rest = ''.join(p if p[:7].lower() == '<script' else GF.sub('', p) for p in re.split(r'(<script\b[\s\S]*?</script[^>]*>)', rest, flags=re.I))   # 12.11 CodeQL: и <SCRIPT>
    head = GF.sub('', head)
    head = head.replace('</head>', HEAD + '</head>', 1)
    head = head.replace('<body>', '<body><link rel="stylesheet" href="fonts/fonts.css"><script src="assets/pwa.js"></script><script src="assets/app.js"></script>', 1)
    s = head + rest
    s = s.replace("one('https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js').catch(()=>window.__T14_FILE ? Promise.reject(1) : one('lib/xlsx.full.min.js'))",
                  "one('assets/xlsx.min.js')")   # 10.12.2026 (аудит скорости): тот же файл, что у калькулятора (assets/xlsx.min.js = lib/xlsx.full.min.js) — один экземпляр в памяти телефона
    s = s.replace("'/_blob/' + encodeURIComponent(c.photo)", "((window.T14_BLOB || {})[c.photo] || 'archive/' + encodeURIComponent(c.photo) + '.jpg')")
    if "'/_blob/' + encodeURIComponent(c.photo)" in _cg1_read_file(page, encoding='utf-8') or 'T14_BLOB' in s:
        s = s.replace('<body>', '<body><script>window.T14_BLOB=' + json.dumps(BLOB, separators=(',', ':')) + '</script>', 1)
    if page.endswith('archive.html'):
        m = re.search(r'(<script id="arch-data" type="application/json">)(.*?)(</script>)', s, re.S)
        D = json.loads(m.group(2))
        for d in D['docs']: d['size'] = os.path.getsize(f'{OUT}/archive/{d["file"]}')
        s = s[:m.start(2)] + json.dumps(D, ensure_ascii=False).replace('</', '<\\/') + s[m.end(2):]
        s = s.replace('Оригиналы в том виде, в каком их прислали: проекты,',
                      'Здесь — копии для телефона (сканы сжаты, текст и чертежи без изменений); оригиналы — на сайте в Claude. Проекты,', 1)
        s = s.replace("L.getDocument({url: srcOf(d), isEvalSupported: false, useSystemFonts: true})",
                      "L.getDocument({url: srcOf(d), isEvalSupported: false, useSystemFonts: true, disableRange: true, disableStream: true})")
        s = s.replace("'Этот файл хранится в онлайн-версии сайта (в Claude).'", "'Документ ещё не сохранён на телефоне — откройте его один раз при интернете.'")
    with open(page, 'w', encoding='utf-8') as _cg1_output_104:
        _cg1_output_104.write(s)

# 15.11.2026 ~18:10, Т. В.: «главную страницу возьми и сделай её тестовой — отдельную ссылку, я её посмотрю сначала»; «в тестовой странице была
#   прозрачная сверху — надо на портале так же». t/home.html — ТА ЖЕ главная (тот же файл после сборки; <base href="../"> — все адреса и проверки
#   «это главная» как у неё). Ссылка — Профиль → «Тест» (администраторам). Только в зашифрованной части (t/home.html и t/tt.js — в карте сайта).
# 15.11.2026 ~18:50, Т. В. (тест 1: «меню опять улетает», «в тесте меню было офигенно — почему?»; «на экран Домой тестовую главную — прозрачный
#   верх и меню внизу, как получилось до этого»): тест 2 — настройки страницы теста меню целиком: прокручивается страница и БЕЗ отскока
#   (overscroll-behavior:none у html и body, html min-height:100%). Без манифеста: «На экран Домой» из Safari ставит отдельную иконку
#   «Фабрика тест» прямо на эту страницу. ?ob=1 — с отскоком (тест 1), ?sc=body — как сейчас на портале. Замер: как далеко меню уходило от
#   своего места за время прокрутки (наименьшее и наибольшее расстояние до низа экрана).
_TTJS = (_rd(f'{B}/tt_test.js', encoding='utf-8').replace('__TITLE__', 'Тест главной · 3').replace('__L_MENU__', 't/home.html')
         .replace('__L_BOUNCE__', 't/home.html?ob=1').replace('__L_BODY__', 't/home.html?sc=body').replace('__L_FIX__', 't/home.html?sc=body&amp;fix=1')
         .replace('__EXIT__', '<a href="home.html" style="padding:7px 12px;border-radius:14px;text-decoration:none;background:rgba(120,120,128,.24);color:inherit">Выйти из теста</a>'))   # 15.11 ~19:55: общий файл с демо menutest/
_th = _rd(f'{OUT}/home.html', encoding='utf-8')
_MF = '<link rel="manifest" href="manifest.webmanifest" crossorigin="use-credentials">'
assert _th.count('<html lang="ru"><head><meta charset="utf-8">') == 1 and 'data-tt' not in _th and _th.count(_MF) == 1
os.makedirs(f'{OUT}/t', exist_ok=True)
_wr(_TTJS, f'{OUT}/t/tt.js', 'w', encoding='utf-8')
_wr(_th.replace('<html lang="ru"><head><meta charset="utf-8">', '<html lang="ru"><head><meta charset="utf-8"><base href="../"><script src="t/tt.js"></script>', 1)
       .replace(_MF, '', 1).replace('<meta name="apple-mobile-web-app-title" content="Фабрика">', '<meta name="apple-mobile-web-app-title" content="Фабрика тест">', 1)
       .replace('<title>Фабрика</title>', '<title>Фабрика — тест главной</title>', 1),
    f'{OUT}/t/home.html', 'w', encoding='utf-8')

# 10.12.2026: проба «красивое 3D» у камеры 003 — скрытая страница t/b3d/index.html (только за входом, ссылки в меню нет); источник — build/test_beauty/release/t/b3d
if os.path.isdir('/home/claude/build/test_beauty/release/t/b3d'): shutil.copytree('/home/claude/build/test_beauty/release/t/b3d', f'{OUT}/t/b3d', dirs_exist_ok=True)

def _on_open(rel):   # 10.12.2026 (аудит скорости): не в обязательную загрузку, а «при открытии» (см. ниже)
    if re.search(r'\.live[-_]?\d|(^|/)_before', rel): return True
    if rel.startswith('proj/') or rel in ('assets/runet_offers.json', 'lib/xlsx.full.min.js'): return True
    return rel.startswith('plans/') and rel.endswith('.jpg') and not rel.endswith('_t.jpg') and os.path.isfile(f'{OUT}/{rel[:-4]}_t.jpg')


# service worker: everything except the archive documents is saved on install; documents are saved when opened (or all at once)
pre = []
for root, _, files in os.walk(OUT):
    for f in files:
        rel = os.path.relpath(os.path.join(root, f), OUT).replace(os.sep, '/')
        if rel in DOC_FILES or rel in ('sw.js', 'README.txt'): continue
        if rel.startswith(('fsu/', 'library/', 'assets/libredwg/', 'reports/', 't/b3d/', 'maxdocs/')): continue
        # 10.12.2026 (аудит скорости, Т. В.: «на 1–2 Мбит/с должно летать»): из обязательной загрузки на телефон — то, что нужно только по нажатию:
        #   крупные листы планов (plans/*.jpg, у которых есть уменьшенная копия *_t.jpg — она остаётся), файлы расчётов proj/ (скачиваются кнопкой),
        #   все предложения Рунета (assets/runet_offers.json, грузится по нажатию в «Продажах»), второй экземпляр xlsx (lib/xlsx.full.min.js = assets/xlsx.min.js),
        #   старые копии страниц (*.live0212…, _before…). Всё это открывается как раньше — с хостинга при первом открытии и дальше из памяти телефона.
        if _on_open(rel): continue   # 08.12.2026: файлы «Аналитики и отчётов» (~7 МБ) — как библиотека, при открытии   # 29.11.2026: модуль чтения DWG (12 МБ) — только при открытии чертежа в калькуляторе площадей   # 20.11.2026, Т. В. «на 1–2 Мбит/с должно летать»: копия сайта (≈430 МБ) и библиотека (≈275 МБ) — не в обязательную загрузку на телефон, сохраняются при открытии
        pre.append(rel)
# сначала то, что нужно для входа и главной: страницы корня и общие файлы, потом остальное
pre.sort(key=lambda r: (0 if '/' not in r and r.endswith('.html') else 1 if r.startswith(('assets/', 'lib/', 'fonts/', 'icons/')) else 2, r))
# 29.11.2026 (агент skorost, Т. В.: «на 1–2 Мбит/с без ожидания при входе»): порядок сохранения на телефоне — по нужности и размеру.
#   Раньше страницы шли по алфавиту: за 8 с установки на 1,5 Мбит/с телефон успевал admin…ftp и упирался в index.html (2,7 МБ, 3D),
#   а общие скрипты главной (site.js, acct.js…) шли после всех страниц. Теперь: 1) главная, «Разделы» и всё, что они подключают;
#   2) остальные страницы и общие файлы до 300 КБ — от маленьких к большим; 3) крупное и редкое (3D, план, чертежи, библиотеки PDF/Excel) — в конце.
#   Резервные копии (.before-…) и макеты не сохраняются (их и на хостинге нет — build_enc их не публикует).
pre = [r for r in pre if not re.search(r'\.before[-_]|\.(bak|orig)$', r) and not os.path.basename(r).startswith('_mock')]
_first = {'home.html', 'razdel.html', 'fonts/fonts.css', 'assets/pwa.js', 'assets/app.js', 'manifest.webmanifest'}
for _pg in ('home.html', 'razdel.html'):
    _first |= {u for u in re.findall(r'(?:src|href)="((?:assets|lib|fonts)/[^"?#]+)', _rd(f'{OUT}/{_pg}', encoding='utf-8')) if os.path.isfile(f'{OUT}/{u}')}
_sz = {r: os.path.getsize(f'{OUT}/{r}') for r in pre}
pre.sort(key=lambda r: (0 if r in _first else 1 if _sz[r] <= 300000 and ('/' not in r or r.startswith(('assets/', 'lib/', 'fonts/', 'icons/', 'data/'))) else 2 if '/' not in r and r.endswith('.html') else 3, _sz[r], r))
pre_size = sum(os.path.getsize(f'{OUT}/{p}') for p in pre); doc_size = sum(os.path.getsize(f'{OUT}/{p}') for p in DOC_FILES)
ver = hashlib.sha1(''.join(hashlib.sha1(_cg1_read_file(f'{OUT}/{p}', 'rb')).hexdigest() + p for p in pre).encode()).hexdigest()[:10]   # the whole content of every file
# 28.10.2026, пользователь: «по мелким обновлениям не присылай всем уведомления в боты и пуши на портал — просто обновляй данные. Если меняем дизайн,
#   структуру или набралось много обновлений (больше 50 в разных папках) — тогда да, и всё равно не больше 5 в день или сводкой в 18:00. Лично мне — каждый раз.»
#   Скрипт уведомлений шлёт пуш всем, когда меняется хвост VERSION (хэш) → хвост меняется только у «крупного» выпуска; сам sw.js меняется всегда
#   (STAMP и список файлов), поэтому приложение обновляется тихо. Крупный выпуск: FABRIKA_MAJOR=1 (дизайн, структура) или ≥ 50 изменённых файлов,
#   или первая сборка после 18:00 (сводка дня); не больше 5 в день. Решение — в release_state.json (его читает bot/bot_live.py для новостей бота).
import datetime as _dtr
_RS = os.environ.get('T14_RS') or f'{B}/release_state.json'
# 16.11.2026 (R5-05 Рекса): чтение-изменение-запись под блокировкой; повреждённый файл — копия .bak, иначе остановка
#   (раньше «не прочитался» = пустое состояние = ложный «первый выпуск» и рассылка всем).
import fcntl as _fcntl, shutil as _sh
_rs_lock = open(_RS + '.lock', 'w'); _fcntl.flock(_rs_lock, _fcntl.LOCK_EX)
def _rs_load():
    for _p in (_RS, _RS + '.bak'):
        if os.path.exists(_p):
            try: return _cg1_load_json(_p, encoding='utf-8')
            except Exception: continue
    if os.path.exists(_RS): sys.exit('release_state.json повреждён (и .bak) — сборку не продолжаю, чтобы не объявить ложный первый выпуск')
    return {}
_st = _rs_load()
_cur = {p: hashlib.sha1(_cg1_read_file(f'{OUT}/{p}', 'rb')).hexdigest()[:12] for p in pre}
if not _st.get('pub'):
    try: _st['pub'] = re.search(r"const VERSION = '[^']*-([0-9a-f]{10})'", _cg1_read_file(f'{OUT}/sw.js', encoding='utf-8')).group(1)
    except Exception: _st['pub'] = ver
    _st['files'] = _cur
_changed = sum(1 for p, h in _cur.items() if (_st.get('files') or {}).get(p) != h)
_now = _dtr.datetime.now(_dtr.timezone.utc) + _dtr.timedelta(hours=3); _day = _now.strftime('%Y-%m-%d')
_days = _st.setdefault('days', {}); _n = _days.get(_day, 0)
_digest = _now.hour >= 18 and _st.get('digest_day') != _day and _changed > 0
_major = os.environ.get('FABRIKA_MAJOR') == '1'
_public = (_major or _changed >= 50 or _digest) and _n < 5 and ver != _st['pub']
if _public:
    _st.update({'pub': ver, 'files': _cur, 'pub_t': _now.strftime('%Y-%m-%dT%H:%M'), 'why': 'дизайн/структура' if _major else 'сводка 18:00' if _digest else '%d файлов' % _changed})
    _days[_day] = _n + 1
    if _digest: _st['digest_day'] = _day
_st['last'] = {'t': _now.strftime('%Y-%m-%dT%H:%M'), 'public': bool(_public), 'changed': _changed, 'ver': ver}
_st['days'] = {k: v for k, v in sorted(_days.items())[-10:]}
if os.path.exists(_RS): _sh.copy2(_RS, _RS + '.bak')
with open(_RS + '.tmp', 'w', encoding='utf-8') as _cg1_json_output_143:
    json.dump(_st, _cg1_json_output_143, ensure_ascii=False, indent=1)
os.replace(_RS + '.tmp', _RS)
print('уведомления:', 'всем (%s)' % _st.get('why') if _public else 'только данные, без рассылки всем (изменено файлов %d, рассылок сегодня %d)' % (_changed, _n))
# 09.12.2026, Т. В.: кнопка «Загрузить на устройство» — библиотека, отчёты и чтение DWG (в предзагрузку не входят) тоже сохраняются на устройство:
#   они в списке документов (DOC_H) — открываются из копии, пока файл на сайте тот же. fsu/ (копия fabrikant.su, ≈1,9 ГБ) — нет, страницам портала не нужна.
EXTRA_FILES = sorted(os.path.relpath(os.path.join(r, f), OUT).replace(os.sep, '/') for d in ('library', 'reports', 'assets/libredwg', 'maxdocs', 'plans', 'proj') for r, _, fs in os.walk(f'{OUT}/{d}') for f in fs
                     if not re.search(r'\.before[-_]|\.(bak|orig)$', f) and f != '.DS_Store'
                     and (d not in ('plans', 'proj') or _on_open(os.path.relpath(os.path.join(r, f), OUT).replace(os.sep, '/'))))   # 10.12.2026: листы планов и расчёты — документы «при открытии»
OFF_FILES = pre + DOC_FILES + EXTRA_FILES; OFF_SZ = {p: os.path.getsize(f'{OUT}/{p}') for p in OFF_FILES}
OFF_PLAN = {'n': len(OFF_FILES), 'mb': round(sum(OFF_SZ.values()) / 1e6)}
sw = _cg1_read_file(f'{B}/pwa_sw.js', encoding='utf-8')
sw = sw.replace('__VERSION__', STAMP + '-' + _st['pub']).replace('__PRECACHE__', json.dumps(pre)).replace('__DOCS__', json.dumps({p: hashlib.sha1(_cg1_read_file(f'{OUT}/{p}', 'rb')).hexdigest()[:12] for p in DOC_FILES + EXTRA_FILES}))
sw = sw.replace('__OFFPLAN__', json.dumps(OFF_PLAN)).replace('__SIZES__', json.dumps(OFF_SZ, separators=(',', ':'))).replace('/*__OFFLINE__*/', _cg1_read_file(f'{B}/sw_offline.js', encoding='utf-8'))
with open(f'{OUT}/sw.js', 'w', encoding='utf-8') as _cg1_output_146:
    _cg1_output_146.write(sw)
with open(f'{OUT}/README.txt', 'w', encoding='utf-8') as _cg1_output_147:
    _cg1_output_147.write(_cg1_read_file(f'{B}/pwa_readme.txt', encoding='utf-8')
         .replace('__PRE__', f'{pre_size / 1e6:.0f}').replace('__DOCS__', f'{doc_size / 1e6:.0f}').replace('__N__', str(len(DOC_FILES))))
zp = '/mnt/user-data/outputs/Фабрика — сайт со всеми документами.zip'      # the whole open site (sync.json, push.json inside): only on request, python3 build_pwa.py --zip
if '--zip' in sys.argv:
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for root, _, files in os.walk(OUT):
            for f in files:
                p = os.path.join(root, f); z.write(p, os.path.join('fabrika', os.path.relpath(p, OUT)))
print('«Загрузить на устройство»:', OFF_PLAN['n'], 'файлов,', OFF_PLAN['mb'], 'МБ (без fsu/ и данных st/)')
print('precache', len(pre), f'{pre_size / 1e6:.1f} MB', '| documents', len(DOC_FILES), f'{doc_size / 1e6:.1f} MB', '| zip', f'{os.path.getsize(zp) / 1e6:.1f} MB' if '--zip' in sys.argv else 'no', '| version', STAMP + '-' + ver)
