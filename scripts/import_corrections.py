#!/usr/bin/env python3
"""Bring the lines corrected on tei into the edition (#100, epic thodel/agentic_historian#929).

The correction page at https://tei.dh.unibe.ch/korrektur/ stores every save;
its export hands over, per page changed since the last run, the corrected
lines and — when the correction was made in a run's reading (Carbon offline …)
rather than the edition's — the whole corrected PAGE XML. This writes those
pages the way ``import_pagexml.py`` does (PAGE XML, transcription, line
coordinates, sync state) and remembers the export's cursor in
``data/disputation/corrections_state.json``, so a second run brings nothing new.

Two rules keep it from overwriting work it has not seen:

* **edition reading** — corrections are applied line by line, by line id, to the
  PAGE XML the repository holds *now*. A line whose text here is neither the
  text the corrector started from nor the corrected one changed in between
  (a Transkribus sync, another import); it is left alone and reported.
* **run reading** — the corrected PAGE XML replaces the page only where the
  edition has no text yet, or where the page came from this same reading
  before. Otherwise the page is reported and left alone.

    KORREKTUR_EXPORT_TOKEN=… python scripts/import_corrections.py
    python scripts/import_corrections.py --from-file export.json   # offline
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_pagexml import import_page  # noqa: E402
from sync_disputation_transkribus import (  # noqa: E402
    SYNC_STATE_FILENAME, load_sync_state, transcription_body, write_text)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "disputation"
STATE_FILE = "corrections_state.json"
DEFAULT_URL = "https://tei.dh.unibe.ch/korrektur/api/export"
VOLUME_RE = re.compile(r"^a_v_\d{4}_[a-z]+$")
PAGE_NS = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"


def line_texts(xml_text: str) -> dict[str, str]:
    """line id → the line's own TextEquiv (not its first Word's)."""
    out = {}
    for line in ET.fromstring(xml_text).iter():
        if not line.tag.endswith("}TextLine"):
            continue
        text = ""
        for child in line:
            if child.tag.endswith("}TextEquiv"):
                u = child.find("{*}Unicode")
                text = (u.text or "").strip() if u is not None else ""
        out[line.get("id")] = text
    return out


def set_lines(xml_text: str, texts: dict[str, str]) -> str:
    """The PAGE XML with these lines' text replaced; their Words go (they would contradict it)."""
    m = re.search(r'<(?:\w+:)?PcGts[^>]*\sxmlns="([^"]+)"', xml_text)
    ET.register_namespace("", m.group(1) if m else PAGE_NS)
    root = ET.fromstring(xml_text)
    for line in root.iter():
        if not line.tag.endswith("}TextLine") or line.get("id") not in texts:
            continue
        ns = line.tag[:-len("TextLine")]
        for child in list(line):
            if child.tag.endswith(("}Word", "}TextEquiv")):
                line.remove(child)
        equiv = ET.SubElement(line, f"{ns}TextEquiv")
        ET.SubElement(equiv, f"{ns}Unicode").text = texts[line.get("id")]
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def _write(variant_dir: Path, nr: int, xml_text: str, state: dict, reading: str) -> str:
    old = state["pages"].get(str(nr)) or {}
    with tempfile.NamedTemporaryFile("w", suffix=".xml", encoding="utf-8", delete=False) as fh:
        fh.write(xml_text)
    try:
        return import_page(variant_dir, {
            "page_nr": nr, "pagexml": fh.name, "ts_id": old.get("ts_id"),
            # a page someone already set DONE keeps it; a NEW one is now in progress
            "status": old.get("status") if old.get("status") not in (None, "NEW") else "IN_PROGRESS",
            "source": f"korrektur:{reading}"}, state)
    finally:
        os.unlink(fh.name)


