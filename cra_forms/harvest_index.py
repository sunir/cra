"""Resumeable form-index-to-raw-PDF intake, without per-form manifests."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from .discover import _LandingPageParser, _official_url, landing_page_purpose_candidate
from .db_writes import SQLITE_WRITE_LOCK
from .fetch import fetch_html, fetch_pdf
from .generic_intake import (
    INTAKE_EXTRACTOR_VERSION, _ensure_schema, current_intake_stage_hashes,
    ingest_unclassified_pdf, load_intake_ocr_spans, persist_document_purpose_source,
)
from .ingest import _pdf_document_purpose_candidate
from .index_discovery import INDEX_URLS, extract_form_index
from .static_discovery import EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION
from .static_discovery import discover_static_layout, persist_static_layout_discovery

TERMINAL_DISCOVERY_STATUSES = {
    "intake_complete", "no_pdf_link", "ambiguous_pdf_candidates", "low_confidence_pdf_candidate",
}
LANDING_EVIDENCE_VERSION = "cra-landing-evidence-v14"
LANDING_RULE_EXTRACTOR_VERSION = "cra-landing-directive-pattern-v3"
PDF_SELECTION_VERSION = "year-first-hash-verified-tie-v2"
PAGE_FORM_ID_CANDIDATE_METHOD = "cra_landing_url_slug_v2"
_PAGE_FORM_ID_SLUG = re.compile(
    r"^(?:"
    r"\d{2,6}(?:-[A-Z0-9]{1,12})+|"
    r"[A-Z]{1,5}\d+[A-Z0-9-]*|"
    r"[A-Z]{1,8}-(?=[A-Z0-9-]*\d)[A-Z0-9]{1,12}(?:-[A-Z0-9]{1,12}){0,2}"
    r")$",
    re.IGNORECASE,
)


def page_form_id_candidate(landing_url: str) -> str | None:
    """Return a conservative CRA identifier candidate from an official page slug."""
    if not _official_url(landing_url):
        return None
    slug = urlparse(landing_url).path.rstrip("/").rsplit("/", 1)[-1]
    if slug.casefold().endswith(".html"):
        slug = slug[:-5]
    if not _PAGE_FORM_ID_SLUG.fullmatch(slug):
        return None
    return slug.upper()


def _ensure_harvest_schema(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS intake_index_snapshots (
      language TEXT NOT NULL, source_url TEXT NOT NULL, sha256 TEXT NOT NULL,
      artifact_path TEXT, acquired_at TEXT, entry_count INTEGER,
      PRIMARY KEY(language, source_url, sha256))""")
    db.execute("""CREATE TABLE IF NOT EXISTS intake_discoveries (
      form_id TEXT NOT NULL, language TEXT NOT NULL, title TEXT NOT NULL,
      landing_url TEXT NOT NULL, landing_sha256 TEXT, index_url TEXT, index_sha256 TEXT,
      pdf_url TEXT, artifact_sha256 TEXT,
      candidate_urls TEXT NOT NULL, extractor_version TEXT NOT NULL DEFAULT '1',
      static_layout_version TEXT,
      landing_page_heading_candidate TEXT, landing_page_meta_description_candidate TEXT,
      landing_page_purpose_candidate TEXT, landing_page_purpose_method TEXT,
      landing_page_paragraphs_json TEXT, landing_evidence_method TEXT,
      landing_evidence_version TEXT, landing_evidence_review_status TEXT,
      pdf_candidate_rejections_json TEXT, pdf_selection_version TEXT,
      pdf_selection_method TEXT, page_form_id_candidate TEXT,
      page_form_id_method TEXT,
      status TEXT NOT NULL, error TEXT,
      PRIMARY KEY(form_id, language))""")
    db.execute("""CREATE TABLE IF NOT EXISTS intake_landing_rule_candidates (
      form_id TEXT NOT NULL, language TEXT NOT NULL, source_landing_sha256 TEXT NOT NULL,
      paragraph_index INTEGER NOT NULL, candidate_id TEXT NOT NULL, text TEXT NOT NULL,
      kind_candidate TEXT NOT NULL, source_url TEXT NOT NULL,
      extraction_method TEXT NOT NULL, review_status TEXT NOT NULL,
      logic_status TEXT NOT NULL,
      PRIMARY KEY(form_id, language, source_landing_sha256, paragraph_index))""")
    columns = {row[1] for row in db.execute("PRAGMA table_info(intake_discoveries)")}
    for name in ("landing_sha256", "index_url", "index_sha256", "artifact_sha256",
                 "extractor_version", "static_layout_version",
                 "landing_page_heading_candidate", "landing_page_meta_description_candidate",
                 "landing_page_purpose_candidate", "landing_page_purpose_method",
                 "landing_page_paragraphs_json", "landing_evidence_method",
                 "landing_evidence_version", "landing_evidence_review_status",
                 "pdf_candidate_rejections_json", "pdf_selection_version",
                 "pdf_selection_method", "page_form_id_candidate", "page_form_id_method"):
        if name not in columns:
            default = " TEXT NOT NULL DEFAULT '1'" if name == "extractor_version" else " TEXT"
            db.execute(f"ALTER TABLE intake_discoveries ADD COLUMN {name}{default}")
    if "index_entry_sha256" not in columns:
        db.execute("ALTER TABLE intake_discoveries ADD COLUMN index_entry_sha256 TEXT")
    old_candidates = db.execute(
        "SELECT form_id,language,landing_url,page_form_id_candidate,page_form_id_method "
        "FROM intake_discoveries"
    ).fetchall()
    for form_id, language, landing_url, previous_candidate, previous_method in old_candidates:
        candidate = page_form_id_candidate(landing_url)
        method = PAGE_FORM_ID_CANDIDATE_METHOD if candidate else None
        if candidate != previous_candidate or method != previous_method:
            db.execute(
                "UPDATE intake_discoveries SET page_form_id_candidate=?,page_form_id_method=? "
                "WHERE form_id=? AND language=?",
                (candidate, method, form_id, language),
            )


def _index_entry_fingerprint(localized: dict[str, Any]) -> str:
    evidence = {key: localized.get(key) for key in ("title", "landing_url", "last_updated", "listed_status")}
    payload = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _retry_transient_database_locks(run_one: Callable[[], dict[str, Any]]) -> dict[str, Any]:
    """Retry only harvest failures explicitly caused by transient SQLite locks."""
    result: dict[str, Any] = {}
    for attempt in range(3):
        result = run_one()
        error = str(result.get("error", "")).casefold()
        if result.get("status") != "discovery_failed" or "database is locked" not in error:
            return result
        if attempt < 2:
            time.sleep(0.25 * (2 ** attempt))
    return result


def _current_discovery_state(
    previous: tuple[Any, ...] | None, localized: dict[str, Any], include_static_layout: bool,
) -> tuple[bool, bool]:
    """Return whether a saved row is current-complete or a current terminal outcome."""
    if not previous:
        return False, False
    entry_changed = previous[10] != _index_entry_fingerprint(localized)
    intake_stage_current = bool(previous[11]) if len(previous) > 11 else True
    complete = bool(
        previous[0] == "intake_complete"
        and previous[1] == INTAKE_EXTRACTOR_VERSION
        and previous[8] == INTAKE_EXTRACTOR_VERSION
        and intake_stage_current
        and previous[3] == LANDING_EVIDENCE_VERSION
        and previous[7] == PDF_SELECTION_VERSION
        and not entry_changed
        and (not include_static_layout or previous[2] == STATIC_LAYOUT_EXTRACTOR_VERSION)
    )
    terminal = bool(
        previous[0] in {"no_pdf_link", "ambiguous_pdf_candidates", "low_confidence_pdf_candidate"}
        and previous[1] == INTAKE_EXTRACTOR_VERSION
        and previous[3] == LANDING_EVIDENCE_VERSION
        and not entry_changed
        and (previous[0] != "ambiguous_pdf_candidates" or previous[7] == PDF_SELECTION_VERSION)
    )
    return complete, terminal


