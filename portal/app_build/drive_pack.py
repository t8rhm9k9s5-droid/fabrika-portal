"""«Фабрика» — пакет обновления для папки Google Диска «Fabrikant» (27.10.2026). Хостинг забирает его сам: ~/.fabrika_live/code/deploy.py
   раз в 10 минут смотрит папку, сверяет подпись и раскладывает файлы (см. app_build/host/live/deploy.py).

   python3 drive_pack.py [--code | --code-only] [--plan] [--host st/so.php ...]   (--code-only — только код хостинга, без файлов сайта; 04.11.2026)
       в пакет идут изменённые файлы сборки enc_reg (сравнение с host_state.json — как host_pack.py) и по желанию:
         --code     код хостинга (live.py, deploy.py и общие модули отчётов) → ~/.fabrika_live/code/
         --plan     планы выпуска build/output/plan_ГГГГ-ММ.json → ~/.fabrika_live/out/ (нужен deploy.py от 27.10 и новее)
         --host P   серверный файл сайта: st/so.php, st/q.php, wx/f.php, max/hook.php, max/.htaccess … (источник — app_build/host);
                    29.10.2026: st/mo.php (подтверждения отправки писем ботом) и st/in.php (отчёты из Gmail от бота) — почта через Gmail
       → /mnt/user-data/outputs/fabrikant-update-ГГГГММДД-ЧЧММ.pkg (время МСК; zip, зашифрованный ключом от k_deploy — в папке Диска нет
         открытого текста) и .sig (hex HMAC-SHA256(k_deploy, pkg)); печатает JSON.
       Перед сборкой пакета: build_pwa.py → build_host.sh (он проверяет, что в сборке нет открытого текста).
   python3 drive_pack.py --done ИМЯ.pkg
       хостинг поставил пакет (state/deploy.json → done[ИМЯ] без ошибки) → host_state.json отмечает файлы сайта из пакета.
   Ключ k_deploy — только в app_build/deploy_secret.json (0600) и в cfg.json хостинга; никуда не публиковать.
   30.10.2026 аудит P4 (DESIGN 8): .sig — подпись v2: 'v2:' + hex HMAC-SHA256(k_deploy, "T14PKG2\n" + имя .pkg + "\n" + sha256hex(pkg)) —
       покрывает имя с меткой времени (старый пакет под новым именем хостинг не примет). Ключ --sig1 (подпись v1) убран 10.12.2026 (ревью P4-52): хостинг её не принимает; sig_v1 оставлена только для теста.
       Всё, что читает ключ и папки app_build, — в main(): модуль можно импортировать в тестах (sig_v2, pack) с тестовым ключом."""
import hashlib, hmac, io, json, os, re, secrets, sys, time, zipfile
import glob, pathlib, shutil   # 14.11.2026: чтение/запись файлов с закрытием (CodeQL py/file-not-closed)
from datetime import datetime, timedelta, timezone

