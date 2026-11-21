"""Sammeln und Angeln: Erzadern, Kräuter, Angel-Beute je Gebiet und Fischschwärme.

Quellen:
  db/cmangos_fishing.json  (tools/extract_cmangos.py aus dem CMaNGOS-Classic-Dump): Angel- und Sammel-Beutetabellen,
                           nötige Angelfertigkeit je Gebiet
  db/areatable_classic.csv (Questie, DBC-Export): Gebietsnamen und übergeordnete Zonen
  db/forever.json          (QuestieDB Forever): Positionen der Adern, Kräuter und Schwärme, deutsche Namen
  wci082                   (wow-classic-items 0.8.2): Qualität und Symbole
Aufruf: python3 build_gathering.py <arbeitsordner>  ->  db/gathering.json
"""
import json, sys, os, csv, math
from collections import defaultdict

W = sys.argv[1]
cm = json.load(open(f'{W}/db/cmangos_fishing.json'))
base = json.load(open(f'{W}/db/forever.json'))
zones = json.load(open(f'{W}/db/zones.json'))
wci = {w['itemId']: w for w in json.load(open(f'{W}/wci082/package/data/json/data.json'))}
O, deO, deI, I = base['object']['data'], base['deObject'], base['deItem'], base['item']['data']
AREA = {int(r['ID']): r for r in csv.DictReader(open(f'{W}/db/areatable_classic.csv', encoding='utf-8'))}

def parent(a):
    while a in AREA and int(AREA[a]['ParentAreaID'] or 0): a = int(AREA[a]['ParentAreaID'])
    return a
def zde(z):
    o = zones.get(str(z))
    if o and not o['de'].isdigit(): return o['de']
    return AREA[z]['AreaName_lang'] if z in AREA else str(z)
def zen(z):
    return AREA[z]['AreaName_lang'] if z in AREA else (zones.get(str(z)) or {}).get('en', str(z))

# ---------- Beutetabellen auflösen (Gruppen, Referenzen) ----------
def index(rows):
    d = defaultdict(list)
    for r in rows: d[r[0]].append(r)
    return d
FISH, REF, GOL = index(cm['fishing']), index(cm['reference']), index(cm['golood'])
def resolve(table, entry, mult=1.0, out=None, depth=0):
    out = defaultdict(float) if out is None else out
    rows = table.get(entry, [])
    expl, zero = defaultdict(float), defaultdict(int)
    for r in rows:
        if r[3] > 0:
            if r[2] > 0: expl[r[3]] += r[2]
            elif r[2] == 0: zero[r[3]] += 1
    for e, item, ch, g, mref, maxc, cond, *_ in rows:
        if ch < 0: continue                      # nur mit Quest
        c = (max(0.0, 100 - expl[g]) / zero[g]) if (g > 0 and ch == 0 and zero[g]) else ch
        if mref < 0:
            if depth < 4: resolve(REF, -mref, mult * c / 100, out, depth + 1)
        else:
            out[item] += mult * c
    return out

def item(iid, c=None):
    w = wci.get(iid); q = I.get(str(iid))
    n = (w or {}).get('name') or (q[0] if q else None)
    if not n: return None
    e = {'id': iid, 'n': n, 'de': deI.get(str(iid)) or n, 'q': (w or {}).get('quality', 'Common').lower(), 'ic': (w or {}).get('icon'),
         's': 'Fisch' if 'fish' in n.lower() or 'raw ' in n.lower() else 'Material'}
    if c is not None: e['c'] = round(min(100.0, c), 2 if c < 1 else 1)
    return e
def items_of(chances, minc=0.0):
    out = [item(i, c) for i, c in sorted(chances.items(), key=lambda t: -t[1]) if c > minc]
    return [x for x in out if x]

# ---------- Angeln nach Gebiet ----------
SK = {r[0]: r[1] for r in cm['skill']}
def skill(a):
    while a:
        if a in SK: return SK[a]
        a = int(AREA[a]['ParentAreaID'] or 0) if a in AREA else 0
    return None
fz = defaultdict(lambda: {'subs': []})
for area in sorted(FISH):
    loot = items_of(resolve(FISH, area))
    if not loot: continue
    p = parent(area); s = skill(area)
    entry = {'area': area, 'en': zen(area), 'de': zde(area), 'skill': max(1, s) if s is not None else None,
             'sure': (s + 95) if s is not None else None, 'fish': loot}
    if p == area: fz[p].update(entry)
    else: fz[p]['subs'].append(entry)
