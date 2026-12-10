function tmx_owner_(chat, from) {
  return !!from && !from.is_bot && String(from.id) === String(ITM_TO) &&
    String(chat) === String(ITM_TO) && /^[1-9]\d{0,15}$/.test(String(chat));
}
function tmx_menu_(chat, kb) {
  if (String(chat) === String(ITM_TO)) kb.push([
    { text: 'Статус MAX', callback_data: 'tmx:status' },
    { text: 'Тест мне в MAX', callback_data: 'tmx:test' }
  ]);
}
function tmx_keyReady_() {
  if (typeof g4_kcmdHex_ !== 'function' || typeof g4_sign_ !== 'function' || typeof g4_maxCmd_ !== 'function') return false;
  var k = String(props().getProperty('K_CMD') || '').trim();
  if (/^[0-9a-f]{64}$/i.test(k)) return true;
  return typeof b2CmdKey_ === 'function' && typeof BOT_KEY === 'string' && /^[0-9a-f]{64}$/i.test(BOT_KEY);
}
function tmx_config_() {
  var p = props();
  return typeof g4_on_ === 'function' && g4_on_() && /^https:\/\/script\.google\.com\/macros\/s\/[A-Za-z0-9_-]+\/exec$/.test(String(p.getProperty('MAX_APP_URL') || '').trim()) && tmx_keyReady_();
}
function tmx_reserve_(kind, mid) {
  if (TG_LOCK && !TG_FREE) { TG_LOCK.releaseLock(); TG_FREE = true; }
  var lock = LockService.getScriptLock();
  if (!lock.tryLock(2000)) return 'busy';
  try {
    var p = props(), raw = p.getProperty('tmx_buttons_v1'), s = raw ? JSON.parse(raw) : {};
    if (!s || typeof s !== 'object' || Array.isArray(s) ||
        (s.test_mid !== undefined && (!Number.isSafeInteger(s.test_mid) || s.test_mid <= 0)) ||
        ['test_at', 'status_at'].some(function (k) { return s[k] !== undefined && (!Number.isSafeInteger(s[k]) || s[k] <= 0); })) return 'storage';
    var now = Date.now(), last = Number(s[kind + '_at'] || 0);
    if (kind === 'test' && Number(s.test_mid || 0) >= mid) return 'duplicate';
    if (last && now - last < (kind === 'test' ? 60000 : 5000)) return 'rate';
    s[kind + '_at'] = now;
    if (kind === 'test') s.test_mid = mid;
    p.setProperty('tmx_buttons_v1', JSON.stringify(s));
    return 'ok';
  } catch (e) { return 'storage'; }
  finally { lock.releaseLock(); }
}
function tmx_callback_(chat, from, cb) {
  if (!tmx_owner_(chat, from) || !cb || !cb.message || !cb.message.chat ||
      cb.message.chat.type !== 'private' || String(cb.message.chat.id) !== String(chat)) return;
  var kind = cb.data === 'tmx:status' ? 'status' : cb.data === 'tmx:test' ? 'test' : '';
  var mid = Number(cb.message.message_id);
  if (!kind || !Number.isSafeInteger(mid) || mid <= 0) return;
  tg_('answerCallbackQuery', { callback_query_id: cb.id });
  if (!tmx_config_()) return tgMsg_(chat, 'Прямой мост MAX не готов: проверьте MODE=google, MAX_APP_URL и существующий механизм подписи. Ничего не изменено.');
  var gate = tmx_reserve_(kind, mid);
  if (gate !== 'ok') return tgMsg_(chat, gate === 'duplicate' ?
    'Этот тест уже запрошен. Повторно не отправляю. Проверьте MAX; для нового теста откройте /start.' :
    gate === 'rate' ? 'Подождите: статус можно проверять раз в 5 секунд, тест отправлять раз в минуту.' :
    'Проверка остановлена: не удалось безопасно сохранить отметку. Сообщение в MAX не отправлено.');
  var r = null;
  try { r = g4_maxCmd_({ op: 'ownercheck', action: kind, id: mid }); } catch (e) { }
  if (!r || r.protocol !== 'ownercheck-v1') return tgMsg_(chat, kind === 'test' ?
    'Результат теста не подтверждён. Автоматического повтора не будет. Проверьте личный чат MAX перед новым тестом.' :
    'Статус MAX не подтверждён: нет ответа обработчика ownercheck-v1. Проверьте версию и настройки проекта MAX.');
  if (kind === 'status') return tgMsg_(chat, 'Мост Telegram → проект MAX: отвечает.\nMAX API: ' +
    (r.api_ok === true ? 'отвечает.' : 'не подтверждён.') + '\nВладелец MAX: ' +
    (r.owner_bound === true ? 'привязан.' : 'не привязан.') + '\nПолучение сообщений человеком эта проверка не подтверждает.');
  var texts = {
    accepted: 'MAX API принял тест в личный чат привязанного владельца. Проверьте, появился ли он в MAX.',
    duplicate: 'Этот тест уже запрашивался. Повторно не отправляю; проверьте MAX.',
    rate: 'Тест в MAX уже запрашивался менее минуты назад. Повторно не отправляю.',
    owner_missing: 'Владелец MAX не привязан. Сообщение не отправлено.',
    token_missing: 'В проекте MAX нет токена. Сообщение не отправлено.',
    failed: 'MAX API отклонил тест. Автоматического повтора не будет.',
    busy: 'Проект MAX занят. Сообщение не отправлено.',
    storage: 'Не удалось сохранить защиту от дублей в MAX. Сообщение не отправлено.'
  };
  return tgMsg_(chat, texts[r.state] || 'Результат теста не подтверждён. Автоматического повтора не будет. Проверьте MAX перед новым тестом.');
}
