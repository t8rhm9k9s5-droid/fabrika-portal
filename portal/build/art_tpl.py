"""Templates for the claude.ai artifact: the artifact cannot serve .docx/.xlsx, so the library page fetches <file>.json
({"name", "b64"}) and hands it to claude.use('downloads').save (gen_library.py, «Шаблоны для заполнения»).
   python3 art_tpl.py  ->  /home/claude/build/art_extra/library/regs/<NN_id_fill.ext>.json  (only for the artifact; Pages serves the files themselves)"""
from _cg1_build_io import read_file as _cg1_read_file
import base64, glob, json, os
SRC = '/home/claude/library/raw/regs'
OUT = '/home/claude/build/art_extra/library/regs'
os.makedirs(OUT, exist_ok=True)
keep = set()
for p in sorted(glob.glob(SRC + '/*_fill.docx') + glob.glob(SRC + '/*_fill.xlsx')):
    n = os.path.basename(p); keep.add(n + '.json')
    j = json.dumps({'name': n, 'b64': base64.b64encode(_cg1_read_file(p, 'rb')).decode()})
    q = os.path.join(OUT, n + '.json')
    if not os.path.exists(q) or _cg1_read_file(q) != j:
        with open(q, 'w') as _cg1_inline_output:
            _cg1_inline_output.write(j)
for n in os.listdir(OUT):
    if n not in keep: os.remove(os.path.join(OUT, n))
# типовые договоры юриста (27.10.2026): library/raw/dogovory/*.doc|docx → art_extra/library/dogovory/<file>.json
SRC2, OUT2 = '/home/claude/library/raw/dogovory', '/home/claude/build/art_extra/library/dogovory'
os.makedirs(OUT2, exist_ok=True); keep2 = set()
for p in sorted(glob.glob(SRC2 + '/*.doc') + glob.glob(SRC2 + '/*.docx')):
    n = os.path.basename(p); keep2.add(n + '.json')
    j = json.dumps({'name': n, 'b64': base64.b64encode(_cg1_read_file(p, 'rb')).decode()})
    q = os.path.join(OUT2, n + '.json')
    if not os.path.exists(q) or _cg1_read_file(q) != j:
        with open(q, 'w') as _cg1_inline_output:
            _cg1_inline_output.write(j)
for n in os.listdir(OUT2):
    if n not in keep2: os.remove(os.path.join(OUT2, n))
print('art_tpl:', len(keep), 'wrappers in', OUT, '+', len(keep2), 'in', OUT2)
