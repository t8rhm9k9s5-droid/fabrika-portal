# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — разовая передача файлов с хостинга на Google Диск 1c@ (папка «Фабрика — портал/<sub>») по заданию из пакета кода
(29.10.2026: выгрузка чата «Fabrikant UZ» для разбора в Excel — без скачивания на компьютер). code/drive_put.json:
28.11.2026: задание с "make": "srv_copy" — файл st/exp_*.bin сначала делает srv_copy.py (копия .htaccess и PHP сайта, ключ владельца).
28.11.2026 (вечер): задание с "tidy": true после отправки на Диск переносит свой файл с сайта в ~/_удалить/drive_put-ГГГГММДД/ (tidy()).
  [{"id": "uz-2026b", "src": "st/exp_uz-2026b.bin", "name": "exp_uz-2026b.bin", "sub": "Выгрузки"}]
src — путь от корня сайта (файлы st/*.bin уже зашифрованы) или от ~/.fabrika_live (префикс "live:"). Каждое задание — один раз
(state/drive_put.json). Через gdrive_1c.py (подписанный запрос к скрипту Google от имени 1c@); ничего не удаляется. Python 3.6."""
import json, os, re, time

HERE = os.path.dirname(os.path.abspath(__file__))
MAX = 20 * 1024 * 1024
# 30.10.2026 аудит P20: на Диск 1c@ — только выгрузки сайта st/exp_*.bin (уже зашифрованы ключом владельца); пути «live:…» (каталог робота
# с ключами и паролями) и абсолютные — отклоняются: пакетом кода нельзя выгрузить секреты. ИЗМЕНЕНИЕ ПОВЕДЕНИЯ: задания с «live:» не выполняются.
SRC_OK = re.compile(r'^st/exp_[\w.-]+\.bin$')


def tidy(L, SITE, jobs, st, log):
    """28.11.2026 (задача №96, Т. В.: «Да, один раз и убрать с сайта»): задание с "tidy": true, уже отправленное на Диск (есть в done), —
    его файл st/exp_*.bin переносится с сайта в ~/_удалить/drive_put-ГГГГММДД/ (вне корня сайта; не удаляется). → сколько перенесено.
    Путь назначения — байтами: Python 3.6 из cron без LANG не кодирует кириллицу в имени папки."""
    n = 0
    for j in jobs:
        if not (isinstance(j, dict) and j.get('tidy') and j.get('id') in st['done']): continue
        src = str(j.get('src') or '')
        p = os.path.join(SITE, src)
        if not SRC_OK.match(src) or '..' in src or os.path.islink(p) or not os.path.isfile(p): continue
        d = os.path.join(os.fsencode(os.path.dirname(os.path.abspath(L))), '_удалить'.encode('utf-8'), ('drive_put-' + time.strftime('%Y%m%d')).encode())
        try:
            os.makedirs(d, exist_ok=True)
            dst = os.path.join(d, os.fsencode(os.path.basename(p)))
            if os.path.exists(dst): dst += ('.' + time.strftime('%H%M%S')).encode()
            try: os.replace(os.fsencode(p), dst)
            except OSError:                                              # другой том — копия, затем убрать с сайта
                import shutil
                shutil.copy2(os.fsencode(p), dst); os.remove(p)
        except Exception as e:
            log('  ! drive_put: не перенесён в _удалить', src, e.__class__.__name__); continue
        rec = st['done'][j['id']] if isinstance(st['done'].get(j['id']), dict) else {}
        rec['tidy'] = time.strftime('%Y-%m-%dT%H:%M'); st['done'][j['id']] = rec; n += 1
        log('drive_put: с сайта убран', src, '→ ~/_удалить/drive_put-' + time.strftime('%Y%m%d'))
    return n


def run(L, SITE, log, jload, jsave):
    p = os.path.join(HERE, 'drive_put.json')
    if not os.path.exists(p): return {'state': 'нет заданий'}
    try:
        with open(p, encoding='utf-8') as _cg1_file_1:
            jobs = json.load(_cg1_file_1)
    except Exception as e: return {'state': 'ошибка задания: %s' % e}
    st = jload('drive_put.json', {'done': {}})
    nt = tidy(L, SITE, jobs, st, log)
    if nt: jsave('drive_put.json', st)
    todo = [j for j in jobs if isinstance(j, dict) and j.get('id') and j.get('src') and j['id'] not in st['done']
            and not (j.get('tidy') and not j.get('make') and not os.path.isfile(os.path.join(SITE, str(j['src']))))]   # убранное задание без файла — не ошибка; 10.12.2026 ревью P4-37: с make файл делается при отправке
    if not todo: return dict({'state': 'ok', 'done': len(st['done'])}, **({'tidy': nt} if nt else {}))
    import gdrive_1c as GD
    res = {'sent': 0, 'err': []}
    for j in todo[:3]:
        src = str(j['src'])
        if not SRC_OK.match(src) or '..' in src:                     # 30.10.2026 аудит P20
            res['err'].append('%s: путь не разрешён (только st/exp_*.bin)' % j['id']); continue
        path = os.path.join(SITE, src)
        if j.get('make') == 'srv_copy':
            import srv_copy as SC
            path = SC.out_path(L, src)                                # 10.12.2026 ревью P4-45: копия — вне корня сайта
        if j.get('make') == 'srv_copy' and not os.path.isfile(path):   # 28.11.2026 (задача №96): копия .htaccess и PHP сайта для Claude — srv_copy.py
            try:
                mk = SC.make(SITE, L, j, log)
            except Exception as e: mk = {'ok': False, 'err': '%s %s' % (e.__class__.__name__, str(e)[:120])}
            if not mk.get('ok'): res['err'].append('%s: копия не сделана: %s' % (j['id'], mk.get('err'))); continue
        if not os.path.isfile(path):
            res['err'].append('%s: нет файла' % j['id']); continue
        with open(path, 'rb') as _cg1_file_2:
            data = _cg1_file_2.read()
        if len(data) > MAX: res['err'].append('%s: больше 20 МБ' % j['id']); continue
        try: r = GD.put_file(L, j.get('name') or os.path.basename(path), data, j.get('mime') or 'application/octet-stream', j.get('sub'))
        except Exception as e: r = {'ok': False, 'err': '%s %s' % (e.__class__.__name__, str(e)[:120])}
        if r.get('ok'):
            st['done'][j['id']] = {'t': time.strftime('%Y-%m-%dT%H:%M'), 'bytes': len(data), 'drive_id': r.get('id')}; res['sent'] += 1
            if j.get('make') == 'srv_copy':                           # ревью P4-45: отправлена — копию с хостинга убрать
                try: os.remove(path)
                except OSError: pass
            log('на Диск 1c@:', j.get('name') or os.path.basename(path), '→', j.get('sub') or '(корень)', len(data), 'байт')
        else: res['err'].append('%s: %s' % (j['id'], str(r.get('err'))[:160]))
    jsave('drive_put.json', st)
    res['state'] = 'ok' if not res['err'] else 'частично'
    res['err'] = '; '.join(res['err'])[:400] or None
    return res
