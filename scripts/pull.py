#!/usr/bin/env python3
"""Pull fresh Google Trends data for Malaysia and write a new dated run, then rebuild the dashboard.

Runs on GitHub Actions (.github/workflows/refresh.yml) or on any computer with Python 3 (no extra packages).

What it writes (DATE = today in Malaysia):
  data/DATE/raw.tsv + keywords.csv + keyword_states.csv   keyword run (SEEDS), via scripts/build.py
  data/models/DATE.raw.json                                model demand: v, 30-day change, states, years, rising
  data/models/DATE.geo.json                                full state map per model
  data/models/DATE.monthly.json                            5-year monthly series (generations, year ranks and
                                                           new names are carried over from the last run)
  data/models/DATE.social.json                             YouTube and Google Images interest (alphard = 100)

If Google blocks too many requests the script stops without writing anything, so the dashboard keeps the last good data.

Usage: python3 scripts/pull.py [--only keywords|models] [--date YYYY-MM-DD]
"""
import argparse, datetime, http.cookiejar, json, pathlib, random, re, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ANCHOR = 'used car'

SEEDS = [
    ['recond car', 'kereta recond', 'kereta second hand', 'car auction'],
    ['lelong kereta', 'japan used car', 'kereta murah', 'mudah kereta'],
    ['used car near me', 'kedai kereta', 'car showroom', 'used car dealer'],
    ['recond', 'carlist', 'mudah my', 'kereta import'],
    ['二手车', '日本车', '二手车 马来西亚', '二手车行'],
    ['harga kereta', 'beli kereta', 'jual kereta', 'kereta terpakai'],
    ['alphard', 'vellfire', 'harrier', 'vezel'],
    ['gr yaris', 'civic type r', 'prius', 'nissan serena'],
    ['land cruiser', 'lexus rx', 'lexus lm', 'toyota crown'],
    ['supra', 'defender', 'g63', 'porsche 911'],
    ['harga alphard', 'harga vellfire', 'alphard recond', 'vellfire recond'],
    ['land cruiser 250', 'harga land cruiser', 'gr yaris malaysia', 'alphard 40'],
    ['埃尔法', '威尔法', '雷克萨斯', '丰田'],
    ['recond malaysia', 'kereta recond jepun', 'auction sheet', 'land rover defender'],
    ['carsome', 'mytukar', 'carro', 'carlist used car'],
]
MODELS = [
    ['alphard', 'vellfire', 'harrier', 'prius'], ['toyota voxy', 'toyota noah', 'toyota estima', 'toyota sienta'],
    ['toyota c-hr', 'toyota rav4', 'corolla cross', 'toyota camry'], ['land cruiser', 'gr yaris', 'toyota 86', 'toyota crown'],
    ['honda vezel', 'honda odyssey', 'honda stepwgn', 'honda freed'], ['civic type r', 'honda civic', 'nissan serena', 'nissan elgrand'],
    ['nissan x-trail', 'nissan note', 'subaru wrx', 'subaru levorg'], ['subaru forester', 'subaru xv', 'mazda cx-5', 'mazda 3'],
    ['lexus nx', 'lexus rx', 'lexus es', 'lexus ux'], ['mercedes c200', 'mercedes e300', 'mercedes glc', 'mercedes a200'],
    ['bmw x5', 'bmw 330e', 'bmw 530e', 'mini cooper'], ['porsche macan', 'porsche cayenne', 'porsche 911', 'range rover'],
    ['suzuki jimny', 'suzuki swift', 'land rover defender', 'toyota supra'], ['lexus lm', 'mercedes g63', 'audi a4', 'volvo xc60'],
]

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
stats = {'ok': 0, 'fail': 0}


class Blocked(Exception):
    pass


def get(url, tries=6):
    wait = 20
    for i in range(tries):
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'en-US,en;q=0.9'})
        try:
            with opener.open(req, timeout=30) as r:
                body = r.read().decode('utf-8')
            time.sleep(random.uniform(1.5, 3.0))
            return body
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503):
                print(f'  {e.code}, waiting {wait}s', flush=True)
                time.sleep(wait); wait = min(wait * 2, 300)
                if i == 1:
                    warm()
                continue
            raise
        except urllib.error.URLError as e:
            print(f'  network error {e}, waiting {wait}s', flush=True)
            time.sleep(wait); wait = min(wait * 2, 300)
    raise Blocked(url[:80])


def warm():
    try:
        opener.open(urllib.request.Request('https://trends.google.com/trends/explore?geo=MY&hl=en-US', headers={'User-Agent': UA}), timeout=30).read()
    except Exception as e:
        print('  warm-up failed:', e)


def js(text):
    return json.loads(re.sub(r"^\)\]\}',?", '', text))


