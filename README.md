# Berner Reformation - Digitale Edition

Web-Prototyp fuer eine digitale Edition zur Berner Reformation (1528) mit Fokus auf **Predigten** und **Disputation**.
Die Anwendung kombiniert:
- IIIF-Faksimile (OpenSeadragon, seitenbasiert)
- Textspalte fuer Transkription (mit optionalem Named-Entity-Linking)
- Textspalte fuer moderne deutsche Uebersetzung aus lokalen Markdown-Dateien

## Aktueller Stand (28. August 2026)

Die Edition ist unter https://thodel.github.io/reformation/ publiziert und
wird nächtlich aus Transkribus aktualisiert (Sync + Vergleichs-Refresh, beide
seit dem 25. August täglich grün).

**Quellen** — zehn Zeugen der Disputation, alle blätterbar mit Faksimile,
Transkription und (für die Handschriften und den Druck vom März 1528)
maschineller Übersetzung ins heutige Deutsch:
- fünf Drucke, alle zur Laufzeit über IIIF von e-rara (nichts gespiegelt):
  Zürich, März 1528 (Froschauer; Basistext) · Zürich, April 1528 · Bern 1608
  (Le Preux, Exemplare UB Bern und ZB Zürich) · Bern 1701 (Hügenet)
- fünf Handschriften des Staatsarchivs Bern (A V 1443–1447: Hertwig, Cyro,
  Schöni, Rümlang, Schlussredaktion)
- dazu die Predigten: Zürich 1528 (Froschauer), zehn Predigten von acht
  Predigern, 224 Seiten, vollständig transkribiert und übersetzt (Faksimiles via IIIF)

**Vergleich** — der synoptische Vergleich auf drei Ebenen: Wort, Apparat und
**Abweichungen**. Alle 45 Paare werden als laufender Text Wort für Wort
verglichen, nicht mehr Seite gegen Seite; andere Schreibung zählt nicht als
Unterschied, Lücken der maschinellen Lesung (an einem dritten Druck erkannt)
zählen gar nicht. Die Schlussredaktion teilt so 97 % des Wortlauts mit dem Druck
vom März 1528, die vier Protokolle 89–90 %; das Kontrollpaar der beiden 1608er
Exemplare liegt bei 99,7 %. Verlauf je Seite, Stellen, Matrix und Heatmap rechnet
`scripts/build_verlauf.py`; die Urteile zu den Stellen des Drucks vom März 1528
gegen Schlussredaktion und spätere Drucke stehen in
[`data/segments/fassungen_befunde.tsv`](data/segments/fassungen_befunde.tsv)
(KI-gestützt gelesen, nicht am Bild geprüft). Die frühere Typologie
([docs/semantic-divergence.md](docs/semantic-divergence.md)) wird nicht mehr
angezeigt: Sie beruhte auf dem Vergleich Seite gegen Seite.

**Redaktionen** — `#/vergleich/redaktionen` zeigt, welchem Protokoll die
Schlussredaktion (A V 1447) an welcher Stelle folgt: Vorschlag für ein Stemma,
Verlauf über den ganzen Band, eigene Übersicht zur 4. Schlussrede und eine
Synopse aller 629 Voten in sechs Fassungen. Gerechnet von
`scripts/build_redaktionen.py`; von Hand gepflegt sind die Votenliste
(`data/segments/voten_schlussredaktion.tsv`) und die Belege
(`data/segments/redaktionen_befunde.json`).
Auf der Seite eines Votums leuchtet der Abschnitt unter dem Mauszeiger in allen
Fassungen auf; die Abschnitte bildet `scripts/passages.py`, die Anzeige
steht in `js/parallelstellen.js`.

**Erschliessung** — Personenregister mit HLS-Verknüpfung,
Bibelstellenerkennung, Konkordanz der Druckausgaben mit Segmenttiteln,
seitenweiser Nachweis (Institution, Signatur, Public Domain Mark) und der
Hinweis „maschinell erkannt, nicht ediert" bei jedem Zeugen. Alle Ansichten
sind über URL zitierfähig. Die Volltextsuche umfasst alle elf Quellen, gleicht
Schreibvarianten aus (u/v, i/j, Nasalstrich, ß/ss, nach denselben Regeln wie
`scripts/normalize_orthography.py`) und sucht auf Wunsch unscharf: eine
Levenshtein-Distanz bis 5, Stufe «auto» nach Wortlänge; unscharfe Treffer
beginnen am Wortanfang und sind blau markiert ([js/fuzzy_search.js](js/fuzzy_search.js)).

