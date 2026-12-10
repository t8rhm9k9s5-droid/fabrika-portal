"""«Фабрика» — реестр расчётов проектов и сверка с графиком объектов (08.12.2026).
Т. В. 08.12: «Где у нас расчёты проектов? Надо, чтобы все проекты, которые запланированы, были в расчётах. Сделать в продажах блок,
где калькулятор, и там же блок расчётов. И его надо сверять с тем графиком, что заявила Сотрудник11 на месяц. Если что-то отстаёт —
прям писать Сотрудник55 и Сотрудник11, где расчёт проекта, почему его не было».

Вход:  build/proj_calcs/calcs.json            — реестр расчётов (пополняет fabrika/tools/proj_add.py)
       build/proj_calcs/plan/*.xlsx           — график объектов ФТС/ВиТ от Сотрудник8 (берётся самый свежий по дате в имени)
       build/proj_calcs/plan/sources.json     — откуда пришёл каждый файл графика (письмо, дата)
       build/proj_calcs/files/                — файлы расчётов → site/proj/ (только те, на которые есть ссылка «proj/…»)
Выход: build/proj_calcs/out.json              — данные блока «Калькулятор и расчёты проектов» (sales.html, __PROJCALC__)
       build/proj_calcs/proj_list.html        — список расчётов для proj.html
       build/proj_calcs/no_calc.json          — объекты графика без расчёта + черновики писем Сотрудник8 и Сотрудник55 (НЕ отправляются)
Правило сверки (ветка vit): объект графика с датой монтажа в текущем или следующем месяце; расчёт есть, если запись реестра
связана с ним (plan_match = название в графике). Нет расчёта и до монтажа меньше LEAD дней (20 дн. производство проекта +
10 дн. на расчёт и согласование) — «нет расчёта — отстаёт»; больше — «нет расчёта, время есть».
Запуск: python3 gen_proj_calcs.py [--today ГГГГ-ММ-ДД] [--copy путь/no_calc.json]"""
import datetime as dt, glob, html, json, os, re, shutil, sys

B = '/home/claude/build'
D = B + '/proj_calcs'
SITE = '/home/claude/site'
LEAD = 30
STATUSES = ['ждёт исходники', 'считается', 'посчитано', 'ждёт «ок»', 'передано в техотдел', 'передано менеджеру', 'расчёт не найден, ждём файлы']
MON = ['январь', 'февраль', 'март', 'апрель', 'май', 'июнь', 'июль', 'август', 'сентябрь', 'октябрь', 'ноябрь', 'декабрь']
MONR = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
SIGN = '⚙️ Фабрика · сама, по графику'


def norm(s): return re.sub(r'[^0-9a-zа-яё]+', '', str(s or '').lower().replace('ё', 'е'))


def fd(iso):
    try: d = dt.date.fromisoformat(iso); return '%02d.%02d.%d' % (d.day, d.month, d.year)
    except Exception: return iso or ''


def pick_year(day, mon, ref):
    best = None
    for y in (ref.year - 1, ref.year, ref.year + 1):
        try: d = dt.date(y, mon, day)
        except ValueError: continue
        if best is None or abs((d - ref).days) < abs((best - ref).days): best = d
    return best


def parse_date(v, ref):
    """ячейка графика → (дата начала, приблизительно?) ; None — даты нет"""
    if v is None: return None
    if isinstance(v, dt.datetime): return (v.date(), False)
    if isinstance(v, dt.date): return (v, False)
    s = str(v).strip().lower()
    if not s: return None
    m = re.search(r'монтаж[^0-9]*(.*)', s, re.S)                 # «HO - 2512.26 Планируемый срок монтажа … 18.12.26-26.12.26»
    if m and re.search(r'\d', m.group(1)): s = m.group(1)
    m = re.search(r'(\d{1,2})\s*-\s*(\d{1,2})\.(\d{1,2})(?:\.(\d{2,4}))?', s)      # 10-17.12
    m2 = re.search(r'(\d{1,2})\.{1,2}(\d{1,2})(?:\.(\d{2,4}))?', s)                # 10.12.26 / 28..12
    if m and (not m2 or m.start() <= m2.start()):
        day, mon, y = int(m.group(1)), int(m.group(3)), m.group(4)
    elif m2:
        day, mon, y = int(m2.group(1)), int(m2.group(2)), m2.group(3)
    else:
        for i, w in enumerate(MON):
            if w[:4] in s:                                                         # «декабрь», «24-25-26 декабря», «Апрель 2027»
                ym = re.search(r'(20\d\d)', s); yy = int(ym.group(1)) if ym else None
                dm = re.match(r'\s*(\d{1,2})\b', s); day = int(dm.group(1)) if dm and 1 <= int(dm.group(1)) <= 31 else 1
                d = pick_year(day, i + 1, ref) if yy is None else dt.date(yy, i + 1, day)
                return (d, not dm)
        ym = re.search(r'\b(20\d\d)\b', s)
        if ym: return (dt.date(int(ym.group(1)), 1, 1), True, 'year')          # «2027», «перенос на 2027 год» — только год
        return None
    if not (1 <= mon <= 12 and 1 <= day <= 31): return None
    if y:
        y = int(y); y = y + 2000 if y < 100 else y
        try: return (dt.date(y, mon, day), False)
        except ValueError: return None
    d = pick_year(day, mon, ref)
    return (d, False) if d else None


