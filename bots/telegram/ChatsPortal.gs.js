var CH_MSG_MAX = 250;
var CH_GRP_MAX = 30;
var CH_TXT_MAX = 600;
function chatsPortal_(u) {
  var out = { ok: true, v: 1, groups: [], ua: null, ev: null, err: {} };
  var cut = function (s, n) { s = String(s == null ? '' : s); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
  var rows = function (L) {
    return (Array.isArray(L) ? L : []).slice(-CH_MSG_MAX).map(function (m) {
      return { t: String(m.t || ''), n: cut(m.n, 60), b: !!m.b, x: cut(m.x, CH_TXT_MAX), r: cut(m.r, 60), rx: cut(m.rx, 160) };
    });
  };
  try {
    var G = uaBin_('grp.bin');
    if (G && G.msgs) out.groups.push({ id: 'kom', src: 'max', title: String(G.g || 'Коммерческий отдел'), t: String(G.t || ''), days: G.days || [], msgs: rows(G.msgs) });
  } catch (e) { out.err.grp = cut(e && e.message || e, 160); }
  try {
    var P = uaBin_('grpp.bin');
    if (P && P.groups) Object.keys(P.groups).slice(0, CH_GRP_MAX).forEach(function (k, i) {
      out.groups.push({ id: 'prod' + i, src: 'max', title: String(k), t: String(P.t || ''), msgs: rows(P.groups[k]) });
    });
  } catch (e2) { out.err.grpp = cut(e2 && e2.message || e2, 160); }
  try {
    var U = uaLoad_();
    if (U) {
      var X = U.max || {};
      out.ua = { t: String(U.t || ''), days: U.days || [], max: { asked: Number(X.asked) || 0, open: Number(X.open) || 0, err: X.err ? cut(X.err, 160) : '' },
        items: (U.items || []).filter(function (i) { return i && i.src === 'max'; }).slice(-CH_MSG_MAX).map(function (i) {
          return { day: i.day, t: i.t, fio: cut(i.fio, 80), role: cut(i.role, 80), dep: cut(i.dep, 80), 'new': !!i['new'], g: cut(i.g, 80), why: cut(i.why, 40), x: cut(i.x, 400) };
        }) };
    }
  } catch (e3) { out.err.ua = cut(e3 && e3.message || e3, 160); }
  try { out.ev = evPortal_(u).ev; } catch (e4) { out.err.ev = cut(e4 && e4.message || e4, 160); }
  out.t = b2Msk_(Date.now(), 'yyyy-MM-dd') + 'T' + b2Msk_(Date.now(), 'HH:mm');
  return out;
}
