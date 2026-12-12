"""Place corrections from the park pack (places.json) reach the built app: official spellings replace
OSM typos, and park-listed places OSM has not mapped yet are in PACK.approx and labelled approximate.
Run from the repo root after ./build.sh: python3 tests/places.py"""
import json, os, re, sys
ROOT = os.path.join(os.path.dirname(__file__), '..')
PL = json.load(open(os.path.join(ROOT, 'parks', 'epic-universe', 'places.json'), encoding='utf-8'))
html = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
bad = []
def check(ok, msg):
    print(('ok   ' if ok else 'FAIL ') + msg)
    if not ok: bad.append(msg)
for old, new in PL['names'].items():
    check(('|' + old + '|') not in html and ('|' + new + '|') in html, f'"{old}" shows as "{new}"')
pack = json.loads(re.search(r'const PACK=(\{.*?\});\n', html).group(1))
names = [a['n'] for a in pack.get('approx', [])]
check(names == [a['n'] for a in PL['approx']], 'approx places are in the pack: ' + ', '.join(names))
check("(p.approx?' (approx.)':'')" in html and "approx. spot" in html, 'approx places are labelled on the map and in Search')
for a in PL['approx']:
    check(a.get('sources') and a.get('checked'), f'{a["n"]} has sources and a check date')
sys.exit(1 if bad else 0)
