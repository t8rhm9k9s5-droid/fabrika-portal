"""10.12.2026 ревью P4-34/P4-35: tenders.py — в сообщение входят столько закупок, сколько помещается, хвост и подпись не обрезаются.
Запуск: cd live && python3 -I test/test_rev1012_tenders.py"""
import datetime, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tenders as T
today = datetime.date(2026, 12, 10)
its = [{'law': '223', 'num': '3%019d' % i, 'end': '2026-12-30', 'cust': 'Заказчик ' + 'х' * 80, 'region': 'Рязанская обл.', 'nmc': 5e6,
        'name': 'Поставка мебели ' + 'м' * 190, 'url': 'https://zakupki.gov.ru/epz/order/notice/view/common-info.html?regNumber=' + '3%019d' % i} for i in range(15)]
cfg = {'msg_max': 12, 'laws': ['223'], 'price_min': 1e6, 'min_workdays': 7, 'bidder': 'Жилпромсервис', 'sig': '⚙ Фабрика · сама, по графику'}
txt, n = T.msg_pack({'first': 'Сотрудник11'}, its, cfg, today)
assert len(txt) <= T.LIMIT and txt.endswith(cfg['sig']) and 0 < n < 15, (len(txt), n)
assert ('и ещё %d' % (15 - n)) in txt, txt[-300:]
assert txt.count('-ФЗ · №') == n
print('ALL OK', n)
