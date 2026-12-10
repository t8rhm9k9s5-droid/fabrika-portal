#!/usr/bin/env python3
"""Сотрудник2 каталог techfabrikant.ru/fsu/ (Т. В. 21.11.2026: «мне нужен новый сайт тут /fsu/, пока начнём с каталога»; главная — вариант B «По пространствам»;
в каждой карточке 5–7 фото + 1–2 в интерьере; недостающие ракурсы и интерьеры — ИИ, с мелкой подписью «визуализация»).
Вход: копия сайта (build/fsu: _api, _fidx, страницы, в т. ч. p-* и k-*), work/fsu/assort/photo_gap.json, ИИ-снимки work/fsu/ai/<код>/<вид>.png.
Выход: work/fsu2/out/ — только новые файлы каталога (n/…) и index.html с маршрутизатором; остальные страницы копии (компания, проекты, podbor,
документы) остаются как есть — их кладёт fsu_build_new.py, собирая fsu.<время> = копия + out/.
Повторный запуск подхватывает новые ИИ-снимки; картинки кэшируются в work/fsu2/cache (по пути, размеру и времени файла).
  python3 build_new.py [--base /home/claude/build/fsu] [--out work/fsu2/out]"""
import glob, os, re, sys, json, html, hashlib, shutil, argparse, concurrent.futures as CF
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser(); ap.add_argument('--base', default='/home/claude/build/fsu'); ap.add_argument('--out', default=os.path.join(HERE, 'out'))
ap.add_argument('--jobs', type=int, default=8); O = ap.parse_args()
BASE = os.path.realpath(O.base); OUT = O.out; CACHE = os.path.join(HERE, 'cache'); FSU = '/home/claude/fabrika/work/fsu'
def _rj(p):   # 22.11.2026 (CodeQL py/file-not-closed): чтение JSON с закрытием файла
    with open(p, encoding='utf-8') as f: return json.load(f)


def _wj(o, p, **kw):   # атомарно: сначала во временный файл, потом замена
    with open(p + '.tmp', 'w', encoding='utf-8') as f: json.dump(o, f, **kw)
    os.replace(p + '.tmp', p)

AI = os.path.join(FSU, 'ai'); INFO = _rj(os.path.join(FSU, 'assort', 'info_all.json')) if os.path.exists(os.path.join(FSU, 'assort', 'info_all.json')) else {}; REJ = _rj(os.path.join(FSU, 'ai', '_reject.json')) if os.path.exists(os.path.join(FSU, 'ai', '_reject.json')) else {}; GAP = _rj(os.path.join(FSU, 'assort', 'photo_gap.json'))
# старая оболочка копии: после первой замены index.html — маршрутизатор, а оболочка лежит в old.html
SHELL = os.path.join(BASE, 'old.html') if os.path.exists(os.path.join(BASE, 'old.html')) else os.path.join(BASE, 'index.html')
SH = open(SHELL, encoding='utf-8').read(); A = json.JSONDecoder().raw_decode(SH[SH.index('var A=') + 6:])[0]
def J(k): return _rj(os.path.join(BASE, '_api', A[k] + '.json'))
def K(sub): return next(k for k in A if sub in k)
X = _rj(os.path.join(BASE, '_api', '_fidx.json')); FV = X.get('v') or {}
_A = os.path.join(FSU, 'assort')
PT = _rj(os.path.join(_A, 'price_tier.json')) if os.path.exists(os.path.join(_A, 'price_tier.json')) else {}
# 28.11.2026 (агент sait, сверка с прайсом 28.10 и 1С 17.11): модели прайса по карточке — список (assort/price_map.json, важнее price_tier.m);
#   габариты и вес из 1С там, где в карточке пусто (assort/dims_fill.json), и исправления расхождений (assort/dims_review.json — только с FSU_DIMS_REVIEW=1)
PMAP = (_rj(os.path.join(_A, 'price_map.json')).get('map') or {}) if os.path.exists(os.path.join(_A, 'price_map.json')) else {}
DIMF = (_rj(os.path.join(_A, 'dims_fill.json')).get('items') or {}) if os.path.exists(os.path.join(_A, 'dims_fill.json')) else {}
DIMR = (_rj(os.path.join(_A, 'dims_review.json')).get('items') or {}) if os.environ.get('FSU_DIMS_REVIEW') == '1' and os.path.exists(os.path.join(_A, 'dims_review.json')) else {}
PR = _rj(os.path.join(_A, 'prais_rows.json')) if os.path.exists(os.path.join(_A, 'prais_rows.json')) else []
# 28.11.2026 (агент employee22, ответы технолога 18.11 и 20.11): ошибки выгрузки 1С 17.11 на карточках (assort/dims_cf.json: fix/drop)
#   и характеристики из ответов сотрудников (assort/char_add.json — опора против опрокидывания)
DIMC = (_rj(os.path.join(_A, 'dims_cf.json')).get('items') or {}) if os.path.exists(os.path.join(_A, 'dims_cf.json')) else {}
CHADD = (_rj(os.path.join(_A, 'char_add.json')).get('items') or {}) if os.path.exists(os.path.join(_A, 'char_add.json')) else {}
COLS = _rj(os.path.join(_A, 'colors.json')) if os.path.exists(os.path.join(_A, 'colors.json')) else {}
OKNIGHT = {'katrin-kreslo', 'samba-box4-stul', 'chestermen-kreslo', 'metro-urna', 'kombi-urna', 'domik-urna', 'karandash-urna-900000126', 'opora-urna-statsionarnaya', 'zamok-urna', 'atlant-kreslo-1030986919', 'milan-kreslo'}
try: OKNIGHT |= set(_rj(os.path.join(FSU, 'assort', 'oknight.json')))   # 22.11.2026: ночные интерьеры хитов (80% объёма), проверены Claude, Т. В. смотрит утром
except (OSError, ValueError): pass   # нет файла — только встроенный список
# 28.11.2026 (№437, агент sait2): контент FTP fabrikant.su → карточки. assort/info_add.json {код: [пути]} — новая инфографика маркетплейсов
#   (папки /infographic/, привязанные к карточке автоматически «точно», не больше 40 на карточку вместе с info_all.json),
#   assort/photo_add.json {код: [пути]} — новые фото товара из /catalog/products/; оба файла — из work/agents/sait2/tools/ftp_pick.py.
#   Пути — только локальные копии FTP (work/fsu/ftp_extra) и копии сайта; FSU_INFO_ADD / FSU_PHOTO_ADD — другой файл (проверка на копии).
def _paths(fn, env, roots):
    p = os.environ.get(env) or os.path.join(_A, fn)
    try: d = _rj(p)
    except (OSError, ValueError): return {}
    if not isinstance(d, dict): return {}
    return {k: [x for x in v if isinstance(x, str) and x.startswith(roots) and '..' not in x] for k, v in d.items() if isinstance(k, str) and isinstance(v, list)}
