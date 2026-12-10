"""Page «Документы» (22.10.2026): one place for the documents of the company and of the site, in the iOS «Настройки» look.
  Компания — Сертификаты (the expiry is highlighted), Прайс-листы (the current one on top, the old ones under «Прошлые»),
             Каталоги и презентации, Прочее: /home/claude/library/library.json (items: files in library/raw; links: folders on Google Drive);
  Площадка — Чертежи (docs.html) and Архив (archive.html), as before.
New documents come by e-mail with the subject «Фабрика: документ» or through «Управление»; Claude adds them to library.json.
Writes build/library_frag.html; the files are copied to site/library/ by build_site.py."""
from _cg1_build_io import read_file as _cg1_read_file, read_json as _cg1_read_json
import pathlib   # 14.11.2026: чтение/запись файлов с закрытием (CodeQL py/file-not-closed)
import json, re, html, os
B = '/home/claude/build/'
L = _cg1_read_json('/home/claude/library/library.json', encoding='utf-8')
esc = lambda s: html.escape(str(s), quote=True)
CATS = [('cards', 'Карточки предприятий (реквизиты)', '#5ac8fa', 'form'), ('memo', 'Служебные записки', '#ff9500', 'form'), ('hr', 'Кадры: порядок, вакансии, программы', '#34c759', 'book'),   # 11.11.2026, Сотрудник8 К. В.: карточки ЗАО «Жилпромсервис» и ООО «ФТС»
        ('certs', 'Сертификаты и декларации', '#34c759', 'cert'),
        ('legal', 'Правовые и регистрационные документы', '#5856d6', 'cert'),   # 28.11.2026 (агент znak, задача № 409): свидетельство на товарный знак — свой тип, номер ФАБ в поле fab
        ('prices', 'Прайс-листы и акции', '#ff9500', 'price'),
        ('catalogs', 'Каталоги и презентации', '#007aff', 'book'), ('brand', 'Фирменный стиль: бланки и логотип', '#ff2d55', 'form'), ('reports', 'Отчёты и сводки', '#5ac8fa', 'chart'),
        ('marketing', 'Маркетинг: черновики и предложения', '#af52de', 'book'),   # 02.11.2026, Т. В.: черновики маркетинга — в «Документы», с пометкой «черновик, не утверждено»
        ('omtsreg', 'Реестр заявок ОМТС (1С, ежедневно)', '#9a5a00', 'chart'),   # 19.11.2026, Т. В.: системная информация из почты 1c@ — на портал (mail_reg.py → st/mreg.bin)
        ('opexp', 'Расходы офисов продаж: счета, акты, аренда', '#ff9500', 'price'),
        ('export', 'Экспорт: Узбекистан и Казахстан', '#30b0c7', 'folder'),
        ('mdog', 'Договоры из почты', '#5856d6', 'form'),
        ('memo_q', 'Служебные записки: качество, производство, поставки', '#ff3b30', 'form'),
        ('protocols', 'Протоколы переговоров с поставщиками', '#9a5a00', 'form'),   # 13.11.2026, Т. В.: «всему отделу МТС — протоколы переговоров с поставщиками приложить в раздел МТС»
        # 14.11.2026: график ППР и ТО (Сотрудник20 А. В., 13.11) — «Производство → Оборудование»
        ('equip', 'Оборудование: графики ППР и ТО', '#ff9500', 'chart'),
        ('objects', 'Объекты и ТЗ: Фабрика торговых систем, «Вкусно — и точка»', '#30b0c7', 'form'),
        ('drawings', 'Чертежи и технические эскизы', '#5856d6', 'form'),   # 14.11.2026: ТШ-15НМ к котельной «Гефест» (obj — здание модели, obj_t — подпись)   # 14.11.2026: запросы заказчиков (ООО «Система ПБО» и др.) — разбор, план, замечания
        ('other', 'Гарантия, политики и прочее', '#8e8e93', 'folder'),
        ('old', 'Архив: прежние редакции', '#8e8e93', 'arch')]   # 28.11.2026 (агент dokumenty2, №315): прежние редакции — library.json → archive
# internal documents of the departments (24.10.2026): by process, forms, 1С, register — rendered from regs.json, not from CATS
INT = [('regs', 'Регламенты и инструкции', '#5856d6', 'rules', 'По процессам: от звонка клиенту до рекламации'),
       ('forms', 'Бланки и формы', '#34c759', 'form', 'На фирменном бланке — распечатать и заполнить'),
       ('tpl', 'Шаблоны для заполнения', '#00c7be', 'pen', 'Word и Excel — заполнить на компьютере'),
       ('onec', 'Инструкции по 1С', '#ff9500', 'onec', 'Как сделать документ в 1С'),
       ('regs-review', 'Реестр и замечания', '#ff3b30', 'review', 'Убранные дубли, вопросы, фирменный стиль'),
       ('econ', 'Цены и мощность', '#af52de', 'chart', 'Цены материалов, оснастка ГКИ, план объектов ВиТ')]
ECON = _cg1_read_json('/home/claude/library/econ.json', encoding='utf-8') if os.path.exists('/home/claude/library/econ.json') else None   # docs_econ.py
# 14.11.2026, Т. В.: «присваиваем документу сквозной номер и потом кладём на портал» — номер из реестра build/doc_numbers.json (docnum.py)
import re as _re_num
try: _NUM = {k: v['n'] for k, v in json.loads(pathlib.Path('/home/claude/build/doc_numbers.json').read_text(encoding='utf-8'))['docs'].items()}
except Exception: _NUM = {}
for _i in L.get('items', []):
    _k = _re_num.sub(r'\.(pdf|docx?|xlsx?|ods)$', '', _i.get('file', ''))
    if _NUM.get(_k) and not _i.get('number'): _i['number'] = _NUM[_k]
items = [dict(i, file='library/' + i['file'].replace('raw/', '', 1)) for i in L.get('items', []) if not i.get('hidden')]   # 02.11.2026: hidden — убрано с портала по решению Т. В. (файл остаётся)
links = L.get('links', [])
# 28.11.2026 (агент dokumenty2, задача №92): один документ — одна строка. Excel/Word с тем же номером ФАБ, что и PDF, — ссылкой «этот же документ» под PDF
#   (в списке, в «Разделах» и в поиске одна строка; файл открывается из строки)
_one = {}
for _i in items:
    if _i.get('number'): _one.setdefault((_i.get('cat'), _i['number']), []).append(_i)
_drop = set()
for _g in _one.values():
    if len(_g) < 2: continue
    _m = ([x for x in _g if x['file'].lower().endswith('.pdf')] or _g)[0]
    _m['alt'] = [{'file': x['file'], 'bytes': x.get('bytes')} for x in _g if x is not _m]
    _drop |= {id(x) for x in _g if x is not _m}
items = [i for i in items if id(i) not in _drop]
# 28.11.2026 (агент dokumenty2, задачи №92, №315): «Архив» — прежние редакции и заменённые документы (library.json → archive), файлы не удаляются
def _lw(p): return 'library/' + p.replace('raw/', '', 1) if p else ''
OLD = [{'t': _a.get('title', ''), 'file': _lw(_a['file']), 'pdf': _lw(_a.get('pdf') or (_a['file'] if _a['file'].lower().endswith('.pdf') else '')), 'alt': [_lw(x) for x in _a.get('alt') or []],
        'date': _a.get('date'), 'fab': _NUM.get(_re_num.sub(r'\.(pdf|docx?|xlsx?|ods)$', '', _a['file'])) or _a.get('number', ''), 'was': _a.get('was', 'Прочее'),
        'why': _a.get('why', ''), 'warn': _a.get('warn', ''), 'now': _a.get('now')} for _a in (L.get('archive') or [])]
_OLDF = {x for o in OLD for x in [o['file'], o['pdf']] + o['alt'] if x}
# how many sheets and documents the site pages have (for the rows «Чертежи» and «Архив»)
n_docs = n_arch = None
try:
    t = _cg1_read_file(B + 'docs_v2.html', encoding='utf-8'); n_docs = len(re.findall(r'"img":\s*"plans/', t))
    n_arch = len(_cg1_read_json(B + 'archive/files.json', encoding='utf-8'))
    # 30.10.2026: другая версия документа (alt_of в archive/catalog.py → ALT) открывается из карточки основного — в счёт раздела не входит
    _at = _cg1_read_file(B + 'archive_frag.html', encoding='utf-8'); _ai = _at.find('{"groups"')
    if _ai >= 0: n_arch = sum(1 for _x in json.JSONDecoder().raw_decode(_at[_ai:])[0]['docs'] if not _x.get('alt_of'))
except Exception as e:
    print('counts:', e)
# internal documents of the company (24.10.2026): register with statuses, overlaps and the style draft — docs_regs.py
REGS = None
if os.path.exists('/home/claude/library/regs.json'):
    REGS = _cg1_read_json('/home/claude/library/regs.json', encoding='utf-8')
    for r in REGS['docs']:
        r['file'] = 'library/' + r['file'].replace('raw/', '', 1)
        if r.get('orig'): r['orig'] = 'library/' + r['orig'].replace('raw/', '', 1)
        for t in r.get('tpl', []): t['file'] = 'library/' + t['file'].replace('raw/', '', 1)
        for k in ('src_sha256',): r.pop(k, None)
        _rn = _NUM.get('raw/' + _re_num.sub(r'\.pdf$', '', r['file'].replace('library/', '', 1)))   # 28.11.2026 (агент dokumenty): номер ФАБ в карточке регламента
        if _rn: r['num'] = _rn
# типовые договоры от юриста (27.10.2026, тред 1a16debd72d0efed): library/dogovory.json, файлы library/raw/dogovory/
DOG = None
if os.path.exists('/home/claude/library/dogovory.json'):
    DOG = _cg1_read_json('/home/claude/library/dogovory.json', encoding='utf-8')
    for _i in DOG['items']:
        _i['file'] = 'library/' + _i['file'].replace('raw/', '', 1); _i.pop('sha256', None); _i.pop('orig', None)
# документы с сайта компании fabrikant.su/company/documentation и их сверка (пользователь 26.10.2026: «забирай всю документацию, проверяй на противоречия и раскладывай на нашем сайте»)
PUB = _cg1_read_json('/home/claude/library/fabrikant_su.json', encoding='utf-8') if os.path.exists('/home/claude/library/fabrikant_su.json') else None
# 30.10.2026, владелец: «На сайте есть дубли документов, зачем!?» (пример — каталог 2025: внутренний и ещё раз «С сайта компании»).
# Документ с fabrikant.su, который совпадает с внутренним (fabrikant_su.json → same_as {ref: lib:|dog:|reg:<id>, rel: same|like|old, how}),
# второй строкой не показывается: у внутреннего — отметка «есть на fabrikant.su» и ссылка на копию сайта (<документ>.pub), на сверке —
# где он на портале (d.same); такие копии — в «Реестр и замечания → Убраны как дубли». Сверка fabrikant.su по-прежнему перечисляет весь сайт.
# 01.11.2026, пользователь (фото «Документы» → агентский договор, замечания обведены: «Вопрос? Кому это?»): у замечаний сверки fabrikant.su
#   не было адресата. Решение пользователя (опрос): адресат и срок на портале; договоры, ЭДО, акты рекламации и политика ПДн — юристу,
#   каталог, гарантии и сертификаты (замена файлов на сайте) — маркетологу (письмо 26.10, срок 30.10, ответа нет). Служебные пометки
#   проверки («WebFetch…») из текста убраны — сотрудникам они не нужны.
PUB_TO = {'agreements': 'юрист Сотрудник38 Н. Я.', 'edo': 'юрист Сотрудник38 Н. Я.', 'claims': 'юрист Сотрудник38 Н. Я.', 'policy': 'юрист Сотрудник38 Н. Я.',
          'catalogs': 'маркетолог Сотрудник16 Д. Р.', 'warranty': 'маркетолог Сотрудник16 Д. Р.', 'certs': 'маркетолог Сотрудник16 Д. Р.'}
PUB_ST = {'маркетолог Сотрудник16 Д. Р.': 'письмо 26.10, срок был 30.10 — ответа нет',
          'юрист Сотрудник38 Н. Я.': 'письмо 02.11, срок 05.11 12:00'}   # 02.11.2026: письмо юристу ушло 08:00; напоминание Сотрудник16 придержано (ищем её письмо с прайсом)
def _pub_clean(x):
    x = re.sub(r'\s*\((?:WebFetch|бинарные данные)[^)]*\)', '', x)
    x = re.sub(r'^Файл (\.\w+) не прочитан\s*—\s*', r'Файл \1 в старом формате — ', x)
    x = re.sub(r'^WebFetch читает текст только до стр\. (\d+); остальное сверено по внутреннему экземпляру\.$', r'Текст файла на сайте читается только до стр. \1; остальное сверено по внутреннему экземпляру.', x)
    return x
if PUB:
    for _d in PUB['docs']:
        if _d.get('issues'):
            _d['issues'] = [_pub_clean(x) for x in _d['issues']]
            _d['to'] = PUB_TO.get(_d.get('cat'), '')
            _d['tost'] = PUB_ST.get(_d['to'], '')
if PUB:
    _secs = dict((k, t) for k, t, _, _ in CATS)
    _ents = dict((e['k'], e['t']) for e in (DOG or {}).get('ents', []))
    _tg = {'lib': {i['id']: i for i in items if i.get('id')}, 'dog': {i['id']: i for i in (DOG or {}).get('items', [])}, 'reg': {r['id']: r for r in (REGS or {}).get('docs', [])}}
    _rem = []
    for _d in PUB['docs']:
        _s = _d.get('same_as')
        if not _s or _d.get('replaced'): continue
        _k, _, _id = _s['ref'].partition(':'); _t = _tg.get(_k, {}).get(_id)
        if not _t: print('fabrikant.su: same_as не найден —', _s['ref']); continue
        if _k == 'lib': _h, _sn, _lbl = '#' + _t['cat'], _secs.get(_t['cat'], ''), _t['title']
        elif _k == 'dog': _h, _sn, _lbl = '#dog', 'Договоры', _ents.get(_t.get('ent'), '') + ' — ' + _t['title']
        else: _h, _sn, _lbl = '#forms', 'Бланки, формы и шаблоны', (_t.get('code', '') + ' «' + _t['title'] + '»').strip()
        _same_t = ' '.join(_d['title'].lower().split()) == ' '.join(_t['title'].lower().split())   # то же название — ссылка «копия с сайта», без повтора
        _t.setdefault('pub', []).append({'t': 'копия с сайта' if _same_t else _d['title'], 'u': _d['url'], 'sz': _d.get('size'), 'n': len(_d.get('issues') or []), 'rel': _s.get('rel', 'same')})
        _d['same'] = {'h': _h, 's': _sn, 't': _lbl, 'rel': _s.get('rel', 'same')}
        _rem.append({'t': _d['title'] + ' — копия с fabrikant.su', 'why': _s.get('how', ''), 'to': _id if _k == 'reg' else None, 'href': _h, 'lbl': _lbl})
    if REGS is not None and _rem: REGS['removed'] = list(REGS.get('removed') or []) + _rem
# 28.10.2026: почтовый ящик → «Сотрудник35 И.О.» из справочника компании (кто прислал прайс)
MBX = {}
try:
    for _c in _cg1_read_json('/home/claude/build/admin/company_raw.json', encoding='utf-8').get('cards', []):
        _ls = [str(x).strip() for x in (_c.get('lines') or [])]
        _em = [x for x in _ls if re.match(r'^[\w.\-]+@fabrikant\.(su|pro)$', x)]
        _nm = [x for x in _ls if re.match(r'^[А-ЯЁ][а-яё\-]+ [А-ЯЁ][а-яё]+( [А-ЯЁ][а-яё]+)?$', x)]
        if _em and _nm:
            _p = _nm[0].split()
            for _e in _em: MBX.setdefault(_e, _p[0] + ' ' + '.'.join(x[0] for x in _p[1:]) + '.')
