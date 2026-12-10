#!/usr/bin/env python3
"""Дата снимка остатков для рассылок «Остатки» и проверка свежести (ревью 10.12.2026, находки P4-56 и P4-59).

Снимок = дата папки отчёта 1С на FTP (work/ftp_reports/ГГГГ-ММ-ДД) или файла work/rezervy_0412/daily/ГГГГ-ММ-ДД.xlsx:
отчёт «Товары на складах … вчерашним днём» за этот день = остаток на начало этого дня; эта дата и ставится на слайды.

Свежесть по производственному календарю (правило Т. В.: в выходные отчётов нет): снимок годен, если он не старше
предыдущего рабочего дня. В понедельник снимок пятницы — годен; во вторник снимок пятницы — устарел (пропущен понедельник).
Праздники и рабочие субботы — из робота (app_build/host/live/mx_ctl.py: HOLIDAYS, WORKSAT), как в tasks/check_slot.py.
"""
import datetime as dt, json, os, re

MSK = dt.timezone(dt.timedelta(hours=3))
MXCTL = '/home/claude/app_build/host/live/mx_ctl.py'
META = 'rows_meta.json'


def _cal():
    try:
        s = open(MXCTL, encoding='utf-8').read()
        get = lambda k: set(re.findall(r"'(\d{4}-\d\d-\d\d)'", (re.search(k + r"\s*=\s*\{([^}]*)\}", s) or [None, ''])[1]))
        return get('HOLIDAYS'), get('WORKSAT')
    except Exception:
        return set(), set()


def workday(d, cal=None):
    hol, sat = cal or _cal()
    return (d.weekday() < 5 or d.isoformat() in sat) and d.isoformat() not in hol


def prev_workday(d, cal=None):
    cal = cal or _cal(); x = d - dt.timedelta(days=1)
    while not workday(x, cal): x -= dt.timedelta(days=1)
    return x


def today():
    return dt.datetime.now(MSK).date()


def check(snapshot, now=None, cal=None):
    """→ (годен?, пояснение). snapshot, now — date или 'ГГГГ-ММ-ДД'."""
    s = dt.date.fromisoformat(str(snapshot)); n = dt.date.fromisoformat(str(now)) if now else today()
    if s > n: return False, 'снимок остатков %s — из будущего (сегодня %s)' % (s.strftime('%d.%m.%Y'), n.strftime('%d.%m.%Y'))
    pw = prev_workday(n, cal)
    if s < pw:
        return False, 'снимок остатков %s старше суток: сегодня %s, прошлый рабочий день %s — нужен свежий отчёт 1С' % (
            s.strftime('%d.%m.%Y'), n.strftime('%d.%m.%Y'), pw.strftime('%d.%m.%Y'))
    return True, 'снимок остатков %s — свежий' % s.strftime('%d.%m.%Y')


def write_meta(out_dir, snapshot, files):
    json.dump({'snapshot': str(snapshot), 'files': files, 'made': dt.datetime.now(MSK).isoformat(timespec='seconds')},
              open(os.path.join(out_dir, META), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def read_meta(rows_path):
    p = os.path.join(os.path.dirname(os.path.abspath(rows_path)), META)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None