def cell(v):
    if v is None: return ''
    if isinstance(v, (dt.datetime, dt.date)): return '%02d.%02d.%02d' % (v.day, v.month, v.year % 100)
    return re.sub(r'\s+', ' ', str(v)).strip()


def load_plan():
    files = sorted(glob.glob(D + '/plan/*.xlsx'), key=lambda p: (re.findall(r'\d{4}-\d{2}-\d{2}', os.path.basename(p)) or [''])[0])
    if not files: return None, []
    f = files[-1]
    meta = {}
    try: meta = json.load(open(D + '/plan/sources.json', encoding='utf-8')).get(os.path.basename(f), {})
    except Exception: pass
    fdate = (re.findall(r'\d{4}-\d{2}-\d{2}', os.path.basename(f)) or [meta.get('date', '')])[0]
    ref = dt.date.fromisoformat(fdate) if fdate else dt.date.today()
    import openpyxl
    ws = openpyxl.load_workbook(f, data_only=True, read_only=True).worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    hi = next((i for i, r in enumerate(rows) if r and r[0] and 'Название' in str(r[0])), None)
    if hi is None: sys.exit('gen_proj_calcs: в графике %s нет строки «Название объекта»' % f)
    H = [norm(c) for c in rows[hi]]
    def col(*keys):
        for k in keys:
            for i, h in enumerate(H):
                if k in h: return i
        return None
    c = {'addr': col('адрес'), 'decor': col('декор'), 'zh': col('продукция'), 'f': col('заказвфтс'), 'rp': col('рп'), 'rpm': col('почтарп'),
         'done': col('сдача'), 'ship': col('отгруз'), 'mont': col('монтаж'), 'no': col('ho', 'но'), 'st': col('статус')}
    if c['mont'] is None: sys.exit('gen_proj_calcs: в графике нет колонки монтажа')
    out, last = [], None
    for i, r in enumerate(rows[hi + 1:], hi + 2):
        if not r or not r[0] or not str(r[0]).strip(): continue
        g = lambda k: r[c[k]] if c[k] is not None and c[k] < len(r) else None
        # год у дат без года — по ближайшей точной дате той же строки (в графике есть строки 2025 года с «декабрь»)
        exact = [x for x in (parse_date(g(k), ref) for k in ('ship', 'no', 'done')) if x and not x[1]]
        rref = exact[0][0] if exact else (last or ref)                         # строки графика идут по времени: без точной даты — по предыдущей строке
        cands = [parse_date(g(k), rref) for k in ('mont', 'ship', 'no')]
        md = next((x for x in cands if x and len(x) == 2), None) or next((x for x in cands if x), None)
        if md and len(md) == 2 and not md[1]: last = md[0]
        frozen = 'заморож' in ' '.join(cell(g(k)).lower() for k in ('mont', 'ship', 'no', 'st'))
        out.append({'row': i, 'name': cell(r[0]), 'addr': cell(g('addr')), 'decor': cell(g('decor')), 'zh': cell(g('zh')), 'f': cell(g('f')),
                    'rp': cell(g('rp')), 'ship': cell(g('ship')), 'mont_t': short_mont(cell(g('mont'))), 'no': cell(g('no')), 'st': cell(g('st')),
                    'mont': md[0].isoformat() if md else '', 'approx': bool(md and md[1]), 'year_only': bool(md and len(md) > 2), 'frozen': frozen})
    info = {'file': os.path.basename(f), 'date': fdate, 'title': meta.get('title', os.path.basename(f)), 'who': meta.get('who', ''), 'src': meta.get('src', '')}
    return info, out


