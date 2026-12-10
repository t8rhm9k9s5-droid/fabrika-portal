# Правила владельца и администраторов — в RULES.md и АДМИНИСТРАТОРЫ.md. 03.12.2026 (ревью п.5): команды принимаются только из каналов с проверкой (бот с привязкой, чат), не из текста писем и не из кода.
"""«Фабрика» — руководство: бот вопросов не задаёт (03.11.2026).

Т. В. Сотрудник20: «Мне вопросы бот не задаёт, так же не задаёт вопросы Сотрудник13, Сотрудник28 и Сотрудник7».
Список — leaders.json рядом с кодом (один на весь робот: mx_ctl, mx_poll, remind, max_hist, sales_ctl).

is_lead(name=..., uid=..., mail=..., owner_uid=...) → ФИО руководителя или '' — кто это по имени в MAX, id в MAX или почте.
Имя в MAX опознаётся так (регистр и «ё» не важны, падежи фамилии — по основе):
  • фамилия + имя («Сотрудник7 Сотрудник10», «Сотрудник10 Сотрудник7»), фамилия + инициал имени («Сотрудник7 М.», «Сотрудник28 В. В.»);
  • имя + инициал фамилии («Сотрудник33 М», «Сотрудник37 Р.»);
  • имя и отчество («Сотрудник33 Отчество1»);
  • только фамилия — если в leaders.json "unique_surname": true (Сотрудник13, Сотрудник7);
  • точное имя из "names".
Не руководство: инициалы не те («Сотрудник7 О.», «Сотрудник20 А. А.»), другое имя при той же фамилии («Сотрудник28 Имя18»).
Python 3.6 (хостинг)."""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
_C = {'path': None, 'mt': None, 'people': []}


def _n(s):
    return ' '.join(re.sub(r'[^0-9a-zа-я]+', ' ', str(s or '').lower().replace('ё', 'е')).split())


def _stem(w):
    """основа фамилии/имени для падежей: сотрудник7 → сотрудник7, мирова → миров, сотрудник8 → сотрудник8, тимур → тимур"""
    w = _n(w)
    for end in ('ский', 'ская', 'цкий', 'цкая'):
        if w.endswith(end): return w[:-2]
    if w.endswith('ова') or w.endswith('ева') or w.endswith('ина'): return w[:-1]
    if len(w) > 5 and w[-1] in 'аяйь': return w[:-1]
    return w


def load(path=None):
    p = path or os.environ.get('FABRIKA_LEADERS') or os.path.join(HERE, 'leaders.json')    # FABRIKA_LEADERS — только для тестов
    try: mt = os.path.getmtime(p)
    except OSError: mt = None
    if _C['path'] == p and _C['mt'] == mt: return _C['people']
    out = []
    try:
        with open(p, encoding='utf-8') as _cg2_file_1:
            raw = json.load(_cg2_file_1).get('people') or []
    except Exception: raw = []
    for x in raw:
        parts = _n(x.get('fio')).split()
        if len(parts) < 2: continue
        sur, first = parts[0], parts[1]
        pat = parts[2] if len(parts) > 2 else ''
        out.append({'fio': x.get('fio') or '', 'sur': _stem(sur), 'sur0': sur[0], 'first': first, 'first_st': _stem(first), 'pat': pat, 'pat_st': _stem(pat),
                    'mail': set(str(m).strip().lower() for m in x.get('mail') or [] if m),
                    'uids': set(str(u) for u in x.get('uids') or [] if u not in (None, '')),
                    'names': set(_n(nm) for nm in x.get('names') or [] if nm),
                    'unique': bool(x.get('unique_surname'))})
    _C.update({'path': p, 'mt': mt, 'people': out})
    return out


def _owner_fio(people):
    for p in people:
        if 'user4@example.org' in p['mail']: return p['fio']
    return people[0]['fio'] if people else ''


def _name_hit(p, toks):
    full = ' '.join(toks)
    if full in p['names']: return True
    words = [t for t in toks if len(t) > 1]
    inits = [t for t in toks if len(t) == 1]
    has_sur = any(w.startswith(p['sur']) for w in words)
    has_first = any(w.startswith(p['first_st']) for w in words)
    has_pat = bool(p['pat']) and any(w.startswith(p['pat_st']) for w in words)
    other = [w for w in words if not (w.startswith(p['sur']) or w.startswith(p['first_st']) or (p['pat'] and w.startswith(p['pat_st'])))]
    if has_sur:
        if has_first: return True
        if inits: return inits[0] == p['first'][0] and (len(inits) < 2 or not p['pat'] or inits[1] == p['pat'][0])
        if other: return False                                   # «Сотрудник28 Имя18» — другое имя
        return p['unique']
    if has_first and has_pat and not other: return True          # «Сотрудник33 Отчество1»
    if has_first and inits and not other: return inits[0] == p['sur0']   # «Сотрудник33 М», «Сотрудник37 Р.»
    return False


def is_lead(name=None, uid=None, mail=None, owner_uid=None, people=None):
    """→ ФИО руководителя ('' — не руководство)"""
    people = load() if people is None else people
    if uid not in (None, '') and owner_uid not in (None, '') and str(uid) == str(owner_uid): return _owner_fio(people) or 'владелец'
    u = '' if uid in (None, '') else str(uid)
    ml = str(mail or '').strip().lower()
    toks = _n(name).split() if name else []
    for p in people:
        if u and u in p['uids']: return p['fio']
        if ml and ml in p['mail']: return p['fio']
        if toks and _name_hit(p, toks): return p['fio']
    return ''


def mails():
    """все почты руководства (нижний регистр) — убрать из получателей напоминаний"""
    s = set()
    for p in load(): s |= p['mail']
    return s
