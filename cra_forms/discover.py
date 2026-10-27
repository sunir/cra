"""Deterministic discovery candidates from official CRA landing pages."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse


class _LandingPageParser(HTMLParser):
    def __init__(self, page_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.page_url = page_url
        self.main_seen = False
        self.in_main = False
        self.main_container_tag: str | None = None
        self.h1_parts: list[str] = []
        self.meta_description: str | None = None
        self.heading_parts: list[str] = []
        self.heading_level: int | None = None
        self.current_heading = ""
        self.anchor_href: str | None = None
        self.anchor_parts: list[str] = []
        self.paragraph_parts: list[str] | None = None
        self.paragraphs: list[str] = []
        self.link_contexts: list[dict[str, Any]] = []
        self.links: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = dict(attrs)
        if tag == "meta":
            name = (attributes.get("name") or attributes.get("property") or "").casefold()
            if name in {"description", "og:description", "dcterms.description"} and attributes.get("content"):
                self.meta_description = " ".join(attributes["content"].split())
        if tag == "main" or (
            not self.main_seen and tag in {"div", "section"} and attributes.get("id") == "wb-cont"
        ):
            self.main_seen = True
            self.in_main = True
            self.main_container_tag = tag
            return
        if self.main_seen and not self.in_main:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.heading_level = int(tag[1])
            self.heading_parts = []
        elif tag == "a" and attributes.get("href"):
            self.anchor_href = urljoin(self.page_url, attributes["href"])
            self.anchor_parts = []
        elif tag == "p":
            self.paragraph_parts = []
        if tag in {"p", "li"}:
            self.link_contexts.append({"tag": tag, "parts": [], "links": []})

    def handle_endtag(self, tag: str) -> None:
        if self.in_main and tag == self.main_container_tag:
            self.in_main = False
            return
        if self.main_seen and not self.in_main:
            return
        if self.heading_level is not None and tag == f"h{self.heading_level}":
            value = " ".join(" ".join(self.heading_parts).split())
            if self.heading_level == 1:
                self.h1_parts.append(value)
            self.current_heading = value
            self.heading_level = None
        elif tag == "a" and self.anchor_href:
            text = " ".join(" ".join(self.anchor_parts).split())
            if text:
                self.links.append({
                    "url": self.anchor_href,
                    "link_text": text,
                    "section_heading": self.current_heading,
                    "link_context": "",
                    "_in_main": self.in_main,
                })
                for context in self.link_contexts:
                    context["links"].append(len(self.links) - 1)
            self.anchor_href = None
        elif tag == "p" and self.paragraph_parts is not None:
            text = " ".join(" ".join(self.paragraph_parts).split())
            if text:
                self.paragraphs.append(text)
            self.paragraph_parts = None
        if tag in {"p", "li"}:
            for index in range(len(self.link_contexts) - 1, -1, -1):
                context = self.link_contexts[index]
                if context["tag"] == tag:
                    text = " ".join(" ".join(context["parts"]).split())
                    for link_index in context["links"]:
                        self.links[link_index]["link_context"] = text
                    del self.link_contexts[index:]
                    break

    def handle_data(self, data: str) -> None:
        if self.heading_level is not None:
            self.heading_parts.append(data)
        if self.anchor_href:
            self.anchor_parts.append(data)
        if self.paragraph_parts is not None:
            self.paragraph_parts.append(data)
        for context in self.link_contexts:
            context["parts"].append(data)


def landing_page_purpose_candidate(
    meta_description: str | None, paragraphs: list[str],
) -> str | None:
    """Return a sourced purpose candidate while excluding generic PDF instructions."""
    excluded_prefix = re.compile(
        r"(?:this form is also available|you must download|you can order alternate formats|"
        r"you can order digital audio|you can order[^.!?]*(?:audio|electronic text|braille|large print)|"
        r"use your preferred screen reader|"
        r"use your screen reader|listen to the e-text|listen to the electronic text|"
        r"you must use acrobat reader|you must download and open fillable pdfs|"
        r"download and save|open the downloaded|vous devez télécharger|vous devez telecharger|"
        r"ce formulaire est aussi offert|ce formulaire est aussi disponible|"
        r"ce formulaire est également disponible|ce formulaire est egalement disponible|"
        r"vous pouvez commander des formats de substitution|"
        r"vous pouvez commander[^.!?]*(?:audio|texte électronique|texte electronique|braille|gros caractères|gros caracteres)|"
        r"vous pouvez commander le formulaire en d'autres formats|"
        r"vous pouvez commander le formulaire en d’autres formats|"
        r"vous pouvez commander des versions audio|utilisez votre lecteur d’écran préféré|"
        r"utilisez votre lecteur d'ecran prefere|utilisez le lecteur d’écran de votre choix|"
        r"utilisez le lecteur d’écran de votre choix|utilisez le lecteur d'écran de votre choix|"
        r"écoutez le fichier en format électronique|"
        r"ecoutez le fichier en format electronique|"
        r"pour écouter le fichier texte électronique|pour ecouter le fichier texte electronique|"
        r"téléchargez et enregistrez|telechargez et enregistrez|"
        r"ouvrez le fichier téléchargé|ouvrez le fichier telecharge)\b", re.I,
    )
    if meta_description and meta_description.strip():
        normalized_meta = " ".join(meta_description.split())
        if not excluded_prefix.match(normalized_meta):
            return normalized_meta
    return next((
        " ".join(paragraph.split()) for paragraph in paragraphs
        if paragraph.strip() and not excluded_prefix.match(paragraph)
    ), None)


def _official_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").casefold()
    return parsed.scheme == "https" and (
        host == "canada.ca" or host.endswith(".canada.ca")
        or host == "cra-arc.gc.ca" or host.endswith(".cra-arc.gc.ca")
    )


def manifest_from_discovery_page(
    page: dict[str, Any],
    role: str,
    edition: str,
    source_url: str,
) -> dict[str, Any]:
    """Create an ingestion manifest from one explicit landing-page PDF candidate."""
    if page.get("operation") != "discover":
        raise ValueError("page must be a one-page discovery result")
    seed = page.get("seed")
    if not isinstance(seed, dict):
        raise ValueError("discovery page must contain a seed object")
    form_id = seed.get("form_id")
    family = seed.get("family")
    language = seed.get("language")
    if not isinstance(form_id, str) or not form_id.strip() or family not in {"T1", "T2"}:
        raise ValueError("discovery page form identity is invalid")
    if language not in {"en", "fr"}:
        raise ValueError("discovery page language is invalid")
    if role not in {"return", "supporting_input", "schedule", "instruction"}:
        raise ValueError("role must be return, supporting_input, schedule, or instruction")
    if not isinstance(edition, str) or not edition.strip():
        raise ValueError("edition must be non-empty")
    if not isinstance(seed.get("url"), str) or not _official_url(seed["url"]):
        raise ValueError("discovery page source must be an official HTTPS CRA URL")
    resources = page.get("resources")
    if not isinstance(resources, list):
        raise ValueError("discovery page must contain a resources array")
    if not isinstance(source_url, str):
        raise ValueError("source URL must be a string")
    candidates = [
        resource for resource in resources if isinstance(resource, dict)
        if resource.get("url") == source_url
        and resource.get("resource_kind") in {"fillable_pdf_candidate", "standard_print_pdf_candidate"}
    ]
    if len(candidates) != 1 or not _official_url(source_url) or not urlparse(source_url).path.lower().endswith(".pdf"):
        raise ValueError("source URL must select exactly one official fillable or standard-print PDF candidate")
    metadata = page.get("page_metadata")
    if not isinstance(metadata, dict):
        raise ValueError("discovery page must contain metadata candidates")
    title = metadata.get("title_candidate")
    purpose = metadata.get("purpose_candidate")
    if not isinstance(title, str) or not title.strip():
        raise ValueError(f"{form_id} {language} landing page has no title candidate")
    purpose_resolved = isinstance(purpose, str) and bool(purpose.strip())
    if not purpose_resolved:
        purpose = ""
    source_hash = seed.get("sha256")
    source_artifact = seed.get("artifact_path")
    if (
        not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash)
        or not isinstance(source_artifact, str) or not source_artifact.strip()
    ):
        raise ValueError("landing-page discovery is missing its snapshot hash or path")
    try:
        snapshot_bytes = Path(source_artifact).read_bytes()
    except OSError as exc:
        raise ValueError(f"landing-page snapshot is unavailable: {source_artifact}") from exc
    if hashlib.sha256(snapshot_bytes).hexdigest() != source_hash:
        raise ValueError(f"landing-page snapshot hash mismatch: {source_artifact}")
    extraction_methods = {
        "title": "landing-page-h1-v1",
        "purpose": "landing-page-purpose-v1",
    }
    localization_sources = [
        {
            "metadata_key": key,
            "source_url": seed["url"],
            "source_sha256": source_hash,
            "source_text": text,
            "extraction_method": extraction_methods[key],
            "artifact_path": source_artifact,
        }
        for key, text in (("title", title), ("purpose", purpose)) if text
    ]
    manifest = {
        "form_id": form_id,
        "family": family,
        "role": role,
        "title": title,
        "purpose": purpose,
        "purpose_status": "source_text_candidate" if purpose_resolved else "unresolved",
        "landing_url": seed["url"],
        "source_url": source_url,
        "resource_kind": candidates[0]["resource_kind"],
        "language": language,
        "edition": edition,
        "localization_sources": localization_sources,
        "resource_link_text": candidates[0].get("link_text", ""),
        "resource_link_context": candidates[0].get("link_context", ""),
    }
    acquired_at = seed.get("acquired_at")
    if acquired_at:
        manifest["acquired_at"] = acquired_at
    return manifest


def manifest_from_t2_schedule_inventory(
    inventory: dict[str, Any],
    form_id: str,
    language: str,
    edition: str,
    source_url: str,
) -> dict[str, Any]:
    """Create a schedule manifest from one page in a bilingual T2 inventory."""
    if inventory.get("operation") != "discover_t2_schedule_inventory":
        raise ValueError("inventory must come from T2 schedule discovery")
    matches = [item for item in inventory.get("schedules", []) if item.get("form_id") == form_id]
    if len(matches) != 1:
        raise ValueError(f"inventory must contain exactly one schedule {form_id}")
    page_record = matches[0].get("languages", {}).get(language, {})
    page = page_record.get("landing_page")
    if page_record.get("status") == "not_published_by_cra":
        raise ValueError(f"{form_id} is not published by CRA and has no fillable PDF manifest")
    if page_record.get("status") != "landing_page_discovered" or not isinstance(page, dict):
        raise ValueError(f"{form_id} has no discovered {language} landing page")
    seed = page.get("seed", {})
    if seed.get("form_id") != form_id or seed.get("family") != "T2" or seed.get("language") != language:
        raise ValueError("discovered schedule identity does not match the requested form and language")
    return manifest_from_discovery_page(page, "schedule", edition, source_url)


def _resource_kind(url: str, text: str, section: str) -> str:
    path = urlparse(url).path.casefold()
    text_label = text.casefold()
    section_label = section.casefold()
    label = f"{text_label} {section_label}"
    if path.endswith(".pdf"):
        if any(term in text_label for term in ("large print", "gros caractères")):
            return "large_print_pdf_candidate"
        if any(term in text_label for term in (
            "standard print", "pdf standard", "caractères standards", "print and fill"
        )):
            return "standard_print_pdf_candidate"
        if any(term in text_label for term in ("fillable", "à remplir", "remplissable")):
            return "fillable_pdf_candidate"
        if any(term in label for term in ("download and fill out", "téléchargez le formulaire et remplissez")):
            return "fillable_pdf_candidate"
        return "pdf_candidate"
    if path.endswith((".txt", ".rtf")) or "e-text" in label or "texte électronique" in label:
        return "accessible_text_candidate"
    if "/tax-packages" in path or "/trousses-impot" in path or "trousse-generale-impot" in path:
        return "package_page_candidate"
    if "/forms/" in path or "/formulaires/" in path:
        return "form_landing_page_candidate"
    if "/publications/" in path or any(word in label for word in ("guide", "worksheet", "instructions")):
        return "guide_or_worksheet_candidate"
    return "related_official_page_candidate"


def _candidate_form_id(url: str) -> str | None:
    path = urlparse(url).path.rstrip("/")
    name = path.rsplit("/", 1)[-1]
    if name.casefold().endswith(".html"):
        name = name[:-5]
    return name.upper() if name and name.casefold() not in {"index", "forms", "formulaires"} else None


_T1_PACKAGE_REGION_ALIASES = {
    "ALBERTA": "ALBERTA",
    "BRITISH-COLUMBIA": "BRITISH-COLUMBIA",
    "COLOMBIE-BRITANNIQUE": "BRITISH-COLUMBIA",
    "MANITOBA": "MANITOBA",
    "NEW-BRUNSWICK": "NEW-BRUNSWICK",
    "NOUVEAU-BRUNSWICK": "NEW-BRUNSWICK",
    "NEWFOUNDLAND-LABRADOR": "NEWFOUNDLAND-LABRADOR",
    "TERRE-NEUVE-LABRADOR": "NEWFOUNDLAND-LABRADOR",
    "NORTHWEST-TERRITORIES": "NORTHWEST-TERRITORIES",
    "TERRITOIRES-NORD-OUEST": "NORTHWEST-TERRITORIES",
    "NOVA-SCOTIA": "NOVA-SCOTIA",
    "NOUVELLE-ECOSSE": "NOVA-SCOTIA",
    "NUNAVUT": "NUNAVUT",
    "ONTARIO": "ONTARIO",
    "PRINCE-EDWARD-ISLAND": "PRINCE-EDWARD-ISLAND",
    "ILE-PRINCE-EDOUARD": "PRINCE-EDWARD-ISLAND",
    "QUEBEC": "QUEBEC",
    "SASKATCHEWAN": "SASKATCHEWAN",
    "YUKON": "YUKON",
    "NON-RESIDENTS": "NON-RESIDENTS",
}


def extract_landing_page(
    html: str,
    page_url: str,
    *,
    form_id: str,
    family: str,
    language: str,
    seed_kind: str = "form_landing_page",
    artifact_path: str | None = None,
    acquired_at: str | None = None,
) -> dict[str, Any]:
    """Extract a review-required resource inventory from one CRA page snapshot."""
    if not page_url.startswith("https://") or not _official_url(page_url):
        raise ValueError("discovery seed must be an official HTTPS CRA URL")
    if family not in {"T1", "T2"}:
        raise ValueError("family must be T1 or T2")
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    if seed_kind not in {"form_landing_page", "package_landing_page", "guide_landing_page"}:
        raise ValueError("unsupported discovery seed kind")
    if not form_id.strip():
        raise ValueError("form_id is required to anchor discovery candidates")

    parser = _LandingPageParser(page_url)
    parser.feed(html)
    parser.close()
    title = parser.h1_parts[0] if parser.h1_parts else None
    purpose = landing_page_purpose_candidate(parser.meta_description, parser.paragraphs)
    resources = []
    seen: set[str] = set()
    for link in parser.links:
        if parser.main_seen and not link["_in_main"]:
            continue
        url = link["url"]
        if not _official_url(url) or url in seen:
            continue
        seen.add(url)
        resource = {
            "url": url,
            "link_text": link["link_text"],
            "section_heading": link["section_heading"],
            "link_context": link["link_context"],
            "resource_kind": _resource_kind(url, link["link_text"], link["section_heading"]),
            "review_status": "discovery_candidate",
        }
        if resource["resource_kind"] == "form_landing_page_candidate":
            resource["candidate_form_id"] = _candidate_form_id(url)
        elif resource["resource_kind"] == "package_page_candidate":
            package_id = _candidate_form_id(url)
            if package_id in _T1_PACKAGE_REGION_ALIASES:
                resource["candidate_form_id"] = _T1_PACKAGE_REGION_ALIASES[package_id]
        resources.append(resource)
    return {
        "contract_version": "1",
        "operation": "discover",
        "status": "catalogued_review_required",
        "scope": "one_official_landing_page",
        "seed": {
            "form_id": form_id,
            "family": family,
            "language": language,
            "seed_kind": seed_kind,
            "url": page_url,
            "sha256": hashlib.sha256(html.encode("utf-8")).hexdigest(),
            "artifact_path": artifact_path,
            "acquired_at": acquired_at,
        },
        "page_metadata": {
            "title_candidate": title,
            "purpose_candidate": purpose,
            "metadata_status": "source_text_candidate",
        },
        "resources": resources,
        "issues": [] if title and purpose else [
            issue for condition, issue in (
                (not title, "page_title_not_extracted"),
                (not purpose, "page_purpose_not_extracted"),
            ) if condition
        ],
    }


def discover_landing_page(
    page_url: str,
    artifact_dir: Path | str,
    *,
    expected_sha256: str | None = None,
    **context: Any,
) -> dict[str, Any]:
    """Fetch/hash-store a CRA landing page and return its extracted candidates."""
    from .fetch import fetch_html

    if not _official_url(page_url):
        raise ValueError("discovery seed must be an official HTTPS CRA URL")
    path, digest = fetch_html(page_url, artifact_dir, expected_sha256)
    html = path.read_text(encoding="utf-8", errors="replace")
    if context.get("acquired_at") is None:
        context["acquired_at"] = datetime.now(timezone.utc).date().isoformat()
    result = extract_landing_page(
        html, page_url, artifact_path=str(path), **context
    )
    result["seed"]["sha256"] = digest
    result["seed"]["byte_size"] = path.stat().st_size
    return result


def crawl_landing_pages(
    page_url: str,
    artifact_dir: Path | str,
    *,
    form_id: str,
    family: str,
    language: str,
    seed_kind: str = "package_landing_page",
    max_pages: int = 25,
    max_depth: int = 1,
    follow_package_pages: bool = False,
    snapshot_manifest: dict[str, Any] | None = None,
    offline: bool = False,
) -> dict[str, Any]:
    """Follow bounded, same-language official form-page links from one seed."""
    if max_pages < 1 or max_pages > 100:
        raise ValueError("max_pages must be between 1 and 100")
    if max_depth < 0 or max_depth > 5:
        raise ValueError("max_depth must be between 0 and 5")
    if not _official_url(page_url):
        raise ValueError("discovery seed must be an official HTTPS CRA URL")
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    stored: dict[str, dict[str, Any]] = {}
    for page in (snapshot_manifest or {}).get("pages", []):
        discovery = page.get("discovery", page)
        seed = discovery.get("seed", {})
        if seed.get("url"):
            stored[seed["url"]] = seed

    def same_language(url: str) -> bool:
        segments = [part.casefold() for part in urlparse(url).path.split("/") if part]
        source_language = next((part for part in segments if part in {"en", "fr"}), None)
        return source_language is None or source_language == language

    queue: list[tuple[str, str, str, int, str | None]] = [
        (page_url, form_id, seed_kind, 0, None)
    ]
    visited: set[str] = set()
    pages: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []
    issues: list[dict[str, str]] = []
    while queue and len(visited) < max_pages:
        url, page_form_id, page_seed_kind, depth, parent_url = queue.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            source = stored.get(url)
            if source:
                source_path = Path(source["artifact_path"])
                raw = source_path.read_bytes()
                digest = hashlib.sha256(raw).hexdigest()
                if digest != source["sha256"]:
                    raise ValueError(f"snapshot hash mismatch: {url}")
                result = extract_landing_page(
                    raw.decode("utf-8", errors="replace"), url,
                    form_id=page_form_id, family=family, language=language,
                    seed_kind=page_seed_kind, artifact_path=str(source_path),
                    acquired_at=source.get("acquired_at"),
                )
                result["seed"]["sha256"] = digest
                result["seed"]["byte_size"] = len(raw)
            elif offline:
                raise ValueError(f"offline snapshot not supplied: {url}")
            else:
                result = discover_landing_page(
                    url, artifact_dir, form_id=page_form_id, family=family,
                    language=language, seed_kind=page_seed_kind,
                )
            pages.append({
                "parent_url": parent_url,
                "depth": depth,
                "discovery": result,
            })
        except (OSError, ValueError) as exc:
            issues.append({"url": url, "code": "page_discovery_failed", "message": str(exc)})
            continue

        for resource in result["resources"]:
            resource_kind = resource["resource_kind"]
            is_form_page = resource_kind == "form_landing_page_candidate"
            candidate_id = resource.get("candidate_form_id")
            is_package_page = (
                follow_package_pages
                and resource_kind == "package_page_candidate"
                and candidate_id in set(_T1_PACKAGE_REGION_ALIASES.values())
            )
            if not (is_form_page or is_package_page):
                continue
            target = resource["url"]
            target_identity = target.split("#", 1)[0]
            source_identity = url.split("#", 1)[0]
            status = "queued"
            if follow_package_pages and target_identity == source_identity and target != source_identity:
                status = "same_page_fragment_skipped"
            elif not same_language(target):
                status = "cross_language_link_skipped"
            elif (target_identity if follow_package_pages else target) in {
                item.split("#", 1)[0] if follow_package_pages else item for item in visited
            } or any(
                (item[0].split("#", 1)[0] if follow_package_pages else item[0])
                == (target_identity if follow_package_pages else target)
                for item in queue
            ):
                status = "already_queued_or_seen"
            elif depth >= max_depth:
                status = "depth_limit_reached"
            elif not resource.get("candidate_form_id"):
                status = "candidate_identity_unresolved"
            elif len(visited) + len(queue) >= max_pages:
                status = "page_limit_reached"
                issues.append({
                    "url": target, "code": "page_limit_reached",
                    "message": f"crawl stopped at max_pages={max_pages}",
                })
            else:
                child_seed_kind = "form_landing_page"
                if is_package_page:
                    candidate_id = f"{form_id}-REGION-{candidate_id}"
                    child_seed_kind = "package_landing_page"
                queued_url = target_identity if follow_package_pages else target
                queue.append((queued_url, candidate_id, child_seed_kind, depth + 1, url))
            edges.append({
                "source_url": url,
                "target_url": target,
                "candidate_form_id": resource.get("candidate_form_id") or "",
                "link_text": resource["link_text"],
                "section_heading": resource["section_heading"],
                "link_context": resource["link_context"],
                "status": status,
            })
    if queue:
        issues.append({
            "url": queue[0][0], "code": "page_limit_reached",
            "message": f"crawl stopped at max_pages={max_pages}",
        })
    if offline and snapshot_manifest is not None:
        supplied_urls = set(stored)
        missing = sorted(visited - supplied_urls)
        if missing:
            issues.extend({"url": url, "code": "offline_snapshot_missing", "message": "No source snapshot was supplied"}
                          for url in missing)
    result = {
        "contract_version": "1",
        "operation": "discover_crawl",
        "status": "catalogued_review_required" if not issues else "partial_review_required",
        "scope": (
            "bounded_same_language_package_and_form_page_crawl"
            if follow_package_pages else "bounded_same_language_form_page_crawl"
        ),
        "max_pages": max_pages,
        "max_depth": max_depth,
        "pages": pages,
        "edges": edges,
        "issues": issues,
    }
    if follow_package_pages:
        result["follow_package_pages"] = True
    return result


class _TextOnlyParser(HTMLParser):
    """Collect visible text from pinned official HTML for evidence checks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self.parts).replace("\xa0", " ").split())


