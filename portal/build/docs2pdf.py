"""«Фабрика» — PDF-копии документов Word/Excel для просмотра внутри портала (28.10.2026, пользователь: «при открытии файла нет кнопки
назад, и её много где нет» — docx/xlsx на iPhone/iPad открывались системным просмотром без выхода обратно).
Для каждого .doc/.docx/.xls/.xlsx в /home/claude/library/raw/** делает рядом <файл>.pdf (LibreOffice --headless), если PDF нет или он старше
исходника. Портал открывает PDF в своём просмотрщике (assets/pdfview.js, «‹ Назад» всегда сверху), исходник — кнопкой «Word»/«Excel».
Запуск — из build_site.py перед копированием library/ (или руками: python3 docs2pdf.py [--force])."""
import os, subprocess, sys, tempfile, shutil, time

RAW = '/home/claude/library/raw'
EXT = ('.doc', '.docx', '.xls', '.xlsx', '.rtf', '.odt', '.ods', '.ppt', '.pptx')
force = '--force' in sys.argv


def fit_xlsx(src, out):
    """Excel: каждый лист — по ширине одной страницы (альбомная), иначе широкая таблица режется на десятки страниц (прайс — 193 стр.)"""
    try:
        import openpyxl
        wb = openpyxl.load_workbook(src)
        for ws in wb.worksheets:
            ws.page_setup.orientation = 'landscape'; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
            ws.sheet_properties.pageSetUpPr.fitToPage = True
            ws.print_options.horizontalCentered = True
            ws.page_margins.left = ws.page_margins.right = 0.4; ws.page_margins.top = ws.page_margins.bottom = 0.5
            # 29.11.2026 (агент dokumenty): отступ подвала (часто 0,75″) больше нижнего поля 0,5″ — LibreOffice тогда не печатает подвал,
            #   и номер ФАБ из подвала Excel не попадал в PDF для просмотра. Подвал/шапка — внутри полей.
            ws.page_margins.bottom = 0.6; ws.page_margins.header = 0.2; ws.page_margins.footer = 0.25
        tmp = os.path.join(out, os.path.basename(src)); wb.save(tmp); return tmp
    except Exception:
        return src


