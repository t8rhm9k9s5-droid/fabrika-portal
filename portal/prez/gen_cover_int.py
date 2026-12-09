"""Интерьер для обложки рассылки остатков (Т. В. 03.12.2026): на обложке — модель с наибольшим остатком склада, в ходовом исполнении,
3/4 (45°, чуть сверху), лицом ВЛЕВО (к тексту), реальный офисный интерьер. python3 gen_cover_int.py ключ "исполнение" "сцена" фото-образец… → hq/cover_<ключ>.png"""
import os, sys, json, time, base64
sys.path.insert(0, '/home/claude/fabrika/work/fsu'); sys.path.insert(0, '/home/claude/fabrika/work/prez')
import api_int as A
from PIL import Image
def du(p):
    im = Image.open(p).convert('RGB'); im.thumbnail((768, 768)); o = 'REDACTED_B64_36' + os.path.basename(p).split('.')[0] + '.jpg'; im.save(o, quality=85); return A.du(o)
def gen(key, variant, scene, refs, model='Изо'):
    out = '/home/claude/fabrika/work/prez/hq/cover_%s.png' % key
    prompt = ('Фото-образцы — стул «%s» нашего завода (конструкция и материалы). Сделай реалистичную фотографию интерьера: %s. '
              'В кадре один стул «%s» в исполнении: %s — строго та же конструкция, что на образцах: прямоугольные мягкие сиденье и спинка, каркас из овальной трубы, '
              'четыре ножки, подлокотников нет, ткань с мелкой фактурой хорошо видна. Стул стоит в ракурсе 3/4: повёрнут ровно на 45° так, что передний край сиденья смотрит в ЛЕВЫЙ нижний угол кадра, '
              'спинка справа сзади; камера немного выше сиденья. Стул на переднем плане, справа от центра, занимает около 55 %% высоты кадра, виден целиком. Реальный масштаб относительно мебели вокруг. '
              'Дневной свет, без людей, без текста и логотипов. Вертикальный кадр.') % (model, scene, model, variant)
    imgs = [du(p) for p in refs]
    r = {}
    for a in range(3):
        r = A.G.call('gptask', {'img': {'prompt': prompt, 'images': imgs, 'size': '1024x1536', 'quality': 'high'}})
        if r.get('ok'): break
        time.sleep(15)
    if not r.get('ok'): return 'не принял'
    g = {}
    for i in range(150):
        time.sleep(8); g = A.G.call('gptget', {'id': r['id']})
        if g.get('status') in ('completed', 'failed', 'cancelled', 'incomplete'): break
    if g.get('images'):
        open(out, 'wb').write(base64.b64decode(g['images'][0]))
        open(A.SPEND, 'a', encoding='utf-8').write(json.dumps({'t': time.strftime('%d.%m %H:%M'), 'usd': A.PRICE, 'what': 'cover int ' + key}) + '\n'); return 'готово'
    return 'не вышло: %s %s' % (g.get('status'), str(g.get('err'))[:120])
if __name__ == '__main__':
    import concurrent.futures as CF
    S = 'REDACTED_B64_35'
    import prez as P
    idx = json.load(open(S + 'ph/idx.json')); K = {i: k for i, k, _, _ in idx['izo-stul-1944805354']}
    bl = ['/home/claude/fabrika/work/foto_34/izo-stul-1944805354.png', P.img(K[15], '')]
    ch = [P.img(K[0], ''), P.img(K[16], '')]
    jobs = [
     ('ryazan', 'чёрная мебельная ткань ТК-1, чёрный матовый металлический каркас', 'светлый современный офис рядом с рабочими столами с белой столешницей и серыми металлическими опорами, большое окно, ровный холодный дневной свет, серый пол', bl),
     ('krasnodar', 'чёрная мебельная ткань ТК-1, чёрный матовый металлический каркас', 'светлая переговорная южного офиса: белые стены, длинный стол на металлических опорах, жалюзи, яркое солнце из окна, светлый пол из керамогранита', bl),
     ('moskva', 'чёрная мебельная ткань ТК-1, хромированный блестящий каркас', 'зона ожидания современного московского бизнес-центра: стеклянные перегородки, бетонные серые стены, светлый пол, вид на город в окне', ch),
    ]
    with CF.ThreadPoolExecutor(3) as ex:
        for j, s in zip(jobs, ex.map(lambda j: gen(*j), jobs)): print(j[0], s, flush=True)
