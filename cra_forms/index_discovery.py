"""Bilingual inventory from the CRA's forms-by-number index."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

from .fetch import fetch_html

INDEX_URLS = {
    "en": "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms.html",
    "fr": "https://www.canada.ca/fr/agence-revenu/services/formulaires-publications/formulaires.html",
}


class _FormIndexParser(HTMLParser):
    """Read data rows from the index's Number / Title / Last update table."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_table = False
        self.in_thead = False
        self.in_header_cell = False
        self.header_cells: list[str] = []
        self.header_text: list[str] = []
        self.is_index_table = False
        self.in_tbody = False
        self.in_row = False
        self.in_cell = False
        self.cells: list[dict[str, str | None]] = []
        self.rows: list[list[dict[str, str | None]]] = []
        self.cell_text: list[str] = []
        self.cell_href: str | None = None

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag == "table":
            self.in_table = True
            self.is_index_table = False
        elif self.in_table and tag == "thead":
            self.in_thead = True
            self.header_cells = []
        elif self.in_thead and tag == "th":
            self.in_header_cell = True
            self.header_text = []
        elif self.in_table and tag == "tbody":
            self.in_tbody = self.is_index_table
        elif self.in_tbody and tag == "tr":
            self.in_row = True
            self.cells = []
        elif self.in_row and tag == "td":
            self.in_cell = True
            self.cell_text = []
            self.cell_href = None
        elif self.in_cell and tag == "a":
            href = attributes.get("href")
            if href:
                self.cell_href = href

    def handle_data(self, data: str) -> None:
        if self.in_header_cell:
            self.header_text.append(data)
        elif self.in_cell:
            self.cell_text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "th" and self.in_header_cell:
            self.header_cells.append(" ".join("".join(self.header_text).split()).casefold())
            self.in_header_cell = False
        elif tag == "tr" and self.in_thead:
            self.is_index_table = self.header_cells in (
                ["number", "title", "last update"],
                ["numéro", "titre", "mise à jour"],
            )
        elif tag == "td" and self.in_cell:
            self.cells.append({
                "text": " ".join("".join(self.cell_text).split()),
                "href": self.cell_href,
            })
            self.in_cell = False
        elif tag == "tr" and self.in_row:
            if self.cells:
                self.rows.append(self.cells)
            self.in_row = False
        elif tag == "tbody":
            self.in_tbody = False
        elif tag == "thead":
            self.in_thead = False
        elif tag == "table":
            self.in_table = False


def _official_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and (host == "canada.ca" or host.endswith(".canada.ca"))


def extract_form_index(html: str, page_url: str, language: str) -> list[dict[str, str]]:
    """Extract normalized form-number rows without classifying applicability."""
    if language not in INDEX_URLS:
        raise ValueError("language must be en or fr")
    if page_url != INDEX_URLS[language]:
        raise ValueError("form index URL does not match the official language-specific CRA index")
    parser = _FormIndexParser()
    parser.feed(html)
    parser.close()
    if not parser.rows:
        raise ValueError("CRA form index has no table rows")

    rows: list[dict[str, str]] = []
    seen: set[str] = set()
    for cells in parser.rows:
        if len(cells) != 3:
            raise ValueError("CRA form index row does not have Number, Title, and Last update cells")
        form_id, title, updated = (str(cell["text"] or "").strip() for cell in cells)
        href = cells[0]["href"]
        if not form_id or not title or not updated or not href:
            raise ValueError("CRA form index row is missing its identifier, title, date, or landing page")
        if form_id in seen:
            raise ValueError(f"CRA form index contains duplicate identifier: {form_id}")
        seen.add(form_id)
        landing_url = urljoin(page_url, str(href))
        if not _official_url(landing_url):
            raise ValueError(f"CRA form index contains a non-CRA landing page: {landing_url}")
        try:
            date.fromisoformat(updated)
        except ValueError as exc:
            raise ValueError(f"CRA form index has an invalid update date for {form_id}") from exc
        if re.match(r"^(?:ARCHIVED|ARCHIV(?:É(?:E|ES|S)?|E))\b", title, re.IGNORECASE):
            status = "archived_candidate"
        elif re.match(r"^(?:CANCELLED|CANCELED|ANNULÉ(?:E|S)?|ANNULE(?:E|S)?)\b", title, re.IGNORECASE):
            status = "cancelled_candidate"
        else:
            status = "listed_candidate"
        rows.append({
            "form_id": form_id,
            "title": title,
            "landing_url": landing_url,
            "last_updated": updated,
            "listed_status": status,
        })
    return rows


