"""«Фабрика» — выкладка пакета обновления прямо на хостинг, без компьютера и Диска (09.11.2026, решение Т. В. «Приёмник на хостинге»).

   python3 up_pack.py /mnt/user-data/outputs/fabrikant-update-ГГГГММДД-ЧЧММ.pkg [--url https://techfabrikant.ru/st/up.php] [--chunk МБ]
       шлёт .pkg частями (по умолчанию 4 МБ), затем .sig — на st/up.php (app_build/host/st_up.php); печатает JSON.
       Хостинг собирает файл в ~/.fabrika_live/inbox/ и ставит его deploy.py при следующем прогоне live.py (≤10 мин) —
       та же проверка подписи v2, что для пакетов с Диска. Проверка установки — как обычно (sw.js VERSION, drive_pack.py --done).
   Подпись части: hex HMAC-SHA256(KU, "up:" + t + ":" + имя + ":" + i + ":" + k + ":" + sha256hex(часть)), KU = HMAC-SHA256(k_deploy, "fabrika-upload-v1").
   Ключ k_deploy — только app_build/deploy_secret.json (0600); никуда не печатается.
   Сетевой сбой части — до 3 повторов; повтор уже принятой части безвреден."""
import argparse, hashlib, hmac, json, os, re, ssl, sys, time, urllib.request, urllib.error, urllib.parse
import pathlib   # 14.11.2026: чтение/запись файлов с закрытием (CodeQL py/file-not-closed)

A = '/home/claude/app_build'
URL = 'https://techfabrikant.ru/st/up.php'
CA = '/root/.ccr/ca-bundle.crt'
NAME = re.compile(r'^fabrikant-update-\d{8}-\d{4}\.(pkg|sig)$')


def ku_of(kd_hex):
    return hmac.new(bytes.fromhex(kd_hex), b'fabrika-upload-v1', hashlib.sha256).digest()


def sign(ku, t, name, i, k, chunk):
    return hmac.new(ku, ('up:%d:%s:%d:%d:%s' % (t, name, i, k, hashlib.sha256(chunk).hexdigest())).encode(), hashlib.sha256).hexdigest()


def send_file(path, ku, url, chunk_mb=4.0, ctx=None, log=print):
    name = os.path.basename(path); assert NAME.match(name), name
    data = pathlib.Path(path).read_bytes(); cs = max(1, int(chunk_mb * 1024 * 1024))
    k = max(1, (len(data) + cs - 1) // cs); last = None
    for i in range(k):
        part = data[i * cs:(i + 1) * cs]
        for att in range(3):
            t = int(time.time())
            q = urllib.parse.urlencode({'n': name, 'i': i, 'k': k, 't': t, 's': sign(ku, t, name, i, k, part)})
            rq = urllib.request.Request(url + '?' + q, data=part, method='POST', headers={'Content-Type': 'application/octet-stream', 'User-Agent': 'Fabrika up_pack'})
            try:
                with urllib.request.urlopen(rq, context=ctx, timeout=180) as r: last = json.loads(r.read().decode('utf-8'))
                break
            except urllib.error.HTTPError as e:
                body = e.read().decode('utf-8', 'replace')[:200]
                if e.code in (400, 403, 413): raise SystemExit('%s часть %d: HTTP %d %s' % (name, i, e.code, body))
                if att == 2: raise SystemExit('%s часть %d: HTTP %d %s' % (name, i, e.code, body))
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                if att == 2: raise SystemExit('%s часть %d: %s' % (name, i, e))
            time.sleep(3 * (att + 1))
        log(json.dumps({'file': name, 'part': i + 1, 'of': k, 'done': bool(last and last.get('done'))}, ensure_ascii=False))
    return last


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('pkg'); ap.add_argument('--url', default=URL); ap.add_argument('--chunk', type=float, default=4.0)
    a = ap.parse_args()
    pkg = a.pkg; sig = pkg[:-4] + '.sig'
    if not (pkg.endswith('.pkg') and os.path.exists(pkg) and os.path.exists(sig)): raise SystemExit('нужны .pkg и .sig рядом: ' + pkg)
    kd = json.loads(pathlib.Path(os.path.join(A, 'deploy_secret.json')).read_text(encoding='utf-8'))['k_deploy']
    ku = ku_of(kd)
    # 10.12.2026 (аудит места): перед отправкой — целостность. Обрезанный (нехватка места, обрыв) или подменённый пакет хостинг всё равно
    #   отклонит, но уже после загрузки и с «тихим» пропуском; проверяем здесь: подпись v2 совпадает, пакет расшифровывается в целый zip.
    import io, zipfile; sys.path.insert(0, A); import drive_pack as dp
    pb = pathlib.Path(pkg).read_bytes(); sg = pathlib.Path(sig).read_text().strip(); kb = bytes.fromhex(kd)
    if sg != dp.sig_v2(kb, os.path.basename(pkg), pb) and sg != dp.sig_v1(kb, pb): raise SystemExit('up_pack: подпись не сходится с пакетом (обрезан/подменён) — не отправляю: ' + pkg)
    try:
        with zipfile.ZipFile(io.BytesIO(dp.unpack(pb, kb))) as z:
            badz = z.testzip()
    except zipfile.BadZipFile as e: badz = str(e)
    if badz: raise SystemExit('up_pack: пакет повреждён (%s) — не отправляю: %s' % (badz, pkg))
    del pb
    ctx = ssl.create_default_context(cafile=CA) if os.path.exists(CA) and a.url.startswith('https') else None
    r1 = send_file(pkg, ku, a.url, a.chunk, ctx, log=lambda s: print(s, file=sys.stderr))
    r2 = send_file(sig, ku, a.url, a.chunk, ctx, log=lambda s: print(s, file=sys.stderr))   # подпись — последней: deploy.py ждёт пару
    print(json.dumps({'pkg': os.path.basename(pkg), 'pkg_done': bool(r1 and r1.get('done')), 'sig_done': bool(r2 and r2.get('done')),
                      'mb': round(os.path.getsize(pkg) / 1048576, 2)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
