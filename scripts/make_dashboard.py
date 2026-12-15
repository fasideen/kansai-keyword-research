#!/usr/bin/env python3
"""Write dashboard/index.html with every run in data/ built in, so it opens by double-click (no server).

Usage: python3 scripts/make_dashboard.py
"""
import csv, json, pathlib, re
runs = []
for d in sorted(p for p in pathlib.Path('data').iterdir() if p.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.name)):
    if not (d / 'keywords.csv').exists():
        continue
    rd = lambda n: list(csv.DictReader(open(d / n, encoding='utf-8')))
    meta = {r['keyword']: r for r in csv.DictReader(open('data/keyword_meta.csv', encoding='utf-8'))}
    kws = rd('keywords.csv')
    for r in kws:  # older runs: fill language/intent from meta
        m = meta.get(r['keyword'], {})
        r.setdefault('change_30d', ''); r['language'] = r.get('language') or m.get('language', ''); r['intent'] = r.get('intent') or m.get('intent', '')
    note = (d / 'NOTE.txt').read_text(encoding='utf-8').strip() if (d / 'NOTE.txt').exists() else ''
    runs.append({'date': d.name, 'keywords': kws, 'states': rd('keyword_states.csv'), 'note': note})
# model demand runs (data/models/YYYY-MM-DD.raw.json from the collector's model pull)
mm = {r['keyword']: r for r in csv.DictReader(open('data/model_meta.csv', encoding='utf-8'))}
models = []
for f in sorted(pathlib.Path('data/models').glob('*.raw.json')):
    rows = json.load(open(f, encoding='utf-8'))
    for r in rows:
        r['s'] = mm.get(r['k'], {}).get('segment', 'Other'); r['n'] = mm.get(r['k'], {}).get('sold_new_locally') == 'yes'
    run = {'date': f.name[:10], 'rows': rows}
    for extra in ('monthly', 'geo', 'social'):  # optional: 5-year monthly series, generations, year ranks, new names; full state map
        x = f.with_name(f.name[:10] + '.' + extra + '.json')
        if x.exists():
            run[extra] = json.load(open(x, encoding='utf-8'))
    models.append(run)
tpl = open('dashboard/template.html', encoding='utf-8').read()
js = json.dumps({'runs': runs, 'models': models}, ensure_ascii=False).replace('</', '<\\/')
html = tpl.replace('/*DATA*/null', js)
for out in ('index.html', 'dashboard/index.html'):  # root index.html = the tool itself (GitHub Pages link)
    open(out, 'w', encoding='utf-8').write(html)
print('index.html + dashboard/index.html <-', ', '.join(r['date'] for r in runs))
