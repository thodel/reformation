# Register

| Datei | Entstehung |
|---|---|
| `persons.tsv` | Personen, gebündelt und mit dem HLS abgeglichen |
| `predigten_personen.tsv` | Personen des Predigtbands: Prediger und Genannte mit Seite und Beleg. **Von Hand pflegbar**; `python3 scripts/build_person_register.py --sermons-only` trägt sie in `persons.tsv` ein |
| `beteiligte.tsv` | Schreiber und Disputanten: Name, Rolle, Unterschrift. **Von Hand pflegbar**; derselbe Aufruf trägt die Schreiber und fehlende HLS-Nummern in `persons.tsv` ein |
| `personen_verweise.tsv` | Einträge derselben Person in den Rechtsquellen, im Bullinger-Briefwechsel und in «Vernetzte Vormoderne». **Von Hand pflegbar**. `grund` sagt, woran sie erkannt ist, `sicher` = `nein` heisst wahrscheinlich |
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

`vote_references.tsv` hält fest, wo in der Schlussredaktion ein Votum ausdrücklich auf ein anderes
verweist: `von`, `auf` (leer, wenn nicht bestimmbar, dann `ziel`), `art` (antwort, zustimmung, eigen,
erwaehnung), `sicher`, wörtlicher `beleg` und `was`. `print_margin_references.tsv` sind die gedruckten
Randverweise des Drucks vom 23. März 1528 («Sůch hieuor am 63. blatt»), Zahlen am Bild geprüft; Blatt n
ist Bild 2n+15 und 2n+16. Beide Tabellen werden von Hand gepflegt; `scripts/build_vote_references.py`
sucht die Belege im Text und schreibt `vote_references.json`. Die Nummern der Voten folgen
`data/segments/voten_schlussredaktion.tsv`: Kommt dort eine Zeile hinzu, verschieben sie sich.

Güte: Zwei von zwölf Stapeln wurden unabhängig ein zweites Mal gelesen. 269 von 277 Nennungen
stimmen in Buch und Kapitel überein; alle 220 Verse, die beide angeben, überlappen.

Die Regeln für `bible_refs.tsv` finden, an dieser Lesung gemessen, 64 % der Nennungen mit
Kapitelzahl; 94 % ihrer Funde stimmen.
