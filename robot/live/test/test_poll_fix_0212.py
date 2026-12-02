import os, sys, datetime; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mx_poll as MP
class LDs:
    @staticmethod
    def is_lead(name=None, uid=None, mail=None, owner_uid=None, people=None):
        return 'рук' if (mail == 'boss@x' or 'Начальников' in str(name or '') or str(uid) == '7') else ''
MP.LD = LDs
today = datetime.date(2026, 12, 2)
org = {'boss@x': ['Начальников Иван', 'директор', 'ОП'], 'ban@x': ['Запретова Анна', 'менеджер', 'ОП'], 'ok@x': ['Работников Пётр', 'менеджер', 'ОП']}
cfg = {'ban': [{'surname': 'Запретова'}]}
mails = [x[1] for x in MP.q_people(org, cfg, today, set())]
assert mails == ['ok@x'], mails                                   # руководитель и запрет по фамилии — не адресаты
names = {'7': 'Начальников Иван', '8': 'Работников Пётр'}
MP.person = lambda cfg, org, nm, uid: {'mail': 'boss@x' if uid == 7 else 'ok@x', 'fio': nm}
got = MP.q_marked('вопрос Начальникову и Работникову', [(7, False), (8, False)], names, cfg, org, [], today, set())
assert list(got) == ['ok@x'], got                                 # упоминание руководителя — без личного письма
assert MP.banned(cfg, today, mail='ban@x', name=org['ban@x'][0])  # копия руководителю с запретом по фамилии — отсекается
assert 'user5@example.org' not in MP.Q_TO_DEF and MP.ITM == 'user5@example.org'
print('FIX 02.12 OK')
