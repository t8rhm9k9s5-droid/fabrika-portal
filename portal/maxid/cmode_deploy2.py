#!/usr/bin/env python3
"""04.12.2026: режим Claude без push (push в боте MAX выключен): сообщения в очередь mx_claude_q + op 'cq' для чтения Claude.
python3 cmode_deploy2.py [--dry]"""
import os, sys, subprocess, tempfile
sys.path.insert(0, '/home/claude/fabrika/work/selfdeploy'); import dep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import dep_check   # 10.12.2026 ревью P4-3: promote с проверкой и записью версии для отката
H = os.path.dirname(os.path.abspath(__file__))
def files(g): fs = g['files']; return fs if isinstance(fs, list) else [dict(name=k, **v) for k, v in fs.items()]
def chk(src, n):
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as t: t.write(src)
    r = subprocess.run(['node', '--check', t.name], capture_output=True, text=True); os.unlink(t.name); assert r.returncode == 0, (n, r.stderr[-400:])
g = dep.call({'op': 'get', 's': 'max'}); F = {x['name']: x['source'] for x in files(g)}
pv, ops = F['MaxCorePrivate'], F['MaxCoreOps']
if 'mx_claudeQ' in pv: print('уже выложено'); sys.exit(0)
ops0 = ops
a = "  if (mx_claudeMode(uid) && mx_pushOn()) {"
assert pv.count(a) == 1
pv = pv.replace(a, """  if (mx_claudeMode(uid) && !mx_pushOn()) {                                        // 04.12: push выключен — в очередь mx_claude_q, Claude читает op 'cq'
    var qok = mx_claudeQ(uid, name, text + (mx_attNote(m) ? '\\n' + mx_attNote(m) : ''), String(((m || {}).body || {}).mid || ''));
    mx_sendUser(uid, qok ? 'Принял — отвечает Claude, ответ придёт сюда.' : 'Не получилось передать — напишите, пожалуйста, ещё раз чуть позже.');
    mx_log('dm', 'режим Claude (очередь): ' + name + ' → ' + (qok ? 'ok' : 'нет')); return;
  }
""" + a)
pv += """
/** 04.12.2026: очередь сообщений «режима Claude» (лист mx_claude_q: ts, uid, name, mid, text). */
function mx_claudeQ(uid, name, text, mid) {
  try { var sh = sheet_('mx_claude_q'); if (sh.getLastRow() < 1) sh.appendRow(['ts', 'uid', 'name', 'mid', 'text']);
    sh.appendRow([Date.now(), String(uid), String(name || ''), String(mid || ''), String(text || '').slice(0, 6000)]); return true; } catch (x) { mx_log('err', 'claude_q: ' + mx_errText(x)); return false; }
}
"""
b = "    if (op === 'read') return mx_opRead(q);"
assert ops.count(b) == 1
if "op === 'cq'" not in ops: ops = ops.replace(b, b + """
    if (op === 'cq') { var csh = sheet_('mx_claude_q'), cl = csh.getLastRow(); if (cl < 2) return { ok: true, msgs: [] }; var cv = csh.getRange(2, 1, cl - 1, 5).getValues(), since = Number(q.since) || 0;   // 04.12: очередь режима Claude
      return { ok: true, msgs: cv.filter(function (r) { return Number(r[0]) > since; }).map(function (r) { return { ts: Number(r[0]), uid: String(r[1]), name: r[2], mid: r[3], text: r[4] }; }) }; }""")
chk(pv, 'MaxCorePrivate'); chk(ops, 'MaxCoreOps')
if '--dry' in sys.argv: print('dry ok'); sys.exit(0)   # 10.12.2026 ревью P4-3: пробный режим ничего не пишет
dep_check.save_once(os.path.join(H, 'max', 'MaxCoreOps.before-cq0412.gs'), ops0)
p = dep.call({'op': 'patch', 's': 'max', 'base': g['sha'], 'put': {'MaxCoreOps': {'type': 'SERVER_JS', 'source': ops}, 'MaxCorePrivate': {'type': 'SERVER_JS', 'source': pv}}, 'desc': '04.12: режим Claude — очередь mx_claude_q + op cq'})   # 10.12.2026 ревью P4-3: оба файла одним патчем — половинчатой версии не бывает
print('patch', {k: v for k, v in p.items() if k != 'files'}); assert p.get('ok'), p
dep_check.promote(p['version'], '04.12: режим Claude — очередь')
open(os.path.join(H, 'max', 'MaxCorePrivate.gs'), 'w', encoding='utf-8').write(pv); open(os.path.join(H, 'max', 'MaxCoreOps.gs'), 'w', encoding='utf-8').write(ops)
