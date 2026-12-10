#!/usr/bin/env python3
"""04.12.2026, Т. В.: «переключи бота в режим Claude на сутки для Сотрудник12». Режим Claude для человека:
личные сообщения боту MAX идут сразу к Claude (без базы знаний/GPT), пока не истёк срок. Настройка: settings k='claude_mode' v={uid: до_мс}.
python3 cmode_deploy.py → патч MaxCorePrivate.gs (mx_dialogSelf) + выкладка бота MAX."""
import os, sys, json, subprocess, tempfile, time
sys.path.insert(0, '/home/claude/fabrika/work/selfdeploy'); import dep
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import dep_check   # 10.12.2026 ревью P4-3: promote с проверкой и записью версии для отката
H = os.path.dirname(os.path.abspath(__file__))
def files(g): fs = g['files']; return fs if isinstance(fs, list) else [dict(name=k, **v) for k, v in fs.items()]
g = dep.call({'op': 'get', 's': 'max'}); f = next(x for x in files(g) if x['name'] == 'MaxCorePrivate'); src = f['source']
if 'mx_claudeMode' in src: print('уже выложено'); sys.exit(0)
src0 = src
anchor = "  if (typeof kb_find === 'function' && text.length >= 6 && !/^\\//.test(text)) {"
assert src.count(anchor) == 1, ('якорь', src.count(anchor))
add = """  if (mx_claudeMode(uid) && mx_pushOn()) {                                         // 04.12.2026, Т. В.: режим Claude на срок — сразу к Claude, без базы/GPT
    var cmid = String(((m || {}).body || {}).mid || '');
    var cok = mx_pushOut({ src: 'max', who: name + ' (id ' + uid + ') [режим Claude]', chat: String(uid), id: 'max:dm:' + (cmid || Date.now()), text: text.slice(0, 3000) + (mx_attNote(m) ? '\\n' + mx_attNote(m) : '') + '\\n(ответ: op dm uid=' + uid + ')' }, true);
    mx_sendUser(uid, cok ? 'Принял — отвечает Claude, ответ придёт сюда.' : 'Не получилось передать — напишите, пожалуйста, ещё раз чуть позже.');
    mx_log('dm', 'режим Claude: ' + name + ' → push ' + (cok ? 'ok' : 'нет')); return;
  }
"""
src = src.replace(anchor, add + anchor)
src += """
/** 04.12.2026: режим Claude для человека — settings 'claude_mode' = {uid: срок_мс}; истёк — обычный режим. */
function mx_claudeMode(uid) {
  try { var cm = mx_set('claude_mode'); if (typeof cm === 'string') cm = JSON.parse(cm || '{}'); var until = Number((cm || {})[String(uid)] || 0); return until > Date.now(); } catch (x) { return false; }
}
"""
with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as t: t.write(src)
r = subprocess.run(['node', '--check', t.name], capture_output=True, text=True); os.unlink(t.name); assert r.returncode == 0, r.stderr[-400:]
if '--dry' in sys.argv: print('dry ok'); sys.exit(0)   # 10.12.2026 ревью P4-3: пробный режим ничего не пишет
dep_check.save_once(os.path.join(H, 'max', 'MaxCorePrivate.before-cmode0412.gs'), src0)
p = dep.call({'op': 'patch', 's': 'max', 'base': g['sha'], 'put': {'MaxCorePrivate': {'type': 'SERVER_JS', 'source': src}}, 'desc': '04.12: режим Claude для человека на срок'})
print('patch', {k: v for k, v in p.items() if k != 'files'}); assert p.get('ok'), p
dep_check.promote(p['version'], '04.12: режим Claude на срок')
open(os.path.join(H, 'max', 'MaxCorePrivate.gs'), 'w', encoding='utf-8').write(src)