A = '/home/claude/app_build'; OUT = f'{A}/enc_reg'; ST = f'{A}/host_state.json'; DST = os.environ.get('FABRIKA_DRIVE_OUT', '/mnt/user-data/outputs')
CODE = {'mts_phones.json': '/home/claude/build/calls_mts/phones.json',   # 05.12.2026: справочник номеров «Звонков МТС» — только роботу (в страницу не вшивается)
        'online.json': '/home/claude/build/online/online.json', 'prot_mail.py': f'{A}/host/live/prot_mail.py', 'onl_sheet.py': f'{A}/host/live/onl_sheet.py', 'onl_find.py': f'{A}/host/live/onl_find.py',   # 28.11.2026 №420: онлайн-цены из Google Таблицы роботом
        'mail_reg.py': f'{A}/host/live/mail_reg.py', 'max_rep.py': f'{A}/host/live/max_rep.py',   # 19.11.2026: онлайн-цены → st/onl.bin роботом, без пересборки сайта
        'sales_ctl.py': f'{A}/host/live/sales_ctl.py', 'sales_ctl_cfg.json': f'{A}/host/live/sales_ctl_cfg.json', 'rob_check.py': f'{A}/host/live/rob_check.py',   # 28.11.2026 (K22, K23): контроль sales@ по копиям в 1c@ (в карте пакета его не было), самопроверка роботов
        'itm_unportal.py': f'{A}/host/live/itm_unportal.py', 'itm_unportal_cmd.json': f'{A}/host/live/itm_unportal_cmd.json',   # 25.11.2026: itm@ — убрать папки «Портал/…»
        'live.py': f'{A}/host/live/live.py', 'deploy.py': f'{A}/host/live/deploy.py', 'itm.py': f'{A}/host/live/itm.py', 'ozon.py': f'{A}/host/live/ozon.py', 'ozon_hist.py': f'{A}/host/live/ozon_hist.py', 'ozon_day.py': f'{A}/host/live/ozon_day.py', 'glonass.py': f'{A}/host/live/glonass.py', 'itm_arch.py': f'{A}/host/live/itm_arch.py', 'mail_recur.py': f'{A}/host/live/mail_recur.py', 'svc_mail.py': f'{A}/host/live/svc_mail.py', 'cctv.py': f'{A}/host/live/cctv.py', 'mts.py': f'{A}/host/live/mts.py', 'mts_vpbx.py': f'{A}/host/live/mts_vpbx.py', 'ftp_sync.py': f'{A}/host/live/ftp_sync.py', 'ftp_shrink.py': f'{A}/host/live/ftp_shrink.py', 'disk_rep.py': f'{A}/host/live/disk_rep.py', 'ftp_put.py': f'{A}/host/live/ftp_put.py', 'docs_check.py': f'{A}/host/live/docs_check.py', 'docs_registry.json': f'{A}/host/live/docs_registry.json', 'mail_recur_map.json': f'{A}/host/live/mail_recur_map.json', 'mx_ctl.py': f'{A}/host/live/mx_ctl.py', 'sales_rep.py': f'{A}/host/live/sales_rep.py', 'sales_day.py': f'{A}/host/live/sales_day.py', 'period_lock.py': f'{A}/host/live/period_lock.py', 'rep_1c.py': f'{A}/host/live/rep_1c.py', 'rev_oz.py': f'{A}/host/live/rev_oz.py', 'stock_mv.py': f'{A}/host/live/stock_mv.py', 'leaders.py': f'{A}/host/live/leaders.py', 'leaders.json': f'{A}/host/live/leaders.json', 'rev_oz_seed.json': f'{A}/host/live/rev_oz_seed.json', 'sales_month_seed.json': f'{A}/host/live/sales_month_seed.json', 'itm_sort.py': f'{A}/host/live/itm_sort.py', 'itm_tidy.py': f'{A}/host/live/itm_tidy.py', 'itm_rules.py': f'{A}/host/live/itm_rules.py', 'mpstats.py': f'{A}/host/live/mpstats.py', 'mpstats_cfg.json': f'{A}/host/live/mpstats_cfg.json', 'leads_prog.py': f'{A}/host/live/leads_prog.py', 'leads_cfg.json': f'{A}/host/live/leads_cfg.json', 'skud_sealed.txt': f'{A}/host/live/skud_sealed.txt', 'vyp_note.py': f'{A}/host/live/vyp_note.py', 'probe_vi.py': f'{A}/host/live/probe_vi.py', 'fresh12.py': f'{A}/host/live/fresh12.py', 'itm_ytd.py': f'{A}/host/live/itm_ytd.py', 'itm_plans.py': f'{A}/host/live/itm_plans.py', 'itm_reklama.py': f'{A}/host/live/itm_reklama.py', 'ux_sum.py': f'{A}/host/live/ux_sum.py', 'exp_1c.py': f'{A}/host/live/exp_1c.py', 'exp_1c_cmd.json': f'{A}/host/live/exp_1c_cmd.json', 'omts.py': f'{A}/host/live/omts.py', 'stock_mail.py': f'{A}/host/live/stock_mail.py', 'docs_sum.py': f'{A}/host/live/docs_sum.py', 'max_hist.py': f'{A}/host/live/max_hist.py', 'gdrive_1c.py': f'{A}/host/live/gdrive_1c.py', 'mail_cmd.py': f'{A}/host/live/mail_cmd.py', 'mail_cmd.json': f'{A}/host/live/mail_cmd.json', 'unans.py': f'{A}/host/live/unans.py', 'unans_org.json': f'{A}/host/live/unans_org.json', 'itm_sort_cmd.json': f'{A}/host/live/itm_sort_cmd.json', 'mx_export.py': f'{A}/host/live/mx_export.py', 'drive_put.py': f'{A}/host/live/drive_put.py', 'srv_copy.py': f'{A}/host/live/srv_copy.py', 'staff_watch.py': f'{A}/host/live/staff_watch.py', 'max_key_sync.py': f'{A}/host/live/max_key_sync.py', 'max_key_sync.json': f'{A}/host/live/max_key_sync.json', 'ko_staff.json': f'{A}/host/live/ko_staff.json', 'drive_put.json': f'{A}/host/live/drive_put.json', 'mail_pkg.py': f'{A}/host/live/mail_pkg.py', 'mail_q.py': f'{A}/host/live/mail_q.py', 'mail_cfg.json': f'{A}/host/live/mail_cfg.json', 'itm_send_drafts.json': f'{A}/host/live/itm_send_drafts.json', 'mx_export_cmd.json': f'{A}/host/live/mx_export_cmd.json', 'pub_fetch.py': f'{A}/host/live/pub_fetch.py', 'fabrikant_su.json': '/home/claude/library/fabrikant_su.json', 'k_owner.txt': f'{A}/host/live/k_owner.txt', 'k_cmd.txt': f'{A}/host/live/k_cmd.txt', 'mx_poll.py': f'{A}/host/live/mx_poll.py', 'mx_survey.py': f'{A}/host/live/mx_survey.py', 'remind.py': f'{A}/host/live/remind.py', 'mx_poll_cfg.json': f'{A}/host/live/mx_poll_cfg.json', 'kb_build.py': f'{A}/host/live/kb_build.py', 'kb_portal.txt': f'{A}/host/live/kb_portal.txt', 'max_move.py': f'{A}/host/live/max_move.py', 'max_move.json': f'{A}/host/live/max_move.json', 'sverka.py': f'{A}/host/live/sverka.py', 'safe_doc.py': f'{A}/host/live/safe_doc.py', 'pdo_hist.py': f'{A}/host/live/pdo_hist.py', 'pdo_seed.json': f'{A}/host/live/pdo_seed.json',   # 04.11.2026 аудит 29.10 (Ж4/В7): проверка вложений до разбора — нужна live.py, omts.py, docs_sum.py
          'k_check.txt': '/home/claude/keys/k_check.txt', 'bots_drive.py': f'{A}/host/live/bots_drive.py', 'bots_off.json': f'{A}/host/live/bots_off.json',   # 05.11.2026: переключение ботов на Google (обмен через Диск, флаг)   # 04.11.2026: файл сверки для Claude (Т. В. «Файл сверки на Диске»)
          'glonass_trk_cfg.json': f'{A}/host/live/glonass_trk_cfg.json', 'glonass_month.py': f'{A}/host/live/glonass_month.py', 'glonass_month.json': f'{A}/host/live/glonass_month.json',   # 11.11.2026: ГЛОНАСС за месяц (сверка путевых листов)   # 05.11.2026 (1.29.1): настройки проверки трекеров ГЛОНАСС — рядом с glonass.py (без файла — те же умолчания)
          # 04.11.2026: шаг 0 переноса ботов в Google — копия состояния MAX на Диск 1c@
          # 01.11.2026: база знаний ботов
       
        'build_output.py': '/home/claude/build/output/build_output.py', 'ingest.py': '/home/claude/build/output/ingest.py',
        'parse_1c.py': '/home/claude/stock/parse_1c.py', 'stock_data.py': '/home/claude/build/stock_data.py',
        'bot_parts.py': '/home/claude/bot/bot_parts.py',
        'bot_rules.json': f'{A}/host/live/bot_rules.json', 'mx_direct.json': f'{A}/host/live/mx_direct.json', 'mail_out.json': f'{A}/host/live/mail_out.json', 'mail_out_reissue.json': f'{A}/host/live/mail_out_reissue.json'}
