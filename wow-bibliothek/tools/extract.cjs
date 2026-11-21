// Liest DUNGEONS und MONSTERS aus data/bibliothek.json (lesbare Fassung, von tools/inject.py geschrieben)
// und schreibt sie als JSON (Eingabe für enrich.py). Von Hand bearbeitete Taktiken usw. stehen dort.
const fs = require("fs"), path = require("path");
const d = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "data", "bibliothek.json"), "utf8"));
fs.writeFileSync(process.argv[2], JSON.stringify({DUNGEONS: d.DUNGEONS, MONSTERS: d.MONSTERS}, null, 1));
console.log(d.DUNGEONS.length, "Instanzen,", d.MONSTERS.length, "Monster");
