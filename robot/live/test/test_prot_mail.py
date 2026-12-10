# 28.11.2026 (№421): протоколы переговоров ОМТС из 1c@ → карточки в «Документы → Протоколы переговоров» (st/prot.bin v2).
# Проверяет: форма ПП 01 (.docx, заполненный бланк из «Регламентов»), свободная форма (.docx и PDF с текстом), скан (PDF без текста),
# pdf + docx одного документа — одна карточка, ответ на рассылку 16.11 (поставщик не из темы), старые записи prot.json (до 28.11),
# повторная присылка, сбой выкладки — повтор, прежняя страница (fid/n/sz/sup/s на месте).
import sys, os, io, json, re, tempfile, zipfile, datetime
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, H); sys.path.insert(1, '/home/claude/app_build/host/live')          # safe_doc, omts — как на хостинге
import prot_mail as PM

TPL = 'REDACTED_B64_41.docx'


def docx_from_lines(rows):
    """простой .docx: строка — абзац; список — строка таблицы"""
    def p(t): return '<w:p><w:r><w:t xml:space="preserve">%s</w:t></w:r></w:p>' % t.replace('&', '&amp;').replace('<', '&lt;')
    body = []
    for r in rows:
        if isinstance(r, list): body.append('<w:tbl><w:tr>' + ''.join('<w:tc>%s</w:tc>' % p(c) for c in r) + '</w:tr></w:tbl>')
        else: body.append(p(r))
    return pack('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>%s</w:body></w:document>' % ''.join(body))


def pack(xml):
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        z.writestr('word/document.xml', xml)
    return b.getvalue()


def fill_tpl(vals):
    """настоящий бланк ПП 01: пустые ячейки заполняются по порядку"""
    with zipfile.ZipFile(TPL) as z: parts = {n: z.read(n) for n in z.namelist()}
    x = parts['word/document.xml'].decode('utf-8'); it = iter(vals)
    def fill(m):
        tc = m.group(0)
        if ''.join(re.findall(r'<w:t(?:\s[^>]*)?>([^<]*)</w:t>', tc)).strip(): return tc
        v = next(it, '')
        if not v: return tc
        run = '<w:r><w:t xml:space="preserve">%s</w:t></w:r>' % v
        i = tc.rfind('</w:p>')
        return tc[:i] + run + tc[i:] if i >= 0 else tc.replace('</w:tc>', '<w:p>%s</w:p></w:tc>' % run)
    x = re.sub(r'<w:tc>.*?</w:tc>', fill, x, flags=re.S)
    parts['word/document.xml'] = x.encode('utf-8')
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, d in parts.items(): z.writestr(n, d)
    return b.getvalue()


