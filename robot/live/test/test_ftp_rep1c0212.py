# 02.12.2026, Т. В.: «с завтрашнего дня забираешь с FTP отчёты» — отчёты 1С в /stores выкладываются целиком (st/f/<id>.bin), один раз на версию файла
import json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ftp_sync as FS, io, openpyxl


def X(tag, n=3):
    wb = openpyxl.Workbook(); ws = wb.active
    for i in range(n): ws.append([tag, i])
    b = io.BytesIO(); wb.save(b); return b.getvalue()
from test_ftp_rep2811 import FakeFTP, run_sync


def test_reports_published_whole_once():
    L = tempfile.mkdtemp()
    rep = '/stores/Отчёт по менеджерам в разрезе офисов продаж claude.xlsx'
    fake = FakeFTP({'/stores/ryazan.xlsx': X('city'), rep: X('R'), '/stores/Реестр заявок ОМТС.xlsx': X('O')}); js = {'ftp_shrink.json': {'off': 1}}
    r, pub = run_sync(L, fake, js)
    assert r['state'] == 'ok', r
    idx = {i['p']: i for i in pub['ftp_idx.bin']['items']}
    fid = idx[rep].get('id')
    assert fid and pub.get('f/' + fid) == len(fake.files[rep]), 'отчёт выложен целиком'
    assert idx['/stores/Реестр заявок ОМТС.xlsx'].get('id'), 'русское имя — тоже отчёт'
    assert not idx['/stores/ryazan.xlsx'].get('id'), 'таблица города — по-старому, без файла'
    assert '/stores/ryazan.xlsx' in pub['ftp_stores.bin']['stores'], 'строки городов по-прежнему'
    js['ftp_state.json']['t'] = ''; fake.got = []
    r, pub = run_sync(L, fake, js)
    assert rep not in fake.got, 'тот же файл второй раз не качается'
    assert {i['p']: i for i in pub['ftp_idx.bin']['items']}[rep].get('id') == fid, 'id в описи остаётся'
    fake.files[rep] = X('N', 7); js['ftp_state.json']['t'] = ''
    r, pub = run_sync(L, fake, js)
    nid = {i['p']: i for i in pub['ftp_idx.bin']['items']}[rep].get('id')
    assert nid and nid != fid and pub.get('f/' + nid) == len(fake.files[rep]), 'новая версия отчёта — новый файл'


if __name__ == '__main__':
    test_reports_published_whole_once(); print('ok')
