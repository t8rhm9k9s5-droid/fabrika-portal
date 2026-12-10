"""10.12.2026 ревью P4-43: подлинность письма — только верхний Authentication-Results, комментарии в скобках не считаются.
Запуск: cd live && python3 -I test/test_rev1012_auth.py"""
import email, email.policy, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm as IT, mail_cmd as MC
def msg(*ars):
    raw = ''.join('Authentication-Results: %s\r\n' % a for a in ars) + 'From: user176@example.org\r\nSubject: x\r\n\r\nx'
    return email.message_from_string(raw, policy=email.policy.default)
for f in (IT.authentic, MC.authentic):
    ok, why = f(msg('mx.google.com; dkim=pass header.i=@fabrikant.su'), 'user176@example.org'); assert ok, why
    # нет настоящего верхнего: сверху чужой сервер, ниже подделка с именем нашего
    ok, why = f(msg('evil.example; none', 'mx.google.com; dkim=pass header.i=@fabrikant.su'), 'user176@example.org'); assert not ok, why
    # слова в комментарии
    ok, why = f(msg('mx.google.com; dkim=fail (dkim=pass header.i=@fabrikant.su) header.i=@evil.ru; spf=softfail (spf=pass smtp.mailfrom=fabrikant.su) smtp.mailfrom=evil.ru'), 'user176@example.org'); assert not ok, why
print('ALL OK')
