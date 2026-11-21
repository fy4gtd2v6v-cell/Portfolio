"""Liest Angel-Tabellen aus dem CMaNGOS-Classic-Dump (Full_DB/ClassicDB_*.sql.gz) als reine Daten.

Ausgabe db/cmangos_fishing.json mit:
  fishing:   [entry(Gebiet), item, chance, group, mincountOrRef, maxcount, condition, comment]
  reference: dasselbe für reference_loot_template
  golood:    gameobject_loot_template (nur Beutetabellen von Fischschwärmen)
  holes:     Fischschwärme (gameobject_template type 25): entry, name, lootId
  skill:     nötige Angelfertigkeit je Gebiet
Aufruf: python3 extract_cmangos.py <ClassicDB.sql.gz> <ausgabe.json>
"""
import gzip, json, sys

def tuples(s):
    """Zerlegt '(1,2,'a\\'b'),(3,...)' in Listen von Werten."""
    out, i, n = [], 0, len(s)
    while i < n:
        if s[i] != '(':
            i += 1; continue
        i += 1; row, cur, inq = [], [], False
        while i < n:
            c = s[i]
            if inq:
                if c == '\\': cur.append(s[i + 1]); i += 2; continue
                if c == "'":
                    if i + 1 < n and s[i + 1] == "'": cur.append("'"); i += 2; continue
                    inq = False; i += 1; continue
                cur.append(c); i += 1; continue
            if c == "'": inq = True; i += 1; continue
            if c in ',)':
                v = ''.join(cur).strip(); cur = []
                try: v = int(v)
                except ValueError:
                    try: v = float(v)
                    except ValueError: v = None if v == 'NULL' else v
                row.append(v); i += 1
                if c == ')': break
                continue
            cur.append(c); i += 1
        out.append(row)
    return out

want = {'fishing_loot_template': 'fishing', 'reference_loot_template': 'reference', 'skill_fishing_base_level': 'skill',
        'gameobject_template': 'got', 'gameobject_loot_template': 'gol'}
res = {v: [] for v in want.values()}
with gzip.open(sys.argv[1], 'rt', encoding='utf-8', errors='replace') as f:
    for line in f:
        if not line.startswith('INSERT INTO `'): continue
        t = line[13:line.index('`', 13)]
        if t in want:
            res[want[t]].extend(tuples(line[line.index(' VALUES ') + 8:]))
holes = [[r[0], r[3], r[9]] for r in res['got'] if r[1] == 25]          # type 25 = Fischschwarm, data1 = Beute-ID
# type 3 = Truhe/Sammelobjekt; Adern und Kräuter haben data1 = Beute-ID
NODE = ('vein', 'deposit', 'bloom', 'leaf', 'root', 'weed', 'moss', 'lotus', 'thistle', 'sansam', 'silversage', 'icecap',
        'mushroom', "tears", 'sungrass', 'mageroyal', 'wintersbite', 'dreamfoil', 'whisker', 'kelp', 'thorn', 'kingsblood', 'bloodvine', 'gromsblood', 'steelbloom', 'firebloom')
nodes = [[r[0], r[3], r[9]] for r in res['got'] if r[1] == 3 and any(k in r[3].lower() for k in NODE)]
lootids = {h[2] for h in holes} | {n[2] for n in nodes}
out = {'fishing': res['fishing'], 'reference': res['reference'], 'skill': res['skill'], 'holes': holes, 'nodes': nodes,
       'golood': [r for r in res['gol'] if r[0] in lootids]}
json.dump(out, open(sys.argv[2], 'w'), ensure_ascii=False)
print({k: len(v) for k, v in out.items()})