HOST = {'st/so.php': f'{A}/host/st_so.php', 'st/q.php': f'{A}/host/st_q.php', 'wx/f.php': f'{A}/host/wx_f.php',
        'st/hb.php': f'{A}/host/st_hb.php', 'st/dr.php': f'{A}/host/st_dr.php', 'wx/t.php': f'{A}/host/wx_t.php',   # t.php — плитки карты через хостинг (28.10)   # dr.php — черновики itm@ (27.10)
        'st/mo.php': f'{A}/host/st_mo.php', 'st/in.php': f'{A}/host/st_in.php',
        'st/up.php': f'{A}/host/st_up.php',               # 09.11.2026: приёмник пакетов прямо на хостинг (up_pack.py), без компьютера
        'st/ev.php': f'{A}/host/st_ev.php', 'st/ev_lib.php': f'{A}/host/st_ev_lib.php',   # 02.11.2026: обращения к ботам — сразу на портал
        'st/ux.php': f'{A}/host/st_ux.php',               # 13.11.2026: события интерфейса для тепловых карт (assets/ux.js → ~/.fabrika_stat/ux)
        'st/csp.php': f'{A}/host/st_csp.php',             # 04.11.2026 аудит 29.10 (В6): приём отчётов CSP (этап 1 — Report-Only)
        # 30.10.2026: бот MAX (раньше ставился вручную) — те же пути, что принимает deploy.py (host/max/*.php, host/max/.htaccess)
        **{'max/' + n: f'{A}/host/max/' + n for n in ('lib.php', 'hook.php', 'relay.php', 'admin.php', 'export.php', 'menu.php', '.htaccess')}}   # 29.10: почта через Gmail — подтверждения отправки ботом (mo) и отчёты из Gmail от бота (in)