INFO_ADD = _paths('info_add.json', 'FSU_INFO_ADD', (FSU + '/ftp_extra/',))
PHOTO_ADD = _paths('photo_add.json', 'FSU_PHOTO_ADD', (FSU + '/ftp_extra/', '/home/claude/build/'))
DESCN = _rj(os.path.join(FSU, 'desc', 'ok.json')) if os.path.exists(os.path.join(FSU, 'desc', 'ok.json')) else {}
DESCN = {k: v.strip() for k, v in (DESCN.items() if isinstance(DESCN, dict) else []) if isinstance(k, str) and isinstance(v, str) and 150 <= len(v.strip()) <= 2000}   # CG-67: проверка формата
DESC_USED = []
DOCS_RX = re.compile(r'^https://([a-z0-9-]+\.)*(fabrikant\.su|techfabrikant\.ru)/', re.I)   # CG-67: только свои адреса документов
DOCS = _rj(os.path.join(_A, 'docs.json')) if os.path.exists(os.path.join(_A, 'docs.json')) else {}
clean = lambda s: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', str(s or ''))).replace('\xa0', ' ')).strip()

# ---------- данные ----------
F = J(K('products.getFilter&lang=ru')); LAB = {i['code']: {s['code']: clean(s['text']) for s in i.get('selectValues', [])} for i in F['inputs']}
tags = {}
for fc in ('mp-purpose', 'lp-materials', 'mp-collection'):
    for v, ids in (FV.get(fc) or {}).items():
        for i in ids: tags.setdefault(int(i), {}).setdefault(fc, []).append(LAB.get(fc, {}).get(v, v))
POP = {int(i) for i in (FV.get('mp-popular') or {}).get('1', [])}
SECS = {s['id']: s for s in J(K('products.getSections'))}
STORES = [{'id': g.get('id'), 'name': clean(g.get('name'))} for g in J(K('address.getStructuredItems'))]
PAGE = {}
for k, h in A.items():
    if 'getPageByUrl&url=/catalog/' in k and os.path.exists(os.path.join(BASE, '_api', h + '.json')):
        try: d = (_rj(os.path.join(BASE, '_api', h + '.json')).get('dynamicContent') or {}).get('data')
        except Exception: continue
        if isinstance(d, dict) and d.get('code'): PAGE[d['code']] = d
SIM = {}
for k in A:
    m = re.search(r'getSimilarItems&id=(\d+)', k)
    if m:
        try: s = J(k); s = s.get('items', s) if isinstance(s, dict) else s; SIM[int(m.group(1))] = [int(x['id']) for x in (s or []) if x.get('id')]
        except Exception: pass
ITEMS = [i for i in X['items'].values() if i.get('code')]; BYID = {int(i['id']): i for i in ITEMS}

# ---------- новая структура: группы (тип) → подразделы; пространства ----------
GROUPS = [  # код, название, разделы копии, подразделы [(код, название, проверка)]
    ('kresla', 'Кресла', [117], [('rukovoditelya', 'Руководителя', ['для руководителя']), ('kompyuternye', 'Компьютерные', ['компьютерное']),
                                 ('operatorskie', 'Операторские и для кассиров', ['для кассиров', '~оператор']), ('posetiteley', 'Для посетителей и конференц-зала', ['для посетителей', 'конференц-зал']),
                                 ('igrovye', 'Игровые', ['игровые', '~игров']), ('detskie', 'Детские', ['для детей', '~детск'])]),
    ('stulya', 'Стулья', [131, 321], [('sektsii', 'Секции и многоместные', ['~местн', '~на раме', '~секци']), ('taburety', 'Табуреты', ['~табурет']), ('barnye', 'Барные и полубарные', ['барные', '~бар']), ('skladnye', 'Складные и штабелируемые', ['~склад', '~штабел']),
                                     ('derevyannye', 'На деревянном каркасе', ['#321', '~дерев', '~венск', '~ wd', '$derevo']), ('uchenicheskie', 'Ученические', ['учебное', 'школа', '~учен']),
                                     ('kafe', 'Для кафе и ресторанов', ['в кафе', 'HoReCa', 'в ресторан']), ('ofisnye', 'Офисные и для посетителей', ['для офиса', 'для посетителей', 'для бизнеса', '*'])]),
    ('myagkaya-mebel', 'Мягкая мебель', [133], [('divany', 'Диваны', ['~диван', '~2-х мест', '~3-х мест']), ('pufy', 'Пуфы и банкетки', ['~пуф', '~банкет']),
                                               ('moduli', 'Модульные системы', ['~модул', '~секци', '~угл', '~угол']), ('kresla', 'Кресла', ['~кресл'])]),
    ('stoly', 'Столы и основания', [132], [('stoly', 'Столы', ['^stol']), ('podstolya', 'Подстолья и основания', ['^podst']), ('uchenicheskie', 'Ученические столы и каркасы', ['^uchen'])]),
    ('zaly', 'Для залов и аудиторий', [140], [('teatralnye', 'Театральные кресла', ['~театр']), ('na-balke', 'Секции на балке', ['~балк', '~секци', '~мест']),
                                              ('auditornye', 'Аудиторные', ['~аудитор']), ('chasti', 'Комплектующие секций', ['~накладк', '~подлокотн', '~опора', '~столик', '~сиденье'])]),
    ('medicina', 'Медицина и лаборатории', [320], [('stulya', 'Стулья и табуреты', ['~стул', '~табур', '~хокер', '~сфер', '~мяч']), ('kushetki', 'Кушетки, банкетки, скамьи', ['~кушет', '~банкет', '~скам', '~кроват']),
                                                ('myagkaya', 'Мягкая мебель для холлов', ['~диван', '~модул', '~пуф', '~угл', '~сектор', '~мест']), ('kresla', 'Кресла', ['~кресл', '*'])]),
    ('detskaya-i-shkolnaya', 'Детская и школьная', [135, 138], [('detskaya', 'Детская мебель', ['#135']), ('shkolnaya', 'Школьная мебель', ['#138'])]),
    ('aksessuary', 'Аксессуары', [134, 136, 137], [('veshalki', 'Вешалки', ['#134']), ('urny', 'Урны', ['#136']), ('banketki', 'Банкетки и кушетки', ['#137'])]),
    ('materialy', 'Ткани и материалы', [139], []),
    ('komplektuyushchie', 'Комплектующие', [289], []),
]
SEC2G = {s: g[0] for g in GROUPS for s in g[2]}
OLDSEC = {SECS[s]['code']: SEC2G.get(s) for s in SECS if s in SEC2G}   # старый код раздела → новая группа
SPACES = [('ofis', 'Офис', ['для офиса', 'для руководителя', 'компьютерное', 'конференц-зал', 'для посетителей', 'для кассиров', 'для бизнеса'], []),
          ('horeca', 'Кафе, рестораны, отели', ['HoReCa', 'в кафе', 'в ресторан', 'в отель', 'барные'], []),
          ('dom', 'Дом', ['для дома', 'игровые'], []), ('shkoly', 'Школы и аудитории', ['учебное', 'школа', 'в аудиторию', 'для детей'], [138, 135]),
          ('medicina', 'Медицина и лаборатории', ['в лабораторию'], [320]), ('zaly-ozhidaniya', 'Залы ожидания и театры', ['для холла'], [140, 137])]