def trends(terms, time_='today 12-m', prop='', want=('ts', 'geo', 'rq')):
    """One comparison. Returns {'avg': [...], 'tl': [(t, [v...])], 'geo': [{state: v}...], 'top': [[(q, v)]], 'rising': [[(q, txt)]]}."""
    req = {'comparisonItem': [{'keyword': k, 'geo': 'MY', 'time': time_} for k in terms], 'category': 0, 'property': prop}
    ex = js(get('https://trends.google.com/trends/api/explore?hl=en-US&tz=-480&req=' + urllib.parse.quote(json.dumps(req, ensure_ascii=False))))
    out = {'geo': [{} for _ in terms], 'top': [[] for _ in terms], 'rising': [[] for _ in terms]}
    for w in ex['widgets']:
        wid = w['id']
        if wid == 'TIMESERIES' and 'ts' in want:
            path = 'multiline'
        elif re.fullmatch(r'GEO_MAP_\d+', wid) and 'geo' in want:
            path = 'comparedgeo'
        elif re.fullmatch(r'RELATED_QUERIES_\d+', wid) and 'rq' in want:
            path = 'relatedsearches'
        else:
            continue
        url = (f'https://trends.google.com/trends/api/widgetdata/{path}?hl=en-US&tz=-480&req='
               + urllib.parse.quote(json.dumps(w['request'], ensure_ascii=False)) + '&token=' + w['token'])
        try:
            d = js(get(url))['default']
        except Blocked:
            stats['fail'] += 1; continue
        stats['ok'] += 1
        if path == 'multiline':
            out['avg'] = d.get('averages') or []
            out['tl'] = [(int(p['time']), p['value']) for p in d.get('timelineData', [])]
        else:
            i = int(wid.rsplit('_', 1)[1])
            if path == 'comparedgeo':
                out['geo'][i] = {clean(g['geoName']): g['value'][0] for g in d.get('geoMapData', []) if any(g.get('hasData', []))}
            else:
                rl = d.get('rankedList', [[], []])
                out['top'][i] = [(k['query'], k['value']) for k in rl[0].get('rankedKeyword', [])[:25]] if rl else []
                out['rising'][i] = [(k['query'], k['formattedValue']) for k in rl[1].get('rankedKeyword', [])[:25]] if len(rl) > 1 else []
    return out


def clean(s):
    return s.replace('Federal Territory of ', '').replace(' Federal Territory', '')


def change30(tl, i):
    """Last 30 days vs the previous 30, from a daily 3-month series. None when the previous 30 days are too small."""
    vals = [v[i] for _, v in tl]
    if len(vals) < 60:
        return None
    a, b = sum(vals[-30:]), sum(vals[-60:-30])
    return round((a - b) / b * 100) if b >= 15 else None


def years_of(top):
    ys = {}
    for q, v in top:
        for y in re.findall(r'\b(19[89]\d|20[0-3]\d)\b', q):
            ys[y] = max(ys.get(y, 0), v)
    return sorted(ys.items(), key=lambda x: -x[1])[:8]


def batch_avg(terms, time_='today 12-m', prop='', anchor=ANCHOR, full=True):
    """Pull terms + anchor; return per-term data with averages scaled to anchor = 100."""
    r = trends(terms + [anchor], time_, prop, ('ts', 'geo', 'rq') if full else ('ts',))
    avg = r.get('avg') or []
    if len(avg) != len(terms) + 1:
        raise Blocked('no timeseries for ' + ', '.join(terms))
    base = avg[-1] or 1
    return r, [round(a / base * 100, 1) for a in avg[:-1]]


def pull_keywords(date):
    lines = []
    for b in SEEDS:
        print('keywords:', b, flush=True)
        r, idx = batch_avg(b)
        r3 = trends(b + [ANCHOR], 'today 3-m', want=('ts',))
        for i, k in enumerate(b):
            c = change30(r3.get('tl', []), i) if r3.get('tl') else None
            geo = sorted(r['geo'][i].items(), key=lambda x: -x[1])
            lines.append('\t'.join([k, str(idx[i]), 'new' if c is None else str(c),
                                    ','.join(f'{s}:{v}' for s, v in geo if v > 0),
                                    '; '.join(f'{q} ({t})' for q, t in r['rising'][i][:4])]))
    d = ROOT / 'data' / date
    d.mkdir(parents=True, exist_ok=True)
    (d / 'raw.tsv').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    (d / 'NOTE.txt').write_text('Automatic pull on GitHub (one pull, not averaged).\n', encoding='utf-8')
    prev = sorted(p for p in (ROOT / 'data').iterdir() if p.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.name) and p.name < date)
    subprocess.run([sys.executable, 'scripts/build.py', str(d)] + ([str(prev[-1])] if prev else []), cwd=ROOT, check=True)


