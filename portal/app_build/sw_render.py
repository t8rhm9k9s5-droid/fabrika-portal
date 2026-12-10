# «Фабрика» — подстановка меток в шаблон Service Worker (enc/enc_sw.js). 10.12.2026, ревью P4-50: раньше список меток жил в двух местах
# (build_enc.py и tools/live_patch.py), новые метки __OFFPLAN__ и /*__OFFLINE__*/ добавили только в первое — заплатка перестала собираться.
# Теперь обе сборки зовут render_sw(); новая метка добавляется здесь одна.
import re
MARK_RX = re.compile(r'__[A-Z][A-Z0-9_]*__|/\*__[A-Z][A-Z0-9_]*__\*/')


def offplan_of(sw_text):
    """значение OFF_PLAN из готового sw.js (чтобы заплатка воспроизвела действующий sw.js, а не посчитала новый размер)"""
    m = re.search(r'const OFF_PLAN = (\{[^;\n]*\});', sw_text)
    return m.group(1) if m else '{}'


def render_sw(template, version, offplan, offline_js):
    """шаблон → готовый sw.js; метка, оставшаяся в тексте, — ошибка (иначе страница получит «__X__» вместо кода)"""
    out = template.replace('/*__OFFLINE__*/', offline_js).replace('__OFFPLAN__', offplan).replace('__VERSION__', version)
    left = [m for m in MARK_RX.findall(out) if m not in offline_js]
    if left: raise ValueError('в sw.js остались неподставленные метки: ' + ', '.join(sorted(set(left))))
    return out
