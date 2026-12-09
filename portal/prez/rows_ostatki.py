import zipfile, io, openpyxl, glob, os, json, collections as C
S='/home/claude/fabrika/work/prez/out'
def load(f):
    z=zipfile.ZipFile(f); b=io.BytesIO(); zo=zipfile.ZipFile(b,'w')
    for n in z.namelist(): zo.writestr('xl/sharedStrings.xml' if n.lower()=='xl/sharedstrings.xml' else n, z.read(n))
    zo.close(); b.seek(0); return openpyxl.load_workbook(b,data_only=True).worksheets[0]
def parse(f):
    ws=load(f); cur=[None]*4; got=C.Counter(); meta={}
    for i,r in enumerate(ws.iter_rows(values_only=True),1):
        if i<6 or not any(c is not None for c in r): continue
        L=ws.row_dimensions[i].outline_level
        if L>3: continue
        cur[L]=r[0]
        for k in range(L+1,4): cur[k]=None
        if L==3: k=(cur[0],cur[2],cur[3]); got[k]+=r[7] or 0; meta[k]=cur[1]
    return got,meta
R='/home/claude/fabrika/work/'
files=sorted(glob.glob(R+'rezervy_0412/daily/2026-*.xlsx'))+sorted(glob.glob(R+'ftp_reports/2026-12-0*/Товары на складах за месяц вчерашним днём claude.xlsx'))
def d(f): 
    b=os.path.basename(f)
    return b[:10] if b.startswith('2026') else f.split('/')[-2]
files=[f for f in files if d(f)>=__import__('datetime').date.fromisoformat(max(d(x) for x in files)).replace(day=1).isoformat() or d(f)>=(__import__('datetime').date.fromisoformat(max(d(x) for x in files))-__import__('datetime').timedelta(days=30)).isoformat()]
seen={}
for f in files: seen[d(f)]=f
files=[seen[k] for k in sorted(seen)]
print([d(f) for f in files])
# 08.12.2026, Т. В.: «Тип Б — это то, что давно стоит, почему там ликвидные позиции?» Минимум остатка за 30 дней считал «лежащим»
# и то, что продали и снова завезли (Изо, Стандарт). Теперь — по FIFO: лежит больше 30 дней = остаток на начало периода
# минус всё, что ушло за период (сумма дневных снижений остатка — нижняя оценка отгрузок), но не больше минимума за период.
snaps=[]; meta={}
for f in files:
    g,m=parse(f); snaps.append(g); meta.update(m)
got=snaps[-1]; keys=set().union(*[s.keys() for s in snaps]); aged={}
for k in keys:
    seq=[s.get(k,0) for s in snaps]
    aged[k]=max(0,min(min(seq), seq[0]-sum(max(0,a-b) for a,b in zip(seq,seq[1:]))))
rowsA=[[k[0],meta.get(k),k[1],k[2],v] for k,v in got.items() if v>0]
rowsB=[[k[0],meta.get(k),k[1],k[2],v] for k,v in aged.items() if v>0]
import sys
OUT=sys.argv[1] if len(sys.argv)>1 else S
json.dump(rowsA,open(OUT+'/rows_A.json','w'),ensure_ascii=False)
json.dump(rowsB,open(OUT+'/rows_B.json','w'),ensure_ascii=False)
print(len(files),len(rowsA),sum(r[4] for r in rowsA),len(rowsB),sum(r[4] for r in rowsB))
