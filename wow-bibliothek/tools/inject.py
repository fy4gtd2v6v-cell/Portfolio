"""Schreibt geprüfte Daten (db/enriched.json) und tools/app.js in index.html."""
import json, sys, os, re
D = sys.argv[1]
here = os.path.dirname(os.path.abspath(__file__))
html_p = os.path.join(here, '..', 'index.html')
h = open(html_p, encoding='utf-8').read()
data = json.load(open(f'{D}/db/enriched.json'))
app = open(os.path.join(here, 'art.js'), encoding='utf-8').read() + '\n' + open(os.path.join(here, 'app.js'), encoding='utf-8').read()
def js(arr):
    return '[\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in arr) + '\n]'
header = '''/* =====================================================================
   DATEN – geprüft gegen QuestieDB (Forever) und wow-classic-items
   ---------------------------------------------------------------------
   Neu erzeugen: siehe tools/README.md. Von Hand gepflegt sind nur
   Beschreibungen, Taktiken, Abläufe und Quest-Schritte; Namen (DE/EN),
   Stufen, Questgeber, Koordinaten, Beute und Belohnungen stammen aus
   den Datenbanken.
   Gegenstand: {id, n: englisch, de: deutsch, q: Qualität, s: Slot/Typ,
                tip: Tooltip-Zeilen, c: Dropchance %, v: 0 = nicht belegt}
   Quest:      {name, de, side: A|H|B, variants: [{side, giver:{de,en,zone,xy}}],
                objDe/objEn: offizieller Questtext, steps, rewards}
   ===================================================================== */
'''
maps = json.load(open(f'{D}/db/maps.json')) if os.path.exists(f'{D}/db/maps.json') else {}
fnew = json.load(open(f'{D}/db/forever_new.json')) if os.path.exists(f'{D}/db/forever_new.json') else {'FOREVER': [], 'MAPS': {}}
maps.update(fnew['MAPS'])
mats = json.load(open(f'{D}/db/materials.json')) if os.path.exists(f'{D}/db/materials.json') else {'MATERIALS': [], 'MAPS': {}}
for k, v in mats['MAPS'].items():
    maps.setdefault(k, v)   # vorhandene Karten (mit Dungeon-Eingängen) behalten
gath = json.load(open(f'{D}/db/gathering.json')) if os.path.exists(f'{D}/db/gathering.json') else {'MAPS': {}}
for k, v in gath.pop('MAPS', {}).items():
    maps.setdefault(k, v)
import gzip, base64
bundle = {'MAPS': maps, 'DUNGEONS': data['DUNGEONS'], 'MONSTERS': data['MONSTERS'], 'FOREVER': fnew['FOREVER'],
          'FOREVER_ADD': fnew.get('FOREVER_ADD', {}), 'MATERIALS': mats['MATERIALS'], 'GATHER': gath}
# Lesbare, bearbeitbare Fassung der geprüften Daten (Quelle für tools/extract.cjs)
data_dir = os.path.join(here, '..', 'data'); os.makedirs(data_dir, exist_ok=True)
with open(os.path.join(data_dir, 'bibliothek.json'), 'w', encoding='utf-8') as f:
    f.write('{"DUNGEONS": ' + js(data['DUNGEONS']) + ',\n"MONSTERS": ' + js(data['MONSTERS']) + '}\n')
# Im Browser: alle Daten gzip-komprimiert und Base64-kodiert; Entpacken mit DecompressionStream
raw = json.dumps(bundle, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
b64 = base64.b64encode(gzip.compress(raw, 9, mtime=0)).decode('ascii')
loader = '''/* Daten: gzip + Base64 (tools/inject.py). Lesbare Fassung: data/bibliothek.json und tools/*.py */
const DATA_GZ = "''' + b64 + '''";
let MAPS, DUNGEONS, MONSTERS, FOREVER, FOREVER_ADD, MATERIALS, GATHER;
async function unpackData(b64){
  const bin = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
  const stream = new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"));
  return JSON.parse(await new Response(stream).text());
}
function showLoadError(msg){
  const d = document.getElementById("detail");
  if(d) d.innerHTML = `<div class="welcome"><h2>Die Bibliothek konnte nicht geladen werden</h2><p class="muted">${msg}</p>
    <p class="muted">Bitte die Datei in einem aktuellen Browser öffnen (Chrome, Edge, Firefox oder Safari ab Version 16.4).</p></div>`;
}
(typeof DecompressionStream === "function" ? unpackData(DATA_GZ) : Promise.reject(new Error("Dieser Browser kann komprimierte Daten nicht entpacken.")))
  .then(d => { ({MAPS, DUNGEONS, MONSTERS, FOREVER, FOREVER_ADD, MATERIALS, GATHER} = d); startApp(); })
  .catch(e => { console.error(e); showLoadError(String(e && e.message || e)); });

function startApp(){
''' + app + '''
}
'''
block = header + loader
a = h.index('<script>') + len('<script>\n')
b = h.rindex('</script>')
h = h[:a] + block + h[b:]
open(html_p, 'w', encoding='utf-8').write(h)
print('ok', len(h))
