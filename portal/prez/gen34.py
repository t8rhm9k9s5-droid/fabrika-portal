"""python3 gen34.py код:i1,i2[:имя] … → /home/claude/fabrika/work/prez/hq/<код>_34.png — визуализация 3/4 (45°, чуть сверху, лицом вправо) по фото с сайта (индексы из idx.json)."""
import os, sys, json, time, base64
sys.path.insert(0, '/home/claude/fabrika/work/fsu'); sys.path.insert(0, '/home/claude/fabrika/work/prez')
import api_int as A, prez as P
from PIL import Image
S='REDACTED_B64_35'
idx=json.load(open(S+'ph/idx.json'))
ANG='/home/claude/fabrika/work/foto_34/standart-stul.png'
def ref(p):
    im=Image.open(p).convert('RGB'); im.thumbnail((768,768)); o=S+'ref_'+os.path.basename(p).split('.')[0]+'.jpg'; im.save(o,quality=85); return A.du(o)
def gen(code, ids):
    K={i:k for i,k,_,_ in idx[code]}; nm=P.card(code)['n']
    imgs=[ref(P.img(K[i],'')) for i in ids]+[ref(ANG)]
    n=len(ids)
    prompt=('Фото 1–%d — изделие «%s» нашего завода с разных сторон. Последнее фото — другой наш стул, снятый в нужном ракурсе (только как образец ракурса, его конструкцию не бери). '
     'Сделай студийную предметную фотографию изделия «%s» строго в таком же ракурсе, как на последнем фото: поворот ровно 45° так, что передний край сиденья смотрит в правый нижний угол кадра, '
     'спинка слева сзади, камера немного выше сиденья (взгляд сверху примерно 3/4). Строго сохрани конструкцию, форму, пропорции, материалы и цвета изделия с фото 1–%d: каркас, ножки или опору, '
     'подлокотники (если есть — оставь, если нет — не добавляй), обивку и её фактуру, швы, строчку. Ткань или экокожа должны хорошо читаться. Ничего не добавляй и не убирай. '
     'Фон чисто белый бесшовный, мягкая контактная тень. Без текста, логотипов и людей. Квадратный кадр, изделие целиком по центру, около 80 %% высоты кадра.') % (n,nm,nm,n)
    out='/home/claude/fabrika/work/prez/hq/%s_34.png'%code
    r={}
    for a in range(3):
        r=A.G.call('gptask',{'img':{'prompt':prompt,'images':imgs,'size':'1024x1024','quality':'high'}})
        if r.get('ok'): break
        time.sleep(15)
    if not r.get('ok'): return 'не принял: '+str(r)[:150]
    g={}
    for i in range(120):
        time.sleep(8); g=A.G.call('gptget',{'id':r['id']})
        if g.get('status') in ('completed','failed','cancelled','incomplete'): break
    if g.get('images'):
        open(out,'wb').write(base64.b64decode(g['images'][0]))
        open(A.SPEND,'a',encoding='utf-8').write(json.dumps({'t':time.strftime('%d.%m %H:%M'),'usd':A.PRICE,'what':'foto34 '+code})+'\n'); return 'готово'
    return 'не вышло: '+str(g.get('status'))+str(g.get('err'))[:150]
if __name__=='__main__':
    import concurrent.futures as CF
    jobs=[(a.split(':')[0],[int(x) for x in a.split(':')[1].split(',')]) for a in sys.argv[1:]]
    with CF.ThreadPoolExecutor(3) as ex:
        for j,s in zip(jobs,ex.map(lambda j: gen(*j),jobs)): print(j[0],s,flush=True)