def discover_cra_form_index(
    artifact_dir: Path | str,
    *,
    snapshot_manifest: dict[str, Any] | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Fetch or replay both CRA indexes and align rows by exact form identifier."""
    saved_sources = {
        item.get("language"): item
        for item in (snapshot_manifest or {}).get("sources", [])
        if isinstance(item, dict)
    }
    sources: list[dict[str, Any]] = []
    by_language: dict[str, dict[str, dict[str, str]]] = {}
    for language in ("en", "fr"):
        url = INDEX_URLS[language]
        saved = saved_sources.get(language)
        if saved:
            if saved.get("url") != url:
                raise ValueError(f"saved {language} index source URL does not match CRA's official index")
            path = Path(str(saved.get("artifact_path", "")))
            try:
                raw = path.read_bytes()
            except OSError as exc:
                raise ValueError(f"saved {language} CRA index snapshot is unavailable: {path}") from exc
            digest = hashlib.sha256(raw).hexdigest()
            if digest != saved.get("sha256"):
                raise ValueError(f"saved {language} CRA index snapshot hash mismatch")
            html = raw.decode("utf-8", errors="replace")
            acquired_at = saved.get("acquired_at")
        elif offline:
            raise ValueError(f"offline CRA index replay has no saved {language} source")
        else:
            path, digest = fetch_html(url, artifact_dir)
            raw = path.read_bytes()
            html = raw.decode("utf-8", errors="replace")
            acquired_at = date.today().isoformat()

        entries = extract_form_index(html, url, language)
        by_language[language] = {entry["form_id"]: entry for entry in entries}
        sources.append({
            "language": language,
            "url": url,
            "sha256": digest,
            "artifact_path": str(path),
            "byte_size": len(raw),
            "entry_count": len(entries),
            "acquired_at": acquired_at or datetime.now(timezone.utc).date().isoformat(),
        })

    en, fr = by_language["en"], by_language["fr"]
    identifiers = sorted(en.keys() | fr.keys())
    entries = []
    for form_id in identifiers:
        localized = {
            language: {key: value for key, value in by_language[language][form_id].items() if key != "form_id"}
            for language in ("en", "fr") if form_id in by_language[language]
        }
        entries.append({
            "form_id": form_id,
            "languages": localized,
            "alignment_status": "bilingual_identifier_match" if len(localized) == 2 else "language_entry_missing",
        })
    return {
        "contract_version": "1",
        "operation": "discover_cra_form_index",
        "status": "catalogued_review_required",
        "scope": "all_entries_in_the_bilingual_cra_forms_by_number_indexes",
        "sources": sources,
        "summary": {
            "entries_by_language": {"en": len(en), "fr": len(fr)},
            "unique_form_identifiers": len(identifiers),
            "bilingual_identifier_matches": sum(1 for item in entries if item["alignment_status"] == "bilingual_identifier_match"),
            "english_only_identifiers": sorted(en.keys() - fr.keys()),
            "french_only_identifiers": sorted(fr.keys() - en.keys()),
            "listed_status_by_language": {
                language: {
                    status: sum(entry["listed_status"] == status for entry in by_language[language].values())
                    for status in ("listed_candidate", "archived_candidate", "cancelled_candidate")
                }
                for language in ("en", "fr")
            },
        },
        "entries": entries,
    }
