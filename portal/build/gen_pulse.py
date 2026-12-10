# «Фабрика» — данные «Пульса раздела» на момент сборки (13.11.2026, Т. В.: «в каждом разделе свой пульс: 6 одинаковых карточек, потом две
# большие с диаграммами — как на главной; структура везде одна»). Живые цифры (продажи, выпуск, склад, рекламации, отзывы, лиды, машины)
# страница берёт у робота (assets/metrics.js, assets/live.js); здесь — то, что живёт в сборке: план менеджеров, график отгрузки, счётчики,
# документы, каталог, люди, новые клиенты. → site/assets/pulse_data.js (window.T14_PULSE_STATIC). Запуск — из build_site.py.
import json, re, glob, datetime, os
B = '/home/claude/build'; OUT = '/home/claude/site/assets/pulse_data.js'
import sys as _sys; _sys.path.insert(0, B)
from former_staff import row as _fs_row   # 10.12.2026: уволившийся менеджер — строка без фамилии, цифры остаются
D = {'built': datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M')}
def J(p, d=None):
    try:
        with open(p, encoding='utf-8') as f: return json.load(f)
    except Exception: return d

# 10.12.2026, решения Т. В. (опросы): план декабря 2026 — согласованный с менеджерами (fabrika/work/plan_dec/indiv_ok.json, 175,19 млн), факт — тем же
#   правилом, что сообщения MAX (fabrika/tools/ko_daily.py: маркетплейсы Сотрудник9 не входят — продажи через группу, в план внешних клиентов
#   Жилпромсервиса не идут; клиенты уволившегося менеджера — в плане); «на дату» — предновогодние веса дней (21–25.12 ×1,4, 28–30.12 ×⅓, сумма 22).
#   Та же таблица весов — build/app/metrics_core.js (dayW) и ko_daily.py / kpi_friday.py.
def _dayW(d):
    if (d.year, d.month) != (2026, 12): return 1
    return 1.4 if 21 <= d.day <= 25 else (1 / 3 if d.day >= 28 else 1)
def _wdW(mon, to=None):
    import datetime as _d2
    HOLX = {'2026-11-04', '2026-12-31', '2027-01-01', '2027-01-04', '2027-01-05', '2027-01-06', '2027-01-07', '2027-01-08', '2027-02-22', '2027-02-23', '2027-03-08', '2027-05-03', '2027-05-10', '2027-06-14', '2027-11-04', '2027-11-05', '2027-12-31'}
    d = _d2.date(int(mon[:4]), int(mon[5:7]), 1); n = 0
    while d.month == int(mon[5:7]) and (not to or d.isoformat() <= to):
        if (d.weekday() < 5 or d.isoformat() == '2027-02-20') and d.isoformat() not in HOLX: n += _dayW(d)
        d += _d2.timedelta(days=1)
    return round(n, 6)
def _agreed(x):
    """{plan, fact, plan1c, rows} по согласованному плану или None (не декабрь 2026 / нет файла)."""
    if str(x.get('month') or x.get('asof') or '')[:7] != '2026-12': return None
    try:
        with open('/home/claude/fabrika/work/plan_dec/indiv_ok.json', encoding='utf-8') as f: ok = json.load(f)
    except Exception: return None
    OUTM = {'Сотрудник9 Е. Е.'}
    rows = []
    for r in x.get('rows') or []:
        if r.get('n') in OUTM: continue
        p = ok.get(r.get('n'), r.get('plan') or 0) or 0
        if not p and not r.get('fact'): continue
        rows.append(dict(r, plan=p, n=_fs_row(r.get('n'))))
    return {'plan': sum(r['plan'] for r in rows), 'fact': round(sum(r.get('fact') or 0 for r in rows), 2), 'plan1c': (x.get('total') or {}).get('plan'), 'rows': rows}
pm = sorted(glob.glob(B + '/sales_plan_mgr/2*.json'))
if pm:
    x = J(pm[-1]) or {}
    D['planm'] = {'asof': x.get('asof'), 'wd': x.get('wd_month'), 'wp': x.get('wd_passed'), 'tot': x.get('total'),
                  'rows': [[_fs_row(r['n']), r['fact'], r['plan'], r.get('pct')] for r in x.get('rows', []) if r.get('plan')]}
    # 10.12.2026 (аудит связок): «нужно на дату» в файле 1С — на день отчёта (7 из 22 = 49,7 млн), а портал везде считает на дату данных (6 из 22 = 42,6 млн, 66 %) —
    #   в снимке «Пульса» кладём тот же расчёт, что в gen_alerts.py и metrics.js, чтобы одна цифра не жила в двух значениях
    AG = _agreed(x)
    if AG and x.get('asof'):
        D['planm'].update(wd=_wdW(x['asof'][:7]), wp=_wdW(x['asof'][:7], x['asof'][:10]), agreed=1, plan1c=AG['plan1c'],
                          tot={'plan': AG['plan'], 'fact': AG['fact'], 'pct': round(100.0 * AG['fact'] / AG['plan'], 1)},
                          rows=[[r['n'], r.get('fact'), r['plan'], round(100.0 * (r.get('fact') or 0) / r['plan'], 1) if r['plan'] else None] for r in AG['rows'] if r['plan']])
    _T = D['planm'].get('tot') or {}
    if _T.get('plan') and D['planm'].get('wp') and D['planm'].get('wd'):
        _T = dict(_T); _T['need'] = round(_T['plan'] * D['planm']['wp'] / D['planm']['wd'], 2); _T['diff'] = round((_T.get('fact') or 0) - _T['need'], 2)
        D['planm']['tot'] = _T
nc = J('/home/claude/fabrika/work/new_clients/table_rows.json') or {}
D['newcl'] = {'n': sum(len(v) for v in nc.values()), 'of': len([k for k, v in nc.items() if v]), 'due': '20.11'}
# 10.12.2026 (аудит связок): у карточки «Сотрудник2 клиенты» не было даты данных (файл от 13.11) — кладём дату файла; показать её в карточке — pulse.js (строка 111)
try: D['newcl']['t'] = datetime.datetime.fromtimestamp(os.path.getmtime('/home/claude/fabrika/work/new_clients/table_rows.json'), datetime.timezone(datetime.timedelta(hours=3))).strftime('%Y-%m-%d')
except Exception: pass
sp = sorted(glob.glob(B + '/ship_plan/2*.json'))
if sp:
    x = J(sp[-1]) or {}
    D['ship'] = {'from': x.get('from'), 'to': x.get('to'), 'days': [[d['d'], d.get('q'), d.get('s'), len(d.get('clients') or [])] for d in x.get('days', [])], 'tot': x.get('total')}
u = J(B + '/utils/utils.json') or {}
r = u.get('res') or {}
if r:
    D['utils'] = {'m': r.get('months'), 'elec': [sum(v or 0 for v in t) for t in zip(r['elec']['own'], r['elec']['sub'])], 'own': r['elec']['own'],
                  'gas': r.get('gas'), 'water': r.get('water'), 'meters': len(r.get('last') or []), 'nodata': len([m for m in (r.get('last') or []) if m.get('v') is None]),
                  'septics': len(u.get('septics') or [])}
L = J('/home/claude/library/library.json') or {}
items = L.get('items') or []
# 10.12.2026 (аудит связок): «Документов» на пульсе = число в списке страницы «Документы». Реестр library.json — 155 записей, а страница показывает 100
#   (скрытые hidden и копии одного документа в Excel/Word с тем же номером ФАБ в списке не считаются, gen_library.py) — берём список из самой страницы
_ld = {}
try:
    _lt = open(B + '/library_frag.html', encoding='utf-8').read()
    _m = re.search(r'<script id="lib-data" type="application/json">(.*?)</script>', _lt, re.S)
    _ld = json.loads(_m.group(1)) if _m else {}
    if _ld.get('items'): items = _ld['items']
except Exception as _e: print('пульс, документы: список страницы не прочитан, берём реестр —', _e)
cats = {}
for i in items: cats[i.get('cat')] = cats.get(i.get('cat'), 0) + 1
today = (datetime.datetime.utcnow() + datetime.timedelta(hours=3)).strftime('%Y-%m-%d')
dog = J('/home/claude/library/dogovory.json') or {}
regs = J('/home/claude/library/regs.json') or {}
def cnt(x): return len(x.get('items') or x.get('docs') or []) if isinstance(x, dict) else len(x or [])
# 10.12.2026 (приёмка 2.41.14, п. 2): «Договоров 26 / Регламентов 37» на пульсе против «28 / 27» на странице «Документы». Правило одно — как у страницы
#   (library_frag.html: typeN('dog') и intCount('regs')): договоры = типовые формы + соглашения и ЭДО с сайта (без заменённых и копий);
#   регламенты = действующие (не old/dup) и не бланки (бланки — в «Бланках, формах и шаблонах»). Раньше пульс брал сырой счёт файлов реестра.
dog_n, regs_n = cnt(dog), cnt(regs)
try:
    if _ld.get('dog') is not None and _ld.get('regs'):
        dog_n = len((_ld.get('dog') or {}).get('items') or []) + sum(1 for x in ((_ld.get('pub') or {}).get('docs') or []) if x.get('cat') in ('agreements', 'edo') and not x.get('replaced') and not x.get('same'))
        regs_n = sum(1 for r in (_ld['regs'].get('docs') or []) if r.get('status') not in ('old', 'dup') and not (r.get('g') == 'forms' or r.get('kind') in ('Форма', 'Бланк')))
except Exception as _e: print('пульс, договоры/регламенты: правило страницы не применилось, сырой счёт —', _e)
D['docs'] = {'n': len(items), 'today': sum(1 for i in items if i.get('received') == today), 'cats': sorted(cats.items(), key=lambda kv: -kv[1]),
             'dog': dog_n, 'regs': regs_n, 'arch': len(glob.glob('/home/claude/library/raw/archive/**/*', recursive=True))}
days = {}
for i in items:
    d = i.get('received') or i.get('date')
    if d and d >= (datetime.datetime.utcnow() - datetime.timedelta(days=14)).strftime('%Y-%m-%d'): days[d] = days.get(d, 0) + 1
D['docs']['days'] = sorted(days.items())
c = J(B + '/catalog/summary.json') or {}
D['items'] = {'types': c.get('types'), 'models': c.get('models'), 'isp': c.get('isp'), 'prices': cats.get('prices', 0), 'catalogs': cats.get('catalogs', 0)}
try:
    with open('/home/claude/fabrika/struktura/структура/src/data_fabrikant.py', encoding='utf-8') as f: t = f.read()
    # 10.12.2026 (аудит связок): раньше считались и закомментированные строки (уволенный Сотрудник39 А. Д.) и описанный, но нигде не использованный Сотрудник36 — 92 вместо 89
    t = '\n'.join(l for l in t.split('\n') if not l.lstrip().startswith('#'))
    _names = set()
    for _m in re.finditer(r'(?:^|\n)\s*(\w+)\s*=\s*P\(\s*"([^"]+)"', t):
        if len(re.findall(r'\b%s\b' % _m.group(1), t)) > 1: _names.add(_m.group(2))
    _names |= set(re.findall(r'(?<![\w=])P\(\s*"([^"]+)"', re.sub(r'(?:^|\n)\s*\w+\s*=\s*P\(', '\n', t)))
    D['people'] = {'n': len(_names)}
except Exception: D['people'] = {}
ko = J('/home/claude/app_build/host/live/ko_staff.json') or {}
D['people']['ko'] = len(ko.get('staff') or ko.get('people') or []) if isinstance(ko, dict) else 0
# 10.12.2026 (приёмка, п. 2): было «Людей в структуре 89» (имена из data_fabrikant.py) / «Контактов 156» (строки поиска «Кому звонить»: люди + вопросы + оргструктура) /
#   «Людей в справочнике 92» (карточки calls, из них 7 — должности и посты охраны). Правило одно: человек = карточка справочника «Кому звонить» без флага po
#   (build/gen_calls.py); и «в структуре», и «в справочнике» берут это число, строки поиска людьми не называются.
try:
    _cm = re.search(r'<script id="calls-data" type="application/json">(.*?)</script>', open(B + '/calls_frag.html', encoding='utf-8').read(), re.S)
    _cd = json.loads(_cm.group(1)) if _cm else {}
    _cp = _cd.get('people') or {}
    if _cp:
        D['people']['n'] = sum(1 for v in _cp.values() if not v.get('po'))
        D['people']['contacts'] = D['people']['n']
        D['people']['deps'] = len(_cd.get('org') or [])
except Exception as _e:
    print('пульс, люди: справочник «Кому звонить» не прочитан, остаётся счёт структуры —', _e)
ON = J(B + '/online/online.json') or {}                     # 13.11.2026: «Онлайн-продажи» — отдельный раздел: сводка мониторинга сайтов (build/online)
W = ON.get('web') or {}
if W:
    thr = ON.get('thr') or 0
    D['online'] = {'t': (W.get('t') or '')[:10], 'total': W.get('total'), 'sites': W.get('sites'), 'checked': W.get('checked'),
                   'low': sum(1 for q in ON.get('prices') or [] if q.get('p') and q.get('r') and q['p'] < q['r'] * (1 - thr)),
                   'below': len(W.get('below') or []), 'noship': len(W.get('no_ship') or []),
                   'by_site': (W.get('by_site') or [])[:8], 'by_model': [[m[0], m[1]] for m in (W.get('by_model') or [])[:8]]}
# 14.11.2026: весь Рунет по номенклатуре 1С (build/online/runet.json) — итог пульса берётся из него, ежедневный мониторинг остаётся в «В интернете»
RN = J(B + '/online/runet.json') or {}
if RN.get('offers'):
    D.setdefault('online', {})
    D['online'].update({'t': RN.get('t'), 'total': RN['offers'], 'sites': RN.get('sites_n'), 'checked': RN.get('models_found'), 'checked_of': RN.get('models_n'),
                        'noship': (J(B + '/online/client_check.json') or {}).get('shops') or sum(1 for x in RN.get('sites') or [] if x[1] == 'магазин'),   # 14.11: без соцсетей, площадок и поддоменов клиентов
                        'by_site': [[x[0], x[3]] for x in (RN.get('sites') or [])[:8]],
                        'by_model': [[m[0], m[1]] for m in sorted(RN.get('models') or [], key=lambda m: -m[1])[:8]]})
GS = J(B + '/gsm/gsm.json') or {}                     # 14.11.2026, Т. В.: «почему карточка ГСМ пустая?» — месяцы от логиста (build/gsm/make_gsm.py)
if GS.get('months'):
    m = GS['months'][-1]
    D['gsm'] = {'m': m['m'], 'name': m['name'], 'out': m['out'], 'n': len(m['rows']), 'above': len(GS.get('above') or []), 'next': GS.get('next'),
                'top': [[r['ts'].title()[:22] + (' ' + ' '.join(r['num'].split()[:2]) if r['num'] else ''), round(r['out'])] for r in sorted(m['rows'], key=lambda r: -r['out'])[:8]]}
# 08.12.2026, Т. В.: «написано одно — внутри другое». Карточка «Расход ГСМ» вела на «ГСМ за октябрь» (9 грузовых, 13 236 л), а показывала
#   сентябрь по всему парку (26 449 л) — два разных отчёта. Есть сверка путевых новее — карточка берёт её: та же цифра, что в отчёте.
import glob as _g
_TG = sorted(_g.glob(B + '/transport/gsm_2*.json'))
if _TG:
    _t = J(_TG[-1]) or {}
    _MN = ['январь','февраль','март','апрель','май','июнь','июль','август','сентябрь','октябрь','ноябрь','декабрь']
    if _t.get('month') and _t.get('tot') and (not D.get('gsm') or _t['month'] >= D['gsm']['m']):
        _T = _t['tot']; _cars = _t.get('cars') or []
        D['gsm'] = {'m': _t['month'], 'name': _MN[int(_t['month'][5:7]) - 1], 'out': _T.get('out_l'), 'n': len(_cars),
                    'above': sum(1 for c in _cars if (c.get('over_l') or 0) > 0), 'next': None, 'src': 'putevye',
                    'top': [[(c.get('car') or '')[:22] + (' ' + ' '.join((c.get('plate') or '').split()[:2]) if c.get('plate') else ''), round(c.get('out_l') or 0)] for c in sorted(_cars, key=lambda c: -(c.get('out_l') or 0))[:8]]}
# 10.12.2026, решение Т. В.: помесячные данные (ГСМ, счётчики) — если за прошлый месяц их нет, карточка пишет об этом (pulse.js, пометка «устарели»)
_pm = (datetime.datetime.utcnow() + datetime.timedelta(hours=3)).date().replace(day=1) - datetime.timedelta(days=1); _pmk = _pm.strftime('%Y-%m')
_MNP = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь'][_pm.month - 1]
if D.get('gsm') and str(D['gsm'].get('m') or '') < _pmk: D['gsm']['stale'] = 'данных за %s нет' % _MNP
if D.get('utils') and str((D['utils'].get('m') or [''])[-1]) < _pmk: D['utils']['stale'] = 'за %s показаний нет' % _MNP
s = 'window.T14_PULSE_STATIC = ' + json.dumps(D, ensure_ascii=False, separators=(',', ':')) + ';\n'
with open(OUT, 'w', encoding='utf-8') as f: f.write(s)
print('pulse data', len(s), 'bytes:', ', '.join(k for k in D if k != 'built'))
