# Проверка калькулятора (25.11.2026, слово Т. В.): сохранённый расчёт при открытии закрыт и показан сжато. Без сети — ответы подменяются.
import json, sys
from playwright.sync_api import sync_playwright
frag = open('/home/claude/build/calc_frag.html', encoding='utf-8').read()
P = json.load(open('/home/claude/fabrika/work/calc/prices.json')); B = json.load(open('/home/claude/fabrika/work/calc/base.json'))
html = '<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>' + frag + '</body></html>'
errs = []; bad = []
def ck(name, cond, got=''):
    print(('✓ ' if cond else '✗ ') + name + ('' if cond else ' — ' + str(got)[:300]))
    if not cond: bad.append(name)
VIS = "()=>{const v=e=>!!(e.offsetWidth||e.offsetHeight||e.getClientRects().length);const L=document.getElementById('left');return {secs:[...L.querySelectorAll('section[data-sec]')].filter(v).map(s=>s.dataset.sec),rows:[...L.querySelectorAll('section[data-sec] tbody tr')].filter(v).length,enabled:[...L.querySelectorAll('input,select,textarea')].filter(e=>!e.disabled).length,note:!!document.getElementById('roNote'),open:!!document.getElementById('roOpen'),ths:[...L.querySelectorAll('section[data-sec=\"hw\"] thead th, section[data-sec] thead th')].filter(v).length,proj:document.getElementById('project').disabled,w:document.documentElement.scrollWidth<=window.innerWidth+1}}"
with sync_playwright() as p:
    b = p.chromium.launch()
    for nm, vp, mob in (('ПК', {'width': 1440, 'height': 900}, False), ('телефон', {'width': 390, 'height': 844}, True)):
        ctx = b.new_context(viewport=vp, is_mobile=mob, has_touch=mob, device_scale_factor=1); pg = ctx.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        def handle(route):
            u = route.request.url
            if u.startswith('http://stub/'): return route.fulfill(status=200, content_type='text/html; charset=utf-8', body=html)
            if 'op=data' in u: return route.fulfill(status=200, content_type='application/json', body=json.dumps({'r': {'v': 'new', 'prices': P, 'base': B}}, ensure_ascii=False))
            if 'op=list' in u: return route.fulfill(status=200, content_type='application/json', body='{"error":"нет общего списка"}')
            if 'op=cfList' in u: return route.fulfill(status=200, content_type='application/json', body='{"error":"нет"}')
            route.abort()
        pg.route('**/*', handle); pg.add_init_script("try{if(!sessionStorage.getItem('seeded')){localStorage.clear();localStorage.setItem('mebcalc2.key','\"test\"');sessionStorage.setItem('seeded','1')}}catch(e){}")
        pg.goto('http://stub/calc.html'); pg.wait_for_timeout(2500)
        # новый расчёт: две позиции базы и количество
        k = pg.evaluate("()=>{const i=document.querySelector('section[data-sec=\"base\"] input[data-f=\"key\"]');return i?i.id:''}")
        key = B[0][0] if isinstance(B[0], list) else ''
        pg.fill('#' + k, str(key)); pg.dispatch_event('#' + k, 'change'); pg.fill('#' + k.replace('_key', '_q'), '3'); pg.dispatch_event('#' + k.replace('_key', '_q'), 'input'); pg.wait_for_timeout(300)
        a = pg.evaluate(VIS); ck(nm + ': новый расчёт открыт для правки', a['enabled'] > 20 and not a['note'] and not a['proj'], a)
        cost0 = pg.inner_text('#dCost')
        pg.click('#btnSave'); pg.wait_for_timeout(300)
        a = pg.evaluate(VIS); ck(nm + ': после «Сохранить» в том же сеансе правка остаётся', a['enabled'] > 20 and not a['note'], a)
        pg.click('#btnList'); pg.wait_for_timeout(300); pg.click('[data-open]'); pg.wait_for_timeout(400)
        a = pg.evaluate(VIS); ck(nm + ': только что созданный — открыт (сеанс создания)', a['enabled'] > 20, a)
        pg.reload(); pg.wait_for_timeout(2500)
        a = pg.evaluate(VIS)
        ck(nm + ': после перезагрузки сохранённый расчёт закрыт', a['enabled'] == 0 and a['note'] and a['proj'], a)
        ck(nm + ': сжато — один раздел и одна строка', a['secs'] == ['base'] and a['rows'] == 1, a)
        ck(nm + ': кнопки «Открыть для правки» у не-администратора нет', not a['open'], a)
        ck(nm + ': итог тот же', pg.inner_text('#dCost') == cost0, (pg.inner_text('#dCost'), cost0))
        ck(nm + ': страница не шире экрана', a['w'], a)
        hid = pg.evaluate("()=>{const s=document.querySelector('section[data-sec=\"base\"]');const v=e=>!!(e.offsetWidth||e.offsetHeight);return [...s.querySelectorAll('thead th')].filter(v).map(t=>t.textContent.trim())}")
        ck(nm + ': пустые колонки убраны (длина, ширина), рабочие на месте', 'Длина, мм' not in hid and 'Ширина, мм' not in hid and 'Позиция' in hid and 'Сумма, ₽' in hid, hid)
        pg.screenshot(path='/home/claude/fabrika/work/calc/ro_%s.png' % ('pc' if not mob else 'ph'), full_page=False)
        pg.click('#btnSave'); pg.wait_for_timeout(300)
        ck(nm + ': «Сохранить» в закрытом расчёте не меняет его', 'Расчёт закрыт' in pg.inner_text('#toast'), pg.inner_text('#toast'))
        pg.click('#roCopy'); pg.wait_for_timeout(400)
        a = pg.evaluate(VIS); ck(nm + ': «Сотрудник2 расчёт на основе этого» — открыт для правки, копия', a['enabled'] > 20 and not a['note'] and '(копия)' in pg.input_value('#project'), a)
        n = pg.evaluate("()=>JSON.parse(localStorage.getItem('mebcalc2.saved')).length"); ck(nm + ': исходный расчёт на месте, один', n == 1, n)
        # администратор портала: кнопка «Открыть для правки»
        pg.click('#btnList'); pg.wait_for_timeout(300); pg.click('[data-open]'); pg.wait_for_timeout(400)
        pg.evaluate("()=>{window.T14Acct={me:()=>({role:'admin'})};renderLeft()}"); pg.wait_for_timeout(300)
        a = pg.evaluate(VIS); ck(nm + ': администратор видит «Открыть для правки»', a['open'] and a['enabled'] == 0, a)
        pg.click('#roOpen'); pg.wait_for_timeout(300); a = pg.evaluate(VIS); ck(nm + ': после команды администратора расчёт правится', a['enabled'] > 20 and not a['note'], a)
        ctx.close()
    b.close()
ck('ошибок страницы нет', not errs, errs[:3])
print('ИТОГ:', 'успешно' if not bad else 'ПРОВАЛЫ: %d' % len(bad)); sys.exit(1 if bad else 0)
