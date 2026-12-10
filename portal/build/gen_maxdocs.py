"""«Фабрика» — блок «Документы из групп» в «Аналитике и отчётах» (решение Т. В. 10.12.2026, опрос «Робот + блок в Аналитике»).

Реестр: fabrika/work/maxdocs/registry.json (пишет робот fabrika/work/maxdocs/collect.py; копии файлов — work/maxdocs/files/ и Диск 1c@).
Выход:
  build/maxdocs/block_pub.html  — блок для reports.html (gen_reports.py ставит его на место __MAXDOCS__);
  build/maxdocs_uz_frag.html    — страница maxdocs_uz.html: финансовые документы FABRIKANT_UZ (access_map: только «admin» — руководство);
  site/maxdocs/…, site/maxdocs/uz/… — копии файлов (uz — префикс доступа «admin» в access_map).
На портал НЕ идут: pd=1 (личные данные, «Отдел кадров») и фото класса «прочее» — они только на Диске 1c@ (в блоке — счётчиком).
Нет реестра — пустой блок, сборка не падает."""
import html, json, os, shutil

B = '/home/claude/build'
REG = '/home/claude/fabrika/work/maxdocs/registry.json'
FILES = '/home/claude/fabrika/work/maxdocs/files'
SITE = '/home/claude/site'
TPL = B + '/maxdocs/block_tpl.html'
CLASSES = ['конкуренты', 'поставщики', 'Узбекистан', 'маркетплейсы', 'наши', 'прочее']
USE = {'конкуренты': 'чужой груз в машине нашего клиента (ТТН, накладные других фирм с КПП) — кто ещё возит этому клиенту, что и сколько; к переговорам о цене и объёме.',
       'поставщики': 'УПД, счета и накладные поставщиков — сверка поступлений снабжения с 1С и цен калькулятора с ценами закупки.',
       'Узбекистан': 'FABRIKANT_UZ: заказы дилеров, отгрузки и материалы; платежи, реестры и долги — на закрытой странице руководства.',
       'маркетплейсы': 'листы подбора и сборки, штрихкоды Ozon/WB — сверка отгрузок маркетплейсам с «Погрузкой» и планом.',
       'наши': 'наши КП, прайсы, реестры, служебки, сверки — последняя версия под рукой, без поиска в переписке.',
       'прочее': 'без явного признака класса — смотреть по ходу; личные данные и обычные фото только на Диске 1c@.'}
VIEW = ('.pdf', '.webp', '.jpg', '.jpeg', '.png')
# без файла на портале (строка есть, копия — только Диск 1c@): поставщики — цены закупки (правило раздела: «цены закупки поставщиков — без файла»),
#   прочее — нет признака документа, могут быть личные данные
NOFILE = ('поставщики', 'прочее')
# 10.12.2026, решение Т. В.: доступ по группам включается 11.12 — ДО этого платёжные документы, заказы и цены Узбекистана на портал НЕ идут.
#   Завтра вернуть одной строкой: UZ_PUBLISH = True (вернутся страница maxdocs_uz.html, папка maxdocs/uz/ и файлы maxdocs_uz_* ; ссылку на страницу и пометку в блоке ставит сам генератор).
UZ_PUBLISH = False
# строки «Снабжения»: поставщик, номер и дата документа из разобранных УПД (связка строка ↔ УПД, аудит 10.12.2026) — БЕЗ суммы и цен
try:
    with open(B + '/maxdocs/snab_links.json', encoding='utf-8') as _f: SNAB = json.load(_f)
except Exception: SNAB = {}


def tpl(id_, title, note, data):
    with open(TPL, encoding='utf-8') as f: s = f.read()
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return s.replace('__ID__', id_).replace('__TITLE__', html.escape(title)).replace('__NOTE__', note).replace('__DATA__', js)