TABLES_K = {'k-khab', 'k-eklat', 'k-marbl', 'k-glos', 'k-veyron', 'k-bayt', 'k-drop', 'k-ekstrim'}


def hit(rule, it, pt):
    if rule == '*': return False
    if rule.startswith('^'): return it.get('_tk') == rule[1:]
    if rule.startswith('$'): return rule[1:] in it.get('_fk', [])
    if rule.startswith('#'): return it['sectionId'] == int(rule[1:])
    if rule.startswith('~'): return rule[1:] in it['_nm']
    return rule in pt


# признаки для фильтров: из «Исполнений», характеристик и описания
RX = {'obivka': [('tkan', 'Ткань', r'ткан|рогож|велюр|флок|шенил|микрофиб|жаккард|сканди|hugo|teddy'), ('ekokozha', 'Экокожа', r'экокож|иск\.?\s*кож|искусств\w* кож|кожзам|eco[\s-]|\beco\b|\bdo\b|\bpu\b'),
                   ('kozha', 'Кожа', r'натуральн\w* кож|\bкожа\b(?!\s*зам)'), ('setka', 'Сетка', r'сетк|mesh|\btw\b|\bdw\b'), ('plastik', 'Пластик', r'пластик|полипроп')],
      'mekhanizm': [('piastra', 'Пиастра', r'пиастр|газлифт'), ('topgan', 'Топ-ган', r'топ[-\s]?ган|top[-\s]?gun|\bтг\b'), ('multiblok', 'Мультиблок', r'мультиблок|синхрон'),
                    ('pvm', 'ПВМ / постоянный контакт', r'\bпвм\b|постоянн\w* контакт')],
      'karkas': [('khrom', 'Хром', r'хром|\bch\b|\bchrome\b'), ('poroshok', 'Порошковая окраска', r'порошк|окраск|\bbl\b|\bal\b|\bgr\b'), ('derevo', 'Дерево', r'дерев|бук|берез|массив|фанер'),
                 ('plastik', 'Пластик', r'пластик|нейлон|полиамид')]}
LBL = {k: {c: n for c, n, _ in v} for k, v in RX.items()}


def feats(it, d):
    ex = ' '.join(clean(v.get('name')) + ' ' + clean(v.get('value')) for g in (d.get('characteristics') or []) for v in g.get('values', []))
    t = (ex + ' ' + clean(d.get('description'))[:600] + ' ' + clean(it.get('name'))).lower()
    return {k: [c for c, _, r in v if re.search(r, t)] for k, v in RX.items()}


def num(v):
    m = re.search(r'\d+(?:[.,]\d+)?', clean(v)); return round(float(m.group(0).replace(',', '.'))) if m else None


# ---------- картинки: webp 1600 и миниатюра 480 (кэш) ----------
# 21.11.2026, Т. В.: «фото минимум 2К качеством, грузиться быстро на плохом интернете; бежевые обводки — убрать».
#   i2 — 2048 px (меньше — увеличение ×2 нейросетью FSRCNN, затем точная подгонка), m2 — 1024 px (телефон), t2 — 480 px (списки).
#   Фон студийного снимка: прозрачность — на белый; светлый однотонный фон по краям (кремовый, серый, желтоватый) — заливкой от краёв в чистый белый.
for _d in ('i2', 'm2', 't2', 'h'): os.makedirs(os.path.join(CACHE, _d), exist_ok=True)
try:
    import cv2, numpy as _np
    _SR = cv2.dnn_superres.DnnSuperResImpl_create(); _SR.readModel(FSU + '/FSRCNN_x2.pb'); _SR.setModel('fsrcnn', 2)
except Exception:
    _SR = None
BIG, MID, SM = 2048, 1024, 480


def up2(im):   # до 2048: Lanczos + лёгкая резкость (FSRCNN на 2 ядрах — 3–4 с на снимок, 2000 снимков — часы; разница на белом фоне незаметна)
    from PIL import ImageFilter
    r = min(BIG / max(im.size), 2.6)
    if r <= 1.05: return im
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    return im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=60, threshold=2))


def whiten(im):   # светлый нейтральный фон, связный с краем кадра (белый, серые плашки каталога) → чистый белый; предмет не трогаем
    a = _np.asarray(im.convert('RGB')).astype(_np.int16)
    lum = a.mean(axis=2); chroma = a.max(axis=2) - a.min(axis=2)
    cand = ((lum > 212) & (chroma < 12)).astype(_np.uint8)
    edge = _np.concatenate([cand[0], cand[-1], cand[:, 0], cand[:, -1]])
    if edge.mean() < .6: return im, False          # края не светлые и не нейтральные — интерьер, ткань или тёмный снимок: как есть
    if (lum > 250).mean() > .97: return im, False   # уже белый
    n, lab = cv2.connectedComponents(cand, connectivity=4)
    border = _np.unique(_np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])); border = border[border > 0]
    bgm = _np.isin(lab, border).astype(_np.float32)
    fg = 1 - bgm.mean()
    if fg < .14: return im, False                    # почти всё ушло бы в фон — светлый предмет (белое кресло): не трогать
    fgm = bgm < .5
    if fgm.any() and (lum[fgm] > 200).mean() > .45: return im, False   # сам предмет светлый (белый пластик, хром) — заливка съест его края
    bgm = cv2.GaussianBlur(bgm, (0, 0), 1.0)[:, :, None]   # мягкий край, без «ореола»
    out = a * (1 - bgm) + 255 * bgm
    return Image.fromarray(out.clip(0, 255).astype(_np.uint8)), True


import sys as _s; _s.path.insert(0, FSU); import info_man as _IM; MAN = _IM.load()   # 07.12.2026: исходники инфографики удалены — ключ из описи
import re as _re
_VERD = _re.compile(r'^/home/claude/(?:fabrika/src/Исходники/)?build/fsu\.(?:\d{14}|pre-link|live\d+|part)/')
def key(p):   # 07.12.2026, Т. В.: «надо исправлять обязательно» — путь внутри папки версии сайта (fsu.<время>) приводим к build/fsu/:
    #   файлы копии переносятся в новую версию жёсткими ссылками (размер и время те же), и ключ фото больше не меняется от сборки к сборке —
    #   в выпуск идут только новые и изменённые картинки
    if not os.path.exists(p) and p in MAN: return MAN[p]['k']
    st = os.stat(p); rp = _VERD.sub('/home/claude/build/fsu/', os.path.realpath(p))
    return hashlib.md5(('%s|%d|%d' % (rp, st.st_size, int(st.st_mtime))).encode()).hexdigest()[:16]


