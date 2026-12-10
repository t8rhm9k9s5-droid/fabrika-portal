# 29.11.2026 (агент pochta): раскладка 1c@ — прочитанные письма с тематическим ярлыком Claude (FILED_LABELS: «Служебные», …)
# и наши уведомления FetchMeter уходят из «Входящих»; непрочитанное, «Портал: в работе», звёздочка и письма без ярлыка — не трогаются.
# Макет Gmail — из test_tidy_1c (его проверки при импорте тоже прогоняются).
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_tidy_1c as B
import itm_arch as IA

ok = 0
def check(c, m):
    global ok
    assert c, m; ok += 1; print('  ✓', m)

SLU, KOM = B.U7('Служебные'), B.U7('Коммерческий отдел')
INBOX, DONE, NOP, WORK = B.INBOX, B.DONE, B.NOP, B.WORK
FL = B.FL + [(SLU, 'Служебные', '\\hasnochildren'), (KOM, 'Коммерческий отдел', '\\hasnochildren')]
SELF = 'AiWork Фабрикант <user1@example.org>'
B.SPEC[:] = [
    (1, 'Сотрудник12 <user23@example.org>', 'Re: Заказы с товаром на складе', 2, {INBOX, SLU}, {'\\Seen'}),   # разобрано Claude 27.11 → «Служебные»
    (2, 'Сотрудник45 <user40@example.org>', 'Re: Камеры регистратора 2', 2, {INBOX, SLU}, set()),  # не прочитано — ждёт
    (3, 'Сотрудник4 <user9@example.org>', 'План декабрь', 2, {INBOX, KOM, WORK}, {'\\Seen'}),             # «Портал: в работе» — не трогать
    (4, 'Сотрудник8 <user17@example.org>', 'Re: Каширка 43', 1, {INBOX, SLU}, {'\\Seen', '\\Flagged'}),  # звёздочка — не трогать
    (5, SELF, 'FetchMeter бот MAX: 8 за час, 9 за сутки', 3, {INBOX}, {'\\Seen'}),                   # наше уведомление → «Не для портала»
    (6, SELF, 'Re: Открытые заказы старше 180 дней', 3, {INBOX}, {'\\Seen'}),                         # наше письмо без ярлыка — не трогать
    (7, 'Сотрудник87 <user68@example.org>', 'ведомость амортизации', 2, {INBOX}, {'\\Seen'}),           # прочитано без ярлыка — не трогать
    (8, 'Сотрудник12 <user23@example.org>', 'Re: отгрузки', 2, {INBOX, DONE, SLU}, {'\\Seen'}),             # «Учтено» главнее темы
    (9, SELF, 'FetchMeter Telegram-бот: 5 за час', 3, {INBOX}, set()),                                # непрочитанное уведомление — не трогать
]
B.R_GIDS = set()
T, S, jl, js = B.home(); G = B.build()
R = IA.tidy_1c(G, FL, 'INBOX', 9, T, jl, js, lambda *a: None, now=B.NOW, md='on')
check(B.gids(G, INBOX) == [2, 3, 4, 6, 7, 9], 'во «Входящих» остались: непрочитанное, «в работе», звёздочка, письма без ярлыка — ' + str(B.gids(G, INBOX)))
check(1 in B.gids(G, SLU) and G.m[1]['flags'] == {'\\Seen'}, 'прочитанное с «Служебные» → в «Служебные», флаги не менялись')
check(5 in B.gids(G, NOP), 'прочитанное уведомление FetchMeter → «Не для портала»')
check(8 in B.gids(G, DONE) and 8 not in B.gids(G, INBOX), '«Учтено на портале» главнее тематического ярлыка')
check(all(G.m[g]['flags'] == f for g, _f, _s, _d, _l, f in B.SPEC), 'ни у одного письма флаги не менялись')
check(not any(c[0] in ('STORE', 'MOVE') and c[1] == INBOX and c[2] in ('2', '3', '4', '6', '7', '9') for c in G.calls), 'по оставленным — ни STORE, ни MOVE')
check(R['last']['moved'] == {'Служебные': 1, 'Не для портала': 1, 'Учтено на портале': 1} and R['wait'] == 2 and R['left'] == 4,
      'итог: ' + json.dumps(R['last'], ensure_ascii=False))
B.assert_safe(G, 'тематические ярлыки')
T, S, jl, js = B.home(); G = B.build()
R = IA.tidy_1c(G, FL, 'INBOX', 9, T, jl, js, lambda *a: None, now=B.NOW, md='plan')
check(not any(c[0] in ('MOVE', 'STORE') for c in G.calls) and R['moved'] == {'Служебные': 1, 'Не для портала': 1, 'Учтено на портале': 1}, 'plan: только подсчёт, тот же итог')
print('test_tidy_1c_filed: прошло', ok, '— ALL OK')
