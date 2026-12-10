"""Тест glonass.py — трекеры (04.11.2026): молчит / стоит / с ошибками, рабочие часы, ремонт и «не проверять», отчёт 09:05 по рабочим дням,
отправка только при send: true, данные устарели, массовый сбой, gl.bin trackers / trackers_sum / trackers_report, встраивание в run().
Без сети. Python 3.6 (хостинг): python3 test/test_glonass_trackers.py"""
import datetime, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import glonass as GL

ok = 0


def check(c, m, info=''):
    global ok
    if not c: print('  ✗', m, '—', str(info)[:600]); raise AssertionError(m)
    ok += 1; print('  ✓', m)


D = datetime.datetime
TMP = tempfile.mkdtemp(prefix='gltrk_')


def cfg_with(**kw):
    p = os.path.join(TMP, 'cfg_%d.json' % len(os.listdir(TMP)))
    json.dump(kw, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return GL.trk_cfg(p)


# REDACTED_B64_2 1. настройки
c0 = GL.trk_cfg(os.path.join(TMP, 'нет.json'))
check(c0['silent_h'] == 6 and c0['send'] is False and c0['to'] == ['user11@example.org', 'user41@example.org'] and c0['cc'] == [] and c0['_err'] is None,
      'нет файла настроек — по умолчанию: 6 рабочих часов, отправка выключена, auto@ без копии itm@ (28.11)')
check('2026-11-04' in c0['_hol'] and c0['_w'] == (420, 1140), 'праздники — общий список mx_ctl.HOLIDAYS (04.11); рабочее окно 07:00–19:00')
here = GL.trk_cfg()                                                   # файл рядом с кодом (пакет) — те же значения, что по умолчанию
check(here['_err'] is None and all(here[k] == c0[k] for k in ('silent_h', 'send', 'to', 'cc', 'report_at', 'work_days')),   # 28.11: old_report в пакете false (решение 04.11), в умолчаниях True
      'glonass_trk_cfg.json из пакета читается и совпадает с умолчаниями', {k: here[k] for k in ('silent_h', 'send', 'to')})
bad = os.path.join(TMP, 'bad.json'); open(bad, 'w').write('{silent_h: 4')
cb = GL.trk_cfg(bad)
check(cb['silent_h'] == 6 and 'не прочитан' in cb['_err'], 'файл с ошибкой — умолчания и пометка _err')
c4 = cfg_with(silent_h='4', work=['8:00', '17:30'], to='не список', send='true')
check(c4['silent_h'] == 4.0 and c4['_w'] == (480, 1050) and c4['to'] == ['user11@example.org', 'user41@example.org'], 'настройки приводятся к типам: «4» → 4 ч, «8:00» → 08:00, не список — по умолчанию')

# REDACTED_B64_2 2. рабочие часы
check(abs(GL.work_h(D(2026, 11, 5, 10), D(2026, 11, 5, 13), c0) - 3) < 1e-9, 'рабочие часы внутри дня: 10:00–13:00 = 3 ч')
check(abs(GL.work_h(D(2026, 11, 6, 18), D(2026, 11, 9, 9, 5), c0) - (1 + 2 + 5 / 60.0)) < 1e-9, 'пятница 18:00 → понедельник 09:05: выходные не считаются (3,08 ч)')
check(abs(GL.work_h(D(2026, 11, 3, 18), D(2026, 11, 5, 9), c0) - 3) < 1e-9, '04.11 — праздник: вторник 18:00 → четверг 09:00 = 3 ч')
check(GL.work_h(D(2026, 11, 5, 20), D(2026, 11, 6, 6, 59), c0) == 0 and GL.work_h(D(2026, 11, 5, 13), D(2026, 11, 5, 12), c0) == 0, 'ночь — 0 ч; конец раньше начала — 0')
check(GL.work_h(D(2020, 1, 1), D(2026, 11, 6, 9), c0) < 400 * 12, 'очень давний сигнал — счёт не дальше 400 дней (не зависает)')

# REDACTED_B64_2 3. госномер
P = {'Газон NEXT Х 408 СТ 62': 'Х 408 СТ 62', 'SCANIA Х 806 РР 62': 'Х 806 РР 62', 'x408ct77': 'Х 408 СТ 77', 'K 344 TK 61': 'К 344 ТК 61',
     'Цистерна 431412': None, 'MERCEDES-BENZ GLS 450': None, 'АД-64С-Т400-2РКМ15': None, 'MERCEDES-BENZ AMG 63 С 001 СО 62': 'С 001 СО 62'}
check(all(GL.plate_of(k) == v for k, v in P.items()), 'госномер из названия: латиница → кириллица, код региона; «GLS 450», «Т400», «431412» — не госномер',
      {k: GL.plate_of(k) for k in P})
check(GL._pkey('Х 408 СТ 62') == GL._pkey('x408ct') == GL._pkey('X408CT77') == 'Х408СТ' and GL._pkey('D1') is None, 'ключ госномера — без пробелов, регистра и кода региона')
check(GL._car_title('Газон NEXT Х 408 СТ 62', 'Х 408 СТ 62') == 'Газон NEXT', 'название машины — без госномера')

# REDACTED_B64_2 4. классификация (пятница 06.11.2026, опрос «где сейчас» 09:05)
NOW = D(2026, 11, 6, 9, 10)
T0, T1 = '2026-11-06', '2026-11-05'
ST = {'t_now': '2026-11-06T09:05', 'ok_now': True, 'ids': {'S1': ['A', 'S', 'N', 'D', 'B', 'U', 'G', 'J', 'K', 'R', 'X', 'F', 'P']}, 'cars': [
    {'id': 'A', 'name': 'Audi A6 К 344 ТК 62', 'dt': '2026-11-06T09:04', 'speed': 55, 'lat': 54.60, 'lng': 39.70},
    {'id': 'S', 'name': 'Mercedes Sprinter', 'vrn': 'К 333 РВ 62', 'dt': '2026-11-06T09:00', 'speed': 0, 'lat': 54.7224, 'lng': 39.8357},
    {'id': 'N', 'name': 'Хино Н 615 СТ 62', 'dt': '2026-11-05T18:30', 'speed': 0, 'lat': 54.7224, 'lng': 39.8357},
    {'id': 'D', 'name': 'Газель NEXT М 050 СХ 62', 'dt': '2026-11-05T10:00', 'speed': 60, 'lat': 54.60, 'lng': 39.70, 'addr': 'Рязань, Московское ш.'},
    {'id': 'B', 'name': 'Газон NEXT Х 408 СТ 62', 'dt': '2026-11-05T11:00', 'speed': 0, 'lat': 54.7225, 'lng': 39.8356},
    {'id': 'U', 'name': 'SCANIA Х 806 РР 62', 'dt': '2026-10-28T18:23', 'speed': 0, 'lat': 38.84, 'lng': 65.78},
    {'id': 'G', 'name': 'Газон NEXT Е 916 ТА 62', 'dt': '2026-11-06T09:01', 'speed': None},
    {'id': 'J', 'name': 'SCANIA А 763 ОС 62', 'dt': '2026-11-06T09:02', 'speed': 0, 'lat': 54.70, 'lng': 39.80},
    {'id': 'K', 'name': 'Рено Мастер Е 367 СР 62', 'dt': '2026-11-06T09:03', 'speed': 40, 'lat': 54.65, 'lng': 39.75},
    {'id': 'R', 'name': 'Газель NEXT В 169 УВ 62', 'dt': '2026-11-02T12:00', 'speed': 0, 'lat': 54.7224, 'lng': 39.8357},
    {'id': 'X', 'name': 'Трактор', 'dt': None},
    {'id': 'F', 'name': 'CHANGAN А 995 УС 62', 'dt': '2026-11-06T15:00', 'speed': 0, 'lat': 54.62, 'lng': 39.72},
    {'id': 'P', 'name': 'Газон NEXT К 766 ТН 62', 'dt': '2026-11-06T09:03', 'speed': 0, 'lat': 38.84, 'lng': 65.78}],
    'trk': {T0: {'S': {'n': 40, 't0': '07:00', 't1': '09:00', 's': [{'a': '07:10', 'b': '09:00', 'min': 110}], 'gn': 0, 'end': ['2026-11-06T09:00', 54.7224, 39.8357]},
                 'P': {'n': 30, 't0': '07:00', 't1': '08:42', 's': [], 'gn': 0, 'end': ['2026-11-06T08:42', 54.88838, 39.74]}},
            T1: {'J': {'n': 900, 'gn': 4, 'gkm': 797.8, 'open': 0, 'bad': 0, 'km': 74.3, 'end': ['2026-11-05T18:00', 54.70, 39.80]},
                 'K': {'n': 600, 'gn': 0, 'gkm': 0, 'bad': 120, 'km': 88.0, 'end': ['2026-11-05T18:00', 54.65, 39.75]}}},
    'day': {T1: [{'id': 'A', 'km': 120.5, 'move_h': 3.1, 'trips': 4}, {'id': 'K', 'km': None, 'move_h': 2.0, 'trips': 3},
                 {'id': 'J', 'km': 864.1, 'move_h': 1.24, 'trips': 2}, {'id': 'S', 'km': 0, 'move_h': 0, 'trips': 0}]}}
REF = {'devices': {'Z': {'name': 'Hyundai погрузчик', 'vrn': None, 'schema': 'S1'}, 'A': {'name': 'Audi A6', 'schema': 'S1'},
                   'Y': {'name': 'Чужая схема', 'schema': 'S9'}}}
CFG = cfg_with(repair={'в169ув': {'until': '2026-11-10', 'note': 'ТО'}, 'Х 806 РР 99': {'until': '2026-11-01', 'note': 'старая отметка'}}, skip=['X'])
rows, sm = GL.tracker_rows(json.loads(json.dumps(ST)), REF, NOW, CFG)
by = {r['id']: r for r in rows}
check(sorted(by) == sorted(['A', 'S', 'N', 'D', 'B', 'U', 'G', 'J', 'K', 'R', 'X', 'F', 'P', 'Z']), 'по каждой машине — строка; ТС из справочника без «где сейчас» — тоже (Z); чужая схема без ответа — нет (Y)', sorted(by))
check(by['A']['st'] == 'ok' and by['A']['vrn'] == 'К 344 ТК 62' and by['A']['car'] == 'Audi A6', 'едет, на связи — «работает»; госномер и название раздельно')
check(by['S']['st'] == 'stand' and by['S'].get('since') == '2026-11-06T07:10' and 'не поломка' in by['S']['why'], 'на связи и стоит — «стоит» (не «молчит»), с какого времени — по треку', by['S'])
check(by['N']['st'] == 'stand' and by['N']['silent_h'] == 2.6 and by['N']['off_h'] == 14.6 and 'ночь, выходные' in by['N']['why'],
      'сигнал вчера в 18:30, ночь не считается: 2,6 раб. ч < 6 — не молчит', by['N'])
check(by['D']['st'] == 'silent' and by['D']['silent_h'] == 11.1 and 'в движении (60 км/ч' in by['D']['why'], 'пропал в движении — «молчит», подсказка: питание или GSM-антенна', by['D'])
check(by['B']['st'] == 'silent' and 'у базы' in by['B']['why'] and 'в ремонте' in by['B']['why'], 'молчит у базы — подсказка: стоит? отметить ремонт, иначе питание/SIM', by['B'])
check(by['U']['st'] == 'silent' and '2622 км от базы' in by['U']['why'] and 'роуминга' in by['U']['why'] and by['U']['why'].startswith('Молчит больше недели'),
      'дальний рейс (2622 км), старая отметка ремонта (срок прошёл) не действует — молчит, подсказка про роуминг', by['U'])
check(by['Z']['st'] == 'silent' and 'last' in by['Z'] and by['Z']['last'] is None and 'ни одного сигнала' in by['Z']['why'], 'ТС в справочнике, в «где сейчас» нет — «сигнала не было»', by['Z'])
check(by['G']['st'] == 'err' and by['G']['issues'][0]['k'] == 'nogps', 'связь есть, координат нет — «с ошибками»: антенна GPS', by['G'])
check(by['J']['st'] == 'err' and [x['k'] for x in by['J']['issues']] == ['coords', 'km'] and 'скачки координат вчера: 4 (убрано 798 км)' in by['J']['issues'][0]['t']
      and '864 км за 1,2 ч' in by['J']['issues'][1]['t'], 'скачки координат за вчера и неверный итог пробега — «с ошибками»', by['J'])
check(by['K']['st'] == 'err' and any('неверные координаты вчера: 120 из 600' in x['t'] for x in by['K']['issues']) and any('нет пробега за вчера' in x['t'] and '88 км' in x['t'] for x in by['K']['issues']),
      '20 % неверных точек и нет пробега в итоге ГЛОНАСС (по треку 88 км) — «с ошибками»', by['K'])
check(by['R']['st'] == 'repair' and by['R']['why'] == 'В ремонте до 10.11 — ТО.', 'отметка «в ремонте» по госномеру (другой регистр, без региона) — «в ремонте»', by['R'])
check(by['X']['st'] == 'skip', '«не проверять» (skip) — отдельно, в итог не входит')
check(by['F']['st'] == 'err' and by['F']['issues'][0]['k'] == 'time', 'время трекера в будущем — «с ошибками»: часы трекера', by['F'])
check(by['P']['st'] == 'err' and any(x['k'] == 'coords' and 'сбой сигнала' in x['t'] for x in by['P']['issues']), 'точка «где сейчас» — сбой сигнала (2600 км от трека за 20 мин) — «с ошибками»', by['P'])
check(sm == dict(sm, total=13, silent=4, err=5, repair=1, stand=2, ok=1, skip=1, never=1, stale=False, mass=False, km_all=False, t='2026-11-06T09:05', work='07:00–19:00', n_h=6.0),
      'сводка: всего 13 (без skip), молчат 4, с ошибками 5, в ремонте 1, стоят 2', sm)
check([r['st'] for r in rows][:5] == ['silent'] * 4 + ['err'] and rows[0]['id'] == 'Z' and rows[1]['id'] == 'U', 'порядок: молчащие (дольше всех — первыми), затем с ошибками…')
txt = json.dumps(rows, ensure_ascii=False)
check('+7' not in txt and 'password' not in txt.lower(), 'в строках нет телефонов и паролей')

# REDACTED_B64_2 5. настройки порога
r6, s6 = GL.tracker_rows(json.loads(json.dumps(ST)), REF, NOW, cfg_with(silent_h=2))
check({r['id']: r['st'] for r in r6}['N'] == 'silent' and s6['n_h'] == 2.0, 'порог 2 рабочих часа — машина с сигналом вчера в 18:30 уже «молчит»')

# REDACTED_B64_2 6. данные устарели, массовый сбой, пробега нет ни у кого
st_old = json.loads(json.dumps(ST)); st_old['t_now'] = '2026-11-06T07:00'
ro, so = GL.tracker_rows(st_old, REF, NOW, CFG)
check(so['stale'] and so['t'] == '2026-11-06T07:00' and GL.trk_report_text(ro, so, NOW, CFG) is None, 'опрос «где сейчас» 2 ч назад — «данные устарели», оценка на 07:00, отчёта нет')
check({r['id']: r for r in ro}['D']['silent_h'] == 9.0, 'при устаревших данных часы считаются до времени опроса, а не до «сейчас» (не завышаются)')
mst = {'t_now': '2026-11-06T09:05', 'cars': [{'id': str(i), 'name': 'Машина %d' % i, 'dt': '2026-11-05T1%d:%02d' % (0, i * 5), 'speed': 0, 'lat': 54.6, 'lng': 39.7} for i in range(6)] +
       [{'id': 'ok', 'name': 'Едет', 'dt': '2026-11-06T09:00', 'speed': 50, 'lat': 54.6, 'lng': 39.7}]}
rm, smm = GL.tracker_rows(mst, {}, NOW, c0)
check(smm['mass'] and smm['silent'] == 6, 'молчат 6 из 7 и все замолчали за полчаса — «массовый сбой»', smm)
Rm = GL.trk_report_text(rm, smm, NOW, c0)
# 03.12.2026 ревью: fallback glonass 'to' — 1c@, не itm@
check(Rm['mass'] and Rm['to'] == ['user1@example.org'] and not Rm['cc'] and 'сбой у ТК ГЛОНАСС' in Rm['text'] and 'похоже на сбой' in Rm['subj'],
      'массовый сбой — отчёт только владельцу: «похоже на сбой ТК ГЛОНАСС», ответственному не адресован', Rm)
kst = {'t_now': '2026-11-06T09:05', 'cars': [{'id': k, 'name': 'М' + k, 'dt': '2026-11-06T09:00', 'speed': 30, 'lat': 54.6, 'lng': 39.7} for k in 'abcd'],
       'trk': {T1: {k: {'n': 100, 'km': 50} for k in 'abcd'}}, 'day': {T1: [{'id': k, 'km': None, 'trips': 2} for k in 'abcd']}}
rk, skk = GL.tracker_rows(kst, {}, NOW, c0)
check(skk['km_all'] and all(r['st'] == 'ok' for r in rk), 'пробега за вчера нет ни у одной машины — сбой разбора/ТК ГЛОНАСС: по машинам не считается', skk)

# REDACTED_B64_2 7. текст отчёта
R = GL.trk_report_text(rows, sm, NOW, CFG)
T = R['text']
check(R['to'] == ['user11@example.org', 'user41@example.org'] and R['cc'] == [] and R['n'] == 4 and R['e'] == 5, 'кому — auto@ (ответственный за транспорт), без копии itm@ (28.11)', R)
check(R['subj'] == 'ГЛОНАСС: молчат 4 из 13 трекеров, с ошибками 5 — 06.11', 'тема: молчат N из M, с ошибками, дата', R['subj'])
check(T.startswith('Коллеги, добрый день!') and 'молчат 4 из 13 — нет связи дольше 6 рабочих часов (рабочее время — 07:00–19:00' in T, 'обращение и итог с порогом и рабочим временем')
check('1. Hyundai погрузчик — сигнала не было ни разу.' in T and '2. SCANIA, Х 806 РР 62 — последний сигнал 28.10 18:23, нет связи 63 раб. ч (207 ч).' in T
      and 'Газель NEXT, М 050 СХ 62 — последний сигнал 05.11 10:00, нет связи 11 раб. ч (23 ч).' in T, 'молчащие: машина, госномер, последний сигнал, сколько часов нет связи', T)
check(T.count('   ') >= 4 and 'Связь пропала в движении' in T, 'у каждой молчащей — подсказка, что проверить')
check('Работают с ошибками:' in T and 'Е 916 ТА 62 — связь есть' in T, 'раздел «с ошибками»')
check('питание трекера — предохранитель, клеммы, выключатель массы' in T and 'SIM-карту — баланс' in T and 'антенны GSM и GPS/ГЛОНАСС' in T, 'что сделать: питание, SIM, антенна')
check('Если машина в ремонте или не на ходу — ответьте, пожалуйста' in T and 'в ремонте до 11.11' in T, 'если машина в ремонте — как отметить (ответом на письмо)')
check('Отмечены «в ремонте» (в отчёт не входят): Газель NEXT, В 169 УВ 62 — в ремонте до 10.11 — ТО.' in T, 'машины в ремонте — отдельной строкой', T[-600:])
check('в копии' not in T and '+7' not in T and 'Терёхина, 14' in T, 'без копии Т. В. (28.11: itm@ в копию не ставим); телефонов в тексте нет')
RL = GL.trk_report_text(rows, sm, NOW, cfg_with(to=['user4@example.org'], cc=[]))
check(RL['text'].startswith('Добрый день!') and 'ответьте' not in RL['text'] and 'Для сведения' in RL['text'], 'получатель — руководитель (leaders.json): без просьб и вопросов, «для сведения»', RL['text'][:300])
ok_rows = [r for r in rows if r['st'] in ('ok', 'stand', 'repair', 'skip')]
check(GL.trk_report_text(ok_rows, dict(sm, silent=0, err=0), NOW, CFG) is None, 'молчащих и с ошибками нет — отчёта нет (пустых писем не шлём)')
check('1 рабочего часа' in GL.trk_report_text(rows, sm, NOW, cfg_with(silent_h=1))['text'], 'склонение: «дольше 1 рабочего часа»')

# REDACTED_B64_2 8. когда готовится отчёт и отправка
sent, saves, order = [], [], []
nf = lambda subj, text, to, cc=None: (sent.append((subj, text, to, cc)), order.append('notify'), {'mail': 'ok (очередь)', 'max': 'ok'})[2]
sv = lambda: (saves.append(1), order.append('save'))
st = json.loads(json.dumps(ST))
GL.trk_step(st, REF, D(2026, 11, 6, 8, 50), CFG, nf, lambda *a: None, sv)
check(st['trackers_sum']['silent'] == 4 and 'trk_rep' not in st and not sent, 'до 09:05 — трекеры посчитаны, отчёта ещё нет')
r = GL.trk_step(st, REF, NOW, CFG, nf, lambda *a: None, sv)
check(r['day'] == '2026-11-06' and r['subj'].startswith('ГЛОНАСС: молчат 4 из 13') and r['send'] is False and not sent and not saves,
      'с 09:05 — отчёт подготовлен (state trk_rep), отправки нет: send выключен', r)
r2 = GL.trk_step(st, REF, D(2026, 11, 6, 12, 0), CFG, nf, lambda *a: None, sv)
check(r2['t'] == '2026-11-06T09:10', 'второй раз за день отчёт не пересобирается')
for when, name in ((D(2026, 11, 4, 9, 30), 'праздник 04.11'), (D(2026, 11, 7, 9, 30), 'суббота'), (D(2026, 11, 6, 19, 30), 'после 19:00 (тихие часы)')):
    s2 = json.loads(json.dumps(ST)); s2['t_now'] = when.strftime('%Y-%m-%dT%H:%M')
    GL.trk_step(s2, REF, when, CFG, nf, lambda *a: None)
    check('trk_rep' not in s2 and s2['trackers_sum'], name + ' — отчёта нет, трекеры посчитаны')
s3 = json.loads(json.dumps(ST)); s3['t_now'] = '2026-11-06T08:00'
GL.trk_step(s3, REF, NOW, CFG, nf, lambda *a: None)
check('trk_rep' not in s3, 'данные «где сейчас» устарели — отчёт не строится (попробует при следующем опросе)')
s4 = json.loads(json.dumps(ST)); CS = cfg_with(send=True, repair={'в169ув': {'until': '2026-11-10', 'note': 'ТО'}}, skip=['X'])
r4 = GL.trk_step(s4, REF, NOW, CS, nf, lambda *a: None, sv)
check(len(sent) == 1 and sent[0][2] == ['user11@example.org', 'user41@example.org'] and sent[0][3] == [] and r4['sent'] == {'mail': 'ok (очередь)', 'max': 'ok'},
      'send: true — одно письмо: кому auto@, без копии (28.11)', sent)
check(order[:2] == ['save', 'notify'], '«отчёт за сегодня готов» записан ДО отправки (обрыв — без второго письма)', order)
GL.trk_step(s4, REF, D(2026, 11, 6, 15, 0), CS, nf, lambda *a: None, sv)
check(len(sent) == 1, 'второй раз за день не отправляется')
s5 = json.loads(json.dumps(ST)); sent.clear()
GL.trk_step(s5, REF, NOW, cfg_with(send='true'), nf, lambda *a: None)
check(not sent and s5['trk_rep']['send'] is False, 'send: "true" строкой — не отправка (только true)')
old3 = []
nf3 = lambda subj, text, to: old3.append(to) or 'ok'
s6 = json.loads(json.dumps(ST)); GL.trk_step(s6, REF, NOW, CS, nf3, lambda *a: None)
check(old3 == [['user11@example.org', 'user41@example.org']] and s6['trk_rep']['sent'] == 'ok', 'прежний notify без копии — получатели одним списком')
s7 = {'t_now': '2026-11-06T09:05', 'cars': [ST['cars'][0]]}
r7 = GL.trk_step(s7, {}, NOW, CS, nf, lambda *a: None)
check(r7['none'] is True and len(sent) == 0, 'все на связи — «отчёт не нужен», писем нет')

# REDACTED_B64_2 9. gl.bin
pub = GL.trackers_pub({}, st, '2026-11-06')
check(pub['trackers_sum']['silent'] == 4 and len(pub['trackers']) == 14 and pub['trackers_report']['subj'] == st['trk_rep']['subj'] and pub['trackers_report']['send'] is False,
      'gl.bin: trackers (по машинам), trackers_sum (сводка), trackers_report (текст на сегодня)')
check(set(pub['trackers'][0]) >= {'id', 'car', 'vrn', 'last', 'st', 'why'} and set(by['D']) >= {'silent_h', 'off_h'}, 'строка: машина, госномер, последний сигнал, часы без связи, причина-подсказка')
check('trackers_report' not in GL.trackers_pub({}, st, '2026-11-07') and 'trackers_report' not in GL.trackers_pub({}, s7, '2026-11-06'),
      'текст отчёта в gl.bin — только сегодняшний и только если он есть')
check('trackers' not in GL.trackers_pub({}, {}, '2026-11-06'), 'проверки ещё не было — полей нет (страница блок не рисует)')

# REDACTED_B64_2 10. run(): встраивание, прежний отчёт 08:30, без пароля
PW = 'Sekr3t-Pa$$'
d = tempfile.mkdtemp(prefix='glrun_'); os.makedirs(os.path.join(d, 'state'))
open(os.path.join(d, 'glonass'), 'w').write('login=fabrikant\npassword=%s\n' % PW)
store, pubs, logs = {}, {}, []
now = datetime.datetime.now(GL.MSK).replace(tzinfo=None)
f = lambda x: x.strftime('%Y-%m-%dT%H:%M')


def call(method, params, timeout=25):
    if method == 'Login': return 'TOKEN-abcdef-123456'
    if method == 'EnumSchemas': return [{'ID': 'S1', 'Name': 'Фабрикант'}]
    if method == 'EnumDevices': return {'Items': [{'ID': 'D1', 'Name': 'Газель NEXT М 050 СХ 62'}, {'ID': 'D2', 'Name': 'SCANIA Х 806 РР 62'}, {'ID': 'D3', 'Name': 'Без связи'}]}
    if method in ('EnumGeoFences', 'GetGeofences'): return []
    if method == 'GetOnlineInfoAll': return {'D1': {'ID': 'D1', 'Name': 'Газель NEXT М 050 СХ 62', 'LastPosition': {'Lat': 54.62, 'Lng': 39.74}, 'DTLocal': f(now - datetime.timedelta(minutes=2)), 'Speed': 40},
                                             'D2': {'ID': 'D2', 'Name': 'SCANIA Х 806 РР 62', 'LastPosition': {'Lat': 54.72, 'Lng': 39.83}, 'DTLocal': f(now - datetime.timedelta(days=40)), 'Speed': 0}}
    if method in ('GetTrips', 'GetTripsTotal'): return {}
    if method == 'GetTrack': return {}
    raise AssertionError(method)


GL.call = call
calls_dev = []
real_dev = GL.dev_report
GL.dev_report = lambda *a, **k: calls_dev.append(1)
GL.TRK_CFG_FILE = os.path.join(TMP, 'нет.json')
res = GL.run(d, lambda *a: logs.append(' '.join(map(str, a))), lambda n, df: json.loads(json.dumps(store[n])) if n in store else df,
             lambda n, v: store.__setitem__(n, json.loads(json.dumps(v))), lambda n, o: pubs.__setitem__(n, json.loads(json.dumps(o))), f)
G = pubs.get('gl.bin') or {}
byg = {r['id']: r for r in G.get('trackers') or []}
check(res['state'] in ('ok', 'частично') and G.get('trackers_sum', {}).get('total') == 3 and byg['D1']['st'] == 'ok' and byg['D2']['st'] == 'silent' and byg['D3']['st'] == 'silent',
      'run(): gl.bin — trackers и trackers_sum (3 машины: едет, молчит 40 дней, ни разу)', (res, G.get('trackers_sum'), byg))
check(byg['D2']['vrn'] == 'Х 806 РР 62' and store['glonass.json']['trackers_sum']['silent'] == 2, 'госномер из названия; сводка и в state/glonass.json')
check(calls_dev == [1], 'прежний отчёт 08:30 (dev_report) — по умолчанию вызывается, как раньше')
cfo = os.path.join(TMP, 'old_off.json'); json.dump({'old_report': False}, open(cfo, 'w')); GL.TRK_CFG_FILE = cfo
store['glonass.json']['ts_now'] = 0; calls_dev.clear()
GL.run(d, lambda *a: logs.append(' '.join(map(str, a))), lambda n, df: json.loads(json.dumps(store[n])) if n in store else df,
       lambda n, v: store.__setitem__(n, json.loads(json.dumps(v))), lambda n, o: pubs.__setitem__(n, json.loads(json.dumps(o))), f)
check(calls_dev == [], 'old_report: false — прежний отчёт 08:30 выключен')
GL.dev_report = real_dev
blob = json.dumps([store, pubs, logs], ensure_ascii=False)
check(PW not in blob and 'TOKEN-abcdef' not in blob, 'пароля и токена нет ни в state, ни в gl.bin, ни в журнале')
GL.trk_step = lambda *a, **k: 1 / 0
store['glonass.json']['ts_now'] = 0
GL.run(d, lambda *a: logs.append(' '.join(map(str, a))), lambda n, df: json.loads(json.dumps(store[n])) if n in store else df,
       lambda n, v: store.__setitem__(n, json.loads(json.dumps(v))), lambda n, o: pubs.__setitem__(n, json.loads(json.dumps(o))), f)
check('ZeroDivisionError' in (store['glonass.json'].get('trkr_err') or '') and pubs['gl.bin'].get('cars'), 'сбой проверки трекеров не портит остальное: gl.bin публикуется, ошибка — в state')
print('ALL OK', ok)
