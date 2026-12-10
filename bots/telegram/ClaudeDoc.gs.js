var CD_DIR_ROOT = 'Фабрика — Claude — для Т. В.', CD_DIR_SUB = ['Фабрика — боты', 'Для Т. В.'];
var CD_MAX = 20 * 1024 * 1024, CD_BATCH_MAX = 40 * 1024 * 1024, CD_FILES = 5, CD_PER_HOUR = 1, CD_CAP = 1000;
var CD_TYPES = {
  pdf: { mime: 'application/pdf', sig: [[0x25, 0x50, 0x44, 0x46]] },
  docx: { mime: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', sig: [[0x50, 0x4B, 0x03, 0x04]] },
  xlsx: { mime: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', sig: [[0x50, 0x4B, 0x03, 0x04]] },
  png: { mime: 'image/png', sig: [[0x89, 0x50, 0x4E, 0x47]] },
  jpg: { mime: 'image/jpeg', sig: [[0xFF, 0xD8, 0xFF]] },
  jpeg: { mime: 'image/jpeg', sig: [[0xFF, 0xD8, 0xFF]] }
};
function cd_ext_(name) { var m = String(name || '').toLowerCase().match(/\.([a-z0-9]{2,5})$/); return m && CD_TYPES[m[1]] ? m[1] : ''; }
function cd_sigOk_(ext, bytes) {
  var T = CD_TYPES[ext]; if (!T || !bytes) return false;
  return T.sig.some(function (s) { if (bytes.length < s.length) return false; for (var i = 0; i < s.length; i++) if ((bytes[i] & 0xFF) !== s[i]) return false; return true; });
}
function cd_name_(name) { return String(name || 'файл').replace(/^\d{8}-\d{4,6}(?:-\d{1,2})?[ _]+/, '') || 'файл'; }
function cd_dirOk_(f, me, rootId) {
  var own = function (x) { try { var o = x.getOwner(); return !!o && String(o.getEmail()).toLowerCase() === me; } catch (e) { return false; } };
  var inRoot = function (x) { var it = x.getParents(); while (it.hasNext()) if (it.next().getId() === rootId) return true; return false; };
  var name = f.getName();
  if (name === CD_DIR_ROOT) return own(f) && inRoot(f);
  if (name !== CD_DIR_SUB[1] || !own(f)) return false;
  var it = f.getParents();
  while (it.hasNext()) { var p = it.next(); if (p.getName() === CD_DIR_SUB[0] && own(p) && inRoot(p)) return true; }
  return false;
}
function cd_take_(id, me, rootId) {
  id = String(id || '');
  if (!/^[A-Za-z0-9_-]{20,100}$/.test(id)) return { ok: false, error: 'неверный id' };
  var f; try { f = DriveApp.getFileById(id); } catch (e) { return { ok: false, error: 'нет файла или нет доступа' }; }
  if (f.isTrashed()) return { ok: false, error: 'файл в корзине' };
  var o = null; try { o = f.getOwner(); } catch (e1) { o = null; }
  if (!o || String(o.getEmail()).toLowerCase() !== me) return { ok: false, error: 'файл не 1c@' };
  var dirOk = false, it = f.getParents();
  while (it.hasNext() && !dirOk) dirOk = cd_dirOk_(it.next(), me, rootId);
  if (!dirOk) return { ok: false, error: 'файл не из папки «' + CD_DIR_ROOT + '» / «' + CD_DIR_SUB.join('/') + '»' };
  var name = f.getName(), ext = cd_ext_(name);
  if (!ext) return { ok: false, error: 'тип файла: только pdf, docx, xlsx, png, jpg' };
  if (/^application\/vnd\.google-apps\./.test(String(f.getMimeType()))) return { ok: false, error: 'Google-документ — нужен файл' };
  var size = Number(f.getSize()) || 0;
  if (size <= 0) return { ok: false, error: 'пустой файл' };
  if (size > CD_MAX) return { ok: false, error: 'больше 20 МБ' };
  var blob = f.getBlob(), bytes = blob.getBytes();
  if (bytes.length > CD_MAX) return { ok: false, error: 'больше 20 МБ' };
  if (!cd_sigOk_(ext, bytes)) return { ok: false, error: 'содержимое не похоже на ' + ext };
  return { ok: true, blob: blob.setName(cd_name_(name)).setContentType(CD_TYPES[ext].mime), name: cd_name_(name), size: bytes.length };
}
function cd_chat_() {
  var U = {}; try { U = tgUsers_() || {}; } catch (e) { U = {}; }
  var c = Number((U[ITM_TO] && U[ITM_TO].chat) || ITM_TO);
  return c > 0 && c < MAX_BASE ? c : 0;
}
function cd_log_() { var a = b2Get_('cd_log', []); return Array.isArray(a) ? a : []; }
function cd_sentHour_(now) { return cd_log_().filter(function (x) { return x && x.ok && now - Number(x.t) < 3600e3; }).length; }
function cd_send_(chat, F, cap, plain) {
  var t = tgToken_(); if (!t) return { ok: false, description: 'нет токена бота' };
  var pay = { chat_id: String(chat) }, method;
  if (F.length === 1) {
    method = 'sendDocument'; pay.document = F[0].blob;
    if (cap) { pay.caption = cap; if (!plain) pay.parse_mode = 'HTML'; }
  } else {
    method = 'sendMediaGroup';
    var media = F.map(function (x, i) { pay['f' + i] = x.blob; return { type: 'document', media: 'attach://f' + i }; });
    if (cap) { media[media.length - 1].caption = cap; if (!plain) media[media.length - 1].parse_mode = 'HTML'; }
    pay.media = JSON.stringify(media);
  }
  var r;
  try { r = fm_fetch_(TG + 'bot' + t + '/' + method, { method: 'post', payload: pay, muteHttpExceptions: true }); }
  catch (e) { return { ok: false, description: maskTok_(e && e.message || e).slice(0, 200) }; }
  var j = null; try { j = JSON.parse(r.getContentText()); } catch (e2) { j = null; }
  return j || { ok: false, description: 'ответ Telegram не JSON (' + r.getResponseCode() + ')' };
}
function cd_post_(x) {
  var ids = Array.isArray(x.ids) ? x.ids.map(String) : [];
  ids = ids.filter(function (v, i) { return ids.indexOf(v) === i; });
  if (!ids.length) return 'doc:нет файлов';
  if (ids.length > CD_FILES) return 'doc:больше ' + CD_FILES + ' файлов';
  var chat = cd_chat_(); if (!chat) return 'doc:нет чата владельца';
  var now = Date.now(), dry = x.dry === true;
  if (!dry && cd_sentHour_(now) >= CD_PER_HOUR) return 'doc:не чаще ' + CD_PER_HOUR + ' пакета в час — соберите файлы в один пакет';
  var me = String(Session.getEffectiveUser().getEmail() || '').toLowerCase(); if (!me) return 'doc:нет аккаунта';
  var rootId = DriveApp.getRootFolder().getId(), F = [], tot = 0;
  for (var i = 0; i < ids.length; i++) {
    var r = cd_take_(ids[i], me, rootId);
    if (!r.ok) return 'doc:' + (i + 1) + ':' + r.error;
    tot += r.size; F.push(r);
  }
  if (tot > CD_BATCH_MAX) return 'doc:пакет больше 40 МБ';
  if (dry) return 'doc:dry:' + F.length + ':' + Math.round(tot / 1024) + 'КБ';
  var log = cd_log_(), rec = { t: now, n: F.length, b: tot, ok: true, w: 1 };
  log.push(rec); b2Set_('cd_log', log.slice(-30));
  var cap = String(x.text || '').slice(0, CD_CAP);
  var j = cd_send_(chat, F, cap);
  if (cap && j && !j.ok && /parse entities|can't parse/i.test(String(j.description || ''))) j = cd_send_(chat, F, cap.replace(/<[^>]*>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'), true);
  log = cd_log_();
  for (var k = log.length - 1; k >= 0; k--) if (log[k] && log[k].t === now && log[k].w) { log[k] = { t: now, n: F.length, b: tot, ok: !!(j && j.ok), e: j && !j.ok ? String(j.description || '').slice(0, 120) : '' }; break; }
  b2Set_('cd_log', log.slice(-30));
  return j && j.ok ? 'doc:' + F.length : 'doc:Telegram: ' + String((j && j.description) || 'нет ответа').slice(0, 160);
}
