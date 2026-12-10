# -*- coding: utf-8 -*-
"""Сводная таблица «Структура и обязанности» (08.12.2026, задача Т. В.: выгрузка актуальной структуры с портала «Структура»).
Одна строка — один человек: отдел — должность — ФИО — руководитель — обязанности (+ контакты, вопросы с портала, источник).
Источники только те, что уже есть: data_fabrikant.py (люди, отделы, участки), ko_data.py (функционал коммерческого отдела, чистовик),
справочник портала «Кому звонить» (build/calls_frag.html, вопросы), build/data/ko_staff.json (маркетинг). Чего нет — «не описаны» / «уточнить».
Результат: out/Структура_и_обязанности_<редакция>.xlsx (автофильтр, закреплённая шапка)."""
import json, os, re
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import data_fabrikant as D
import ko_data as K

SRC = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(SRC)
OUT = os.path.join(ROOT, "out", f"Структура_и_обязанности_{D.REDACTION}.xlsx")
key = lambda n: re.sub(r"[^а-яa-z0-9]", "", (n or "").lower().replace("ё", "е"))
short = lambda n: (lambda p: p[0] + " " + " ".join(x[0] + "." for x in p[1:3]) if len(p) > 1 else n)((n or "").split())
NOT = "не описаны"

# вопросы «Кому звонить» с портала (если файла нет — колонка пустая)
TOPICS = {}
try:
    s = open("/home/claude/build/calls_frag.html", encoding="utf-8").read()
    i = s.find('"topics":') + len('"topics":')
    for t in json.JSONDecoder().raw_decode(s[i:])[0]:
        for w in t.get("who") or []: TOPICS.setdefault(w.get("id"), []).append(t.get("q", ""))
except Exception as e: print("вопросы портала:", e)
KOS = {}
try:
    for p in json.load(open("/home/claude/build/data/ko_staff.json", encoding="utf-8"))["people"]: KOS[key(p["name"])] = p
except Exception as e: print("ko_staff.json:", e)

# функционал коммерческого отдела — чистовик ko_master
KO = {}
for g, pp in K.PEOPLE:
    for p in pp: KO[p["name"]] = dict(p, group=g)
def ko_duties(p):
    out = []
    if p.get("purpose"): out.append("Назначение: " + p["purpose"])
    out += ["• " + d for d in p.get("duties") or []]
    return "\n".join(out)

# участки: мастер → описание участка
AREA_OF = {}
for a in D.AREAS:
    w = a.get("who")
    txt = f"Участок {a['n']} «{a['title']}»: {', '.join(a['blocks'])}; ≈ {a['staff']} чел." + (f" {a['note']}." if a.get("note") else "")
    if w: AREA_OF.setdefault(w["name"], []).append(txt)
    for t in a.get("team") or []: AREA_OF.setdefault(t["name"], []).append(txt + (" " + D.DEPARTMENTS["prod"].get("areas_note", "") if a.get("free") else ""))
_n = D.NIGHT
AREA_OF.setdefault(_n["who"]["name"], []).append("Ночная смена: " + ", ".join(_n["blocks"]) + ". " + _n["note"])

rows, seen = [], set()
def add(dept, p, boss, src_note=""):
    nm = p.get("name") or ""
    if not nm or p.get("fillable"): return
    k = key(nm)
    if k in seen: return
    seen.add(k)
    if nm in KO:
        q = KO[nm]; duties = ko_duties(q) or NOT; boss = q.get("boss") or boss; role = q.get("role") or p.get("role"); src = "функционал КО (ko_master, чистовик)"
    elif nm in AREA_OF:
        duties = "\n".join(AREA_OF[nm]); role = p.get("role"); src = "участки производства (пакет)"
    else:
        duties = NOT; role = p.get("role"); src = ""
        kp = KOS.get(k)
        if kp and kp.get("purpose") and "опишет" not in kp["purpose"]: duties = "Назначение: " + kp["purpose"]; src = "портал «Фабрика» (ko_staff.json)"
        elif kp and kp.get("purpose"): src = "портал (ko_staff): " + kp["purpose"]
    rows.append([dept, role, nm, boss or "уточнить", duties,
                 ", ".join(p.get("emails") or []), ", ".join(p.get("phones") or []), p.get("extra", ""),
                 "; ".join(TOPICS.get(k, [])), (src + ("; " if src and src_note else "") + src_note).strip()])

TOP = "—"
add("Руководство", D.EMPLOYEE9, TOP)
add("Руководство", D.EMPLOYEE19, "уточнить")
add("Руководство", D.EMPLOYEE3, "уточнить")
for p in D.DIRECTORS: add("Директора направлений", p, "уточнить")
add("Приёмная", D.SECRETARY, "уточнить")
TECH = "Сотрудник20 А. В. (технический директор)"
for k in D.DEPT_ORDER:
    d = D.DEPARTMENTS[k]; t = d["title"]
    head = d["heads"][0]["name"] if d["heads"] else ""
    if k in D.TECH_DEPTS: dept_boss = TECH
    elif k == "marketing": dept_boss = "Сотрудник20 Т. В. (коммерческий директор), решение 26.10"
    else: dept_boss = "уточнить"
    for i, p in enumerate(d["heads"]):
        if p["name"] == "Сотрудник19 Сотрудник52 Отчество1" and k == "aho":
            p = dict(p, role="Заведующий автотранспортом (транспортный участок) и начальник сторожевой службы")
            add(t + " · Сторожевая служба", p, dept_boss); continue
        add(t, p, dept_boss if i == 0 else (short(head) if head else dept_boss))
    for p in d["staff"]:
        if p.get("shifts"):
            for sh, names in p["shifts"]:
                for n in [x.strip() for x in names.split(",") if x.strip()]:
                    add(t, dict(name=n, role=f"Сторож · {sh.lower()} (график на октябрь)", extra="сутки через трое"), short(head) if head else dept_boss,
                        "состав смен — график Сотрудник19 С. В. на октябрь; ноябрь/декабрь — уточнить")
            continue
        if not re.search(r"[а-яё]", p.get("name", ""), re.I) or p["name"].startswith("КПП"): continue
        boss = short(head) if head else dept_boss
        if p["name"] in AREA_OF and k == "prod" and "Мастер" in p.get("role", ""): boss = "Сотрудник28 В. В. (директор по производству; по схеме участков)"
        add(t, p, boss)
    for sg in d.get("subgroups", []):
        add(t + " · " + sg["title"], sg["head"], "Сотрудник20 Т. В. (коммерческий директор)")
        for p in sg["staff"]: add(t + " · " + sg["title"], p, short(sg["head"]["name"]))

