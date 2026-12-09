# -*- coding: utf-8 -*-
"""Фото Рекса, не взятые 27.11 (PROGRESS 27.11 ~23:50: «Не взяты: сцены Честер/Элегант, «Стандарт — офис/конференция», Фред, «Лекса — расстановки/коворкинг»),
— на сайт /fsu/ по задаче Т. В. 28.11 «взять всё, что не было взято». Кадры сняты с компьютера Т. В. (G:\\Мой диск\\Фабрика — обмен Claude и ChatGPT\\Кадры Рекс)
в /mnt/user-data/uploads/… 28.11 ~20:00.
  Фред (fred-box2-kreslo) — 4 вида темы как у остальных моделей Рекса: ai/<код>/{sun,moon,day,night}.png (v5 3/4 светлый/тёмный, интерьер день v4, ночь v5),
      код — в assort/oknight.json (ночной кадр без него не берётся).
  Сцены и расстановки — фото галереи карточек через assort/photo_add.json (build_new.py PHOTO_ADD, №437): файлы JPG → ftp_extra/rex_2811/.
Повторный запуск безопасен.   python3 -I rex_add2811.py"""
import json, os, shutil
from PIL import Image

U = '/mnt/user-data/uploads/G:--Мой диск/Фабрика — обмен Claude и ChatGPT/Кадры Рекс/'
F = '/home/claude/fabrika/work/fsu/'
X = F + 'ftp_extra/rex_2811/'
CH = ['chester-divan-2-kh-mest', 'chester-divan-3-kh-mest', 'chester-kreslo']
EL = ['elegant-divan-2-kh-mest', 'elegant-divan-3-kh-mest', 'elegant-kreslo']
LX = ['leksa-kreslo', 'leksa-ugol', 'leksa-puf']
# (папка, файл, имя копии, карточки) — сцены «диван и кресла» (диван 3-мест.) → диван 3-мест. и кресло; «общая сцена» (диваны 2- и 3-мест.) → оба дивана
SC = [
    ('Честер — диван и два кресла', 'Честер — диван и два кресла_int_den.jpg', 'chester_divan_2kresla_den.jpg', CH[1:]),
    ('Честер — диван и два кресла', 'Честер — диван и два кресла_int_noch.jpg', 'chester_divan_2kresla_noch.jpg', CH[1:]),
    ('Честер — диван и кресло, v3', 'Честер — диван и кресло, v3_int_den.jpg', 'chester_divan_kreslo_den.jpg', CH[1:]),
    ('Честер — диван и кресло, v3', 'Честер — диван и кресло, v3_int_noch.jpg', 'chester_divan_kreslo_noch.jpg', CH[1:]),
    ('Честер — общая сцена', 'Честер — общая сцена_int_den.jpg', 'chester_scena_den.jpg', CH[:2]),
    ('Честер — общая сцена', 'Честер — общая сцена_int_noch.jpg', 'chester_scena_noch.jpg', CH[:2]),
    ('Элегант — диван и два кресла', 'Элегант — диван и два кресла_int_den.jpg', 'elegant_divan_2kresla_den.jpg', EL[1:]),
    ('Элегант — диван и два кресла', 'Элегант — диван и два кресла_int_noch.jpg', 'elegant_divan_2kresla_noch.jpg', EL[1:]),
    ('Элегант — диван и кресло, v3', 'Элегант — диван и кресло, v3_int_den.jpg', 'elegant_divan_kreslo_den.jpg', EL[1:]),
    ('Элегант — диван и кресло, v3', 'Элегант — диван и кресло, v3_int_noch.jpg', 'elegant_divan_kreslo_noch.jpg', EL[1:]),
    ('Элегант — общая сцена', 'Элегант — общая сцена_int_den.jpg', 'elegant_scena_den.jpg', EL[:2]),
    ('Элегант — общая сцена', 'Элегант — общая сцена_int_noch.jpg', 'elegant_scena_noch.jpg', EL[:2]),
    ('Стандарт — офис, v2', 'Стандарт — офис, v2_34_svet.jpg', 'standart_ofis_34_svet.jpg', ['standart-stul']),
    ('Стандарт — офис, v2', 'Стандарт — офис, v2_34_temn.jpg', 'standart_ofis_34_temn.jpg', ['standart-stul']),
    ('Стандарт — офис, v2', 'Стандарт — офис, v2_int_den.jpg', 'standart_ofis_den.jpg', ['standart-stul']),
    ('Стандарт — офис, v2', 'Стандарт — офис, v2_int_noch.jpg', 'standart_ofis_noch.jpg', ['standart-stul']),
    ('Стандарт — конференция и штабель', 'Стандарт — конференция и штабель_34_svet.jpg', 'standart_konf_34_svet.jpg', ['standart-stul']),
    ('Стандарт — конференция и штабель', 'Стандарт — конференция и штабель_34_temn.jpg', 'standart_konf_34_temn.jpg', ['standart-stul']),
    ('Стандарт — конференция и штабель', 'Стандарт — конференция и штабель_int_den.jpg', 'standart_konf_den.jpg', ['standart-stul']),
    ('Стандарт — конференция и штабель', 'Стандарт — конференция и штабель_int_noch.jpg', 'standart_konf_noch.jpg', ['standart-stul']),
    ('Лекса кресло', 'Лекса_расстановка_01_напротив.jpg', 'leksa_rasstanovka_01_naprotiv.jpg', LX),
    ('Лекса кресло', 'Лекса_расстановка_02_спинками.jpg', 'leksa_rasstanovka_02_spinkami.jpg', LX),
    ('Лекса кресло', 'Лекса_расстановка_03_отдельно.jpg', 'leksa_rasstanovka_03_otdelno.jpg', LX),
    ('Лекса кресло', 'Лекса_система_коворкинг_утро_v3.jpg', 'leksa_kovorking_utro.jpg', LX),
    ('Лекса кресло', 'Лекса_система_коворкинг_вечер_v3.jpg', 'leksa_kovorking_vecher.jpg', LX),
]
FRED = [('Фред v5_34_svet.jpg', 'sun'), ('Фред v5_34_temn.jpg', 'moon'), ('Фред_int_den_v4_профиль_30x15.jpg', 'day'), ('Фред v5_int_noch.jpg', 'night')]

