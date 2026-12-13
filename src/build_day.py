"""Build day.html: the small web page a shared day link opens (../day.html#p=<plan>).
Run from src/ (./build.sh does it). The page reads the plan from the link itself, shows it, and hands it to the
Parkloop app on Android. Nothing is sent anywhere: the plan never leaves the link.
Park names come from every park pack in ../parks/*/ (no park specifics in the page template)."""
import glob, json, os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else '../day.html'
J = lambda p: json.load(open(p, encoding='utf-8'))
APP = J('app.json'); APP.pop('_about', None)
APP['appId'] = J('../apps/mobile/capacitor.config.json')['appId']
parks = []
for d in sorted(glob.glob('../parks/*/')):
    if not os.path.exists(d + 'park.json'): continue
    pk = J(d + 'park.json')
    at = J(d + 'attractions.json')['attractions'] if os.path.exists(d + 'attractions.json') else []
    din = J(d + 'dining.json')['places'] if os.path.exists(d + 'dining.json') else []
    parks.append(dict(id=pk['id'], name=pk['name'], short=pk.get('shortName', pk['name']), color=(pk.get('icon') or {}).get('bg', '#26305f'),
        names={a['id']: [a['name'], a['kind']] for a in at}, dining={p['id']: p.get('short') or p['name'] for p in din},
        arrival={m['id']: m['label'] for m in pk['arrival']['modes']}, slots={s['id']: s['label'] for s in pk.get('mealSlots', [])},
        lineSkip=(pk.get('lineSkip') or {}).get('name')))
t = open('day.html', encoding='utf-8').read()
t = t.replace('/*__SHARE_CORE__*/', open('core/share.js', encoding='utf-8').read())
t = t.replace('__DAYDATA__', json.dumps(dict(app=APP, parks=parks), ensure_ascii=False, separators=(',', ':')))
open(OUT, 'w', encoding='utf-8').write(t)
print('built', OUT, len(t))
