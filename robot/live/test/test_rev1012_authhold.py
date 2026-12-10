"""10.12.2026 ревью P4-41: неподтверждённый отчёт не теряется — отложен; адрес в cfg.json → auth_allow — принимается.
Запуск: cd live && python3 -I -W ignore test/test_rev1012_authhold.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mock_home as MH
M = MH.make('smtp', 'imap', passwords=False)
LV = MH.load_live(M)
raw = b'From: user35@example.org\r\nSubject: Otchet\r\nMessage-ID: <1@x>\r\n\r\ntext'
warn = []
assert LV._auth_gate(raw, '1c@', warn) is False and warn and not warn[0]['taken']
hold = os.path.join(LV.STATE, 'auth_hold'); assert len(os.listdir(hold)) == 1
got = []; LV.ingest_message = lambda r, recv: got.append(r) or ['rep']
assert LV._auth_replay([]) == 0 and len(os.listdir(hold)) == 1, 'без разрешения — ждёт'
LV.CFG['auth_allow'] = ['user35@example.org']
assert LV._auth_replay([]) == 1 and got == [raw] and not os.listdir(hold), 'разрешили — принят из отложенных'
assert LV._auth_gate(raw, '1c@', []) is True, 'новые письма разрешённого адреса — сразу'
print('ALL OK')
