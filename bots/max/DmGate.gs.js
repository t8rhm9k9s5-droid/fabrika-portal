function mx_dmGate_(uid, who) {
  uid = String(Number(uid) || 0); if (uid === '0') return 'нет получателя';
  var own = mx_ownerUid(); if (own && uid === String(own)) return null;
  var allow = mx_set('dm_allow'); if (Array.isArray(allow) && allow.map(String).indexOf(uid) >= 0) return null;
  var S = mx_staff(false), inG = !!(S && S[uid]);
  if (!inG && S && !MX_MEM.staffFresh) { S = mx_staff(true); inG = !!(S && S[uid]); }
  if (S === null) return 'MAX не отдал список участников групп — личное не отправляю, повторите позже';
  var appr = mx_set('dm_appr'), ok2 = Array.isArray(appr) && appr.map(String).indexOf(uid) >= 0;
  if (inG && ok2) return null;
  var why = !inG ? 'не состоит ни в одной рабочей группе бота' : 'не утверждён в боте (допуск даёт Т. В. или А. В.)';
  var ca = CacheService.getScriptCache(), k = 'dmg_' + uid;
  if (!ca.get(k)) {
    ca.put(k, '1', 21600);
    try { mx_tgOwner('⛔️ <b>Бот не написал лично</b>: ' + h_(who || ('MAX id ' + uid)) + ' — ' + why + '.\nМожно ли писать этому человеку лично? Ответьте Claude: «можно» или «нельзя».', null, { id: 'dmgate-' + uid + '-' + Utilities.formatDate(new Date(), 'Europe/Moscow', 'yyyyMMddHH') }); } catch (e) { mx_log('err', 'dmgate: ' + mx_errText(e)); }
  }
  mx_log('dm', 'личное не отправлено: ' + (who || uid) + ' — ' + why);
  return why;
}
// 10.12.2026 ревью (правила Т. В.): одна проверка личного сообщения от бота для всех путей отправки —
//   тихие часы 19:00–07:00 (кроме ответа человеку, который сам написал, и поручения Т. В. tv:1), запрет по списку
//   (правило 04.11 и список «не писать»: бухгалтерия и др.), руководству — без напоминаний (opt.remind). Владельцу — всегда.
function mx_staffName_(uid) { try { var S = mx_staff(false), v = S && S[String(Number(uid) || 0)]; return typeof v === 'string' ? v : ''; } catch (x) { return ''; } }
function mx_dmBanned_(uid, name) {
  var nm = String(name || mx_staffName_(uid) || ''); if (!nm) return false;
  if (mx_isBanned(nm)) return true;
  if (typeof tm_banned_ === 'function') { try { return !!tm_banned_((typeof tm_pollCfg_ === 'function' ? tm_pollCfg_() : null) || {}, mx_dayKey(), null, nm); } catch (x) { mx_log('err', 'запрет по списку: ' + mx_errText(x)); } }
  return false;
}
function mx_dmRules_(uid, name, opt) {
  opt = opt || {}; var u = Number(uid) || 0; if (!u) return 'нет получателя';
  var own = mx_ownerUid(); if ((own && u === own) || u === MX_TV_UID) return null;
  if (!opt.reply && mx_dmQuietBlock_(u, opt)) return 'тихие часы 19:00–07:00';
  var nm = String(name || mx_staffName_(u) || '');
  if (mx_dmBanned_(u, nm)) return 'этому человеку лично бот не пишет (запрет по списку)';
  if (opt.remind && (typeof tm_isLeader_ === 'function' ? !!tm_isLeader_(nm, String(u), null) : mx_isLeader(nm, u))) return 'руководство — напоминаний нет (вопросы через Т. В.)';
  return null;
}