def pdf_text(lines):
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    pdfmetrics.registerFont(TTFont('DV', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'))
    b = io.BytesIO(); c = canvas.Canvas(b); c.setFont('DV', 10); y = 800
    for ln in lines: c.drawString(40, y, ln); y -= 16
    c.save(); return b.getvalue()


def pdf_blank():
    import pypdf
    w = pypdf.PdfWriter(); w.add_blank_page(595, 842); b = io.BytesIO(); w.write(b); return b.getvalue()


# ---- разбор темы
assert PM.supplier('Протокол переговоров — ООО «Ромашка»') == 'ООО «Ромашка»'
assert PM.supplier('Re: Протоколы переговоров с поставщиками — на портал «Фабрика»') == ''
assert PM.supplier('Fwd: протокол разногласий - АО Сталь') == 'АО Сталь'
assert PM.find_date('г. Рязань «20» ноября 2026 г.') == '2026-11-20' and PM.find_date('от 05.11.26') == '2026-11-05'
assert PM._want({'s': 'Протокол разногласий ООО Мир', 'fr': 'user80@example.org'}) and not PM._want({'s': 'Протокол разногласий ООО Мир', 'fr': 'user25@example.org'})

# ---- файлы
L = tempfile.mkdtemp(); os.makedirs(L + '/state'); os.makedirs(L + '/arch/files')
F = {}
def put(key, name, data):
    sha = ('%024x' % (abs(hash(key)) % (16 ** 24)))
    open(L + '/arch/files/' + sha + PM._ext(name), 'wb').write(data); F[key] = sha
    return {'n': name, 'sha': sha, 'p': 1, 'sz': len(data)}

HAS_TPL = os.path.exists(TPL)
form = fill_tpl(['15', '20.11.2026', 'Цены на ткань рогожка на 2027 г.', 'Сотрудник22 М. А., ведущий специалист ОМТС',
                 'Сотрудник1 Сотрудник1 Отчество31', 'коммерческий директор, ООО «Текстиль-Опт»', 'Сотрудник22 М. А.', 'ведущий специалист ОМТС, ЗАО «Жилпромсервис»',
                 '', '', '', '', '', '', '', '',                                   # ещё 4 строки участников (по 2 ячейки) — пустые
                 'Цена 2027 г. — без повышения до 31.03.2027; отсрочка 30 дней.', '', '',
                 'Подписать дополнительное соглашение', 'Сотрудник6 С. Н.', '30.11.2026',
                 'Прислать образцы новых цветов', 'Сотрудник1 И. И.', '05.12.2026']) if HAS_TPL else None
free = docx_from_lines(['ПРОТОКОЛ № 3', 'переговоров между ООО «Сталь-Центр» и ЗАО «Жилпромсервис»', 'г. Рязань «12» ноября 2026 г.',
                        'Присутствовали:', 'От ООО «Сталь-Центр»: Сотрудник108 П. П. — менеджер; Сидорова Анна Отчество8 — руководитель отдела продаж',
                        'От ЗАО «Жилпромсервис»: Сотрудник6 С. Н. — начальник ОМТС', 'Повестка: цены на лист г/к',
                        'Решили:', '1. Зафиксировать цену листа г/к 3 мм — 72 500 руб./т с НДС до 31.12.2026.',
                        '2. Поставка в течение 5 рабочих дней после заявки,', 'доставка за счёт поставщика.', 'Подписи сторон:'])
rows = []
if HAS_TPL:
    rows.append({'mid': 'm1', 't': '2026-11-20T10:05', 'f': 'ящик 1c@', 'fr': 'user80@example.org', 'n': 'Сотрудник22 Сотрудник49',
                 's': 'Протокол переговоров — Текстиль-Опт', 'a': [put('f1', 'Протокол Текстиль-Опт.docx', form),
                                                              put('f1p', 'Протокол Текстиль-Опт.pdf', pdf_blank())]})
rows += [
    {'mid': 'm2', 't': '2026-11-21T09:00', 'f': 'ящик 1c@', 'fr': 'user30@example.org', 'n': 'Сотрудник5 Сотрудник61',
     's': 'Re: Протоколы переговоров с поставщиками — на портал «Фабрика»', 'a': [put('f2', 'протокол_сталь.docx', free)]},
    {'mid': 'm3', 't': '2026-11-22T12:00', 'f': 'ящик 1c@', 'fr': 'user49@example.org', 'n': 'Сотрудник6 Сотрудник52',
     's': 'Протокол переговоров — ПК Поролон', 'a': [put('f3', 'Скан 18.11.2026.pdf', pdf_blank())]},
    {'mid': 'm4', 't': '2026-11-22T13:00', 'f': 'ящик 1c@', 'fr': 'user41@example.org', 'n': 'Сотрудник3 Сотрудник49',
     's': 'Протокол переговоров — Газлифт', 'a': [put('f4', 'protokol.pdf', pdf_text(['ПРОТОКОЛ ПЕРЕГОВОРОВ № 7/26', 'Дата: 19.11.2026',
                                                                                         'Участники:', 'Сотрудник118 К. К., директор ООО «Газлифт-Рус»', 'Сотрудник3 М. В., ОМТС',
                                                                                         'Решение по итогам встречи:', '1. Скидка 4% при заказе от 500 шт.', '2. Срок поставки — 10 дней.']))]},
    {'mid': 'm7', 't': '2026-11-22T13:30', 'f': 'ящик 1c@', 'fr': 'user80@example.org', 'n': 'Сотрудник22 Сотрудник49', 's': 'Протокол переговоров — Мебельторг',
     'a': [put('f7', 'IMG_2041.jpg', b'\xff\xd8' + b'0' * 60000), put('f7s', 'image001.png', b'\x89PNG' + b'0' * 50000)]},
    {'mid': 'm5', 't': '2026-11-22T14:00', 'f': 'INBOX', 'fr': 'user175@example.org', 'n': 'Клиент', 's': 'счёт на оплату', 'a': [put('f5', 'x.pdf', b'%PDF-1')]},
]
open(L + '/state/arch_index.jsonl', 'w').write('\n'.join(json.dumps(r, ensure_ascii=False) for r in rows) + '\n')

# старая запись prot.json (как писал робот до 28.11): файл уже выложен, с хостинга удалён
S = {'prot.json': {'items': [{'fid': 'b' * 24, 't': '2026-11-19T08:00', 'fr': 'user49@example.org', 'sup': 'ООО Старое', 'n': 'old.pdf', 'sz': 10, 's': 'Протокол переговоров — ООО Старое'}],
                   'pub': '2026-11-19T08:01'}}
open(L + '/state/arch_index.jsonl', 'a').write(json.dumps({'mid': 'm0', 't': '2026-11-19T08:00', 'f': 'ящик 1c@', 'fr': 'user49@example.org', 'n': 'Сотрудник6 Сотрудник52',
                                                           's': 'Протокол переговоров — ООО Старое', 'a': [{'n': 'old.pdf', 'sha': 'b' * 24, 'p': 1}]}, ensure_ascii=False) + '\n')
jl = lambda n, d: json.loads(json.dumps(S.get(n, d))); js = lambda n, v: S.__setitem__(n, json.loads(json.dumps(v)))
pub, pf = [], []; ok = [False]
def publish(n, o): pub.append((n, json.loads(json.dumps(o)))); return ok[0]
def publish_file(fid, raw): pf.append(fid); return True
now = datetime.datetime(2026, 11, 22, 15, 0)

r = PM.run(L, print, jl, js, publish, publish_file, now)
assert r['state'] == 'ok' and S['prot.json'].get('dirty'), (r, S['prot.json'].keys())             # выкладка не прошла — повтор
ok[0] = True
r = PM.run(L, print, jl, js, publish, publish_file, now)
assert r['new'] == 0 and not S['prot.json'].get('dirty') and pub[-1][0] == 'prot.bin', r
Z = pub[-1][1]; it = {x['id']: x for x in Z['items']}
assert Z['v'] == 2 and len(Z['items']) == (6 if HAS_TPL else 5), [x['sup'] for x in Z['items']]
for x in Z['items']: assert x['fid'] and x['n'] and 'sz' in x and x['sup'] and 's' in x and x['t']       # прежняя страница работает

if HAS_TPL:
    a = it[F['f1']]
    assert [f['fid'] for f in a['files']] == [F['f1'], F['f1p']], a['files']                          # docx + pdf — одна карточка, docx первым
    assert a['no'] == '15' and a['d'] == '2026-11-20' and a['dsrc'] == 'документ' and a['sup'] == 'Текстиль-Опт', a
    assert a['topic'].startswith('Цены на ткань') and a['by'].startswith('Сотрудник22'), a
    assert [w['n'] for w in a['who']] == ['Сотрудник1 Сотрудник1 Отчество31', 'Сотрудник22 М. А.'] and 'Текстиль-Опт' in a['who'][0]['r'], a['who']
    assert a['dec'] == ['Цена 2027 г. — без повышения до 31.03.2027; отсрочка 30 дней.'], a.get('dec')
    assert a['agr'] == [{'x': 'Подписать дополнительное соглашение', 'who': 'Сотрудник6 С. Н.', 'due': '30.11.2026'},
                        {'x': 'Прислать образцы новых цветов', 'who': 'Сотрудник1 И. И.', 'due': '05.12.2026'}], a.get('agr')
    assert a['st'] == 'ok' and a['box'] == '1c@' and a['from'] == 'Сотрудник22 Сотрудник49'

b = it[F['f2']]
assert b['sup'] == 'ООО «Сталь-Центр»' and b['no'] == '3' and b['d'] == '2026-11-12', b                      # ответ на рассылку: поставщик из файла
assert [w['n'] for w in b['who']] == ['Сотрудник108 П. П.', 'Сидорова Анна Отчество8', 'Сотрудник6 С. Н.'], b['who']
assert 'Сталь-Центр' in b['who'][0]['r'] and 'Жилпромсервис' in b['who'][2]['r'], b['who']
assert len(b['dec']) == 2 and b['dec'][1] == 'Поставка в течение 5 рабочих дней после заявки, доставка за счёт поставщика.', b['dec']

c = it[F['f3']]
assert c['st'] == 'file' and c['why'] == 'скан без текста' and c['sup'] == 'ПК Поролон' and c['d'] == '2026-11-18' and c['dsrc'] == 'файл', c

d = it[F['f4']]
assert d['no'] == '7/26' and d['d'] == '2026-11-19' and d['sup'] == 'Газлифт' and d['st'] == 'ok', d      # тема письма — главнее текста
assert [w['n'] for w in d['who']] == ['Сотрудник118 К. К.', 'Сотрудник3 М. В.'] and d['dec'][0] == 'Скидка 4% при заказе от 500 шт.', d

o = it['b' * 24]                                                                                            # старая запись — карточка по теме письма
assert o['st'] == 'file' and o['why'] == 'файл уже убран с хостинга' and o['sup'] == 'ООО Старое' and o['sz'] == 10 and o['pv'] == PM.PARSE_V, o
assert F['f5'] not in pf and F['f7s'] not in pf                                                          # чужое письмо и картинка подписи — мимо
g = it[F['f7']]
assert g['st'] == 'file' and g['why'] == 'скан (фото)' and g['sup'] == 'Мебельторг' and g['dsrc'] == 'письмо' and g['d'] == '2026-11-22', g

# повторная присылка того же документа другим файлом — на портале одна карточка (последнее письмо)
open(L + '/state/arch_index.jsonl', 'a').write(json.dumps({'mid': 'm6', 't': '2026-11-23T09:00', 'f': 'ящик 1c@', 'fr': 'user41@example.org', 'n': 'Сотрудник3 Сотрудник49',
    's': 'Протокол переговоров — Газлифт', 'a': [put('f6', 'protokol (1).pdf', pdf_text(['ПРОТОКОЛ ПЕРЕГОВОРОВ № 7/26', 'Дата: 19.11.2026', 'Участники:',
                                                 'Сотрудник118 К. К., директор ООО «Газлифт-Рус»', 'Решение по итогам встречи:', '1. Скидка 4%.', 'Подписи']))]}, ensure_ascii=False) + '\n')
r = PM.run(L, print, jl, js, publish, publish_file, now)
Z = pub[-1][1]; ids = [x['id'] for x in Z['items']]
assert r['new'] == 1 and F['f6'] in ids and F['f4'] not in ids and len(S['prot.json']['items']) == len(Z['items']) + 1, (r, ids)
r2 = PM.run(L, print, jl, js, publish, publish_file, now)
assert [x for x in pub[-1][1]['items'] if x['id'] == F['f6']][0].get('resent') == 1                          # счётчик не растёт от прогона к прогону
# небезопасный файл — карточка без разбора, робот не падает
open(L + '/arch/files/' + 'c' * 24 + '.docx', 'wb').write(b'not a zip')
assert PM.text_of(L + '/arch/files/' + 'c' * 24 + '.docx')[1].startswith('небезопасный файл')
if os.environ.get('PROT_DUMP'): json.dump(pub[-1][1], open(os.environ['PROT_DUMP'], 'w'), ensure_ascii=False, indent=1)   # образец prot.bin — для проверки страницы
print('ALL OK', len(Z['items']), 'карточек;', 'бланк ПП 01 проверен' if HAS_TPL else 'бланка ПП 01 нет — пропущен')
