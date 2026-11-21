"""Materialien (Stoffe, Fleisch, Muscheln, Elementare, Kräuter …) mit den Monstern, die sie fallen lassen.

Quellen: QuestieDB Forever (npcDrops, NPC-Positionen, deutsche Namen, Drop-Tabelle mit Wowhead-Chancen),
Forever-Ergänzungsdaten (neue Monster/Drops), wow-classic-items 0.8.2 (Qualität, Symbol, Tooltip).
Aufruf: python3 build_materials.py <arbeitsordner>   ->  db/materials.json
"""
import json, sys, os, re, math
from collections import defaultdict
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from luaparse import parse_assignment

W = sys.argv[1]
base = json.load(open(f'{W}/db/forever.json'))
delta = json.load(open(f'{W}/db/forever_delta.json'))
zones = json.load(open(f'{W}/db/zones.json'))
enriched = json.load(open(f'{W}/db/enriched.json'))
wci = {w['itemId']: w for w in json.load(open(f'{W}/wci082/package/data/json/data.json'))}
I, N, deN, deI = base['item']['data'], base['npc']['data'], base['deNpc'], base['deItem']
DT = parse_assignment(open(f'{W}/questiedb-src/support/Forever/DropTables/classicItemDrops.lua', encoding='utf-8').read(),
                      'QuestieClassicItemDrops.wowheadData')
trace = parse_assignment(open(f'{W}/questiedb-src/l10n/Forever/traces/lookupNpcs/deDE.lua', encoding='utf-8').read(), 'l10n.npcNameLookup["deDE"]')
NEW_ZONE_DE = {16591: 'Flusslande', 16593: 'Die Insel Zephras', 616: 'Hyjal', 16651: "Shen'dralas", 16606: 'Darkspear-Inseln'}

def zname(z):
    if z in NEW_ZONE_DE: return NEW_ZONE_DE[z]
    o = zones.get(str(z)); return o['de'] if o else str(z)

def npc(nid):
    s = str(nid); b = N.get(s); d = delta['npc'].get(s, {})
    if not b and not d: return None
    r = {'name': b[0] if b else d.get('name') or d.get('_label'), 'min': b[3] if b else None, 'max': b[4] if b else None,
         'spawns': (b[6] if b else None) or {}, 'zone': b[8] if b else None, 'fr': b[12] if b else None}
    for k, kk in (('name', 'name'), ('minLevel', 'min'), ('maxLevel', 'max'), ('spawns', 'spawns'), ('zoneID', 'zone'), ('friendlyToFaction', 'fr')):
        if k in d: r[kk] = d[k]
    de = deN.get(s) or trace.get(nid) or trace.get(s)
    r['de'] = (de[0] if isinstance(de, list) else de) or r['name']
    r['new'] = not b
    return r

# Instanz-Gebiete erkennen (Spawns mit -1): Name der Instanz
INST = set()
for d in enriched['DUNGEONS']:
    INST.add(d.get('zoneId'))

HERB = r"bloom|leaf|root|weed|moss|lotus|thistle|sansam|silversage|icecap|mushroom|tears|sungrass|whisker|kelp|thorn|kingsblood|bloodvine|gromsblood|steelbloom"
CATS = [('Stoff & Seide', r"cloth|felcloth|silk"),
        ('Fleisch, Fisch & Kochzutaten', r"meat|flesh|egg|clam|fin\b|wing|leg\b|rib|snout|tongue|liver|brain|chunk|tenderloin|venison|intestines|haunch|steak|fish|tail\b|gizzard|ham|heart(?! of)|sausage|spices|salt\b|honey"),
        ('Tierteile & Gifte', r"venom|sac\b|gland|claw|fang|scale|hide|leather|feather|spinneret|tooth|horn|talon|eye\b|pincer|stinger|carapace|spore|ichor|silk"),
        ('Elementar & Essenzen', r"elemental|essence|core\b|heart of|breath of|globe|ectoplasm|dust|rune|fire|blood of|living|water|undeath|motes?|crystal|shard|righteous"),
        ('Kräuter', HERB),
        ('Erze, Steine & Edelsteine', r"ore\b|stone|bar\b|pearl|diamond|ruby|emerald|sapphire|opal|citrine|aquamarine|jade|malachite|tigerseye|agate|coal|vitriol|thorium|mithril|iron|copper|tin\b|silver|gold"),
        ('Sonstige Handwerkswaren', r".")]
def category(name):
    n = name.lower()
    for c, rx in CATS:
        if re.search(rx, n): return c
    return CATS[-1][0]

SKIP_LINE = re.compile(r'^(Phase \d|Sell Price:?|Dropped by|Drop Chance|Item Level)')
drops_new = defaultdict(set)
for k, v in delta['item'].items():
    for n in (v.get('npcDrops') or []) + (v.get('npcDrops_add') or []): drops_new[k].add(n)

out = []; need = set()
POCKET = re.compile(r'lockbox|junkbox|locked|chest|crate|package|practice lock', re.I)

