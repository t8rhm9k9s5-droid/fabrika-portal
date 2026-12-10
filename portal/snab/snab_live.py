# «Снабжение _Производство» — каждую накладную сразу (Т. В. 10.11.2026: «если есть накладная — сразу, никаких данных не хватает — тоже вопрос.
# И выкладывай снизу, а потом в конце дня просто собирай их вместе»). Состояние дня — work/snab/live/ГГГГ-ММ-ДД.json.
#   python3 snab_live.py new                 — новые фото/файлы группы за сегодня (не разобранные): качает, поворачивает → печатает mid, время, автор, путь
#   python3 snab_live.py add '<json doc>'    — документ (s, doc, t, L=[[товар,кол,ед,цена,сумма]...], need, mids=[...]) → проверка сумм, пост в группу, запись
#   python3 snab_live.py skip mid1 mid2 ...  — фото без документа (или страница уже учтённого) — отметить разобранным
#   python3 snab_live.py ask '<текст>' mid…  — вопрос в группу (не хватает листа / не читается / нет суммы); mids — к каким фото
#   python3 snab_live.py docs                — список документов дня (для реестра 17:20: D в формате data_ДДММ.py)
#   python3 snab_live.py sg <snab_gpt_день.json> — перенести выложенные ботом SnabGpt документы в live/<день>.json (10.12.2026)
import sys, os, json, ssl, urllib.request, time
from datetime import datetime, timezone, timedelta
sys.path.insert(0, '/home/claude/fabrika/tools')   # 30.11.2026: mxcall и др. — из tools (scratchpad очищается)
import mxcall
TZ = timezone(timedelta(hours=3)); CID = '-900000081'; G = 'Снабжение _Производство'
CA = ssl.create_default_context(cafile='/root/.ccr/ca-bundle.crt')
TODAY = datetime.now(TZ).strftime('%Y-%m-%d')
# 30.11.2026, Т. В.: «исправляй скрипты» — добор прошлого дня: --day ГГГГ-ММ-ДД (new/add/skip/ask/docs работают с этим днём; пост в группу — снизу, с датой дня)
if '--day' in sys.argv:
    _i = sys.argv.index('--day'); TODAY = sys.argv[_i + 1]; del sys.argv[_i:_i + 2]
D0 = '/home/claude/fabrika/work/snab/live'; os.makedirs(D0, exist_ok=True)
SP = f'{D0}/{TODAY}.json'
PH = f'/home/claude/fabrika/work/_sp/snab/live/{TODAY}'; os.makedirs(PH, exist_ok=True)
TW = 31
def load():
    try: return json.load(open(SP))
    except Exception: return {'done': [], 'docs': [], 'asks': []}
def save(st): json.dump(st, open(SP, 'w'), ensure_ascii=False, indent=1)
m2 = lambda x: f"{x:,.2f}".replace(',', ' ').replace('.', ',')
r0 = lambda x: f"{x:,.0f}".replace(',', ' ')
qf = lambda x: (f"{x:,.0f}".replace(',', '') if float(x).is_integer() else f"{x:.3f}".rstrip('0').replace('.', ','))
pf = lambda x: f"{x:.2f}".replace('.', ',')
def wrap(t, w):
    out, cur = [], ''
    for wd in t.split():
        if len((cur + ' ' + wd).strip()) <= w: cur = (cur + ' ' + wd).strip()
        else: out.append(cur); cur = wd
    return out + ([cur] if cur else [])
def table(rows, tot):
    H = ('Товар', 'Кол', 'Цена', 'Сумма'); R = rows + [('ИТОГО', '', '', tot)]
    wq, wp, ws = (max(len(H[k]), *(len(r[k]) for r in R)) for k in (1, 2, 3)); wn = max(5, TW - wq - wp - ws - 3); out = []
    for r in [H] + R:
        ws_ = r[0].split(); first = ''
        while ws_ and len((first + ' ' + ws_[0]).strip()) <= wn: first = (first + ' ' + ws_.pop(0)).strip()
        if not first: out += wrap(r[0], TW); ws_ = []
        out.append(first.ljust(wn) + ' ' + r[1].rjust(wq) + ' ' + r[2].rjust(wp) + ' ' + r[3].rjust(ws))
        if ws_: out += [' ' + x for x in wrap(' '.join(ws_), TW - 1)]
    return '\n'.join(x.rstrip() for x in out)
