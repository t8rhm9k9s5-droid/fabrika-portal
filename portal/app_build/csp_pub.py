"""09.12.2026 (ревью Gemini, п. 1): CSP открытых страниц хостинга (index.html, login.html, 404.html, menutest/) — без 'unsafe-inline'
и 'unsafe-eval': встроенные <script> разрешаются по хэшам sha256. Хэши считаются здесь по готовой сборке и подставляются вместо
__CSP_PUB_HASHES__ в <сборка>/.htaccess (шаблон — app_build/host/htaccess). Тот же разбор, что cspFor() в enc/enc_sw.js
(страницы после входа политику получают от Service Worker'а, он считает хэши сам).
   python3 csp_pub.py <папка сборки, напр. app_build/enc_reg>          — подставить
   python3 csp_pub.py --hashes <файл.html> …                             — только вывести хэши (проверки)"""
import base64, hashlib, os, re, sys

SCRIPT_RX = re.compile(r'<script\b([^>]*)>([\s\S]*?)</script[\s/>]', re.I)
JS_TYPE = re.compile(r'^\s*(|text/javascript|application/javascript|module|text/ecmascript|application/ecmascript)\s*$', re.I)
PH = '__CSP_PUB_HASHES__'


def hashes(html):
    out = []
    for m in SCRIPT_RX.finditer(html):
        a = m.group(1) or ''
        if re.search(r'(^|\s)src\s*=', a, re.I): continue
        ty = re.search(r'''(?:^|\s)type\s*=\s*["']?([^"'\s>]*)''', a, re.I)
        if ty and not JS_TYPE.match(ty.group(1)): continue
        code = re.sub(r'\r\n?', '\n', m.group(2))
        h = "'sha256-" + base64.b64encode(hashlib.sha256(code.encode('utf-8')).digest()).decode() + "'"
        if h not in out: out.append(h)
    return out


def pages(out):
    for n in ('index.html', 'login.html', '404.html'):
        p = os.path.join(out, n)
        if os.path.isfile(p): yield p
    for root, _, fs in os.walk(os.path.join(out, 'menutest')):
        for f in sorted(fs):
            if f.endswith('.html'): yield os.path.join(root, f)


def main():
    if sys.argv[1:2] == ['--hashes']:
        for p in sys.argv[2:]: print(p, ' '.join(hashes(open(p, encoding='utf-8').read())))
        return
    out = sys.argv[1]
    ht = os.path.join(out, '.htaccess')
    t = open(ht, encoding='utf-8').read()
    if t.count(PH) != 1: sys.exit('csp_pub: в %s нет (или больше одной) метки %s' % (ht, PH))
    H = []
    for p in pages(out):
        for h in hashes(open(p, encoding='utf-8').read()):
            if h not in H: H.append(h)
    lg = os.path.join(out, 'login.html')
    if os.path.isfile(lg) and not hashes(open(lg, encoding='utf-8').read()): sys.exit('csp_pub: в login.html не найдено встроенных скриптов — разбор сломан')
    open(ht, 'w', encoding='utf-8').write(t.replace(PH, ' '.join(H)))
    print('csp_pub: %d хэшей встроенных скриптов открытых страниц -> .htaccess' % len(H))


if __name__ == '__main__':
    main()
