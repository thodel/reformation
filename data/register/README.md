# Register

| Datei | Entstehung |
|---|---|
| `persons.tsv` | Personen, gebündelt und mit dem HLS abgeglichen |
| `bible_citations.tsv` | Bibelstellen der Schlussredaktion (A V 1447), Votum für Votum gelesen. **Von Hand pflegbar**, kein Skript überschreibt sie |
| `bible_citations.json` | daraus gerechnet: `python3 scripts/build_bible_citations.py` (täglich im Workflow) |
| `bible_refs.tsv` | Bibelstellen aller Fassungen und Drucke, allein nach Regeln: `python3 scripts/recognize_bible_refs.py` |

## `bible_citations.tsv`

Eine Zeile je Nennung. `kap_text` ist die Zahl im Text, `kapitel` die gemeinte nach heutiger
Zählung (Luther): Psalmen sind umgerechnet, verschriebene Zahlen nach dem Zitat berichtigt.
`fundstelle` und `zitat` stehen zeichengenau in der Transkription, wie sie beim Lesen war.

Verszahlen gab es 1528 nicht. `vers_von` und `vers_bis` sind erschlossen, aus dem Wortlaut
(`vers_art` = `zitat`) oder dem Inhalt (`inhalt`). Nachgeschlagen wurde in Luther 1545 und der
Vulgata Clementina. Nennungen, bei denen nur über die Geltung eines Buchs gestritten wird
(Voten 48, 49, 501–505, 547, 548), sind keine Belege und fehlen.

`bible_citations.json` nennt zu jeder Zeile unter `orte`, wo die anderen Fassungen die Stelle haben
(H Hertwig, C Cyro, O Schöni, R Rümlang, D Druck 1528): Seite und Wortlaut, ein leerer Wortlaut, wo
sie fehlt, oder nur erste und letzte Seite des Votums, wo die Texte zu weit auseinanderliegen. Die
Orte stammen aus dem Wort-für-Wort-Abgleich, nicht aus der Lesung.

Güte: Zwei von zwölf Stapeln wurden unabhängig ein zweites Mal gelesen. 269 von 277 Nennungen
stimmen in Buch und Kapitel überein; alle 220 Verse, die beide angeben, überlappen.

Die Regeln für `bible_refs.tsv` finden, an dieser Lesung gemessen, 64 % der Nennungen mit
Kapitelzahl; 94 % ihrer Funde stimmen.
