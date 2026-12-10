"""05.12.2026: FTP — старые копии st/f убранных файлов удаляются со второго полного обхода (unpublish_files). Запуск: cd live && python3 test/test_ftp_gone0512.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import test_ftp_2811 as T
dropped = []
T.unpublish_files = lambda fids: (dropped.extend(fids), (len(fids), 0))[1]     # publish_file (лямбда теста) видит это через __globals__
L = tempfile.mkdtemp(); OLD = 'deadbeef' * 3
files = {'/catalog/products/1/photos/main_a.jpg': b'x' * 1000}
r, js, pub, _ = T.run_sync(L, files, {'pub': {OLD: '/gone.jpg'}, 'psz': {OLD: 100}})
st = js['ftp_state.json']
assert not dropped and OLD in st['gone_prev'] and OLD not in st['pub'], 'первый обход — только отметка'
st['t'] = ''; r, js, pub, _ = T.run_sync(L, files, st)
assert dropped == [OLD] and OLD not in js['ftp_state.json']['gone_prev'], dropped
# вернувшийся файл не удаляется
dropped.clear(); st = js['ftp_state.json']; fid_a = [f for f, p in st['pub'].items() if p.endswith('main_a.jpg')][0]
st['gone_prev'] = [fid_a]; st['t'] = ''; T.run_sync(L, files, st)
assert not dropped, 'файл снова есть на FTP — копию не трогать'
print('  ✓ FTP: удаление старых копий со второго обхода, вернувшиеся не трогаются\nALL OK')
