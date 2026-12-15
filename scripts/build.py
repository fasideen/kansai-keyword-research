#!/usr/bin/env python3
"""Turn a Trends pull (raw.tsv) into keywords.csv + keyword_states.csv and compare with the previous run.

raw.tsv columns (tab separated, no header):
  keyword, interest vs "used car" (12 months), 30-day change % (or "new"), "State:value,..." , rising searches
Language and intent come from data/keyword_meta.csv.

Usage: python3 scripts/build.py data/2026-12-15 [data/2026-12-13]
"""
import csv, sys, pathlib

def load(p):
    p = pathlib.Path(p) / 'keywords.csv'
    return {r['keyword']: r for r in csv.DictReader(open(p, encoding='utf-8'))} if p.exists() else {}

def main(run, prev=None):
    run = pathlib.Path(run)
    meta = {r['keyword']: r for r in csv.DictReader(open('data/keyword_meta.csv', encoding='utf-8'))}
    old = load(prev) if prev else {}
    rows, states = [], []
    for line in open(run / 'raw.tsv', encoding='utf-8'):
        if not line.strip():
            continue
        k, idx, mom, geo, rising = (line.rstrip('\n').split('\t') + [''] * 5)[:5]
        idx = float(idx)
        if idx < 10 or not mom.lstrip('-').isdigit():
            mom_s = 'too few searches'
        else:
            mom_s = (('+' if int(mom) >= 0 else '') + mom + '%')
        top = geo.split(',')[0].split(':')[0] if geo else ''
        m, o = meta.get(k, {}), old.get(k, {})
        rows.append({'keyword': k, 'language': m.get('language', ''), 'intent': m.get('intent', ''),
                     'interest_vs_used_car': idx, 'change_30d': mom_s, 'top_state': top,
                     'top_state_prev': o.get('top_state', ''), 'interest_prev': o.get('interest_vs_used_car', ''),
                     'related_searches': rising or o.get('related_searches', '')})
        for p in filter(None, geo.split(',')):
            s, v = p.rsplit(':', 1)
            states.append([k, s, int(v)])
    f = list(rows[0].keys())
    with open(run / 'keywords.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=f); w.writeheader(); w.writerows(rows)
    with open(run / 'keyword_states.csv', 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh); w.writerow(['keyword', 'state', 'interest']); w.writerows(states)
    print(f'{len(rows)} keywords, {len(states)} state rows -> {run}')
    for r in sorted(rows, key=lambda r: -r['interest_vs_used_car']):
        moved = r['top_state_prev'] and r['top_state_prev'] != r['top_state']
        print(f"{r['keyword']:<22} {r['interest_prev'] or '-':>6} -> {r['interest_vs_used_car']:>6}  30d {r['change_30d']:<17}"
              + (f"  top state {r['top_state_prev']} -> {r['top_state']}" if moved else ''))

if __name__ == '__main__':
    main(*sys.argv[1:])