def short_mont(t):
    m = re.search(r'монтаж\w*(?:\s+мебели и декора)?\s*(.*)', t or '', re.I | re.S)
    return (m.group(1) if m and m.group(1).strip() else t or '').strip().rstrip('.')


def months_ahead(d, today): return (d.year - today.year) * 12 + d.month - today.month


def letter(o, plan, today):
    has_order = bool(re.search(r'[ЖФ]0{3,}\d+', o['zh'] + ' ' + o['f']))
    mont = o['mont_t'] or (fd(o['mont']) if o['mont'] else 'не указана')
    days = o.get('days')
    t = ('Сотрудник11 Отчество13, Имя7 Отчество15, добрый день!\n\n'
         'Сверяем расчёты проектов с графиком объектов «Вкусно — и точка» (реестр от %s). По объекту «%s»%s монтаж по графику — %s%s.\n'
         'В реестре расчётов на портале «Фабрика» (Продажи → Калькулятор и расчёты проектов) расчёта по этому объекту пока нет.\n\n'
         'Подскажите, пожалуйста:\n'
         '1. Где сейчас расчёт объёмов по объекту (раскладка техотдела в КОМПАС, спецификация, файл)? Пришлите его ответом на это письмо — внесём в реестр.\n'
         '2. Если расчёта не было — почему, и когда сможете прислать исходники (DWG/PDF, дизайн-проект), чтобы посчитать на портале?\n'
         % (fd(plan['date']), o['name'], (' (' + o['addr'] + ')') if o['addr'] else '', mont,
            (', отгрузка — ' + o['ship']) if o['ship'] else ''))
    if has_order: t += '\nВ графике по объекту уже стоят заказы %s — значит, объёмы кто-то уже считал; нам нужен этот расчёт для сверки.\n' % ', '.join(x for x in (o['zh'], o['f']) if x)
    if o['st']: t += 'Статус в графике: «%s».\n' % o['st']
    t += '\nМожно коротко, одной строкой. Спасибо!\n\n' + SIGN
    subj = 'Расчёт проекта: %s — монтаж по графику %s' % (o['name'], mont)
    return {'to': 'user17@example.org, user18@example.org', 'subject': subj, 'text': t, 'draft': True}