except Exception as _e: print('справочник ящиков:', _e)
# 10.12.2026: kra-2@ — Сотрудник4 М. И., glav_buh@ — должность без фамилии (прежние владельцы ящиков не работают)
MBX['user12@example.org'] = 'Сотрудник4 М. И.'; MBX['user13@example.org'] = 'Главный бухгалтер'
# 28.10.2026, пользователь: «при открытии файла нет кнопки назад» — у каждого Word/Excel есть PDF-копия рядом (build/docs2pdf.py, <файл>.pdf):
# портал открывает её в своём просмотрщике, исходник — кнопкой «Word»/«Excel». VIEW: путь документа → путь PDF (только существующие)
# 28.11.2026 (агент dokumenty2), решение Т. В.: чужие документы на портале не нужны вообще — library.json → removed: ни в списке, ни в просмотре
_GONE = {'library/' + _f.replace('raw/', '', 1) for _r in (L.get('removed') or []) for _f in (_r.get('files') or [_r.get('file', '')])}
VIEW = {}
for _r, _ds, _fs in os.walk('/home/claude/library/raw'):
    _ds[:] = [x for x in _ds if not x.startswith('_before')]   # 10.12.2026 (аудит): прежние редакции (_before*, *.before-*) в карту «Word → PDF» не попадают
    for _f in _fs:
        if '.before-' in _f: continue
        if _f.lower().endswith(('.doc', '.docx', '.xls', '.xlsx', '.rtf', '.odt', '.ods', '.ppt', '.pptx')) and os.path.exists(os.path.join(_r, _f + '.pdf')):
            _rel = 'library/' + os.path.relpath(os.path.join(_r, _f), '/home/claude/library/raw').replace(os.sep, '/')
            if _rel not in _GONE: VIEW[_rel] = _rel + '.pdf'
        elif _f.lower().endswith(('.doc', '.docx', '.xls', '.xlsx', '.rtf', '.odt', '.ods', '.ppt', '.pptx')) and os.path.exists(os.path.join(_r, os.path.splitext(_f)[0] + '.pdf')):
            # 13.11.2026, Т. В.: «служебная записка … Word — чёрное окно, назад не выйти»: у Word есть свой PDF рядом (тот же документ) —
            #   docs2pdf копию не делает, и ссылка вела на сам .docx. Смотреть — этот PDF в просмотрщике портала, Word — кнопкой.
            _rel = 'library/' + os.path.relpath(os.path.join(_r, _f), '/home/claude/library/raw').replace(os.sep, '/')
            if _rel not in _GONE: VIEW[_rel] = 'library/' + os.path.relpath(os.path.join(_r, os.path.splitext(_f)[0] + '.pdf'), '/home/claude/library/raw').replace(os.sep, '/')
# 13.11.2026, Т. В.: «нажимаю «Реестр объектов» — попадаю в «Отчёты и сводки». Хочу видеть реестр объектов ФТС» — ссылки на самый свежий документ
#   по ключу: library.html#open=<ключ> открывает его сразу в просмотрщике (новый реестр подхватывается сам — по дате получения)
_LT = {'reestr-fts': re.compile(r'реестр.*объектов.*(фтс|вит)', re.I)}
LATEST = {}
for _k, _rx in _LT.items():
    _c = sorted([i for i in items if _rx.search(i.get('title', ''))], key=lambda i: (i.get('received') or i.get('date') or '', i.get('file', '')))
    if _c: LATEST[_k] = _c[-1]['file']
# 28.11.2026 (агент dokumenty): старые редакции реестра 28.10 и 11.11 скрыты — ссылка ведёт на редакцию 16.11 в «Цены и мощность»
if 'reestr-fts' not in LATEST and os.path.exists('/home/claude/library/raw/econ/vit_plan.xlsx'): LATEST['reestr-fts'] = 'library/econ/vit_plan.xlsx'
if ECON and ECON.get('sources'): ECON['sources'] = [s for s in ECON['sources'] if s.get('file') not in _OLDF]   # 28.11.2026: прежняя редакция — в «Архиве», не в «Файлах»
# 10.12.2026 (аудит документов): документы fabrikant.su — из локальной копии /fsu/ встроенным просмотром, наружу не ведём (только PDF, у которых копия лежит в site/fsu)
import urllib.parse as _up
LOC = {}
for _u in set(re.findall(r'https://fabrikant\.su/[^"\s<>]+\.pdf', json.dumps(PUB or {}, ensure_ascii=False))):
    _pp = _up.unquote(_u[len('https://fabrikant.su/'):])
    if os.path.isfile('/home/claude/site/fsu/' + _pp): LOC[_u] = 'fsu/' + _up.quote(_pp)