def zone_list(k, srcs):
    """Fundgebiete eines Gegenstands: je Gebiet die besten Monster (Chance, sonst Häufigkeit)."""
    chances = {int(n): float(c) for n, c in (DT.get(int(k)) or {}).items()}
    byzone = defaultdict(list)
    for nid in srcs:
        n = npc(nid)
        if not n or n['fr']: continue          # freundliche NPCs (Händler o. Ä.) auslassen
        sp = {int(z): c for z, c in (n['spawns'] or {}).items() if c}
        outdoor = [(z, c) for z, c in sp.items() if c[0] and c[0][0] >= 0]
        if outdoor:
            z, c = max(outdoor, key=lambda t: len(t[1]))
            xy = [round(c[0][0]), round(c[0][1])]; cnt = len(c)
        else:
            z = next(iter(sp), None) or n['zone']; xy = None; cnt = 1
        if not z: continue
        lv = f"{n['min']}" if not n['max'] or n['min'] == n['max'] else f"{n['min']}–{n['max']}"
        byzone[z].append({'id': nid, 'de': n['de'], 'en': n['name'], 'lv': lv, 'lo': n['min'] or 0, 'hi': n['max'] or n['min'] or 0,
                          'c': round(chances[nid], 1) if nid in chances else None, 'xy': xy, 'sp': cnt, 'new': n['new']})
    zl = []
    for z, lst in byzone.items():
        lst.sort(key=lambda x: (-(x['c'] or 0), -x['sp']))
        lo = min(x['lo'] for x in lst if x['lo']) if any(x['lo'] for x in lst) else 0
        hi = max(x['hi'] for x in lst) if lst else 0
        best = max((x['c'] or 0) for x in lst)
        zl.append({'z': zname(z), 'zid': z, 'lv': (f'{lo}' if lo == hi else f'{lo}–{hi}') if lo else '?', 'lo': lo, 'c': best or None, 'n': len(lst),
                   'npcs': [[x['de'], x['en'], x['lv'], x['c'], x['xy'][0] if x['xy'] else None, x['xy'][1] if x['xy'] else None, 1 if x['new'] else 0]
                            for x in lst[:5]]})
    zl.sort(key=lambda z: (-(z['c'] or 0), -z['n']))
    zl = zl[:10]
    for z in zl:
        if any(n[4] is not None for n in z['npcs']): need.add(z['zid'])
    return zl

def item_sources(k):
    v = I.get(str(k))
    return (set(v[1] or []) if v else set()) | drops_new.get(str(k), set())

for k, v in I.items():
    w = wci.get(int(k))
    if not w or w['class'] not in ('Trade Goods', 'Reagent'): continue
    srcs = item_sources(k)
    # „Enthalten in“: z. B. Muscheln, die Murlocs fallen lassen (ohne Taschendiebstahl-Kassetten)
    via = []
    for c in (v[3] or []):
        ci = I.get(str(c)); cw = wci.get(int(c))
        if not ci or POCKET.search(ci[0]): continue
        cs = item_sources(c)
        if not cs or len(cs) > 150: continue
        cz = zone_list(c, cs)
        if cz:
            via.append({'id': int(c), 'n': ci[0], 'de': deI.get(str(c)) or ci[0], 'q': (cw or {}).get('quality', 'Common').lower(),
                        'ic': (cw or {}).get('icon'), 'total': len(cs), 'zones': cz[:6]})
    if not srcs and not via: continue
    zl = zone_list(k, srcs) if srcs else []
    if not zl and not via: continue
    tip = []
    for t in (w.get('tooltip') or [])[1:]:
        lab = t['label'].strip()
        if lab and not SKIP_LINE.match(lab): tip.append(lab)
    out.append({'id': int(k), 'n': w['name'], 'de': deI.get(k) or w['name'], 'q': w['quality'].lower(), 'ic': w.get('icon'),
                's': 'Material', 'cat': category(w['name']), 'tip': tip[:4], 'total': len(srcs), 'zones': zl,
                'obj': len(v[2] or []), 'lvl': w.get('itemLevel'), **({'via': via} if via else {})})
ORDER = [c for c, _ in CATS]
out.sort(key=lambda m: (ORDER.index(m['cat']), m['de']))

# Karten für alle Fundgebiete (gleiches Verfahren wie build_maps.py)
pts = defaultdict(list); flights = defaultdict(list)
FLIGHT = ('Gryphon Master', 'Wind Rider Master', 'Hippogryph Master', 'Bat Handler', 'Flight Master')
for k in set(N) | set(delta['npc']):
    n = npc(k)
    if not n: continue
    for z, c in (n['spawns'] or {}).items():
        z = int(z)
        if z in need: pts[z].extend(p for p in c or [] if p and 0 <= p[0] <= 100 and 0 <= p[1] <= 100)
    b = N.get(str(k))
    sub = (delta['npc'].get(str(k), {}).get('subName')) or (b[13] if b else None)
    if sub in FLIGHT:
        for z, c in (n['spawns'] or {}).items():
            if int(z) in need and c and c[0][0] >= 0: flights[int(z)].append([round(c[0][0], 1), round(c[0][1], 1), n['fr'] or '', n['de']])
for v in base['object']['data'].values():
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
    o = zones.get(str(z), {'en': zname(z)})
    maps[str(z)] = {'de': zname(z), 'en': o['en'], 'g': ''.join(CH[0 if c == 0 else 1 + min(34, int(math.log1p(c) / math.log1p(mx) * 34))] for r in g for c in r),
                    'f': flights.get(z, []), 'd': [], 'n': len(pts[z])}
json.dump({'MATERIALS': out, 'MAPS': maps}, open(f'{W}/db/materials.json', 'w'), ensure_ascii=False, separators=(',', ':'))
from collections import Counter
print(len(out), 'Materialien;', dict(Counter(m['cat'] for m in out)))
print('mit Dropchancen:', sum(1 for m in out if any(z['c'] for z in m['zones'])), '; Karten:', len(maps))
print('Größe KB:', os.path.getsize(f'{W}/db/materials.json') // 1024)
for nm in ('Clam Meat', 'Tangy Clam Meat', 'Zesty Clam Meat'):
    cm = next((m for m in out if m['n'] == nm), None)
    if cm: print(cm['de'], '| direkt:', cm['total'], '| über:', [(x['de'], x['total'], [(z['z'], z['lv']) for z in x['zones'][:3]]) for x in cm.get('via', [])])
print('Materialien mit Quelle über Behälter:', sum(1 for m in out if m.get('via')))
