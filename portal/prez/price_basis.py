#!/usr/bin/env python3
"""Цена ходового исполнения по БАЗИСУ склада из действующего прайса (Т. В., 05.12.2026).
Единый источник для deck_ostatki.py и verify.py. Прайс — work/pricelist/price_2810.json (колонки I–V, цены с НДС)."""
import sys, json, re
sys.path.insert(0, '/home/claude/fabrika/work/pricelist')
from price_cols import nk, nl, score          # разбор исполнения (обивка, каркас…) — как при сборке «Со склада» 26.11
PRICE_FILE = '/home/claude/fabrika/work/pricelist/price_2810.json'
PRICE_DATE = '28.10.2026'
# склад -> (город базиса для подписи, колонка прайса). Легенда прайса, стр. 3 (Т. В., 26.11): I Рязань, Москва; II Краснодар, Нижний Новгород; III Самара; IV Екатеринбург; V Крым
BASIS = {'ryazan': ('Рязань', 'I'), 'moskva': ('Москва', 'I'), 'krasnodar': ('Краснодар', 'II'), 'nn': ('Нижний Новгород', 'II'),
         'samara': ('Самара', 'III'), 'ekb': ('Екатеринбург', 'IV'), 'simf': ('Крым', 'V')}
# Т. В. 05.12.2026: Крым — НЕ колонка V прайса, а цена базиса I × 1,45, округление до 10 ₽ вверх (склад → (колонка-основа, наценка %))
MARKUP = {'simf': ('I', 145)}
def crimea(p): return -(-int(round(p)) * 145 // 1000) * 10   # ceil(p*1,45 / 10)*10 без float-ошибок
ORDER = ['I', 'II', 'III', 'IV', 'V']
def load(): return json.load(open(PRICE_FILE, encoding='utf-8'))
def _sc(r, ch):
    # в прайсе «г/п 140 + пиастра»: «+» не токен в строке 1С — убираем, иначе исполнение не опознаётся (проверено на Анри G / Феликс G)
    return score(dict(r, spec=[x.replace(' + ', ' ') for x in r['spec']]), ch)
def _nums(part):
    """Номера цвета, перечисленные в обивке строки прайса: «Мебельная ТК-1(черный)/ТК-2…» → {1, 2…}; «PV 1 (черный)» → {1}; «PV», «TK», «Velur» → пусто (любой цвет)."""
    s = nl(part); n = re.findall(r'\btk (\d+)', s)
    if not n: n = re.findall(r'^\S+ (\d+)\b', s)
    return set(n)
def _exact(r, ch):
    """Строка прайса подходит исполнению 1С, только если совпали ВСЕ её заполненные поля (ревью 10.12, P4-58).
    → None (не подходит) или число «точных» признаков цвета (строка с перечнем цветов точнее общей «прочие цвета»)."""
    s = nl(ch); t = set(s.split()); sp = r['spec'] + [''] * 7; exact = 0
    for part in [x for x in re.split(r'\s\+\s', sp[0]) if x.strip()]:
        w = nl(part).split()
        if not w or w[0] not in t: return None                                   # обивка (TK, PV, DO, Velur, TW + S…)
        nums = _nums(part)
        if nums:
            m = re.search(r'\btk (\d+)', s) if w[0] in ('tk', nl('мебельная')) else re.search(r'\b%s (\d+)' % re.escape(w[0]), s)
            if not m or m.group(1) not in nums: return None                        # цвет не из перечня строки
            exact += 1
    if sp[1] and not any(set(nl(a).split()) <= t for a in sp[1].split('/') if nl(a)): return None   # цвет каркаса
    for x in sp[2:7]:
        for part in [y for y in re.split(r'\s\+\s', x) if y.strip()]:
            if not set(nl(part).split()) <= t: return None                       # механизм, подлокотники, опора, ролики, доп.
    return exact
def _has_q(q, ch):
    """Уточнение из названия модели прайса («пластик WH», «(металлокаркас с покрытием)», «WD»…) есть в характеристике 1С отдельной частью
    (между запятыми). Однословное — только точным совпадением части: иначе «СТ» нашлось бы в «сталь», «WD» в «AWD», «PL» в «PL 600»."""
    qn = nl(q); parts = [nl(x) for x in str(ch or '').split(',')]
    if ' ' in qn: return any((' %s ' % qn) in (' %s ' % p) for p in parts)
    return bool(qn) and qn in parts
def model_rows(price, model, ch):
    """Строки прайса для модели 1С с учётом более точной модели прайса (ревью 10.12, контроль цен):
    у «Анри G» с исполнением «пластик WH, …» своя модель «Анри G пластик WH» (4 080 ₽ против 3 300 ₽) — берём ТОЛЬКО её строки.
    Общее правило для всех пар «модель / модель + уточнение»: уточнение есть в характеристике → строки уточнённой модели, иначе — общей.
    → (строки, имя модели прайса)."""
    k = nk(model); spec = {}
    for r in price:
        m = nk(r['model'])
        if m.startswith(k + ' ') and _has_q(m[len(k) + 1:], ch): spec.setdefault(r['model'], []).append(r)
    if spec: return [r for v in spec.values() for r in v], ' / '.join(sorted(spec))
    return [r for r in price if nk(r['model']) == k], model
def lookup(price, model, ch, col):
    """→ dict(price, kind, row, note). kind: 'исполнение' (все признаки строки прайса совпали, цена однозначна),
    'от' (исполнение не найдено или подходят строки с разной ценой — минимум модели по базису, с пометкой), 'нет' (цены нет → «по запросу»).
    Ревью 10.12 (P4-58): раньше хватало 4 баллов (слово «ткань» + цвет каркаса) и из подходящих бралась самая дешёвая строка."""
    cand, model = model_rows(price, model, ch)
    if not cand: return dict(price=None, kind='нет', row=None, pmodel=model, note='модель «%s» не найдена в прайсе' % model)
    withp = [r for r in cand if (r['pr'].get(col) or 0) > 0]
    if not withp: return dict(price=None, kind='нет', row=None, pmodel=model, note='у модели «%s» нет цены в колонке %s' % (model, col))
    hit = [(r, e) for r, e in ((r, _exact(r, ch)) for r in withp) if e is not None]
    if hit:
        top = max(e for _, e in hit); hit = [r for r, e in hit if e == top]   # «ТК-1…4» точнее общего «TK» (прочие цвета)
        if len({r['pr'][col] for r in hit}) == 1:
            return dict(price=hit[0]['pr'][col], kind='исполнение', row=hit[0], pmodel=model, note='')
    mn = min(withp, key=lambda r: r['pr'][col])
    why = 'подходят строки с разной ценой' if hit else 'в прайсе не найдено'
    return dict(price=mn['pr'][col], kind='от', row=mn, pmodel=model, note='исполнение «%s» %s — взят минимум модели по базису' % (ch, why))
def neighbours(row, col):
    """Совпадения цены с соседними базисами (I–II, II–III…) в строке прайса → список (колонка, цена)."""
    i = ORDER.index(col); out = []
    for j in (i - 1, i + 1):
        if 0 <= j < 5 and row['pr'].get(ORDER[j]) and row['pr'][ORDER[j]] == row['pr'][col]: out.append(ORDER[j])
    return out
def label(w):
    c, _ = BASIS[w]; return 'цена с НДС, базис %s, прайс от %s' % (c, PRICE_DATE)

def price_for(price, w, model, ch):
    """Цена для склада w: колонка его базиса; для Крыма (MARKUP) — колонка I × 1,45 с округлением вверх до 10 ₽."""
    if w not in MARKUP: return lookup(price, model, ch, BASIS[w][1])
    base, _ = MARKUP[w]; r = lookup(price, model, ch, base)
    if r['price'] is not None: r['base'] = r['price']; r['price'] = crimea(r['price']); r['markup'] = True
    return r
