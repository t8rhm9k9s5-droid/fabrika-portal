# «Фабрика» — наборы из сборки для конструктора отчётов (07.12.2026, Т. В.). Пишет build/rb/rb_tables.json; живые наборы страница берёт из st/*.bin.
# Конструктор отчётов: единые таблицы из данных портала (образец 07.12.2026). Формат: {id, name, src, asof, cols:[{k,t:'s'|'n'|'d',name}], rows:[[...]]}
import json
B='/home/claude/build/'
T=[]
s=json.load(open(B+'sales_plan_mgr/2026-12.json'))
T.append({'id':'sales_mgr','name':'Продажи: план и факт менеджеров','src':s['src'],'asof':s['asof'],
 'cols':[{'k':'office','t':'s','name':'Имя2'},{'k':'mgr','t':'s','name':'Менеджер'},{'k':'fact','t':'n','name':'Отгружено, ₽'},{'k':'plan','t':'n','name':'План месяца, ₽'},{'k':'need','t':'n','name':'Должно быть на дату, ₽'},{'k':'diff','t':'n','name':'Отставание, ₽'},{'k':'pct','t':'n','name':'% плана'}],
 'rows':[[r['g'].replace('Имя2 продаж в г. ','').replace('Имя2 продаж ',''),r['n'],round(r['fact']),r['plan'],round(r['need']),round(r['diff']),r['pct']] for r in s['rows']]})
b=json.load(open(B+'brak/brak.json')); rows=[]
for m in b['months']:
  for g in m['groups']:
    for who,q in g.get('by',[]): rows.append([m['month'],g['model'],who,q])
T.append({'id':'brak','name':'Брак: модели и виновные','src':b['src'],'asof':b['asof'],
 'cols':[{'k':'month','t':'s','name':'Месяц'},{'k':'model','t':'s','name':'Модель / группа'},{'k':'who','t':'s','name':'Виновный'},{'k':'bad','t':'n','name':'Брак, шт'}],'rows':rows})
T.append({'id':'brak_out','name':'Выпуск и брак по моделям','src':b['src'],'asof':b['asof'],
 'cols':[{'k':'month','t':'s','name':'Месяц'},{'k':'model','t':'s','name':'Модель / группа'},{'k':'out','t':'n','name':'Выпуск, шт'},{'k':'bad','t':'n','name':'Брак, шт'},{'k':'pct','t':'n','name':'% брака'}],
 'rows':[[m['month'],g['model'],g['out'],g['bad'],g['pct']] for m in b['months'] for g in m['groups']]})
v=json.load(open(B+'vi_report/vi_reviews.json'))
T.append({'id':'vi_rev','name':'Отзывы ВсеИнструменты по месяцам','src':v['src'],'asof':v['asof'],
 'cols':[{'k':'m','t':'s','name':'Месяц'},{'k':'n','t':'n','name':'Отзывов'},{'k':'avg','t':'n','name':'Средняя оценка'},{'k':'neg','t':'n','name':'Плохих (≤3★)'}],
 'rows':[[x['m'],x['n'],x['avg'],x['neg']] for x in v['months']]})
z=json.load(open(B+'rezervy/repeats.json')); h=z['old30']['head']
T.append({'id':'rez_old30','name':'Резервы старше 30 дней','src':z['src'],'asof':z['asof'],
 'cols':[{'k':'c%d'%i,'t':('n' if any(isinstance(r[i],(int,float)) for r in z['old30']['rows']) else 's'),'name':x} for i,x in enumerate(h)],'rows':z['old30']['rows']})
for t in T: t['src']=t['src'].replace('ЖПС','Жилпромсервис')
import os; os.makedirs(B+'rb',exist_ok=True); json.dump({'v':1,'tables':T},open(B+'rb/rb_tables.json','w'),ensure_ascii=False,separators=(',',':'))
print([(t['id'],len(t['rows'])) for t in T])
