"""Тест отзывов Ozon (02.11.2026): ozon.reviews — /v1/review/count + /v1/review/list (2 страницы, новые первыми), без доступа — ok False,
ошибка отзывов не портит склады/отправления/остатки; был доступ и сбой — прежние отзывы с пометкой stale."""
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ozon as OZ
ok = 0
def check(c, m):
    global ok; assert c, m; ok += 1; print('  ✓', m)
MODE = {'rev': 'ok'}
seen = []
def call(cid, key, path, body, timeout=25):
    seen.append(path)
    if path.startswith('/v1/review/'):
        if MODE['rev'] == 'deny': raise OZ.OzonError(path + ' 403 You need Premium Plus subscription')
        if path == '/v1/review/count': return {'total': 250, 'processed': 240, 'unprocessed': 10}
        if path == '/v1/review/list':
            assert 20 <= body['limit'] <= 100 and body['sort_dir'] == 'DESC' and body['status'] == 'ALL'
            if not body['last_id']:
                return {'has_next': True, 'last_id': 'r100', 'reviews': [{'id': 'r%d' % i, 'sku': 111, 'rating': 5 if i % 4 else 2, 'status': 'UNPROCESSED' if i < 6 else 'PROCESSED',
                        'published_at': '2026-11-0%dT10:00:00Z' % (1 + i % 2), 'text': '  Отличный\n стул ' * 60, 'comments_amount': 0} for i in range(100)]}
            return {'has_next': True, 'last_id': 'r200', 'reviews': [{'id': 's%d' % i, 'sku': 222, 'rating': 4, 'status': 'PROCESSED', 'published_at': '2026-10-01T10:00:00Z', 'text': 'ок'} for i in range(100)]}
    if path in ('/v2/warehouse/list',): return {'result': [{'warehouse_id': 1, 'name': 'Поляны', 'status': 'created'}]}
    if path == '/v4/posting/fbs/list': return {'postings': [{'posting_number': '1-1', 'status': 'delivering', 'products': [{'sku': 111, 'offer_id': 'A', 'name': 'Стул Самба', 'quantity': 1, 'price': '990'}]}], 'has_next': False}
    if path == '/v4/product/info/stocks': return {'items': [{'offer_id': 'A', 'product_id': 9, 'stocks': [{'type': 'fbs', 'present': 3, 'reserved': 0}]}], 'cursor': ''}
    raise AssertionError(path)
OZ.call = call
r = OZ.reviews('1', 'k', {'111': 'Стул Самба'})
check(r['ok'] and r['count'] == {'total': 250, 'processed': 240, 'unprocessed': 10}, 'count: всего / обработано / не обработано')
check(r['n'] == 200 and seen.count('/v1/review/list') == 2, 'list: не больше 2 страниц по 100')
check(len(r['list'][0]['text']) == 500 and '\n' not in r['list'][0]['text'] and r['list'][0]['name'] == 'Стул Самба', 'текст ≤ 500 знаков в одну строку, название товара по sku')
check(r['new'] == 6 and r['neg_new'] == 2 and r['oldest_new'] == '2026-11-01T10:00:00Z', 'новые без обработки 6, из них с оценкой ≤ 3 — 2, самый старый')
check(4.0 < r['avg'] < 4.5, 'средняя оценка')
check(not any(k in json.dumps(r['list'][0], ensure_ascii=False) for k in ('author', 'user', 'phone')), 'без данных покупателя')
MODE['rev'] = 'deny'
r2 = OZ.reviews('1', 'k')
check(r2 == {'ok': False, 'err': '/v1/review/count 403 You need Premium Plus subscription'}, 'нет подписки → ok False и ответ Ozon')
# run(): отзывы без доступа — остальное ok; был доступ → сбой: прежние с пометкой
T = tempfile.mkdtemp(); L = os.path.join(T, 'L'); os.makedirs(L)
open(os.path.join(L, 'ozon_pks'), 'w').write('client_id=123\napi_key=0f0f0f0f-0000-1111-2222-900000112\n')
S = {}; PUB = {}
jl = lambda n, d=None, **kw: json.loads(json.dumps(S.get(n, d)))
def js(n, v): S[n] = json.loads(json.dumps(v))
def pub(n, v): PUB[n] = json.loads(json.dumps(v))
iso = lambda d: d.strftime('%Y-%m-%dT%H:%M')
res = OZ.run(L, lambda *a: None, jl, js, pub, iso)
check(res['state'] == 'ok' and PUB['oz.bin']['rev']['ok'] is False and 'нет:' in res['rev'], 'run: нет доступа к отзывам — склады/заказы/остатки ok, в oz.bin rev.ok False')
MODE['rev'] = 'ok'; S['ozon.json']['ts'] = 0
res = OZ.run(L, lambda *a: None, jl, js, pub, iso)
check(PUB['oz.bin']['rev']['ok'] and PUB['oz.bin']['rev']['n'] == 200 and S['ozon_data.json']['rev']['ok'], 'run: доступ есть — отзывы в oz.bin и в ozon_data.json')
MODE['rev'] = 'deny'; S['ozon.json']['ts'] = 0
res = OZ.run(L, lambda *a: None, jl, js, pub, iso)
check(PUB['oz.bin']['rev']['ok'] and PUB['oz.bin']['rev']['stale'].startswith('/v1/review/count 403'), 'run: был доступ, сбой — прежние отзывы с пометкой stale')
print('ALL OK', ok)
