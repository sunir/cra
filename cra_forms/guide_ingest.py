"""Extract source-linked field guidance from official CRA guide HTML."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from .ingest import _initialize

_HEADING_TAGS = {f"h{level}": level for level in range(1, 7)}
_BLOCK_TAGS = {"p", "li", "td", "th", "dt", "dd", "blockquote"}
_IGNORED_TAGS = {"script", "style", "noscript", "svg"}
_LINE_NUMBER = re.compile(r"\b\d{3,5}\b")


class _GuideSectionParser(HTMLParser):
    """Capture one heading-scoped section without evaluating page scripts."""

    def __init__(
        self, target_heading: str | None = None, target_level: int = 4,
        stop_at_next_heading: bool = False,
    ) -> None:
        super().__init__(convert_charrefs=True)
        self.target_heading = target_heading
        self.target_level = target_level
        self.stop_at_next_heading = stop_at_next_heading
        self.page_title: str | None = None
        self.section_heading: str | None = None
        self.section_text: str | None = None
        self.line_numbers: list[str] = []
        self._ignored_depth = 0
        self._heading_level: int | None = None
        self._heading_parts: list[str] = []
        self._capture_level: int | None = None
        self._capturing = False
        self._block_depth = 0
        self._block_parts: list[str] = []
        self._blocks: list[str] = []
        self._lower_heading_parts: list[str] | None = None

    def _flush_block(self) -> None:
        text = " ".join(" ".join(self._block_parts).split())
        text = re.sub(r"\s+([,.;:!?%)])", r"\1", text)
        text = re.sub(r"([(])\s+", r"\1", text)
        if text:
            self._blocks.append(text)
        self._block_parts.clear()

    @staticmethod
    def _is_line_060_section(heading: str, level: int) -> bool:
        normalized = " ".join(heading.split()).casefold()
        if level != 4 or "060" not in normalized or "061" not in normalized:
            return False
        return any(word in normalized for word in ("start", "début"))

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _IGNORED_TAGS:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag in _HEADING_TAGS:
            level = _HEADING_TAGS[tag]
            if self._capturing and self._capture_level is not None and (
                level <= self._capture_level
                or (self.stop_at_next_heading and level > self._capture_level)
            ):
                self._flush_block()
                self._capturing = False
            self._heading_level = level
            self._heading_parts = []
            self._lower_heading_parts = [] if self._capturing else None
        elif self._capturing and tag in _BLOCK_TAGS and self._block_depth == 0:
            self._block_parts = []
            self._block_depth = 1
        elif self._capturing and self._block_depth:
            self._block_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORED_TAGS and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if tag in _HEADING_TAGS and self._heading_level == _HEADING_TAGS[tag]:
            heading = " ".join(" ".join(self._heading_parts).split())
            level = self._heading_level
            self._heading_level = None
            if level == 1 and self.page_title is None:
                self.page_title = heading
            is_target = (
                level == self.target_level
                and " ".join(heading.split()).casefold() == self.target_heading.casefold()
                if self.target_heading is not None
                else self._is_line_060_section(heading, level)
            )
            if is_target:
                if self.target_heading is None:
                    prefix = re.split(r"[–—-]", heading, maxsplit=1)[0]
                    self.line_numbers = list(dict.fromkeys(_LINE_NUMBER.findall(prefix)))
                self.section_heading = heading
                self._capture_level = level
                self._capturing = True
                self._blocks = []
                self._block_parts = []
                self._block_depth = 0
                return
            if (self._lower_heading_parts is not None and level > (self._capture_level or 0)
                    and not self.stop_at_next_heading):
                lower_heading = heading
                if lower_heading:
                    self._flush_block()
                    self._blocks.append(f"[{lower_heading}]")
                self._lower_heading_parts = None
        elif self._capturing and self._block_depth:
            self._block_depth -= 1
            if self._block_depth == 0:
                self._flush_block()

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        if self._heading_level is not None:
            self._heading_parts.append(data)
        elif self._capturing and self._block_depth:
            self._block_parts.append(data)
        elif self._lower_heading_parts is not None:
            self._lower_heading_parts.append(data)

    def result(self) -> dict[str, Any]:
        self._flush_block()
        if not self.section_heading:
            raise ValueError("official guide page has no requested heading-scoped section")
        text = "\n\n".join(self._blocks).strip()
        if not text:
            raise ValueError("recognized guide section contains no text")
        return {
            "page_title": self.page_title,
            "heading": self.section_heading,
            "section_text": text,
            "printed_identifiers": self.line_numbers,
        }


class _Line12900Parser(HTMLParser):
    """Find CRA's explicit box-to-line instruction in the line 12900 guide."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._ignored = 0
        self._parts: list[str] = []
        self._blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _IGNORED_TAGS:
            self._ignored += 1
        elif not self._ignored and tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORED_TAGS and self._ignored:
            self._ignored -= 1
        elif not self._ignored and tag in _BLOCK_TAGS:
            text = " ".join(" ".join("".join(self._parts).split()).split())
            if text:
                self._blocks.append(text)
            self._parts.clear()

    def handle_data(self, data: str) -> None:
        if not self._ignored:
            self._parts.append(data)

    def result(self, language: str) -> dict[str, Any]:
        blocks = [" ".join(block.split()) for block in self._blocks]
        if language == "en":
            index = next((i for i, b in enumerate(blocks) if "12900" in b and "boxes 16, 18, 28, and 34" in b.casefold()), None)
            heading = "Line 12900 – Registered retirement savings plan (RRSP) income"
            condition_prefixes = ("also include the amounts",)
        else:
            index = next((i for i, b in enumerate(blocks) if "12900" in b and "case 16, 18, 28 et 34" in b.casefold()), None)
            heading = "Ligne 12900 – Revenus d'un régime enregistré d'épargne-retraite (REER)"
            condition_prefixes = ("incluez aussi les montants",)
        if index is None:
            raise ValueError("official line 12900 guide has no recognized T4RSP box instruction")
        selected = [blocks[index]]
        if index + 1 < len(blocks) and blocks[index + 1].casefold().startswith(condition_prefixes):
            selected.append(blocks[index + 1])
        match = " ".join(selected)
        return {"page_title": heading, "heading": heading, "section_text": match,
                "printed_identifiers": ["12900", "16", "18", "28", "34"]}


