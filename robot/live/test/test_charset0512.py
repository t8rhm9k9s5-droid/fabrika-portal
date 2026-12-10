"""05.12.2026 ревью №6: письмо с charset=unknown-8bit — текст без исключения (itm.body_text, mail_cmd.body_text). Запуск: cd live && python3 test/test_charset0512.py"""
import email, email.policy, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import itm, mail_cmd
raw = (b'From: user136@example.org\r\nTo: user164@example.org\r\nSubject: test\r\nMIME-Version: 1.0\r\nContent-Type: text/plain; charset=unknown-8bit\r\n'
       b'Content-Transfer-Encoding: 8bit\r\n\r\n\xd0\x9f\xd1\x80\xd0\xb8\xd0\xb2\xd0\xb5\xd1\x82 \xff\xfe\r\n')
m = email.message_from_bytes(raw, policy=email.policy.default)
for mod in (itm, mail_cmd):
    t = mod.body_text(m)
    assert 'Привет' in t, (mod.__name__, t)
print('  ✓ itm.body_text и mail_cmd.body_text: unknown-8bit → текст, без исключения\nALL OK')