**Akten 1521–1532** — `#/akten` zeigt die Aktensammlung von Rudolf Steck und
Gustav Tobler (Bern 1918–1923, DOI 10.3931/e-rara-62212) in zeitlicher Folge:
Ratsbeschlüsse, Mandate, Briefe und Rechnungen im Volltext, mit Suche, Filter nach
Jahr und nach Stücken zur Disputation und mit dem Scan zu jedem Stück. Gelesen hat
Claude Sonnet 5.6, ohne Korrektur; Gliederung und Register stammen aus
[swiss-early-modern-reread](https://thodel.github.io/swiss-early-modern-reread/v/STECK_TOBLER/index.html).
Das Personenregister nennt die Aktennummern, wo beide Register dieselbe gesicherte
HLS-Nummer haben. Gebaut von `scripts/build_akten.py` nach `data/akten/`.

Zu jedem Jahr stehen davor die Kapitel der Berner-Chronik des Valerius Anshelm
(Bde. IV–VI, Bern 1893–1901, DOI 10.3931/e-rara-141812 bis -141814; gelesen von Claude
Opus 5.6, ohne Korrektur), Adresse z. B. `#/akten/anshelm-5-125`. Die Kapitel tragen nur
das Jahr. Die Personen sind über Anshelms gedrucktes Register verbunden: Die Einträge
sind von Hand zugeordnet, übernommen ist ein Kapitel nur, wenn der Name auf der
genannten Seite steht. Wo Steck/Tobler die Chronik zitieren, führen Links in beide
Richtungen (`data/register/akten_anshelm.tsv`, von Hand geprüft).

**Auswertungen** — unter Ressourcen: `#/ressourcen/unterschriften` zeigt auf einer
Karte, wer 1528 die zehn Schlussreden unterschrieb und wer nicht (278 Personen,
Akten Nr. 1465), und was die Akten danach von ihnen wissen;
`#/ressourcen/gespraech` zeigt Redeanteile, das Netz der Antworten und den
Vergleich, ob die Schlussredaktion eine Seite kürzte
(`scripts/build_analysen.py`); `#/ressourcen/bibelprofile` zeigt, aus welchen Büchern der
Bibel jeder Redner schöpfte und welche Kapitel beide Seiten beanspruchten
(`scripts/build_bibelprofile.py`). Daten und Grenzen: [data/analyse/README.md](data/analyse/README.md).

**Offen** ([Issues](https://github.com/thodel/reformation/issues)):
Übersetzungen der vier späteren Drucke, wöchentlicher
e-rara-Verfügbarkeitscheck (#62), Zitieren-Schaltfläche (#63), TEI-P5-Export
(#64, Epic), Entscheidungstabelle zur Normalisierung (#46).

## Projektstruktur

```text
reformation/
├── index.html
├── README.md
├── PROJEKTPLAN.md
├── scripts/
│   └── sync_disputation_transkribus.py
├── config/
│   └── disputation_transkribus.example.json
├── docs/
│   └── named-entity-linking.md
└── data/
    ├── predigten/
    │   ├── entities/
    │   │   └── named_entities.json
    │   ├── transcriptions/
    │   │   └── page_<n>.md
    │   └── translations/
    │       └── README.md
    └── disputation/
        ├── druck_1528/
        ├── a_v_1447_schlussredaktion/
        ├── a_v_1443_hertwig/
        ├── a_v_1444_cyro/
        ├── a_v_1445_schoeni/
        └── a_v_1446_ruemlang/
```

Wichtige Dateien:
- [`index.html`](index.html): komplette Frontend-Logik (HTML, CSS, JavaScript)
- [`scripts/sync_disputation_transkribus.py`](scripts/sync_disputation_transkribus.py): Sync von Bildern + PAGE XML + Zeilenkoordinaten aus Transkribus
- [`scripts/check_transkribus_credentials.py`](scripts/check_transkribus_credentials.py): Schneller Login-/Dokumentzugriffstest fuer Transkribus
- [`config/disputation_transkribus.example.json`](config/disputation_transkribus.example.json): Vorlage fuer Collection-/Document-IDs
- [`data/predigten/translations/`](data/predigten/translations): Uebersetzungen der Predigten
- [`data/predigten/predigten.tsv`](data/predigten/predigten.tsv): die zehn Predigten mit Person, Datum, Bibeltext und Seiten
- [`data/predigten/entities/named_entities.json`](data/predigten/entities/named_entities.json): Alias- und Link-Index fuer Entitaeten
- [`data/disputation/`](data/disputation): Variantenordner fuer die sechs Disputationsfassungen
- [`docs/named-entity-linking.md`](docs/named-entity-linking.md): Vorgehen fuer Vollabdeckung aller Entitaeten
- [`docs/disputation-transkribus-setup.md`](docs/disputation-transkribus-setup.md): Credential- und Sync-Setup fuer Transkribus
- [`PROJEKTPLAN.md`](PROJEKTPLAN.md): Projektplanung und Roadmap

## Lokale Ausfuehrung

Da Uebersetzungen via `fetch(...)` geladen werden, muss die Seite ueber einen lokalen Webserver laufen (nicht via `file://`).

1. Im Projektverzeichnis starten:

```bash
cd /Users/TH_1/Documents/Repo/reformation
python3 -m http.server 8000
```

2. Im Browser oeffnen:

```text
http://localhost:8000
```

Hinweis: Fuer OpenSeadragon und Manifest-Zugriff ist Internetzugang erforderlich (CDN + e-rara).

## Datenformate (Text)

Dateinamen:
- Uebersetzung: `data/predigten/translations/page_<nummer>.md`
- Transkription: `data/predigten/transcriptions/page_<nummer>.md`
- Disputation pro Variante analog:
  - `data/disputation/<variante>/translations/page_<nummer>.md`
  - `data/disputation/<variante>/transcriptions/page_<nummer>.md`
  - `data/disputation/<variante>/line_coords/page_<nummer>.json` (Zeilenkoordinaten)

Einfaches Markdown-Schema:
- Zeilen mit `# ` werden als Abschnittstitel dargestellt
- Alle anderen Zeilen werden als Fliesstext mit Zeilenumbruechen ausgegeben

Beispiel:

```md
# Seite 1

Kurzer Abschnittstitel

Lauftext der Uebersetzung...
```

## Technische Hinweise

- Die Konstante `PREDIGTEN_DEFAULT_TOTAL_PAGES` in [`index.html`](index.html) definiert den Fallback, bis die Seitenzahl aus dem Manifest geladen ist.
- Predigten nutzt `PREDIGTEN_MANIFEST_URL`, `PREDIGTEN_TRANSLATION_BASE_PATH`, `PREDIGTEN_TRANSCRIPTION_BASE_PATH`.
- Disputation wird ueber `DISPUTATION_VARIANTS` konfiguriert (Manifest + Datenpfade je Variante).
- Named-Entity-Linking nutzt pro Bereich eine `named_entities.json` (mit `label`, `aliases`, `url`).
- Bei Varianten ohne IIIF-Manifest laedt das Frontend `data/disputation/<variante>/viewer_manifest.json`.
- Fuer Disputationsseiten mit `pagexml` kann das Frontend Zeilenkoordinaten direkt aus PAGE XML ableiten, falls keine `line_coords`-Datei vorliegt.
- Repository-Validierung: `python3 scripts/validate_repo.py`

## Bekannte Einschraenkungen

- Im Digitalisat der Predigten fehlen zwei Seiten zwischen Bild 115 und 116 (Bl. H ij verso, H iij recto); der handschriftliche lateinische Eintrag auf den Seiten 213–215 ist nicht gelesen.
- Der Predigten-Bereich erwartet numerische Seiten (`page_1.md` bis `page_224.md`).
- Fuer Varianten ohne IIIF-Manifest ist ein vorheriger Transkribus-Sync notwendig.
- Keine Build-Pipeline, Tests oder Linting eingerichtet (statischer Prototyp).

## Transkribus-Sync (Disputation)

Details: [`docs/disputation-transkribus-setup.md`](docs/disputation-transkribus-setup.md)

Kurzfassung:
1. `pip install requests`
2. `cp config/disputation_transkribus.example.json config/disputation_transkribus.json`
3. IDs je Variante setzen (`collection_id`, `document_id`)
4. Auth setzen (`TRANSKRIBUS_ACCESS_TOKEN` oder `TRANSKRIBUS_USER` + `TRANSKRIBUS_PASSWORD`)
5. `python3 scripts/check_transkribus_credentials.py --collection-id 2313234 --document-id 13922579`
6. `python3 scripts/sync_disputation_transkribus.py --config config/disputation_transkribus.json --no-images`

## Quellen

- Predigten (DOI): [10.3931/e-rara-3026](https://doi.org/10.3931/e-rara-3026)
- Disputation (DOI): [10.3931/e-rara-47098](https://doi.org/10.3931/e-rara-47098)
- OpenSeadragon: [openseadragon.github.io](https://openseadragon.github.io/)

## Weiterentwicklung

Konzeptionelle und organisatorische Details stehen in [`PROJEKTPLAN.md`](PROJEKTPLAN.md).
