# 07.12.2026, Т. В. (опрос «Сначала тестовая страница»): главная в один экран — homet.html рядом с нынешней home.html.
# Те же данные и скрипты, что у главной; меняется только раскладка: 6 плиток → сразу отчёт, один список «Требует внимания»
# (туда же «Щекотливое»), «Мои отчёты» (сохранённое + конструктор), сетка разделов; «Пульс фабрики» и большая карта скрыты (их цифры — в плитках).
import re
GO = {'pkSales': 'sales.html#planm', 'pkProd': 'staff.html#s-pf', 'pkAllwh': 'stock.html#s-whs', 'pkOmts': 'omts.html#s-hist', 'pkRecl': 'sales.html#recl', 'pkOnl': 'sales.html#online'}
CSS = '''<style id="homet-css">
/* тестовая главная 07.12.2026 */
#fhTop,.fh-cols>section[aria-labelledby="mapH"]{display:none!important}
.fh-cols{display:block!important}
#fhSens{margin-top:0}
#secs li:has(> a[href="plan.html"]),#secs li:has(> a[href="index.html"]),#secs li:has(> a[href="cams.html"]){display:none}
.ht-note{margin:4px 0 10px;padding:8px 12px;border-radius:12px;background:var(--ios-fill,rgba(120,120,128,.12));font-size:14px;color:var(--ios-2)}
.ht-note a{color:var(--ios-blue)}
#htMy .igroup a{display:flex;justify-content:space-between;align-items:center;padding:12px 14px;text-decoration:none;color:inherit}
#htMy .igroup a small{color:var(--ios-2);display:block;font-size:13px}
</style>'''
MY = '''<section id="htMy" aria-labelledby="htMyH"><div class="fh-cap"><h2 id="htMyH">Мои отчёты</h2><a class="fh-all" href="razdel.html#saved">Сохранённое</a></div>
<div class="igroup"><a href="konstruktor.html"><span><b>Конструктор отчётов</b><small>свой отчёт из данных портала, сохранённые отчёты — там же</small></span><span class="ichev" aria-hidden="true"></span></a></div></section>'''
def make(h):
    for k, u in GO.items():
        # 07.12.2026: плитка ведёт в отчёт, но остаёмся в её разделе (data-sec — site.js, «раздел, откуда пришли»)
        h = re.sub(r'(<a class="pk" id="%s" href=")razdel\.html#(\w+)"' % k, r'\g<1>%s" data-sec="\g<2>"' % u, h, count=1)
        h = re.sub(r'(<a class="pk" id="%s" href=")[^"]*"' % k, r'\g<1>%s"' % u, h, count=1)
    h = h.replace('<p class="fh-sub fh-date" id="fhSub"></p>', '<p class="fh-sub fh-date" id="fhSub"></p>\n  <p class="ht-note">Тестовая главная: плитка ведёт сразу в отчёт. <a href="home.html">Вернуться к нынешней</a></p>', 1)
    # «Щекотливое» — сразу над «Требует внимания», «Мои отчёты» — перед разделами
    m = re.search(r'\s*<!-- 21\.11\.2026, Т\. В\. \(аудит, вариант «Пульт»\).*?</section>', h, re.S)
    if m:
        sens = m.group(0); h = h.replace(sens, '', 1)
        h = h.replace('<div class="fh-cols">', '<div class="fh-cols">' + sens, 1)
    h = h.replace('<section class="fh-secs-wide"', MY + '\n  <section class="fh-secs-wide"', 1)
    h = h.replace('</head>', CSS + '</head>', 1) if '</head>' in h else CSS + h
    h = h.replace('<title>Фабрика</title>', '<title>Фабрика — главная (тест)</title>', 1)
    return h
