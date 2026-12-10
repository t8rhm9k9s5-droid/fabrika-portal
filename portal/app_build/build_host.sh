#!/usr/bin/env bash
# «Фабрика» → techfabrikant.ru (хостинг reg.ru, ISPmanager): зашифрованная сборка в корень домена и архив изменённых файлов.
#   bash build_host.sh   (перед этим — build_pwa.py)
# Выкладка: архив загружается в www/techfabrikant.ru и распаковывается там; после — python3 host_pack.py --done.
set -euo pipefail
A=/home/claude/app_build; OUT=$A/enc_reg
# 10.12.2026 (аудит места): место — ДО сборки. enc_reg пересобирается целиком (~2,5 ГБ); при нехватке build_enc.py падал посреди записи
#   и оставлял обрезанные блоки. Нужно 1,5 ГБ запаса сверх того, что займёт новая сборка (старая enc_reg удаляется в начале build_enc.py).
NEED_MB=1500; FREE_MB=$(df --output=avail -BM / | tail -1 | tr -dc 0-9)
OLD_MB=$(du -sm "$OUT" 2>/dev/null | cut -f1); OLD_MB=${OLD_MB:-0}
if (( FREE_MB + OLD_MB < NEED_MB + 2600 )); then
  echo "STOP: мало места для сборки: нужно $(( (NEED_MB + 2600 - OLD_MB) / 100 ))00 МБ свободных, есть ${FREE_MB} МБ. Освободить: python3 /home/claude/fabrika/tools/disk_gc.py (показ), затем --run"; exit 1
fi
trap 'echo "build_host.sh: СБОЙ (строка $LINENO). Сборка enc_reg может быть неполной — drive_pack.py её не возьмёт; свободно: $(df -h --output=avail / | tail -1)"' ERR
python3 /home/claude/fabrika/tools/overlay_live.py --apply   # 26.11.2026: файлы, которых ещё нет в исходниках, — с действующего портала (overlay_live.json)
# 10.12.2026 (доступ по группам, решение Т. В.): личные входы с сервера → sync/keyring_groups.json (600; shared=True — ключ сайта НЕ меняется),
#   build_enc выпускает k/<id>.bin (ключ сайта + ключи групп человека, когда флаг групп включён). Сервер недоступен — сборка как раньше.
KRG=/home/claude/sync/keyring_groups.json
if python3 "$A/access.py" pull "$KRG"; then
  T14_KEYRING="$KRG" T14_ACCT_URL="$(python3 -c 'import json; print(json.load(open("/home/claude/push/push_config.json"))["url"])')" python3 "$A/build_enc.py" --base / --out "$OUT"
else
  # без списка с сервера в сборке нет k/<id>.bin — чистка k/ на хостинге не должна принять это за «лишние входы» (drive_pack.py, флаг k_gc_on.flag)
  [[ -f "$A/k_gc_on.flag" ]] && rm -f "$A/k_gc_on.flag" && echo "чистка k/ на хостинге выключена на эту выкладку (нет списка личных входов с сервера)"
  python3 "$A/build_enc.py" --base / --out "$OUT"
fi
python3 "$A/docs_registry.py" >/dev/null   # 13.11.2026: реестр портала и документов → host/live/docs_registry.json (робот сверяет раз в сутки)
# 10.12.2026 (аудит безопасности): bot_done.json лежит на хостинге открыто — наружу только номера задач (done, jdone), без текстов «withdrawn»
[[ -f /home/claude/sync/bot_done.json ]] && python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); json.dump({k: d[k] for k in ("done", "jdone") if k in d}, open(sys.argv[2], "w"))' /home/claude/sync/bot_done.json "$OUT/bot_done.json"
(cd /home/claude/bot && python3 bot_data.py >/dev/null && python3 bot_live.py "$OUT")
rm -f "$OUT/.nojekyll" "$OUT/README.md" "$OUT/gs.bin"
if [[ -f "$A/host/htaccess" ]]; then cp "$A/host/htaccess" "$OUT/.htaccess"; else echo "htaccess: исходника нет (потерян 25.11) — на хостинге остаётся действующий"; fi
# 15.11.2026, Т. В.: тест нижнего меню — отдельное приложение techfabrikant.ru/menutest/ (без данных портала; deploy.py пропускает только эти 4 файла)
(cd "$A/menutest" && python3 make.py >/dev/null) && mkdir -p "$OUT/menutest/full" && cp "$A/menutest/index.html" "$A/menutest/manifest.webmanifest" "$OUT/menutest/" && cp "$A/menutest/full/index.html" "$A/menutest/full/manifest.webmanifest" "$OUT/menutest/full/"
python3 "$A/csp_pub.py" "$OUT"   # 09.12.2026 (ревью п. 1): хэши встроенных скриптов открытых страниц → CSP в .htaccess (без 'unsafe-inline')
# открытого текста в публичной сборке быть не должно; и только известные публичные файлы
if grep -rlqF --binary-files=text -e "192.168" -e "Сотрудник107" -e "+7 910" -e "Сотрудник5" -e "кадастр" -e "Ekibastuz" "$OUT"; then echo "STOP: открытый текст в публичной сборке"; exit 1; fi
BAD=$(cd "$OUT" && find . -type f | sed 's#^\./##' | grep -vE '^(b|k|icons)/' | grep -vxE 'menutest/(full/)?(index\.html|manifest\.webmanifest)' \
      | grep -vxE 'index\.html|login\.html|404\.html|sw\.js|m\.bin|mf\.bin|ml\.bin|manifest\.webmanifest|robots\.txt|fabrika\.apk|applink\.js|bot_done\.json|bd\.bin|bn\.bin|\.htaccess' || true)
if [[ -n "$BAD" ]]; then echo "STOP: неизвестные файлы в публичной сборке: $BAD"; exit 1; fi
python3 /home/claude/build/gen_sec.py > /dev/null   # 11.11.2026: закрытые разделы «Структура», «СИМ-карты», КО — k/<hex>.bin ключом владельца (отдаёт бот, op sec)
# 10.12.2026 (аудит места): полный архив «Фабрика — обновление сайта *.zip» (до 450 МБ) каждый раз ложился в выгрузки, а выкладка идёт через drive_pack/up_pack — его никто не берёт.
#   Теперь только по флагу: HOST_ZIP=1 bash build_host.sh (тогда после загрузки — python3 host_pack.py --done ИМЯ.zip).
if [[ "${HOST_ZIP:-0}" == 1 ]]; then python3 "$A/host_pack.py"; else echo "host_pack: архив сайта не собирается (выкладка — через up_pack); нужен — HOST_ZIP=1"; fi