def convert(src, dst):
    out = tempfile.mkdtemp(prefix='d2p_')
    try:
        env = dict(os.environ, HOME=out, FONTCONFIG_FILE=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts.conf'))   # 10.12.2026: HOME подменён — без этого пропадал фирменный шрифт, ☐ рисовались как ☒ (шрифты ищет fonts.conf: /root/.local/share/fonts, без IPAGothic)
        inp = fit_xlsx(src, out) if src.lower().endswith('.xlsx') else src
        if src.lower().endswith('.xls'):                                   # 13.11.2026, Т. В. («нулевые позиции» в отчётах Сотрудник4): старый .xls не
            subprocess.run(['soffice', '--headless', '--norestore', '--convert-to', 'xlsx', '--outdir', out, src],   #   вписывался по ширине —
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180, env=env)                  #   недели уходили на другие листы,
            x = os.path.join(out, os.path.splitext(os.path.basename(src))[0] + '.xlsx')                                #   строки выглядели пустыми.
            if os.path.exists(x): inp = fit_xlsx(x, os.path.join(out, 'fit')) if os.makedirs(os.path.join(out, 'fit'), exist_ok=True) is None else x
        r = subprocess.run(['soffice', '--headless', '--norestore', '--convert-to', 'pdf', '--outdir', out, inp],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180, env=env)
        got = os.path.join(out, os.path.splitext(os.path.basename(src))[0] + '.pdf')
        if os.path.exists(got) and os.path.getsize(got) > 500:
            shutil.move(got, dst); return True, ''
        return False, (r.stderr or r.stdout).decode('utf-8', 'replace')[-300:]
    except Exception as e:
        return False, '%s %s' % (e.__class__.__name__, str(e)[:200])
    finally:
        shutil.rmtree(out, ignore_errors=True)


# 29.11.2026, решение Т. В. (аудит документов, вопрос 1): договоры — формы юриста; Word для 1С не трогаем,
#   а PDF для просмотра на портале (dogovory/<файл>.pdf) — на фирменном листе с номером ФАБ на каждом листе (brand_all.brand_pdf).
_BA = []
def _ba():
    if not _BA:
        import importlib.util
        sp = importlib.util.spec_from_file_location('brand_all', '/home/claude/build/brand_all.py'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); _BA.append(m)
    return _BA[0]


def brand_dog(src, dst):
    import json, re
    BA = _ba()
    if BA.has_mark(dst): return False
    rel = os.path.relpath(src, RAW)
    try: D = json.load(open('/home/claude/library/dogovory.json', encoding='utf-8'))
    except Exception: D = {'items': [], 'ents': []}
    ents = {e['k']: e['t'] for e in D.get('ents', [])}
    it = next((x for x in D.get('items', []) if x.get('file') == 'raw/' + rel), None)
    k = (it or {}).get('ent') or rel.split('/')[-1].split('_')[0]
    ent = {'zps': ('zps', 'ЗАО «Жилпромсервис»'), 'fts': ('fts', 'ООО «Фабрика торговых систем»'), 'pks': ('fab', 'ООО «Промкомплектсервис»')}.get(k, ('fab', 'ГК «Фабрикант»'))
    title = ((it or {}).get('title') or BA.pretty(rel)) + (' — ' + ents[k] if it and k in ents and k != 'all' else '')
    # 10.12.2026 (ревью P4-28): чистка шапки (no800) и оформление — на временной копии; dst заменяется только при полном успехе.
    #   Раньше после сбоя brand_pdf файл оставался уже «вычищенным» без метки, и повторный запуск стирал следующую строку реквизитов.
    work = dst + '.work.pdf'; tmp = dst + '.brand.pdf'
    try:
        shutil.copyfile(dst, work)
        BA.no800_pdf(work)
        fab = BA.fabno(rel)
        try:                                                     # 29.11.2026: номер уже в подвале самой формы (Word) — второй раз не ставим
            import pymupdf
            _d = pymupdf.open(work)
            if fab and all(fab in pg.get_text() for pg in _d): fab = None
            _d.close()
        except Exception: pass
        BA.brand_pdf(work, tmp, title, ent, False, fab)
        os.replace(tmp, dst); return True
    finally:
        for _t in (work, tmp, work + '.n8.pdf'):
            try: os.remove(_t)
            except OSError: pass


def main():
    n = done = fail = 0; errs = []
    t0 = time.time()
    for root, _, files in os.walk(RAW):
        for f in sorted(files):
            if not f.lower().endswith(EXT) or f.startswith('~$'): continue
            src = os.path.join(root, f); dst = src + '.pdf'
            if os.path.exists(os.path.splitext(src)[0] + '.pdf'): continue      # 30.10: перевыпуск ИИ (library/raw/reissue) — свой PDF рядом, копия не нужна
            n += 1
            rel = os.path.relpath(src, RAW); dog = rel.startswith('dogovory/') and '/_' not in rel
            if not force and os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                if dog:
                    try: brand_dog(src, dst) and print('  бланк + ФАБ:', rel)
                    except Exception as e: errs.append((rel, 'бланк: %s' % e))
                continue
            ok, err = convert(src, dst)
            if ok and dog:
                try: brand_dog(src, dst); print('  бланк + ФАБ:', rel)
                except Exception as e: errs.append((rel, 'бланк: %s' % e))
            if ok: done += 1
            else: fail += 1; errs.append((os.path.relpath(src, RAW), err))
    print('docs2pdf: office-файлов', n, 'сделано PDF', done, 'ошибок', fail, 'за', round(time.time() - t0), 'с')
    for p, e in errs: print('  !', p, e)
    return fail


if __name__ == '__main__':
    sys.exit(1 if main() else 0)