def main():
    a = sys.argv[1:]
    today = dt.date.fromisoformat(a[a.index('--today') + 1]) if '--today' in a else (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=3)).date()
    reg = json.load(open(D + '/calcs.json', encoding='utf-8'))
    errs, need, items = [], set(), []
    for x in reg.get('items', []):
        rid = x.get('id', '?')
        for k in ('id', 'branch', 'object', 'status', 'source', 'calc_by'):
            if not x.get(k): errs.append('%s: нет поля %s' % (rid, k))
        if x.get('branch') not in reg.get('branches', {}): errs.append('%s: ветка «%s» не из списка' % (rid, x.get('branch')))
        if x.get('status') not in STATUSES: errs.append('%s: статус «%s» не из списка' % (rid, x.get('status')))
        if not re.match(r'^\d{4}-\d{2}-\d{2}$', str((x.get('source') or {}).get('date', ''))): errs.append('%s: у источника нет даты' % rid)
        files = []
        for f in x.get('files') or []:
            p = f.get('path', '')
            if f.get('type') == 'page':
                if not os.path.exists(os.path.join(B, p.split('#')[0][:-5] + '_frag.html')) and not os.path.exists(os.path.join(SITE, p.split('#')[0])): errs.append('%s: нет страницы %s' % (rid, p))
            elif p.startswith('proj/'):
                if not os.path.isfile(os.path.join(D, 'files', p[5:])): errs.append('%s: нет файла %s' % (rid, p)); continue
                need.add(p[5:])
            elif p.startswith('library/'):
                if not os.path.isfile('/home/claude/library/raw/' + p[8:]): errs.append('%s: нет файла %s' % (rid, p)); continue
            else: errs.append('%s: файл не из proj/ или library/: %s' % (rid, p)); continue
            src = os.path.join(D, 'files', p[5:]) if p.startswith('proj/') else '/home/claude/library/raw/' + p[8:] if p.startswith('library/') else ''
            files.append({'p': p, 'n': f.get('name') or os.path.basename(p), 'kb': max(1, round(os.path.getsize(src) / 1024)) if src else 0})
        y = {k: x.get(k) for k in ('id', 'branch', 'kind', 'object', 'address', 'code', 'customer', 'manager', 'requested', 'due', 'due_text', 'mont', 'mont_date',
                                    'calc_by', 'calc_date', 'status', 'note', 'totals', 'source', 'files_note', 'learn')}
        # 10.12.2026 (волна 3, правило Т. В.): себестоимость и материалы в рублях на «Продажах» не показываем (руководителям продаж — только %)
        def _nocost(t): return re.sub(r'(себестоимост\w*|материал\w*)\s*[:—–-]?\s*\d[\d\s\u00a0,.]*\s*(?:млн|тыс\.?|млрд)?\s*₽', r'\1 — у владельца', t) if isinstance(t, str) else t
        if isinstance(y.get('learn'), dict): y['learn'] = {k: (_nocost(v) if isinstance(v, str) else v) for k, v in y['learn'].items()}
        y['note'] = _nocost(y.get('note'))
        y['files'] = files
        items.append(y)
    if errs:
        print('gen_proj_calcs: ОШИБКИ реестра', *errs, sep='\n  ', file=sys.stderr); sys.exit(1)

    plan, objs = load_plan()
    match = {}
    for x in reg['items']:
        for nm in x.get('plan_match') or []: match[norm(nm)] = x['id']
    byid = {x['id']: x for x in items}
    rows, nxt, later = [], [], []
    for o in objs:
        if not o['mont']: continue
        d = dt.date.fromisoformat(o['mont']); ma = months_ahead(d, today)
        cid = match.get(norm(o['name']))
        o['days'] = (d - today).days
        o['calc'] = cid
        o['calc_status'] = byid[cid]['status'] if cid else ''
        o['state'] = 'calc' if cid else ('late' if o['days'] < LEAD else 'nocalc')
        if o['frozen'] or o['year_only']:                                     # «заморожен», «перенос на 2027 год» — вне сверки месяца
            if cid: later.append(o)
            continue
        if ma == 0: rows.append(o)
        elif ma == 1: nxt.append(o)
        elif ma > 1 and cid: later.append(o)
    plan_ids = {o['calc'] for o in rows + nxt + later if o.get('calc')}
    for y in items:
        y['in_plan'] = y['id'] in plan_ids
    sv = {'month': '%d-%02d' % (today.year, today.month), 'month_name': MON[today.month - 1], 'next_name': MON[today.month % 12],
          'rows': rows, 'next': nxt, 'later': later,
          'n': len(rows), 'with': sum(1 for o in rows if o['calc']), 'late': sum(1 for o in rows + nxt if o['state'] == 'late'),
          'n_next': len(nxt), 'with_next': sum(1 for o in nxt if o['calc'])}
    data = {'v': 1, 't': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'today': today.isoformat(), 'lead': LEAD,
            'branches': reg.get('branches', {}), 'items': items, 'plan': plan, 'sverka': sv}
    json.dump(data, open(D + '/out.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    # «нет расчёта» + черновики писем (НЕ отправляются — отправляет начальник/Т. В.)
    nc = [o for o in rows + nxt if not o['calc']]
    drafts = [{'object': o['name'], 'mont': o['mont_t'] or fd(o['mont']), 'days': o['days'], 'state': o['state'], 'row': o['row'], 'letter': letter(o, plan, today)} for o in nc]
    comb = None
    if nc:
        lines = '\n'.join('%d. %s — монтаж %s%s%s' % (i + 1, o['name'], o['mont_t'] or fd(o['mont']),
                                                     ('; заказы ' + ', '.join(z for z in (o['zh'], o['f']) if z)) if (o['zh'] or o['f']) else '',
                                                     ('; статус: «' + o['st'] + '»') if o['st'] else '') for i, o in enumerate(nc))
        comb = {'to': 'user17@example.org, user18@example.org', 'draft': True,
                'subject': 'Расчёты проектов «Вкусно — и точка»: %d %s графика без расчёта в реестре' % (len(nc), 'объект' if len(nc) % 10 == 1 and len(nc) % 100 != 11 else 'объекта' if 2 <= len(nc) % 10 <= 4 and not 12 <= len(nc) % 100 <= 14 else 'объектов'),
                'text': ('Сотрудник11 Отчество13, Имя7 Отчество15, добрый день!\n\n'
                         'Сверили реестр расчётов проектов на портале «Фабрика» (Продажи → Калькулятор и расчёты проектов) с графиком объектов от %s. '
                         'По этим объектам с монтажом в %s–%s расчёта в реестре пока нет:\n\n%s\n\n'
                         'Подскажите, пожалуйста, по каждому: где расчёт объёмов (раскладка техотдела в КОМПАС, спецификация, файл) — пришлите, внесём в реестр; '
                         'если расчёта не было — почему и когда будут исходники (DWG/PDF, дизайн-проект). Можно коротко, по номерам.\n\nСпасибо!\n\n%s')
                % (fd(plan['date']), MONR[today.month - 1].replace('я', 'е', 0), MON[today.month % 12], lines, SIGN)}
        comb['text'] = comb['text'].replace('в %s–%s' % (MONR[today.month - 1], MON[today.month % 12]), 'в %s и %s' % (MON[today.month - 1].replace('ь', 'е'), MON[today.month % 12].replace('ь', 'е')))
    nco = {'v': 1, 'today': today.isoformat(), 'lead': LEAD, 'plan': plan, 'rule': 'объект графика с монтажом в текущем или следующем месяце, без записи в реестре расчётов (plan_match); «late» — до монтажа меньше %d дн.' % LEAD,
           'n': len(nc), 'late': sum(1 for o in nc if o['state'] == 'late'), 'send': 'НЕ отправлять: черновики; отправляет Т. В. / начальник', 'combined': comb, 'items': drafts}
    json.dump(nco, open(D + '/no_calc.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if '--copy' in a:
        dst = a[a.index('--copy') + 1]; os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy2(D + '/no_calc.json', dst)

    # список для proj.html (ветка vit, кроме Каширки — она там своей строкой выше)
    e = html.escape
    def tot(t):
        t = t or {}; s = []
        if t.get('sheets_total'): s.append('%s листов' % t['sheets_total'])
        if t.get('corners'): s.append('уголков %s' % t['corners'])
        if t.get('floor_m2'): s.append('пол %s м²' % str(t['floor_m2']).replace('.', ','))
        return ' · '.join(s)
    rows_h = ''
    for y in items:
        if y['branch'] != 'vit' or y['id'] == 'kashirka43': continue
        if any(f['p'].startswith('proj.html#') for f in y['files']): continue   # уже есть в «Других объектах» (сохранён в реестре калькулятора)
        sub = ' · '.join(z for z in (y['status'], 'расчёт ' + fd(y['calc_date']) if y.get('calc_date') else '', tot(y['totals'])) if z)
        link = next((f['p'] for f in y['files'] if f['p'].startswith('proj/')), 'sales.html#projcalc')
        rows_h += ('<a class="irow" href="%s" target="_blank" rel="noopener"><span class="ic"><span class="ibody"><span class="ititle">%s</span>'
                   '<span class="isub">%s</span></span><span class="ichev"></span></span></a>') % (e(link), e(y['object'] + (' · ' + y['code'] if y.get('code') else '')), e(sub))
    ph = ('\n    <p class="ihdr" id="projreg">Реестр расчётов проектов «Вкусно — и точка»</p>\n    <div class="igroup">' + rows_h +
          '<a class="irow" href="sales.html#projcalc"><span class="ic"><span class="ibody"><span class="ititle">Весь реестр и сверка с графиком объектов</span>'
          '<span class="isub">Продажи → Калькулятор и расчёты проектов</span></span><span class="ichev"></span></span></a></div>\n')
    open(D + '/proj_list.html', 'w', encoding='utf-8').write(ph)

    dst = os.path.join(SITE, 'proj')
    if os.path.isdir(dst): shutil.rmtree(dst)
    os.makedirs(dst)
    for n in sorted(need): shutil.copy2(os.path.join(D, 'files', n), os.path.join(dst, n))
    print('gen_proj_calcs: %d расчётов, график %s: %s — %d объектов (с расчётом %d), %s — %d; без расчёта %d (отстаёт %d); файлов %d'
          % (len(items), plan['file'] if plan else '—', MON[today.month - 1], sv['n'], sv['with'], MON[today.month % 12], sv['n_next'], len(nc), nco['late'], len(need)))


if __name__ == '__main__':
    main()