FISH_ZONES = []
for p, z in fz.items():
    s = z.get('skill') if 'area' in z else skill(p)
    z.setdefault('area', p); z.setdefault('en', zen(p)); z.setdefault('de', zde(p))
    if z.get('skill') is None and s is not None: z['skill'] = max(1, s); z['sure'] = s + 95
    z.setdefault('fish', [])
    z['id'] = p
    FISH_ZONES.append(z)
FISH_ZONES.sort(key=lambda z: (z.get('skill') or 0, z['de']))

# Angeln nach Fisch
byfish = defaultdict(list)
for z in FISH_ZONES:
    for e in [z] + z['subs']:
        for f in e['fish']:
            byfish[f['id']].append({'z': e['de'] if e is z else f"{e['de']} ({z['de']})", 'zid': z['id'], 'c': f.get('c'), 'skill': e.get('skill') or z.get('skill')})
FISHES = []
for iid, lst in byfish.items():
    it = item(iid)
    if not it or not (it['s'] == 'Fisch' or 'Squid' in it['n'] or 'Eel' in it['n'] or 'Sagefish' in it['n'] or 'Snapper' in it['n'] or 'Mightfish' in it['n']): continue
    lst.sort(key=lambda x: -(x['c'] or 0))
    it['zones'] = lst[:12]; FISHES.append(it)
FISHES.sort(key=lambda f: f['de'])

# ---------- Positionen aus der QuestieDB ----------
def spots(entries, cap=250):
    byz = defaultdict(set)
    for e in entries:
        o = O.get(str(e))
        if not o or not isinstance(o[3], dict): continue
        for z, c in o[3].items():
            for p in c or []:
                if p and 0 <= p[0] <= 100: byz[int(z)].add((round(p[0]), round(p[1])))
    out = []
    for z, pts in byz.items():
        pts = sorted(pts)
        out.append({'z': zde(z), 'zid': z, 'n': len(pts), 'pts': [list(p) for p in pts[:cap]]})
    out.sort(key=lambda x: -x['n'])
    return out

# Fischschwärme
pools = defaultdict(lambda: {'entries': [], 'loot': defaultdict(float)})
for e, name, loot in cm['holes']:
    p = pools[name]; p['entries'].append(e)
    for k, v in resolve(GOL, loot).items(): p['loot'][k] = max(p['loot'][k], v)
POOLS = []
for name, p in pools.items():
    sp = spots(p['entries'])
    if not sp: continue
    de = next((deO.get(str(e)) for e in p['entries'] if deO.get(str(e))), None) or name
    POOLS.append({'id': 'p' + str(p['entries'][0]), 'n': name, 'de': de, 'items': items_of(p['loot'], 0.05), 'zones': sp, 'total': sum(z['n'] for z in sp)})
POOLS.sort(key=lambda x: x['de'])

# Erzadern und Kräuter (Fertigkeit: bekannte Classic-Werte, nicht in den Datenbanken)
SKILL = {'Copper Vein': 1, 'Tin Vein': 65, 'Incendicite Mineral Vein': 65, 'Silver Vein': 75, 'Lesser Bloodstone Deposit': 75,
         'Iron Deposit': 125, 'Indurium Mineral Vein': 150, 'Gold Vein': 155, 'Mithril Deposit': 175, 'Truesilver Deposit': 230,
         'Dark Iron Deposit': 230, 'Small Thorium Vein': 245, 'Thorium Vein': 245, 'Hakkari Thorium Vein': 245, 'Rich Thorium Vein': 275,
         'Peacebloom': 1, 'Silverleaf': 1, 'Earthroot': 15, 'Mageroyal': 50, 'Briarthorn': 70, 'Stranglekelp': 85, 'Bruiseweed': 100,
         'Wild Steelbloom': 115, 'Grave Moss': 120, 'Kingsblood': 125, 'Liferoot': 150, 'Fadeleaf': 160, 'Goldthorn': 170,
         "Khadgar's Whisker": 185, 'Wintersbite': 195, 'Firebloom': 205, 'Purple Lotus': 210, "Arthas' Tears": 220, 'Sungrass': 230,
         'Blindweed': 235, 'Ghost Mushroom': 245, 'Gromsblood': 250, 'Golden Sansam': 260, 'Dreamfoil': 270,
         'Mountain Silversage': 280, 'Plaguebloom': 285, 'Icecap': 290, 'Black Lotus': 300}
