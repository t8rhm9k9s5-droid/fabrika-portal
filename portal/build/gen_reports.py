"""«Фабрика» — раздел «Аналитика и отчёты» (reports.html).
08.12.2026, Т. В.: «Сделай мне раздел на портале, где будут храниться все выводы твои и анализ того, что мы делаем, и все отчёты».

Реестр: build/reports/reports.json (пополняет fabrika/tools/report_add.py; инструкция — fabrika/tasks/reports.md).
Файлы: build/reports/files/ → site/reports/ (только те, на которые есть ссылка; к Excel — PDF-копия <файл>.pdf для «Открыть»).
Выход: build/reports_frag.html (данные вшиты); build_site.py читает его как страницу reports.html.
Проверка: тема и статус — из списка, у каждого источника — дата, каждый файл и каждая страница существуют; иначе — ошибка сборки."""
import html, json, os, re, shutil, sys

B = '/home/claude/build'
REG = B + '/reports/reports.json'
FILES = B + '/reports/files'
SITE = '/home/claude/site'
OUT = B + '/reports_frag.html'
TOPICS = ['продажи', 'склады и резервы', 'цены и конкуренты', 'производство', 'снабжение', 'качество и брак',
          'портал и процедуры', 'сайт и маркетинг', 'прочее']
STATUSES = ['действует', 'устарел', 'ждёт «ок» Т. В.']


def local(path):
    """адрес на портале → файл-источник в сборке (None — страница портала)"""
    p = path.split('#')[0]
    if p.startswith('reports/'): return os.path.join(FILES, p[len('reports/'):])
    if p.startswith('library/'): return '/home/claude/library/raw/' + p[len('library/'):]
    return None


def page_ok(path):
    p = path.split('#')[0]
    if p in ('index.html',): return True
    stem = p[:-5] if p.endswith('.html') else p
    return os.path.exists(os.path.join(B, stem + '_frag.html')) or os.path.exists(os.path.join(SITE, p))


def main():
    with open(REG, encoding='utf-8') as f: reg = json.load(f)
    errs, items, need = [], [], set()
    for x in reg.get('items', []):
        rid = x.get('id', '?')
        for k in ('id', 'title', 'date', 'topic', 'for', 'summary', 'sources', 'status'):
            if not x.get(k): errs.append('%s: нет поля %s' % (rid, k))
        if x.get('topic') not in TOPICS: errs.append('%s: тема «%s» не из списка' % (rid, x.get('topic')))
        if x.get('status') not in STATUSES: errs.append('%s: статус «%s» не из списка' % (rid, x.get('status')))
        for s in x.get('sources') or []:
            if not s.get('file') or not re.match(r'^\d{4}-\d{2}-\d{2}$', str(s.get('date', ''))): errs.append('%s: источник без даты — %r' % (rid, s))
        files = []
        if x.get('publish', True):
            if not x.get('files'): errs.append('%s: нет файлов (или publish=false с причиной)' % rid)
            for f in x.get('files') or []:
                path, t = f.get('path', ''), f.get('type', '')
                if t == 'page':
                    if not page_ok(path): errs.append('%s: нет страницы %s' % (rid, path))
                    files.append({'p': path, 'n': f.get('name') or path, 't': 'page'}); continue
                src = local(path)
                if not src or not os.path.isfile(src): errs.append('%s: нет файла %s' % (rid, path)); continue
                view = t == 'pdf' or os.path.isfile(src + '.pdf')
                if path.startswith('reports/'):
                    need.add(os.path.basename(src))
                    if t != 'pdf' and os.path.isfile(src + '.pdf'): need.add(os.path.basename(src) + '.pdf')
                files.append({'p': path, 'n': f.get('name') or os.path.basename(path), 't': t, 'v': bool(view),
                              'kb': max(1, round(os.path.getsize(src) / 1024))})
        items.append({'id': rid, 'title': x.get('title'), 'date': x.get('date'), 'topic': x.get('topic'), 'for': x.get('for'),
                      'sum': x.get('summary'), 'src': x.get('sources') or [], 'files': files, 'st': x.get('status'),
                      'np': (x.get('note') or 'не выкладывать').replace('не выкладывать: ', '', 1) if x.get('publish', True) is False else '',
                      'fab': x.get('fab', ''), 'dec': x.get('decision', ''), 'rb': x.get('replaced_by', '')})
    if errs:
        print('gen_reports: ОШИБКИ реестра', *errs, sep='\n  ', file=sys.stderr); sys.exit(1)
    items.sort(key=lambda r: (r['date'], r['id']), reverse=True)
    # файлы → site/reports (лишние убираем, чтобы на портале не оставалось снятого с публикации)
    dst = os.path.join(SITE, 'reports')
    if os.path.isdir(dst): shutil.rmtree(dst)
    os.makedirs(dst)
    for n in sorted(need): shutil.copy2(os.path.join(FILES, n), os.path.join(dst, n))
    data = {'v': 1, 'updated': reg.get('updated', ''), 'topics': [t for t in TOPICS if any(i['topic'] == t for i in items)], 'items': items}
    js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    with open(B + '/reports/page_tpl.html', encoding='utf-8') as f: tpl = f.read()
    assert tpl.count('__REPORTS__') == 1
    tmp = OUT + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f: f.write(tpl.replace('__REPORTS__', js, 1))
    os.replace(tmp, OUT)
    print('gen_reports: %d отчётов, %d файлов на портале → %s' % (len(items), len(need), OUT))


if __name__ == '__main__':
    main()