def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
def render(d):
    L = d['L']; units = [x[2] for x in L]; main = max(set(units), key=units.count); unit = main if len(set(units)) == 1 else ''
    rows = [(x[0] + ('' if x[2] == main else ', ' + x[2]), qf(x[1]), pf(x[3]), r0(x[4])) for x in L]   # единица большинства — в заголовке (h), у остальных — после названия
    h = d.get('h') or (f"ед.: {unit}" if unit else '')   # h — общее слово товара и единица («лента х/к, т»), как в реестре
    t = f"📄 <b>{esc(d['s'])} — {esc(d['doc'])}</b>" + (f"\n{esc(h)}" if h else '') + f"\n<pre>{esc(table(rows, r0(d['t'])))}</pre>\nИтого без НДС: <b>{m2(d['t'])} ₽</b>"
    if d.get('need'): t += f"\n⚠️ {esc(d['need'])}"
    return t
def read():
    r = json.loads(mxcall.call({'op': 'read', 'cid': CID, 'n': 100 if TODAY == datetime.now(TZ).strftime('%Y-%m-%d') else 300}))   # 30.11.2026: прошлый день — глубже
    return sorted(r['msgs'], key=lambda m: m['ts'])
def cmd_new():
    st = load(); done = set(st['done']); out = []
    day0 = datetime.strptime(TODAY, '%Y-%m-%d').replace(tzinfo=TZ).timestamp() * 1000
    from PIL import Image
    ms = read()
    for m in ms:
        if m['ts'] < day0 or m['ts'] >= day0 + 86400000 or m['mid'] in done or m.get('bot'): continue   # 30.11.2026: только свой день (и при --day)
        att = [a for a in (m.get('att') or []) if a.get('type') in ('image', 'file')]
        if not att: continue
        for k, a in enumerate(att):
            p = f"{PH}/{m['mid'][-10:]}_{k}" + ('.jpg' if a['type'] == 'image' else '_' + (a.get('name') or 'file'))
            if not os.path.exists(p): open(p, 'wb').write(urllib.request.urlopen(a['url'], context=CA, timeout=90).read())
            if a['type'] == 'image':
                im = Image.open(p)
                if im.height > im.width: im = im.rotate(90, expand=True)
                q = p[:-4] + '_r.jpg'; im.save(q, quality=88); p = q
            out.append({'mid': m['mid'], 't': datetime.fromtimestamp(m['ts'] / 1000, TZ).strftime('%H:%M'), 'who': m.get('name', ''), 'path': p, 'type': a['type']})
    last = max([m['ts'] for m in ms if m.get('att') and not m.get('bot')] or [0])
    print(json.dumps({'new': out, 'last_media_min_ago': round((time.time() * 1000 - last) / 60000, 1) if last else None}, ensure_ascii=False, indent=1))
def post(text, pid):
    r = json.loads(mxcall.call({'op': 'post', 'g': G, 'id': pid, 'text': text}))
    if not r.get('ok') and 'уже отправлено' not in str(r.get('error', '')): raise SystemExit('post: ' + str(r))
    return r.get('mid', '')
def doc_key(x):
    """(поставщик, ИНН, полный номер, год). «ТОРГ-12 № 345» и «№ 512», «12/345» и «12/377», один номер в разные годы — разные документы."""
    import re as _re
    doc = str(x.get('doc', '')); head, _, tail = doc.partition(' от ')
    head = _re.sub(r'(?i)торг[\s-]*12', ' ', head); head = _re.sub(r'\d{1,2}[./]\d{1,2}[./]\d{2,4}', ' ', head)
    num = '/'.join(g.lstrip('0') or '0' for g in _re.findall(r'\d+', head))
    y = _re.search(r'\d{1,2}[./]\d{1,2}[./](\d{2,4})', tail); y = y.group(1)[-2:] if y else ''
    sup = _re.sub(r'^(ооо|ип|ао|пао|зао)', '', _re.sub(r'[^0-9а-яa-z]', '', str(x.get('s', '')).lower()))[:12]
    return sup, str(x.get('inn') or ''), num, y
def same_doc(a, b):
    ka, kb = doc_key(a), doc_key(b)
    if not ka[2] or ka[2] != kb[2]: return False
    if ka[3] and kb[3] and ka[3] != kb[3]: return False      # разные годы
    return ka[1] == kb[1] if ka[1] and kb[1] else ka[0] == kb[0]