def _normalize_directive_text(text: str) -> str:
    return "".join(
        char for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )


def _is_landing_boilerplate(normalized_text: str) -> bool:
    """Reject common page-operation/accessibility notices, not form rules."""
    fixed_phrases = (
        "acrobat reader",
        "download the accessible fillable pdf",
        "download and open fillable pdf",
        "download a fillable pdf",
        "order digital audio",
        "order the form in other formats",
        "for research purposes",
        "for research or reference",
        "vous pouvez commander le formulaire",
        "vous pouvez commander des formulaires et des publications",
        "vous devez telecharger le pdf a remplir",
        "vous devez telecharger et ouvrir le formulaire pdf",
        "a des fins de recherche",
        "a des fins de reference",
        "vous pouvez voir le formulaire",
    )
    if any(phrase in normalized_text for phrase in fixed_phrases):
        return True
    return bool(
        re.search(r"\b(braille|large print|gros caracteres|audio numerique)\b", normalized_text)
        and re.search(r"\b(order|commander|publications?|publications)\b", normalized_text)
    )


def extract_landing_rule_candidates(
    paragraphs: list[str], language: str, source_url: str, source_sha256: str,
) -> list[dict[str, Any]]:
    """Keep explicit localized landing-page directives as text-only rule candidates."""
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    if not re.fullmatch(r"[a-f0-9]{64}", source_sha256):
        raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
    normalized_paragraphs = [
        re.sub(r"^(?:[•*▪\-]+|\d+[.)])\s*", "", str(paragraph)).strip()
        for paragraph in paragraphs
    ]
    en_directive = re.compile(
        r"^(?:if\b|when\b|only if\b|you (?:must|have to|need to|may not|are required to)\b|"
        r"do not\b|to qualify\b|to be eligible\b|complete (?:this|the) (?:form|schedule|section)\b|"
        r"use (?:this|the) (?:form|schedule) (?:if|when|only if|to calculate|to determine)\b)"
    )
    fr_directive = re.compile(
        r"^(?:si\b|lorsque\b|seulement si\b|vous (?:devez|pouvez|etes tenu)\b|ne pas\b|"
        r"pour etre admissible\b|pour avoir droit\b|remplissez? (?:ce|cette)\b|"
        r"utilisez? (?:ce|cette) (?:formulaire|annexe) (?:si|pour calculer|pour determiner)\b)"
    )
    directive = en_directive if language == "en" else fr_directive
    candidates = []
    for paragraph_index, text in enumerate(normalized_paragraphs):
        normalized = _normalize_directive_text(text)
        if not text or not directive.search(normalized):
            continue
        if _is_landing_boilerplate(normalized):
            continue
        conditional = bool(re.search(r"\b(if|when|only if|si|lorsque|seulement si)\b", normalized))
        calculation = bool(re.search(r"\b(calculate|calculer|determine|determiner|compute|calcul)\b", normalized))
        kind = "eligibility_condition" if conditional else (
            "calculation_instruction" if calculation else "form_instruction"
        )
        identity = hashlib.sha256(
            f"{language}\0{paragraph_index}\0{text}".encode("utf-8")
        ).hexdigest()[:12]
        candidates.append({
            "candidate_id": f"landing-rule:{language}:{paragraph_index:04d}:{identity}",
            "paragraph_index": paragraph_index,
            "text": text,
            "language": language,
            "kind_candidate": kind,
            "source_url": source_url,
            "source_sha256": source_sha256,
            "extraction_method": LANDING_RULE_EXTRACTOR_VERSION,
            "review_status": "review_required",
            "logic_status": "text_only",
        })
    return candidates


