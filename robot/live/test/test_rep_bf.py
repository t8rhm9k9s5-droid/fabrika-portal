"""03.11.2026 ~20:40, Т. В.: «Отчёты из ящика 1c@ не забраны, на портале не отображены». Рассылки 1С «Реестр рекламаций» и «ТЗ в работе»
пришли в 1c@ 02.11 раньше, чем их стал пропускать фильтр отчётов (itm.report_like) — ящик письма прошёл, разбора не было,
st/recl.bin и st/tz1c.bin не появились. live.rep_1c_backfill дочитывает их из архива ящика. Данные — выдуманные; разбор файла (rep_1c.ingest)
подменён записью вызовов: здесь проверяется только отбор писем архива и позиция."""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

M = MH.make('smtp', 'imap', trap='refused')
live = MH.load_live(M)
sys.path.insert(0, M['C'])
import rep_1c as R1C
calls = []
def fake_ingest(subj, fn, data, sent_date, jload, jsave, log):
    calls.append((subj, fn, data, sent_date))
    return ('recl' if R1C.RECL_SUBJ.search(subj) else 'tz1c', R1C.asof_from(subj, sent_date))
R1C.ingest = fake_ingest

FL = M['FL']; os.makedirs(os.path.join(FL, 'arch', 'files'), exist_ok=True); os.makedirs(os.path.join(FL, 'state'), exist_ok=True)
def put(data):
    sha = hashlib.sha256(data).hexdigest()[:24]
    open(os.path.join(FL, 'arch', 'files', sha + '.xlsx'), 'wb').write(data); return sha
import io, zipfile
def xl(tag):
    """04.11.2026 (аудит 29.10, Ж4): файлы архива проходят safe_doc до разбора — нужна настоящая крошечная книга xlsx, а не просто байты"""
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w') as z: z.writestr('xl/worksheets/sheet1.xml', '<worksheet/>'); z.writestr('docProps/tag.txt', tag)
    return b.getvalue()
R, Z, S, X, OTHER, TZ5 = xl(b'recl-0211'), xl(b'tz-0211'), xl(b'sales-0211'), xl(b'recl-done'), xl(b'other'), xl(b'tz-0511')
rows = [
    {'f': 'ящик 1c@', 'u': 1, 't': '2026-11-02T06:00', 'fr': 'user2@example.org', 's': 'ТЗ в работе от 02.11.2026', 'a': [{'n': 'РеестрТехЗаданийClaude.xlsx', 'sha': put(Z), 'p': 1}]},
    {'f': 'ящик 1c@', 'u': 2, 't': '2026-11-02T14:44', 'fr': 'user2@example.org', 's': 'Реестр рекламаций от 02.11.2026', 'a': [{'n': 'Реестр рекламаций claude.xlsx', 'sha': put(R), 'p': 1}]},
    # ответ с «Реестр рекламаций» в теме, но с файлами продаж — не реестр
    {'f': 'ящик 1c@', 'u': 3, 't': '2026-11-02T15:52', 'fr': 'user43@example.org', 's': 'Ответ: Продажи 1С… и «Реестр рекламаций»', 'a': [{'n': 'Продажи в разрезе типов товаров за октябрь2.xlsx', 'sha': put(S), 'p': 1}]},
    # письмо уже разобрано при чтении ящика ('r') — не трогаем
    {'f': 'ящик 1c@', 'u': 4, 't': '2026-11-04T14:44', 'fr': 'user2@example.org', 's': 'Реестр рекламаций от 04.11.2026', 'r': ['recl 2026-11-04'], 'a': [{'n': 'Реестр рекламаций claude.xlsx', 'sha': put(X), 'p': 1}]},
    # чужой отправитель с похожей темой — не рассылка 1С
    {'f': 'ящик 1c@', 'u': 5, 't': '2026-11-02T16:00', 'fr': 'user12@example.org', 's': 'Re: Реестр рекламаций — вопрос', 'a': [{'n': 'список.xlsx', 'sha': put(OTHER), 'p': 1}]},
    # 04.11.2026 (аудит 29.10, Ж4): «xlsx», который не книга (не zip), — safe_doc не пускает к разбору
    {'f': 'ящик 1c@', 'u': 8, 't': '2026-11-02T18:00', 'fr': 'user2@example.org', 's': 'ТЗ в работе от 02.11.2026', 'a': [{'n': 'РеестрТехЗаданийClaude.xlsx', 'sha': put(b'not-a-zip'), 'p': 1}]},
    # вложение не сохранено (p нет) — пропуск без ошибки
    {'f': 'ящик 1c@', 'u': 6, 't': '2026-11-02T17:00', 'fr': 'user2@example.org', 's': 'ТЗ в работе от 01.11.2026', 'a': [{'n': 'big.xlsx', 'sha': 'f' * 24}]},
    {'f': 'ящик 1c@', 'u': 7, 't': '2026-11-02T09:00', 'fr': 'user2@example.org', 's': 'Складские остатки продукции ФАБРИКАНТ от 02.11.2026', 'a': []},
]
idx = os.path.join(FL, 'state', 'arch_index.jsonl')
with open(idx, 'w', encoding='utf-8') as f:
    for r in rows: f.write(json.dumps(r, ensure_ascii=False) + '\n')