def main():
    try:
        with open(REG, encoding='utf-8') as f: reg = json.load(f)
    except FileNotFoundError: reg = {'items': []}
    except Exception as e:   # 10.12.2026 (аудит): реестр есть, но не читается (робот пишет) — не выкладывать пустой блок и не стирать site/maxdocs
        print('gen_maxdocs: ВНИМАНИЕ — реестр не читается (%s), блок оставлен прежним' % e); return
    for d in ('maxdocs',):
        p = os.path.join(SITE, d)
        if os.path.isdir(p): shutil.rmtree(p)
    os.makedirs(os.path.join(SITE, 'maxdocs', 'uz'), exist_ok=True)
    pub, uz, drive_only, seen, byk = [], [], 0, set(), {}
    for x in reg.get('items', []):
        if not x.get('drive_id'): continue
        if x.get('dup_of'):   # 10.12.2026 (аудит): тот же файл переслан ещё раз — не отдельной строкой, а пометкой «также в группе …» у первой (первая в реестре раньше по времени)
            o = byk.get(x['dup_of'])
            if o is not None:
                g2 = x.get('g', '').replace('🇺🇿', '').replace('_', ' ').strip()
                o.setdefault('al', []).append('%s %s.%s%s' % (g2, x.get('date', '')[8:10], x.get('date', '')[5:7], (', ' + x.get('who', '')) if x.get('who') and x.get('who') != o.get('w') else ''))
            continue
        if x.get('pd') or (x.get('cls') == 'прочее' and x.get('type') == 'image'): drive_only += 1; continue
        if x.get('noportal'): drive_only += 1; continue   # 10.12.2026: фото площадки на портал нельзя (правило Т. В.) — помечено в реестре
        if x.get('cls') == 'Узбекистан' and not UZ_PUBLISH: drive_only += 1; continue
        fin = x.get('cls') == 'Узбекистан' and x.get('fin')
        sub = 'maxdocs/uz/' if fin else 'maxdocs/'
        src, path = os.path.join(FILES, x.get('file', '')), ''
        if x.get('cls') not in NOFILE and x.get('file') and os.path.isfile(src) and x['file'] not in seen:
            seen.add(x['file']); shutil.copy2(src, os.path.join(SITE, sub, x['file'])); path = sub + x['file']
        r = {'d': x.get('date'), 't': x.get('time', ''), 'g': x.get('g', '').replace('🇺🇿', '').replace('_', ' ').strip(), 'w': x.get('who', ''),
             'n': x.get('name', ''), 'k': x.get('type'), 'c': x.get('cls'), 'p': path, 'v': path.lower().endswith(VIEW), 'sz': x.get('size', 0),
             'fw': x.get('fwd', ''), 'x': x.get('text', '')[:140]}
        if x.get('cls') == 'поставщики':   # без сумм и цен: текст сообщения не берём; где есть связка с УПД — поставщик, номер и дата
            r['x'] = ''
            lk = SNAB.get(x.get('file', ''))
            if lk: r['n'] = lk[0] + ' — ' + lk[1]
        byk[x['key']] = r
        (uz if fin else pub).append(r)
    for L in (pub, uz): L.sort(key=lambda r: (r['d'], r['t']), reverse=True)
    up = reg.get('updated', '')
    os.makedirs(B + '/maxdocs', exist_ok=True)
    note_pub = ('Файлы из 7 рабочих групп MAX, где есть бот: робот сохраняет их в тот же день (окна 09:00, 13:00, 16:30, 19:00) — копия на Диске 1c@ и здесь. '
                'В «Погрузке» берутся только фото документов (КПП, ТТН, накладные), остальные фото погрузки разбирает бот отгрузки. '
                'Документы поставщиков (цены закупки) и «прочее» — строкой, файл только на Диске 1c@. '
                + ('Финансовые документы FABRIKANT_UZ (%d) — на <a href="maxdocs_uz.html">закрытой странице руководства</a>.' % len(uz) if (uz and UZ_PUBLISH) else ''))
    with open(B + '/maxdocs/block_pub.html', 'w', encoding='utf-8') as f:
        f.write(tpl('md', 'Документы из групп', note_pub, {'updated': up, 'classes': CLASSES, 'use': USE, 'items': pub, 'drive_only': drive_only}))
    head = ('<title>Фабрика — документы FABRIKANT_UZ</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n<link rel="stylesheet" href="assets/site.css">\n'
            '<style>*{box-sizing:border-box}html,body{margin:0;min-height:100%}body{font:15px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}'
            '.back{display:inline-flex;align-items:center;gap:4px;margin:0 0 2px -4px;padding:4px;border:0;background:none;color:var(--ios-blue);font:400 17px var(--f-body);cursor:pointer;text-decoration:none}'
            '.back::before{content:"";width:10px;height:10px;border-left:2.6px solid currentColor;border-bottom:2.6px solid currentColor;transform:rotate(45deg);margin:0 2px 0 4px;border-radius:1px}'
            '#mdu .lead{color:var(--ios-2);margin:4px 0 0;font-size:15px;max-width:72ch}#mdu .mdx{margin-top:12px}</style>\n'
            '<main class="ios" id="mdu">\n  <a class="back" href="reports.html">Аналитика и отчёты</a>\n  <h1>Документы FABRIKANT_UZ</h1>\n'
            '  <p class="lead">Платежи, реестры платежей, квитанции, поступления, отгрузки и долги из группы FABRIKANT_UZ. Страница только для руководства.</p>\n')
    if UZ_PUBLISH:
      with open(B + '/maxdocs_uz_frag.html', 'w', encoding='utf-8') as f:
        f.write(head + tpl('mdz', 'Финансовые документы', 'Источник — группа MAX FABRIKANT_UZ; копии на Диске 1c@. Заказы дилеров и материалы — в общем блоке «Документы из групп».',
                           {'updated': up, 'classes': ['Узбекистан'], 'use': {'Узбекистан': 'сверка платежей и долга с отгрузками, контроль дебиторки Узбекистана.'}, 'items': uz}) + '\n</main>\n')
    print('gen_maxdocs: в блоке %d, закрыто (UZ финансы) %d, только Диск %d, файлов на портал %d' % (len(pub), len(uz), drive_only, len(seen)))


if __name__ == '__main__':
    main()