def _replace_landing_rule_candidates(
    db: sqlite3.Connection, form_id: str, language: str,
    source_sha256: str | None, candidates: list[dict[str, Any]],
) -> None:
    """Replace one page-hash candidate set so refreshed heuristics remove stale rows."""
    if not source_sha256:
        return
    db.execute(
        "DELETE FROM intake_landing_rule_candidates "
        "WHERE form_id=? AND language=? AND source_landing_sha256=?",
        (form_id, language, source_sha256),
    )
    db.executemany("""INSERT INTO intake_landing_rule_candidates(
        form_id,language,source_landing_sha256,paragraph_index,candidate_id,text,
        kind_candidate,source_url,extraction_method,review_status,logic_status)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        [(form_id, language, source_sha256, item["paragraph_index"], item["candidate_id"],
          item["text"], item["kind_candidate"], item["source_url"], item["extraction_method"],
          item["review_status"], item["logic_status"])
         for item in candidates])


def _rank_pdf(link: dict[str, Any], form_id: str) -> tuple[int, int]:
    url = str(link["url"])
    # The parser's paragraph/list context can contain sibling-link text; use
    # the anchor's own label and its section heading for ranking evidence.
    text = f"{link.get('link_text', '')} {link.get('section_heading', '')}".casefold()
    path = urlparse(url).path.casefold()
    score = 0
    edition_years = re.findall(r"\b(?:19|20)\d{2}\b", str(link.get("link_text", "")))
    if edition_years:
        edition_year = int(edition_years[-1])
    else:
        suffix_years = re.findall(r"(?:^|[-_])(\d{2})(?=[a-z]?\.pdf$)", path)
        short_year = int(suffix_years[-1]) if suffix_years else 0
        edition_year = 2000 + short_year if 0 <= short_year <= 69 else 1900 + short_year
    if form_id.casefold().replace("-", "") in path.replace("-", ""):
        score += 40
    if any(word in text for word in ("fillable", "fill and save", "fill-save", "remplissable", "remplir et enregistrer")):
        score += 100
    if "accessible" in text:
        score -= 10
    if any(word in path for word in ("-fill", "_fill", "fillable")):
        score += 60
    if any(word in text for word in ("print", "imprim", "guide", "instruction")):
        score -= 30
    if any(word in path for word in ("guide", "instruction")):
        score -= 25
    return score, edition_year


def _cached_artifact_path(directory: Path, digest: str, suffix: str, description: str) -> Path:
    """Return a locally cached hash-addressed artifact or fail without network access."""
    path = directory / f"{digest}{suffix}"
    if not path.is_file():
        raise ValueError(f"offline replay is missing the pinned {description}: {path}")
    actual_digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_digest != digest:
        raise ValueError(f"offline replay {description} SHA-256 mismatch: {path}")
    return path


def _reused_pdf_path(
    database_path: Path, artifact_dir: Path | str, digest: str,
) -> Path | None:
    """Find the hash-verified PDF for a reused intake, if its source still exists."""
    cached_path = Path(artifact_dir) / "pdf" / f"{digest}.pdf"
    if cached_path.is_file():
        return _cached_artifact_path(
            cached_path.parent, digest, ".pdf", "PDF artifact",
        )
    with sqlite3.connect(database_path) as db:
        row = db.execute(
            "SELECT source_path FROM intake_documents WHERE sha256=?", (digest,),
        ).fetchone()
    if not row:
        return None
    source_path = Path(row[0])
    if not source_path.is_file():
        return None
    if hashlib.sha256(source_path.read_bytes()).hexdigest() != digest:
        return None
    return source_path


def load_purpose_source_map(path: Path | str) -> dict[tuple[str, str], dict[str, Any]]:
    """Load hash-pinned official CRA pages that supplement missing form purposes."""
    map_path = Path(path)
    try:
        payload = json.loads(map_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read purpose-source map {map_path}: {exc}") from exc
    if payload.get("schema_version") != "1" or not isinstance(payload.get("sources"), list):
        raise ValueError("purpose-source map must have schema_version '1' and a sources array")
    sources: dict[tuple[str, str], dict[str, Any]] = {}
    for raw in payload["sources"]:
        if not isinstance(raw, dict):
            raise ValueError("purpose-source map sources must be objects")
        form_id = str(raw.get("form_id", "")).strip().upper()
        language = str(raw.get("language", "")).strip().lower()
        source_url = raw.get("source_url")
        source_sha256 = raw.get("source_sha256")
        artifact_path = raw.get("artifact_path")
        if not form_id or language not in {"en", "fr"}:
            raise ValueError("purpose-source map requires form_id and language en/fr")
        if not isinstance(source_url, str) or not _official_url(source_url):
            raise ValueError(f"purpose source for {form_id}:{language} must use official CRA HTTPS")
        if not isinstance(source_sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", source_sha256):
            raise ValueError(f"purpose source for {form_id}:{language} requires a SHA-256")
        if not isinstance(artifact_path, str) or not artifact_path:
            raise ValueError(f"purpose source for {form_id}:{language} requires artifact_path")
        source_file = Path(artifact_path)
        if not source_file.is_absolute():
            source_file = (map_path.parent / source_file).resolve()
        try:
            source_bytes = source_file.read_bytes()
        except OSError as exc:
            raise ValueError(f"purpose source artifact is unavailable: {source_file}") from exc
        actual_digest = hashlib.sha256(source_bytes).hexdigest()
        if actual_digest != source_sha256:
            raise ValueError(f"purpose source SHA-256 mismatch for {form_id}:{language}")
        parser = _LandingPageParser(source_url)
        parser.feed(source_bytes.decode("utf-8", errors="replace"))
        parser.close()
        purpose = landing_page_purpose_candidate(parser.meta_description, parser.paragraphs)
        if not purpose:
            raise ValueError(f"purpose source has no extractable purpose for {form_id}:{language}")
        key = (form_id, language)
        if key in sources:
            raise ValueError(f"duplicate purpose source for {form_id}:{language}")
        sources[key] = {
            "form_id": form_id, "language": language, "source_url": source_url,
            "source_sha256": source_sha256, "source_title": " ".join(parser.h1_parts).strip() or None,
            "purpose_candidate": purpose,
            "extraction_method": "cra-supporting-page-purpose-v1",
            "evidence_method": "meta_description" if parser.meta_description else "intro_paragraphs",
        }
    return sources


def _harvest_one(
    entry: dict[str, Any], language: str, localized: dict[str, Any],
    index_sources: dict[str, dict[str, Any]], database_path: Path,
    artifact_dir: Path | str, include_static_layout: bool,
    previous: tuple[Any, ...] | None = None, offline: bool = False,
    selected_pdf_url: str | None = None, discovery_method: str = "cra_index",
    purpose_source: dict[str, Any] | None = None,
) -> dict[str, Any]:
    form_id = entry["form_id"]
    landing_url = localized["landing_url"]
    page_id_candidate = page_form_id_candidate(landing_url)
    explicit_pdf_selection = selected_pdf_url is not None
    pdf_path: Path | None = None
    row: dict[str, Any] = {"form_id": form_id, "language": language, "landing_url": landing_url}

    def persist_purpose_source_for(pdf_digest: str) -> None:
        if not purpose_source:
            return
        persist_document_purpose_source(
            database_path, sha256=pdf_digest, form_id=form_id,
            language=language, source_url=purpose_source["source_url"],
            source_sha256=purpose_source["source_sha256"],
            source_title=purpose_source["source_title"],
            purpose_candidate=purpose_source["purpose_candidate"],
            extraction_method=purpose_source["extraction_method"],
            evidence_method=purpose_source["evidence_method"],
        )
        row["purpose_evidence_candidates"] = [{
            "source_role": "supporting_cra_source",
            **purpose_source,
            "review_status": "review_required",
        }]

    if discovery_method == "cra_index":
        row["index_entry_sha256"] = _index_entry_fingerprint(localized)
    index_source = index_sources.get(language, {})
    try:
        if not _official_url(landing_url):
            raise ValueError("landing page is not an official CRA HTTPS URL")
        page_cache = Path(artifact_dir) / "html"
        if offline:
            if not previous or not previous[6]:
                raise ValueError("offline replay requires a prior landing-page SHA-256")
            page_path = _cached_artifact_path(page_cache, previous[6], ".html", "landing-page snapshot")
            landing_digest = previous[6]
        elif previous and previous[0] == "intake_complete" and previous[6]:
            try:
                page_path, landing_digest = fetch_html(
                    landing_url, page_cache, expected_sha256=previous[6],
                )
            except ValueError:
                # The landing page changed since this row was catalogued. Fetch
                # its current bytes and treat it as a new source version below.
                page_path, landing_digest = fetch_html(landing_url, page_cache)
        else:
            page_path, landing_digest = fetch_html(landing_url, page_cache)
        row["landing_sha256"] = landing_digest
        html = page_path.read_text(encoding="utf-8", errors="replace")
        parser = _LandingPageParser(landing_url)
        parser.feed(html)
        parser.close()
        row["landing_page_heading_candidate"] = " ".join(parser.h1_parts).strip() or None
        if not localized.get("title"):
            # Use the official page heading as a sourced candidate when the
            # caller starts from a URL without supplying a title.
            localized["title"] = row["landing_page_heading_candidate"] or form_id
        row["landing_page_meta_description_candidate"] = parser.meta_description
        row["landing_page_paragraphs"] = parser.paragraphs[:12]
        row["landing_rule_candidates"] = extract_landing_rule_candidates(
            parser.paragraphs, language, landing_url, landing_digest,
        )
        row["landing_page_purpose_candidate"] = (
            landing_page_purpose_candidate(parser.meta_description, parser.paragraphs)
        )
        row["landing_page_purpose_method"] = (
            "meta_description" if parser.meta_description else
            "first_intro_paragraph" if row["landing_page_purpose_candidate"] else None
        )
        row["landing_evidence_method"] = (
            "meta_description" if parser.meta_description else
            "intro_paragraphs" if parser.paragraphs else "heading_only"
        )
        candidates = [link for link in parser.links
                      if (not parser.main_seen or link["_in_main"])
                      and _official_url(link["url"])
                      and urlparse(link["url"]).path.casefold().endswith(".pdf")]
        # Prefer the newest sourced edition before ranking resource capability.
        # Older archive links may say only "Fillable PDF", while the current
        # link is often labeled "Accessible Fillable PDF" and receives a small
        # accessibility penalty. Letting that penalty outrank the year can
        # select an obsolete form from the same landing page.
        candidates.sort(
            key=lambda link: (
                _rank_pdf(link, form_id)[1], _rank_pdf(link, form_id)[0], link["url"],
            ),
            reverse=True,
        )
        ranked = [(_rank_pdf(link, form_id), link) for link in candidates]
        urls = [link["url"] for link in candidates]
        row["candidate_urls"] = urls
        row["pdf_candidate_rejections"] = []
        row["pdf_selection_method"] = (
            "explicit_source_selection" if explicit_pdf_selection else "automatic_rank_v2"
        )
        if (offline and selected_pdf_url is None and previous
                and previous[0] in {"intake_complete", "discovery_failed"}
                and previous[5] and previous[6] == landing_digest and previous[4] in urls):
            # An offline extractor refresh must preserve the prior edition
            # when its exact PDF is still linked from the same pinned page.
            # Ranking changes must not silently replace a hash-pinned choice.
            selected_pdf_url = previous[4]
        ranked_for_selection = ranked
        if selected_pdf_url is not None:
            if not _official_url(selected_pdf_url):
                raise ValueError("selected PDF URL must be an official HTTPS CRA URL")
            selected_candidate = next((item for item in ranked if item[1]["url"] == selected_pdf_url), None)
            if selected_candidate is None:
                raise ValueError("selected PDF URL is not linked from the supplied CRA landing page")
            selected_score, selected_link = selected_candidate
            ranked_for_selection = [((max(0, selected_score[0]), selected_score[1]), selected_link)]
        resolved_tie_artifact: tuple[str, Path, str] | None = None
        if (selected_pdf_url is None and not offline and len(ranked) > 1
                and ranked[0][0] == ranked[1][0]):
            top_score = ranked[0][0]
            verified: list[tuple[str, Path, str]] = []
            for score, candidate in ranked:
                if score != top_score:
                    break
                candidate_url = candidate["url"]
                try:
                    candidate_path, _ = fetch_pdf(candidate_url, Path(artifact_dir) / "pdf")
                except ValueError as exc:
                    message = str(exc)
                    if ("source response is not a valid PDF" not in message
                            and not re.search(r"\b404\b", message)):
                        raise
                    row["pdf_candidate_rejections"].append({
                        "url": candidate_url, "reason": message,
                    })
                    continue
                digest = hashlib.sha256(candidate_path.read_bytes()).hexdigest()
                verified.append((candidate_url, candidate_path, digest))
            if verified and len({item[2] for item in verified}) == 1:
                resolved_tie_artifact = verified[0]
                selected_url = resolved_tie_artifact[0]
                selected_candidate = next(item for item in ranked if item[1]["url"] == selected_url)
                ranked_for_selection = [selected_candidate] + [
                    item for item in ranked if item[0] != top_score
                ]
        if not ranked:
            row["status"] = "no_pdf_link"
        elif (len(ranked_for_selection) > 1
              and ranked_for_selection[0][0] == ranked_for_selection[1][0]):
            row["status"] = "ambiguous_pdf_candidates"
        elif ranked_for_selection[0][0][0] < 0:
            row["status"] = "low_confidence_pdf_candidate"
        else:
            pdf_url = ranked_for_selection[0][1]["url"]
            current_static_exists = bool(
                previous and previous[2] == STATIC_LAYOUT_EXTRACTOR_VERSION
            )
            can_reuse_pdf = bool(
                previous and previous[0] == "intake_complete"
                and previous[1] == INTAKE_EXTRACTOR_VERSION
                and previous[8] == INTAKE_EXTRACTOR_VERSION
                and (bool(previous[11]) if len(previous) > 11 else True)
                and (not include_static_layout or current_static_exists)
                and landing_digest == previous[6]
                and pdf_url == previous[4]
                and previous[5]
            )
            if can_reuse_pdf:
                pdf_path = _reused_pdf_path(database_path, artifact_dir, previous[5])
                row.update({
                    "pdf_url": pdf_url, "artifact_sha256": previous[5],
                    "intake": {"sha256": previous[5], "reused_existing_intake": True},
                    "upgrade_mode": "landing_evidence_only", "status": "intake_complete",
                })
                if include_static_layout:
                    row["static_layout_version"] = previous[2]
                persist_purpose_source_for(previous[5])
            else:
                if offline:
                    if not previous or not previous[5] or previous[4] != pdf_url:
                        raise ValueError(
                            "offline replay cannot use a PDF that differs from the last pinned candidate"
                        )
                    pdf_path = _cached_artifact_path(
                        Path(artifact_dir) / "pdf", previous[5], ".pdf", "PDF artifact",
                    )
                else:
                    pdf_path = None
                    if resolved_tie_artifact and resolved_tie_artifact[0] == pdf_url:
                        pdf_path = resolved_tie_artifact[1]
                    for score, candidate in (() if pdf_path else ranked_for_selection):
                        if score[0] < 0:
                            break
                        candidate_url = candidate["url"]
                        try:
                            candidate_path, _ = fetch_pdf(candidate_url, Path(artifact_dir) / "pdf")
                        except ValueError as exc:
                            message = str(exc)
                            if ("source response is not a valid PDF" not in message
                                    and not re.search(r"\b404\b", message)):
                                raise
                            row["pdf_candidate_rejections"].append({
                                "url": candidate_url, "reason": message,
                            })
                            continue
                        pdf_path = candidate_path
                        pdf_url = candidate_url
                        break
                    if pdf_path is None:
                        raise ValueError("no ranked PDF candidate returned a valid PDF")
                intake = ingest_unclassified_pdf(
                    pdf_path, database_path, pdf_url, source_form_id=form_id,
                    source_title=localized.get("title"), source_landing_url=landing_url,
                    source_language=language, source_landing_sha256=landing_digest,
                    discovery_method=discovery_method,
                )
                persist_purpose_source_for(intake["sha256"])
                # A stale text extractor can be replayed from the pinned PDF
                # without recomputing geometry that is already current.
                if include_static_layout and not current_static_exists:
                    static_report = discover_static_layout(
                        pdf_path.read_bytes(),
                        additional_text_spans_by_page=load_intake_ocr_spans(
                            database_path, intake["sha256"],
                        ),
                    )
                    intake["static_layout"] = persist_static_layout_discovery(
                        str(database_path), static_report,
                    )
                    row["static_layout_version"] = static_report["extractor_version"]
                elif include_static_layout:
                    row["static_layout_version"] = previous[2]
                row.update({"pdf_url": pdf_url, "intake": intake, "status": "intake_complete"})
        if (not row.get("landing_page_purpose_candidate")
                and row.get("status") == "intake_complete"
                and (row.get("intake") or {}).get("sha256")):
            # Some CRA form pages keep their description in a missing AJAX
            # include while the accessible PDF still carries explicit usage
            # instructions on page one. Reuse the already extracted page text
            # so online and offline harvests produce the same candidate.
            with sqlite3.connect(database_path) as db:
                page = db.execute(
                    "SELECT text_content FROM intake_pages WHERE sha256=? AND page_index=0",
                    (row["intake"]["sha256"],),
                ).fetchone()
            pdf_purpose, pdf_purpose_method = (
                _pdf_document_purpose_candidate(pdf_path, page[0], language) if page else (None, None)
            )
            if pdf_purpose:
                row["landing_page_purpose_candidate"] = pdf_purpose
                row["landing_page_purpose_method"] = pdf_purpose_method
                row["landing_evidence_method"] = pdf_purpose_method
        with SQLITE_WRITE_LOCK, sqlite3.connect(database_path, timeout=90) as db:
            db.execute("""INSERT INTO intake_discoveries(form_id,language,title,landing_url,
                         landing_sha256,index_url,index_sha256,pdf_url,artifact_sha256,
                         candidate_urls,status,extractor_version,static_layout_version,
                         landing_page_heading_candidate,landing_page_meta_description_candidate,
                         landing_page_purpose_candidate,landing_page_purpose_method,
                         landing_page_paragraphs_json,landing_evidence_method,landing_evidence_version,
                         landing_evidence_review_status,pdf_candidate_rejections_json,
                         pdf_selection_version,pdf_selection_method,page_form_id_candidate,
                         page_form_id_method,error)
                         VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,NULL)
                         ON CONFLICT(form_id,language) DO UPDATE SET title=excluded.title,
                         landing_url=excluded.landing_url,landing_sha256=excluded.landing_sha256,
                         index_url=excluded.index_url,index_sha256=excluded.index_sha256,pdf_url=excluded.pdf_url,
                         artifact_sha256=excluded.artifact_sha256,
                         candidate_urls=excluded.candidate_urls,status=excluded.status,
                         extractor_version=excluded.extractor_version,
                         static_layout_version=coalesce(excluded.static_layout_version,
                           intake_discoveries.static_layout_version),
                         landing_page_heading_candidate=excluded.landing_page_heading_candidate,
                         landing_page_meta_description_candidate=excluded.landing_page_meta_description_candidate,
                         landing_page_purpose_candidate=excluded.landing_page_purpose_candidate,
                         landing_page_purpose_method=excluded.landing_page_purpose_method,
                         landing_page_paragraphs_json=excluded.landing_page_paragraphs_json,
                         landing_evidence_method=excluded.landing_evidence_method,
                         landing_evidence_version=excluded.landing_evidence_version,
                         landing_evidence_review_status=excluded.landing_evidence_review_status,
                         pdf_candidate_rejections_json=excluded.pdf_candidate_rejections_json,
                         pdf_selection_version=excluded.pdf_selection_version,
                         pdf_selection_method=excluded.pdf_selection_method,
                         page_form_id_candidate=excluded.page_form_id_candidate,
                         page_form_id_method=excluded.page_form_id_method,error=NULL""",
                       (form_id, language, localized.get("title", ""), landing_url,
                        row.get("landing_sha256"), index_source.get("url"), index_source.get("sha256"),
                        row.get("pdf_url"), (row.get("intake") or {}).get("sha256"),
                        json.dumps(urls, ensure_ascii=False), row["status"], INTAKE_EXTRACTOR_VERSION,
                        row.get("static_layout_version"), row.get("landing_page_heading_candidate"),
                        row.get("landing_page_meta_description_candidate"),
                        row.get("landing_page_purpose_candidate"), row.get("landing_page_purpose_method"),
                        json.dumps(row.get("landing_page_paragraphs", []), ensure_ascii=False),
                        row.get("landing_evidence_method"), LANDING_EVIDENCE_VERSION, "review_required",
                        json.dumps(row.get("pdf_candidate_rejections", []), ensure_ascii=False),
                        PDF_SELECTION_VERSION, row["pdf_selection_method"],
                        page_id_candidate,
                        PAGE_FORM_ID_CANDIDATE_METHOD if page_id_candidate else None))
            if row.get("index_entry_sha256"):
                db.execute("UPDATE intake_discoveries SET index_entry_sha256=? WHERE form_id=? AND language=?",
                           (row["index_entry_sha256"], form_id, language))
            _replace_landing_rule_candidates(
                db, form_id, language, row.get("landing_sha256"),
                row.get("landing_rule_candidates", []),
            )
    except Exception as exc:
        row["status"] = "discovery_failed"
        row["error"] = f"{type(exc).__name__}: {exc}"
        with SQLITE_WRITE_LOCK, sqlite3.connect(database_path, timeout=90) as db:
            db.execute("""INSERT INTO intake_discoveries(form_id,language,title,landing_url,
                         landing_sha256,index_url,index_sha256,pdf_url,artifact_sha256,
                         candidate_urls,landing_page_heading_candidate,
                         landing_page_meta_description_candidate,landing_page_purpose_candidate,
                         landing_page_purpose_method,landing_page_paragraphs_json,
                         landing_evidence_method,landing_evidence_version,
                         landing_evidence_review_status,pdf_candidate_rejections_json,
                         pdf_selection_version,page_form_id_candidate,page_form_id_method,
                         status,extractor_version,error)
                         VALUES(?,?,?,?,?,?,?,NULL,NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                         ON CONFLICT(form_id,language) DO UPDATE SET
                         title=excluded.title,landing_url=excluded.landing_url,
                         landing_sha256=excluded.landing_sha256,
                         index_url=excluded.index_url,index_sha256=excluded.index_sha256,
                         candidate_urls=excluded.candidate_urls,
                         landing_page_heading_candidate=excluded.landing_page_heading_candidate,
                         landing_page_meta_description_candidate=excluded.landing_page_meta_description_candidate,
                         landing_page_purpose_candidate=excluded.landing_page_purpose_candidate,
                         landing_page_purpose_method=excluded.landing_page_purpose_method,
                         landing_page_paragraphs_json=excluded.landing_page_paragraphs_json,
                         landing_evidence_method=excluded.landing_evidence_method,
                         landing_evidence_version=excluded.landing_evidence_version,
                         landing_evidence_review_status=excluded.landing_evidence_review_status,
                         pdf_candidate_rejections_json=excluded.pdf_candidate_rejections_json,
                         page_form_id_candidate=excluded.page_form_id_candidate,
                         page_form_id_method=excluded.page_form_id_method,
                         extractor_version=excluded.extractor_version,status=excluded.status,error=excluded.error""",
                       (form_id, language, localized.get("title", ""), landing_url,
                        row.get("landing_sha256"), index_source.get("url"), index_source.get("sha256"),
                        json.dumps(row.get("candidate_urls", []), ensure_ascii=False),
                        row.get("landing_page_heading_candidate"),
                        row.get("landing_page_meta_description_candidate"),
                        row.get("landing_page_purpose_candidate"),
                        row.get("landing_page_purpose_method"),
                        json.dumps(row.get("landing_page_paragraphs", []), ensure_ascii=False),
                        row.get("landing_evidence_method"), LANDING_EVIDENCE_VERSION,
                        "review_required",
                        json.dumps(row.get("pdf_candidate_rejections", []), ensure_ascii=False),
                        PDF_SELECTION_VERSION, page_id_candidate,
                        PAGE_FORM_ID_CANDIDATE_METHOD if page_id_candidate else None,
                        "discovery_failed", INTAKE_EXTRACTOR_VERSION,
                        row["error"]))
            if row.get("index_entry_sha256"):
                db.execute("UPDATE intake_discoveries SET index_entry_sha256=? WHERE form_id=? AND language=?",
                           (row["index_entry_sha256"], form_id, language))
            _replace_landing_rule_candidates(
                db, form_id, language, row.get("landing_sha256"),
                row.get("landing_rule_candidates", []),
            )
    return row


def _refresh_landing_evidence_batch(
    todo: list[tuple[dict[str, Any], str, dict[str, Any]]],
    prior_by_key: dict[tuple[str, str], tuple[Any, ...]],
    database_path: Path,
    artifact_dir: Path | str,
    current_stage_hashes: set[str],
    *, limit: int | None, workers: int,
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Reparse hash-pinned landing pages and commit all evidence in one transaction."""
    pending = []
    skipped_current = 0
    for entry, language, localized in todo:
        key = (entry["form_id"], language)
        previous = prior_by_key.get(key)
        if not previous or not previous[6]:
            raise ValueError(
                f"landing-evidence-only offline refresh requires a pinned page for {key[0]}:{language}"
            )
        if previous[10] != _index_entry_fingerprint(localized):
            raise ValueError(
                f"landing-evidence-only refresh cannot reconcile changed index entry {key[0]}:{language}"
            )
        recover_locked_status = bool(
            previous[0] == "discovery_failed" and previous[5] and previous[8]
        )
        if previous[3] == LANDING_EVIDENCE_VERSION and not recover_locked_status:
            skipped_current += 1
            continue
        if previous[7] and previous[7] != PDF_SELECTION_VERSION:
            raise ValueError(
                f"landing-evidence-only refresh cannot update stale PDF selection for {key[0]}:{language}"
            )
        html_path = _cached_artifact_path(
            Path(artifact_dir) / "html", previous[6], ".html", "landing-page snapshot",
        )
        pending.append((entry, language, localized, previous, html_path))
    if limit is not None:
        pending = pending[:limit]

    hashes = sorted({item[3][5] for item in pending if item[3][5]})
    page_text_by_hash: dict[str, str] = {}
    prior_pdf_purposes: dict[tuple[str, str], tuple[str | None, str | None]] = {}
    with sqlite3.connect(database_path, timeout=90) as db:
        prior_pdf_purposes = {
            (form_id, language): (purpose, purpose_method)
            for form_id, language, purpose, purpose_method in db.execute(
                "SELECT form_id,language,landing_page_purpose_candidate,landing_page_purpose_method "
                "FROM intake_discoveries"
            )
        }
        for start in range(0, len(hashes), 800):
            chunk = hashes[start:start + 800]
            placeholders = ",".join("?" for _ in chunk)
            page_text_by_hash.update(db.execute(
                f"SELECT sha256,text_content FROM intake_pages "
                f"WHERE page_index=0 AND sha256 IN ({placeholders})", chunk,
            ).fetchall())

    def parse_one(item):
        entry, language, localized, previous, html_path = item
        landing_url = localized["landing_url"]
        if previous[4] and not _official_url(previous[4]):
            raise ValueError(f"saved PDF URL is not official for {entry['form_id']}:{language}")
        html = html_path.read_text(encoding="utf-8", errors="replace")
        parser = _LandingPageParser(landing_url)
        parser.feed(html)
        parser.close()
        paragraphs = parser.paragraphs[:12]
        purpose = landing_page_purpose_candidate(parser.meta_description, parser.paragraphs)
        purpose_method = None
        if purpose:
            purpose_method = (
                "meta_description"
                if landing_page_purpose_candidate(parser.meta_description, []) == purpose
                else "first_intro_paragraph"
            )
        if not purpose and previous[5] in page_text_by_hash:
            purpose, purpose_method = _pdf_document_purpose_candidate(
                None, page_text_by_hash[previous[5]], language,
            )
        if not purpose:
            purpose, purpose_method = _preserve_cached_xfa_purpose(
                purpose, purpose_method, *prior_pdf_purposes.get((entry["form_id"], language), (None, None)),
            )
        evidence_method = purpose_method or (
            "meta_description" if parser.meta_description else
            "intro_paragraphs" if paragraphs else "heading_only"
        )
        page_id_candidate = page_form_id_candidate(landing_url)
        return {
            "form_id": entry["form_id"], "language": language,
            "status": "intake_complete" if previous[0] == "discovery_failed" and previous[5]
            else previous[0],
            "landing_sha256": previous[6],
            "heading": " ".join(parser.h1_parts).strip() or None,
            "meta_description": parser.meta_description,
            "purpose": purpose,
            "purpose_method": purpose_method,
            "paragraphs_json": json.dumps(paragraphs, ensure_ascii=False),
            "evidence_method": evidence_method,
            "page_form_id_candidate": page_id_candidate,
            "page_form_id_method": PAGE_FORM_ID_CANDIDATE_METHOD if page_id_candidate else None,
            "rules": extract_landing_rule_candidates(
                parser.paragraphs, language, landing_url, previous[6],
            ),
        }

    updates_by_index: list[dict[str, Any] | None] = [None] * len(pending)
    progress_status_counts: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(parse_one, item): index for index, item in enumerate(pending)}
        for completed, future in enumerate(as_completed(futures), start=1):
            row = future.result()
            updates_by_index[futures[future]] = row
            progress_status_counts[row["status"]] = progress_status_counts.get(row["status"], 0) + 1
            if progress_callback is not None:
                progress_callback({
                    "phase": "landing_evidence_parsed",
                    "completed": completed,
                    "total": len(pending),
                    "form_id": row["form_id"],
                    "language": row["language"],
                    "status": row["status"],
                    "status_counts": dict(sorted(progress_status_counts.items())),
                })
    updates = [row for row in updates_by_index if row is not None]

    with SQLITE_WRITE_LOCK, sqlite3.connect(database_path, timeout=180) as db:
        for row in updates:
            changed = db.execute(
                "UPDATE intake_discoveries SET landing_page_heading_candidate=?,"
                "landing_page_meta_description_candidate=?,landing_page_purpose_candidate=?,"
                "landing_page_purpose_method=?,landing_page_paragraphs_json=?,"
                "landing_evidence_method=?,landing_evidence_version=?,"
                "landing_evidence_review_status='review_required',page_form_id_candidate=?,"
                "page_form_id_method=?,status=?,error=CASE WHEN status='discovery_failed' "
                "AND ?='intake_complete' THEN NULL ELSE error END "
                "WHERE form_id=? AND language=? "
                "AND landing_sha256=?",
                (row["heading"], row["meta_description"], row["purpose"],
                 row["purpose_method"], row["paragraphs_json"], row["evidence_method"],
                 LANDING_EVIDENCE_VERSION, row["page_form_id_candidate"],
                 row["page_form_id_method"], row["status"], row["status"], row["form_id"],
                 row["language"], row["landing_sha256"]),
            )
            if changed.rowcount != 1:
                raise ValueError(
                    f"landing source changed during refresh for {row['form_id']}:{row['language']}"
                )
            _replace_landing_rule_candidates(
                db, row["form_id"], row["language"], row["landing_sha256"], row["rules"],
            )

    current_rows: dict[tuple[str, str], tuple[Any, ...]] = {}
    with sqlite3.connect(database_path, timeout=90) as db:
        rows = db.execute(
            "SELECT d.form_id,d.language,d.status,d.extractor_version,d.static_layout_version,"
            "d.landing_evidence_version,d.pdf_url,d.artifact_sha256,d.landing_sha256,"
            "d.pdf_selection_version,i.extractor_version,d.index_sha256,d.index_entry_sha256 "
            "FROM intake_discoveries d LEFT JOIN intake_documents i ON i.sha256=d.artifact_sha256"
        ).fetchall()
    for row in rows:
        current_rows[(row[0], row[1])] = tuple(row[2:]) + (
            bool(row[7] and row[7] in current_stage_hashes),
        )
    all_todo = todo
    outcome_counts: dict[str, int] = {}
    current_complete = current_terminal = landing_evidence_current = 0
    for entry, language, localized in all_todo:
        saved = current_rows.get((entry["form_id"], language))
        if not saved:
            outcome = "not_started"
        else:
            outcome = saved[0]
            complete, terminal = _current_discovery_state(saved, localized, False)
            current_complete += int(complete)
            current_terminal += int(terminal)
            landing_evidence_current += int(
                saved[3] == LANDING_EVIDENCE_VERSION
                and saved[10] == _index_entry_fingerprint(localized)
            )
        outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
    coverage = {
        "indexed_form_languages": len(all_todo),
        "discovery_rows_present": len(all_todo) - outcome_counts.get("not_started", 0),
        "outcome_counts": outcome_counts,
        "current_intake_complete": current_complete,
        "current_terminal_nonpdf": current_terminal,
        "pending_refresh": len(all_todo) - current_complete - current_terminal,
        "pdf_stage_pending_refresh": len(all_todo) - current_complete - current_terminal,
        "landing_evidence_current": landing_evidence_current,
        "landing_evidence_pending": len(all_todo) - landing_evidence_current,
    }
    status_counts: dict[str, int] = {}
    for row in updates:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1
    results = [{
        "form_id": row["form_id"], "language": row["language"],
        "status": row["status"], "landing_sha256": row["landing_sha256"],
        "landing_evidence_version": LANDING_EVIDENCE_VERSION,
        "purpose_method": row["purpose_method"],
        "page_form_id_candidate": row["page_form_id_candidate"],
        "landing_rule_candidate_count": len(row["rules"]),
    } for row in updates]
    return {
        "contract_version": "1", "operation": "harvest-cra-index",
        "requested": len(updates), "skipped_already_complete": skipped_current,
        "skipped_terminal_outcomes": 0, "deferred_offline_unpinned": 0,
        "source_changed_refreshes": 0, "workers": workers, "offline": True,
        "refresh_scope": "landing_evidence_only", "status_counts": status_counts,
        "coverage": coverage, "results": results, "database": str(database_path),
    }


