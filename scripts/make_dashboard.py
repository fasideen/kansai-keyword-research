#!/usr/bin/env python3
"""Write dashboard/index.html with a run's data built in, so it opens by double-click (no server).

Usage: python3 scripts/make_dashboard.py data/2026-12-15
"""
import csv, json, pathlib, sys
run = pathlib.Path(sys.argv[1])
rd = lambda n: list(csv.DictReader(open(run / n, encoding='utf-8')))
data = {'date': run.name, 'keywords': rd('keywords.csv'), 'states': rd('keyword_states.csv')}
tpl = open('dashboard/template.html', encoding='utf-8').read()
js = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
open('dashboard/index.html', 'w', encoding='utf-8').write(tpl.replace('/*DATA*/null', js))
print('dashboard/index.html ←', run)
