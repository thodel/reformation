# Bezüge zu anderen Editionen

| Datei | Inhalt | Entstehung |
|---|---|---|
| `rechtsquellen.tsv` | Stücke der Sammlung Schweizerischer Rechtsquellen (SSRQ), die die Disputation, ihre Schlussreden oder ihren Druck nennen oder ihre Beschlüsse unmittelbar umsetzen | **von Hand** |
| `reformationsmandat.tsv` | Artikel des Mandats vom 7. Februar 1528 und die Schlussreden, die sie umsetzen | **von Hand** |
| `parallelstellen.tsv` | Seiten unserer Fassungen, deren Text auch in den Eidgenössischen Abschieden (EA 4/1a Nr. 487, 503) oder in SSRQ BE I/6.1 Nr. 25a (Synodus) steht | `python3 scripts/build_parallelstellen.py` |

Angezeigt werden sie unter Ressourcen («Die Disputation im Recht»), an den Seiten und in der
Übersicht, durch `js/bezuege.js`.

## `rechtsquellen.tsv`

`seite` ist die gedruckte Seite des Zitats, bei Stücken ohne Zitat die des Eintrags. `url` führt zur
Lesefassung, `url_online` zur massgeblichen Edition der Rechtsquellenstiftung. Die Bände sind
urheberrechtlich geschützt, deshalb stehen hier nur kurze Zitate. Sie sind am Bild der gedruckten
Seite gelesen, nicht aus dem OCR-Text übernommen; `---` ist eine Auslassung des Herausgebers,
übergeschriebenes e ist als Umlaut wiedergegeben. `thesen` nennt die Schlussreden (`1-10`, `5,7`),
`hier` unsere Seiten (`fassung:seite`), `auch` eine weitere Edition (`Titel|Adresse`), `anklang` den
Wortlaut der 5. Schlussrede im Druck vom 23. März 1528, wo das Stück ihn aufnimmt.

Gesucht wurde über alle Bände nach «Disputation», «Disputatz», «Gespräch» und «Schlussreden».
Nicht aufgenommen sind Stücke zu anderen Disputationen (Solothurn, Glarus) und solche, die 1528 nur
als Jahr nennen. Auswahl, Erklärungen und die Zuordnung zu den Schlussreden stammen von einem
Sprachmodell; Fachleute haben sie nicht geprüft.

In Nr. 17b (BE I/6.1 S. 339) hat die Lesefassung «1603»; im gedruckten Band steht 1608. Gemeint ist der
Neudruck, der hier als `druck_1608_bern` und `druck_1608_zuerich` vorliegt.

## `parallelstellen.tsv`

`laeufe` zählt gemeinsame Folgen von fünf Wörtern in vereinheitlichter Schreibung, Seite gegen Seite.
Aufgenommen ist, was mindestens acht hat; darunter überwiegen Kanzleiformeln. Bei
EA Nr. 487 erscheinen auch Seiten, auf denen eine einzelne Schlussrede später wiederholt wird.