def _preserve_cached_xfa_purpose(
    purpose: str | None,
    purpose_method: str | None,
    cached_purpose: str | None,
    cached_method: str | None,
) -> tuple[str | None, str | None]:
    """Keep hash-pinned XFA purpose evidence during a landing-only refresh.

    The landing-only path has first-page text in SQLite but does not reopen
    cached PDFs for XFA template text. A previously extracted XFA candidate is
    still valid because the PDF artifact hash is unchanged.
    """
    if purpose or cached_method != "pdf-xfa-template-purpose-instruction-v1" or not cached_purpose:
        return purpose, purpose_method
    return cached_purpose, cached_method
def intake_cra_landing_page(
    landing_url: str, form_id: str | None, language: str | None, database_path: Path | str,
    artifact_dir: Path | str, *, title: str | None = None,
    source_url: str | None = None, include_static_layout: bool = False,
    offline: bool = False,
) -> dict[str, Any]:
    """Discover one CRA form page and structurally intake its selected PDF."""
    if language is None:
        if not _official_url(landing_url):
            raise ValueError("landing_url must be an official CRA HTTPS URL")
        path_parts = [part.casefold() for part in urlparse(landing_url).path.split("/") if part]
        if not path_parts or path_parts[0] not in {"en", "fr"}:
            raise ValueError("language must be supplied unless the CRA URL path starts with /en/ or /fr/")
        language = path_parts[0]
    identity_method = "provided_form_id"
    if form_id is None or not form_id.strip():
        if not _official_url(landing_url):
            raise ValueError("landing_url must be an official CRA HTTPS URL")
        form_id = "CRA-PAGE-" + hashlib.sha256(landing_url.encode("utf-8")).hexdigest()[:16]
        identity_method = "url_sha256_prefix"
    form_id = form_id.strip()
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    db_path = Path(database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    previous = None
    with sqlite3.connect(db_path) as db:
        _ensure_harvest_schema(db)
        _ensure_schema(db)
        current_stage_hashes = current_intake_stage_hashes(db)
        has_intake_documents = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_documents'"
        ).fetchone()
        if has_intake_documents:
            previous = db.execute(
                "SELECT d.status,d.extractor_version,d.static_layout_version,d.landing_evidence_version,"
                "d.pdf_url,d.artifact_sha256,d.landing_sha256,d.pdf_selection_version,i.extractor_version,d.index_sha256,d.index_entry_sha256 "
                "FROM intake_discoveries d LEFT JOIN intake_documents i "
                "ON i.sha256=d.artifact_sha256 WHERE d.form_id=? AND d.language=?",
                (form_id, language),
            ).fetchone()
        else:
            previous = db.execute(
                "SELECT status,extractor_version,static_layout_version,landing_evidence_version,"
                "pdf_url,artifact_sha256,landing_sha256,pdf_selection_version,NULL,index_sha256,index_entry_sha256 "
                "FROM intake_discoveries WHERE form_id=? AND language=?",
                (form_id, language),
            ).fetchone()
        if previous:
            previous = tuple(previous) + (str(previous[5]) in current_stage_hashes,)
    result = _harvest_one(
        {"form_id": form_id.strip()}, language,
        {"title": title or "", "landing_url": landing_url}, {},
        db_path, artifact_dir, include_static_layout,
        previous=tuple(previous) if previous else None,
        offline=offline,
        selected_pdf_url=source_url, discovery_method="direct_landing_page",
    )
    result["identity_method"] = identity_method
    candidate_value = page_form_id_candidate(landing_url)
    result["page_form_id_candidate"] = (
        {
            "value": candidate_value,
            "method": PAGE_FORM_ID_CANDIDATE_METHOD,
            "review_status": "review_required",
            "source_url": landing_url,
            "source_sha256": result.get("landing_sha256"),
        }
        if candidate_value else None
    )
    return result


