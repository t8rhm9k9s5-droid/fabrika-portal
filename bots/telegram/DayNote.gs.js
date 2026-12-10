var DN_FROM = '19:15', DN_TO = '19:55';
var DN_WD = ['пн', 'вт', 'ср', 'чт', 'пт', 'сб', 'вс'];
var DN_LANES = { portal: 'обновления', reports: 'отчёты', bots: 'боты', history: 'история', ozon: 'Ozon', ozon_hist: 'Ozon-история', docs: 'документы',
                 mail: 'почта', glonass: 'транспорт', glm: 'ГЛОНАСС' };
function dn_e_(s) { return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
function dn_cut_(s, n) {
  s = String(s || '').replace(/\s+/g, ' ').trim(); n = n || 90;
  if (typeof g4_maskLog_ === 'function') s = g4_maskLog_(s);
  return s.length <= n ? s : s.slice(0, n - 1).replace(/\s+$/, '') + '…';
}
var DN_STAT = null;
function dn_wd_(d) { return DN_WD[(Number(b2Msk_(Date.parse(d + 'T12:00:00+03:00'), 'u')) + 6) % 7] + ' ' + b2Dmy_(d); }
function dn_mln_(s) { s = Number(s || 0); return s >= 1e6 ? b2Num_(s / 1e6, 2) + ' млн ₽' : b2Num_(s / 1e3) + ' тыс. ₽'; }
function dn_cam_() {
  var c = g4_bin_('cam.bin', 300); if (c) return c;
  try {
    var r = fm_fetch_(SITE + 'st/cam.bin?nc=' + Date.now(), { muteHttpExceptions: true, followRedirects: true });
    if (r.getResponseCode() === 200) { var o = JSON.parse(b2OpenLive_(r.getContentText())); if (o && typeof o === 'object') return o; }
  } catch (e) { fail_('g4:dn:cam', e); }
  return null;
}
function dn_build(now, camFrom) { gsrOnly_(); /* 10.12.2026 ревью TG-4: не со страницы (google.script.run) */
  now = now || Date.now();
  var day = b2Msk_(now, 'yyyy-MM-dd'), top = [], det = [], p = props();
  camFrom = Number(camFrom || p.getProperty('dn_cam_t')) || (now - 864e5);
  camFrom = Math.max(camFrom, now - 3 * 864e5);
  var cf = b2Msk_(camFrom, "yyyy-MM-dd'T'HH:mm:ss"), ct = b2Msk_(now, "yyyy-MM-dd'T'HH:mm:ss"), C = dn_cam_(), st = { ok: 0, off: 0, sys: 0, nvr: 0 };
  if (!C) top.push('📹 Камеры: ⚠️ нет данных от робота');
  else {
    var W = (C.items || []).filter(function (x) { var t = String((x && x.t) || ''); return t && t >= cf && t <= ct; }).sort(function (a, b) { return a.t < b.t ? -1 : a.t > b.t ? 1 : 0; }), off = {}, offN = 0, sys = [];
    W.forEach(function (x) {
      if (x.k === 'sys') { sys.push(x); return; }
      if (x.key) { (off[x.name] = off[x.name] || []).push(x); offN++; } else st.ok++;
    });
    var nv = (C.nvr || []).filter(function (n) { return n && n.ok === false; });
    var cAge = C.t ? Math.round((now - Date.parse((String(C.t) + ':00').slice(0, 19) + '+03:00')) / 6e4) : null;
    st.off = offN; st.sys = sys.length; st.nvr = nv.length;
    var tm = function (t) { return String(t).slice(0, 10) === day ? String(t).slice(11, 16) : b2Dmy_(String(t).slice(0, 10)) + ' ' + String(t).slice(11, 16); };
    var bad = [];
    if (offN) {
      var nm = Object.keys(off).sort(function (a, b) { return off[b].length - off[a].length; });
      bad.push('вне графика ' + offN + ': ' + nm.slice(0, 3).map(function (n) { return dn_e_(dn_cut_(n, 22)) + (off[n].length > 1 ? ' ×' + off[n].length : ''); }).join(', ') + (nm.length > 3 ? ' и ещё ' + (nm.length - 3) : ''));
      det.push('<b>📹 Вне рабочего графика</b>\n' + nm.map(function (n) { return '• ' + dn_e_(n) + ' (' + (off[n][0].perim ? 'периметр' : 'помещение') + '): ' + off[n].slice(-8).map(function (x) { return tm(x.t); }).join(', '); }).join('\n'));
    }
    if (sys.length) {
      bad.push('системных ' + sys.length);
      det.push('<b>📹 Системные события</b>\n' + sys.slice(-6).map(function (x) { return '• ' + dn_e_(dn_cut_(x.name || x.nvr, 24)) + ': ' + dn_e_(dn_cut_(x.ev, 40)) + ', ' + tm(x.t); }).join('\n'));
    }
    nv.forEach(function (n) { bad.push(dn_e_(n.name) + ' молчит с ' + tm(n.last || '')); });
    if (cAge !== null && cAge > 180) bad.push('данные не обновлялись ' + Math.round(cAge / 60) + ' ч');
    top.push(bad.length ? '⚠️ <b>Камеры</b>: ' + bad.join('; ') : '✅ Камеры: нештатного нет');
  }
  DN_STAT = st;
  var D = {}; try { D = b2Live_() || {}; } catch (e1) { D = {}; }
  var S = (D.ship && D.ship.days) || [], nx = S.filter(function (x) { return x.d > day && x.q > 0; })[0];
  if (nx) {
    top.push('🚚 <b>Отгрузка ' + dn_wd_(nx.d) + '</b>: ' + b2Num_(nx.q) + ' шт · ' + dn_mln_(nx.s) + ' · клиентов ' + nx.n);
    if ((nx.top || []).length) det.push('<b>🚚 Крупные отгрузки ' + b2Dmy_(nx.d) + '</b>\n' + nx.top.map(function (c) { return '• ' + dn_e_(dn_cut_(c[0], 34)) + ' — ' + b2Num_(c[1]) + ' шт, ' + dn_mln_(c[2]); }).join('\n'));
  } else {
    var nw = now + 864e5; for (var i = 0; i < 31 && !evWorkDay_(nw); i++) nw += 864e5;
    top.push('🚚 Отгрузка ' + dn_wd_(b2Msk_(nw, 'yyyy-MM-dd')) + ': ⚠️ плана отгрузки нет');
  }
  var pv = b2PrevWork_(now), V = D.vyp, O = D.output;
  if (V && V.date === pv && (V.rows || []).length) {
    var tp = 0, tf = 0, low = [];
    V.rows.forEach(function (r) { if (r.skip) return; var rp = Number(r.p) || 0, rf = Number(r.tn) || 0; if (rp) { tp += rp; tf += rf; if (rf / rp < 0.8) low.push([r.n, rf / rp * 100]); } });
    low.sort(function (a, b) { return a[1] - b[1]; });
    top.push('🏭 <b>Выпуск ' + dn_wd_(pv) + '</b>: ' + (tp ? 'план ' + b2Num_(tp) + ', факт ' + b2Num_(tf) + ' шт (' + b2Num_(tf / tp * 100) + ' %)' : 'плана в отчёте нет') +
             (low.length ? '\n   🔻 ' + low.slice(0, 3).map(function (x) { return dn_e_(dn_cut_(x[0], 22)) + ' ' + b2Num_(x[1]) + ' %'; }).join(', ') + (low.length > 3 ? ' и ещё ' + (low.length - 3) : '') : ''));
  } else if (O && O.date === pv && O.areas) {
    top.push(b2OutAgg_(O).replace(/^🏭 Выпуск за [^:]+:/, '🏭 <b>Выпуск ' + dn_wd_(pv) + '</b>:'));
  } else {
    var last = (V && V.date) || (O && O.date) || '';
    top.push('🏭 Выпуск ' + dn_wd_(pv) + ': ⚠️ отчёта нет' + (last ? ' (последний за ' + b2Dmy_(last) + ')' : ''));
  }
  var ev = null; try { ev = typeof g4_evObj_ === 'function' ? g4_evObj_() : null; } catch (e0) { ev = null; }
  var evOpen = ((ev && ev.open) || []).filter(function (a) { var t = String(a.text || '').trim(); return t && !/^\//.test(t) && !/^(test|тест)\b/i.test(t); });
  var ua = g4_bin_('ua.bin', 600) || {}, uaT = (ua.items || []).filter(function (x) { return x && x.day === day; });
  var wait = evOpen.length + uaT.length;
  if (wait) {
    top.push('⏳ <b>Ждут вашего решения: ' + wait + '</b>');
    var L = evOpen.slice(0, 4).map(function (a) { return '• ' + (a.late ? '⏰ ' : '') + dn_e_(dn_cut_(a.name, 30)) + ': ' + dn_e_(dn_cut_(a.text, 60)); });
    uaT.slice(-5).forEach(function (q) { L.push('• ' + (q.src === 'mail' ? '✉️ ' : '💬 ') + dn_e_(dn_cut_(q.fio || q.n, 30)) + (q.g ? ' (' + dn_e_(q.g) + ')' : '') + ': ' + dn_e_(dn_cut_(q.s || q.x, 55))); });
    det.push('<b>⏳ Ждут вас</b>\n' + L.join('\n'));
  }
  var hs = g4_bin_('hs.bin', 300) || {}, hb = [];
  Object.keys(hs.lanes || {}).forEach(function (k) { var v = hs.lanes[k] || {}; if (v.state && v.state !== 'ok') hb.push(DN_LANES[k] || k); });
  var age = hs.t ? Math.round((now - Date.parse(String(hs.t).slice(0, 16) + ':00+03:00')) / 60000) : null;
  if (hb.length || (age !== null && age > 90)) top.push('⚠️ Портал и робот: ' + [hb.length ? 'сбой: ' + dn_e_(hb.join(', ')) : '', age !== null && age > 90 ? 'робот молчит ' + Math.round(age / 60) + ' ч' : ''].filter(String).join(' · '));
  var head = '<b>Итоги дня · ' + DN_WD[(Number(b2Msk_(now, 'u')) + 6) % 7] + ' ' + b2Msk_(now, 'dd.MM') + '</b>';
  var txt = head + '\n' + top.join('\n') + (det.length ? '\n<blockquote expandable>' + det.join('\n\n') + '</blockquote>' : '');
  if (txt.length > 4000) {
    var cut = txt.slice(0, 3900), j = cut.lastIndexOf('\n');
    var base = j > 0 ? cut.slice(0, j) : cut;
    txt = base + (base.indexOf('<blockquote') >= 0 && base.indexOf('</blockquote>') < 0 ? '\n…</blockquote>' : '\n…');
  }
  return txt;
}
function dn_send_(html) {
  var U = pj_(props().getProperty('tg_users'), {}) || {}, o = U[ITM_TO]; if (!o || !o.chat) return false;
  var r = tgRaw_('sendMessage', { chat_id: o.chat, text: html, parse_mode: 'HTML', disable_web_page_preview: true });
  if (r && r.ok) return true;
  var plain = String(html).replace(/<[^>]+>/g, '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
  r = tgRaw_('sendMessage', { chat_id: o.chat, text: plain.slice(0, 4000), disable_web_page_preview: true });
  return !!(r && r.ok);
}
function dn_tick() { gsrOnly_(); /* 10.12.2026 ревью TG-4: не со страницы (google.script.run) */
  var now = Date.now(), hm = b2Msk_(now, 'HH:mm'), day = b2Msk_(now, 'yyyy-MM-dd'), p = props();
  if (!evWorkDay_(now) || hm < DN_FROM) return null;
  try { dn_mig_(); } catch (em) { fail_('g4:dn:mig', em); }
  if (p.getProperty('dn_day') === day) {
    try { dn_also_(now, day); } catch (ea) { fail_('g4:dn:max', ea); }
    return null;
  }
  if (hm >= DN_TO) return null;
  p.setProperty('dn_day', day);
  var html = dn_build(now), ok = false;
  try { ok = dn_send_(html); } catch (e) { fail_('g4:dn', e); }
  if (!ok) p.deleteProperty('dn_day');
  try { g4_put_('dn_last.json', JSON.stringify({ day: day, t: b2Msk_(Date.now(), 'HH:mm'), ok: ok, len: html.length })); } catch (e3) { }
  if (ok) p.setProperty('dn_cam_t', String(now));
  var cs = DN_STAT ? '; камеры: штатных ' + DN_STAT.ok + ', вне графика ' + DN_STAT.off + ', системных ' + DN_STAT.sys + ', молчат регистраторов ' + DN_STAT.nvr : '';
  try { g4_log_('dn', day + ': ' + (ok ? 'отправлено' : 'НЕ ушло') + ' (' + html.length + ' зн.)' + cs); } catch (e4) { }
  if (ok) { try { dn_also_(now, day, html); } catch (e5) { fail_('g4:dn:max', e5); } }
  return ok;
}
var DN_ALSO = {};
var DN_HELLO = 'REDACTED_HEX_10';
function dn_maxText_(html) {
  return String(html).replace(/Ждут вашего решения/g, 'Ждут решения Т. В.').replace(/<b>Ждут вас<\/b>/g, '<b>Ждут решения Т. В.</b>')
    .replace(/лично вам с вопросом/g, 'лично Т. В. с вопросом').replace(/<blockquote[^>]*>/g, '\n').replace(/<\/blockquote>/g, '');
}
function dn_also_(now, day, html) {
  var p = props(), ks = Object.keys(DN_ALSO); if (!ks.length || p.getProperty('dn_also_day') === day) return null;
  p.setProperty('dn_also_day', day);
  var txt = null, sent = [], bad = [];
  ks.forEach(function (k) {
    var uid = Number(k) - MAX_BASE; if (!(uid > 0)) return;
    if (txt === null) txt = dn_maxText_(html || dn_build(now));
    var r = null; try { r = g4_maxCmd_({ op: 'dm', id: 'dn-' + day + '-' + uid, uid: uid, text: txt }); } catch (e) { r = null; }
    if (r && (r.ok || /уже отправлено/.test(String(r.error || '')))) sent.push(DN_ALSO[k]); else bad.push(DN_ALSO[k] + ': ' + String(r && (r.error || r.description) || 'нет ответа').slice(0, 80));
  });
  if (bad.length) p.deleteProperty('dn_also_day');
  try { g4_log_('dn', day + ': копия в MAX — ' + (sent.join(', ') || '—') + (bad.length ? '; НЕ ушло: ' + bad.join('; ') : '')); } catch (e2) { }
  return !bad.length;
}
function dn_mig_() {
  var p = props(), k = DN_HELLO; if (!k || p.getProperty('dn_hello') === k || !DN_ALSO[k]) return;
  var uid = Number(k) - MAX_BASE, msg = 'Сотрудник89, добрый вечер!\n\nПо просьбе Сотрудник33 Отчество2 сюда каждый рабочий вечер (около 19:15–19:55) будут приходить «Итоги дня» — такие же, как получает он. Сегодняшние — следующим сообщением.';
  var r = null; try { r = g4_maxCmd_({ op: 'dm', id: 'dnhello-1211-' + uid, uid: uid, text: msg }); } catch (e) { r = null; }
  var ok = !!(r && (r.ok || /уже отправлено/.test(String(r.error || ''))));
  if (ok) p.setProperty('dn_hello', k);
  try { g4_log_('dn', DN_ALSO[k] + ': пояснение к итогам дня ' + (ok ? 'отправлено' : 'НЕ ушло: ' + String(r && r.error || 'нет ответа').slice(0, 80))); } catch (e2) { }
}
