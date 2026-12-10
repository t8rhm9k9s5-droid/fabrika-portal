"""05.12.2026: itm.authentic — только верхний заголовок приёмного сервера; дописанный отправителем «pass» не засчитывается. Запуск: cd live && python3 test/test_auth0512.py"""
import email, email.policy, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm as IT
def msg(*ars):
    m = email.message.EmailMessage(policy=email.policy.default)
    for a in ars: m['Authentication-Results'] = a
    m['From'] = 'user163@example.org'; return m
good = 'mx.google.com; dkim=pass header.i=@fabrikant.su; spf=pass smtp.mailfrom=user163@example.org; dmarc=pass (p=NONE) header.from=fabrikant.su'
bad = 'mx.google.com; spf=fail smtp.mailfrom=user163@example.org; dmarc=fail header.from=fabrikant.su'
fake = 'evil.example; dkim=pass header.d=fabrikant.su; dmarc=pass header.from=fabrikant.su'
assert IT.authentic(msg(good), 'user163@example.org')[0]
assert not IT.authentic(msg(bad, fake), 'user163@example.org')[0], 'подделка ниже настоящего заголовка'
assert not IT.authentic(msg(fake), 'user163@example.org')[0], 'только чужой заголовок'
assert not IT.authentic(msg('mx.google.com.evil.example; dmarc=pass header.from=fabrikant.su'), 'user163@example.org')[0]
assert IT.authentic(msg('mxs.mail.ru; dkim=pass header.d=fabrikant.su'), 'user163@example.org')[0], 'itm@ — Mail.ru'
print('  ✓ подлинность: только заголовок Google/Mail.ru, подделка не проходит\nALL OK')