def harvest_index_pdfs(
    inventory: dict[str, Any], database_path: Path | str, artifact_dir: Path | str,
    *, limit: int | None = None, form_ids: set[str] | None = None,
    pdf_selections: dict[tuple[str, str], str] | None = None,
    purpose_sources: dict[tuple[str, str], dict[str, Any]] | None = None,
    workers: int = 4, include_static_layout: bool = False, offline: bool = False,
    landing_evidence_only: bool = False,
    progress_callback: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Discover and structurally intake the top direct PDF candidate per index row.

    Decisions remain candidates. Existing discovery rows are recorded by exact
    form ID/language, and reruns skip rows already completed in this database.
    """
    if inventory.get("operation") != "discover_cra_form_index":
        raise ValueError("inventory must be output from discover-cra-form-index")
    entries = inventory.get("entries")
    if not isinstance(entries, list):
        raise ValueError("index inventory has no entries array")
    todo: list[tuple[dict[str, Any], str, dict[str, Any]]] = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("form_id"), str):
            continue
        if form_ids and entry["form_id"] not in form_ids:
            continue
        for language, localized in (entry.get("languages") or {}).items():
            if language in {"en", "fr"} and isinstance(localized, dict) and localized.get("landing_url"):
                todo.append((entry, language, localized))
    todo_keys = {(entry["form_id"], language) for entry, language, _ in todo}
    pdf_selections = pdf_selections or {}
    purpose_sources = purpose_sources or {}
    if landing_evidence_only and not offline:
        raise ValueError("landing-evidence-only refresh requires --offline")
    if landing_evidence_only and include_static_layout:
        raise ValueError("landing-evidence-only refresh cannot recompute static layout")
    if landing_evidence_only and (pdf_selections or purpose_sources):
        raise ValueError("landing-evidence-only refresh cannot change PDF or purpose-source selections")
    unknown_selections = set(pdf_selections) - todo_keys
    if unknown_selections:
        raise ValueError(
            "explicit PDF selections do not match selected inventory entries: "
            + ", ".join(f"{form_id}:{language}" for form_id, language in sorted(unknown_selections))
        )
    for (form_id, language), url in pdf_selections.items():
        if language not in {"en", "fr"} or not isinstance(url, str) or not _official_url(url):
            raise ValueError(
                f"explicit PDF selection for {form_id}:{language} must be an official CRA HTTPS URL"
            )
    if limit is not None and limit < 1:
        raise ValueError("limit must be positive")
    if workers < 1 or workers > 12:
        raise ValueError("workers must be between 1 and 12")

    db_path = Path(database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    index_sources = {source.get("language"): source for source in inventory.get("sources", [])
                     if isinstance(source, dict) and source.get("language") in {"en", "fr"}}
    verified_rows: dict[str, dict[str, dict[str, str]]] = {}
    for language in {language for _, language, _ in todo}:
        source = index_sources.get(language)
        if not source or source.get("url") != INDEX_URLS[language]:
            raise ValueError(f"index inventory is missing the official {language} source record")
        source_path = Path(str(source.get("artifact_path", "")))
        try:
            source_bytes = source_path.read_bytes()
            source_digest = hashlib.sha256(source_bytes).hexdigest()
        except OSError as exc:
            raise ValueError(f"pinned {language} index snapshot is unavailable: {source_path}") from exc
        if source_digest != source.get("sha256"):
            raise ValueError(f"pinned {language} index snapshot hash mismatch")
        verified_rows[language] = {
            row["form_id"]: row for row in extract_form_index(
                source_bytes.decode("utf-8", errors="replace"), INDEX_URLS[language], language
            )
        }
    for entry, language, localized in todo:
        indexed = verified_rows[language].get(entry["form_id"])
        if not indexed:
            raise ValueError(f"form {entry['form_id']} is not present in the pinned {language} index")
        for key in ("title", "landing_url", "last_updated", "listed_status"):
            if localized.get(key) != indexed[key]:
                raise ValueError(
                    f"form {entry['form_id']} {language} {key} does not match its hash-pinned index snapshot"
                )
    with sqlite3.connect(db_path, timeout=90) as db:
        _ensure_harvest_schema(db)
        for language, source in index_sources.items():
            db.execute("""INSERT OR IGNORE INTO intake_index_snapshots
                (language,source_url,sha256,artifact_path,acquired_at,entry_count)
                VALUES(?,?,?,?,?,?)""",
                (language, source.get("url", ""), source.get("sha256", ""),
                 source.get("artifact_path"), source.get("acquired_at"), source.get("entry_count")))
    all_todo = list(todo)
    pending: list[tuple[dict[str, Any], str, dict[str, Any], tuple[Any, ...] | None]] = []
    skipped_complete = 0
    skipped_terminal = 0
    deferred_offline_unpinned = 0
    with sqlite3.connect(db_path, timeout=90) as db:
        _ensure_schema(db)
        current_stage_hashes = current_intake_stage_hashes(db)
        has_intake_documents = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_documents'"
        ).fetchone()
        if has_intake_documents:
            prior_rows = db.execute(
                "SELECT d.form_id,d.language,d.status,d.extractor_version,d.static_layout_version,"
                "d.landing_evidence_version,d.pdf_url,d.artifact_sha256,d.landing_sha256,"
                "d.pdf_selection_version,i.extractor_version,d.index_sha256,d.index_entry_sha256 "
                "FROM intake_discoveries d LEFT JOIN intake_documents i "
                "ON i.sha256=d.artifact_sha256"
            ).fetchall()
        else:
            prior_rows = db.execute(
                "SELECT form_id,language,status,extractor_version,static_layout_version,"
                "landing_evidence_version,pdf_url,artifact_sha256,landing_sha256,pdf_selection_version,NULL,index_sha256,index_entry_sha256 "
                "FROM intake_discoveries"
            ).fetchall()
    prior_by_key = {
        (row[0], row[1]): tuple(row[2:]) + (str(row[7]) in current_stage_hashes if row[7] else False,)
        for row in prior_rows
    }
    if landing_evidence_only:
        return _refresh_landing_evidence_batch(
            todo, prior_by_key, db_path, artifact_dir, current_stage_hashes,
            limit=limit, workers=workers, progress_callback=progress_callback,
        )
    for entry, language, localized in todo:
        previous = prior_by_key.get((entry["form_id"], language))
        complete_current, nonpdf_terminal_current = _current_discovery_state(
            previous, localized, include_static_layout,
        )
        selected_pdf = pdf_selections.get((entry["form_id"], language))
        purpose_source = purpose_sources.get((entry["form_id"], language))
        purpose_source_needs_refresh = False
        if purpose_source and previous and previous[5]:
            with sqlite3.connect(db_path) as db:
                found_purpose_source = db.execute(
                    "SELECT 1 FROM intake_document_purpose_sources WHERE sha256=? AND form_id=? "
                    "AND language=? AND source_url=? AND source_sha256=?",
                    (previous[5], entry["form_id"], language,
                     purpose_source["source_url"], purpose_source["source_sha256"]),
                ).fetchone()
            purpose_source_needs_refresh = found_purpose_source is None
        elif purpose_source:
            purpose_source_needs_refresh = True
        selection_needs_refresh = bool(
            selected_pdf and (not previous or previous[0] != "intake_complete" or previous[4] != selected_pdf)
        )
        if ((complete_current or nonpdf_terminal_current)
                and not selection_needs_refresh and not purpose_source_needs_refresh):
            skipped_terminal += 1
            if complete_current:
                skipped_complete += 1
            continue
        if (offline and previous and not previous[5]
                and previous[0] in {
                    "ambiguous_pdf_candidates", "low_confidence_pdf_candidate", "discovery_failed",
                }):
            # A stale decision without a pinned PDF cannot be re-evaluated
            # offline. Leave its saved discovery row intact and let the batch
            # advance to entries whose source artifacts are actually cached.
            deferred_offline_unpinned += 1
            continue
        pending.append((entry, language, localized, previous))

    # New forms increase corpus coverage; prioritize them over refreshing old
    # extractor versions during online runs. Offline runs retain inventory
    # order because unseen forms have no pinned page/PDF artifacts to replay.
    if not offline:
        pending.sort(key=lambda item: item[3] is not None)
    if limit is not None:
        pending = pending[:limit]

    if offline:
        missing: list[str] = []
        for entry, language, _, previous in pending:
            if not previous or not previous[6]:
                missing.append(f"{entry['form_id']}:{language}: no pinned landing-page hash")
                continue
            try:
                _cached_artifact_path(Path(artifact_dir) / "html", previous[6], ".html", "landing-page snapshot")
                if previous[0] == "intake_complete" and not landing_evidence_only:
                    if not previous[5]:
                        raise ValueError("no pinned PDF SHA-256")
                    _cached_artifact_path(Path(artifact_dir) / "pdf", previous[5], ".pdf", "PDF artifact")
            except ValueError as exc:
                missing.append(f"{entry['form_id']}:{language}: {exc}")
        if missing:
            raise ValueError("offline replay preflight failed: " + "; ".join(missing[:10]))

    def run_one(item: tuple[dict[str, Any], str, dict[str, Any]]) -> dict[str, Any]:
        entry, language, localized, previous = item
        row = _retry_transient_database_locks(lambda: _harvest_one(
            entry, language, localized, index_sources, db_path, artifact_dir,
            include_static_layout, previous, offline,
            selected_pdf_url=pdf_selections.get((entry["form_id"], language)),
            purpose_source=purpose_sources.get((entry["form_id"], language)),
        ))
        row["refresh_reason"] = (
            "index_entry_changed" if previous and previous[10] != _index_entry_fingerprint(localized)
            else "new_or_incomplete" if previous is None else "extractor_refresh"
        )
        return row

    result_rows_by_index: list[tuple[int, dict[str, Any]]] = []
    progress_status_counts: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_one, item): index for index, item in enumerate(pending)}
        for completed, future in enumerate(as_completed(futures), start=1):
            row = future.result()
            result_rows_by_index.append((futures[future], row))
            progress_status_counts[row["status"]] = progress_status_counts.get(row["status"], 0) + 1
            if progress_callback is not None:
                progress_callback({
                    "phase": "entry_saved",
                    "completed": completed,
                    "total": len(pending),
                    "form_id": row["form_id"],
                    "language": row["language"],
                    "status": row["status"],
                    "status_counts": dict(sorted(progress_status_counts.items())),
                })
    result_rows = [row for _, row in sorted(result_rows_by_index)]

    counts: dict[str, int] = {}
    for row in result_rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    with sqlite3.connect(db_path, timeout=90) as db:
        _ensure_schema(db)
        current_stage_hashes = current_intake_stage_hashes(db)
        has_intake_documents = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_documents'"
        ).fetchone()
        if has_intake_documents:
            coverage_rows = db.execute(
                "SELECT d.form_id,d.language,d.status,d.extractor_version,d.static_layout_version,"
                "d.landing_evidence_version,d.pdf_url,d.artifact_sha256,d.landing_sha256,"
                "d.pdf_selection_version,i.extractor_version,d.index_sha256,d.index_entry_sha256 "
                "FROM intake_discoveries d LEFT JOIN intake_documents i ON i.sha256=d.artifact_sha256"
            ).fetchall()
        else:
            coverage_rows = db.execute(
                "SELECT form_id,language,status,extractor_version,static_layout_version,"
                "landing_evidence_version,pdf_url,artifact_sha256,landing_sha256,pdf_selection_version,"
                "NULL,index_sha256,index_entry_sha256 FROM intake_discoveries"
            ).fetchall()
    coverage_by_key = {
        (row[0], row[1]): tuple(row[2:]) + (str(row[7]) in current_stage_hashes if row[7] else False,)
        for row in coverage_rows
    }
    outcome_counts: dict[str, int] = {}
    current_complete = 0
    current_terminal = 0
    for entry, language, localized in all_todo:
        saved = coverage_by_key.get((entry["form_id"], language))
        if not saved:
            outcome = "not_started"
        else:
            outcome = saved[0]
            is_complete, is_terminal = _current_discovery_state(saved, localized, include_static_layout)
            current_complete += int(is_complete)
            current_terminal += int(is_terminal)
        outcome_counts[outcome] = outcome_counts.get(outcome, 0) + 1
    coverage = {
        "indexed_form_languages": len(all_todo),
        "discovery_rows_present": len(all_todo) - outcome_counts.get("not_started", 0),
        "outcome_counts": outcome_counts,
        "current_intake_complete": current_complete,
        "current_terminal_nonpdf": current_terminal,
        "pending_refresh": len(all_todo) - current_complete - current_terminal,
    }
    return {"contract_version": "1", "operation": "harvest-cra-index", "requested": len(pending),
            "skipped_already_complete": skipped_complete, "skipped_terminal_outcomes": skipped_terminal,
            "deferred_offline_unpinned": deferred_offline_unpinned,
            "source_changed_refreshes": sum(row.get("refresh_reason") == "index_entry_changed" for row in result_rows),
            "workers": workers, "offline": offline,
            "refresh_scope": "landing_evidence_only" if landing_evidence_only else "full_intake",
            "status_counts": counts, "coverage": coverage,
            "results": result_rows, "database": str(db_path)}
