# «Фабрика» — один расчёт «план продаж на дату» для всех разделов (10.12.2026, ревью P4-11: «одна цифра — одно значение»).
#   Тревога и «Пульс» (gen_alerts.py) и конструктор отчётов (gen_rb.py) берут «должно быть на дату» отсюда: план × прошедшие раб. дни /
#   раб. дни месяца на дату отчёта (asof). Значение «нужно на дату» из файла 1С не используется: 1С считает на день отчёта — на 1 раб. день больше.
#   Декабрь 2026 — согласованный план и предновогодние веса дней (решения Т. В. 10.12; та же таблица — build/app/metrics_core.js dayW, ko_daily.py).
import json, datetime as _d2
from former_staff import row as _fs_row   # 10.12.2026: уволившийся менеджер — строка без фамилии (former_staff.py)

AGREED = '/home/claude/fabrika/work/plan_dec/indiv_ok.json'
OUTM = {'Сотрудник9 Е. Е.'}   # маркетплейсы — продажи через группу, в план внешних клиентов Жилпромсервиса не идут
HOLX = {'2026-11-04', '2026-12-31', '2027-01-01', '2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-02-22', '2027-02-23', '2027-03-08', '2027-05-03', '2027-05-10', '2027-06-14', '2027-11-04', '2027-11-05', '2027-12-31'}


def day_w(d):
    if (d.year, d.month) != (2026, 12): return 1
    return 1.4 if 21 <= d.day <= 25 else (1 / 3 if d.day >= 28 else 1)


def wd_w(mon, to=None):
    d = _d2.date(int(mon[:4]), int(mon[5:7]), 1); n = 0
    while d.month == int(mon[5:7]) and (not to or d.isoformat() <= to):
        if (d.weekday() < 5 or d.isoformat() == '2027-02-20') and d.isoformat() not in HOLX: n += day_w(d)
        d += _d2.timedelta(days=1)
    return round(n, 6)


def agreed(x):
    """{plan, fact, plan1c, rows} по согласованному плану или None (не декабрь 2026 / нет файла)."""
    if str(x.get('month') or x.get('asof') or '')[:7] != '2026-12': return None
    try:
        with open(AGREED, encoding='utf-8') as f: ok = json.load(f)
    except Exception: return None
    rows = []
    for r in x.get('rows') or []:
        if r.get('n') in OUTM: continue
        p = ok.get(r.get('n'), r.get('plan') or 0) or 0
        if not p and not r.get('fact'): continue
        rows.append(dict(r, plan=p, n=_fs_row(r.get('n'))))
    return {'plan': sum(r['plan'] for r in rows), 'fact': round(sum(r.get('fact') or 0 for r in rows), 2), 'plan1c': (x.get('total') or {}).get('plan'), 'rows': rows}


def view(x):
    """файл sales_plan_mgr/<месяц>.json → (x с wd_month/wd_passed, итог T {plan, fact, pct, need, diff}, AG | None)"""
    T = dict(x.get('total') or {}); AG = agreed(x)
    if AG and x.get('asof'):
        x = dict(x, wd_month=wd_w(x['asof'][:7]), wd_passed=wd_w(x['asof'][:7], x['asof'][:10]))
        T = {'plan': AG['plan'], 'fact': AG['fact'], 'pct': round(100.0 * AG['fact'] / AG['plan'], 1) if AG['plan'] else None}
    if T.get('plan') and x.get('wd_passed') and x.get('wd_month'):
        T['need'] = round(T['plan'] * x['wd_passed'] / x['wd_month'], 2); T['diff'] = round((T.get('fact') or 0) - T['need'], 2)
    return x, T, AG


def need(plan, x):
    """«должно быть на дату» для одного плана (менеджера) — тем же правилом; нет раб. дней в файле — None"""
    if not (plan and x.get('wd_passed') and x.get('wd_month')): return None
    return round(plan * x['wd_passed'] / x['wd_month'], 2)