os.makedirs(X, exist_ok=True)
pa_path = F + 'assort/photo_add.json'
PA = json.load(open(pa_path, encoding='utf-8')) if os.path.exists(pa_path) else {}
if not os.path.exists(pa_path + '.before-rex2811'): shutil.copy2(pa_path, pa_path + '.before-rex2811')
n = 0
for folder, fn, out, codes in SC:
    src = U + folder + '/' + fn; dst = X + out
    Image.open(src).verify()                       # битый кадр — ошибка сразу
    if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(src): shutil.copy2(src, dst)
    for c in codes:
        L = PA.setdefault(c, [])
        if dst not in L: L.append(dst); n += 1
json.dump(PA, open(pa_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

d = F + 'ai/fred-box2-kreslo'; os.makedirs(d, exist_ok=True)
for fn, kind in FRED:
    Image.open(U + 'Фред/' + fn).convert('RGB').save(d + '/' + kind + '.png')
okp = F + 'assort/oknight.json'; OK = json.load(open(okp, encoding='utf-8'))
if 'fred-box2-kreslo' not in OK:
    if not os.path.exists(okp + '.before-rex2811b'): shutil.copy2(okp, okp + '.before-rex2811b')
    OK.append('fred-box2-kreslo'); json.dump(OK, open(okp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('сцен:', len(SC), 'файлов | новых привязок:', n, '| карточек в photo_add:', len(PA), '| Фред: 4 вида, oknight', 'fred-box2-kreslo' in OK)
