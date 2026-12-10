# «Фабрика» — наборы из сборки для конструктора отчётов (07.12.2026, Т. В.). Пишет build/rb/rb_tables.json; живые наборы страница берёт из st/*.bin.
# Конструктор отчётов: единые таблицы из данных портала (образец 07.12.2026). Формат: {id, name, src, asof, cols:[{k,t:'s'|'n'|'d',name}], rows:[[...]]}
# 10.12.2026 (ревью P4-10, P4-11, P4-27): месяц плана — последний файл по маске (нет файлов — таблицы нет); «должно быть на дату» — тот же
#   расчёт, что тревога и «Пульс» (plan_need.py; декабрь 2026 — согласованный план); каждая таблица собирается отдельно: неполная строка
#   пропускается с записью в журнал сборки, сломанный источник — таблица пропущена с понятной причиной, сборка портала не останавливается.
import os, sys, json, glob
B = '/home/claude/build/'
sys.path.insert(0, B)
import plan_need as PN
T, SKIP = [], []


def J(p):
    with open(p, encoding='utf-8') as f: return json.load(f)


def table(fn):
    try: fn()
    except Exception as e: print('конструктор отчётов: таблица пропущена — %s: %s: %s' % (fn.__name__, type(e).__name__, e), file=sys.stderr)


def sales_mgr():
    pm = sorted(glob.glob(B + 'sales_plan_mgr/2*.json'))
    if not pm: raise FileNotFoundError('нет файлов sales_plan_mgr/2*.json')
    s = J(pm[-1]); x, _T, AG = PN.view(s); rows = []
    for r in (AG['rows'] if AG else s.get('rows') or []):
        try:
            plan, fact = r.get('plan'), r.get('fact') or 0
            if not isinstance(plan, (int, float)): raise ValueError('нет плана')
            need = PN.need(plan, x); need = r.get('need') if need is None else need
            rows.append([r['g'].replace('Офис продаж в г. ', '').replace('Офис продаж ', ''), PN._fs_row(r['n']), round(fact), plan, round(need) if need is not None else None,
                         round(fact - need) if need is not None else None, round(100.0 * fact / plan, 1) if plan else None])
        except Exception as e: SKIP.append('продажи: %s — %s' % (r.get('n') or '?', e))
    T.append({'id': 'sales_mgr', 'name': 'Продажи: план и факт менеджеров', 'src': s['src'] + (' · план декабря — согласованный с менеджерами' if AG else ''), 'asof': s['asof'],
              'cols': [{'k': 'office', 't': 's', 'name': 'Офис'}, {'k': 'mgr', 't': 's', 'name': 'Менеджер'}, {'k': 'fact', 't': 'n', 'name': 'Отгружено, ₽'}, {'k': 'plan', 't': 'n', 'name': 'План месяца, ₽'},
                       {'k': 'need', 't': 'n', 'name': 'Должно быть на дату, ₽'}, {'k': 'diff', 't': 'n', 'name': 'Отставание, ₽'}, {'k': 'pct', 't': 'n', 'name': '% плана'}],
              'rows': rows})


def brak():
    b = J(B + 'brak/brak.json'); rows, rows2 = [], []
    for m in b['months']:
        for g in m.get('groups') or []:
            for e in g.get('by') or []:
                if isinstance(e, (list, tuple)) and len(e) >= 2: rows.append([m['month'], g.get('model'), e[0], e[1]])
                else: SKIP.append('брак: %s %s — строка «виновный» не из двух полей' % (m.get('month'), g.get('model')))
            rows2.append([m['month'], g.get('model'), g.get('out'), g.get('bad'), g.get('pct')])
    T.append({'id': 'brak', 'name': 'Брак: модели и виновные', 'src': b['src'], 'asof': b['asof'],
              'cols': [{'k': 'month', 't': 's', 'name': 'Месяц'}, {'k': 'model', 't': 's', 'name': 'Модель / группа'}, {'k': 'who', 't': 's', 'name': 'Виновный'}, {'k': 'bad', 't': 'n', 'name': 'Брак, шт'}], 'rows': rows})
    T.append({'id': 'brak_out', 'name': 'Выпуск и брак по моделям', 'src': b['src'], 'asof': b['asof'],
              'cols': [{'k': 'month', 't': 's', 'name': 'Месяц'}, {'k': 'model', 't': 's', 'name': 'Модель / группа'}, {'k': 'out', 't': 'n', 'name': 'Выпуск, шт'}, {'k': 'bad', 't': 'n', 'name': 'Брак, шт'}, {'k': 'pct', 't': 'n', 'name': '% брака'}],
              'rows': rows2})


def vi_rev():
    v = J(B + 'vi_report/vi_reviews.json')
    T.append({'id': 'vi_rev', 'name': 'Отзывы ВсеИнструменты по месяцам', 'src': v['src'], 'asof': v['asof'],
              'cols': [{'k': 'm', 't': 's', 'name': 'Месяц'}, {'k': 'n', 't': 'n', 'name': 'Отзывов'}, {'k': 'avg', 't': 'n', 'name': 'Средняя оценка'}, {'k': 'neg', 't': 'n', 'name': 'Плохих (≤3★)'}],
              'rows': [[x.get('m'), x.get('n'), x.get('avg'), x.get('neg')] for x in v['months']]})


def rez_old30():
    z = J(B + 'rezervy/repeats.json'); h = z['old30']['head']; R = [r for r in z['old30']['rows'] if isinstance(r, list) and len(r) == len(h)]
    if len(R) != len(z['old30']['rows']): SKIP.append('резервы: %d строк не той длины' % (len(z['old30']['rows']) - len(R)))
    T.append({'id': 'rez_old30', 'name': 'Резервы старше 30 дней', 'src': z['src'], 'asof': z['asof'],
              'cols': [{'k': 'c%d' % i, 't': ('n' if any(isinstance(r[i], (int, float)) for r in R) else 's'), 'name': x} for i, x in enumerate(h)], 'rows': R})


for fn in (sales_mgr, brak, vi_rev, rez_old30): table(fn)
for t in T: t['src'] = t['src'].replace('ЖПС', 'Жилпромсервис')
for m in SKIP: print('конструктор отчётов: пропущено —', m, file=sys.stderr)
os.makedirs(B + 'rb', exist_ok=True)
with open(B + 'rb/rb_tables.json', 'w', encoding='utf-8') as f: json.dump({'v': 1, 'tables': T}, f, ensure_ascii=False, separators=(',', ':'))
print([(t['id'], len(t['rows'])) for t in T])
