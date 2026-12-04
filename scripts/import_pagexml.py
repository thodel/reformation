#!/usr/bin/env python3
"""Import PAGE XML versions made outside the Transkribus sync into the edition.

Transkribus was offline from 2.12.2026 (security incident), so
``sync_disputation_transkribus.py`` could not bring in the versions posted on
1.12. — Carbon readings and kraken segmentations made by agentic_historian.
This writes, for each page given, exactly what the sync writes: the PAGE XML,
the transcription Markdown, the line coordinates, and the sync-state entry
(md5 of the file, the Transkribus transcript id when known), so the next sync
from Transkribus recognises the page or replaces it with what Transkribus holds.

    python scripts/import_pagexml.py data/disputation/a_v_1444_cyro manifest.json

``manifest.json``: ``[{"page_nr": 16, "pagexml": "path/out.xml", "ts_id": 123,
"status": "IN_PROGRESS", "source": "…"}, …]``. A page whose new text is empty
while the edition has text is skipped, as the sync does.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sync_disputation_transkribus import (  # noqa: E402
    SYNC_STATE_FILENAME, load_sync_state, parse_pagexml, transcription_body, write_text)


def import_page(variant_dir: Path, entry: dict, state: dict) -> str:
    nr = int(entry["page_nr"])
    xml_text = Path(entry["pagexml"]).read_text(encoding="utf-8")
    width, height, lines = parse_pagexml(xml_text)
    md = "# Seite {0}\n\n{1}\n".format(nr, "\n".join(l["text"] for l in lines if l.get("text")))
    t_path = variant_dir / "transcriptions" / f"page_{nr}.md"
    if t_path.exists() and transcription_body(t_path.read_text(encoding="utf-8")) and not transcription_body(md):
        return "skipped: new version has no text"
    lc_path = variant_dir / "line_coords" / f"page_{nr}.json"
    old = json.loads(lc_path.read_text(encoding="utf-8")) if lc_path.exists() else {}
    image = dict(old.get("image") or {})
    image.update({"width": width, "height": height})
    image.setdefault("file", f"images/page_{nr}.jpg")
    write_text(variant_dir / "pagexml" / f"page_{nr}.xml", xml_text)
    write_text(t_path, md)
    write_text(lc_path, json.dumps({"page_nr": nr, "image": image, "lines": lines},
                                   ensure_ascii=False, indent=2))
    state["pages"][str(nr)] = {
        "md5": hashlib.md5(xml_text.encode("utf-8")).hexdigest(),
        "status": entry.get("status", "IN_PROGRESS"),
        "timestamp": None,
        "ts_id": entry.get("ts_id"),
        "source": entry.get("source", "import_pagexml"),
    }
    return f"{sum(1 for l in lines if l.get('text'))} line(s) with text"


def main(argv: list[str]) -> int:
    variant_dir, manifest = Path(argv[1]), json.loads(Path(argv[2]).read_text(encoding="utf-8"))
    state = load_sync_state(variant_dir)
    for entry in sorted(manifest, key=lambda e: int(e["page_nr"])):
        print(f"{variant_dir.name} p{entry['page_nr']}: {import_page(variant_dir, entry, state)}")
    write_text(variant_dir / SYNC_STATE_FILENAME,
               json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
