#!/usr/bin/env python3
"""Join the four readers' ratings with the answer key; print a summary.
usage: fpqc_merge.py KEY.tsv READERS_DIR OUT.tsv"""
import csv, sys, collections
key_p, rd, out_p = sys.argv[1:4]
key = {r['code']: r for r in csv.DictReader(open(key_p), delimiter='\t')}
rows, problems = [], []
for r in range(1, 5):
    p = '%s/R%d_ratings.tsv' % (rd, r)
    got = list(csv.DictReader(open(p), delimiter='\t'))
    codes = [g['code'].strip() for g in got]
    exp = sorted(c for c in key if c.startswith('R%d-' % r))
    if sorted(codes) != exp:
        problems.append('R%d: codes differ (missing %s, extra %s)' % (r, sorted(set(exp) - set(codes)), sorted(set(codes) - set(exp))))
    for g in got:
        k = key.get(g['code'].strip())
        if k is None: continue
        if g['kind'].strip() != k['kind']: problems.append('%s kind %s vs key %s' % (g['code'], g['kind'], k['kind']))
        rows.append({**k, **{c: g.get(c, '').strip() for c in ('rating', 'worst_mismatch_location', 'worst_mismatch_mm', 'expected_area_distortion', 'image_quality', 'comment')}})
cols = ['code', 'reader', 'kind', 'sub', 'ses', 'task', 'in_glm', 'control', 'control_detail', 'rating',
        'worst_mismatch_location', 'worst_mismatch_mm', 'expected_area_distortion', 'image_quality', 'comment']
rows.sort(key=lambda x: (x['control'] != 'none', x['kind'], x['sub'], x['ses'], x['task']))
with open(out_p, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cols, delimiter='\t', extrasaction='ignore'); w.writeheader(); w.writerows(rows)
print('rows', len(rows), '| problems:', problems or 'none')
real = [x for x in rows if x['control'] == 'none']
c = collections.Counter((x['kind'], x['rating']) for x in real)
for kind in ('coreg', 'norm', 'dseg'):
    print(kind, {k: c[(kind, k)] for k in '0123'}, 'n', sum(c[(kind, k)] for k in '0123'))
mod = collections.Counter(x['rating'] for x in real if x['kind'] == 'coreg' and x['in_glm'] == 'yes')
print('coreg, modelled runs only', dict(sorted(mod.items())))
print('\nCONTROLS (reader, type, detail -> rating | location | mm)')
for x in rows:
    if x['control'] != 'none':
        print(' R%s %-6s %-28s -> %s | %s | %s' % (x['reader'], x['control'], x['control_detail'], x['rating'], x['worst_mismatch_location'], x['worst_mismatch_mm']))
print('\nREAL FIGURES RATED >= 2')
for x in real:
    if x['rating'] in ('2', '3'):
        print(' %s R%s %s %s %s %s in_glm=%s -> %s | %s | %s | %s' % (x['code'], x['reader'], x['kind'], x['sub'], x['ses'], x['task'], x['in_glm'], x['rating'], x['worst_mismatch_location'], x['worst_mismatch_mm'], x['comment']))
print('\nimage_quality notes other than ok (real):')
for x in real:
    if x['image_quality'].lower() not in ('ok', ''):
        print(' %s %s %s %s %s: %s' % (x['code'], x['kind'], x['sub'], x['ses'], x['task'], x['image_quality']))
