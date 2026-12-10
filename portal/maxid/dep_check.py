# 10.12.2026 ревью P4-3 (max2): выкладка бота MAX для разовых скриптов maxid — прежняя версия запоминается для отката,
# после promote рабочее развёртывание читается и сверяется с ожидаемой версией. Локальные копии обновлять только после promote().
import json, os, sys
sys.path.insert(0, '/home/claude/fabrika/work/selfdeploy'); import dep
H = os.path.dirname(os.path.abspath(__file__))
DEP = json.load(open(os.path.join(H, 'max_dep.json'), encoding='utf-8'))['max_dep']
def active():
    v = dep.call({'op': 'versions', 's': 'max'})
    return [d.get('deploymentConfig', {}).get('versionNumber') for d in v.get('deployments') or [] if d.get('deploymentId') == DEP]
def promote(ver, desc):
    was = active()
    if len(was) != 1: sys.exit('STOP: не удалось прочитать рабочую версию бота MAX (%s) — promote не делаю' % was)
    os.makedirs(os.path.join(H, 'max'), exist_ok=True)
    with open(os.path.join(H, 'max', 'last_promote.json'), 'w', encoding='utf-8') as f: json.dump({'prev': was[0], 'new': ver, 'desc': desc}, f, ensure_ascii=False)
    r = dep.call({'op': 'promote', 's': 'max', 'v': ver, 'dep': DEP, 'desc': desc})
    now = active()
    print('promote v%s (было v%s) → %s; откат: promote v%s' % (ver, was[0], r.get('error') or 'ок', was[0]))
    if now != [ver]: sys.exit('ВНИМАНИЕ: после выкладки работает %s, а не v%s — локальные копии НЕ обновлены; откат: promote v%s' % (now, ver, was[0]))
    return was[0]
def save_once(path, text):
    """Бэкап «до»: пишется один раз, повторный запуск его не затирает."""
    if not os.path.exists(path):
        with open(path, 'w', encoding='utf-8') as f: f.write(text)