def dhash(im):   # 64 бит: повторы одного и того же снимка в галерее (разные имена/размеры) — по сходству
    g = im.convert('L').resize((9, 8)); px = list(g.get_flattened_data() if hasattr(g, 'get_flattened_data') else g.getdata())
    return sum(1 << i for i in range(64) if px[(i // 8) * 9 + i % 8] > px[(i // 8) * 9 + i % 8 + 1])


LITK = ('sun', 'moon', 'day', 'night')   # 21.11.2026, Т. В.: «Солнце/Луна» — товар под солнцем / под луной, офис днём / ночью
def LIT(p): return '/work/fsu/ai/' in p and os.path.basename(p)[:-4] in LITK


SITE_N = [os.path.join(BASE, 'n'), '/home/claude/build/live_mirror/fsu/n']   # ревью 10.12 (P4-63): собранный и действующий «Сайт» — запасной источник готовых картинок


def _from_site(p, k, a, m, b, hf):
    """Исходник удалён (опись info_cached.json) и кэша нет (чистка кэша 10.12) — взять готовые i/m/t из собранного сайта. → (k, h) или None."""
    for n in SITE_N:
        src = [os.path.join(n, 'i', k + '.webp'), os.path.join(n, 'i', 'm', k + '.webp'), os.path.join(n, 'i', 't', k + '.webp')]
        if all(os.path.exists(x) for x in src):
            for x, y in zip(src, (a, m, b)):
                try: os.link(x, y)
                except OSError: shutil.copy2(x, y)
            open(hf, 'w').write(str(MAN[p]['h'])); return k, MAN[p]['h']
    return None


def conv(p):
    try: k = key(p) + 'v2'   # ревью 10.12 (P4-63): нет ни файла, ни записи в описи — пропуск с причиной, а не падение всей сборки
    except OSError as e: return None, 'нет файла: %s' % e
    a, m, b, hf = [os.path.join(CACHE, d, k + '.webp') for d in ('i2', 'm2', 't2')] + [os.path.join(CACHE, 'h', k)]
    if os.path.exists(a) and os.path.exists(m) and os.path.exists(b):
        if not os.path.exists(hf): open(hf, 'w').write(str(dhash(Image.open(b))))
        return k, int(open(hf).read())
    if not os.path.exists(p) and p in MAN:
        r = _from_site(p, k, a, m, b, hf)
        return r if r else (None, 'нет исходника и кэша (удалены чисткой), нет и в собранном сайте — восстановить: python3 work/fsu/fetch_all_0512.py')
    try:
        im = Image.open(p); im.load()
        if im.mode in ('P', 'LA', 'RGBA', 'PA') or 'transparency' in im.info:
            im = im.convert('RGBA'); bg = Image.new('RGB', im.size, (255, 255, 255)); bg.paste(im, mask=im.split()[3]); im = bg
        else:
            im = im.convert('RGB')
            if '/infographic/' not in p and not LIT(p): im, _ = whiten(im)   # инфографика и кадры «Солнце/Луна» — свой фон: не трогаем
        bb = None if ('/infographic/' in p or LIT(p)) else Image.eval(im.convert('L'), lambda v: 255 if v < 247 else 0).getbbox()   # белые поля вокруг предмета — срезать, оставив 5 % (не у инфографики)
        if bb:
            pad = int(max(bb[2] - bb[0], bb[3] - bb[1]) * .05); bb = (max(0, bb[0] - pad), max(0, bb[1] - pad), min(im.width, bb[2] + pad), min(im.height, bb[3] + pad))
            if (bb[2] - bb[0]) * (bb[3] - bb[1]) < .97 * im.width * im.height: im = im.crop(bb)
        big = up2(im) if max(im.size) < BIG else im
        f = big.copy(); f.thumbnail((BIG, BIG), Image.LANCZOS); f.save(a + '.tmp', 'WEBP', quality=82, method=4); os.replace(a + '.tmp', a)
        f = im.copy() if max(im.size) >= MID else big.copy(); f.thumbnail((MID, MID), Image.LANCZOS); f.save(m + '.tmp', 'WEBP', quality=80, method=5); os.replace(m + '.tmp', m)
        t = im.copy(); t.thumbnail((SM, SM), Image.LANCZOS); t.save(b + '.tmp', 'WEBP', quality=78, method=5); os.replace(b + '.tmp', b)
        h = dhash(t); open(hf, 'w').write(str(h)); return k, h
    except Exception as e:
        return None, str(e)


def fpath(src):   # путь копии /fsu/upload/... → файл
    if not src: return None
    if src.startswith('/home/'): return src if (os.path.exists(src) or os.path.realpath(src) in MAN) else None
    p = os.path.join(BASE, src.replace('/fsu/', '', 1).lstrip('/')); return p if os.path.exists(p) else None


AIV = [('side', 'сбоку'), ('back', 'сзади'), ('rear34', 'три четверти сзади'), ('front34r', 'три четверти спереди'), ('front34l', 'три четверти спереди слева'), ('detail', 'деталь')]
gal = {}; need = set()
for it in ITEMS:
    c = it['code']; d = PAGE.get(c, {}); g = GAP.get(c, {}); L = []; seen = set()
    def add(p, ai=False, kind='photo'):
        if not p: return
        p = os.path.realpath(p)
        if p in seen: return
        seen.add(p); L.append({'p': p, 'ai': ai, 'k': kind})
    for ph in (d.get('photos') or it.get('photos') or []): add(fpath(ph.get('src')))
    for p in g.get('studio', []) + g.get('detail_files', []): add(fpath(p))
    for p in PHOTO_ADD.get(c, []): add(fpath(p))   # №437: новые фото товара с FTP
    # 21.11.2026, Т. В. («Катрин»: спинка сзади нарисована неверно): «три четверти сзади» ИИ путает — переносит строчку лицевой стороны на спинку;
    #   такие кадры не ставим совсем; отдельные неудачные кадры — в work/fsu/ai/_reject.json {"код": ["вид", …]}
    for v, _ in AIV:
        if v == 'rear34' or v in REJ.get(c, []): continue
        add(os.path.join(AI, c, v + '.png') if os.path.exists(os.path.join(AI, c, v + '.png')) else None, True, 'angle')
    for p in g.get('interior', []): add(fpath(p), False, 'interior')
    for v in ('interior', 'interior2'):
        if v in REJ.get(c, []): continue
        add(os.path.join(AI, c, v + '.png') if os.path.exists(os.path.join(AI, c, v + '.png')) else None, True, 'interior')
    for v in LITK:   # кадры тем: не в общую галерею — отдельно (сайт сам берёт свой под тему)
        if v in REJ.get(c, []): continue
        q = os.path.join(AI, c, v + '.png')
        if v == 'night' and c not in OKNIGHT: continue   # 22.11.2026, Т. В. («синий фон»): ночные кадры — только утверждённые по новым правилам
        if os.path.exists(q): add(q, True, v)
    for q in sorted(glob.glob(os.path.join(AI, c, 'col', '*.png'))): add(q, True, 'cv:' + os.path.basename(q)[:-4])   # фото исполнения по цвету (после ✅ Т. В.)
    for p in INFO.get(c, []): add(p, False, 'info')   # 21.11.2026, Т. В.: «где вся инфографика с FTP» — в галерею после фото и интерьеров
    for p in INFO_ADD.get(c, []): add(fpath(p), False, 'info')   # №437: инфографика маркетплейсов из новых папок FTP (assort/info_add.json)
    gal[c] = L; need.update(x['p'] for x in L)
for f in ('fsu_photo_gap',): pass
K2 = {}; DH = {}; bad = []
with CF.ProcessPoolExecutor(O.jobs) as ex:
    for p, (k, e) in zip(sorted(need), ex.map(conv, sorted(need), chunksize=8)):
        if k: K2[p] = k; DH[p] = e
        else: bad.append((p, e))
if bad: print('ВНИМАНИЕ: %d картинок пропущено (нет файла или не читается), первые: %s' % (len(bad), '; '.join('%s — %s' % (os.path.basename(p), str(e)[:80]) for p, e in bad[:5])), flush=True)   # ревью 10.12 (P4-63)
DUPD = int(os.environ.get('FSU_DUPD', '3')); dups = 0
for c, L in gal.items():   # повторы: расстояние Хэмминга ≤ 5 из 64 — оставляем первый (реальные фото идут раньше ИИ)
    keep = []
    for x in L:
        if x['k'] in LITK or x['k'].startswith('cv:'): keep.append(x); continue   # кадры тем не сравниваем: они похожи на фото по замыслу
        h = DH.get(x['p'])
        if h is not None and any(bin(h ^ DH[y['p']]).count('1') <= DUPD for y in keep if y['k'] not in LITK and DH.get(y['p']) is not None): dups += 1; continue
        keep.append(x)
    gal[c] = keep

# ---------- сборка out/ ----------
shutil.rmtree(OUT, ignore_errors=True); N = os.path.join(OUT, 'n'); os.makedirs(os.path.join(N, 'd', 'p')); os.makedirs(os.path.join(N, 'i', 't')); os.makedirs(os.path.join(N, 'i', 'm'))
used = set()
def img(p):
    k = K2.get(p)
    if not k: return None
    if k not in used:
        used.add(k)
        for sub, dst in (('i2', os.path.join(N, 'i', k + '.webp')), ('m2', os.path.join(N, 'i', 'm', k + '.webp')), ('t2', os.path.join(N, 'i', 't', k + '.webp'))):
            try: os.link(os.path.join(CACHE, sub, k + '.webp'), dst)
            except OSError: shutil.copy2(os.path.join(CACHE, sub, k + '.webp'), dst)
    return k


LIVEN = '/home/claude/build/live_mirror/fsu/n'   # 26.11.2026: копия действующего «Сайта» (tools/live_mirror.py)
def _live(c):
    try: return _rj(os.path.join(LIVEN, 'd', 'p', c + '.json'))
    except Exception: return None
def _keep(k):   # снимок действующего портала в out/ (как img(), только из копии)
    if k in used: return True
    src = [(os.path.join(LIVEN, 'i', k + '.webp'), os.path.join(N, 'i', k + '.webp')), (os.path.join(LIVEN, 'i', 'm', k + '.webp'), os.path.join(N, 'i', 'm', k + '.webp')),
           (os.path.join(LIVEN, 'i', 't', k + '.webp'), os.path.join(N, 'i', 't', k + '.webp'))]
    if not all(os.path.exists(a) for a, _ in src): return False
    for a, b in src:
        try: os.link(a, b)
        except OSError: shutil.copy2(a, b)
    used.add(k); return True


idx = []; cards = {}
for it in ITEMS:
    c = it['code']; d = PAGE.get(c, {}); it['_nm'] = clean(it['name']).lower(); iid = int(it['id'])
    gcode = SEC2G.get(it['sectionId']) or 'komplektuyushchie'
    if gcode == 'komplektuyushchie' and re.search(r'подстол|основание стол', it['_nm']): gcode = 'stoly'   # 21.11.2026: подстолья и основания — к столам, не в комплектующие
    if re.search(r'^кресло\b|\bкресло$', it['_nm']) and gcode == 'stulya': gcode = 'kresla'
    # 22.11.2026, Т. В.: «куда-то делись все столы» — столы каталога 2025 (k-*) лежали в «Стульях», ученические каркасы и столешницы — в «Комплектующих»
    tk = None
    if c in TABLES_K or (c.startswith('k-') and re.search(r'столешниц', clean(json.dumps(d, ensure_ascii=False)).lower()) and not re.search(r'стул|табурет|кресл', it['_nm'])): tk = 'stol'
    elif re.search(r'подстол|основание .?стол|каркас для стола|каркас стола', it['_nm']) and not re.search(r'ученич', it['_nm']): tk = 'podst'
    elif re.search(r'стол[аеу]? ученич|столешниц.*ученич|ученич.*стол|каркас для стола ученич|столешница \+', it['_nm']): tk = 'uchen'
    if tk: gcode = 'stoly'; it['_tk'] = tk
    G = next(x for x in GROUPS if x[0] == gcode)
    pt = (tags.get(iid) or {}).get('mp-purpose', [])
    fe = feats(it, d); it['_fk'] = fe['karkas']
    subs = [s[0] for s in G[3] if any(hit(r, it, pt) for r in s[2])]
    if not subs and gcode == 'kresla':   # без меток назначения: по опоре и высоте спинки
        t = ' '.join(clean(v.get('value')) + ' ' + clean(v.get('name')) for g0 in (d.get('characteristics') or []) for v in g0.get('values', [])).lower()
        hm = num(d.get('heightMax')) or 0
        subs = ['posetiteley'] if re.search(r'полоз|ножк', t) and not re.search(r'ролик|крестовин|пиастр|топ-ган|газлифт', t) else (['rukovoditelya'] if hm >= 1180 else ['kompyuternye'])
    if not subs: subs = [s[0] for s in G[3] if '*' in s[2]]
    sub = subs[0] if subs else ('drugie' if G[3] else '')
    gl = [{'k': img(x['p']), 'ai': x['ai'], 't': x['k']} for x in gal[c]]; gl = [x for x in gl if x['k']]
    lit = {x['t']: x['k'] for x in gl if x['t'] in LITK}; cvs = {x['t'][3:]: x['k'] for x in gl if x['t'].startswith('cv:')}; gl = [x for x in gl if x['t'] not in LITK and not x['t'].startswith('cv:')]
    # 26.11.2026 (полная сборка): исходники ИИ-кадров и интерьеров после перезапуска облака 25.11 утеряны — карточка действующего портала
    #   (копия build/live_mirror) — основа: её снимки, кадры тем и цвета сохраняются как есть, новые местные фото добавляются в конец
    LV = _live(c)
    if LV:
        _loc = gl; _have = set(); gl = []
        for x in (LV.get('ph') or []) + (LV.get('in') or []):
            if x.get('k') and x['k'] not in _have and _keep(x['k']): gl.append(dict(x)); _have.add(x['k'])
        gl += [x for x in _loc if x['k'] not in _have]
        for t, k in (LV.get('th') or {}).items():
            if k and _keep(k) and t not in lit: lit[t] = k   # 06.12.2026: местный исходник кадра темы важнее старого ключа портала (старые интерьеры были обрезаны полями)
        for t, k in (LV.get('cv') or {}).items():
            if t not in cvs and k and _keep(k): cvs[t] = k
    photos = [x for x in gl if x['t'] not in ('interior', 'info')]; inter = [x for x in gl if x['t'] == 'interior']; infg = [x for x in gl if x['t'] == 'info']
    h = [num(d.get('heightMin')) or None, num(d.get('heightMax')) or None]
    w = num(d.get('widthMax')) or num(d.get('widthMin')); dp = num(d.get('depthMax')) or num(d.get('depthMin'))
    pur = pt; mat = (tags.get(iid) or {}).get('lp-materials', [])
    sp = [s[0] for s in SPACES if set(pur) & set(s[2]) or it['sectionId'] in s[3]]
    url = '/fsu/catalog/%s/%s%s' % (gcode, (sub + '/') if sub else '', c)
    e = {'c': c, 'n': clean(it['name']), 'g': gcode, 's': sub, 'ss': subs, 'u': url, 'i': photos[0]['k'] if photos else (inter[0]['k'] if inter else None),
         'i2': photos[1]['k'] if len(photos) > 1 else None, 'ia': bool((photos or inter) and (photos or inter)[0]['ai']), 'ia2': bool(len(photos) > 1 and photos[1]['ai']), 'ts': lit.get('sun'), 'tm': lit.get('moon'), 'np': len(photos), 'nai': sum(1 for x in gl if x['ai']), 'ni': len(inter),
         'hit': iid in POP or bool(d.get('hit')), 'pur': pur, 'mat': mat, 'sp': sp, 'f': fe, 'h': h, 'w': w, 'dp': dp,
         'st': len(d.get('inStores') or []), 'q': ' '.join([clean(it['name']), clean(d.get('articul')), ' '.join(pur), ' '.join(mat), G[1]]).lower().replace('ё', 'е')}
    idx.append(e)
    ch = [{'t': clean(g0.get('title')), 'v': [[clean(v.get('name')), clean(v.get('value'))] for v in g0.get('values', [])]} for g0 in (d.get('characteristics') or [])]
    for _mode, _src in (('fill', DIMF), ('fix', DIMR)):   # 28.11.2026: габариты/вес из 1С — пустые дополняем, расхождения (с FSU_DIMS_REVIEW=1) заменяем
        _dx = _src.get(c)
        if not _dx: continue
        _g = next((g0 for g0 in ch if g0['t'] == 'Габариты'), None)
        if _g is None: _g = {'t': 'Габариты', 'v': []}; ch.insert(0, _g)
        for _n in ('Ширина', 'Глубина', 'Высота', 'Вес'):
            if _n not in _dx: continue
            _i = next((j for j, v in enumerate(_g['v']) if v[0] == _n), None)
            if _i is None: _g['v'].append([_n, _dx[_n]])
            elif _mode == 'fix': _g['v'][_i][1] = _dx[_n]
        for _k in ('w', 'dp', 'h'):
            if _dx.get(_k) and (_mode == 'fix' or not (e[_k] if _k != 'h' else any(e['h']))): e[_k] = _dx[_k]
    _cf = DIMC.get(c)
    if _cf:   # 28.11.2026: подтверждённые технологом ошибки — исправить или убрать до свежей выгрузки 1С
        _g = next((g0 for g0 in ch if g0['t'] == 'Габариты'), None)
        if _g is not None:
            _g['v'] = [v for v in _g['v'] if v[0] not in (_cf.get('drop') or [])]
            for _n, _val in (_cf.get('fix') or {}).items():
                _i = next((j for j, v in enumerate(_g['v']) if v[0] == _n), None)
                if _i is None: _g['v'].append([_n, _val])
                else: _g['v'][_i][1] = _val
        for _n, _k in (('Ширина', 'w'), ('Глубина', 'dp')):
            if _n in (_cf.get('drop') or []): e[_k] = None
        if 'Высота' in (_cf.get('drop') or []) and not _cf.get('h'): e['h'] = [None, None]   # ревью 10.12 (P3-35): удалённая технологом высота не остаётся в плитках и подборе
        if _cf.get('h'): e['h'] = _cf['h']
    for _n, _val in ((CHADD.get(c) or {}).get('v') or []):   # 28.11.2026: характеристики из ответов сотрудников
        _gt = CHADD[c].get('group') or 'Конструкция'
        _g = next((g0 for g0 in ch if g0['t'] == _gt), None)
        if _g is None: _g = {'t': _gt, 'v': []}; ch.append(_g)
        if not any(v[0] == _n for v in _g['v']): _g['v'].append([_n, _val])
    ft = [{'n': clean(f.get('name')), 'i': img(fpath((f.get('image') or {}).get('src'))) if f.get('image') else None} for f in ((d.get('features') or {}).get('items') or [])]
    desc = re.split(r'По прайсу', clean(d.get('description')))[0].strip()
    if len(re.sub(r'<[^>]+>', '', desc)) < 200 and DESCN.get(c): desc = DESCN[c]; DESC_USED.append(c)   # 22.11.2026, Т. В.: «полное описание — если нет, написать» (work/fsu/desc/out.json, проверено Claude)
    sim = [BYID[s]['code'] for s in SIM.get(iid, []) if s in BYID]
    cards[c] = {'c': c, 'n': e['n'], 'art': clean(d.get('articul')), 'desc': desc, 'ph': photos, 'in': inter, 'inf': infg, 'th': lit, 'ch': ch, 'ft': ft, 'st': d.get('inStores') or [], 'sim': sim}
    # 22.11.2026, Т. В. (карточка А): все исполнения по прайсу 28.10 — цена и опции; документы/видео товара — assort/docs.json
    _pm = (PT.get(c) or {}).get('m')
    _pms = {x.strip() for x in (PMAP[c] if c in PMAP else ([_pm] if _pm else []))}   # 28.11.2026: несколько моделей прайса на карточку; [] — своей модели в прайсе нет
    cards[c]['pr'] = [[r['p1'], dict({k.strip(): str(v).strip() for k, v in r['opt'].items() if str(v).strip() not in ('-', '') and k.strip() not in ('I',)}, **({'Модель': re.sub(r'\s+', ' ', r['m']).strip()} if len(_pms) > 1 else {}))] for r in PR if r['m'].strip() in _pms]   # несколько моделей — выбор «Модель» (n/app.js: GO)
    cards[c]['docs'] = [x for x in DOCS.get(c, []) if isinstance(x, dict) and DOCS_RX.match(str(x.get('u', '')))]
    # 29.11.2026 (агент fsu): свои файлы /fsu/… — относительным адресом (полный https://techfabrikant.ru/fsu/… вне портала даёт 404, в проверке ссылок считался внешним)
    cards[c]['docs'] = [dict(x, u=re.sub(r'^https://techfabrikant\.ru(?=/fsu/)', '', str(x['u']), flags=re.I)) for x in cards[c]['docs']]
    cards[c]['col'] = COLS.get(c, {}); cards[c]['cv'] = cvs
# похожие: из копии, иначе — тот же подраздел (хиты первыми)
for e in idx:
    cd = cards[e['c']]
    if len(cd['sim']) < 6:
        more = [x['c'] for x in sorted(idx, key=lambda x: (not x['hit'], -x['np'])) if x['g'] == e['g'] and x['s'] == e['s'] and x['c'] != e['c'] and x['c'] not in cd['sim'] and x['i']]
        cd['sim'] += more[:8 - len(cd['sim'])]
    _wj(cd, os.path.join(N, 'd', 'p', e['c'] + '.json'), ensure_ascii=False, separators=(',', ':'))
groups = []
for gcode, gname, secs, subs in GROUPS:
    its = [e for e in idx if e['g'] == gcode]
    cov = next((e['i'] for e in its if e['hit'] and e['i']), next((e['i'] for e in its if e['i']), None))
    ss = [{'c': s[0], 'n': s[1], 'k': sum(1 for e in its if s[0] in e['ss'])} for s in subs]
    if subs and any(not e['ss'] for e in its): ss.append({'c': 'drugie', 'n': 'Другие', 'k': sum(1 for e in its if not e['ss'])})
    groups.append({'c': gcode, 'n': gname, 'k': len(its), 'i': cov, 'subs': [s for s in ss if s['k']], 'sec': secs})
spaces = []; _used = set()
for code, name, tg, sc in SPACES:
    its = sorted([e for e in idx if code in e['sp'] and e['i']], key=lambda e: (not e['hit'], -e['np']))
    _li = next((cards[e['c']]['th'] for e in its if cards.get(e['c'], {}).get('th', {}).get('day') and e['c'] not in _used), {}); _used.update(e['c'] for e in its if cards.get(e['c'], {}).get('th') is _li)   # 22.11.2026: обложка пространства — интерьер день/ночь на всю плитку
    spaces.append({'c': code, 'n': name, 'k': sum(1 for e in idx if code in e['sp']), 'i': [e['i'] for e in its[:3]], 'd': _li.get('day'), 'nt': _li.get('night')})
FL = {'pur': sorted({p for e in idx for p in e['pur']}), 'mat': sorted({p for e in idx for p in e['mat']}), 'lbl': LBL}
meta = {'v': X.get('t') or '', 'total': len(idx), 'groups': groups, 'spaces': spaces, 'stores': STORES, 'fl': FL,
        'old': OLDSEC, 'hits': [e['c'] for e in sorted(idx, key=lambda e: -e['np']) if e['hit'] and e['i']][:16]}
_wj({'meta': meta, 'items': idx}, os.path.join(N, 'd', 'idx.json'), ensure_ascii=False, separators=(',', ':'))

# 22.11.2026, Т. В.: «120 кадров» + «предмет на максимум рамки» — разбор каждого снимка заранее (фон, рамка предмета, сцена/нет),
# чтобы страница не считала пиксели на телефоне: n/d/im.json {ключ: [x0,x1,y0,y1,"rrggbb","rrggbb","rrggbb",сцена]} (поля сверху/снизу и слева/справа берутся из rrggbb)
def immeta(fp):
    from PIL import Image as _I
    im = _I.open(fp).convert('RGB'); ar = im.height / max(1, im.width); W = max(16, round(96 / ar)) if ar > 1.5 else 64; H = min(96, max(16, round(W * ar))); im = im.resize((W, H), _I.BILINEAR); px = im.load()
    e = [px[x, 0] for x in range(W)] + [px[x, H - 1] for x in range(W)] + [px[0, y] for y in range(1, H - 1)] + [px[W - 1, y] for y in range(1, H - 1)]
    df = lambda a, b: abs(a[0] - b[0]) + abs(a[1] - b[1]) + abs(a[2] - b[2])
    best, ref = -1, e[0]
    for i, q in enumerate(e):
        if i % 3: continue
        k = sum(1 for r in e if df(q, r) <= 36)
        if k > best: best, ref = k, q
    if best < len(e) * 0.55: return [0, 1, 0, 1, '000000', '000000000000', '000000000000', 1]   # CG-67: тот же формат, что у обычных
    def med(L):
        o = tuple(sorted(c[j] for c in L)[len(L) // 2] for j in range(3)); return ref if df(o, ref) > 30 else o
    iy, ix = round(H * .04), round(W * .04)
    tb = med([px[x, iy] for x in range(W)]), med([px[x, H - 1 - iy] for x in range(W)])
    lr = med([px[ix, y] for y in range(H)]), med([px[W - 1 - ix, y] for y in range(H)])
    x0, x1, y0, y1 = W, -1, H, -1
    for y in range(H):
        for x in range(W):
            if df(px[x, y], ref) > 60:
                x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y)
    h = lambda c: '%02x%02x%02x' % c
    if x1 <= x0 or y1 <= y0: x0, x1, y0, y1 = 0, W - 1, 0, H - 1
    return [round(x0 / W, 3), round((x1 + 1) / W, 3), round(y0 / H, 3), round((y1 + 1) / H, 3), h(ref), h(tb[0]) + h(tb[1]), h(lr[0]) + h(lr[1]), 0]
IMMV = 'v2'   # CG-67: версия алгоритма разбора — смена версии сбрасывает кэш
_imc_p = os.path.join(CACHE, 'immeta_%s.json' % IMMV)
try: _imc = _rj(_imc_p)
except Exception: _imc = {}
IMM = {}; _st = {'ожидалось': 0, 'посчитано': 0, 'пропущено': 0}; _skip = []   # CG-67 круг 5: полный учёт разбора
for _f in os.listdir(os.path.join(N, 'i', 't')):
    if not _f.endswith('.webp'): continue
    _k = _f[:-5]
    _st['ожидалось'] += 1
    if _k not in _imc:
        try: _imc[_k] = immeta(os.path.join(N, 'i', 't', _f)); _st['посчитано'] += 1
        except Exception: _st['пропущено'] += 1; _skip.append(_k); continue
    IMM[_k] = _imc[_k]
_wj(_imc, _imc_p)
_wj(IMM, os.path.join(N, 'd', 'im.json'), separators=(',', ':'))
_hx = re.compile(r'^[0-9a-f]{6}$'); _hx2 = re.compile(r'^[0-9a-f]{12}$')   # CG-67: та же проверка, что vm() в app.js
_bad = [k for k, m in IMM.items() if not (isinstance(m, list) and len(m) == 8 and all(isinstance(m[i], (int, float)) and 0 <= m[i] <= 1 for i in range(4)) and m[0] < m[1] and m[2] < m[3]
        and m[7] in (0, 1) and _hx.match(str(m[4])) and _hx2.match(str(m[5])) and _hx2.match(str(m[6])))]
print('im.json: ожидалось %d, посчитано заново %d, пропущено %d, в файле %d, не прошли проверку %d' % (_st['ожидалось'], _st['посчитано'], _st['пропущено'], len(IMM), len(_bad)))
IMREP = {**_st, 'в_файле': len(IMM), 'невалидно': len(_bad), 'пропущены': _skip[:50], 'невалидные': _bad[:50], 'версия': IMMV}

# ---------- оболочка: app.css, app.js, back.html, index.html (маршрутизатор) ----------
for f in ('ds.css', 'app.css', 'app.js', 'boot.js'): shutil.copy2(os.path.join(HERE, 'site', f), os.path.join(N, f))
shutil.copy2(os.path.join(FSU, 'fsu_back.html'), os.path.join(N, 'back.html'))
def _rt(p):
    with open(p, encoding='utf-8') as f: return f.read()
def _wt(p, t):
    with open(p, 'w', encoding='utf-8') as f: f.write(t)
logo = _rt(os.path.join(BASE, 'f/media/brand/logo-black.svg'))
logo = re.sub(r'fill="#000(?:000)?"', 'fill="currentColor"', logo)
logo = re.sub(r'<svg([^>]*?)\swidth="(\d+)"\s+height="(\d+)"', lambda m: '<svg class="logo" role="img" aria-label="Фабрикант" viewBox="0 0 %s %s"%s' % (m.group(2), m.group(3), m.group(1)), logo, count=1)
_wt(os.path.join(N, 'logo.svg'), logo)
def _rb(p):
    with open(p, 'rb') as f: return f.read()
# 28.11.2026 (№439): подбор в 4 вопроса — n/d/pw.json (podbor_wizard.py), входит в версию
sys.path.insert(0, HERE); import podbor_wizard; PWREP = podbor_wizard.build(BASE, N, idx, cards)
_ch = hashlib.md5()   # CG-67: версия учитывает и im.json, и данные карточек (описания, документы, фото)
for _p in sorted(os.listdir(os.path.join(N, 'd', 'p'))): _ch.update(_rb(os.path.join(N, 'd', 'p', _p)))
ver = hashlib.md5(b''.join(_rb(os.path.join(N, f)) for f in ('ds.css', 'app.css', 'app.js', 'boot.js')) + _rb(os.path.join(N, 'd', 'idx.json')) + _rb(os.path.join(N, 'd', 'im.json')) + _rb(os.path.join(N, 'd', 'pw.json')) + _ch.digest()).hexdigest()[:10]
print('описания: применено %d из %d' % (len(DESC_USED), len(DESCN)))
# 21.11.2026 (B3): остальные страницы сайта — компания, новости, проекты, акции, остатки, подбор (pages_new.py; данные n/d/pg, pages.js/pages.css)
sys.path.insert(0, HERE); import pages_new; ver = pages_new.build(BASE, OUT, N, A, idx, ver)
ROUTE = r'^\/fsu\/(?:$|index\.html$|catalog(?:\/|$)|resheniya(?:\/|$)|poisk(?:\/|$)|company(?:\/|$)|projects(?:\/|$)|shares(?:\/|$)|stock(?:\/|$)|podbor(?:\/|$))'
early = ('<script>/* 21.11.2026: новый каталог /fsu/ — каталог, решения, поиск и главная открываются новой витриной; остальные страницы — прежней копией */'
         '(function(){var R=/%s/,p=location.pathname;window.FSU_NEW_V="%s";'
         'if(R.test(p)){document.write(\'<script src="/fsu/n/boot.js?v=%s"><\\/script><plaintext hidden style="display:none">\');return}'
         'function w(f){return function(s,t,u){try{var a=new URL(u,location.href);if(a.origin===location.origin&&R.test(a.pathname)){location.assign(a.href);return}}catch(e){}return f.apply(this,arguments)}}'
         'history.pushState=w(history.pushState);history.replaceState=w(history.replaceState)})()</script>') % (ROUTE, ver, ver)
sh = re.sub(r'<script>/\* 21\.11\.2026: новый каталог.*?</script>', '', SH, flags=re.S)
sh = sh.replace('<head>', '<head><meta charset="utf-8">' + early, 1)
# 29.11.2026 (агент fsu): applink.js вставлен сборкой портала относительным адресом — на /fsu/… он искался как /fsu/applink.js (404 на каждой странице сайта);
#   файл лежит в корне портала (build_enc.py копирует его в OUT/applink.js) — адрес делаем абсолютным
_APL = lambda t: t.replace('src="applink.js', 'src="/applink.js')
_wt(os.path.join(OUT, 'index.html'), _APL(sh))
_wt(os.path.join(OUT, 'old.html'), _APL(re.sub(r'<script>/\* 21\.11\.2026: новый каталог.*?</script>', '', SH, flags=re.S)))
rep = {'dups': dups, 'cards': len(idx), 'images': len(used), 'bad_images': len(bad), 'ai_images': sum(e['nai'] for e in idx), 'cards_ge5': sum(1 for e in idx if e['np'] >= 5),
       'cards_inter': sum(1 for e in idx if e['ni']), 'groups': {g['c']: g['k'] for g in groups}, 'ver': ver}
_wj({**rep, 'bad': bad[:50], 'desc': {'in': len(DESCN), 'used': len(DESC_USED), 'unknown_codes': sorted(set(DESCN) - set(cards))[:50]}, 'im': IMREP, 'ver': ver}, os.path.join(HERE, 'build_report.json'), ensure_ascii=False, indent=1)
print(json.dumps(rep, ensure_ascii=False))
