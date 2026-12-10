#!/usr/bin/env python3
"""НЕЗАВИСИМАЯ сверка цен со слайдов «Остатки» с прайсом (ревью 10.12.2026, находка P4-57).

Почему отдельный модуль: прежняя проверка брала «ожидаемую» цену из той же строки прайса, которую вернул
проверяемый код (price_basis.lookup), — сравнение сходилось всегда. Здесь строка прайса ищется заново,
своим разбором характеристики 1С по полям (обивка + цвет, каркас, механизм, подлокотники, опора, ролики),
без price_cols.score и без price_basis.lookup. Совпасть должны ВСЕ заполненные поля строки прайса.

check_item(price, warehouse, price_model, lead, slide_price, slide_kind) → dict(level, msg, expected, rows)
  level: 'ok' | 'warn' | 'error'
Правила:
  * исполнение найдено однозначно → цена на слайде обязана быть равна цене строки (для Крыма — I × 1,45 вверх до 10 ₽);
  * исполнение не найдено или неоднозначно → на слайде допустима только цена «от» = минимум модели по колонке, иначе ошибка;
  * границы правдоподобия: цена в пределах [мин; макс] модели по колонке склада и 300 ₽ … 300 000 ₽ — иначе ошибка.
"""
import re

BASIS_COL = {'ryazan': 'I', 'moskva': 'I', 'krasnodar': 'II', 'nn': 'II', 'samara': 'III', 'ekb': 'IV', 'simf': 'V'}
CRIMEA = {'simf': ('I', 145)}            # Т. В. 05.12.2026: Крым = колонка I × 1,45, вверх до 10 ₽
ABS_MIN, ABS_MAX = 300, 300000
RATIO = (0.6, 1.7)                        # цена базиса / медиана других базисов той же строки прайса (в прайсе 28.10 — 0,8…1,25)            # стул/кресло дешевле 300 ₽ или дороже 300 000 ₽ — это ошибка данных
FRAME = {'BL', 'CH', 'WH', 'AL', 'GD', 'BK', 'SOFTBL'}
_LAT = str.maketrans('АВЕКМНОРСТУХавекмнорстух', 'ABEKMHOPCTYXabekmhopctyx')


def _n(s):
    """Нормализация части строки: регистр, ё, пробелы, кириллица-двойник → латиница (ТК = TK)."""
    s = str(s or '').replace('ё', 'е').replace('Ё', 'Е').replace(' ', ' ')
    return re.sub(r'\s+', ' ', s).strip().translate(_LAT).lower()


def _mkey(s): return re.sub(r'[^a-zа-я0-9+]+', ' ', _n(s)).strip()


def _fam(word):
    w = _n(word)
    return 'tk' if w in (_n('мебельная'), 'tk') else w


_MARK = None


def parse_lead(ch):
    """Характеристика 1С «Ткань, TW, № 9 (черный), Ткань, S, №11 черный, Кожа иск., DO, №350 (черный) , г/п 100, ТГ, PL 680, ролик ст., BL»
    → dict(fam={семейство: цвет|None}, parts={нормализованные части}, frame={коды каркаса})."""
    global _MARK
    if _MARK is None: _MARK = {_n(x) for x in ('Ткань', 'Кожа иск.', 'Кожа иск', 'Экокожа')}
    parts = [p.strip() for p in str(ch or '').split(',')]
    fam, rest, i = {}, set(), 0
    while i < len(parts):
        p = parts[i]
        if _n(p) in _MARK and i + 1 < len(parts):
            f = _fam(parts[i + 1]); col = parts[i + 2] if i + 2 < len(parts) else ''
            m = re.search(r'(\d+)', col)
            fam[f] = m.group(1) if m else None
            if f == 'tk':                       # «Ткань, Мебельная, ТК-2(т.серый)» — номер после «ТК-»
                m2 = re.search(r'tk-?\s*(\d+)', _n(col)); fam[f] = m2.group(1) if m2 else fam[f]
            i += 3; continue
        if p: rest.add(_n(p))
        i += 1
    frame = {x.upper() for x in rest if x.upper() in FRAME}
    return dict(fam=fam, parts=rest, frame=frame)


def parse_uph(spec0):
    """Обивка строки прайса «TW + S + DO» / «Мебельная ТК-1(черный)/ТК-2(т.серый)» / «PV 1 (черный)» / «Velur»
    → {семейство: множество допустимых номеров цвета или None (любой цвет)}."""
    out = {}
    for part in re.split(r'\s\+\s', str(spec0 or '')):
        part = part.strip()
        if not part: continue
        w = part.split()[0]
        f = _fam(re.sub(r'\(.*', '', w))
        cols = set(re.findall(r'(?:ТК|TK)-?\s*(\d+)', part)) if f == 'tk' else set()
        if not cols:
            m = re.match(r'\S+\s+(\d+)\b', part)          # «PV 1 (черный)» — номер цвета
            if m: cols = {m.group(1)}
        out[f] = cols or None
    return out


def row_match(row, L):
    """→ (подходит, точность). Подходит, если ВСЕ заполненные поля строки прайса есть в характеристике 1С."""
    sp = row['spec'] + [''] * 7
    U = parse_uph(sp[0]); spec_cnt = 0
    if U:
        if set(U) != set(L['fam']): return False, 0
        for f, cols in U.items():
            if cols is not None:
                if L['fam'][f] not in cols: return False, 0
                spec_cnt += 1
    if sp[1]:
        alts = {x.strip().upper() for x in sp[1].split('/') if x.strip()}
        if not (alts & L['frame']): return False, 0
    if sp[2]:
        for x in re.split(r'\s\+\s', sp[2]):
            if _n(x) not in L['parts']: return False, 0
    for x in sp[3:7]:
        if x and _n(x) not in L['parts']: return False, 0
    return True, spec_cnt


