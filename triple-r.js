/* Triple R Index + Growth Index: data, changes and the two index cards.
   Used by triple-r.html, the home page and khardungla.html. Data: khardungla-index.json (scripts/index_update.py). */
var RR = (function () {
  var MON = ['जन', 'फ़र', 'मार्च', 'अप्रै', 'मई', 'जून', 'जुला', 'अग', 'सितं', 'अक्टू', 'नवं', 'दिसं'];
  var DAY = 864e5;
  var KEYS = {
    rrr: { name: 'Triple R Index', color: '#ea580c', col: 1, about: 'सदस्य पहले के मुकाबले कितना दौड़ रहे हैं। नए रनर के जुड़ने से नहीं बढ़ता।' },
    growth: { name: 'Growth Index', color: '#2563eb', col: 2, about: 'पूरे क्लब के कुल km, नए रनर समेत।' }
  };
  var css = '.rr-m{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:0 0 14px}' +
    '.rr-c{display:block;width:100%;min-width:0;background:#fff;border:1px solid #e6e2dc;border-radius:16px;padding:12px 10px 8px;margin:0;font:inherit;font-family:Poppins,Hind,Nunito,system-ui,sans-serif;color:#1a1a1a;text-align:center;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.05)}' +
    '.rr-c.on{border-color:var(--c);box-shadow:0 0 0 2px var(--c)}.rr-c:focus-visible{outline:3px solid #1a1a1a;outline-offset:2px}' +
    '.rr-n{font-size:13.5px;font-weight:500;color:#4a4a4a}.rr-v{font-size:25px;font-weight:700;line-height:1.3;white-space:nowrap}.rr-v i{font-style:normal;font-size:20px}' +
    '.rr-d{font-size:13.5px;font-weight:600;white-space:nowrap}.rr-s{display:block;width:100%;height:40px;margin-top:7px}.rr-x{display:flex;justify-content:space-between;font-size:10.5px;color:#665f57;margin-top:2px}' +
    '.rr-g{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}.rr-g div{background:#faf6f0;border-radius:10px;padding:7px 8px;font-size:12px;color:#665f57;line-height:1.4}.rr-g b{display:block;font-size:14px;white-space:nowrap}' +
    '.rr-up{color:#15803d}.rr-dn{color:#c81e1e}.rr-eq{color:#665f57}.rr-err{display:block;padding:12px;background:#fff;border-radius:12px;margin-bottom:12px;color:#1a1a1a}';
  var st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);

  function t(s) { return Date.parse(s + 'T00:00:00Z'); }
  function iso(ms) { return new Date(ms).toISOString().slice(0, 10); }
  function n0(x) { return Math.round(x).toLocaleString('en-IN'); }
  function n1(x) { return x.toLocaleString('en-IN', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
  function dm(s) { return +s.slice(8) + ' ' + MON[+s.slice(5, 7) - 1]; }
  function my(s) { return MON[+s.slice(5, 7) - 1] + ' ' + s.slice(0, 4); }
  function cls(c) { return c > 0 ? 'rr-up' : c < 0 ? 'rr-dn' : 'rr-eq'; }
  function sign(c) { return c > 0 ? '▲ +' : c < 0 ? '▼ −' : ''; }
  function back(s, months) { // same date some months earlier, or that month's last day
    var y = +s.slice(0, 4), m = +s.slice(5, 7) - 1 - months, d = +s.slice(8);
    var last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return iso(Date.UTC(y, m, Math.min(d, last)));
  }
  function load() {
    return fetch('/khardungla-index.json?ts=' + Date.now()).then(function (r) { if (!r.ok) throw r.status; return r.json(); }).then(function (d) {
      var firstDay = d.daily[0][0], months = d.monthly.filter(function (m) { return m[0] < firstDay.slice(0, 7); });
      d.pts = months.map(function (m) { return { t: t(m[0] + '-15'), d: m[0] + '-15', month: true, rrr: m[1], growth: m[2], km: m[3] }; })
        .concat(d.daily.map(function (r) { return { t: t(r[0]), d: r[0], month: false, rrr: r[1], growth: r[2], km: r[3] }; }));
      d.last = d.pts[d.pts.length - 1];
      return d;
    });
  }
  function at(d, day) { // the day's value, or the month's value before daily data starts
    for (var i = d.pts.length - 1; i >= 0; i--) {
      var p = d.pts[i];
      if (p.month ? p.d.slice(0, 7) <= day.slice(0, 7) : p.d <= day) return p;
    }
    return d.pts[0];
  }
  function from(d, id) {
    var e = d.last.d;
    return { '1d': function () { return iso(t(e) - DAY); }, '1w': function () { return iso(t(e) - 7 * DAY); }, '1m': function () { return back(e, 1); }, '3m': function () { return back(e, 3); }, '6m': function () { return back(e, 6); },
      '1y': function () { return back(e, 12); }, '2y': function () { return back(e, 24); }, '5y': function () { return back(e, 60); }, all: function () { return '2019-01-15'; } }[id]();
  }
  function change(d, key, id) {
    var p = at(d, from(d, id)), was = id === 'all' ? 1000 : p[key], c = d.last[key] - was;
    return { from: p, pts: c, pct: c / was * 100 };
  }
  var CH = [['1d', '1 दिन'], ['1w', '1 हफ़्ता'], ['1m', '1 महीना'], ['1y', '1 साल'], ['5y', '5 साल'], ['all', 'जन 2019 से']];
  function spark(d, k) { // all daily points of the last 30 days
    var P = d.pts.filter(function (p) { return !p.month && p.t > d.last.t - 30 * DAY; }), v = P.map(function (p) { return p[k]; });
    var lo = Math.min.apply(null, v), hi = Math.max.apply(null, v), a = P[0].t, w = d.last.t - a || 1;
    var pts = P.map(function (p) { return (2 + 116 * (p.t - a) / w).toFixed(1) + ',' + (34 - 30 * (p[k] - lo) / (hi - lo || 1)).toFixed(1); });
    return '<svg class="rr-s" viewBox="0 0 120 38" preserveAspectRatio="none" aria-hidden="true"><polygon points="2,38 ' + pts.join(' ') + ' 118,38" fill="' + KEYS[k].color + '" opacity=".1"/><polyline points="' + pts.join(' ') + '" fill="none" stroke="' + KEYS[k].color + '" stroke-width="2" vector-effect="non-scaling-stroke" stroke-linejoin="round" stroke-linecap="round"/></svg>' +
      '<div class="rr-x"><span>' + dm(P[0].d) + '</span><span>' + dm(d.last.d) + '</span></div>';
  }
  function cards(box, d, onPick, sel) { // name, value with arrow, 1-day change in points and %, small graph
    box.className = 'rr-m'; box.innerHTML = '';
    Object.keys(KEYS).forEach(function (k) {
      var x = change(d, k, '1d'), up = x.pts >= 0, sg = up ? '+' : '−', b = document.createElement('button');
      b.type = 'button'; b.className = 'rr-c' + (sel === k ? ' on' : ''); b.style.setProperty('--c', KEYS[k].color);
      if (sel) b.setAttribute('aria-pressed', sel === k);
      b.innerHTML = '<div class="rr-n">' + KEYS[k].name + '</div><div class="rr-v">' + n1(d.last[k]) + ' <i class="' + cls(x.pts) + '">' + (up ? '↑' : '↓') + '</i></div>' +
        '<div class="rr-d ' + cls(x.pts) + '">' + sg + n1(Math.abs(x.pts)) + ' (' + sg + Math.abs(x.pct).toFixed(2) + '%)</div>' + spark(d, k);
      b.onclick = function () { onPick(k); };
      box.appendChild(b);
    });
  }
  function periods(d, k) { // change over every period, for the index page
    return CH.map(function (c) { var x = change(d, k, c[0]); return '<div>' + c[1] + '<b class="' + cls(x.pts) + '">' + sign(x.pts) + n1(Math.abs(x.pct)) + '%</b>' + (x.pts < 0 ? '−' : '+') + n1(Math.abs(x.pts)) + ' अंक</div>'; }).join('');
  }
  return { periods: periods, KEYS: KEYS, MON: MON, load: load, cards: cards, change: change, from: from, at: at, t: t, iso: iso, n0: n0, n1: n1, dm: dm, my: my, cls: cls, sign: sign, DAY: DAY };
})();