class _GifiAppendixParser(HTMLParser):
    """Extract code/name rows only from Appendix A tables."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_appendix = False
        self.finished = False
        self.heading_level: int | None = None
        self.heading_parts: list[str] = []
        self.in_table = False
        self.in_caption = False
        self.in_cell = False
        self.cell_parts: list[str] = []
        self.row_cells: list[str] = []
        self.caption_parts: list[str] = []
        self.caption = ""
        self.entries: list[dict[str, str]] = []
        self.section_text: list[str] = []
        self.in_dt = False
        self.in_dd = False
        self.dt_parts: list[str] = []
        self.dd_parts: list[str] = []
        self.dt_code: str | None = None
        self.dt_description: str | None = None
        self._ignored_depth = 0

    @staticmethod
    def _clean_lines(parts: list[str]) -> list[str]:
        return [" ".join(line.split()) for line in "".join(parts).splitlines() if " ".join(line.split())]

    @staticmethod
    def _section_key(caption: str) -> str:
        value = " ".join(caption.casefold().split())
        if "capitaux propres" in value and "sociétés de personnes" in value:
            return "partners_capital"
        for phrase, key in (
            ("current assets", "current_assets"),
            ("capital assets", "capital_assets"),
            ("long-term assets", "long_term_assets"),
            ("current liabilities", "current_liabilities"),
            ("long-term liabilities", "long_term_liabilities"),
            ("shareholder equity", "equity"),
            ("retained earnings", "retained_earnings"),
            ("revenue", "revenue"),
            ("cost of sales", "cost_of_sales"),
            ("expenses", "expenses"),
            ("farming", "farming"),
            ("extraordinary", "extraordinary"),
            ("income taxes", "income_taxes"),
            ("other comprehensive income", "other_comprehensive_income"),
            ("codes for equity", "equity"),
            ("codes for capital", "partners_capital"),
            ("codes for retained earnings", "retained_earnings"),
            ("frais d'exploitation", "expenses"),
            ("éléments extraordinaires", "extraordinary"),
            ("impôts sur le revenu", "income_taxes"),
            ("autres éléments du résultat étendu", "other_comprehensive_income"),
            ("actif à court terme", "current_assets"),
            ("immobilisations", "capital_assets"),
            ("actif à long terme", "long_term_assets"),
            ("passif à court terme", "current_liabilities"),
            ("passif à long terme", "long_term_liabilities"),
            ("capitaux propres", "equity"),
            ("bénéfices non répartis", "retained_earnings"),
            ("capital des associés", "partners_capital"),
            ("revenus", "revenue"),
            ("dépenses", "expenses"),
            ("coût des ventes", "cost_of_sales"),
        ):
            if phrase in value:
                return key
        return re.sub(r"[^a-z0-9]+", "_", value).strip("_") or "unclassified"

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in _IGNORED_TAGS:
            self._ignored_depth += 1
            return
        if self._ignored_depth or self.finished:
            return
        if tag in _HEADING_TAGS:
            self.heading_level = _HEADING_TAGS[tag]
            self.heading_parts = []
        elif self.in_appendix and tag == "table":
            self.in_table = True
            self.caption = ""
        elif self.in_table and tag == "caption":
            self.in_caption = True
            self.caption_parts = []
        elif self.in_table and tag == "tr":
            self.row_cells = []
        elif self.in_table and tag in {"td", "th"}:
            self.in_cell = True
            self.cell_parts = []
        elif self.in_cell and tag in {"br", "p", "li"}:
            self.cell_parts.append("\n")
        elif self.in_appendix and not self.in_table and tag == "dt":
            self.in_dt = True
            self.dt_parts = []
        elif self.in_appendix and not self.in_table and tag == "dd":
            self.in_dd = True
            self.dd_parts = []

    def handle_endtag(self, tag: str) -> None:
        if tag in _IGNORED_TAGS and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth or self.finished:
            return
        if tag in _HEADING_TAGS and self.heading_level == _HEADING_TAGS[tag]:
            heading = " ".join(" ".join(self.heading_parts).split()).casefold()
            level = self.heading_level
            self.heading_level = None
            if level == 2 and (heading.startswith("appendix b") or heading.startswith("annexe b")):
                self.finished = True
            elif level == 2 and (heading.startswith("appendix a") or heading.startswith("annexe a")):
                self.in_appendix = True
            elif self.in_appendix and level == 2:
                self.finished = True
        elif self.in_table and tag == "caption":
            self.caption = " ".join(" ".join(self.caption_parts).split())
            self.in_caption = False
        elif self.in_table and tag in {"td", "th"} and self.in_cell:
            self.row_cells.append("\n".join(self._clean_lines(self.cell_parts)))
            self.in_cell = False
        elif self.in_table and tag == "tr":
            if len(self.row_cells) >= 2:
                code_match = re.match(r"\s*(\*?)(\d{4})(?!\d)", self.row_cells[0])
                if code_match:
                    code = code_match.group(2)
                    description_lines = [line for line in self.row_cells[1].splitlines() if line.strip()]
                    if description_lines:
                        description = description_lines[0].strip()
                        detail = "\n".join(line.strip() for line in description_lines[1:]).strip()
                        self.entries.append({
                            "gifi_code": code,
                            "description": description,
                            "detail_text": detail,
                            "section_key": self._section_key(self.caption),
                            "required_marker": bool(code_match.group(1)),
                        })
                        self.section_text.append(f"{code} — {description}" + (f"\n{detail}" if detail else ""))
        elif self.in_table and tag == "table":
            self.in_table = False
            self.in_cell = False
        elif tag == "dt" and self.in_dt:
            raw = " ".join(" ".join(self.dt_parts).split())
            match = re.match(r"(\d{4})\s*[–—-]\s*(.+)", raw)
            self.dt_code = match.group(1) if match else None
            self.dt_description = match.group(2).strip() if match else None
            self.in_dt = False
        elif tag == "dd" and self.in_dd:
            detail = " ".join(" ".join(self.dd_parts).split())
            if self.dt_code and self.dt_description:
                self.entries.append({
                    "gifi_code": self.dt_code,
                    "description": self.dt_description,
                    "detail_text": detail,
                    "section_key": "income_statement_metadata",
                    "required_marker": False,
                })
                self.section_text.append(f"{self.dt_code} — {self.dt_description}" + (f"\n{detail}" if detail else ""))
            self.dt_code = None
            self.dt_description = None
            self.in_dd = False

    def handle_data(self, data: str) -> None:
        if self._ignored_depth or self.finished:
            return
        if self.heading_level is not None:
            self.heading_parts.append(data)
        elif self.in_caption:
            self.caption_parts.append(data)
        elif self.in_cell:
            self.cell_parts.append(data)
        elif self.in_dt:
            self.dt_parts.append(data)
        elif self.in_dd:
            self.dd_parts.append(data)


def extract_gifi_appendix_a(html: str) -> dict[str, Any]:
    """Extract the official complete GIFI item list from Appendix A tables."""
    parser = _GifiAppendixParser()
    parser.feed(html)
    parser.close()
    if not parser.in_appendix and not parser.entries:
        raise ValueError("official RC4088 HTML has no Appendix A code tables")
    by_code: dict[str, list[dict[str, str]]] = {}
    for item in parser.entries:
        by_code.setdefault(item["gifi_code"], []).append(item)
    entries = []
    for code, rows in by_code.items():
        descriptions = {row["description"] for row in rows}
        if len(descriptions) != 1:
            raise ValueError(f"RC4088 Appendix A gives conflicting names for GIFI {code}")
        section_keys = list(dict.fromkeys(row["section_key"] for row in rows))
        details = list(dict.fromkeys(row["detail_text"] for row in rows if row["detail_text"]))
        entries.append({
            "gifi_code": code,
            "description": rows[0]["description"],
            "detail_text": "\n\n".join(details),
            "section_key": section_keys[0],
            "section_keys": section_keys,
            "required_by_guide": any(row["required_marker"] for row in rows),
        })
    if len(entries) < 500:
        raise ValueError(f"RC4088 Appendix A extraction is incomplete ({len(entries)} unique codes)")
    return {
        "heading": "Appendix A – Complete listing of GIFI items",
        "entries": entries,
        "section_text": "\n\n".join(parser.section_text),
        "printed_identifiers": [item["gifi_code"] for item in entries],
    }


def extract_line_060_guide_section(html: str) -> dict[str, Any]:
    parser = _GuideSectionParser()
    parser.feed(html)
    parser.close()
    return parser.result()


def extract_gifi_validity_section(html: str, language: str) -> dict[str, Any]:
    """Extract the official bilingual GIFI validity-check section verbatim."""
    headings = {
        "en": "Validity check items",
        "fr": "Contrôle de validité des postes",
    }
    if language not in headings:
        raise ValueError("GIFI guide language must be 'en' or 'fr'")
    parser = _GuideSectionParser(target_heading=headings[language], target_level=3)
    parser.feed(html)
    parser.close()
    result = parser.result()
    result["printed_identifiers"] = list(dict.fromkeys(
        re.findall(r"\b(?:Item|Poste)\s+(\d{4})\b", result["section_text"], re.IGNORECASE)
    ))
    return result


def extract_gifi_reporting_dollars_section(html: str, language: str) -> dict[str, Any]:
    """Extract CRA's localized rule for reporting GIFI amounts in dollars."""
    headings = {"en": "Reporting in dollars", "fr": "Inscription en dollars"}
    if language not in headings:
        raise ValueError("GIFI guide language must be 'en' or 'fr'")
    parser = _GuideSectionParser(target_heading=headings[language], target_level=3)
    parser.feed(html)
    parser.close()
    result = parser.result()
    result["printed_identifiers"] = list(dict.fromkeys(
        re.findall(r"\b(?:item|poste)\s+(\d{4})\b", result["section_text"], re.IGNORECASE)
    ))
    return result