def model_rows(price, model):
    k = _mkey(model); return [r for r in price if _mkey(r['model']) == k]


def specific_rows(price, model, lead):
    """Более точная модель прайса «<модель> <уточнение>» (Анри G → «Анри G пластик WH»), если уточнение стоит в характеристике 1С
    отдельной частью между запятыми (однословное — точным совпадением части: «СТ» ≠ «сталь», «WD» ≠ «AWD», «PL» ≠ «PL 600»).
    Свой разбор, без price_basis. → {имя модели прайса: [строки]}."""
    k = _mkey(model); parts = {_mkey(p) for p in str(lead or '').split(',') if _mkey(p)}; out = {}
    for r in price:
        m = _mkey(r['model'])
        if not m.startswith(k + ' '): continue
        q = m[len(k) + 1:]
        if (q in parts) if ' ' not in q else any((' %s ' % q) in (' %s ' % p) for p in parts):
            out.setdefault(r['model'], []).append(r)
    return out


def _col_price(r, w):
    if w in CRIMEA:
        b = r['pr'].get(CRIMEA[w][0]); return None if not b else -(-int(round(b)) * CRIMEA[w][1] // 1000) * 10
    return r['pr'].get(BASIS_COL[w])


def check_item(price, w, model, lead, sp, kind):
    spec = specific_rows(price, model, lead)
    base = [r for r in model_rows(price, model) if (_col_price(r, w) or 0) > 0]
    if spec:                                  # ревью 10.12 (контроль цен): белый Анри G — это модель «Анри G пластик WH», а не «Анри G»
        rows = [r for v in spec.values() for r in v if (_col_price(r, w) or 0) > 0]
        why_spec = 'в прайсе есть более точная модель «%s» — цена берётся по ней, не по общей «%s»' % (' / '.join(sorted(spec)), model)
    else: rows, why_spec = base, ''
    res = dict(level='ok', msg='', expected=None, rows=[])
    if not rows:
        if sp is None: return res
        return dict(res, level='error', msg='в прайсе нет строк модели «%s» с ценой для склада — на слайде %s ₽' % (model, sp))
    L = parse_lead(lead)
    hit = [(r, s) for r, (ok, s) in ((r, row_match(r, L)) for r in rows) if ok]
    if hit:                                   # точный цвет («PV 1», «ТК-1…4») важнее общего («PV», «TK» — прочие цвета)
        best = max(s for _, s in hit); hit = [r for r, s in hit if s == best]
    lo, hi = min(_col_price(r, w) for r in rows), max(_col_price(r, w) for r in rows)
    res['rows'] = ['%s:%s' % (r['sheet'], r['row']) for r in hit]
    if sp is None:                            # ревью 10.12: пустая цена при цене в прайсе — ОШИБКА (клиент видит «по запросу» вместо цены)
        if hit: return dict(res, level='error', expected=_col_price(hit[0], w), msg='на слайде «по запросу», а в прайсе есть цена %s ₽ (строка %s)' % (_col_price(hit[0], w), res['rows'][0]))
        return dict(res, level='error', expected=lo, msg='на слайде «по запросу», а в прайсе у модели есть цены по колонке склада — нужна хотя бы «от %s ₽»' % lo)
    errs = []
    if not (ABS_MIN <= sp <= ABS_MAX): errs.append('цена %s ₽ вне границ правдоподобия %d–%d ₽' % (sp, ABS_MIN, ABS_MAX))
    if not (lo <= sp <= hi): errs.append('цена %s ₽ вне диапазона модели по колонке склада (%s–%s ₽)' % (sp, lo, hi))
    prices = sorted({_col_price(r, w) for r in hit})
    if len(prices) == 1:
        res['expected'] = prices[0]
        if sp != prices[0]: errs.append('на слайде %s ₽, по прайсу для этого исполнения %s ₽ (строка %s)' % (sp, prices[0], ', '.join(res['rows'])))
        elif kind == 'от': res.update(level='warn', msg='исполнение в прайсе есть (строка %s), а на слайде «от»' % res['rows'][0])
    else:
        res['expected'] = lo
        why = 'исполнение «%s» в прайсе не найдено' % lead if not prices else 'исполнению подходят строки с разной ценой (%s)' % ', '.join('%s ₽' % p for p in prices)
        if kind != 'от': errs.append('%s, а на слайде цена %s ₽ подана как цена исполнения — нужна «от %s ₽»' % (why, sp, lo))
        elif sp != lo: errs.append('%s; цена «от» должна быть минимумом модели %s ₽, на слайде %s ₽' % (why, lo, sp))
        else: res.update(level='warn', msg='%s — на слайде «от %s ₽»' % (why, sp))
    for r in hit:                             # строка прайса сама по себе: цена колонки склада не может быть в разы больше/меньше соседних базисов
        oth = sorted(v for k, v in r['pr'].items() if v and k != BASIS_COL[w] and k != 'V')
        own = r['pr'].get(CRIMEA[w][0] if w in CRIMEA else BASIS_COL[w])
        if oth and own and not (RATIO[0] <= own / oth[len(oth) // 2] <= RATIO[1]):
            errs.append('в прайсе (строка %s:%s) цена колонки склада %s ₽ не вяжется с другими базисами (%s) — проверить прайс' % (r['sheet'], r['row'], own, ', '.join('%g' % v for v in oth)))
    if errs:
        if why_spec and any(sp == _col_price(r, w) for r in base) and sp not in {_col_price(r, w) for r in rows}: errs.insert(0, why_spec + ', а на слайде цена общей модели')
        res.update(level='error', msg='; '.join(errs))
    return res
