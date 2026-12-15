// Google Trends collector for Malaysia (paste into the built-in browser's REPL
// after opening any https://trends.google.com/trends/explore?geo=MY page as `tab`).
// trends(terms) -> {TIMESERIES:{avg}, GEO_MAP_i:[[state,[v]]], RELATED_QUERIES_i:[top, rising]}
globalThis.trends = async (terms, opts = {}) => tab.page.evaluate(async ({ terms, opts }) => {
  const time = opts.time || 'today 12-m';
  const req = { comparisonItem: terms.map(k => ({ keyword: k, geo: opts.geo || 'MY', time })), category: opts.cat || 0, property: opts.prop || '' };
  const r = await fetch('/trends/api/explore?hl=en-US&tz=-480&req=' + encodeURIComponent(JSON.stringify(req)));
  if (!r.ok) return { err: r.status };
  const ex = JSON.parse((await r.text()).replace(/^\)\]\}'/, ''));
  const out = {};
  for (const w of ex.widgets) {
    const path = w.id.startsWith('GEO_MAP') ? 'comparedgeo' : w.id.startsWith('RELATED_QUERIES') ? 'relatedsearches' : w.id === 'TIMESERIES' ? 'multiline' : null;
    if (!path) continue;
    const rr = await fetch(`/trends/api/widgetdata/${path}?hl=en-US&tz=-480&req=${encodeURIComponent(JSON.stringify(w.request))}&token=${w.token}`);
    if (!rr.ok) { out[w.id] = { err: rr.status }; continue; }
    const d = JSON.parse((await rr.text()).replace(/^\)\]\}',?/, ''));
    if (path === 'comparedgeo') out[w.id] = d.default.geoMapData.filter(g => g.hasData?.some(x => x)).map(g => [g.geoName, g.value]);
    else if (path === 'relatedsearches') out[w.id] = d.default.rankedList.map(l => l.rankedKeyword.slice(0, 15).map(k => [k.query, k.formattedValue]));
    else out[w.id] = { avg: d.default.averages };
  }
  return out;
}, { terms, opts });

// Run batches of 4 keywords + the anchor "used car", so every keyword is indexed to used car = 100.
globalThis.runBatches = async (batches, anchor = 'used car') => {
  globalThis.R = globalThis.R || {};
  const t0 = Date.now();
  for (const b of batches) {
    const key = b.join('|'); if (R[key]) continue;
    if (Date.now() - t0 > 33000) { console.log('time limit, run again'); break; }
    R[key] = await trends([...b, anchor]);
    await tab.page.waitForTimeout(800);
  }
  const S = {};
  for (const [k, v] of Object.entries(R)) {
    if (!v.TIMESERIES) continue;
    const avg = v.TIMESERIES.avg, base = avg[avg.length - 1] || 1;
    k.split('|').forEach((t, i) => {
      const rq = v['RELATED_QUERIES_' + i] || [[], []];
      S[t] = { idx: Math.round(avg[i] / base * 1000) / 10,
        geo: (v['GEO_MAP_' + i] || []).map(g => [g[0].replace('Federal Territory of ', '').replace(' Federal Territory', ''), g[1][0]]),
        top: rq[0].map(x => x[0]), rising: rq[1].map(x => x[0] + ' (' + x[1] + ')') };
    });
  }
  return S;
};

// Seed list used on 13 Dec 2026 (EN, BM, 中文). Add models from current stock.
globalThis.SEEDS = [
  ['recond car', 'kereta recond', 'kereta second hand', 'car auction'],
  ['lelong kereta', 'japan used car', 'kereta murah', 'mudah kereta'],
  ['used car near me', 'kedai kereta', 'car showroom', 'used car dealer'],
  ['recond', 'carlist', 'mudah my', 'kereta import'],
  ['二手车', '日本车', '二手车 马来西亚', '二手车行'],
  ['harga kereta', 'beli kereta', 'jual kereta', 'kereta terpakai'],
  ['alphard', 'vellfire', 'harrier', 'vezel'],
  ['gr yaris', 'civic type r', 'prius', 'nissan serena'],
];