def apply_schedule_publication_evidence(
    inventory: dict[str, Any], publication_evidence: dict[str, Any],
) -> dict[str, Any]:
    """Attach hash-checked bilingual evidence for an intentionally unpublished schedule."""
    if publication_evidence.get("contract_version") != "1":
        raise ValueError("publication evidence contract_version must be 1")
    form_id = publication_evidence.get("form_id")
    if publication_evidence.get("publication_status") != "not_published_by_cra":
        raise ValueError("publication evidence status must be not_published_by_cra")
    if publication_evidence.get("template_type") != "taxpayer_prepared_attachment":
        raise ValueError("unpublished schedule must be classified as a taxpayer_prepared_attachment")
    if publication_evidence.get("fillable_pdf_available") is not False:
        raise ValueError("unpublished schedule evidence must state that no fillable PDF is available")
    if publication_evidence.get("fields") != []:
        raise ValueError("unpublished schedule evidence cannot claim CRA PDF fields")
    if set(publication_evidence.get("localizations", {})) != {"en", "fr"}:
        raise ValueError("publication evidence requires English and French localizations")
    matches = [item for item in inventory.get("schedules", []) if item.get("form_id") == form_id]
    if len(matches) != 1:
        raise ValueError(f"inventory must contain exactly one schedule {form_id}")

    verified: dict[str, dict[str, Any]] = {}
    for language in ("en", "fr"):
        localization = publication_evidence["localizations"][language]
        source_evidence = {}
        for role in ("availability_source", "calculation_source", "return_line_source"):
            source = localization.get(role)
            if not isinstance(source, dict):
                raise ValueError(f"{form_id} {language} lacks {role}")
            url = source.get("url", "")
            digest = source.get("sha256", "")
            path = Path(source.get("artifact_path", ""))
            excerpt = " ".join(source.get("evidence_text", "").split())
            if not _official_url(url) or not re.fullmatch(r"[a-f0-9]{64}", digest) or not excerpt:
                raise ValueError(f"{form_id} {language} {role} has invalid source provenance")
            raw = path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError(f"{form_id} {language} {role} snapshot hash mismatch")
            parser = _TextOnlyParser()
            parser.feed(raw.decode("utf-8", errors="replace"))
            visible = parser.text().casefold()
            if excerpt.casefold() not in visible:
                raise ValueError(f"{form_id} {language} {role} excerpt is absent from its source")
            compact = re.sub(r"\s+", "", visible)
            required_claims = {
                "availability_source": (
                    ("doesnotpublish", "schedule92") if language == "en"
                    else ("nepubliepas", "annexe92")
                ),
                "calculation_source": (
                    ("25%", "additionaltaxon authorizedforeignbanks".replace(" ", "")) if language == "en"
                    else ("25%", "impôtsupplémentairedesbanquesétrangèresautorisées".replace(" ", ""))
                ),
                "return_line_source": ("line727",) if language == "en" else ("ligne727",),
            }[role]
            if any(claim not in compact for claim in required_claims):
                raise ValueError(f"{form_id} {language} {role} does not substantiate its declared claim")
            source_evidence[role] = {
                "url": url, "sha256": digest, "artifact_path": str(path),
                "evidence_text": excerpt,
            }
        verified[language] = {
            "title": localization.get("title"),
            "purpose": localization.get("purpose"),
            "sources": source_evidence,
            "rule_status": localization.get("rule_status"),
        }
        if not verified[language]["title"] or not verified[language]["purpose"]:
            raise ValueError(f"{form_id} {language} needs a sourced title and purpose")
        if verified[language]["rule_status"] != "written_only":
            raise ValueError(f"{form_id} rules must remain written_only")

    item = matches[0]
    item["status"] = "not_published_by_cra"
    item["publication_evidence"] = {
        "publication_status": "not_published_by_cra",
        "template_type": publication_evidence.get("template_type"),
        "fillable_pdf_available": False,
        "fields": [],
        "localizations": verified,
    }
    for language in ("en", "fr"):
        item["languages"][language] = {
            "status": "not_published_by_cra",
            "fillable_pdf_available": False,
            "title_candidate": verified[language]["title"],
            "purpose_candidate": verified[language]["purpose"],
            "publication_sources": verified[language]["sources"],
        }
        for reference in item.get("source_references", {}).get(language, []):
            reference["resolution_status"] = "target_not_published_by_cra"
    inventory["issues"] = [
        issue for issue in inventory.get("issues", [])
        if not (issue.get("form_id") == form_id and issue.get("code") == "not_listed_in_official_index")
    ]
    return inventory