def apply_page(entry: dict, data: Path = DATA) -> tuple[str, list[str]]:
    """Write one exported page; returns (what happened, conflicts)."""
    volume, nr, reading = str(entry["volume"]), int(entry["page"]), str(entry["reading"])
    variant_dir = data / volume
    label = f"{volume} p{nr} ({reading})"
    if not VOLUME_RE.match(volume) or not variant_dir.is_dir():
        return f"{label}: unknown volume", [f"{label}: unknown volume"]
    state = load_sync_state(variant_dir)
    xml_path = variant_dir / "pagexml" / f"page_{nr}.xml"
    conflicts: list[str] = []

    if reading == "edition":
        if not xml_path.exists():
            return f"{label}: no PAGE XML here", [f"{label}: no PAGE XML here"]
        current_xml = xml_path.read_text(encoding="utf-8")
        here = line_texts(current_xml)
        todo = {}
        for ln in entry.get("lines") or []:
            lid, old, new = ln["id"], ln["old"], ln["new"]
            if lid not in here:
                conflicts.append(f"{label} {lid}: line is gone")
            elif here[lid] == new:
                continue
            elif here[lid] == old:
                todo[lid] = new
            else:
                conflicts.append(f"{label} {lid}: changed in between (here «{here[lid]}», "
                                 f"corrected from «{old}» to «{new}»)")
        if not todo:
            return f"{label}: nothing to change", conflicts
        result = _write(variant_dir, nr, set_lines(current_xml, todo), state, reading)
    else:
        if not entry.get("pagexml"):
            return f"{label}: no PAGE XML in the export", [f"{label}: {entry.get('error', 'no PAGE XML')}"]
        t_path = variant_dir / "transcriptions" / f"page_{nr}.md"
        has_text = t_path.exists() and transcription_body(t_path.read_text(encoding="utf-8"))
        came_from = (state["pages"].get(str(nr)) or {}).get("source")
        if has_text and came_from != f"korrektur:{reading}":
            msg = f"{label}: the edition already has text from «{came_from}»; not replaced"
            return msg, [msg]
        result = _write(variant_dir, nr, entry["pagexml"], state, reading)
    write_text(variant_dir / SYNC_STATE_FILENAME,
               json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True))
    return f"{label}: {result}", conflicts


def fetch(url: str, token: str, since: int) -> dict:
    r = requests.get(url, params={"since": since}, timeout=60,
                     headers={"Authorization": f"Bearer {token}"})
    r.raise_for_status()
    return r.json()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default=os.environ.get("KORREKTUR_EXPORT_URL") or DEFAULT_URL)
    ap.add_argument("--from-file", type=Path, help="an export saved earlier, instead of fetching")
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--summary", type=Path, help="append a Markdown summary here")
    args = ap.parse_args(argv)

    state_path = args.data / STATE_FILE
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    since = int(state.get("last_id") or 0)
    if args.from_file:
        export = json.loads(args.from_file.read_text(encoding="utf-8"))
    else:
        token = os.environ.get("KORREKTUR_EXPORT_TOKEN", "")
        if not token:
            print("KORREKTUR_EXPORT_TOKEN is not set; nothing fetched.")
            return 0
        export = fetch(args.url, token, since)

    done, conflicts = [], []
    for entry in export.get("pages") or []:
        if int(entry.get("last_id") or 0) <= since:
            continue                       # already imported (an older export file)
        what, bad = apply_page(entry, args.data)
        done.append(what)
        conflicts.extend(bad)
        print(what)
    for c in conflicts:
        print(f"conflict: {c}")
    last = max(since, int(export.get("last_id") or 0))
    if last != since:
        state = {"last_id": last, "conflicts_last_run": conflicts}
        write_text(state_path, json.dumps(state, ensure_ascii=False, indent=2) + "\n")
    if args.summary:
        with args.summary.open("a", encoding="utf-8") as fh:
            fh.write("### Korrekturen von tei\n\n")
            fh.write(f"Seit #{since}: {len(done)} Seite(n), {len(conflicts)} Konflikt(e).\n\n")
            for line in done + [f"**Konflikt:** {c}" for c in conflicts]:
                fh.write(f"- {line}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