def extract_t3_dividends_section(html: str, language: str) -> dict[str, Any]:
    """Extract CRA's localized T3 dividend box instructions for individuals."""
    headings = {
        "en": "Boxes 23, 49, 32, 50, 39, and 51 – Dividends from Canadian corporations",
        "fr": "Cases 23, 49, 32, 50, 39 et 51 – Dividendes de sociétés canadiennes",
    }
    if language not in headings:
        raise ValueError("T3 guide language must be 'en' or 'fr'")
    parser = _GuideSectionParser(target_heading=headings[language], target_level=2)
    parser.feed(html)
    parser.close()
    result = parser.result()
    result["printed_identifiers"] = list(dict.fromkeys(
        re.findall(r"\b\d+\b", result["heading"])
    ))
    return result


def ingest_guide_html(
    database_path: Path | str,
    manifest: dict[str, Any],
    guide_source: dict[str, Any],
    html_path: Path | str,
) -> dict[str, Any]:
    """Store a pinned guide snapshot, its section, and candidate line links."""
    path = Path(html_path)
    body = path.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    expected = guide_source.get("sha256")
    if expected and digest != expected:
        raise ValueError("guide HTML SHA-256 does not match manifest")
    if not body.lstrip(b"\xef\xbb\xbf\t\r\n ").lower().startswith((b"<!doctype html", b"<html")):
        raise ValueError("guide source is not an HTML page")
    language = guide_source.get("language")
    if language not in {"en", "fr"} or manifest.get("language") != language:
        raise ValueError("guide language must match the selected form manifest")
    guide_form_id = guide_source.get("form_id", "T4012")
    section_key = guide_source.get("section_key")
    if guide_form_id == "T4012":
        if section_key is not None:
            raise ValueError("T4012 section_key is not supported by this extractor")
        parsed = extract_line_060_guide_section(body.decode("utf-8", errors="replace"))
    elif guide_form_id == "RC4088" and section_key == "gifi_validity_check":
        parsed = extract_gifi_validity_section(body.decode("utf-8", errors="replace"), language)
    elif guide_form_id == "RC4088" and section_key == "gifi_reporting_in_dollars":
        parsed = extract_gifi_reporting_dollars_section(body.decode("utf-8", errors="replace"), language)
    elif guide_form_id == "RC4088" and section_key == "gifi_appendix_a":
        parsed = extract_gifi_appendix_a(body.decode("utf-8", errors="replace"))
    elif guide_form_id == "T1-LINE-12900" and section_key == "t4rsp_boxes_to_line":
        parser = _Line12900Parser()
        parser.feed(body.decode("utf-8", errors="replace"))
        parsed = parser.result(language)
    elif guide_form_id == "T1-LINE-11900" and section_key == "t4e_box14_to_line11900":
        heading = {"en": "Completing your tax return", "fr": "Remplir votre déclaration de revenus"}[language]
        parser = _GuideSectionParser(target_heading=heading, target_level=2)
        parser.feed(body.decode("utf-8", errors="replace"))
        parsed = parser.result()
        parsed["printed_identifiers"] = ["11900", "14", "18"]
    elif guide_form_id == "T1-LINE-43700" and section_key == "t4e_box22_to_line43700":
        heading = {
            "en": "Line 43700 – Total income tax deducted",
            "fr": "Ligne 43700 – Impôt total retenu",
        }[language]
        parser = _GuideSectionParser(
            target_heading=heading, target_level=1, stop_at_next_heading=True,
        )
        parser.feed(body.decode("utf-8", errors="replace"))
        parsed = parser.result()
        parsed["printed_identifiers"] = ["43700", "22"]
    elif guide_form_id == "T3" and section_key == "t3_dividends_to_t1":
        parsed = extract_t3_dividends_section(body.decode("utf-8", errors="replace"), language)
    else:
        raise ValueError("guide source must select a supported T4012 or RC4088 section")
    guide_edition = guide_source.get("edition")
    if not isinstance(guide_edition, str) or not guide_edition:
        raise ValueError("guide source requires an edition")
    source_id = f"{guide_form_id}:{guide_edition}:{language}:{digest}"
    db_path = Path(database_path)
    if not db_path.is_file():
        raise ValueError("ingest the linked form PDF before ingesting its guide")

    with sqlite3.connect(db_path) as db:
        db.execute("PRAGMA foreign_keys = ON")
        _initialize(db)
        selected_edition = db.execute(
            "SELECT 1 FROM editions WHERE edition_id=? AND form_id=?",
            (manifest["edition"], manifest["form_id"]),
        ).fetchone()
        if selected_edition is None:
            raise ValueError("guide consumer form edition is not present in the catalog")
        title = parsed.get("page_title") or guide_source.get("title") or f"{guide_form_id} {guide_edition} guide section"
        db.execute(
            "INSERT INTO guide_sources(guide_source_id, consumer_form_id, consumer_edition_id, "
            "guide_form_id, guide_edition, language, title, landing_url, source_url, sha256, "
            "byte_size, media_type, storage_path, acquired_at, extraction_status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(guide_source_id) DO UPDATE SET title=excluded.title, "
            "storage_path=excluded.storage_path, acquired_at=excluded.acquired_at, "
            "extraction_status=excluded.extraction_status",
            (source_id, manifest["form_id"], manifest["edition"], guide_form_id,
             guide_edition, language, title, guide_source["landing_url"],
             guide_source["source_url"], digest, len(body), "text/html",
             guide_source.get("artifact_path", str(path)), guide_source.get("acquired_at"),
             "section_extracted_review_required"),
        )
        is_rule_section = (
            guide_form_id == "RC4088" and section_key in {
                "gifi_validity_check", "gifi_reporting_in_dollars",
            }
        ) or (guide_form_id == "T1-LINE-12900" and section_key == "t4rsp_boxes_to_line") \
            or (guide_form_id == "T1-LINE-11900" and section_key == "t4e_box14_to_line11900") \
            or (guide_form_id == "T1-LINE-43700" and section_key == "t4e_box22_to_line43700") \
            or (guide_form_id == "T3" and section_key == "t3_dividends_to_t1")
        if is_rule_section:
            rule_kind = ({
                "gifi_validity_check": "gifi_validity_check_items",
                "gifi_reporting_in_dollars": "gifi_reporting_in_dollars",
                "t4e_box14_to_line11900": "t4e_box14_to_line11900",
                "t4e_box22_to_line43700": "t4e_box22_to_line43700",
            }.get(section_key) or ("t3_dividend_boxes_to_t1_lines" if guide_form_id == "T3"
                                   else ("t4rsp_boxes_to_line_12900" if guide_form_id == "T1-LINE-12900"
                                         else "t1_written_guide_rule")))
            rule_id = f"rule:{manifest['form_id']}:{manifest['edition']}:{rule_kind}"
            db.execute(
                "INSERT INTO rules(rule_id, form_id, edition_id, rule_kind, logic_status, extraction_method) "
                "VALUES (?, ?, ?, ?, 'written_only', ?) "
                "ON CONFLICT(rule_id) DO UPDATE SET extraction_method=excluded.extraction_method",
                (rule_id, manifest["form_id"], manifest["edition"], rule_kind,
                ({
                    "T3": "cra-t3-individual-dividend-box-instructions-v1",
                    "T1-LINE-12900": "cra-t1-line-12900-t4rsp-box-instruction-v1",
                    "T1-LINE-11900": "cra-t1-line-11900-t4e-box14-instruction-v1",
                    "T1-LINE-43700": "cra-t1-line-43700-t4e-box22-reference-v1",
                }.get(guide_form_id, "cra-rc4088-heading-section-v1"))),
            )
        section_index = {
            "gifi_validity_check": 0,
            "gifi_reporting_in_dollars": 1,
            "gifi_appendix_a": 2,
        }.get(section_key, 0)
        db.execute(
            "DELETE FROM guide_section_field_targets WHERE guide_source_id=? AND section_index=?",
            (source_id, section_index),
        )
        db.execute(
            "DELETE FROM gifi_code_guide_localizations WHERE guide_source_id=? AND section_index=?",
            (source_id, section_index),
        )
        db.execute(
            "DELETE FROM guide_sections WHERE guide_source_id=? AND section_index=?",
            (source_id, section_index),
        )
        db.execute(
            "INSERT INTO guide_sections(guide_source_id, section_index, heading, section_text, "
            "printed_identifiers_json, extraction_method, review_status) "
            "VALUES (?, ?, ?, ?, ?, ?, 'source_text_candidate')",
            (source_id, section_index, parsed["heading"], parsed["section_text"],
             json.dumps(parsed["printed_identifiers"], ensure_ascii=False),
             "cra-rc4088-heading-section-v1" if guide_form_id == "RC4088"
             else ("cra-t1-line-12900-t4rsp-box-instruction-v1"
                   if guide_form_id == "T1-LINE-12900"
                   else "cra-guide-heading-section-and-line-number-v1")),
        )
        if is_rule_section:
            db.execute(
                "INSERT INTO rule_localizations(rule_id, language, sha256, rule_text, "
                "condition_text, localization_status, guide_source_id) "
                "VALUES (?, ?, ?, ?, NULL, 'source_text_candidate', ?) "
                "ON CONFLICT(rule_id, language, sha256) DO UPDATE SET "
                "rule_text=excluded.rule_text, localization_status=excluded.localization_status, "
                "guide_source_id=excluded.guide_source_id",
                (rule_id, language, manifest["sha256"], parsed["section_text"], source_id),
            )
            if guide_form_id != "T3":
                db.execute(
                    "INSERT INTO rule_targets(rule_id, target_form_id, target_form_id_candidate, "
                    "relationship, resolution_status) VALUES (?, ?, ?, ?, 'catalogued') "
                    "ON CONFLICT(rule_id, target_form_id_candidate) DO UPDATE SET "
                    "target_form_id=excluded.target_form_id, resolution_status=excluded.resolution_status",
                    (rule_id, manifest["form_id"], manifest["form_id"],
                     "guide_rule_for_return_line" if guide_form_id.startswith("T1-LINE-") else "guide_rule_for_schedule"),
                )
            if guide_form_id == "T3" and section_key == "t3_dividends_to_t1":
                db.execute(
                    "DELETE FROM rule_field_inputs WHERE rule_id=? AND source_sha256=?",
                    (rule_id, manifest["sha256"]),
                )
                db.execute(
                    "DELETE FROM rule_field_targets WHERE rule_id=? AND target_sha256 IN ("
                    "SELECT a.sha256 FROM artifacts a JOIN editions e USING(edition_id) "
                    "JOIN forms f USING(form_id) "
                    "WHERE f.family='T1' AND f.role='return' AND a.language=?)",
                    (rule_id, language),
                )
                for target, relationship, boxes in (
                    ("T1:line:12000", "routes_boxes_32_and_50_to_line_12000", ("32", "50")),
                    ("T1:line:40425", "routes_boxes_39_and_51_to_line_40425", ("39", "51")),
                ):
                    db.execute(
                        "INSERT INTO rule_targets(rule_id, target_form_id, target_form_id_candidate, "
                        "relationship, resolution_status) VALUES (?, NULL, ?, ?, 'candidate_by_guide_line') "
                        "ON CONFLICT(rule_id, target_form_id_candidate) DO UPDATE SET "
                        "target_form_id=excluded.target_form_id, relationship=excluded.relationship, "
                        "resolution_status=excluded.resolution_status",
                        (rule_id, target, relationship),
                    )
                    output_line = target.rsplit(":", 1)[1]
                    output_rows = db.execute(
                        "SELECT s.field_id, b.sha256, b.template_path "
                        "FROM semantic_fields s JOIN forms f USING(form_id) "
                        "JOIN field_bindings b USING(field_id) "
                        "JOIN artifacts a ON a.sha256=b.sha256 "
                        "WHERE f.family='T1' AND f.role='return' AND a.language=? "
                        "AND s.identifier_kind='line' AND s.printed_identifier=? "
                        "ORDER BY b.sha256, b.template_path",
                        (language, output_line),
                    ).fetchall()
                    for output_field_id, output_sha256, output_path in output_rows:
                        db.execute(
                            "INSERT INTO rule_field_targets(rule_id, field_id, target_sha256, "
                            "target_template_path, identifier_kind, printed_identifier, relationship) "
                            "VALUES (?, ?, ?, ?, 'line', ?, ?) "
                            "ON CONFLICT(rule_id, target_sha256, target_template_path, field_id) DO UPDATE SET "
                            "relationship=excluded.relationship",
                            (rule_id, output_field_id, output_sha256, output_path, output_line, relationship),
                        )
                    for box in boxes:
                        field_rows = db.execute(
                            "SELECT s.field_id, b.template_path FROM semantic_fields s "
                            "JOIN field_bindings b USING(field_id) WHERE s.form_id='T3' "
                            "AND s.edition_id=? AND s.identifier_kind='box' "
                            "AND s.printed_identifier=? AND b.sha256=?",
                            (manifest["edition"], box, manifest["sha256"]),
                        ).fetchall()
                        if len(field_rows) != 1:
                            raise ValueError(f"expected one bound T3 box {box} source")
                        field_id, template_path = field_rows[0]
                        db.execute(
                            "INSERT INTO rule_field_inputs(rule_id, field_id, source_sha256, "
                            "source_template_path, identifier_kind, printed_identifier, relationship) "
                            "VALUES (?, ?, ?, ?, 'box', ?, ?) "
                            "ON CONFLICT(rule_id, source_sha256, source_template_path) DO UPDATE SET "
                            "field_id=excluded.field_id, relationship=excluded.relationship",
                            (rule_id, field_id, manifest["sha256"], template_path, box, relationship),
                        )
            if section_key == "t4rsp_boxes_to_line":
                db.execute(
                    "INSERT INTO rule_targets(rule_id, target_form_id, target_form_id_candidate, "
                    "relationship, resolution_status) VALUES (?, ?, 'T4RSP', 'aggregate_boxes_into_line', 'catalogued') "
                    "ON CONFLICT(rule_id, target_form_id_candidate) DO UPDATE SET "
                    "target_form_id=excluded.target_form_id, relationship=excluded.relationship, "
                    "resolution_status=excluded.resolution_status",
                    (rule_id, "T4RSP"),
                )
                field_rows = db.execute(
                    "SELECT s.field_id, b.template_path, s.printed_identifier "
                    "FROM semantic_fields s JOIN field_bindings b USING(field_id) "
                    "WHERE s.form_id=? AND s.edition_id=? AND s.identifier_kind='line' "
                    "AND s.printed_identifier='12900' AND b.sha256=? "
                    "AND b.binding_status='candidate_acroform_only' ORDER BY b.template_path",
                    (manifest["form_id"], manifest["edition"], manifest["sha256"]),
                ).fetchall()
                if len(field_rows) != 1:
                    raise ValueError("expected one bound T1 line 12900 target")
                field_id, template_path, printed_identifier = field_rows[0]
                db.execute(
                    "INSERT INTO rule_field_targets(rule_id, field_id, target_sha256, "
                    "target_template_path, identifier_kind, printed_identifier, relationship) "
                    "VALUES (?, ?, ?, ?, 'line', ?, 'receives_T4RSP_box_amounts_with_conditional_20_22_26') "
                    "ON CONFLICT(rule_id, target_sha256, target_template_path, field_id) DO UPDATE SET "
                    "relationship=excluded.relationship",
                    (rule_id, field_id, manifest["sha256"], template_path, printed_identifier),
                )
            if section_key in {"t4e_box14_to_line11900", "t4e_box22_to_line43700"}:
                target_line, source_box, source_relationship, target_relationship = (
                    ("11900", "14", "box14_amount_before_optional_box18_adjustment", "box14_less_box18_if_any_written_only")
                    if section_key == "t4e_box14_to_line11900" else
                    ("43700", "22", "box22_withheld_tax_amount", "box22_contributes_to_all_slips_total_written_only")
                )
                target_rows = db.execute(
                    "SELECT s.field_id, b.template_path FROM semantic_fields s "
                    "JOIN field_bindings b USING(field_id) WHERE s.form_id=? AND s.edition_id=? "
                    "AND s.identifier_kind='line' AND s.printed_identifier=? "
                    "AND b.sha256=? AND b.binding_status IN ('candidate', 'candidate_acroform_only')",
                    (manifest["form_id"], manifest["edition"], target_line, manifest["sha256"]),
                ).fetchall()
                source_rows = db.execute(
                    "SELECT s.field_id, b.template_path, b.sha256 FROM semantic_fields s "
                    "JOIN field_bindings b USING(field_id) JOIN artifacts a ON a.sha256=b.sha256 "
                    "JOIN editions e USING(edition_id) WHERE s.form_id='T4E' "
                    "AND e.edition_id='T4E-2026' AND a.language=? AND s.identifier_kind='box' "
                    "AND s.printed_identifier=? AND b.binding_status='candidate' "
                    "ORDER BY b.sha256, b.template_path",
                    (language, source_box),
                ).fetchall()
                if len(target_rows) != 1 or len(source_rows) != 1:
                    raise ValueError(
                        f"expected one bound T1 line {target_line} and one T4E box {source_box} source"
                    )
                target_field_id, target_path = target_rows[0]
                source_field_id, source_path, source_sha256 = source_rows[0]
                db.execute(
                    "INSERT INTO rule_targets(rule_id, target_form_id, target_form_id_candidate, "
                    "relationship, resolution_status) VALUES (?, 'T4E', 'T4E', ?, 'catalogued') "
                    "ON CONFLICT(rule_id, target_form_id_candidate) DO UPDATE SET "
                    "target_form_id=excluded.target_form_id, relationship=excluded.relationship, "
                    "resolution_status=excluded.resolution_status",
                    (rule_id, source_relationship),
                )
                db.execute(
                    "INSERT INTO rule_field_inputs(rule_id, field_id, source_sha256, "
                    "source_template_path, identifier_kind, printed_identifier, relationship) "
                    "VALUES (?, ?, ?, ?, 'box', ?, ?) "
                    "ON CONFLICT(rule_id, source_sha256, source_template_path) DO UPDATE SET "
                    "field_id=excluded.field_id, relationship=excluded.relationship",
                    (rule_id, source_field_id, source_sha256, source_path, source_box, source_relationship),
                )
                db.execute(
                    "INSERT INTO rule_field_targets(rule_id, field_id, target_sha256, "
                    "target_template_path, identifier_kind, printed_identifier, relationship) "
                    "VALUES (?, ?, ?, ?, 'line', ?, ?) "
                    "ON CONFLICT(rule_id, target_sha256, target_template_path, field_id) DO UPDATE SET "
                    "relationship=excluded.relationship",
                    (rule_id, target_field_id, manifest["sha256"], target_path, target_line,
                     target_relationship),
                )
            if guide_form_id == "RC4088" and section_key == "gifi_validity_check":
                target_codes = (
                    ("2599", "required_total_amount"), ("3499", "required_total_amount"),
                    ("3620", "required_corporation_total_amount"),
                    ("3849", "required_when_retained_earnings_reported"),
                )
                target_query = (
                    "SELECT f.field_id, b.template_path, f.printed_identifier "
                    "FROM semantic_fields f JOIN field_bindings b ON b.field_id=f.field_id "
                    "WHERE b.sha256=? AND f.form_id=? AND f.edition_id=? "
                    "AND f.identifier_kind='gifi_amount' AND f.printed_identifier=? "
                    "AND b.binding_status='candidate_acroform_only' ORDER BY b.template_path"
                )
            elif guide_form_id == "RC4088" and section_key == "gifi_reporting_in_dollars":
                target_codes = ()
                target_query = (
                    "SELECT f.field_id, b.template_path, f.printed_identifier, f.identifier_kind "
                    "FROM semantic_fields f JOIN field_bindings b ON b.field_id=f.field_id "
                    "WHERE b.sha256=? AND f.form_id=? AND f.edition_id=? "
                    "AND f.identifier_kind IN ('gifi_amount', 'gifi_amount_slot') "
                    "AND b.binding_status='candidate_acroform_only' ORDER BY b.template_path"
                )
            targets: list[tuple[str, str, str, str, str]] = []
            if guide_form_id == "RC4088" and section_key == "gifi_validity_check":
                for code, relationship in target_codes:
                    rows = db.execute(target_query, (
                        manifest["sha256"], manifest["form_id"], manifest["edition"], code,
                    )).fetchall()
                    if len(rows) != 1:
                        raise ValueError(f"expected one normalized fixed Schedule 100 amount for GIFI {code}")
                    field_id, template_path, printed_identifier = rows[0]
                    targets.append((field_id, template_path, printed_identifier, "gifi_code", relationship))
            elif guide_form_id == "RC4088" and section_key == "gifi_reporting_in_dollars":
                rows = db.execute(target_query, (
                    manifest["sha256"], manifest["form_id"], manifest["edition"],
                )).fetchall()
                if not rows:
                    raise ValueError(
                        f"no normalized GIFI amount fields found for {manifest['form_id']}"
                    )
                targets.extend((field_id, path, identifier, identifier_kind,
                                "report_actual_dollars_no_cents")
                               for field_id, path, identifier, identifier_kind in rows)
            for field_id, template_path, code, identifier_kind, relationship in targets:
                db.execute(
                    "INSERT INTO rule_field_targets(rule_id, field_id, target_sha256, "
                    "target_template_path, identifier_kind, printed_identifier, relationship) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(rule_id, target_sha256, target_template_path, field_id) DO UPDATE SET "
                    "relationship=excluded.relationship",
                    (rule_id, field_id, manifest["sha256"], template_path,
                     identifier_kind, code, relationship),
                )
        if guide_form_id == "RC4088" and section_key == "gifi_appendix_a":
            for entry in parsed["entries"]:
                db.execute(
                    "INSERT INTO gifi_code_definitions(edition_id, gifi_code, section_key, "
                    "required_on_schedule, required_by_guide, list_scope, review_status, extraction_method) "
                    "VALUES (?, ?, ?, 0, ?, 'full_rc4088_appendix_a', 'source_text_candidate', ?) "
                    "ON CONFLICT(edition_id, gifi_code) DO UPDATE SET "
                    "section_key=excluded.section_key, list_scope=excluded.list_scope, "
                    "required_by_guide=excluded.required_by_guide, "
                    "review_status=excluded.review_status, extraction_method=excluded.extraction_method",
                    (manifest["edition"], entry["gifi_code"], entry["section_key"],
                     int(entry["required_by_guide"]),
                     "cra-rc4088-appendix-a-table-row-v1"),
                )
                db.execute(
                    "INSERT INTO gifi_code_guide_localizations(edition_id, gifi_code, language, "
                    "guide_source_id, section_index, description, detail_text, section_keys_json, "
                    "localization_status, extraction_method) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'source_text_candidate', ?) "
                    "ON CONFLICT(edition_id, gifi_code, language, guide_source_id) DO UPDATE SET "
                    "description=excluded.description, detail_text=excluded.detail_text, "
                    "section_keys_json=excluded.section_keys_json, "
                    "localization_status=excluded.localization_status, extraction_method=excluded.extraction_method",
                    (manifest["edition"], entry["gifi_code"], language, source_id, section_index,
                     entry["description"], entry["detail_text"],
                     json.dumps(entry["section_keys"], ensure_ascii=False),
                     "cra-rc4088-appendix-a-table-row-v1"),
                )
        for identifier in parsed["printed_identifiers"] if guide_form_id == "T4012" else []:
            candidates = db.execute(
                "SELECT field_id FROM semantic_fields WHERE form_id=? AND edition_id=? "
                "AND identifier_kind='line' AND printed_identifier=? ORDER BY field_id",
                (manifest["form_id"], manifest["edition"], identifier),
            ).fetchall()
            field_id = candidates[0][0] if len(candidates) == 1 else None
            status = "candidate_by_heading_identifier" if field_id else (
                "ambiguous_field_candidates" if candidates else "unmatched_identifier"
            )
            db.execute(
                "INSERT INTO guide_section_field_targets(guide_source_id, section_index, field_id, "
                "identifier_kind, printed_identifier, relationship, resolution_status) "
                "VALUES (?, 0, ?, 'line', ?, 'guide_instructions_for', ?) "
                "ON CONFLICT(guide_source_id, section_index, identifier_kind, printed_identifier) "
                "DO UPDATE SET field_id=excluded.field_id, resolution_status=excluded.resolution_status",
                (source_id, field_id, identifier, status),
            )
        db.commit()
    return {
        "contract_version": "1",
        "operation": "ingest_guide",
        "status": "catalogued_review_required",
        "guide_source_id": source_id,
        "sha256": digest,
        "language": language,
        "section_heading": parsed["heading"],
        "section_key": section_key,
        "printed_identifiers": parsed["printed_identifiers"],
        "section_text_characters": len(parsed["section_text"]),
        "read_ready": False,
        "fill_ready": False,
    }