def cmd_add(js):
    d = json.loads(js); st = load()
    s = round(sum(x[4] for x in d['L']), 2)
    bad = [x for x in d['L'] if abs(x[1] * x[3] - x[4]) > max(1.0, 0.01 * x[4])]
    if abs(s - d['t']) > 0.011 or bad: raise SystemExit(f'проверь: сумма строк {s} ≠ итог {d["t"]} или строки кол×цена≠сумма: {bad}')
    import glob, re as _re                                  # 04.12.2026: тот же УПД (поставщик + номер) уже разобран — не дублировать в реестре
    force = '--force' in sys.argv                          # ревью 10.12 (P4-60): ключ — поставщик (ИНН, если есть у обоих) + ПОЛНЫЙ номер + год документа; --force — добавить, даже если похоже на дубль
    for _f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'live', '20??-??-??.json')):
        for _d in json.load(open(_f, encoding='utf-8')).get('docs', []):
            if not force and not _d.get('dup') and same_doc(_d, d):
                raise SystemExit('дубль: %s уже в реестре (%s, %s) — повторно не добавляю; ответить в группе «уже разобран» (если это другой документ — add ... --force)' % (d.get('doc'), _d.get('pid'), os.path.basename(_f)[:10]))
    n = len(st['docs']) + 1; pid = f"snab-doc-{TODAY}-{n}"
    d['posted'] = post(render(d), pid); d['pid'] = pid
    st['docs'].append(d); st['done'] = sorted(set(st['done']) | set(d.get('mids', []))); save(st); print('ok', pid, d['posted'])
    try:                                                   # 25.11.2026, Т. В.: скачок цены — сразу алерт в Telegram и письмо в ОМТС (snab_prices.py)
        import subprocess; r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'snab_prices.py'), 'alert', pid], capture_output=True, text=True, timeout=240); print(r.stdout.strip()[-60:])
    except Exception as e: print('алерт цены не сработал:', e)
def cmd_skip(mids):
    st = load(); st['done'] = sorted(set(st['done']) | set(mids)); save(st); print('ok', len(mids))
def cmd_ask(text, mids):
    st = load(); n = len(st['asks']) + 1; pid = f"snab-q-{TODAY}-{n}"
    mid = post('❓ ' + text + '\n\nСпасибо!\n⚙️ Фабрика · сама, по графику', pid)
    st['asks'].append({'text': text, 'mids': mids, 'pid': pid, 'mid': mid}); save(st); print('ok', pid)
def cmd_docs():
    st = load(); print(json.dumps([[d['s'], d['doc'], d['t'], d['L'], d.get('need', '')] for d in st['docs']], ensure_ascii=False, indent=1))
def cmd_sg(path):
    # 10.12.2026 (большая проверка): документы, выложенные ботом SnabGpt (snab_gpt_<день>.json из «От ботов»), не попадали в live/ —
    # их не видели утренняя сводка, реестр, база цен и проверка дублей. Переносим выложенные ботом (posted, без dup/claude) в live/<день>.json.
    import re as _re
    o = json.load(open(path, encoding='utf-8')); day = o.get('day') or TODAY; sp = f'{D0}/{day}.json'
    try: st = json.load(open(sp))
    except Exception: st = {'done': [], 'docs': [], 'asks': []}
    num = lambda doc: ((_re.findall(r'\d+', _re.sub(r'\d{1,2}[./]\d{1,2}[./]\d{2,4}', ' ', _re.sub(r'(?i)торг[\s-]*12', ' ', str(doc or '').split(' от ')[0]))) or [''])[0].lstrip('0'))
    sk = lambda x: _re.sub(r'[^0-9а-яa-z]', '', str(x or '').lower().replace('ооо', '').replace('ип', ''))[:10]
    have = {d.get('pid') for d in st['docs']}; added = dup = 0
    for R in o.get('docs', []):
        if not R.get('posted') or R.get('dup') or R.get('claude') or R.get('pid') in have: continue
        d = {'s': R.get('s', ''), 'doc': R.get('doc', ''), 't': R.get('total'), 'L': R.get('L', []), 'need': R.get('need') or '', 'mids': R.get('mids', []),
             'pid': R.get('pid'), 'posted': R.get('posted'), 'src': 'SnabGpt', 'inn': R.get('inn', '')}
        n = num(d['doc'])
        if n and any(not x.get('dup') and num(x.get('doc')) == n and (sk(x.get('s')) == sk(d['s']) or abs(float(x.get('t') or 0) - float(d['t'] or 0)) < 0.02) for x in st['docs']):
            d['dup'] = True; dup += 1                      # тот же документ уже разобран Claude — в реестр и цены второй раз не идёт
        st['docs'].append(d); st['done'] = sorted(set(st['done']) | set(d['mids'])); added += 1
    for x in o.get('skipped', []):
        if not x.get('claude'): st['done'] = sorted(set(st['done']) | set(x.get('mids', [])))
    json.dump(st, open(sp, 'w'), ensure_ascii=False, indent=1); print('ok', day, 'перенесено', added, 'из них дублей', dup)
if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'sg': cmd_sg(sys.argv[2]); sys.exit(0)
    if c == 'new': cmd_new()
    elif c == 'add': cmd_add(sys.argv[2])   # add '<json>' [--force]
    elif c == 'skip': cmd_skip(sys.argv[2:])
    elif c == 'ask': cmd_ask(sys.argv[2], sys.argv[3:])
    elif c == 'docs': cmd_docs()