def discover_t2_schedule_inventory(
    database: Path | str,
    index_manifests: dict[str, dict[str, Any]],
    artifact_dir: Path | str,
    *,
    snapshot_manifest: dict[str, Any] | None = None,
    offline: bool = False,
    publication_evidence: dict[str, Any] | None = None,
    include_all_indexed_schedules: bool = False,
) -> dict[str, Any]:
    """Join T2 references, optionally broadened by CRA's indexed schedule pages."""
    import sqlite3
    from concurrent.futures import ThreadPoolExecutor

    if set(index_manifests) != {"en", "fr"}:
        raise ValueError("English and French schedule index manifests are required")
    for language, index in index_manifests.items():
        seed = index.get("seed", {})
        if index.get("operation") != "discover" or seed.get("language") != language or seed.get("family") != "T2":
            raise ValueError(f"{language} index manifest has the wrong discovery operation or language")
        if (
            not _official_url(seed.get("url", ""))
            or not re.fullmatch(r"[a-f0-9]{64}", seed.get("sha256", ""))
        ):
            raise ValueError(f"{language} index manifest lacks official source provenance")
        if seed.get("artifact_path"):
            index_bytes = Path(seed["artifact_path"]).read_bytes()
            if hashlib.sha256(index_bytes).hexdigest() != seed["sha256"]:
                raise ValueError(f"{language} schedule index snapshot hash mismatch")

    prior_pages: dict[str, dict[str, Any]] = {}
    for page in (snapshot_manifest or {}).get("schedules", []):
        for language, record in page.get("languages", {}).items():
            discovery = record.get("landing_page")
            if discovery and discovery.get("seed", {}).get("url"):
                prior_pages[discovery["seed"]["url"]] = discovery["seed"]

    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        raw_dependencies = db.execute(
            "SELECT target_form_id_candidate, language, relationship, logic_status, "
            "resolution_status, source_sha256, source_page_index, evidence_text, extraction_method "
            "FROM document_dependencies WHERE source_form_id='T2' "
            "ORDER BY target_form_id_candidate, language, source_page_index, evidence_text"
        ).fetchall()
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in raw_dependencies:
        if row["language"] not in {"en", "fr"}:
            continue
        grouped.setdefault(row["target_form_id_candidate"], {}).setdefault(row["language"], []).append(dict(row))
    index_resources: dict[str, dict[str, dict[str, Any]]] = {}
    index_sources = {}
    for language, index in index_manifests.items():
        index_sources[language] = {
            "url": index["seed"]["url"], "sha256": index["seed"]["sha256"],
            "artifact_path": index["seed"].get("artifact_path"),
        }
        by_id: dict[str, dict[str, Any]] = {}
        for resource in index.get("resources", []):
            candidate = resource.get("candidate_form_id")
            if candidate and candidate.startswith("T2SCH") and resource["resource_kind"] == "form_landing_page_candidate":
                if not _official_url(resource.get("url", "")) or _candidate_form_id(resource["url"]) != candidate:
                    raise ValueError(f"{language} index entry identity does not match its official form URL")
                by_id.setdefault(candidate, resource)
        index_resources[language] = by_id

    referenced_ids = set(grouped)
    if include_all_indexed_schedules:
        for resources in index_resources.values():
            for form_id in resources:
                grouped.setdefault(form_id, {})
    if not grouped:
        raise ValueError("database contains no sourced T2 schedule references or indexed schedule pages")

    def obtain_page(form_id: str, language: str, resource: dict[str, Any]) -> dict[str, Any]:
        url = resource["url"]
        prior = prior_pages.get(url)
        if prior:
            source_path = Path(prior["artifact_path"])
            raw = source_path.read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != prior["sha256"]:
                raise ValueError(f"snapshot hash mismatch: {url}")
            discovery = extract_landing_page(
                raw.decode("utf-8", errors="replace"), url,
                form_id=form_id, family="T2", language=language,
                seed_kind="form_landing_page", artifact_path=str(source_path),
                acquired_at=prior.get("acquired_at"),
            )
            discovery["seed"]["sha256"] = digest
            discovery["seed"]["byte_size"] = len(raw)
        elif offline:
            raise ValueError(f"offline snapshot not supplied: {url}")
        else:
            discovery = discover_landing_page(
                url, artifact_dir, form_id=form_id, family="T2", language=language,
                seed_kind="form_landing_page",
            )
        return {
            "status": "landing_page_discovered",
            "index_link_text": resource["link_text"],
            "index_link_context": resource.get("link_context", ""),
            "landing_page": discovery,
        }

    jobs = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for form_id in grouped:
            for language in ("en", "fr"):
                resource = index_resources[language].get(form_id)
                if resource:
                    jobs[(form_id, language)] = pool.submit(obtain_page, form_id, language, resource)

        schedules: list[dict[str, Any]] = []
        issues: list[dict[str, str]] = []
        for form_id, references in sorted(grouped.items()):
            languages: dict[str, dict[str, Any]] = {}
            for language in ("en", "fr"):
                resource = index_resources[language].get(form_id)
                if not resource:
                    languages[language] = {"status": "not_listed_in_official_index"}
                    issues.append({
                        "form_id": form_id, "language": language, "url": index_sources[language]["url"],
                        "code": "not_listed_in_official_index",
                        "message": f"{form_id} has no form landing-page link in the supplied CRA index",
                    })
                    continue
                try:
                    languages[language] = jobs[(form_id, language)].result()
                    discovery = languages[language]["landing_page"]
                    for code in discovery.get("issues", []):
                        issues.append({
                            "form_id": form_id, "language": language,
                            "url": resource["url"], "code": code,
                            "message": "landing page metadata candidate was not extracted",
                        })
                except (OSError, ValueError) as exc:
                    languages[language] = {"status": "landing_page_fetch_failed", "url": resource["url"]}
                    issues.append({"form_id": form_id, "language": language, "url": resource["url"], "message": str(exc)})
            schedules.append({
                "form_id": form_id,
                "status": "discovered" if any(x.get("status") == "landing_page_discovered" for x in languages.values()) else "unresolved",
                "discovery_basis": (
                    "t2_return_reference" if form_id in referenced_ids else "official_index_entry"
                ),
                "source_references": references,
                "languages": languages,
            })
    if include_all_indexed_schedules:
        scope = "T2_return_references_and_bilingual_official_index_entries"
    else:
        scope = "T2_return_schedule_references_joined_to_bilingual_official_indexes"
    result = {
        "contract_version": "1", "operation": "discover_t2_schedule_inventory",
        "status": "catalogued_review_required" if not issues else "partial_review_required",
        "scope": scope,
        "index_sources": index_sources, "schedules": schedules, "issues": issues,
    }
    if publication_evidence is not None:
        result = apply_schedule_publication_evidence(result, publication_evidence)
    return result
