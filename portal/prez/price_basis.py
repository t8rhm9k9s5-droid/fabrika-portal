#!/usr/bin/env python3
"""Цена ходового исполнения по БАЗИСУ склада из действующего прайса (Т. В., 05.12.2026).
Единый источник для deck_ostatki.py и verify.py. Прайс — work/pricelist/price_2810.json (колонки I–V, цены с НДС)."""
import sys, json, re
sys.path.insert(0, '/home/claude/fabrika/work/pricelist')
from price_cols import nk, score          # разбор исполнения (обивка, каркас…) — как при сборке «Со склада» 26.11
PRICE_FILE = '/home/claude/fabrika/work/pricelist/price_2810.json'
PRICE_DATE = '28.10.2026'
# склад -> (город базиса для подписи, колонка прайса). Легенда прайса, стр. 3 (Т. В., 26.11): I Рязань, Москва; II Краснодар, Сотрудник8 Имя3; III Самара; IV Екатеринбург; V Крым
BASIS = {'ryazan': ('Рязань', 'I'), 'moskva': ('Москва', 'I'), 'krasnodar': ('Краснодар', 'II'), 'nn': ('Сотрудник8 Имя3', 'II'),
         'samara': ('Самара', 'III'), 'ekb': ('Екатеринбург', 'IV'), 'simf': ('Крым', 'V')}
# Т. В. 05.12.2026: Крым — НЕ колонка V прайса, а цена базиса I × 1,45, округление до 10 ₽ вверх (склад → (колонка-основа, наценка %))
MARKUP = {'simf': ('I', 145)}
def crimea(p): return -(-int(round(p)) * 145 // 1000) * 10   # ceil(p*1,45 / 10)*10 без float-ошибок
ORDER = ['I', 'II', 'III', 'IV', 'V']
def load(): return json.load(open(PRICE_FILE, encoding='utf-8'))
def _sc(r, ch):
    # в прайсе «г/п 140 + пиастра»: «+» не токен в строке 1С — убираем, иначе исполнение не опознаётся (проверено на Анри G / Феликс G)
    return score(dict(r, spec=[x.replace(' + ', ' ') for x in r['spec']]), ch)
def lookup(price, model, ch, col):
    """→ dict(price, kind, row, note). kind: 'исполнение' (точное), 'от' (исполнение не опознано — минимум модели по базису), 'нет' (цены нет → «по запросу»)."""
    k = nk(model); cand = [r for r in price if nk(r['model']) == k]
    if not cand: return dict(price=None, kind='нет', row=None, note='модель «%s» не найдена в прайсе' % model)
    withp = [r for r in cand if (r['pr'].get(col) or 0) > 0]
    if not withp: return dict(price=None, kind='нет', row=None, note='у модели «%s» нет цены в колонке %s' % (model, col))
    best = max(withp, key=lambda r: (_sc(r, ch), -r['pr'][col]))
    if _sc(best, ch) >= 4 or (len(withp) == 1 and _sc(best, ch) >= 2):
        return dict(price=best['pr'][col], kind='исполнение', row=best, note='')
    mn = min(withp, key=lambda r: r['pr'][col])
    return dict(price=mn['pr'][col], kind='от', row=mn, note='исполнение «%s» в прайсе не опознано — взят минимум модели по базису' % ch)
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
