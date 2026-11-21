# Werkzeuge zum Prüfen und Aktualisieren der Daten

Die Daten in `index.html` lassen sich jederzeit neu gegen die Datenbanken abgleichen.
Alle Skripte lesen die Datenbanken nur als Daten (es wird kein heruntergeladener Code ausgeführt).

```bash
W=/tmp/wowdb && mkdir -p $W/db && cd $W
# 1. Quellen holen
git clone --depth 1 https://github.com/Questie/QuestieDB questiedb-src
git clone --depth 1 --filter=blob:none --sparse https://github.com/Questie/Questie questie-src
(cd questie-src && git sparse-checkout set Localization)
# für Forever zusätzlich: questiedb-src/src/corrections enthält Ergänzungen und Gebietsnamen
mkdir wci && (cd wci && npm pack wow-classic-items@2.0.1 && tar xzf *.tgz)
mkdir wci082 && (cd wci082 && npm pack wow-classic-items@0.8.2 && tar xzf *.tgz)

# 2. In JSON umwandeln (tools/ aus diesem Ordner)
python3 build_db.py questiedb-src db/forever.json          # QuestieDB Forever
python3 build_zones.py questie-src db/zones.json            # Zonennamen DE/EN
python3 build_dungeons.py questiedb-src db/dungeons.json    # Dungeon-Eingänge

# 3. Abgleichen und zurückschreiben
node extract.cjs db/mine.json        # aktuelle Daten aus index.html
python3 enrich.py $W                 # -> db/enriched.json + db/report.md
python3 build_maps.py $W             # -> db/maps.json (eigene Zonenkarten)
python3 build_forever_delta.py questiedb-src db/forever_delta.json  # Forever-Ergänzungsdaten
python3 build_forever_new.py $W      # -> db/forever_new.json (neue Gebiete und Dungeons)
python3 build_materials.py $W        # -> db/materials.json (Materialien, Fundorte, Dropchancen)
# Sammeln und Angeln: CMaNGOS-Classic-Dump (github.com/cmangos/classic-db, Full_DB/*.sql.gz) und DBC-Gebietstabelle
#   git -C questie-src show "HEAD:ExternalScripts(DONOTINCLUDEINRELEASE)/DBC - WoW.tools/areatable_classic.csv" > db/areatable_classic.csv
python3 extract_cmangos.py <ClassicDB.sql.gz> db/cmangos_fishing.json
python3 build_gathering.py $W        # -> db/gathering.json (Erzadern, Kräuter, Angeln, Fischschwärme)
python3 inject.py $W                 # -> index.html
```

`index.html` enthält alle Daten gzip-komprimiert (Base64) und entpackt sie beim Öffnen mit `DecompressionStream`
(Chrome/Edge, Firefox ab 113, Safari ab 16.4). Die lesbare Fassung der Dungeons und Monster steht in
`data/bibliothek.json`; dort Taktiken, Abläufe und Quest-Schritte bearbeiten und danach `inject.py` ausführen.

Von Hand gepflegt werden nur Beschreibungen, Taktiken, Abläufe und Quest-Schritte. Beim nächsten Lauf
bleiben diese erhalten; Namen, Stufen, Questgeber, Koordinaten, Beute und Belohnungen werden neu berechnet.
`manual_fixes.py` enthält die einmaligen Korrekturen aus dem ersten Abgleich (Nov. 2026).
