# Auswertungen zur Disputation

| Datei | Inhalt | Entstehung |
|---|---|---|
| `unterschriften.tsv` | 278 Personen aus Steck/Tobler Nr. 1465 mit Amt, Ort und Haltung zu den Schlussreden | **von Hand** |
| `unterschriften_spuren.tsv` | was die Akten bis 1532 und das Register der Rechtsquellen sonst von ihnen wissen | **von Hand** |
| `lager.tsv` | Seite jedes Redners mit Beleg | **von Hand** |
| `weggefallen.tsv` | Stellen, die mindestens drei der vier Schreiber haben und die Schlussredaktion nicht | **von Hand** |
| `analysen.json` | Redeanteile, Antworten, Längenvergleich | `python3 scripts/build_analysen.py` |
| `bibelstellen_streit.tsv` | wie beide Seiten die umstrittenen Kapitel lasen, mit den Voten | **von Hand** |
| `bibelprofile.json` | Bibelstellen je Redner und Büchergruppe, Nennungen je Kapitel und Seite | `python3 scripts/build_bibelprofile.py` |
| `karte.json` | Umriss, Seen und heutige Kantonsgrenzen der Schweiz | einmalig umgerechnet |

«Von Hand» heisst: nicht von einem Skript überschrieben. Gelesen, zugeordnet und gedeutet hat ein
Sprachmodell; Fachleute haben die Tabellen nicht geprüft.

## Unterschriften

`haltung`: `z` stimmt allen zehn zu, `t` allen ausser den Schlussreden in `abgelehnt`, `w` wartet ab
oder richtet sich nach Schrift oder Obrigkeit, `g` steht auf der Gegenseite, `k` erklärt sich nicht.
Manche bei `g` haben keine eigene Erklärung, sie stehen nur unter den Gegnern (`bemerkung`).
Wer in beiden Verzeichnissen steht, ist einmal geführt; bei Widerspruch gilt die Zustimmung.
`name`, `amt` und `ort` folgen dem Druck, `ort_heute` ist unsere Bestimmung (`ort_sicher` = `nein`: fraglich).
Zwei Orte sind leicht zu verwechseln: Edlibachs «Grenchen» ist Gränichen AG (Nr. 1572), Schatts
«Gundiswyl» Gontenschwil AG (Nr. 1553). `region` und `herrschaft` meinen den Stand von 1528; Biel und das Laufental
zählen nicht zu Bern, der gemeinsam verwaltete Tessenberg schon.

Die 62 Zürcher (Nr. 1466) fehlen in der Liste. In den Spuren bedeutet `sicher` = `nein`, dass Name, Ort oder Amt nicht
zusammen belegt sind. Von den meisten Personen gibt es keine Spur; daraus folgt nicht, dass sie das Amt verloren.

## Kürzungen

Verglichen ist je Votum die Strecke zwischen dem ersten und dem letzten Wort, das Schlussredaktion und Schreiber
gemeinsam haben; Seitenzahlen und Stellenangaben zählen nicht. Die Seite gehört zum Redner, nicht zum
Votum, deshalb vertauscht der Test Redner. Vier Voten sind mit Grund ausgenommen
(`LEFT_OUT` im Skript). `weggefallen.tsv` führt nur, was nirgends sonst in der Schlussredaktion steht.
Umgestelltes fehlt darin: Kolbs Bekenntnis (S. 19) und die Erklärung der drei Appenzeller (S. 555–557).
`umfang` ist die ungefähre Wortzahl beim genannten Zeugen.

## Bibelprofile

`gruppen` zählt die Nennungen, `erwartet` ist die Mischung der anderen Redner zu denselben Schlussreden. `fest` nennt die
Gruppen, deren Abweichung auch nach der Korrektur für alle Vergleiche kein Zufall ist; der Test vertauscht ganze Voten innerhalb
einer Schlussrede. `kapitel`: Buch, Kapitel, Nennungen der Reformierten, der Altgläubigen und derer, die nur die 4. Schlussrede
ablehnen. `bibelstellen_streit.tsv` fasst Lesarten zusammen; `voten` belegt sie.

## Karte

Daten: swisstopo, generalisierte Grenzen 2024, bezogen über `swiss-maps` 4.7.0 (BSD-3-Clause,
© Interactive Things). Ortskoordinaten: Suchdienst von geo.admin.ch, Orte ausserhalb der Schweiz von Hand.