data = json.dumps({'mbx': MBX, 'pub': PUB, 'loc': LOC, 'cats': [{'k': k, 't': t, 'c': c, 'i': ic} for k, t, c, ic in CATS], 'int': [{'k': k, 't': t, 'c': c, 'i': ic, 'x': x} for k, t, c, ic, x in INT], 'items': [i for i in items if i['cat'] != 'regs'], 'links': links,
                   'docs': n_docs, 'arch': n_arch, 'upd': L.get('updated'), 'regs': REGS, 'econ': ECON, 'dog': DOG, 'view': VIEW, 'latest': LATEST, 'old': OLD,
                   # 29.10.2026: «Перевыпуск документов» — журнал замечаний по сканам/фото/не фирменному стилю (fabrika/tools/build_inventory.py → docs_reissue.json);
                   # прогресс в % по исполнителям — пользователь: «показать прогресс в % исполнителю», контроль каждые 2 рабочих дня
                   'reissue': (_cg1_read_json('/home/claude/build/docs_reissue.json', encoding='utf-8') if os.path.exists('/home/claude/build/docs_reissue.json') else None)}, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')

page = '''<title>Фабрика — документы</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="assets/site.css">
<style>
/* 29.10.2026: «Перевыпуск документов» — прогресс по исполнителям */
.hero{padding:16px 16px 14px}.hero .hnum{font:700 36px/1.05 var(--f-display);letter-spacing:-.03em;font-variant-numeric:tabular-nums}.hero .hnum small{font:600 18px var(--f-display);color:var(--ios-2);letter-spacing:0;margin-left:4px}.hero .hsub{color:var(--ios-2);font-size:14px;margin-top:4px}
.rbw{height:6px;border-radius:3px;background:var(--p-soft,rgba(120,120,128,.14));margin-top:6px;overflow:hidden}.rbw .rbar{display:block;height:100%;background:var(--ic-sales,#C33D32);opacity:.8}.rbw .rbar.ok{background:var(--t-ok,#1E8A45)}
details.rep{padding:8px 16px;border-bottom:.5px solid var(--ios-sep)}details.rep summary{cursor:pointer;list-style:none;display:flex;flex-direction:column;gap:2px}details.rep summary::-webkit-details-marker{display:none}details.rep summary span{color:var(--ios-2);font-size:13px}details.rep .cpl{padding:8px 0 4px;font-size:14px;line-height:1.45}details.rep .cpl>div{margin:4px 0}

:root{--bg:#f2f2f7;--fg:#000}
.mrow{border-top:.5px solid var(--ios-sep)}
.mrow:first-child{border-top:0}
.mrow > summary{list-style:none;cursor:pointer;padding:11px 16px;font-size:15px;line-height:1.35}
.mrow > summary::-webkit-details-marker{display:none}
.mrow > summary b{font-weight:600}
.mrow > summary span{display:block;color:var(--ios-2);font-size:13px;margin-top:2px}
.mfiles{display:flex;flex-wrap:wrap;gap:6px;padding:0 16px 8px}
.mfile{display:inline-block;padding:6px 10px;border-radius:10px;background:var(--ios-fill);color:var(--ios-blue);text-decoration:none;font-size:13.5px;overflow-wrap:anywhere;max-width:100%}
.mfile span{color:var(--ios-2);font-size:12px}
.mfile.off{color:var(--ios-2)}
.mfile.busy{opacity:.5}
.mtext{padding:0 16px 10px;color:var(--ios-2);font-size:13.5px;line-height:1.45;white-space:pre-wrap}
.mtbl{overflow-x:auto;-webkit-overflow-scrolling:touch;margin:0 12px 4px}
.mtbl table{border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}
.mtbl th,.mtbl td{padding:5px 7px;border-top:.5px solid var(--ios-sep);text-align:left;white-space:nowrap;max-width:260px;overflow:hidden;text-overflow:ellipsis}
.mtbl th{color:var(--ios-2);font-weight:500;border-top:0}
*{box-sizing:border-box}
html,body{margin:0;min-height:100%}
body{background:var(--bg);color:var(--fg);font:15px/1.4 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.back{display:inline-flex;align-items:center;gap:4px;margin:0 0 2px -4px;padding:4px;border:0;background:none;color:var(--ios-blue);font:400 17px var(--f-body);cursor:pointer;text-decoration:none}
.back::before{content:"";width:10px;height:10px;border-left:2.6px solid currentColor;border-bottom:2.6px solid currentColor;transform:rotate(45deg);margin:0 2px 0 4px;border-radius:1px}
.badge{display:inline-block;font:600 12px/1 var(--f-body);padding:4px 7px;border-radius:999px;background:var(--ios-fill);color:var(--ios-2);vertical-align:1px}
/* 28.10.2026, совместимость: перед color-mix() простой цвет — Safari < 16.2 и Chrome < 111 иначе оставляли фон прозрачным */
.badge.ok{background:var(--ios-fill);background:color-mix(in srgb,var(--ios-green) 18%,transparent);color:var(--ios-green)}
.badge.soon{background:var(--ios-fill);background:color-mix(in srgb,#ff9500 20%,transparent);color:#c76a00}
.badge.bad{background:var(--ios-fill);background:color-mix(in srgb,#ff3b30 18%,transparent);color:#ff3b30}
.ext{flex:none;width:12px;height:12px;color:var(--ios-3)}
.howto .irow .ititle{font-size:16px}
.empty{color:var(--ios-2);text-align:center;padding:26px 16px 8px;font-size:15px}
.badge.new{background:var(--ios-fill);background:color-mix(in srgb,var(--ios-blue) 16%,transparent);color:var(--ios-blue)}
details.pubis{padding:0 16px 8px 60px;font-size:13.5px;color:var(--ios-2)}details.pubis summary{cursor:pointer;color:#c76a00;font-weight:500}details.pubis ul{margin:4px 0 0;padding-left:18px}details.pubis li{margin:3px 0}
/* 30.10.2026: документ, который есть и на fabrikant.su, — одной строкой; ссылка на копию сайта — под ней */
.pubalso{padding:0 16px 9px 60px;font-size:13px;line-height:1.5;color:var(--ios-2)}.pubalso a{color:var(--ios-blue);text-decoration:none}.pubalso .badge{margin-right:4px}
.ifoot a[href^="#regs/"],.ifoot a[href^="#forms/"]{color:var(--ios-blue);text-decoration:none}
.badge.old{background:var(--ios-fill);color:var(--ios-2)}
.rg .idetail .drow{flex-direction:column;gap:2px;align-items:stretch}
.rg .idetail .drow > span:first-child{min-width:0;font-size:13px}
.rg .idetail .drow > span:last-child{min-width:0;overflow-wrap:anywhere;line-height:1.4}
@media (min-width:620px){.rg .idetail .drow{flex-direction:row;gap:10px}.rg .idetail .drow > span:first-child{min-width:112px;font-size:15px}.rg .idetail .drow > span:last-child{flex:1}}
.rnote{font:400 15px/1.42 var(--f-body);padding:12px 16px;border-top:.5px solid var(--ios-sep)}
.rnote:first-child{border-top:0}
.rnote b{display:block;font-weight:600;margin-bottom:3px}
.rnote .rl{display:flex;flex-wrap:wrap;gap:6px;margin-top:7px}
.rnote .rl a{font-size:13px;color:var(--ios-blue);text-decoration:none;background:var(--ios-fill);background:color-mix(in srgb,var(--ios-blue) 9%,transparent);border-radius:8px;padding:3px 8px}
.rlist{margin:0;padding:12px 16px 12px 34px;font:400 15px/1.42 var(--f-body)}
.rlist li+li{margin-top:6px}
.rtip{font:400 15px/1.42 var(--f-body);padding:12px 16px;background:var(--ios-group);background:color-mix(in srgb,#ff9500 12%,var(--ios-group))}
#lib{width:100%;box-sizing:border-box}
#lib,#view{min-width:0}
.etw{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%}
.et{width:100%;border-collapse:collapse;font:400 14px/1.3 var(--f-body);font-variant-numeric:tabular-nums}
.et th{font-weight:400;font-size:12px;color:var(--ios-2);text-align:right;padding:10px 10px 6px;white-space:nowrap}
.et th:first-child,.et td:first-child{text-align:left;padding-left:16px}
.et td{text-align:right;padding:8px 10px;border-top:.5px solid var(--ios-sep);white-space:nowrap}
.et td:first-child{white-space:normal;min-width:150px}
.et td:last-child,.et th:last-child{padding-right:16px}
.et tr.bad td{color:#ff3b30}
.et tr.grp td{font-weight:600;background:var(--ios-fill);background:color-mix(in srgb,var(--ios-fill) 40%,transparent)}
</style>
<div class="ios" id="lib">
  <p class="eyebrow">Фабрика</p>
  <div id="view"></div>
</div>
<script id="lib-data" type="application/json">''' + data + '''</script>
<script src="assets/live.js"></script>
<script src="assets/edits.js"></script>
<script src="assets/site.js"></script>
<script>
(function(){
  var D = JSON.parse(document.getElementById('lib-data').textContent), V = document.getElementById('view');
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  var S = function(d){ return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + d + '</svg>'; };
  var IC = {
    cert: S('<circle cx="12" cy="9" r="5"/><path d="M9 13.2 7.5 21l4.5-2.5 4.5 2.5-1.5-7.8 M10 9l1.5 1.5L14.5 7.5"/>'),
    price: S('<path d="M3.5 12.5 12 4h7.5v7.5L11 20z"/><circle cx="15.5" cy="8" r="1.3"/>'),
    book: S('<path d="M4 5.5C6.5 4.5 9.5 4.5 12 6c2.5-1.5 5.5-1.5 8-.5V19c-2.5-1-5.5-1-8 .5-2.5-1.5-5.5-1.5-8-.5z M12 6v13.5"/>'),
    folder: S('<path d="M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4.5l2 2H19a1.5 1.5 0 0 1 1.5 1.5v8.5A1.5 1.5 0 0 1 19 19H5a1.5 1.5 0 0 1-1.5-1.5z"/>'),
    docs: S('<path d="M6 3h8.5L19 7.5V21H6z M14.5 3v4.5H19 M9 12h7 M9 15.5h7"/>'),
    arch: S('<path d="M3 4h18v4.8H3z M4.6 8.8V20h14.8V8.8 M9.6 12.6h4.8"/>'),
    mail: S('<path d="M3.5 6h17v12h-17z M3.5 6.5 12 13l8.5-6.5"/>'),
    gear: S('<circle cx="12" cy="12" r="3"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M5.5 18.5l1.7-1.7M16.8 7.2l1.7-1.7"/>'),
    drive: S('<path d="M8.5 4h7l5 8.5-3.5 6h-10L3.5 12.5z M8.5 4l5 8.5h7 M3.5 12.5h10L10 18.5"/>'),
    rules: S('<path d="M8 4.5H6.5A1.5 1.5 0 0 0 5 6v13.5A1.5 1.5 0 0 0 6.5 21h11a1.5 1.5 0 0 0 1.5-1.5V6a1.5 1.5 0 0 0-1.5-1.5H16 M8.5 3h7v3h-7z M8.5 11l1.5 1.5 3-3 M8.5 16.5h7"/>'),
    review: S('<circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.5 4.5 M8.5 11h5"/>'),
    form: S('<path d="M6 3h8.5L19 7.5V21H6z M14.5 3v4.5H19 M9 12.5h3 M9 16h3 M14 12.5h1.5 M14 16h1.5"/>'),
    chart: S('<path d="M4 20h16 M7 16.5V11 M11 16.5V6.5 M15 16.5v-4 M19 16.5V9"/>'),
    pen: S('<path d="M6 3h8.5L19 7.5V12 M14.5 3v4.5H19 M6 3v18h5 M9 12.5h4 M9 16h2 M13.5 21l.6-2.6 5.4-5.4 2 2-5.4 5.4z"/>'),
    onec: S('<rect x="3.5" y="5" width="17" height="12" rx="1.5"/><path d="M8.5 20.5h7 M12 17v3.5 M7.5 9.5h4 M7.5 12.5h6"/>')
  };
  var EXT = '<svg class="ext" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M4.5 2.5h5v5 M9.5 2.5 3 9"/></svg>';
  var today = new Date(); today.setHours(0, 0, 0, 0);
  function dmy(s){ if (!s) return ''; var p = s.split('-'); return p[2] + '.' + p[1] + '.' + p[0]; }
  function tile(c, ic){ return '<span class="itile" style="--c:' + c + '">' + (IC[ic] || IC.folder) + '</span>'; }
  function kb(b){ return b ? (b > 1e6 ? (b / 1e6).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(b / 1e3)) + ' КБ') : ''; }
  // a certificate: valid / ends within 90 days / expired
  function validity(it){
    if (!it.valid_to) return '';
    var d = new Date(it.valid_to + 'T00:00'), days = Math.round((d - today) / 864e5);
    if (days < 0) return '<span class="badge bad">истёк ' + dmy(it.valid_to) + '</span>';
    if (days <= 90) return '<span class="badge soon">до ' + dmy(it.valid_to) + '</span>';
    return '<span class="badge ok">до ' + dmy(it.valid_to) + '</span>';
  }
  function fileLabel(file, bytes){
    return bytes ? esc(file.split('.').pop().toUpperCase()) + ' · ' + kb(bytes) : '';
  }
  function docRow(it, cat){
    var sub = [it.fab ? esc(it.fab) : '', it.obj_t ? esc(it.obj_t) : '', it.number ? '№ ' + esc(it.number) : '', it.date ? 'от ' + dmy(it.date) : '', it.pages ? it.pages + ' стр.' : '', fileLabel(it.file, it.bytes), it.previewBytes ? 'Просмотр PDF · ' + kb(it.previewBytes) : ''].filter(Boolean).join(' · ');
    var pdf = /\\.pdf$/i.test(it.file) ? ' data-pdf="1" data-t="' + esc(it.title) + '" data-m="' + esc(sub.replace(/<[^>]+>/g, '')) + '" data-b="' + (it.bytes || 0) + '" data-back="' + esc(cat.t.split(' ')[0]) + '"' : '';
    return '<a class="irow" href="' + esc(it.file) + '" target="_blank" rel="noopener"' + pdf + '>' + tile(cat.c, cat.i) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(it.title) + '</span>' +
      (sub || it.valid_to ? '<span class="isub">' + sub + (it.valid_to ? ' ' + validity(it) : '') + '</span>' : '') + '</span><span class="ichev"></span></span></a>' + pubAlso(it.pub) + altAlso(it.alt);
  }
  // 28.11.2026 (агент dokumenty2, задача №92): один документ — одна строка; Excel/Word с тем же номером ФАБ — ссылкой под PDF
  function altAlso(A){ return A && A.length ? '<div class="pubalso">Этот же документ: ' + A.map(function(a){ var e = a.file.split('.').pop().toLowerCase(); var v = D.view && D.view[a.file]; return '<a href="' + (v ? '#open=' : '') + esc(a.file) + '"' + (v ? '' : ' download') + '>' + (/^xlsx?$/.test(e) ? 'Excel-таблица' : /^docx?$/.test(e) ? 'Word' : e.toUpperCase()) + (a.bytes ? ' · ' + kb(a.bytes) : '') + '</a>'; }).join(' · ') + '</div>' : ''; }
  // 28.11.2026 (агент dokumenty2, задачи №92, №315): «Архив» — прежние редакции и заменённые документы одним разделом; файлы не удаляются, открываются здесь же
  function oldRow(o){
    var sub = [o.fab ? esc(o.fab) : '', o.date ? 'от ' + dmy(o.date) : '', '<span class="badge bad">не действует</span>'].filter(Boolean).join(' · ');
    var pdf = o.pdf ? ' data-pdf="1" data-t="' + esc(o.t) + '" data-m="Архив · не действует" data-b="0" data-back="Архив"' : '';
    return '<a class="irow" href="' + esc(o.pdf || o.file) + '" target="_blank" rel="noopener"' + pdf + '>' + tile('#8e8e93', 'arch') + '<span class="ic"><span class="ibody"><span class="ititle" style="white-space:normal">' + esc(o.t) + '</span><span class="isub" style="white-space:normal">' + sub + '</span></span><span class="ichev"></span></span></a>' +
      '<div class="pubalso">' + (o.warn ? '<b>' + esc(o.warn) + '</b><br>' : '') + esc(o.why || '') + (o.now ? ' · действует: <a href="' + esc(o.now.h) + '">' + esc(o.now.t) + '</a>' : '') +
      [o.pdf && o.pdf !== o.file ? o.file : ''].concat(o.alt || []).filter(Boolean).map(function(f){ return ' · <a href="' + esc(f) + '" download>файл ' + esc(f.split('.').pop().toUpperCase()) + '</a>'; }).join('') + '</div>';
  }
  function oldView(){
    var T = TT('old'), A = D.old || [], G = {}, h = regsHead(T, 'Прежние редакции и заменённые документы — только для справки. Работать — по действующим: ссылка под каждым.');
    A.forEach(function(o){ (G[o.was] = G[o.was] || []).push(o); });
    Object.keys(G).forEach(function(g){ h += '<p class="ihdr">' + esc(g) + ' · ' + G[g].length + '</p><div class="igroup">' + G[g].map(oldRow).join('') + '</div>'; });
    if (!A.length) h += '<p class="empty">Пока пусто.</p>';
    V.innerHTML = h;
  }
  // 30.10.2026, владелец: «На сайте есть дубли документов, зачем!?» — копия документа на fabrikant.su второй строкой не показывается:
  // под внутренним документом — «есть на fabrikant.su» и ссылка на копию сайта (открывается на портале, если хостинг её скачал), замечания — на сверке
  var PUBREL = {same: 'тот же файл', like: 'тот же документ', old: 'старая редакция'};
  function pubA(u, t){ var l = D.loc && D.loc[u]; return l ? 'href="' + esc(l) + '" data-pdf data-t="' + esc(t || '') + '" data-m="копия документа с сайта компании"' : 'href="' + esc(u) + '" target="_blank" rel="noopener"'; }
  function pubLinks(P){
    return P.map(function(p){ return '<a ' + pubA(p.u, p.t) + '>' + esc(p.t) + '</a>' + (p.sz ? ' · ' + esc(p.sz) : ''); }).join('; ') +
      ' — ' + esc(PUBREL[P[0].rel] || PUBREL.same) + (P.some(function(p){ return p.n; }) ? ' · <a href="#pub">замечания по сверке: ' + P.reduce(function(s, p){ return s + (p.n || 0); }, 0) + '</a>' : '');
  }
  function pubAlso(P){ return P && P.length ? '<div class="pubalso"><span class="badge new">есть на fabrikant.su</span> ' + pubLinks(P) + '</div>' : ''; }
  function linkRow(l){
    var host = new URL(l.url, document.baseURI).hostname.toLowerCase();
    var provider = host === 'cloud.mail.ru' ? 'Облако Mail' :
      (host === 'drive.google.com' || host === 'docs.google.com' ? 'Google Диск' : host);

    return '<a class="irow" href="' + esc(l.url) + '" target="_blank" rel="noopener">' + tile('#34a853', host === 'drive.google.com' ? 'drive' : 'folder') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(l.title) + '</span>' +
      '<span class="isub">Открыть во внешнем сервисе · ' + esc(provider) + '</span></span>' + EXT + '</span></a>';
  }
  function count(k){ return D.items.filter(function(i){ return i.cat === k; }).length; }
  function howRows(){ return how().replace(/^<p class="ihdr">[^<]*<\\/p><div class="igroup howto">/, '').replace(/<\\/div>$/, ''); }
  function how(){
    return '<p class="ihdr">Как добавить документ</p><div class="igroup howto">' +
      '<div class="irow static">' + tile('#007aff', 'mail') + '<span class="ic"><span class="ibody"><span class="ititle">Письмом</span><span class="isub">На user1@example.org с темой «Фабрика: документ», файл во вложении. В тексте — раздел и срок действия, если есть.</span></span></span></div>' +
      '<div class="irow static">' + tile('#8e8e93', 'gear') + '<span class="ic"><span class="ibody"><span class="ititle">В «Управлении»</span><span class="isub">Для администраторов: «Ещё» → «Управление» → «Загрузить документ».</span></span></span></div></div>';
  }
  // 27.10.2026, пользователь: «документы с сайта fabrikant.su разложи по меню, уже существующему» — каждый документ в своём разделе
  var PUBMAP = { certs: ['certs'], catalogs: ['catalogs'], other: ['warranty', 'policy'], forms: ['claims'], tpl: ['agreements', 'edo'] };
  function pubDocs(k){ return D.pub && PUBMAP[k] ? D.pub.docs.filter(function(d){ return PUBMAP[k].indexOf(d.cat) >= 0 && !d.replaced && !d.same; }) : []; }   // заменённые (27.10: заключение 2023 → выписки ГИСП) и копии внутренних (30.10: d.same) — только на странице сверки
  function pubN(k){ return D.regs || ['forms', 'tpl'].indexOf(k) < 0 ? pubDocs(k).length : 0; }
  function pubSt(d){ if (!d.valid_until) return ''; var v = String(d.valid_until), t = new Date((v.length === 4 ? v + '-12-31' : v.length === 7 ? v + '-28' : v) + 'T00:00'); var days = (t - today) / 864e5;
    return days < 0 ? '<span class="badge bad">истёк ~' + esc(v.split('-').reverse().join('.')) + '</span>' : days <= 180 ? '<span class="badge soon">до ' + esc(v.split('-').reverse().join('.')) + '</span>' : '<span class="badge ok">до ' + esc(v.split('-').reverse().join('.')) + '</span>'; }
  function pubRow(d, color, icon){
    var sub = [d.size || '', d.date ? esc(d.date) : ''].filter(Boolean).join(' · ');
    return '<a class="irow" ' + pubA(d.url, d.title) + '>' + tile(color, icon) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(d.title) + '</span>' +
      '<span class="isub">' + sub + ' ' + pubSt(d) + (d.summary ? '<br>' + esc(d.summary) : '') + '</span></span>' + EXT + '</span></a>' +
      (d.issues && d.issues.length ? '<details class="pubis"><summary>Замечания: ' + d.issues.length + (d.to ? ' · кому: ' + esc(d.to) + (d.tost ? ' · ' + esc(d.tost) : '') : '') + '</summary><ul>' + d.issues.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></details>' : '');
  }
  function pubBlock(k, color, icon){
    var ds = pubDocs(k), edo = PUBMAP[k] && PUBMAP[k].indexOf('edo') >= 0 && D.pub && D.pub.edo;   // идентификаторы ЭДО остаются, даже если шаблоны ЭДО — копии внутренних (30.10)
    if (!ds.length && !edo) return '';
    return '<p class="ihdr">С сайта компании — fabrikant.su</p><div class="igroup">' + ds.map(function(d){ return pubRow(d, color, icon); }).join('') +
      (edo ? '<div class="rnote"><b>Идентификаторы ЭДО (оператор «Тензор», Saby)</b>' + D.pub.edo.map(function(e){ return '<div>' + esc(e[0]) + ', ИНН ' + esc(e[1]) + ': <span style="font-family:var(--f-mono,monospace)">' + esc(e[2]) + '</span></div>'; }).join('') + '</div>' : '') +
      '</div><p class="ifoot">Копии файлов с сайта компании открываются на портале (пока копии нет — с fabrikant.su). Замечания по ним — «Работа отделов» → «Реестр и замечания» → «Сверка документов fabrikant.su».</p>';
  }
  // 28.10.2026, пользователь: «пунктов из почты кого-то быть не должно — все документы разложены по типам»; «третий клик у всех подобный вид».
  // Документы → тип → документ (3 клика). Каждый тип — свой заголовок: на хабе раздела он становится плиткой.
  var TYPES = [
    {k: 'dog', t: 'Договоры', c: '#5856d6', i: 'rules', x: 'Типовые договоры по юрлицам, соглашения, ЭДО'},
    {k: 'hr', t: 'Кадры: порядок, вакансии, программы', c: '#34c759', i: 'docs', x: 'Порядок табеля учёта рабочего времени, вакансии, «Приведи друга»'},   // 11.11.2026, группа «Кадры»
    // 29.11.2026 (агент pochta): + карточка ООО «Промкомплектсервис» (письмо Сотрудник8 К. В. 28.11)
    {k: 'cards', t: 'Карточки предприятий', c: '#5ac8fa', i: 'form', x: 'Реквизиты ЗАО «Жилпромсервис», ООО «Фабрика торговых систем» и ООО «Промкомплектсервис» — Word, просмотр PDF'},
    // 28.11.2026, задача № 409: свидетельство на товарный знак — отдельный тип «Правовые и регистрационные»
    {k: 'legal', t: 'Правовые и регистрационные документы', c: '#5856d6', i: 'cert', x: 'Товарные знаки, свидетельства о регистрации — со сроком действия'},
    {k: 'memo', t: 'Служебные записки', c: '#ff9500', i: 'form', x: 'Бланки служебных записок — Word, просмотр PDF'},   // 12.11.2026, Сотрудник8 К. В.: записки на возврат   // 11.11.2026, Сотрудник8 К. В.
    {k: 'regs', t: 'Регламенты и инструкции', c: '#5856d6', i: 'rules', x: 'По шагам работы — вместе с инструкциями по 1С; бланки шага — ссылкой'},
    {k: 'forms', t: 'Бланки, формы и шаблоны', c: '#34c759', i: 'form', x: 'Распечатать или заполнить в Word и Excel; фирменный бланк и логотип'},
    {k: 'prices', t: 'Прайс-листы и акции', c: '#ff9500', i: 'price', x: 'Действующий прайс, дополнения к нему и акции'},
    {k: 'kp', t: 'Коммерческие предложения', c: '#af52de', i: 'docs', x: 'Предложения клиентам — новые сверху'},
    {k: 'catalogs', t: 'Каталоги и презентации', c: '#007aff', i: 'book', x: 'Каталоги продукции и презентации компании'},
    {k: 'certs', t: 'Сертификаты и декларации', c: '#34c759', i: 'cert', x: 'Сертификаты, декларации, заключения — со сроком действия'},
    {k: 'recl', t: 'Рекламации', c: '#ff3b30', i: 'review', x: 'Документы по рекламациям и бланки претензий'},
    {k: 'other', t: 'Гарантия, политики и прочее', c: '#8e8e93', i: 'folder', x: 'Гарантийные условия, эксплуатация, политики'},
    {k: 'econ', t: 'Цены и мощность', c: '#af52de', i: 'chart', x: 'Цены материалов, оснастка ГКИ, план объектов'},
    {k: 'reports', t: 'Отчёты и сводки', c: '#5ac8fa', i: 'chart', x: 'Буфер заказов, клиенты, ассортимент, отчёты'},
    // 19.11.2026, Т. В.: системная информация из почты 1c@ — робот собирает сам (mail_reg.py, prot_mail.py)
    {k: 'maxrep', t: 'Отчёты из групп MAX', c: '#007aff', i: 'chart', x: 'Визиты клиентов, машины, поставки, отсутствующие, деньги UZ, объекты'},
    {k: 'omtsreg', t: 'Реестр заявок ОМТС', c: '#9a5a00', i: 'chart', x: 'Отчество39 рассылка 1С — файлы по дням'},
    {k: 'protocols', t: 'Протоколы переговоров с поставщиками', c: '#9a5a00', i: 'form', x: 'Цены, условия поставки, разногласия — из почты ОМТС'},
    {k: 'opexp', t: 'Расходы офисов продаж', c: '#ff9500', i: 'price', x: 'Счета, акты, аренда, грузчики, ГСМ — по офисам'},
    {k: 'export', t: 'Экспорт: Узбекистан и Казахстан', c: '#30b0c7', i: 'folder', x: 'Перевозка, грузчики, оплаты, документы'},
    {k: 'mdog', t: 'Договоры из почты', c: '#5856d6', i: 'rules', x: 'Договоры аренды и поставки, присланные на 1c@'},
    {k: 'memo_q', t: 'Служебки: качество, производство, поставки', c: '#ff3b30', i: 'form', x: 'Только по качеству, производству и поставкам'},
    {k: 'dwg', t: 'Чертежи', c: '#30b0c7', i: 'docs', href: 'docs.html', x: 'Листы проектной и исполнительной документации'},
    {k: 'site', t: 'Документы площадки', c: '#a2845e', i: 'arch', href: 'archive.html', x: 'Проекты, съёмка, ГПЗУ, разрешения, схема камер'},
    {k: 'old', t: 'Архив: прежние редакции', c: '#8e8e93', i: 'arch', x: 'Старые редакции и заменённые документы — для справки; действующие — в своих разделах'}   // 28.11.2026 (агент dokumenty2, №315)
  ];
  function TT(k){ return TYPES.filter(function(x){ return x.k === k; })[0]; }
  function mk(k){ return MAIL && MAIL.kinds.filter(function(x){ return x.k === k; })[0]; }
  function pubDocsC(cats){ return D.pub ? D.pub.docs.filter(function(d){ return cats.indexOf(d.cat) >= 0 && !d.replaced && !d.same; }) : []; }
  function typeN(k){
    var a = 0, K;
    if (k === 'dog') return (D.dog ? D.dog.items.length : 0) + pubDocsC(['agreements', 'edo']).length;
    if (k === 'regs') return intCount('regs');
    if (k === 'forms') return (D.regs ? D.regs.docs.filter(function(r){ return CUR(r) && isForm(r); }).length : 0) + count('brand');   // 30.10: чек-листы и памятки с шаблоном — в «Регламентах»
    if (k === 'prices') { a = count('prices'); if (!a && MAIL) ['price', 'promo'].forEach(function(q){ K = mk(q); if (K) a += K.cnt || 0; }); return a; }
    if (k === 'kp') { K = mk('kp'); return K ? K.cnt : ''; }
    if (k === 'recl') { K = mk('recl'); return (K ? K.cnt : 0) + pubDocsC(['claims']).length; }
    if (k === 'catalogs' || k === 'certs') return count(k) + pubDocsC([k]).length;
    if (k === 'other') return count('other') + pubDocsC(['warranty', 'policy']).length;
    if (k === 'econ') return intCount('econ');
    if (k === 'reports') { a = count('reports'); ['buf', 'cls', 'assort'].forEach(function(q){ K = mk(q); if (K) a += K.cnt || 0; }); return a; }
    if (k === 'dwg') return D.docs || '';
    if (k === 'site') return D.arch || '';
    if (k === 'old') return (D.old || []).length || '';
    if (k === 'maxrep') return MXR ? (MXR.visits || []).length + (MXR.out || []).length + (MXR.inbound || []).length + (MXR.supply || []).length : '';
    if (mregItems(k).length) return count(k) + mregItems(k).length;
    return count(k);
  }
  // 30.10.2026, пользователь: «Документы — давай уже сам часть приводи в порядок»: версии ИИ-ассистента (fix/reissue → library/reissue), каждая ждёт проверки исполнителя
  function aiSt(i){ var a = i.ai; if (!a) return '';
    if (a.done) return '🤖 версия ИИ — ' + (a.type === 'оригинал/скан' ? 'нужен оригинал или скан 300 dpi' : a.type === 'приказ/реквизиты' ? 'проверить и указать дату/реквизиты' : 'проверить');
    return a.type === 'приказ/реквизиты' ? '⏳ нужны № и дата приказа' : a.type === 'макет' ? '⏳ правка макета' : a.type === 'оригинал/скан' ? '⏳ нужен оригинал или скан 300 dpi' : ''; }
  function aiBlock(i){ var a = i.ai; if (!a || (!a.done && !a.need)) return '';
    var lk = (a.files || []).map(function(f){ var ext = (f.split('.').pop() || '').toLowerCase(), lbl = ext === 'pdf' ? 'PDF' : /^docx?$/.test(ext) ? 'Word' : /^xlsx?$/.test(ext) ? 'Excel' : ext;
      return ext === 'pdf' ? '<a href="' + esc(f) + '" target="_blank" rel="noopener" data-pdf="1" data-t="' + esc(i.title) + '" data-m="версия ИИ-ассистента от ' + dmy(a.date) + '" data-b="0" data-back="Перевыпуск">' + lbl + '</a>' : '<a href="' + esc(f) + '" download>' + lbl + '</a>'; }).join(' · ');
    return '<div style="margin-top:8px;padding:8px 10px;border-radius:10px;background:rgba(120,120,128,.12)"><div><b>' + (a.done ? '🤖 Версия ИИ-ассистента' : '🤖 ИИ-ассистент') + (a.date ? ' · ' + dmy(a.date) : '') + ':</b> ' + esc(a.quality) + '</div>' +
      (lk ? '<div><b>Файлы:</b> ' + lk + '</div>' : a.pending ? '<div><b>Файлы:</b> распознанный PDF готов, появится здесь 30.10 во второй половине дня</div>' : '') +
      (a.need ? '<div><b>Что нужно от исполнителя:</b> ' + esc(a.q && a.q.length ? a.need.split(': ')[0] : a.need) + '</div>' : '') +
      (a.q && a.q.length ? '<div><b>Вопросы:</b><ul style="margin:4px 0 0 18px;padding:0">' + a.q.map(function(q){ return '<li>' + esc(q) + '</li>'; }).join('') + '</ul></div>' : '') + '</div>'; }
  // 01.11.2026, пользователь: «Утвердить график» — сроки по пунктам и ответ исполнителя (fabrika/tools/reissue_plan.py → plan)
  var PA = {'ответила': 'согласован', 'согласен': 'согласован', 'сдвиг': 'сдвиг — после приказов', 'не ответил': 'ответа нет'};
  function reissueView(){
    var R = D.reissue, done = R.items.filter(function(i){ return i.status === 'done'; }).length, pct = Math.round(done / Math.max(1, R.items.length) * 100);
    var h = '<a class="back" href="#">Документы</a><h1>Перевыпуск документов</h1><p class="lead">Копии, сканы и фото документов перевыпускаются в PDF с текстовым слоем в едином фирменном стиле. Журнал замечаний от ' + dmy(R.asof) + ', срок — ' + dmy(R.deadline) + ' (10 рабочих дней), контроль каждые 2 рабочих дня: ' + R.checks.map(dmy).join(', ') + '.' + (R.plan_ok ? ' График сроков утверждён ' + dmy(R.plan_ok) + '.' : '') + '</p>';
    var aiN = R.ai_done || 0, aiP = Math.round(aiN / Math.max(1, R.items.length) * 100);
    h += '<div class="igroup"><div class="hero"><div class="hnum">' + pct + '<small>%</small></div><div class="hsub">закрыто ' + done + ' из ' + R.items.length + ' замечаний · исполнителей ' + R.by_owner.length + (aiN ? '<br>🤖 ИИ-ассистент подготовил новые версии: ' + aiN + ' из ' + R.items.length + ' (' + aiP + '%) — ждут проверки исполнителей' : '') + '</div></div><div class="rbw" style="margin:0 16px 14px"><i class="rbar ok" style="width:' + Math.max(1, pct) + '%"></i></div>' + (aiN ? '<div class="rbw" style="margin:0 16px 14px"><i class="rbar" style="width:' + Math.max(1, aiP) + '%"></i></div>' : '') + '</div>';
    h += '<p class="ihdr">По исполнителям</p><div class="igroup">' + R.by_owner.map(function(o){
      var p = Math.round((o.done || 0) / Math.max(1, o.n) * 100);
      return '<a class="irow" href="#reissue-' + encodeURIComponent(o.mail || o.owner_short) + '">' + tile(p >= 100 ? '#34c759' : p > 0 ? '#ff9500' : '#ff3b30', 'review') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(o.owner_short) + ' · ' + esc(o.dep) + '</span><span class="isub">замечаний ' + o.n + (o.ai ? ' · 🤖 ИИ подготовил ' + o.ai : '') + ' · закрыто ' + (o.done || 0) + (o.plan_ans ? ' · срок: ' + esc(PA[o.plan_ans] || o.plan_ans) : '') + '</span><div class="rbw"><i class="rbar ' + (p >= 100 ? 'ok' : '') + '" style="width:' + Math.max(1, p) + '%"></i></div></span><span class="ival">' + p + '%</span><span class="ichev"></span></span></a>'; }).join('') +
      '</div><p class="ifoot">Замечание закрывается, когда исполнитель проверил новую версию (или прислал свою ответом на письмо на user1@example.org) и документ заменён на портале. Версии ИИ-ассистента — проекты: текст и числа не менялись, их нужно проверить.</p>';
    h += '<p class="ihdr">Замечания · ' + R.items.length + '</p><div class="igroup">' + R.items.map(function(i){
      return '<details class="rep" id="z-' + esc(i.id) + '"><summary><b>' + esc(i.id) + ' · ' + esc(i.title) + '</b><span>' + esc(i.owner_short) + ' · ' + esc((i.types || []).join(', ')) + ' · ' + (i.status === 'done' ? '✅ закрыто' : i.status === 'in_work' ? '🛠 в работе' : (aiSt(i) || 'выдано ' + dmy(i.issued))) + '</span></summary>' +
        '<div class="cpl"><div><b>Где:</b> ' + esc(i.section) + '</div><div><b>Что не так:</b> ' + esc(i.what) + '</div><div><b>Требуется:</b> ' + esc(i.required) + '</div><div><b>Ответственный:</b> ' + esc(i.owner) + ' — ' + esc(i.owner_role || '') + ', ' + esc(i.dep) + '</div><div><b>Срок:</b> ' + dmy(i.deadline) + '</div>' + (i.plan ? '<div><b>График (утв. 01.11):</b> ' + esc(i.plan.srok === '—' ? 'срок не назван' : i.plan.srok) + ' · контроль ' + esc(i.plan.cp) + ' · ' + esc(PA[i.plan.ans] || i.plan.ans) + (i.plan.note ? '<br><span style="opacity:.75">' + esc(i.plan.note) + '</span>' : '') + '</div>' : '') + aiBlock(i) + '</div></details>'; }).join('') + '</div>';
    V.innerHTML = h;
    var m = /^#reissue-(.+)$/.exec(location.hash); if (m) { var who = decodeURIComponent(m[1]); [].forEach.call(V.querySelectorAll('details.rep'), function(d){ var it = R.items.filter(function(i){ return 'z-' + i.id === d.id; })[0]; if (it && (it.owner_mail || it.owner_short) !== who) d.style.display = 'none'; }); }
  }
  function main(){
    // 02.11.2026, Т. В.: число документов — в заголовке раздела (сумма по типам, как в карточке «Документов»)
    var tot = 0; TYPES.forEach(function(c){ var v = c.k === 'old' ? NaN : parseInt(typeN(c.k), 10); if (!isNaN(v)) tot += v; });   // архив — не в счёт действующих
    // 08.12.2026: без «· итог» в заголовке — карточка раздела считает картотеку, а итог складывал и реестры (154 против 252 — «логики 0»)
    var h = '<h1>Документы</h1>';
    if (D.reissue && D.reissue.items && D.reissue.items.length) { var dn = D.reissue.items.filter(function(i){ return i.status === 'done'; }).length;
      h += '<p class="ihdr">Перевыпуск документов</p><div class="igroup"><a class="irow" href="#reissue">' + tile('#ff3b30', 'review') + '<span class="ic"><span class="ibody"><span class="ititle">Единый фирменный стиль — журнал замечаний</span><span class="isub">' + D.reissue.items.length + ' замечаний · ' + D.reissue.by_owner.length + ' исполнителей · срок ' + dmy(D.reissue.deadline) + (D.reissue.ai_done ? ' · 🤖 ИИ подготовил ' + D.reissue.ai_done : '') + '</span></span><span class="ival">' + Math.round(dn / D.reissue.items.length * 100) + '%</span><span class="ichev"></span></span></a></div>'; }
    TYPES.forEach(function(c){
      var v = typeN(c.k), soon = '';
      if (c.k === 'certs' || c.k === 'legal') { var bad = D.items.filter(function(i){ return i.cat === c.k && i.valid_to && (new Date(i.valid_to + 'T00:00') - today) / 864e5 <= 90; }).length; if (bad) soon = '<span style="color:#ff3b30">истекают: ' + bad + '</span> · '; }
      h += '<p class="ihdr">' + esc(c.t) + '</p><div class="igroup"><a class="irow" href="' + (c.href || '#' + c.k) + '">' + tile(c.c, c.i) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(c.t) + '</span><span class="isub">' + soon + esc(c.x) + '</span></span><span class="ival">' + (v === '' || v == null ? '' : v) + '</span><span class="ichev"></span></span></a></div>';
    });
    h += '<p class="ihdr">Служебное</p><div class="igroup">' +
      (D.regs ? '<a class="irow" href="#regs-review">' + tile('#ff3b30', 'review') + '<span class="ic"><span class="ibody"><span class="ititle">Реестр и замечания</span><span class="isub">Убранные дубли, противоречия, вопросы руководителю</span></span><span class="ival">' + intCount('regs-review') + '</span><span class="ichev"></span></span></a>' : '') +
      howRows() + '</div>';
    V.innerHTML = h;
  }
  function cleanSubj(s){ return String(s || '').replace(/^\\s*((re|fwd?|fw|ответ|пересл\\.?)\\s*(\\[\\d+\\])?\\s*:\\s*)+/i, '').trim() || '(без темы)'; }
  // 02.11.2026, ночное задание пользователя: «убрать … ссылки что это прислано с моей почты» — у документа показывается автор (Сотрудник35 И. О.
  //   по справочнику), а не почтовый адрес; адрес владельца, строки пересылки и сопроводительный текст письма ему — не выводятся
  var OWN_RX = /(user14@example\\.org|user15@example\\.org|user16@example\\.org)/i;
  function who2(e){ return OWN_RX.test(String(e || '')) ? '' : ((D.mbx && D.mbx[e]) || ''); }
  function cleanX(x){ return String(x || '').split('\\n').filter(function(l){ return !(OWN_RX.test(l) && /(^|\\s)(от|from|кому|to|отправлено|sent)(\\s|:)|пересыл|forward|wrote|пишет|написал/i.test(l)); }).join('\\n').trim(); }
  function offTxt(s){   // предложения без «почты itm@»; инициалы («Т. В.») — не конец предложения
    return String(s || '').replace(/(\\S+)\\.\\s+(?=[А-ЯЁA-Z][а-яёa-z])/g, function(m, w){ return /^[А-ЯЁA-Z]$/.test(w) ? m : w + '.\\u0001'; }).split('\\u0001')
      .filter(function(x){ return x.trim() && !/почт|itm@|ящик/i.test(x); }).join(' ').trim().replace(/\\.$/, ''); }
  function mailBody(x){
    var tb = (x.f || []).filter(function(f){ return f.hdr && f.rows && f.rows.length; })[0];
    return ((x.f || []).length ? '<div class="mfiles" style="padding-top:10px">' + x.f.map(fileBtn).join('') + '</div>' : '') +
      (cleanX(x.x) ? '<div class="mtext">' + esc(cleanX(x.x)) + '</div>' : '') +
      (tb ? '<div class="mtbl"><table><thead><tr>' + tb.hdr.map(function(c){ return '<th>' + esc(c) + '</th>'; }).join('') + '</tr></thead><tbody>' + tb.rows.slice(0, 60).map(function(r){ return '<tr>' + r.map(function(c){ return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div><p class="ifoot" style="margin:4px 12px 8px">«' + esc(tb.n) + '» — ' + (tb.nr || tb.rows.length) + ' строк' + ((tb.nr || 0) > 60 ? ', показаны первые 60' : '') + '.</p>' : '');
  }
  function mailCard(x, T, open){
    var nf = (x.f || []).filter(function(f){ return f.id; }).length;
    var sub = [dmy(String(x.t || '').slice(0, 10)), who2(x.fr), nf ? (nf + ' ' + pl(nf, 'файл', 'файла', 'файлов')) : ''].filter(Boolean).join(' · ');
    return '<details class="rg"' + (open ? ' open' : '') + '><summary class="irow">' + tile(T.c, T.i) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(cleanSubj(x.s)) + '</span><span class="isub">' + esc(sub) + '</span></span><span class="ichev"></span></span></summary>' +
      '<div class="idetail">' + mailBody(x) + '</div></details>';
  }
  var MONN = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'];
  function byMonth(list, T){
    var g = {}, ks = [];
    list.forEach(function(x){ var m = String(x.t || '').slice(0, 7) || '—'; if (!g[m]) { g[m] = []; ks.push(m); } g[m].push(x); });
    return ks.map(function(m){ return '<p class="ihdr">' + (m.length === 7 ? MONN[+m.slice(5) - 1] + ' ' + m.slice(0, 4) : 'Без даты') + ' · ' + g[m].length + '</p><div class="igroup">' + g[m].map(function(x){ return mailCard(x, T, false); }).join('') + '</div>'; }).join('');
  }
  function dogView(T){
    var h = regsHead(T, 'Работать только по типовым формам юриста; изменения — протоколом разногласий (инструкция И-КО-05). Ниже — формы по юрлицам и опубликованные соглашения.');
    h += dogBlock() + pubBlock('tpl', T.c, T.i);
    V.innerHTML = h;
  }
  function tplRows(r){
    return r.tpl.map(function(t){
      var body = tile(t.fmt === 'Word' ? '#007aff' : '#34c759', 'pen') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(r.title) + '</span><span class="isub">' + esc(rKind(r) + ' · ' + t.fmt + ', ' + kb(t.bytes)) + '</span></span><span class="ichev"></span></span>';
      return HAS_CLAUDE ? '<a class="irow" href="#tpl" data-tpl="' + esc(t.file) + '" data-dl="' + esc(t.dl) + '">' + body + '</a>' : '<a class="irow" href="' + esc(t.file) + '" download="' + esc(t.dl) + '">' + body + '</a>';
    }).join('');
  }
  function formsView(T){
    var R = D.regs, h = regsHead(T, 'Бланки в фирменном стиле: PDF — распечатать и заполнить от руки, Word и Excel — в карточке бланка, заполнить на компьютере. По шагам работы, фирменный бланк и логотип — внизу.');
    R.procs.forEach(function(p){
      // 29.10.2026 (Сотрудник8, задача №23: «убрать задвоенные формы»): форма — одной строкой, Word/Excel — внутри карточки.
      // 30.10.2026 (владелец: «дубли документов, зачем!?»): чек-листы и памятки с шаблоном живут в «Регламентах» (их Word/Excel — в карточке там), здесь — ссылкой
      var fx = R.docs.filter(function(r){ return CUR(r) && isForm(r) && r.topic === p.t; }), tx = R.docs.filter(function(r){ return CUR(r) && r.tpl && !isForm(r) && r.topic === p.t; });
      if (!fx.length && !tx.length) return;
      h += '<p class="ihdr">' + esc(p.t) + '</p>' + (fx.length ? '<div class="igroup">' + fx.map(function(r){ return rCard(r, {c: T.c, i: T.i}); }).join('') + '</div>' : '') +
        (tx.length ? '<p class="ifoot">С шаблоном для заполнения — в «Регламентах и инструкциях», в карточке документа: ' + goList(tx) + '.</p>' : '');
    });
    var br = D.items.filter(function(i){ return i.cat === 'brand'; });
    if (br.length) h += '<p class="ihdr">Фирменный бланк и логотип</p><div class="igroup">' + br.map(function(i){ return docRow(i, {t: 'Бланки', c: '#ff2d55', i: 'form'}); }).join('') + '</div>';
    V.innerHTML = h;
  }
  function reportsView(T){
    var h = regsHead(T, 'Сводки по заказам, клиентам и ассортименту и отчёты компании — новые сверху.');
    ['buf', 'cls', 'assort'].forEach(function(q){
      var K = mk(q); if (!K || !K.list.length) return;
      h += '<p class="ihdr">' + esc(K.n) + ' · ' + K.cnt + '</p><div class="igroup">' + K.list.slice(0, 8).map(function(x){ return mailCard(x, T, false); }).join('') +
        (K.list.length > 8 ? '<a class="irow" href="#mail-' + q + '"><span class="ic"><span class="ibody"><span class="ititle">Все · ' + K.cnt + '</span></span><span class="ichev"></span></span></a>' : '') + '</div>';
    });
    var its = D.items.filter(function(i){ return i.cat === 'reports'; });
    if (its.length) h += '<p class="ihdr">Отчёты</p><div class="igroup">' + its.map(function(i){ return docRow(i, T); }).join('') + '</div>';
    if (h.indexOf('class="igroup"') < 0) h += '<p class="empty">' + (MAIL ? 'Пока нет документов.' : 'Загружается…') + '</p>';
    V.innerHTML = h;
  }
  function pub(){
    var P = D.pub, G = [['catalogs', 'Каталог', '#007aff', 'book'], ['agreements', 'Договоры и соглашения', '#5856d6', 'rules'], ['edo', 'Электронный документооборот', '#00c7be', 'form'],
      ['claims', 'Рекламации', '#ff9500', 'review'], ['certs', 'Сертификаты, декларации, заключения', '#34c759', 'cert'], ['warranty', 'Гарантия и эксплуатация', '#af52de', 'rules'], ['policy', 'Политики сайта', '#8e8e93', 'folder']];
    var st = function(d){ if (!d.valid_until) return ''; var v = String(d.valid_until), t = new Date((v.length === 4 ? v + '-12-31' : v.length === 7 ? v + '-28' : v) + 'T00:00'); var days = (t - today) / 864e5;
      return days < 0 ? '<span class="badge bad">истёк ~' + esc(v.split('-').reverse().join('.')) + '</span>' : days <= 180 ? '<span class="badge soon">до ' + esc(v.split('-').reverse().join('.')) + '</span>' : '<span class="badge ok">до ' + esc(v.split('-').reverse().join('.')) + '</span>'; };
    var h = '<a class="back" href="' + (D.regs ? '#regs-review' : '#') + '">' + (D.regs ? 'Реестр' : 'Документы') + '</a><h1>Сверка документов fabrikant.su</h1>' +
      '<p class="ifoot" style="margin-top:6px">Документы раздела «Документация» сайта компании fabrikant.su; копии открываются на портале. Сверка — ' + dmy(P.checked) + '.</p>' +
      '<p class="ihdr">Главное по сверке</p><div class="igroup"><div class="rnote">' + P.main.map(function(x){ return '<div style="padding:4px 0">• ' + esc(x) + '</div>'; }).join('') + '</div></div>';
    G.forEach(function(g){
      var ds = P.docs.filter(function(d){ return d.cat === g[0]; }); if (!ds.length) return;
      h += '<p class="ihdr">' + esc(g[1]) + '</p><div class="igroup">' + ds.map(function(d){
        var sub = [d.size || '', d.date ? esc(d.date) : ''].filter(Boolean).join(' · ');
        return '<a class="irow" href="' + esc(d.url) + '" target="_blank" rel="noopener">' + tile(g[2], g[3]) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(d.title) + '</span>' +
          '<span class="isub">' + sub + ' ' + (d.replaced ? '<span class="badge ok">заменён ' + dmy(d.replaced.date) + '</span>' : st(d)) + (d.replaced ? '<br>Вместо него: ' + esc(d.replaced.by) : '') +
          (d.same ? '<br><b>На портале — одной строкой:</b> «' + esc(d.same.t) + '», раздел «' + esc(d.same.s) + '» (' + esc(PUBREL[d.same.rel] || PUBREL.same) + ')' : '') + (d.summary ? '<br>' + esc(d.summary) : '') + '</span></span>' + EXT + '</span></a>' +
          (d.issues && d.issues.length ? '<details class="pubis"><summary>Замечания: ' + d.issues.length + (d.to ? ' · кому: ' + esc(d.to) + (d.tost ? ' · ' + esc(d.tost) : '') : '') + '</summary><ul>' + d.issues.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></details>' : '');
      }).join('') + (g[0] === 'edo' && P.edo ? '<div class="rnote"><b>Идентификаторы ЭДО (оператор «Тензор», Saby)</b>' + P.edo.map(function(e){ return '<div>' + esc(e[0]) + ', ИНН ' + esc(e[1]) + ': <span style="font-family:var(--f-mono,monospace)">' + esc(e[2]) + '</span></div>'; }).join('') + '</div>' : '') + '</div>';
    });
    V.innerHTML = h + '<p class="ifoot">Полный разбор с вопросами юристу, ОТК и коммерческому отделу — у администратора (сверка 26.10.2026).</p>';
  }
  // 28.10.2026: письма и файлы из почты itm@ по темам поручений (рекламации, прайс-листы, акции, КП, буфер заказов, ассортимент) — st/docs.bin, файлы — st/f/<id>.bin
  var MAIL = null, MAILC = {recl: '#ff3b30', price: '#ff9500', promo: '#ff2d55', kp: '#5856d6', buf: '#34c759', cls: '#00c7be', assort: '#007aff'};
  function fileBtn(f){ return f.id ? '<a class="mfile" href="#" data-fid="' + esc(f.id) + '" data-fn="' + esc(f.n) + '">' + esc(f.n) + (f.sz ? ' <span>' + (f.sz > 1048576 ? (f.sz / 1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(f.sz / 1024)) + ' КБ') + '</span>' : '') + '</a>' : '<span class="mfile off">' + esc(f.n) + '</span>'; }
  function mailItem(x, open){
    var tb = (x.f || []).filter(function(f){ return f.hdr && f.rows && f.rows.length; })[0];
    return '<details class="mrow"' + (open ? ' open' : '') + '><summary><b>' + dmy(String(x.t || '').slice(0, 10)) + '</b> ' + esc(x.s || '(без темы)') + '<span>' + esc(x.fr || '') + '</span></summary>' +
      ((x.f || []).length ? '<div class="mfiles">' + x.f.map(fileBtn).join('') + '</div>' : '') +
      (cleanX(x.x) ? '<div class="mtext">' + esc(cleanX(x.x)) + '</div>' : '') +
      (tb ? '<div class="mtbl"><table><thead><tr>' + tb.hdr.map(function(c){ return '<th>' + esc(c) + '</th>'; }).join('') + '</tr></thead><tbody>' + tb.rows.slice(0, 60).map(function(r){ return '<tr>' + r.map(function(c){ return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div><p class="ifoot" style="margin:4px 12px 8px">«' + esc(tb.n) + '» — ' + (tb.nr || tb.rows.length) + ' строк' + ((tb.nr || 0) > 60 ? ', показаны первые 60' : '') + '.</p>' : '') + '</details>'; }
  // 28.10.2026, пользователь: «актуальные документы, остальные убери; один и тот же документ — один раз, если только не разный формат»
  function who(e){ return (D.mbx && D.mbx[e]) ? D.mbx[e] + ' · ' + e : (e || ''); }
  var ROLEC = {main: '#34c759', add: '#ff9500', sep: '#007aff'};
  function actItem(x){
    var tb = (x.f || []).filter(function(f){ return f.hdr && f.rows && f.rows.length; })[0], c = x.cmp;
    var fw = '';   // 02.11.2026: «Пересылалось N раз: даты и адреса» не показываем — документ и так один раз
    var nf = function(v){ return String(v).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ' '); };
    var cm = c ? '<div class="rnote" style="margin:0 16px 10px"><b>Сравнение с действующим прайсом от ' + dmy(c.main) + '.</b> ' + (c.n - c.in ? 'Сотрудник2 позиций, которых в прайсе нет: ' + (c.n - c.in) + '. ' : '') +
      (c.in ? 'Есть в прайсе: ' + c.in + (c.same < c.in ? ', цена другая — ' + (c.in - c.same) : ', цены совпадают') + '. ' : '') + (c.n - c.same ? 'Документ не дублирует прайс — изменения нужно внести в 1С и в прайс.' : 'Всё уже есть в прайсе.') + '</div>' +
      ((c.items || []).length ? '<div class="mtbl"><table><thead><tr><th>Позиция</th><th>Цена в документе</th><th>Прайс ' + dmy(c.main).slice(0, 5) + ': кат. I … V</th><th>К кат. I</th></tr></thead><tbody>' + c.items.map(function(z){
        var d = z.cats && z.cats.length ? Math.round((z.p / z.cats[0] - 1) * 1000) / 10 : null;
        return '<tr><td>' + esc(z.n) + '</td><td>' + nf(z.p) + '</td><td>' + (z.in ? (z.cats.length ? nf(z.cats[0]) + ' … ' + nf(z.cats[z.cats.length - 1]) : 'есть') : '<b style="color:#ff9500">нет в прайсе</b>') + '</td><td>' + (d == null ? '—' : (d > 0 ? '+' : '') + String(d).replace('.', ',') + '%') + '</td></tr>'; }).join('') + '</tbody></table></div>' : '') : '';
    return '<details class="rg" open><summary class="irow">' + tile('#ff9500', 'price') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(x.title || cleanSubj(x.s)) + '</span><span class="isub">от ' + dmy(String(x.t || '').slice(0, 10)) + (who2(x.fr) ? ' · ' + esc(who2(x.fr)) : '') + '</span></span><span class="ichev"></span></span></summary><div class="idetail">' +
      ((x.f || []).length ? '<div class="mfiles" style="padding-top:10px">' + x.f.map(fileBtn).join('') + '</div>' : '') + cm +
      fw +
      (tb && !(c && (c.items || []).length) ? '<div class="mtbl"><table><thead><tr>' + tb.hdr.map(function(c){ return '<th>' + esc(c) + '</th>'; }).join('') + '</tr></thead><tbody>' + tb.rows.slice(0, 60).map(function(r){ return '<tr>' + r.map(function(c){ return '<td>' + esc(c) + '</td>'; }).join('') + '</tr>'; }).join('') + '</tbody></table></div><p class="ifoot" style="margin:4px 12px 8px">«' + esc(tb.n) + '» — ' + (tb.nr || tb.rows.length) + ' строк.</p>' : '') + '</div></details>'; }
  function actList(K){
    return '<div class="igroup">' + K.list.map(actItem).join('') + '</div><p class="ifoot">Только действующие документы: последний прайс-лист компании, дополнения к нему, которые пришли позже, и отдельные прайсы. Один документ — одна карточка; PDF и Excel одного прайса — вместе. ' +
      (K.hidden ? 'Старые версии, черновики, расчёты, уже вошедшие в прайс, и повторы убраны: ' + K.hidden + '. ' : '') + 'Обновлено ' + esc((MAIL.t || '').replace('T', ' ')) + '.</p>'; }
  function mailKind(k, T, extra){
    var K = mk(k), M = {kp: 'kp', recl: 'recl'}[k] ? TT(k) : {t: K ? K.n : 'Документы', c: MAILC[k] || '#8e8e93', i: 'docs'};
    T = T || M;
    if (!K) { V.innerHTML = regsHead(T) + '<p class="empty">Загружается…</p>'; return; }
    if (!K.cnt && K.off) { V.innerHTML = regsHead(T) + '<p class="empty">' + esc(offTxt(K.off) || 'Пока нет документов') + '.</p>'; return; }
    if (K.mode === 'actual') { V.innerHTML = regsHead(T) + actList(K); return; }
    var h = regsHead(T, (T.x ? esc(T.x) + '. ' : '') + 'Файлы открываются и скачиваются прямо с портала.') + byMonth(K.list, T);
    if (extra && extra.length) h += '<p class="ihdr">Бланки и условия</p><div class="igroup">' + extra.map(function(d){ return pubRow(d, T.c, 'form'); }).join('') + '</div>';
    if (k === 'recl' && D.regs) {   // 30.10.2026: бланк акта — один раз, в «Бланках» (формы ИП/юрлицо с fabrikant.su — старые, ссылкой в его карточке)
      var rf = D.regs.docs.filter(function(r){ return CUR(r) && isForm(r) && r.topic === 'Рекламации'; });
      if (rf.length) h += '<p class="ifoot">Бланк для клиента — ' + goList(rf) + ' в «Бланках, формах и шаблонах»' + (rf.some(function(r){ return r.pub; }) ? '; там же — ссылки на старые формы с fabrikant.su' : '') + '.</p>';
    }
    V.innerHTML = h + '<p class="ifoot">Обновляется автоматически. Обновлено ' + esc((MAIL.t || '').replace('T', ' ')) + '.</p>';
  }
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('a[data-fid]'); if (!a) return;
    e.preventDefault(); if (!window.T14Live || !T14Live.download) return;
    var t = a.innerHTML; a.classList.add('busy');
    T14Live.download(a.getAttribute('data-fid'), a.getAttribute('data-fn')).then(function(ok){ a.classList.remove('busy'); if (!ok) { a.innerHTML = t + ' <span>— не открылся</span>'; } });
  });
  // 19.11.2026, Т. В.: системная информация из почты 1c@ — робот кладёт в st/mreg.bin (протоколы — st/prot.bin); файлы скачиваются через data-fid
  var MREG = null, PROTB = null;
  function mregItems(k){
    if (k === 'protocols') return ((PROTB && PROTB.items) || []).map(function(x){ return {t: x.t, who: x.sup, s: x.s, files: [{fid: x.fid, n: x.n, sz: x.sz}]}; });
    return (MREG && MREG.cats && MREG.cats[k]) || [];
  }
  function mregBlock(k){
    var L = mregItems(k); if (!L.length) return '';
    var kb = function(n){ return n > 1048576 ? (n / 1048576).toFixed(1) + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ'; };
    return '<p class="ihdr">Из почты 1c@ — автоматически · ' + L.length + '</p><div class="igroup">' + L.slice(0, 200).map(function(x){
      var d = String(x.t || '').slice(8, 10) + '.' + String(x.t || '').slice(5, 7);
      return '<div style="padding:10px 14px;border-top:1px solid var(--line,rgba(0,0,0,.08))"><div style="font-size:13px;color:var(--sub,#8e8e93)">' + esc(d) + (x.of ? ' · ' + esc(x.of) : '') + (x.who ? ' · ' + esc(x.who) : '') + '</div>' +
        '<div style="font-size:15px;margin:2px 0">' + esc(x.s || '') + '</div>' +
        (x.files || []).map(function(f){ return '<a href="#" data-fid="' + esc(f.fid) + '" data-fn="' + esc(f.n) + '" style="display:inline-block;margin:4px 12px 0 0;font-size:14px">📎 ' + esc(f.n) + ' <span style="color:var(--sub,#8e8e93)">' + kb(f.sz || 0) + '</span></a>'; }).join('') + '</div>';
    }).join('') + '</div>';
  }
  // 19.11.2026, Т. В.: «всё, что повторяется в группах MAX — систематизируй, выложи отчётами» (max_rep.py → st/maxrep.bin)
  var MXR = null;
  function maxrepView(){
    var c = TT('maxrep'), h = regsHead({t: c.t, c: c.c, i: c.i}, esc(c.x));
    if (!MXR) { V.innerHTML = h + '<p class="empty">Робот собирает историю групп — отчёты появятся в течение часа.</p>'; return; }
    var dm = function(d){ return d ? String(d).slice(8, 10) + '.' + String(d).slice(5, 7) : ''; };
    var rub = function(n){ return n == null ? '' : Math.round(n).toLocaleString('ru-RU'); };
    var box = function(t, n, body){ return '<p class="ihdr">' + esc(t) + (n ? ' · ' + n : '') + '</p><div class="igroup" style="padding:4px 0">' + (body || '<p class="empty" style="margin:10px 14px">Пока нет данных.</p>') + '</div>'; };
    var row = function(a, b, c2){ return '<div style="padding:9px 14px;border-top:1px solid var(--line,rgba(0,0,0,.08))"><div style="display:flex;gap:10px;justify-content:space-between;align-items:baseline"><b style="font-size:15px">' + a + '</b><span style="color:var(--sub,#8e8e93);font-size:13px;white-space:nowrap">' + (c2 || '') + '</span></div>' + (b ? '<div style="font-size:14px;margin-top:2px">' + b + '</div>' : '') + '</div>'; };
    var Z = MXR;
    // визиты: по дням и менеджерам
    var vis = (Z.visits || []).slice(0, 60).map(function(v){ return row(esc(dm(v.day)) + ' · ' + esc(v.who), v.rows && v.rows.length ? v.rows.map(function(r){ return '• ' + esc(r.client) + ' — ' + esc(r.did) + (r.next ? ' · след. ' + esc(r.next) : '') + (r.sum ? ' · <b>' + rub(r.sum) + ' ₽</b>' : ''); }).join('<br>') : esc(v.raw || ''), (v.rows || []).length ? v.rows.length + ' кл.' : ''); }).join('');
    var out = (Z.out || []).slice(0, 30).map(function(o){ return row(esc(dm(o.day)) + ' · уехало ' + o.n + ' маш.', esc((o.list || []).join(', ')), esc(o.who)); }).join('');
    var inb = (Z.inbound || []).slice(0, 30).map(function(o){ return row(esc(dm(o.day)) + ' · ' + (o.list || []).length + ' маш.' + (o.tons ? ' · ' + String(o.tons).replace('.', ',') + ' т' : ''), esc((o.list || []).map(function(x){ return x.what + (x.t ? ' ' + String(x.t).replace('.', ',') + ' т' : ''); }).join(', '))); }).join('');
    var sup = (Z.supply || []).slice(0, 30).map(function(o){ return row(esc(dm(o.day)) + (o.sum ? ' · ' + rub(o.sum) + ' ₽' : ''), esc((o.top || []).slice(0, 5).join('; ')), (o.docs || '') + ' док. · ' + (o.sup || '') + ' пост.'); }).join('');
    var abs = (Z.absent || []).slice(0, 20).map(function(o){ return row(esc(dm(o.day)), esc((o.rows || []).join('; ')) + (o.nomark ? '<br><span style="color:#ff9500">Нет отметки: ' + esc(o.nomark) + '</span>' : ''), (o.rows || []).length + ' уч.'); }).join('');
    var mon = (Z.money || []).slice(0, 40).map(function(o){ return row(esc(dm(o.day)) + ' · ' + esc(o.who), esc(o.x) + ((o.files || []).length ? '<br>📎 ' + esc(o.files.join(', ')) : ''), o.sum ? rub(o.sum) + ' ' + esc(o.cur) : ''); }).join('');
    var obj = (Z.objects || []).slice(0, 20).map(function(o){ return row(esc(dm(o.day)) + ' · ' + esc(o.who), (o.file ? '📎 ' + esc(o.file) + '<br>' : '') + esc(o.x).replace(/\\n/g, '<br>')); }).join('');
    h += box('Визиты и сделки: вечерние отчёты менеджеров', (Z.visits || []).length, vis) + box('Машины с погрузки (уехало)', (Z.out || []).length, out) +
         box('Машины поставщиков на территорию', (Z.inbound || []).length, inb) + box('Поставки за день: документы и суммы без НДС', (Z.supply || []).length, sup) +
         box('Отсутствующие по участкам', (Z.absent || []).length, abs) + box('Деньги: оплаты и согласования (Узбекистан)', (Z.money || []).length, mon) +
         box('Большие объекты ООО «Фабрика торговых систем» и ВиТ: реестры и статусы', (Z.objects || []).length, obj);
    V.innerHTML = h + '<p class="ifoot">Собирает робот из групп MAX: ' + esc((Z.groups || []).join(', ')) + '. Обновлено ' + esc(String(Z.t || '').replace('T', ' ')) + '.</p>';
  }
  if (window.T14Live && T14Live.bin) T14Live.bin('maxrep.bin').then(function(Z){ if (Z && Z.v) { MXR = Z; var h = location.hash.slice(1); if (!h) main(); else if (h === 'maxrep') maxrepView(); } });
  if (window.T14Live && T14Live.bin) {
    var mregRe = function(){ var h = location.hash.slice(1); if (!h) main(); else if (mregItems(h).length) cat(h); };
    T14Live.bin('mreg.bin').then(function(Z){ if (Z && Z.cats) { MREG = Z; mregRe(); } });
    T14Live.bin('prot.bin').then(function(Z){ if (Z && Z.items) { PROTB = Z; mregRe(); } });
  }
  function cat(k){
    if (k === 'maxrep') return maxrepView();
    if (k === 'old') return oldView();
    if ((k === 'reissue' || /^reissue-/.test(k)) && D.reissue) return reissueView();
    if (k === 'dog') return dogView(TT('dog'));
    if (k === 'kp') return mailKind('kp', TT('kp'));
    if (k === 'recl') return mailKind('recl', TT('recl'), pubDocsC(['claims']));
    // 30.10.2026: «Шаблоны для заполнения» (#tpl) и «Фирменный стиль» (#brand) — адреса из поиска: тот же раздел «Бланки, формы и шаблоны», не второй список
    if ((k === 'forms' || k === 'tpl' || k === 'brand') && D.regs) return formsView(TT('forms'));
    if (k === 'reports') return reportsView(TT('reports'));
    if (/^mail-/.test(k)) return mailKind(k.slice(5));
    if (k === 'pub' && D.pub) return pub();
    var ci = (D.int || []).filter(function(x){ return x.k === k; })[0];
    if (ci && k === 'econ') return econ(ci);
    if (ci && D.regs) { var rv = k === 'regs-review' ? regsReview() : k === 'regs' ? regs(ci) : k === 'tpl' ? tplList(ci) : regsList(ci, k === 'forms' ? 'forms' : '1c'); if (PUBMAP[k]) V.insertAdjacentHTML('beforeend', pubBlock(k, ci.c, ci.i)); return rv; }
    var c = D.cats.filter(function(x){ return x.k === k; })[0]; if (!c) return main();
    var its = D.items.filter(function(i){ return i.cat === k; }).sort(function(a, b){ return String(b.date || '').localeCompare(String(a.date || '')); });
    var ls = D.links.filter(function(l){ return l.cat === k; });
    var h = regsHead(c, TT(k) ? esc(TT(k).x) : '');
    if (k === 'prices' && !its.length && MAIL) {
      var PK = MAIL.kinds.filter(function(x){ return (x.k === 'price' || x.k === 'promo') && x.list.length; });
      V.innerHTML = h + PK.map(function(K){ return K.mode === 'actual' ? '<p class="ihdr">Действующие</p>' + actList(K) : '<p class="ihdr">' + esc(K.n) + '</p><div class="igroup">' + K.list.slice(0, 8).map(function(x){ return mailCard(x, {c: '#ff2d55', i: 'price'}, false); }).join('') + '</div>'; }).join('');
      return;
    }
    if (k === 'prices' && its.length) {
      // 29.10.2026: «extra» в library.json — дополнительный вариант для клиентов (PDF от 01.10), не прошлый прайс: свой блок под действующим
      //   (решение Т. В. Сотрудник20: «Добавить PDF, Excel — действующий»); действующий и «Прошлые» — по дате среди остальных, как раньше
      var pex = its.filter(function(i){ return i.extra; }), pcur = its.filter(function(i){ return !i.extra; }); if (!pcur.length) { pcur = pex; pex = []; }
      h += '<p class="ihdr">Действующий</p><div class="igroup">' + docRow(pcur[0], c) + '</div>';
      if (pex.length) h += '<p class="ihdr">Для клиентов</p><div class="igroup">' + pex.map(function(i){ return docRow(i, c); }).join('') + '</div>';
      if (pcur.length > 1) h += '<p class="ihdr">Прошлые</p><div class="igroup">' + pcur.slice(1).map(function(i){ return docRow(i, c); }).join('') + '</div>';
    } else if ((k === 'certs' || k === 'legal') && its.length) {
      its.sort(function(a, b){ return String(a.valid_to || '9999').localeCompare(String(b.valid_to || '9999')); });
      h += '<div class="igroup" style="margin-top:14px">' + its.map(function(i){ return docRow(i, c); }).join('') + '</div><p class="ifoot">Сверху — те, что истекают раньше. Оранжевым — меньше 90 дней, красным — уже истёк.</p>';
    } else if (its.length) {
      h += '<div class="igroup" style="margin-top:14px">' + its.map(function(i){ return docRow(i, c); }).join('') + '</div>';
    }
    h += pubBlock(k, c.c, c.i);
    h += mregBlock(k);
    if (ls.length) h += '<p class="ihdr">Внешние ссылки</p><div class="igroup">' + ls.map(linkRow).join('') + '</div>';
    if (mregItems(k).length) {}
    else if (k === 'protocols' && !its.length) h += '<p class="empty">ОМТС собирает протоколы переговоров с поставщиками (цены, условия поставки, разногласия). Присылают файлом на user1@example.org с темой «Протокол переговоров — поставщик»; каждый появится здесь в течение дня.</p>';
    else if (!its.length && !pubDocs(k).length) h += '<p class="empty">' + (ls.length ? 'Документы доступны по ссылкам выше.' : 'Пока нет документов.') + '</p>';
    h += how();
    V.innerHTML = h;
  }
  // REDACTED_B64_2 «Регламенты и инструкции» (24.10.2026)
  // inside the claude.ai artifact Word and Excel files can't be served — the originals are in the phone app and on the encrypted site (24.10.2026)
  var HAS_CLAUDE = !!(window.claude && typeof window.claude.use === 'function');
  var NO_ORIG = 'исходник Word/Excel — в приложении «Фабрика» на телефоне';
  // fillable Word/Excel copies: on the site and in the app — a plain download; inside claude.ai a .docx/.xlsx can't be served,
  // so the page fetches the same file wrapped in JSON (<file>.json, base64) and hands it to the viewer through the «downloads» capability
  var DL = null;
  if (HAS_CLAUDE) { try { window.claude.use('downloads').then(function(d){ DL = d; }, function(){}); } catch (e) {} }
  function tplLink(t, label){
    return HAS_CLAUDE ? '<a href="#tpl" data-tpl="' + esc(t.file) + '" data-dl="' + esc(t.dl) + '">' + label + '</a>' : '<a href="' + esc(t.file) + '" download="' + esc(t.dl) + '">' + label + '</a>';
  }
  function tplMsg(el, txt){ var s = el.querySelector('.isub') || el; if (!el.__t) el.__t = s.textContent; s.textContent = txt; clearTimeout(el.__tm); el.__tm = setTimeout(function(){ s.textContent = el.__t; el.__t = null; }, 4000); }
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('[data-tpl]'); if (!a) return;
    e.preventDefault(); e.stopPropagation();
    if (!DL) { tplMsg(a, 'Здесь скачать нельзя — откройте раздел на сайте или в приложении «Фабрика»'); return; }
    tplMsg(a, 'Готовлю файл…');
    fetch(a.getAttribute('data-tpl') + '.json').then(function(r){ if (!r.ok) throw new Error('http ' + r.status); return r.json(); }).then(function(o){
      var b = atob(o.b64), u = new Uint8Array(b.length); for (var i = 0; i < b.length; i++) u[i] = b.charCodeAt(i);
      return DL.save({filename: a.getAttribute('data-dl'), data: u});
    }).then(function(){ tplMsg(a, 'Файл сохранён'); }, function(err){
      var c = err && err.code; tplMsg(a, c === 'declined' ? 'Скачивание отменено' : c === 'rate_limited' ? 'Подождите и нажмите ещё раз' : 'Не получилось скачать — откройте раздел на сайте');
    });
  }, true);
  var ST = {ok: ['', ''], 'new': ['новая редакция', 'new'], old: ['заменён', 'old'], dup: ['дубль', 'soon'], fix: ['есть вопросы', 'soon'], draft: ['проект', 'new'], review: ['пересмотреть', 'bad']};
  function rById(id){ return (D.regs ? D.regs.docs : []).filter(function(r){ return r.id === id; })[0]; }
  function cardHref(r){ return '#' + (CUR(r) && isForm(r) ? 'forms' : 'regs') + '/' + encodeURIComponent(r.id); }
  function rBadge(r){ var b = ST[r.status] || ['', '']; return b[0] ? ' <span class="badge ' + b[1] + '">' + b[0] + '</span>' : ''; }
  function rDate(r){ return r.datenote || (r.date ? dmy(r.date) : ''); }
  function rKind(r){ return (r.code ? r.kind + ' ' + r.code + ' · ред. ' + (r.ed || 1) : r.kind) + (r.num ? ' · № ' + r.num : ''); }   // 28.11.2026: сквозной номер ФАБ в карточке регламента
  function rOpen(r, label){
    var pdf = /\\.pdf$/i.test(r.file) ? ' data-pdf="1" data-t="' + esc(r.title) + '" data-m="' + esc([rKind(r), r.pages ? r.pages + ' стр.' : ''].filter(Boolean).join(' · ')) + '" data-b="' + (r.bytes || 0) + '" data-back="Регламенты"' : '';
    return '<a href="' + esc(r.file) + '" target="_blank" rel="noopener"' + pdf + '>' + (label || 'Открыть') + '</a>';
  }
  function rCard(r, c){
    var other = r.dup_of && rById(r.dup_of);
    var ext = r.orig ? r.orig.split('.').pop().toUpperCase() : '';
    var rows = [['Документ', rOpen(r, /\\.pdf$/i.test(r.file) ? 'Открыть PDF' : 'Открыть') + (r.orig ? (HAS_CLAUDE ? ' · <span style="color:var(--ios-2)">' + NO_ORIG + '</span>' : ' · <a href="' + esc(r.orig) + '" download>Исходник ' + ext + '</a>') : '')],
                ['Тема', esc(r.topic)], [r.brand && r.status !== 'draft' ? 'Исходник от' : 'Дата', esc(rDate(r) || 'не указана')], ['Утверждение', esc(r.appr || '—')]];
    if (!r.brand) rows.push(['Оформление', esc(r.form || '—')]);   // branded documents: said once in the section header
    if (r.tpl) rows.splice(1, 0, ['Для заполнения', r.tpl.map(function(t){ return tplLink(t, 'Шаблон ' + t.fmt); }).join(' · ')]);
    var ul = function(a){ return '<ul class="rlist" style="margin:0;padding-left:16px">' + a.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul>'; };
    if (r.repl && r.repl.length) rows.push(['Должности и отделы', ul(r.repl.map(function(x){ return Array.isArray(x) ? x[0] + ' → ' + x[1] : x; }))]);
    if (r.merged && r.merged.length) rows.push(['Объединено', ul(r.merged)]);
    if (r.questions && r.questions.length) rows.push(['Вопросы', ul(r.questions)]);
    if (other) rows.push([r.status === 'old' ? 'Заменён на' : 'Повторяет', '<a href="' + esc(cardHref(other)) + '">' + esc(other.title) + '</a>']);
    if (r.note && !r.brand) rows.push(['Замечание', esc(r.note)]);
    if (r.pub && r.pub.length) rows.push(['На fabrikant.su', pubLinks(r.pub)]);   // 30.10.2026: копия с сайта компании — здесь, а не второй строкой
    rows.push(['Откуда', esc(r.source) + (r.src_name ? ' · файл «' + esc(r.src_name) + '»' : '')]);
    return '<details class="rg" id="r-' + esc(r.id) + '"><summary class="irow">' + tile(c.c, c.i) + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(r.title) + '</span>' +
      '<span class="isub">' + esc([rKind(r), r.brand ? '' : rDate(r), r.pages ? r.pages + ' стр.' : '', r.tpl ? r.tpl.map(function(t){ return t.fmt; }).join(', ') : ''].filter(Boolean).join(' · ')) + rBadge(r) +
      (r.pub && r.pub.length ? ' <span class="badge new">есть на fabrikant.su</span>' : '') + '</span></span><span class="ichev"></span></span></summary>' +
      '<div class="idetail">' + rows.map(function(x){ return '<div class="drow"><span>' + x[0] + '</span><span>' + x[1] + '</span></div>'; }).join('') + '</div></details>';
  }
  var CUR = function(r){ return r.status !== 'old' && r.status !== 'dup'; };
  function pl(n, a, b, c){ var m = n % 10, h = n % 100; return m === 1 && h !== 11 ? a : m >= 2 && m <= 4 && (h < 12 || h > 14) ? b : c; }
  function intCount(k){
    var R = D.regs; if (!R) return '';
    if (k === 'regs') return R.docs.filter(function(r){ return CUR(r) && !isForm(r); }).length;   // 30.10: бланки считаются в «Бланках, формах и шаблонах»
    if (k === 'forms') return R.docs.filter(function(r){ return CUR(r) && isForm(r); }).length;
    if (k === 'tpl') return R.docs.filter(function(r){ return CUR(r) && r.tpl; }).length + (D.dog ? D.dog.items.length : 0);
    if (k === 'onec') return R.docs.filter(function(r){ return CUR(r) && r.g === '1c'; }).length;
    if (k === 'econ') return D.econ ? D.econ.sources.length : '';
    return R.issues.length;
  }
  // REDACTED_B64_2 «Цены и мощность» (24.10.2026, docs_econ.py)
  function nfr(x, d){ return x == null ? '—' : Number(x).toLocaleString('ru-RU', {maximumFractionDigits: d == null ? 1 : d}); }
  function econ(c){
    var E = D.econ, h = '<a class="back" href="#">Документы</a><h1>' + esc(c.t) + '</h1>';
    if (!E) { V.innerHTML = h + '<p class="empty">Пока нет данных.</p>'; return; }
    h += '<div class="igroup" style="margin-top:14px"><div class="rtip">' + esc(E.note) + '</div></div>';
    h += '<p class="ihdr">Чего не хватает, чтобы оценить мощность в деньгах</p><div class="igroup"><ul class="rlist">' + E.missing.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>';
    // plan of the «Вкусно — и точка» objects
    var MN = {'2026-11': 'Ноябрь 2026', '2026-12': 'Декабрь 2026', '2027-01': 'Январь 2027', '2027': '2027 год'};
    h += '<p class="ihdr">Объекты «Вкусно — и точка» по датам отгрузки</p><div class="igroup">' + ['2026-11', '2026-12', '2027-01', '2027'].filter(function(k){ return E.vit.months[k]; }).map(function(k){
      var m = E.vit.months[k], v = [m.placed ? 'в производстве: ' + m.placed : '', m.nodp ? (k === '2027-01' ? 'прогноз: ' : 'нет дизайн-проекта: ') + m.nodp : '', m.other ? 'перенос или заморожен: ' + m.other : ''].filter(Boolean).join(' · ');
      return '<div class="irow static"><span class="ic"><span class="ibody"><span class="ititle">' + MN[k] + '</span><span class="isub">' + esc(v) + '</span><span class="isub">' + esc(m.names.join(', ')) + '</span></span><span class="ival">' + (m.placed + m.nodp + m.other) + '</span></span></div>';
    }).join('') + '</div><p class="ifoot">По реестру объектов на 21.10.2026, всего в нём ' + E.vit.total + ' объектов с начала 2025 г.</p>';
    // ГКИ: press moulds
    var g = E.gki;
    h += '<p class="ihdr">Участок ГКИ — пресс-формы</p><div class="igroup etw"><table class="et"><tr><th>Изделие</th><th>Гнёзд</th><th>Цикл, с</th><th>Шт за ' + E.shift_h + ' ч</th></tr>' +
      g.presses.map(function(p){ return '<tr' + (p.cyc ? '' : ' class="bad"') + '><td>' + esc(p.item) + (p.inv ? ' <span style="color:var(--ios-2)">' + esc(p.inv) + '</span>' : '') + '</td><td>' + p.cav + '</td><td>' + nfr(p.cyc, 0) + '</td><td>' + nfr(p.shift, 0) + '</td></tr>'; }).join('') +
      '</table></div><p class="ifoot">Красным — время цикла не указано. Все формы в таблице — в нормальном состоянии. Сколько форм работает одновременно (сколько прессов) — не указано.</p>';
    // ГКИ: jigs, grouped
    var jg = [], last = null;
    g.jigs.forEach(function(j){ if (j.jig !== last){ jg.push({jig: j.jig, state: j.state, items: []}); last = j.jig; } jg[jg.length - 1].items.push(j); });
    h += '<p class="ihdr">Участок ГКИ — ложементы</p><div class="igroup etw"><table class="et"><tr><th>Ложемент / изделие</th><th>За цикл</th><th>Цикл, с</th><th>Шт за ' + E.shift_h + ' ч</th></tr>' +
      jg.map(function(x){ var bad = /ремонт/i.test(x.state || '');
        return '<tr class="grp' + (bad ? ' bad' : '') + '"><td colspan="4">' + esc(x.jig) + (bad ? ' — требуется ремонт' : '') + '</td></tr>' +
          x.items.map(function(j){ return '<tr' + (bad ? ' class="bad"' : '') + '><td>' + esc(j.item) + '</td><td>' + j.per + '</td><td>' + nfr(j.cyc, 0) + '</td><td>' + nfr(j.shift, 0) + '</td></tr>'; }).join(''); }).join('') +
      '</table></div><p class="ifoot">Требуют ремонта ' + g.repair.length + ' ' + pl(g.repair.length, 'ложемент', 'ложемента', 'ложементов') + ': ' + esc(g.repair.join(', ')) + '.</p>';
    // prices
    var grp = function(G){ return G.map(function(x){ return x[0] + ' — ' + x[1]; }).join(', '); };
    h += '<p class="ihdr">Цены материалов</p><div class="igroup">' +
      '<div class="irow static"><span class="ic"><span class="ibody"><span class="ititle">«Жилпромсервис»: плановые цены ПЭО 2024</span><span class="isub">' + E.jps.n + ' ' + pl(E.jps.n, 'позиция', 'позиции', 'позиций') + '. Больше всего: ' + esc(grp(E.jps.groups.slice(0, 8))) + '.</span></span></span></div>' +
      '<div class="irow static"><span class="ic"><span class="ibody"><span class="ititle">Фабрика торговых систем: средние цены закупки, ' + esc(E.fts.months[0].toLowerCase()) + ' — ' + esc(E.fts.months[E.fts.months.length - 1].toLowerCase()) + '</span><span class="isub">' + E.fts.n + ' ' + pl(E.fts.n, 'позиция', 'позиции', 'позиций') + ' по месяцам. Больше всего: ' + esc(grp(E.fts.groups.slice(0, 8))) + '.</span></span></span></div></div>' +
      '<p class="ifoot">Это цены на материалы и покупные комплектующие, а не на изделия.</p>';
    h += '<p class="ihdr">Файлы</p><div class="igroup">' + E.sources.map(function(f){
      var body = tile('#34c759', 'form') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(f.title) + '</span><span class="isub">' + esc(f.source) + ' · Excel, ' + kb(f.bytes) + (HAS_CLAUDE ? ' · ' + NO_ORIG : '') + '</span></span>' + (HAS_CLAUDE ? '' : '<span class="ichev"></span>') + '</span>';
      return HAS_CLAUDE ? '<div class="irow static">' + body + '</div>' : '<a class="irow" href="' + esc(f.file) + '" download="' + esc(f.dl) + '">' + body + '</a>';
    }).join('') + '</div>';
    V.innerHTML = h;
  }
  function regsHead(c, sub){
    return '<a class="back" href="#">Документы</a><h1>' + esc(c.t) + '</h1>' + (sub ? '<p class="ifoot" style="margin-top:6px">' + sub + '</p>' : '');
  }
  function regs(c){
    // by process: everything that is in force for a step of the work — the regulation, its 1С instruction and its forms — in one place
    var R = D.regs, h = regsHead(c, 'Документы по шагам работы: регламент или инструкция и как сделать это в 1С; бланк шага — ссылкой на «Бланки, формы и шаблоны» (каждый документ — в одном месте). Все — на фирменном бланке, должности и отделы — по оргструктуре от 23.10.2026; дубли убраны.');
    R.procs.forEach(function(p){
      // 30.10.2026, владелец: «На сайте есть дубли документов, зачем!?» — бланки (isForm) показываются один раз, в «Бланках, формах и шаблонах»; здесь — ссылкой под шагом
      var all = R.docs.filter(function(r){ return r.topic === p.t && CUR(r); }), ds = all.filter(function(r){ return !isForm(r); }), fx = all.filter(isForm);
      if (!all.length) return;
      var ord = {ko: 0, '1c': 1, forms: 2}, ko = {'Регламент': 0, 'Схема': 1};   // КО first (regulations and schemes on top), then 1С
      ds.sort(function(a, b){ return (ord[a.g] - ord[b.g]) || ((a.kind in ko ? ko[a.kind] : 2) - (b.kind in ko ? ko[b.kind] : 2)); });
      h += '<p class="ihdr">' + esc(p.t) + '</p>' + (ds.length ? '<div class="igroup">' + ds.map(function(r){ return rCard(r, rTile(r)); }).join('') + '</div>' : '') +
        '<p class="ifoot">' + esc(p.x) + (fx.length ? '<br>' + (fx.length > 1 ? 'Бланки' : 'Бланк') + ' этого шага — в «Бланках, формах и шаблонах»: ' + goList(fx) + '.' : '') + '</p>';
    });
    var old = R.docs.filter(function(r){ return !CUR(r); });
    if (old.length) h += '<p class="ihdr">Прошлые редакции и дубли</p><div class="igroup">' + old.map(function(r){ return rCard(r, rTile(r)); }).join('') + '</div><p class="ifoot">Хранятся для сверки. Работать по ним не нужно — в карточке указано, что их заменяет.</p>';
    h += '<div class="igroup" style="margin-top:22px"><a class="irow" href="#regs-review">' + tile('#ff3b30', 'review') + '<span class="ic"><span class="ibody"><span class="ititle">Реестр и замечания</span><span class="isub">Убранные дубли, противоречия, вопросы руководителю</span></span><span class="ichev"></span></span></a></div>';
    V.innerHTML = h;
  }
  function isForm(r){ return r.g === 'forms' || r.kind === 'Форма' || r.kind === 'Бланк'; }   // a fillable file, wherever it came from
  // Постоянный адрес документа содержит раздел и идентификатор карточки.
  function goList(rs){
    return rs.map(function(r){ return '<a href="' + esc(cardHref(r)) + '">' + esc((r.code ? r.code + ' ' : '') + '«' + r.title + '»') +
      (r.tpl && !isForm(r) ? ' (' + r.tpl.map(function(t){ return t.fmt; }).join(', ') + ')' : '') + '</a>'; }).join(', ');
  }
  function rTile(r){ var c = (D.int || []).filter(function(x){ return x.k === (isForm(r) ? 'forms' : r.g === '1c' ? 'onec' : 'regs'); })[0]; return c || {c: '#5856d6', i: 'rules'}; }
  function regsList(c, g){
    var R = D.regs, ds = R.docs.filter(function(r){ return CUR(r) && (g === 'forms' ? isForm(r) : r.g === g); });
    var h = regsHead(c, g === 'forms' ? 'Бланки в фирменном стиле «Фабрикант»: откройте PDF и распечатайте — поля для заполнения от руки. Чтобы заполнить на компьютере — «Шаблоны для заполнения» (Word и Excel).' : 'Инструкции по программе 1С: УПП. Те же инструкции есть в «Регламентах и инструкциях» рядом с шагом работы.');
    R.procs.forEach(function(p){
      var x = ds.filter(function(r){ return r.topic === p.t; }); if (!x.length) return;
      h += '<p class="ihdr">' + esc(p.t) + '</p><div class="igroup">' + x.map(function(r){ return rCard(r, c); }).join('') + '</div>';
    });
    V.innerHTML = h;
  }
  // «Шаблоны для заполнения» (24.10.2026): Word/Excel copies of the forms, same look as the PDF.
  // 30.10.2026: не вызывается — #tpl открывает «Бланки, формы и шаблоны» (Word/Excel — в карточке бланка), договоры — в #dog; второй список давал дубли
  function tplList(c){
    var R = D.regs, ds = R.docs.filter(function(r){ return CUR(r) && r.tpl; });
    var h = regsHead(c, esc(R.tpl_note || ''));
    h += dogBlock();
    R.procs.forEach(function(p){
      var x = ds.filter(function(r){ return r.topic === p.t; }); if (!x.length) return;
      h += '<p class="ihdr">' + esc(p.t) + '</p><div class="igroup">' + x.map(function(r){
        return r.tpl.map(function(t){
          var body = tile(t.fmt === 'Word' ? '#007aff' : '#34c759', 'pen') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(r.title) + '</span><span class="isub">' + esc(rKind(r) + ' · ' + t.fmt + ', ' + kb(t.bytes)) + '</span></span><span class="ichev"></span></span>';
          return HAS_CLAUDE ? '<a class="irow" href="#tpl" data-tpl="' + esc(t.file) + '" data-dl="' + esc(t.dl) + '">' + body + '</a>' : '<a class="irow" href="' + esc(t.file) + '" download="' + esc(t.dl) + '">' + body + '</a>';
        }).join('');
      }).join('') + '</div>';
    });
    h += '<p class="ifoot">Печатный вид — в разделе «Бланки и формы» (PDF). Шаблоны собираются из того же текста, что и PDF, поэтому всегда совпадают с ним.</p>';
    V.innerHTML = h;
  }
  // «Типовые договоры» (27.10.2026): действующие формы юриста по юрлицам — только по ним, изменения протоколом разногласий (И-КО-05)
  function dogBlock(){
    var G = D.dog; if (!G) return '';
    var h = '<p class="ihdr">Типовые договоры · ' + G.items.length + '</p><div class="igroup"><div class="rtip">' + esc(G.note) + ' ' + esc(G.edo) + '</div></div>';
    G.ents.forEach(function(e){
      var xs = G.items.filter(function(i){ return i.ent === e.k; }); if (!xs.length) return;
      h += '<p class="ihdr">' + esc(e.t) + '</p><div class="igroup">' + G.grps.map(function(g){
        return xs.filter(function(i){ return i.grp === g.k; }).map(function(t){
          var sub = g.t + ' · Word, ' + kb(t.bytes) + (t.date ? ' · ред. ' + t.date.split('-').reverse().join('.') : '') + (t.number ? ' · ' + t.number : '');   // 29.11.2026: номер ФАБ договора (doc_numbers.json → dogovory.json number)
          var body = tile('#007aff', 'pen') + '<span class="ic"><span class="ibody"><span class="ititle">' + esc(t.title) + '</span><span class="isub">' + esc(sub) + '</span></span><span class="ichev"></span></span>';
          return (HAS_CLAUDE ? '<a class="irow" href="#tpl" data-tpl="' + esc(t.file) + '" data-dl="' + esc(t.dl) + '">' + body + '</a>' : '<a class="irow" href="' + esc(t.file) + '" download="' + esc(t.dl) + '">' + body + '</a>') + pubAlso(t.pub);
        }).join('');
      }).join('') + '</div>';
    });
    if (G.missing) h += '<p class="ifoot">' + esc(G.missing) + ' Источник: ' + esc(G.source) + '.</p>';
    return h;
  }
  function regsReview(){
    var R = D.regs; if (!R) return main();
    var n = function(st){ return R.docs.filter(function(r){ return r.status === st; }).length; };
    var h = '<a class="back" href="#">Документы</a><h1>Реестр и замечания</h1>' +
      '<div class="igroup" style="margin-top:14px"><div class="rtip">' + esc(R.style.wait) + '</div></div>' +
      (D.pub ? '<div class="igroup"><a class="irow" href="#pub">' + tile('#e0262f', 'book') + '<span class="ic"><span class="ibody"><span class="ititle">Сверка документов fabrikant.su</span><span class="isub">Что не так в каталоге, договорах, сертификатах — ' + dmy(D.pub.checked) + '</span></span><span class="ival">' + D.pub.docs.length + '</span><span class="ichev"></span></span></a></div>' : '') +
      '<p class="ihdr">Итог</p><div class="igroup">' +
      [['Документов на фирменном бланке', R.docs.filter(function(r){ return r.brand; }).length], ['Без вопросов', n('ok')], ['Есть вопросы к руководителю', n('fix')], ['Сотрудник2 регламенты — проекты', n('draft')],
       ['Убрано дублей', (R.removed || []).length]].map(function(x){
        return '<div class="irow static"><span class="ic"><span class="ibody"><span class="ititle">' + x[0] + '</span></span><span class="ival">' + x[1] + '</span></span></div>'; }).join('') + '</div>' +
      ((R.removed || []).length ? '<p class="ihdr">Убраны как дубли</p><div class="igroup">' + R.removed.map(function(x){ var r = x.to && rById(x.to), l = r ? r.title : x.lbl || '';   // 30.10: копии с fabrikant.su — ссылка на раздел, где документ показан (x.href)
        return '<div class="rnote"><b>' + esc(x.t) + '</b>' + esc(x.why) + (r ? '<span class="rl"><a href="' + esc(cardHref(r)) + '">' + esc(l.length > 46 ? l.slice(0, 44) + '…' : l) + '</a></span>' : x.href ? '<span class="rl"><a href="' + esc(x.href) + '">' + esc(l.length > 46 ? l.slice(0, 44) + '…' : l) + '</a></span>' : '') + '</div>'; }).join('') + '</div>' : '') +
      '<p class="ihdr">Пересечения и противоречия</p><div class="igroup">' +
      R.issues.map(function(it){
        return '<div class="rnote"><b>' + esc(it.t) + '</b>' + esc(it.x) + '<span class="rl">' + it.ids.map(function(id){ var r = rById(id); return r ? '<a href="' + esc(cardHref(r)) + '">' + esc(r.title.length > 46 ? r.title.slice(0, 44) + '…' : r.title) + '</a>' : ''; }).join('') + '</span></div>';
      }).join('') + '</div>' +
      '<p class="ihdr">Оформление</p><div class="igroup"><ul class="rlist">' + R.style.now.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>' +
      (R.style.brand ? '<p class="ihdr">Фирменный стиль</p><div class="igroup"><ul class="rlist">' + R.style.brand.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>' +
        '<p class="ifoot">Источники о логотипе: ' + R.style.brand_src.map(function(x){ return esc(x[0]) + ' (' + esc(String(x[1]).replace(/^https?:\\/\\//, '').split('/')[0]) + ')'; }).join(' · ') + '</p>' : '') +   // 29.10: без переходов на другие сайты
      '<p class="ihdr">Что осталось</p><div class="igroup"><ul class="rlist">' + R.style.plan.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('') + '</ul></div>' +
      '<p class="ifoot">Реестр от ' + dmy(R.updated) + '.</p>';
    V.innerHTML = h;
  }
  // PDF opens inside the site (assets/pdfview.js) with «‹ Назад» always on top — the system viewer had no way back in the iPhone app (23.10.2026)
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('a[data-pdf]'); if (!a || !window.T14PDF) return;
    e.preventDefault(); T14PDF.open({src: a.getAttribute('href'), title: a.getAttribute('data-t'), meta: a.getAttribute('data-m'), bytes: +a.getAttribute('data-b') || 0, back: a.getAttribute('data-back') || 'Назад'});
  });
  // 29.10.2026, пользователь: «переходы на другие сайты пока не допустимы — загрузи тут» — документы с fabrikant.su хостинг копирует к себе
  // (pub_fetch.py → st/f/<fid>.bin, карта st/pub.bin); пока копии нет — ссылка остаётся прежней (на сайт компании)
  var PUBF = null;
  if (window.T14Live && T14Live.bin) T14Live.bin('pub.bin').then(function(Z){ if (Z && Z.files) { PUBF = Z.files; [].forEach.call(document.querySelectorAll('a[href^="https://fabrikant.su/"]'), markPub); } });
  function markPub(a){ var f = PUBF && PUBF[a.getAttribute('href')]; if (f) { a.removeAttribute('target'); a.setAttribute('data-pubfid', f.fid); a.setAttribute('data-pubname', f.name); a.classList.add('local'); } }
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('a[href^="https://fabrikant.su/"]'); if (!a || !PUBF || !window.T14Live || !T14Live.download) return;
    var f = PUBF[a.getAttribute('href')]; if (!f) return;
    e.preventDefault(); var t = a.querySelector('.ititle'); a.classList.add('busy');
    T14Live.download(f.fid, f.name, t ? t.textContent.trim() : f.name).then(function(ok){ a.classList.remove('busy'); if (!ok) tplMsg(a, 'Копии ещё нет — откроется с сайта компании'); });
  });
  // 28.10.2026, пользователь: «при открытии файла нет кнопки назад, и её много где нет» — Word/Excel (шаблоны, договоры, прайсы, бланки)
  // тоже открываются внутри портала: PDF-копия (D.view, build/docs2pdf.py) в том же просмотрщике, исходник — кнопкой «Word»/«Excel» (общий доступ/скачать)
  document.addEventListener('click', function(e){
    var a = e.target.closest && e.target.closest('a[href]'); if (!a || a.hasAttribute('data-pdf') || !window.T14PDF || HAS_CLAUDE) return;
    var href = a.getAttribute('href') || '', pdf = D.view && D.view[href]; if (!pdf) return;
    e.preventDefault();
    var t = a.querySelector('.ititle'), title = (t ? t.textContent : a.textContent || '').trim(), sub = a.querySelector('.isub');
    var card = a.closest('details, .igroup'), h = card && card.querySelector('summary, h3, .ititle'), back = (location.hash.slice(1) ? 'Назад' : 'Документы');
    T14PDF.open({src: pdf, title: title || (h ? h.textContent.trim() : 'Документ'), meta: sub ? sub.textContent.trim() : (/\\.xlsx?$/i.test(href) ? 'Excel' : 'Word'), orig: href,
                 name: a.getAttribute('download') || href.split('/').pop(), back: back});
  });
  var KNOWN;   // 28.11.2026 (агент dokumenty2): #open= открывает только документы из данных страницы — убранные с портала (чужие, снятые) по прямой ссылке не открываются
  function known(f){
    if (!KNOWN) { KNOWN = {}; (function w(x){ if (typeof x === 'string') { if (x.indexOf('library/') === 0) KNOWN[x] = 1; } else if (x && typeof x === 'object') for (var k in x) { if (k.indexOf('library/') === 0) KNOWN[k] = 1; w(x[k]); } })(D); }
    return KNOWN[f] === 1;
  }
  function openDoc(f, k){                                  // 13.11.2026: library.html#open=<ключ|путь> — сразу документ в просмотрщике
    var it = (D.items || []).filter(function(x){ return x.file === f; })[0], pdf = D.view && D.view[f];
    // 10.12.2026 (ревью P3-21): Word/Excel «Этот же документ» убраны из D.items — родитель ищется по его alt[].file (категория и заголовок — его)
    if (!it) it = (D.items || []).filter(function(x){ return (x.alt || []).some(function(a){ return a && a.file === f; }); })[0];
    if (!known(f)) { main(); return; }   // нет в данных страницы — не открываем (и не переходим по пути к файлу)
    if (!pdf && /\\.pdf$/i.test(f)) pdf = f;   // сам PDF — тоже в просмотрщике портала (с кнопкой «Назад»), а не уходом со страницы на файл
    if (!k) cat(it ? it.cat : 'reports');
    if (pdf && !window.T14PDF && (k || 0) < 50) { setTimeout(function(){ openDoc(f, (k || 0) + 1); }, 100); return; }   // просмотрщик грузится после страницы
    if (pdf && window.T14PDF) T14PDF.open({src: pdf, title: it ? it.title : 'Документ', meta: pdf === f ? 'PDF' : /\\.xlsx?$/i.test(f) ? 'Excel' : 'Word', orig: pdf === f ? '' : f, name: f.split('/').pop(), back: 'Назад'});
    else if (f) location.href = f;
  }
  function route(){
    var h = location.hash.slice(1), card = /^(regs|forms)\\/(.+)$/.exec(h), mo = /^open=(.+)$/.exec(h);
    if (mo) {
      var key;
      try { key = decodeURIComponent(mo[1]); } catch (err) { main(); return; }
      openDoc((D.latest || {})[key] || key);
      window.scrollTo(0, 0);
      return;
    }
    var doc = null;
    if (card) {
      try { doc = rById(decodeURIComponent(card[2])); } catch (err) { doc = null; }
      cat(doc ? (CUR(doc) && isForm(doc) ? 'forms' : 'regs') : card[1]);
    } else if (h) cat(h); else main();
    window.scrollTo(0, 0);
    var details = doc && document.getElementById('r-' + doc.id);
    if (details) {
      details.open = true;
      details.scrollIntoView({block: 'start'});
    }
    if (PUBF) [].forEach.call(document.querySelectorAll('a[href^="https://fabrikant.su/"]'), markPub);
  }
  window.addEventListener('hashchange', route); route();
  if (window.T14Live && T14Live.bin) T14Live.bin('docs.bin').then(function(Z){ if (Z && Z.kinds) { MAIL = Z; var h = location.hash.slice(1); if (!h) main(); else if (/^mail-|^prices$|^kp$|^recl$|^reports$/.test(h)) cat(h); } });
  window.T14Library = D;
})();
</script>
'''
with open(B + 'library_frag.html', 'w', encoding='utf-8') as _cg1_output_file:
    _cg1_output_file.write(page)
print('library page', round(len(page) / 1e3), 'KB; items', len(items), 'links', len(links), 'docs', n_docs, 'archive', n_arch)
