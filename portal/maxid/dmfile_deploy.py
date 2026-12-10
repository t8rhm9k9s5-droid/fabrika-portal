#!/usr/bin/env python3
"""04.12.2026, Т. В.: «презентации Имя21 в MAX — именно PDF-файлы» → op dm принимает file (id файла на Диске 1c@), как op post."""
import os, sys, subprocess, tempfile
sys.path.insert(0, '/home/claude/fabrika/work/selfdeploy'); import dep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import dep_check   # 10.12.2026 ревью P4-3: promote с проверкой и записью версии для отката
H = os.path.dirname(os.path.abspath(__file__))
def files(g): fs = g['files']; return fs if isinstance(fs, list) else [dict(name=k, **v) for k, v in fs.items()]
def chk(src, n):
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as t: t.write(src)
    r = subprocess.run(['node', '--check', t.name], capture_output=True, text=True); os.unlink(t.name); assert r.returncode == 0, (n, r.stderr[-400:])
g = dep.call({'op': 'get', 's': 'max'}); F = {x['name']: x['source'] for x in files(g)}
ops = F['MaxCoreOps']
if 'dm: файл' in ops: print('уже выложено'); sys.exit(0)
ops0 = ops
a = "  var r = mx_sendUser(uid, text);\n"
assert ops.count(a) == 1, ops.count(a)
ops = ops.replace(a, """  var dx = null;                                                                        // 04.12.2026 (dm: файл): PDF с Диска 1c@ вложением в личное
  if (q.file) { var dfa = mx_opFileAtt_(String(q.file)); if (!dfa.ok) { postMark_(id, 'failed', '', dfa.error); return { ok: false, error: dfa.error }; } dx = { attachments: [dfa.att] }; }
  var r = mx_sendUser(uid, text, dx);
  for (var di = 0; di < 4 && dx && r[0] === 400 && /not\\.ready/.test(JSON.stringify(r[1] || {})); di++) { Utilities.sleep(1500 + 1500 * di); r = mx_sendUser(uid, text, dx); }
""")
chk(ops, 'MaxCoreOps')
if '--dry' in sys.argv: print('dry ok'); sys.exit(0)   # 10.12.2026 ревью P4-3: пробный режим ничего не пишет
dep_check.save_once(os.path.join(H, 'max', 'MaxCoreOps.before-dmfile0412.gs'), ops0)
p = dep.call({'op': 'patch', 's': 'max', 'base': g['sha'], 'put': {'MaxCoreOps': {'type': 'SERVER_JS', 'source': ops}}, 'desc': '04.12: dm с файлом'})
print('patch', {k: v for k, v in p.items() if k != 'files'}); assert p.get('ok'), p
dep_check.promote(p['version'], '04.12: dm с файлом')
open(os.path.join(H, 'max', 'MaxCoreOps.gs'), 'w', encoding='utf-8').write(ops)