r = live.rep_1c_backfill()
check(r['n'] == 2 and sorted(c[2] for c in calls) == sorted([R, Z]), 'архив 1c@: «ТЗ в работе» и «Реестр рекламаций» от 02.11 дочитаны')
check(all(c[3] == '2026-11-02' for c in calls), 'дата письма — из архива (02.11)')
check(S not in [c[2] for c in calls], 'файлы «Продажи в разрезе…» в письме с «Реестр рекламаций» в теме — не реестр')
check(X not in [c[2] for c in calls], 'письмо, уже разобранное при чтении ящика, не перечитывается')
check(OTHER not in [c[2] for c in calls], 'похожая тема от сотрудника — не рассылка 1С')
check(b'not-a-zip' not in [c[2] for c in calls], '04.11 (аудит Ж4): файл архива, который не книга xlsx, к разбору не попал')
bf = json.load(open(os.path.join(FL, 'state', 'rep_1c_bf.json'), encoding='utf-8'))
check(bf['pos'] == os.path.getsize(idx) and bf['v'] == live.REP_BF_V, 'позиция — конец архива')
n0 = len(calls)
check(live.rep_1c_backfill()['n'] == 0 and len(calls) == n0, 'повторный прогон — ничего не задваивает')
with open(idx, 'a', encoding='utf-8') as f: f.write('{"s": "Реестр рекламаций — оборванная стро')
check(live.rep_1c_backfill()['n'] == 0 and json.load(open(os.path.join(FL, 'state', 'rep_1c_bf.json')))['pos'] < os.path.getsize(idx), 'недописанная строка архива — дочитается позже')
with open(idx, 'a', encoding='utf-8') as f:
    f.write('ка"}\n' + json.dumps({'f': 'ящик 1c@', 'u': 9, 't': '2026-11-05T06:00', 'fr': 'user2@example.org', 's': 'ТЗ в работе от 05.11.2026',
                                    'a': [{'n': 'РеестрТехЗаданийClaude.xlsx', 'sha': put(TZ5), 'p': 1}]}, ensure_ascii=False) + '\n')
check(live.rep_1c_backfill()['n'] == 1 and calls[-1][2] == TZ5, 'дальше — только новые строки архива')
os.remove(os.path.join(FL, 'state', 'arch_index.jsonl'))
check(live.rep_1c_backfill()['state'] == 'нет архива', 'нет архива — без ошибки')
import itm as IT
check(IT.report_like('user6@example.org', 'Отзывы с магазинов Озон ПКС и Корягин', ['выгрузка отзывов 01.10-31.10 ПКС.xlsx']), 'выгрузка отзывов Ozon с user6@example.org — отчёт')
check('from:user6@example.org' in live.QUERY and live.QUERY.count('(') == live.QUERY.count(')'), 'поиск Gmail: выгрузка отзывов с user6@example.org, скобки сбалансированы')
print('test_rep_bf: %d проверок — ALL OK' % ok)
