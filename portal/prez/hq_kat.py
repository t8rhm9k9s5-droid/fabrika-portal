import os, sys, json, time, base64
sys.path.insert(0, '/home/claude/fabrika/work/fsu'); import api_int as A
from PIL import Image
src='/home/claude/fabrika/src/Исходники/build/fsu/n/i/ed28a6c4a9154dcbv2.webp'
t='hq/_src/kataloniya-g.png'; Image.open(src).convert('RGB').save(t)
out='hq/kataloniya-g_34.png'
prompt=('Фото — заводской снимок стула «Каталония G» анфас: мягкое цельное сиденье-оболочка в розово-бежевой ткани, хромированная пятилучевая крестовина на чёрных роликах, газлифт. '
 'Сделай студийную предметную фотографию ЭТОГО ЖЕ стула в ракурсе 3/4: стул повёрнут примерно на 45° так, что сиденье смотрит вправо от зрителя, камера чуть выше сиденья. '
 'Строго сохрани форму оболочки, толщину, цвет и фактуру ткани, ярлык сбоку спинки, крестовину, ролики и пропорции. Ничего не добавляй (без подлокотников, рычагов, подушек) и не убирай. '
 'Фон чисто белый бесшовный, мягкая контактная тень. Без текста, логотипов и людей. Квадратный кадр, стул целиком по центру, около 80 % высоты кадра.')
if A.spent()+A.PRICE>A.CAP: sys.exit('лимит')
r=A.G.call('gptask',{'img':{'prompt':prompt,'images':[A.du(t)],'size':'1024x1024','quality':'high'}}); print('task',r.get('ok'))
g={}
for i in range(120):
    time.sleep(8); g=A.G.call('gptget',{'id':r['id']})
    if g.get('status') in ('completed','failed','cancelled','incomplete'): break
if g.get('images'):
    open(out,'wb').write(base64.b64decode(g['images'][0]))
    open(A.SPEND,'a',encoding='utf-8').write(json.dumps({'t':time.strftime('%d.%m %H:%M'),'usd':A.PRICE,'what':'prais hq kataloniya-g 3/4'})+'\n'); print('готово')
else: print('не вышло',g.get('status'),str(g.get('err'))[:200])