def monthly(tl, n):
    """Weekly 5-year series -> monthly averages per term, plus the first month."""
    acc = {}
    for t, v in tl:
        m = datetime.datetime.utcfromtimestamp(t).strftime('%Y-%m')
        a = acc.setdefault(m, [[0] * n, 0])
        a[0] = [x + y for x, y in zip(a[0], v[:n])]; a[1] += 1
    ms = sorted(acc)
    return ms[0] if ms else None, {i: [round(acc[m][0][i] / acc[m][1], 1) for m in ms] for i in range(n)}


def pull_models(date):
    mdir = ROOT / 'data' / 'models'
    prev = sorted(mdir.glob('*.raw.json'))
    old = {r['k']: r for r in json.load(open(prev[-1], encoding='utf-8'))} if prev else {}
    prev_mon = sorted(mdir.glob('*.monthly.json'))
    old_mon = json.load(open(prev_mon[-1], encoding='utf-8')) if prev_mon else {}
    prev_soc = sorted(mdir.glob('*.social.json'))
    old_soc = json.load(open(prev_soc[-1], encoding='utf-8')) if prev_soc else {}
    rows, geo, series, start = [], {}, {}, None
    yt, img = {}, {}
    for b in MODELS:
        print('models:', b, flush=True)
        r, idx = batch_avg(b)
        r3 = trends(b + [ANCHOR], 'today 3-m', want=('ts',))
        r5 = trends(b, 'today 5-y', want=('ts',))
        s0, ser = monthly(r5.get('tl', []), len(b))
        start = start or s0
        for i, k in enumerate(b):
            g = sorted(r['geo'][i].items(), key=lambda x: -x[1])
            o = old.get(k, {})
            rows.append({'k': k, 'v': idx[i], 'c': change30(r3.get('tl', []), i) if r3.get('tl') else None,
                         'g': [[s, v] for s, v in g[:5]], 'y': [[y, v] for y, v in years_of(r['top'][i])] or o.get('y', []),
                         'ver': o.get('ver', []),  # versions were picked by hand from related searches: carried over
                         'r': [f'{q} ({t})' for q, t in r['rising'][i][:4]]})
            geo[k] = dict(g)
            if ser.get(i):
                series[k] = ser[i]
        # YouTube and Google Images, alphard = 100, with top YouTube states
        for prop, store in (('youtube', yt), ('images', img)):
            terms = [k for k in b if k != 'alphard']
            ry, sc = batch_avg(terms, prop=prop, anchor='alphard', full=(prop == 'youtube'))
            for i, k in enumerate(terms):
                store[k] = {'v': sc[i], 'g': [s for s, v in sorted(ry['geo'][i].items(), key=lambda x: -x[1])[:3] if v > 0] if prop == 'youtube' else []}
    if len(rows) < sum(len(b) for b in MODELS) * 0.9:
        raise Blocked('too few models pulled')
    json.dump(rows, open(mdir / f'{date}.raw.json', 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(geo, open(mdir / f'{date}.geo.json', 'w', encoding='utf-8'), ensure_ascii=False)
    mon = {'start': start, 'series': series}
    for k in ('gens', 'years', 'newnames'):  # direct comparisons done by hand: carried over from the last run
        if k in old_mon:
            mon[k] = old_mon[k]
    json.dump(mon, open(mdir / f'{date}.monthly.json', 'w', encoding='utf-8'), ensure_ascii=False)
    soc = {'source': f'Google Trends, Malaysia, YouTube search and Google Images, past 12 months, pulled {date}. alphard = 100.',
           'models': {}, 'platforms': old_soc.get('platforms')}
    for b in MODELS:
        for k in b:
            if k == 'alphard':
                soc['models'][k] = {'yt': 100, 'ytg': old_soc.get('models', {}).get('alphard', {}).get('ytg', []), 'img': 100}
            elif k in yt:
                soc['models'][k] = {'yt': yt[k]['v'], 'ytg': yt[k]['g'], 'img': img.get(k, {}).get('v')}
    json.dump(soc, open(mdir / f'{date}.social.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'{len(rows)} models -> data/models/{date}.*.json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=['keywords', 'models'])
    ap.add_argument('--date', default=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d'))
    a = ap.parse_args()
    warm()
    try:
        if a.only != 'models':
            pull_keywords(a.date)
        if a.only != 'keywords':
            pull_models(a.date)
    except Blocked as e:
        print(f'\nGoogle blocked this run ({e}). Nothing new was saved; the dashboard keeps the last data.', file=sys.stderr)
        sys.exit(2)
    print(f'requests ok {stats["ok"]}, failed {stats["fail"]}')
    subprocess.run([sys.executable, 'scripts/make_dashboard.py'], cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