LAST = ['m.bin', 'sw.js', 'index.html', 'login.html', '404.html']       # the site switches to the new version at the very end
sha = lambda b: hashlib.sha256(b).hexdigest()
KEY = None                                                              # 30.10.2026: читается в main()
st = None


def _stream(nonce, n, key=None):
    ke = hmac.new(key or KEY, b'fabrika-pack-enc-v1', hashlib.sha256).digest()
    return b''.join(hmac.new(ke, nonce + i.to_bytes(4, 'big'), hashlib.sha256).digest() for i in range((n + 31) // 32))[:n]


def xor(a, b): return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big')
def pack(zb, key=None): nonce = secrets.token_bytes(16); return b'T14Z1' + nonce + xor(zb, _stream(nonce, len(zb), key))
def unpack(pb, key=None): return pb if pb[:5] != b'T14Z1' else xor(pb[21:], _stream(pb[5:21], len(pb) - 21, key))


def sig_v1(key, data):
    """прежняя подпись (до 30.10.2026): hex HMAC-SHA256(k_deploy, байты пакета) — только для переходного пакета (--sig1)"""
    return hmac.new(key, data, hashlib.sha256).hexdigest()


def sig_v2(key, name, data):
    """30.10.2026 аудит P4: подпись v2 — то же, что deploy.sig_v2 на хостинге"""
    msg = b'T14PKG2\n' + name.encode('utf-8') + b'\n' + hashlib.sha256(data).hexdigest().encode('ascii')
    return 'v2:' + hmac.new(key, msg, hashlib.sha256).hexdigest()


def main():
    global KEY, st
    for _j in sorted(glob.glob(f'{A}/host/live/ftp_jobs/ftp_put_*.json')): CODE[os.path.basename(_j)] = _j   # 28.11.2026: задания робота «файлы → FTP» (ftp_put.py); выполненное робот удаляет сам
    for _n in ('rez_push.py', 'rez_push.json', 'rez_push_stop.json', 'ctl_reassign.json', 'tenders.py', 'tenders.json'):   # 08.12.2026: tenders — агент «Тендеры 223-ФЗ»; ctl_reassign.json — передача пунктов (Сотрудник39 → Сотрудник4); резервы — напоминания до ответа (rez_push.py; stop — ведёт Claude)
        if os.path.exists(f'{A}/host/live/{_n}'): CODE[_n] = f'{A}/host/live/{_n}'
    if os.path.exists(f'{A}/host/live/gdrive_1c.json'): CODE['gdrive_1c.json'] = f'{A}/host/live/gdrive_1c.json'   # 28.10: адрес веб-приложения Диска 1c@ (появится после развёртывания скрипта)   # 28.10: личные сообщения брату в MAX (bot/dm.py)   # 28.10: память из чата → боту (make_bot_rules.py)
    if '--code-files' in sys.argv and 'site_rm.json' in sys.argv[sys.argv.index('--code-files') + 1].split(',') and os.path.exists(f'{A}/host/live/site_rm.json'):
        CODE['site_rm.json'] = f'{A}/host/live/site_rm.json'   # 10.12.2026 (аудит, пп. 04, 06): разовое удаление gtest/ и лишних k/ — только по явному --code-files
    for f in os.listdir(f'{A}/host/max'):
      HOST['max/' + f] = f'{A}/host/max/{f}'
    st = json.loads(pathlib.Path(ST).read_text())
    # 10.12.2026 (аудит места): задания «файлы → FTP» (по 25 МБ картинок в base64) уходили в КАЖДЫЙ пакет с --code, даже давно выполненные
    #   (на 10.12 — 22 файла, 550 МБ). Берём только новые или изменённые (хеш не совпадает с отмеченным в host_state.json → srv).
    for _n in [n for n in CODE if n.startswith('ftp_put_')]:
        if st.get('srv', {}).get('code/' + _n) == sha(pathlib.Path(CODE[_n]).read_bytes()): del CODE[_n]
    KEY = bytes.fromhex(json.loads(pathlib.Path(f'{A}/deploy_secret.json').read_text())['k_deploy'])
    if '--done' in sys.argv:
        name = sys.argv[sys.argv.index('--done') + 1]
        z = zipfile.ZipFile(io.BytesIO(unpack(pathlib.Path(os.path.join(DST, os.path.basename(name))).read_bytes())))
        site = {n: sha(z.read(n)) for n in z.namelist() if not n.endswith('/') and not n.startswith(('code/', 'host/', 'out/'))}
        srv = {n: sha(z.read(n)) for n in z.namelist() if n.startswith(('code/', 'host/', 'out/'))}
        st['files'].update(site); st.setdefault('srv', {}).update(srv)
        if 'code/b_keep.txt' in z.namelist():              # 05.12.2026: хостинг удалит b/ вне текущей и прежней версии (deploy.gc_blobs) —
            _keep = set(z.read('code/b_keep.txt').decode('utf-8').split())   # забыть их и здесь, иначе вернувшийся блоб не загрузится (404)
            _kp = _keep | set(st.get('b_keep_prev') or [])
            st['files'] = {k: v for k, v in st['files'].items() if not re.fullmatch(r'b/[0-9a-f]{24}\.bin', k) or k[2:] in _kp}
            st['b_keep_prev'] = sorted(_keep)
        _kk = set(z.read('code/k_keep.txt').decode('utf-8').split()) if 'code/k_keep.txt' in z.namelist() else None
        if _kk and len(_kk) >= 5:                          # 10.12.2026 (аудит, п. 04): хостинг удалит k/ не из списка (deploy.gc_keys; свежие < 3 суток —
            st['files'] = {k: v for k, v in st['files'].items() if not re.fullmatch(r'k/[0-9a-f]{8,64}\.bin', k) or k[2:] in _kk}   # позже) — забыть
        if 'code/site_rm.json' in z.namelist():             # 10.12.2026: разовое удаление (deploy.site_rm) — удалённые k/ забыть
            _rm = json.loads(z.read('code/site_rm.json').decode('utf-8')).get('k') or []
            st['files'] = {k: v for k, v in st['files'].items() if not (k.startswith('k/') and k[2:] in _rm)}
        st['uploaded'] = time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()) + ' (Google Диск, пакет %s)' % os.path.basename(name)
        pathlib.Path(ST + '.tmp').write_text(json.dumps(st, indent=0)); os.replace(ST + '.tmp', ST)   # 15.11.2026 (F4-05): атомарно
        print(json.dumps({'done': os.path.basename(name), 'site': len(site), 'srv': len(srv)}, ensure_ascii=False)); sys.exit()
    # 14.11.2026, Т. В.: «чтобы этих сбоев дурацких не было» и «выкладки не будет, пока код Рексом не проверим» — пакет собирается
    #   только после fabrika/tools/ci/predeploy_check.sh (синтаксис, линтеры, тесты робота с ключами, пульс на живых файлах).
    #   --force — только по слову Т. В. (аварийный откат).
    if '--force' not in sys.argv:
        import subprocess
        if subprocess.run(['bash', '/home/claude/fabrika/tools/ci/predeploy_check.sh'] + (['--quick'] if '--quick-check' in sys.argv else [])).returncode != 0:
            sys.exit('drive_pack: проверка перед выкладкой не пройдена — пакет не собран (подробности выше)')

    cur = {}
    for d, _, fs in os.walk(OUT):
        for f in fs:
            p = os.path.join(d, f); cur[os.path.relpath(p, OUT)] = p
    items = []                                                              # (name in zip, source path)
    # 10.12.2026 (аудит места): сборка, оборванная нехваткой места (build_enc.py упал посреди записи), оставляет в enc_reg обрезанные блоки
    #   без m.bin — раньше такой пакет собирался и уходил на хостинг «тихо». Имя блока b/<24 hex>.bin = sha256 его содержимого — сверяем.
    _bad = []
    if '--code-only' not in sys.argv:
        for _k in ('m.bin', 'sw.js', 'index.html'):
            if _k not in cur or os.path.getsize(cur[_k]) == 0: _bad.append(_k + ' нет/пустой')
    ch = sorted(k for k, p in cur.items() if st['files'].get(k) != sha(pathlib.Path(p).read_bytes()))
    for _k in ch:
        if re.fullmatch(r'b/[0-9a-f]{24}\.bin', _k) and sha(pathlib.Path(cur[_k]).read_bytes())[:24] != _k[2:26]: _bad.append(_k + ' обрезан/испорчен')
    if _bad and '--code-only' not in sys.argv:
        sys.exit('drive_pack: сборка enc_reg неполная (%d): %s — пересоберите build_host.sh (часто причина — не хватило места: python3 /home/claude/fabrika/tools/disk_gc.py)' % (len(_bad), ', '.join(_bad[:5])))
    if '--code-only' in sys.argv: ch = []                   # 04.11.2026: только код хостинга — незаконченные изменения сайта (другой задачи) не захватываются
    items += [(k, cur[k]) for k in ch if k not in LAST]
    if '--code' in sys.argv or '--code-only' in sys.argv:
        items += [('code/' + n, p) for n, p in CODE.items()]
    if '--code-files' in sys.argv:                          # 11.11.2026: малый пакет — только перечисленные файлы кода (письмом ≤ 3 МБ)
        only = set(sys.argv[sys.argv.index('--code-files') + 1].split(','))
        items = [it for it in items if not it[0].startswith('code/') or it[0][5:] in only]
    if '--plan' in sys.argv:
        D = '/home/claude/build/output'
        items += [('out/' + f, os.path.join(D, f)) for f in sorted(os.listdir(D)) if re.fullmatch(r'plan_\d{4}-\d{2}\.json', f)]
    for i, a in enumerate(sys.argv):
        if a == '--host':
            h = sys.argv[i + 1]
            if h not in HOST: sys.exit('нет такого серверного файла: %s (есть: %s)' % (h, ', '.join(sorted(HOST))))
            items.append(('host/' + h, HOST[h]))
    # 13.11.2026: реестр документов (docs_registry.json) — в каждый пакет со сменой сайта: робот сверяет хостинг именно с этой сборкой
    if ch and not any(it[0] == 'code/docs_registry.json' for it in items) and os.path.exists(f'{A}/host/live/docs_registry.json'):
        items.append(('code/docs_registry.json', f'{A}/host/live/docs_registry.json'))
    if 'm.bin' in ch:                                       # 05.12.2026: список всех b/*.bin сборки — хостинг удалит файлы старых версий (deploy.gc_blobs)
        import tempfile as _tf
        _bk = _tf.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8')
        _bk.write('\n'.join(sorted(k[2:] for k in cur if re.fullmatch(r'b/[0-9a-f]{24}\.bin', k)))); _bk.close()
        items.append(('code/b_keep.txt', _bk.name))
        _kn = sorted(k[2:] for k in cur if re.fullmatch(r'k/[0-9a-f]{8,64}\.bin', k))
        if len(_kn) >= 5 and os.path.exists(f'{A}/k_gc_on.flag'):   # 10.12.2026 22:50: чистка k/ ВЫКЛЮЧЕНА до включения групп и вопроса Т. В. (лишние k/ могут быть входами людей, пущенных после 24.10) — включается файлом app_build/k_gc_on.flag; (аудит, п. 04): список k/ сборки — хостинг удалит лишние (deploy.gc_keys)
            _kf = _tf.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8')
            _kf.write('\n'.join(_kn)); _kf.close()
            items.append(('code/k_keep.txt', _kf.name))
    items += [(k, cur[k]) for k in LAST if k in ch]
    if not items: print(json.dumps({'n': 0, 'note': 'изменений нет — пакет не нужен'}, ensure_ascii=False)); sys.exit()
    # 13.11.2026 вечер: пакет 1750 с code/skud_sealed.t14 хостинг отклонил целиком («неизвестные файлы») — код не встал, а пакет сочли поставленным.
    #   Те же правила, что в deploy.py (CODE_FILES): в code/ — только .py/.json/.txt; иначе пакет не собираем.
    _bad = [n for n, _ in items if n.startswith(('code/', 'out/')) and not re.match(r'^(code/[\w.-]+\.(py|json|txt)|out/plan_\d{4}-\d{2}\.json)$', n)]
    if _bad: sys.exit('хостинг не примет файлы (deploy.py CODE_FILES): ' + ', '.join(_bad))

    # 02.11.2026: --split МБ — несколько пакетов не крупнее МБ (большой файл — отдельным пакетом), порядок сохраняется,
    #   m.bin / sw.js / index.html … (LAST) — в последнем пакете. Диск 1c@ отдаёт хостингу файл через веб-приложение (base64) —
    #   пакет 16,8 МБ 29.10 не скачался; deploy.py с 30.10 битый пакет пропускает и ставит следующие (аудит P6).
    groups = [items]
    # 21.11.2026: пакет 202 МБ / >5000 файлов хостинг молча пропустил (deploy.py: >150 МБ и >5000 файлов) — крупный выпуск делится сам по 60 МБ
    _auto = '--split' not in sys.argv and (sum(os.path.getsize(it[1]) for it in items) > 120e6 or len(items) > 4500)
    if '--split' in sys.argv or _auto:
        lim = (float(sys.argv[sys.argv.index('--split') + 1]) if '--split' in sys.argv else 60) * 1e6
        _T = set(LAST) | {'code/b_keep.txt', 'code/k_keep.txt'}                # список b_keep — только вместе с m.bin (иначе чистка до смены версии)
        tail = [it for it in items if it[0] in _T]; head = [it for it in items if it[0] not in _T]
        groups, cur_g, size = [], [], 0
        for it in head:
            sz = os.path.getsize(it[1])
            if cur_g and (size + sz > lim or len(cur_g) >= 4500): groups.append(cur_g); cur_g, size = [], 0
            cur_g.append(it); size += sz
        if tail:
            if cur_g and size + sum(os.path.getsize(t[1]) for t in tail) > lim: groups.append(cur_g); cur_g = []
            cur_g += tail
        if cur_g: groups.append(cur_g)
    # 16.11.2026 (R5-01 Рекса): общая опись выпуска в каждой части — code/release_part.json {rid, i, n}; хостинг (deploy.py release_part)
    #   не ставит часть после проваленной и не переключает версию (последняя часть: m.bin, sw.js), пока не встали все предыдущие.
    import tempfile, uuid
    # 10.12.2026 (аудит места): место под пакеты проверяем ДО записи — понятный отказ вместо обрезанного файла
    _need = sum(os.path.getsize(it[1]) for g in groups for it in g) * 1.05 + 1e6
    _free = shutil.disk_usage(DST).free
    if _free < _need: sys.exit('drive_pack: не хватает места под пакет в %s: нужно %.2f ГБ, есть %.2f ГБ' % (DST, _need / 1e9, _free / 1e9))
    rid = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime('%Y%m%d%H%M') + '-' + uuid.uuid4().hex[:8]
    _tmp = [it[1] for it in items if it[0] in ('code/b_keep.txt', 'code/k_keep.txt')]
    try:
        for i, g in enumerate(groups, 1):
            tf = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8'); _tmp.append(tf.name)
            json.dump({'rid': rid, 'i': i, 'n': len(groups)}, tf); tf.close()
            write_pkg(g + [('code/release_part.json', tf.name)])
    finally:                                                # 10.12.2026: временные файлы описи — убрать и при сбое
        for _t in _tmp:
            try: os.remove(_t)
            except OSError: pass


def write_pkg(items):
    stamp = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime('%Y%m%d-%H%M')       # MSK
    name = f'fabrikant-update-{stamp}.pkg'; zp = os.path.join(DST, name)
    if os.path.exists(zp):                                                  # 28.10: два пакета в одну минуту — не затирать первый
        import datetime as _d                                   # 28.10: хостинг принимает только ГГГГММДД-ЧЧММ — берём следующую свободную минуту
        t = _d.datetime.strptime(stamp, '%Y%m%d-%H%M')
        while os.path.exists(zp):
            t += _d.timedelta(minutes=1); stamp = t.strftime('%Y%m%d-%H%M'); name = f'fabrikant-update-{stamp}.pkg'; zp = os.path.join(DST, name)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as zf:
        for n, p in items: zf.write(p, n)
    zb = pack(buf.getvalue()); assert unpack(zb) == buf.getvalue()
    # 10.12.2026 (аудит места): запись через .part и сверка прочитанного — при нехватке места/обрыве не остаётся «настоящего» .pkg с обрезанным
    #   содержимым (up_pack взял бы его); подпись пишется только к проверенному пакету.
    part = zp + '.part'
    try:
        pathlib.Path(part).write_bytes(zb)
        if hashlib.sha256(pathlib.Path(part).read_bytes()).digest() != hashlib.sha256(zb).digest(): raise OSError('прочитанный пакет не совпал с собранным')
        os.replace(part, zp)
        # 30.10.2026 аудит P4: подпись v2 (имя + sha256); ключ --sig1 убран 10.12.2026 (ревью P4-52): хостинг подпись v1 больше не принимает
        pathlib.Path(zp[:-4] + '.sig.part').write_text(sig_v2(KEY, name, zb)); os.replace(zp[:-4] + '.sig.part', zp[:-4] + '.sig')
    except OSError as e:
        for _p in (part, zp, zp[:-4] + '.sig.part'):
            try: os.remove(_p)
            except OSError: pass
        sys.exit('drive_pack: пакет %s не записан (%s) — ничего не отправлять' % (name, e))
    print(json.dumps({'pkg': zp, 'sig': zp[:-4] + '.sig', 'sigv': 'v2', 'n': len(items), 'mb': round(len(zb) / 1e6, 2), 'sha': sha(zb)[:16],
                      'files': [n for n, _ in items]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