groups = defaultdict(lambda: {'entries': [], 'loot': defaultdict(float)})
for e, name, loot in cm['nodes']:
    key = name.replace('Ooze Covered ', '')
    g = groups[key]; g['entries'].append(e)
    for k, v in resolve(GOL, loot).items(): g['loot'][k] = max(g['loot'][k], v)
NODES = []
for name, g in groups.items():
    tg = [i for i in g['loot'] if (wci.get(i) or {}).get('class') == 'Trade Goods']
    if not tg or 'Footlocker' in name: continue  # nur echte Sammelobjekte (Erz, Stein, Kraut)
    sp = spots(g['entries'])
    if not sp: continue
    de = next((deO.get(str(e)) for e in g['entries'] if deO.get(str(e)) and 'Ooze' not in str(O.get(str(e), [''])[0])), None) or name
    kind = 'mining' if any(k in name for k in ('Vein', 'Deposit')) else 'herb'
    NODES.append({'id': 'n' + str(g['entries'][0]), 'n': name, 'de': de, 'kind': kind, 'skill': SKILL.get(name),
                  'items': items_of(g['loot'], 0.05), 'zones': sp, 'total': sum(z['n'] for z in sp)})
NODES.sort(key=lambda x: (x['kind'], x['skill'] or 999, x['de']))

# ---------- Karten ----------
need = {z['zid'] for x in POOLS + NODES for z in x['zones']} | {z['id'] for z in FISH_ZONES}
pts = defaultdict(list)
for v in base['npc']['data'].values():
    for z, c in (v[6] or {}).items():
        if int(z) in need: pts[int(z)].extend(p for p in c or [] if p and 0 <= p[0] <= 100 and 0 <= p[1] <= 100)
for v in O.values():
    if len(v) > 3 and isinstance(v[3], dict):
        for z, c in v[3].items():
            if int(z) in need: pts[int(z)].extend(p for p in c or [] if p and 0 <= p[0] <= 100)
CH = '0123456789abcdefghijklmnopqrstuvwxyz'; MW, MH = 75, 50
maps = {}
for z in need:
    if len(pts[z]) < 30: continue
    g = [[0] * MW for _ in range(MH)]
    for x, y in pts[z]: g[min(MH - 1, int(y / 100 * MH))][min(MW - 1, int(x / 100 * MW))] += 1
    mx = max(max(r) for r in g) or 1
    maps[str(z)] = {'de': zde(z), 'en': zen(z), 'g': ''.join(CH[0 if c == 0 else 1 + min(34, int(math.log1p(c) / math.log1p(mx) * 34))] for r in g for c in r),
                    'f': [], 'd': [], 'n': len(pts[z])}
out = {'FISH_ZONES': FISH_ZONES, 'FISHES': FISHES, 'POOLS': POOLS, 'NODES': NODES, 'MAPS': maps}
json.dump(out, open(f'{W}/db/gathering.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('Angelgebiete', len(FISH_ZONES), '| Fische', len(FISHES), '| Schwärme', len(POOLS), '| Erzadern', sum(1 for n in NODES if n['kind'] == 'mining'),
      '| Kräuter', sum(1 for n in NODES if n['kind'] == 'herb'), '| Karten', len(maps), '| KB', os.path.getsize(f'{W}/db/gathering.json') // 1024)
for z in FISH_ZONES[:4] + [z for z in FISH_ZONES if z['en'] == 'Feralas']:
    print(z['de'], z.get('skill'), z.get('sure'), [(f['de'], f.get('c')) for f in z['fish'][:4]], 'Teilgebiete:', [s['de'] for s in z['subs']][:3])
print([(n['de'], n['skill'], n['total'], [(i['de'], i['c']) for i in n['items'][:4]]) for n in NODES[:3]])
print([(p['de'], p['total'], [(i['de'], i['c']) for i in p['items'][:3]]) for p in POOLS[:4]])
print('Fertigkeit fehlt bei:', [n['n'] for n in NODES if n['skill'] is None])