# «Сотрудник2 Имя1 бухгалтер (ФИО уточняется)» — ФИО уточнить
CHANGES = [
    ("Сотрудник39 Сотрудник34 Отчество3", "Филиалы, г. Краснодар · менеджер", "не работает с 04.12.2026; дела и обещания клиентам (18 пунктов) переданы Сотрудник4 М. И. 08.12 (решение Т. В.)", "исключён(а) из структуры"),
    ("Сотрудник42 Имя2", "Направление e-commerce · офис-менеджер", "не работает (Т. В., 14.11.2026); кто ведёт маркетплейсы вместо неё — уточнить у Сотрудник20 А. А.", "исключена из структуры и функционала КО"),
    ("Сотрудник48 Сотрудник44 Отчество8", "Ключевые клиенты · офис-менеджер", "в декрете (записи 04.12 и 07.12.2026); дата начала и кто ведёт ООО «ОнЛайн Трейд» — уточнить", "осталась в структуре с пометкой"),
    ("Сотрудник27 Имя3 Отчество1", "Производство · мастер мягкой мебели", "телефон +7 000 000-00-04 — из справочника портала", "внесён телефон"),
    ("Сотрудник22 Сотрудник49 Отчество20", "ОМТС · менеджер ОМТС", "второй номер +7 000 000-00-01 — из справочника портала (менеджер по доставке, 29.10)", "добавлен номер"),
    ("Главный бухгалтер", "Бухгалтерия", "ФИО нового главного бухгалтера не известно (Т. В. 14.11); на плане здания портала — Сотрудник43 В. Л. (доска «Компания» 30.09, до вакансии)", "уточнить"),
]

wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Структура и обязанности"
H = ["Отдел", "Должность", "ФИО", "Руководитель", "Обязанности", "Почта", "Телефон", "Кабинет / город / примечание",
     "К кому по каким вопросам (портал «Кому звонить»)", "Источник обязанностей"]
ws.append(H)
for r in rows: ws.append(r)
hf = PatternFill("solid", fgColor="B3001B"); bold = Font(bold=True, color="FFFFFF")
for c in ws[1]: c.font = bold; c.fill = hf; c.alignment = Alignment(wrap_text=True, vertical="center")
W = [26, 34, 30, 30, 80, 28, 24, 28, 40, 30]
for i, w in enumerate(W, 1): ws.column_dimensions[get_column_letter(i)].width = w
for row in ws.iter_rows(min_row=2):
    for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
    if row[4].value == NOT: row[4].font = Font(color="8A8A8A", italic=True)
ws.freeze_panes = "A2"
ws.auto_filter.ref = f"A1:{get_column_letter(len(H))}{ws.max_row}"

w2 = wb.create_sheet("Изменения 08.12")
w2.append(["Кто", "Где", "Что изменилось / что известно", "Как учтено"])
for r in CHANGES: w2.append(list(r))
for c in w2[1]: c.font = bold; c.fill = hf
for i, w in enumerate([34, 38, 90, 34], 1): w2.column_dimensions[get_column_letter(i)].width = w
for row in w2.iter_rows(min_row=2):
    for c in row: c.alignment = Alignment(wrap_text=True, vertical="top")
w2.auto_filter.ref = f"A1:D{w2.max_row}"

_by = {}
for r in rows: _by.setdefault(r[0], []).append(r[4] == NOT)
none = sorted(k for k, v in _by.items() if all(v)); part = sorted(k for k, v in _by.items() if any(v) and not all(v))
w3 = wb.create_sheet("О файле")
for line in [f"ГК «Фабрикант» — структура и обязанности · редакция {D.REDACTION}",
             "Люди, отделы, контакты — пакет «Структура» (data_fabrikant.py), сверен с порталом «Фабрика» 08.12.2026 (портал новее — в приоритете).",
             "Обязанности: коммерческий отдел — функционал ko_master (чистовик, ред. " + K.EDITION + "); мастера и кладовщики — описание участков; остальные — «не описаны».",
             "Руководитель: для коммерческого отдела — «Подчиняется» из функционала; для остальных — руководитель отдела по оргструктуре; где подчинение не задокументировано — «уточнить».",
             "Отделы без описанных обязанностей: " + ", ".join(none) + ".",
             "Описаны частично (есть строки «не описаны»): " + ", ".join(part) + ".",
             f"Строк: {len(rows)}."]:
    w3.append([line])
w3.column_dimensions["A"].width = 160
wb.properties.title = f"Структура и обязанности — редакция {D.REDACTION}"; wb.properties.creator = "ГК «Фабрикант»"
wb.save(OUT)
print("saved", OUT, "| строк", len(rows), "| без обязанностей:", sum(1 for r in rows if r[4] == NOT))
print("не описаны целиком:", ", ".join(none)); print("частично:", ", ".join(part))
