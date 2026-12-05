from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from .batch import ingest_tree
from .catalog import describe_form
from .compare import compare_editions
from .discover import (
    crawl_landing_pages, discover_landing_page, discover_t2_schedule_inventory,
    extract_landing_page, manifest_from_discovery_page, manifest_from_t2_schedule_inventory,
)
from .fetch import fetch_html, fetch_pdf
from .geometry_ingest import (
    ingest_pdfjs_xfa_geometry, ingest_pdfjs_xfa_geometry_batch,
    ingest_pdfjs_xfa_geometry_batch_generic,
    ingest_pdfjs_xfa_geometry_discovery_generic,
    promote_intake_xfa_geometry,
)
from .guide_ingest import ingest_guide_html
from .index_discovery import discover_cra_form_index
from .ingest import ingest_pdf
from .layout_profile import describe_layout_profile, ingest_layout_profile
from .override_migration import draft_mapping_override_migration
from .pdf_safety import SignedPdfUnsupportedError
from .generic_intake import describe_intake, ingest_unclassified_pdf, load_intake_ocr_spans
from .intake_coverage import intake_coverage_report
from .generic_runtime import (
    fill_intake_cells, fill_intake_document, fill_intake_fields, fill_intake_xfa_fields,
    read_intake_cells, read_intake_document, read_intake_fields, read_intake_xfa_fields,
)
from .bilingual_static_pairs import (
    draft_bilingual_static_mappings, suggest_bilingual_static_pairs,
)
from .bilingual_pdf_rules import (
    suggest_bilingual_pdf_rule_index_pairs, suggest_bilingual_pdf_rule_pairs,
)
from .bilingual_pdf_rule_review import review_bilingual_pdf_rule_pairs
from .bilingual_xfa_pairs import (
    build_bilingual_xfa_fill_request, draft_bilingual_xfa_index_mappings,
    draft_bilingual_xfa_mappings,
    persist_bilingual_xfa_mapping_draft, persist_bilingual_xfa_pair_report,
    suggest_bilingual_xfa_index_pairs, suggest_bilingual_xfa_pairs,
)
from .bilingual_xfa_review import review_bilingual_xfa_mapping_draft
from .harvest_index import (
    harvest_index_pdfs, intake_cra_landing_page, load_purpose_source_map,
)
from .package import describe_package
from .package_runtime import fill_package
from .pipeline import (
    ingest_discovered_page, ingest_discovery_crawl, ingest_package_crawl,
    ingest_t2_schedule_inventory, t2_inventory_plan_from_manifests, t2_inventory_candidate_plan,
)
from .reconcile_discovery import reconcile_cra_form_index
from .report import catalog_report
from .runtime import fill_form, read_form
from .schema_validation import validate_contract
from .static_runtime import fill_static_form, read_static_form
from .bbox_ingest import import_bbox_field_report, import_bbox_handoff
from .bbox_ingest import import_bbox_field_report
from .static_discovery import (
    EXTRACTOR_VERSION as STATIC_LAYOUT_EXTRACTOR_VERSION,
    apply_static_layout_mappings, discover_static_layout,
    persist_static_layout_discovery, reclassify_static_layout_types,
    review_static_field_candidates,
)
from .static_crosswalk import draft_static_mapping_request, suggest_static_semantic_crosswalk
from .xfa_crosswalk import suggest_xfa_crosswalk
from .xfa_mapping_draft import draft_xfa_mapping_proposal, draft_xfa_mapping_queue
from .xfa_mapping_review import merge_reviewed_xfa_fragment, review_xfa_mapping_proposal
from .xfa_mapping_reuse import suggest_bilingual_xfa_mapping_reuse
from .xfa_read_audit import audit_xfa_reads


def _error_code(exc: Exception) -> str:
    """Return a stable machine code; human-readable messages may evolve."""
    if isinstance(exc, SignedPdfUnsupportedError):
        return "SIGNED_PDF_UNSUPPORTED"
    if isinstance(exc, json.JSONDecodeError):
        return "INVALID_JSON"
    if isinstance(exc, sqlite3.Error):
        return "DATABASE_ERROR"
    if isinstance(exc, OSError):
        return "FILE_IO_ERROR"
    if isinstance(exc, ValueError):
        return "INVALID_INPUT"
    return "COMMAND_FAILED"


def _emit_error(exc: Exception, operation: str) -> None:
    error = {"code": _error_code(exc), "message": str(exc)}
    if isinstance(exc, SignedPdfUnsupportedError):
        error["capability_status"] = "signed_pdf_unsupported"
        error["signature_evidence"] = exc.signature_evidence
    field_accounting = getattr(exc, "field_accounting", None)
    if field_accounting is not None:
        error["field_accounting"] = field_accounting
    print(json.dumps({
        "contract_version": "1",
        "operation": operation,
        "error": error,
    }, ensure_ascii=False, sort_keys=True), file=sys.stderr)


def _validate_generic_runtime_result(result: dict) -> None:
    schema_path = Path(__file__).parent / "schemas/generic-intake-runtime-result.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validate_contract(schema, result)


def main() -> None:
    parser = argparse.ArgumentParser(prog="cra-forms")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="catalog one CRA PDF artifact")
    ingest.add_argument("--manifest", type=Path, required=True)
    ingest.add_argument("--pdf", type=Path, help="use a previously acquired artifact")
    ingest.add_argument("--mapping-overrides", type=Path, help="reviewed field-identifier corrections pinned to the exact PDF SHA-256")
    ingest.add_argument("--static-mapping", type=Path,
                        help="reviewed static-cell mapping JSON; discover and apply during ingestion")
    ingest.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts"))
    ingest.add_argument("--database", type=Path, required=True)
    intake_pdf = commands.add_parser(
        "intake-pdf", help="extract a local or directly linked CRA PDF without a form manifest"
    )
    intake_source = intake_pdf.add_mutually_exclusive_group(required=True)
    intake_source.add_argument("--pdf", type=Path, help="local PDF artifact")
    intake_source.add_argument("--url", help="direct official CRA HTTPS PDF URL")
    intake_pdf.add_argument("--source-url", help="official CRA PDF URL for a locally supplied --pdf")
    intake_pdf.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/unclassified-intake"))
    intake_pdf.add_argument("--database", type=Path, required=True)
    intake_pdf.add_argument("--form-id", help="CRA form identifier supplied by an official index or landing page")
    intake_pdf.add_argument("--title", help="localized official form title, if sourced")
    intake_pdf.add_argument("--landing-url", help="official CRA landing page for this PDF")
    intake_pdf.add_argument("--language", choices=("en", "fr"), help="source language of this PDF")
    intake_pdf.add_argument("--landing-sha256", help="SHA-256 of the pinned landing-page snapshot")
    intake_pdf.add_argument("--include-static-layout", action="store_true",
                            help="also detect blank vector/raster cell geometry as review-only candidates")
    intake_cra_page = commands.add_parser(
        "intake-cra-page", help="discover and structurally intake a PDF from any official CRA form page"
    )
    intake_cra_page.add_argument("--url", required=True, help="official CRA form landing page")
    intake_cra_page.add_argument("--form-id", help="CRA identifier, for example T4 or RC151; defaults to a stable URL-derived key")
    intake_cra_page.add_argument(
        "--language", choices=("en", "fr"),
        help="source language (inferred from official /en/ or /fr/ URL paths when omitted)",
    )
    intake_cra_page.add_argument("--title", help="localized official title, if known")
    intake_cra_page.add_argument("--source-url", help="exact PDF link when the page offers several candidates")
    intake_cra_page.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/index-harvest"))
    intake_cra_page.add_argument("--database", type=Path, required=True)
    intake_cra_page.add_argument("--include-static-layout", action="store_true",
                                 help="also persist review-only static vector/raster-cell candidates")
    intake_cra_page.add_argument("--offline", action="store_true",
                                 help="replay the last pinned landing page and PDF without network access")
    describe_intake_command = commands.add_parser(
        "describe-intake", help="query raw, review-required candidates extracted from arbitrary PDFs"
    )
    describe_intake_command.add_argument("--database", type=Path, required=True)
    intake_identity = describe_intake_command.add_mutually_exclusive_group(required=True)
    intake_identity.add_argument("--sha256", help="exact PDF content hash")
    intake_identity.add_argument("--form-id", help="CRA forms-index form number")
    describe_intake_command.add_argument("--language", choices=("en", "fr"),
                                         help="filter --form-id results by source language")
    report_intake = commands.add_parser(
        "report-intake", help="summarize structural intake and normalization coverage",
    )
    report_intake.add_argument("--database", type=Path, required=True)
    report_intake.add_argument("--output", type=Path,
                               help="also write the machine-readable coverage report here")
    read_auto = commands.add_parser(
        "read-intake", help="select XFA, native AcroForm, or static-cell reader from intake evidence"
    )
    read_auto.add_argument("--pdf", type=Path, required=True)
    read_auto.add_argument("--database", type=Path, required=True)
    read_auto.add_argument(
        "--template-sha256",
        help=("blank-template SHA-256; optional when an exact PDF hash or unique "
              "XFA, AcroForm, or discovered static-layout fingerprint resolves it"),
    )
    read_auto.add_argument("--field", action="append", dest="candidate_ids",
                           help="candidate ID to read; repeat or omit to select the document adapter")
    read_auto.add_argument(
        "--ocr", action="store_true",
        help="OCR missing static-cell text and page anchors (requires Tesseract)",
    )
    read_auto.add_argument("--ocr-language", choices=("eng", "fra", "eng+fra"), default="eng+fra")
    read_intake = commands.add_parser(
        "read-intake-fields", help="read native AcroForm text values using hash-pinned intake candidates"
    )
    read_intake.add_argument("--pdf", type=Path, required=True)
    read_intake.add_argument("--database", type=Path, required=True)
    read_intake.add_argument("--template-sha256", required=True,
                             help="SHA-256 of the blank template previously passed to intake-pdf")
    read_intake.add_argument("--field", action="append", dest="candidate_ids",
                             help="intake candidate ID to read; repeat or omit for all native text fields")
    read_cells = commands.add_parser(
        "read-intake-cells", help="read text in static-layout cells against a hash-pinned blank template"
    )
    read_cells.add_argument("--pdf", type=Path, required=True)
    read_cells.add_argument("--database", type=Path, required=True)
    read_cells.add_argument("--template-sha256", required=True)
    read_cells.add_argument("--field", action="append", dest="candidate_ids",
                            help="static cell candidate ID to read; repeat or omit for all candidates")
    read_cells.add_argument(
        "--ocr", action="store_true",
        help="OCR missing static-cell text and page anchors (requires Tesseract)",
    )
    read_cells.add_argument("--ocr-language", choices=("eng", "fra", "eng+fra"), default="eng+fra")
    read_xfa = commands.add_parser(
        "read-intake-xfa", help="read XFA dataset values using generic intake candidates"
    )
    read_xfa.add_argument("--pdf", type=Path, required=True)
    read_xfa.add_argument("--database", type=Path, required=True)
    read_xfa.add_argument("--template-sha256", required=True)
    read_xfa.add_argument("--field", action="append", dest="candidate_ids",
                          help="XFA candidate ID to read; repeat or omit for all candidates")
    fill_intake = commands.add_parser(
        "fill-intake-fields", help="fill selected native AcroForm text values from a JSON request"
    )
    fill_intake.add_argument("--pdf", type=Path, required=True, help="exact blank template PDF")
    fill_intake.add_argument("--database", type=Path, required=True)
    fill_intake.add_argument("--request", type=Path, required=True,
                             help="JSON with schema_version, template_sha256, and candidate-ID values")
    fill_intake.add_argument("--output", type=Path, required=True)
    fill_cells = commands.add_parser(
        "fill-intake-cells", help="overlay supplied text into hash-pinned static-layout cell candidates"
    )
    fill_cells.add_argument("--pdf", type=Path, required=True, help="exact blank template PDF")
    fill_cells.add_argument("--database", type=Path, required=True)
    fill_cells.add_argument("--request", type=Path, required=True,
                            help="JSON with schema_version, template_sha256, and candidate-ID values")
    fill_cells.add_argument("--output", type=Path, required=True)
    fill_xfa = commands.add_parser(
        "fill-intake-xfa", help="fill unique XFA dataset path candidates by ID"
    )
    fill_xfa.add_argument("--pdf", type=Path, required=True, help="exact blank template PDF")
    fill_xfa.add_argument("--database", type=Path, required=True)
    fill_xfa.add_argument("--request", type=Path, required=True)
    fill_xfa.add_argument("--output", type=Path, required=True)
    fill_auto = commands.add_parser(
        "fill-intake", help="select the PDF writer from the request's hash-pinned candidate IDs"
    )
    fill_auto.add_argument("--pdf", type=Path, required=True, help="exact blank template PDF")
    fill_auto.add_argument("--database", type=Path, required=True)
    fill_auto.add_argument("--request", type=Path, required=True)
    fill_auto.add_argument("--output", type=Path, required=True)
    ingest_tree_command = commands.add_parser(
        "ingest-tree", help="atomically ingest pinned PDFs and manifests under a source root"
    )
    ingest_tree_command.add_argument("--root", type=Path, required=True,
                                     help="tree containing sibling *.manifest.json and *.pdf files")
    ingest_tree_command.add_argument("--database", type=Path, required=True)
    ingest_tree_command.add_argument("--include-document-coverage", action="store_true",
                                     help="compute detailed per-artifact unmapped field/XFA queues")
    ingest_layout_profile_command = commands.add_parser(
        "ingest-layout-profile", help="load a bilingual layout profile for a CRA-issued document"
    )
    ingest_layout_profile_command.add_argument("--profile", type=Path, required=True,
                                               help="source-pinned bilingual JSON layout profile")
    ingest_layout_profile_command.add_argument("--database", type=Path, required=True)
    describe_layout_profile_command = commands.add_parser(
        "describe-layout-profile", help="emit normalized fields for a document layout profile"
    )
    describe_layout_profile_command.add_argument("--profile-id", required=True)
    describe_layout_profile_command.add_argument("--database", type=Path, required=True)
    ingest_page = commands.add_parser(
        "ingest-page", help="discover an official form page, select its PDF, and ingest it in one run"
    )
    ingest_page_source = ingest_page.add_mutually_exclusive_group(required=True)
    ingest_page_source.add_argument("--url", help="official CRA form landing page")
    ingest_page_source.add_argument("--discovery-page", type=Path, help="saved one-page discovery JSON for offline replay")
    ingest_page.add_argument("--form-id", help="required with --url")
    ingest_page.add_argument("--family", choices=("T1", "T2"), help="required with --url")
    ingest_page.add_argument("--language", choices=("en", "fr"), help="required with --url")
    ingest_page.add_argument("--role", choices=("return", "supporting_input", "schedule", "instruction"), required=True)
    ingest_page.add_argument("--edition", required=True, help="explicit CRA form edition identity")
    ingest_page.add_argument("--source-url", help="exact official PDF URL; required when discovery finds multiple candidates")
    ingest_page.add_argument("--pdf", type=Path, help="use a local PDF instead of fetching the selected URL")
    ingest_page.add_argument("--page-sha256", help="expected SHA-256 when fetching the landing page")
    ingest_page.add_argument("--manifest-output", type=Path, required=True, help="persist the hash-pinned generated manifest")
    ingest_page.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/automatic-ingest"))
    ingest_page.add_argument("--database", type=Path, required=True)
    ingest_crawl = commands.add_parser(
        "ingest-crawl", help="ingest explicitly selected PDF editions from a saved package crawl"
    )
    ingest_crawl.add_argument("--crawl", type=Path, required=True, help="discover_crawl JSON result")
    ingest_crawl.add_argument("--selection", type=Path, required=True,
                              help="JSON selections keyed by FORM_ID:language")
    ingest_crawl.add_argument("--source-root", type=Path, required=True,
                              help="directory for immutable PDFs and generated manifests")
    ingest_crawl.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/automatic-ingest"))
    ingest_crawl.add_argument("--database", type=Path, required=True)
    ingest_crawl.add_argument("--include-document-coverage", action="store_true",
                              help="compute detailed per-artifact unmapped field/XFA queues")
    ingest_package = commands.add_parser(
        "ingest-package", help="ingest selected linked forms from a sourced package inventory"
    )
    ingest_package.add_argument("--crawl", type=Path, required=True, help="same saved crawl used to build package inventory")
    ingest_package.add_argument("--package", type=Path, required=True, help="JSON output from the package command")
    package_plan_source = ingest_package.add_mutually_exclusive_group(required=True)
    package_plan_source.add_argument("--edition-plan", type=Path,
                                     help="explicit edition/role selections keyed by linked form ID")
    package_plan_source.add_argument("--manifest-root", type=Path,
                                     help="resolve only exact package PDF URL matches to pinned manifests")
    ingest_package.add_argument("--source-root", type=Path, required=True)
    ingest_package.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/automatic-ingest"))
    ingest_package.add_argument("--database", type=Path, required=True)
    ingest_package.add_argument("--include-document-coverage", action="store_true",
                                help="compute detailed per-artifact unmapped field/XFA queues")
    ingest_t2_inventory = commands.add_parser(
        "ingest-t2-inventory", help="batch-ingest selected T2 schedules from the sourced bilingual index"
    )
    ingest_t2_inventory.add_argument("--inventory", type=Path, required=True)
    inventory_plan_source = ingest_t2_inventory.add_mutually_exclusive_group(required=True)
    inventory_plan_source.add_argument("--edition-plan", type=Path,
                                       help="explicit editions/roles keyed by T2SCH-form:language")
    inventory_plan_source.add_argument("--manifest-root", type=Path,
                                       help="resolve only exact localized PDF URL matches to pinned manifests")
    inventory_plan_source.add_argument("--candidate-first", action="store_true",
                                       help="select the first official fillable PDF only when EN/FR filenames match; report review-required candidates")
    ingest_t2_inventory.add_argument("--exclude-pinned-manifest-root", type=Path,
                                     help="in candidate-first mode, skip exact bilingual PDFs already pinned under this tree")
    ingest_t2_inventory.add_argument("--source-root", type=Path, required=True)
    ingest_t2_inventory.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/automatic-ingest"))
    ingest_t2_inventory.add_argument("--database", type=Path, required=True)
    ingest_t2_inventory.add_argument("--include-document-coverage", action="store_true",
                                     help="compute detailed per-artifact unmapped field/XFA queues")
    ingest_xfa_geometry = commands.add_parser(
        "ingest-xfa-geometry", help="import a hash-pinned PDF.js XFA field geometry report"
    )
    ingest_xfa_geometry.add_argument("--report", type=Path, required=True)
    ingest_xfa_geometry.add_argument("--database", type=Path, required=True)
    ingest_xfa_geometry_batch = commands.add_parser(
        "ingest-xfa-geometry-batch",
        help="import a hash-pinned PDF.js batch appearance report as review-required geometry candidates",
    )
    ingest_xfa_geometry_batch.add_argument("--report", type=Path, required=True)
    ingest_xfa_geometry_batch.add_argument("--database", type=Path, required=True)
    ingest_intake_xfa_geometry_batch = commands.add_parser(
        "ingest-intake-xfa-geometry-batch",
        help="attach verified PDF.js XFA geometry to candidates in a generic-intake database",
    )
    ingest_intake_xfa_geometry_batch.add_argument("--report", type=Path, required=True)
    ingest_intake_xfa_geometry_batch.add_argument("--database", type=Path, required=True)
    ingest_intake_xfa_geometry_discovery = commands.add_parser(
        "ingest-intake-xfa-geometry-discovery",
        help="map discovered PDF.js XFA controls by unique accessible label and store review-required boxes",
    )
    ingest_intake_xfa_geometry_discovery.add_argument("--report", type=Path, required=True)
    ingest_intake_xfa_geometry_discovery.add_argument("--database", type=Path, required=True)
    promote_intake_xfa = commands.add_parser(
        "promote-intake-xfa-geometry",
        help="copy hash-matched generic XFA discovery boxes into a catalog database",
    )
    promote_intake_xfa.add_argument("--intake-database", type=Path, required=True)
    promote_intake_xfa.add_argument("--catalog-database", type=Path, required=True)
    promote_intake_xfa.add_argument("--sha256", required=True)
    discover = commands.add_parser("discover", help="extract source-linked candidates from one official CRA page")
    discover.add_argument("--url", required=True)
    discover.add_argument("--form-id", required=True, help="stable candidate identity for this page's form/package")
    discover.add_argument("--family", choices=("T1", "T2"), required=True)
    discover.add_argument("--language", choices=("en", "fr"), required=True)
    discover.add_argument("--seed-kind", choices=("form_landing_page", "package_landing_page", "guide_landing_page"), default="form_landing_page")
    discover.add_argument("--html", type=Path, help="use a previously acquired official HTML snapshot")
    discover.add_argument("--sha256", help="expected digest when fetching or replaying a snapshot")
    discover.add_argument("--acquired-at")
    discover.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/discovery"))
    discover.add_argument("--output", type=Path, help="also write the JSON candidate inventory here")
    discover_index = commands.add_parser(
        "discover-cra-form-index", help="inventory the English and French CRA forms-by-number indexes"
    )
    discover_index.add_argument("--snapshot-manifest", type=Path,
                                help="prior bilingual index result for offline replay")
    discover_index.add_argument("--offline", action="store_true",
                                help="require verified local snapshots for both language indexes")
    discover_index.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/discovery"))
    discover_index.add_argument("--output", type=Path, help="also write the JSON inventory here")
    harvest_index = commands.add_parser(
        "harvest-cra-index", help="discover and structurally intake direct PDFs linked from CRA form-index pages"
    )
    harvest_index.add_argument("--index-inventory", type=Path, required=True,
                               help="JSON output from discover-cra-form-index")
    harvest_index.add_argument("--database", type=Path, required=True)
    harvest_index.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/index-harvest"))
    harvest_index.add_argument("--limit", type=int,
                               help="process the next N unfinished form/language entries")
    harvest_index.add_argument("--workers", type=int, default=4,
                               help="bounded parallel landing-page/PDF intake workers (1-12; default 4)")
    harvest_index.add_argument("--include-static-layout", action="store_true",
                               help="also extract and persist review-only vector/raster-cell candidates")
    harvest_index.add_argument("--offline", action="store_true",
                               help="replay pending records only from hash-verified local HTML/PDF artifacts")
    harvest_index.add_argument(
        "--landing-evidence-only", action="store_true",
        help="refresh pinned landing-page evidence without rerunning PDF or static extraction (requires --offline)",
    )
    harvest_index.add_argument("--form-id", action="append", dest="form_ids",
                               help="limit to this CRA form ID; repeat to select several forms")
    harvest_index.add_argument("--select-pdf", action="append", dest="pdf_selections",
                               help="review override FORM_ID:LANGUAGE=official-PDF-URL; repeat as needed")
    harvest_index.add_argument("--purpose-source-map", type=Path,
                               help="hash-pinned CRA purpose-source map for forms lacking landing-page purpose text")
    reconcile_index = commands.add_parser(
        "reconcile-cra-form-index", help="compare CRA form index entries with T1/T2 package evidence and catalog"
    )
    reconcile_index.add_argument("--index-inventory", type=Path, required=True)
    reconcile_index.add_argument("--t1-crawl-en", type=Path, required=True)
    reconcile_index.add_argument("--t1-crawl-fr", type=Path, required=True)
    reconcile_index.add_argument("--t2-inventory", type=Path, required=True)
    reconcile_index.add_argument("--database", type=Path, required=True)
    reconcile_index.add_argument("--output", type=Path)
    discover_crawl = commands.add_parser("discover-crawl", help="crawl a bounded set of linked CRA form pages")
    discover_crawl.add_argument("--url", required=True)
    discover_crawl.add_argument("--form-id", required=True)
    discover_crawl.add_argument("--family", choices=("T1", "T2"), required=True)
    discover_crawl.add_argument("--language", choices=("en", "fr"), required=True)
    discover_crawl.add_argument("--seed-kind", choices=("form_landing_page", "package_landing_page", "guide_landing_page"), default="package_landing_page")
    discover_crawl.add_argument("--max-pages", type=int, default=25)
    discover_crawl.add_argument("--max-depth", type=int, default=1, help="number of form-link levels below the seed")
    discover_crawl.add_argument(
        "--follow-package-pages", action="store_true",
        help="also follow official tax-package region links (for national T1 package indexes)",
    )
    discover_crawl.add_argument("--snapshot-manifest", type=Path, help="prior discover-crawl JSON for offline replay")
    discover_crawl.add_argument("--offline", action="store_true", help="require every page snapshot in --snapshot-manifest")
    discover_crawl.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/discovery"))
    discover_crawl.add_argument("--output", type=Path, help="also write the JSON crawl result here")
    discover_schedules = commands.add_parser(
        "discover-t2-schedules", help="join sourced T2 schedule references to bilingual CRA form pages"
    )
    discover_schedules.add_argument("--database", type=Path, required=True)
    discover_schedules.add_argument("--index-en", type=Path, required=True)
    discover_schedules.add_argument("--index-fr", type=Path, required=True)
    discover_schedules.add_argument("--snapshot-manifest", type=Path, help="prior inventory JSON for offline replay")
    discover_schedules.add_argument("--publication-evidence", type=Path,
                                    help="reviewed bilingual evidence for schedules not published by CRA")
    discover_schedules.add_argument(
        "--all-indexed-schedules", action="store_true",
        help="also inventory every T2SCH landing page linked by the supplied bilingual CRA indexes",
    )
    discover_schedules.add_argument("--offline", action="store_true", help="require saved landing-page snapshots")
    discover_schedules.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/discovery"))
    discover_schedules.add_argument("--output", type=Path, help="also write inventory JSON here")
    schedule_manifest = commands.add_parser(
        "manifest-t2-schedule", help="derive a bilingual T2 schedule ingestion manifest from discovery evidence"
    )
    schedule_manifest.add_argument("--inventory", type=Path, required=True)
    schedule_manifest.add_argument("--form", required=True)
    schedule_manifest.add_argument("--language", choices=("en", "fr"), required=True)
    schedule_manifest.add_argument("--edition", required=True, help="explicit form edition identity")
    schedule_manifest.add_argument("--source-url", required=True, help="exact official fillable PDF candidate URL")
    schedule_manifest.add_argument("--output", type=Path, required=True)
    page_manifest = commands.add_parser(
        "manifest-from-discovery", help="derive an ingestion manifest from one discovered CRA form page"
    )
    page_source = page_manifest.add_mutually_exclusive_group(required=True)
    page_source.add_argument("--discovery-page", type=Path)
    page_source.add_argument("--crawl", type=Path, help="select one form page from a bounded package crawl")
    page_manifest.add_argument("--form", help="required with --crawl; stable form ID to select")
    page_manifest.add_argument("--role", choices=("return", "supporting_input", "schedule", "instruction"), required=True)
    page_manifest.add_argument("--edition", required=True, help="explicit form edition identity")
    page_manifest.add_argument("--source-url", required=True, help="exact official fillable PDF candidate URL")
    page_manifest.add_argument("--output", type=Path, required=True)
    ingest_guide = commands.add_parser("ingest-guide", help="catalog an official HTML guide section")
    ingest_guide.add_argument("--manifest", type=Path, required=True)
    ingest_guide.add_argument("--language", choices=("en", "fr"), required=True)
    ingest_guide.add_argument("--guide-form", default="T4012")
    ingest_guide.add_argument("--guide-section", help="select a named section when a guide has multiple supported sections")
    ingest_guide.add_argument("--html", type=Path, help="use a previously acquired HTML snapshot")
    ingest_guide.add_argument("--artifact-dir", type=Path, default=Path("data/artifacts/guides"))
    ingest_guide.add_argument("--database", type=Path, required=True)
    describe = commands.add_parser("describe", help="emit a machine-readable form contract")
    describe.add_argument("--form", required=True)
    describe.add_argument("--edition")
    describe.add_argument("--language", choices=("en", "fr"), required=True)
    describe.add_argument("--database", type=Path, required=True)
    describe.add_argument(
        "--include-text-spans", action="store_true",
        help="include extracted text and point-space bounding boxes for each recorded page span",
    )
    describe.add_argument(
        "--include-vector-items", action="store_true",
        help="include extracted line and rectangle geometry for each recorded page",
    )
    diff_editions = commands.add_parser(
        "diff-editions",
        help="compare source, edition context, capability, semantic, rule, and layout evidence",
    )
    diff_editions.add_argument("--form", required=True)
    diff_editions.add_argument("--from-edition", required=True)
    diff_editions.add_argument("--to-edition", required=True)
    diff_editions.add_argument("--language", choices=("en", "fr"), required=True)
    diff_editions.add_argument("--database", type=Path, required=True)
    draft_override_migration = commands.add_parser(
        "draft-override-migration",
        help="propose exact-fingerprint reviewer override matches for re-review",
    )
    draft_override_migration.add_argument("--form", required=True)
    draft_override_migration.add_argument("--from-edition", required=True)
    draft_override_migration.add_argument("--to-edition", required=True)
    draft_override_migration.add_argument("--language", choices=("en", "fr"), required=True)
    draft_override_migration.add_argument("--database", type=Path, required=True)
    package = commands.add_parser("package", help="describe a return and sourced package candidates")
    package.add_argument("--form", required=True)
    package.add_argument("--edition", required=True)
    package.add_argument("--language", choices=("en", "fr"), required=True)
    package.add_argument("--context", type=Path, help="JSON context values to retain in the package view")
    package.add_argument("--discovery-crawl", type=Path, help="sourced package crawl JSON for linked form candidates")
    package.add_argument("--database", type=Path, required=True)
    fill_package_command = commands.add_parser("fill-package", help="fill a return and report unresolved package items")
    fill_package_command.add_argument("--request", type=Path, required=True)
    fill_package_command.add_argument("--database", type=Path, required=True)
    report = commands.add_parser("report", help="emit catalog-wide coverage and review queues")
    report.add_argument("--database", type=Path, required=True)
    report.add_argument("--output", type=Path, help="also write the report JSON to this path")
    audit_xfa = commands.add_parser(
        "audit-xfa-reads", help="run the read runtime against every hash-matched catalogued XFA PDF",
    )
    audit_xfa.add_argument("--database", type=Path, required=True)
    audit_xfa.add_argument("--source-root", type=Path, required=True)
    audit_xfa.add_argument("--output", type=Path, required=True,
                           help="write the detailed per-artifact audit JSON")
    read = commands.add_parser("read", help="read selected fields from a catalogued XFA PDF")
    read.add_argument("--pdf", type=Path, required=True)
    read.add_argument("--form", help="optional identity hint; inferred from the PDF XFA fingerprint when omitted")
    read.add_argument("--edition", help="optional identity hint; inferred from the PDF XFA fingerprint when omitted")
    read.add_argument("--language", choices=("en", "fr"), help="optional identity hint; inferred from the PDF XFA fingerprint when omitted")
    read.add_argument("--database", type=Path, required=True)
    read.add_argument("--artifact-sha256")
    read.add_argument("--field", action="append", dest="field_ids")
    fill = commands.add_parser("fill", help="fill a catalogued XFA template from a JSON object")
    fill.add_argument("--template", type=Path, required=True)
    fill.add_argument("--values", type=Path, required=True)
    fill.add_argument("--output", type=Path, required=True)
    fill.add_argument("--form", required=True)
    fill.add_argument("--edition", required=True)
    fill.add_argument("--language", choices=("en", "fr"), required=True)
    fill.add_argument("--database", type=Path, required=True)
    fill.add_argument("--artifact-sha256")
    read_static = commands.add_parser("read-static", help="read mapped values from a standard-print PDF")
    read_static.add_argument("--pdf", type=Path, required=True)
    read_static.add_argument("--form", help="optional identity hint; otherwise inferred from catalogued PDF text")
    read_static.add_argument("--edition", help="optional identity hint; otherwise inferred from catalogued PDF text")
    read_static.add_argument("--language", choices=("en", "fr"),
                             help="optional identity hint; otherwise inferred from catalogued PDF text")
    read_static.add_argument("--database", type=Path, required=True)
    read_static.add_argument("--artifact-sha256", help="optional catalog artifact identity constraint")
    read_static.add_argument("--field", action="append", dest="field_ids")
    read_static.add_argument("--ocr", action="store_true",
                             help="OCR only pages containing requested fields (requires Tesseract and language data)")
    fill_static = commands.add_parser("fill-static", help="overlay catalogued fields on a standard-print PDF")
    fill_static.add_argument("--template", type=Path, required=True)
    fill_static.add_argument("--values", type=Path, required=True,
                             help="JSON object mapping static field IDs to values")
    fill_static.add_argument("--output", type=Path, required=True)
    fill_static.add_argument("--form", required=True)
    fill_static.add_argument("--edition", required=True)
    fill_static.add_argument("--language", choices=("en", "fr"), required=True)
    fill_static.add_argument("--database", type=Path, required=True)
    discover_static = commands.add_parser(
        "discover-static-layout",
        help="find review-required blank cells in a standard-print PDF",
    )
    discover_static.add_argument("--pdf", type=Path, required=True)
    discover_static.add_argument("--output", type=Path, help="also write the candidate report JSON here")
    discover_static.add_argument("--database", type=Path,
                                 help="persist raw review-required candidates in SQLite")
    ingest_bbox = commands.add_parser(
        "ingest-bbox-fields",
        help="import bbox page-field records and layout trees as review-required candidates",
    )
    ingest_bbox.add_argument("--pdf", type=Path, required=True)
    bbox_input = ingest_bbox.add_mutually_exclusive_group(required=True)
    bbox_input.add_argument("--report", type=Path, help="one combined bbox fields JSON report")
    bbox_input.add_argument("--handoff-dir", type=Path,
                            help="bbox bundle with PROVENANCE.json, match.json and pN fields/trees")
    ingest_bbox.add_argument("--database", type=Path, required=True)
    reclassify_static = commands.add_parser(
        "reclassify-static-layout-types",
        help="relabel pinned v12 static candidates under the v13 localized type cues",
    )
    reclassify_static.add_argument("--database", type=Path, required=True)
    reclassify_static.add_argument("--from-version", default="static-vector-raster-ocr-labels-v12")
    reclassify_static.add_argument("--limit", type=int,
                                   help="maximum number of PDF reports to migrate in this run")
    review_static = commands.add_parser(
        "review-static-layout", help="apply source-pinned human mappings to discovered static PDF cells"
    )
    review_static.add_argument("--mapping", type=Path, required=True)
    review_static.add_argument("--database", type=Path, required=True)
    review_candidates = commands.add_parser(
        "review-static-candidates",
        help="approve exact source-pinned static candidate IDs for read and fill",
    )
    review_candidates.add_argument("--source-sha256", required=True)
    review_candidates.add_argument("--field-id", action="append", required=True)
    review_candidates.add_argument("--reviewer", required=True)
    review_candidates.add_argument("--rationale", required=True)
    review_candidates.add_argument("--database", type=Path, required=True)
    suggest_crosswalk = commands.add_parser(
        "suggest-static-crosswalk",
        help="match discovered printed identifiers to same-form semantic fields for review",
    )
    suggest_crosswalk.add_argument("--source-sha256", required=True)
    suggest_crosswalk.add_argument("--extractor-version", required=True)
    suggest_crosswalk.add_argument("--database", type=Path, required=True)
    suggest_crosswalk.add_argument("--output", type=Path, help="also write crosswalk JSON here")
    suggest_bilingual = commands.add_parser(
        "suggest-bilingual-static-pairs",
        help="pair exact printed-cell identifiers across selected English/French PDFs for review",
    )
    suggest_bilingual.add_argument("--english-sha256", required=True)
    suggest_bilingual.add_argument("--french-sha256", required=True)
    suggest_bilingual.add_argument("--extractor-version", default=STATIC_LAYOUT_EXTRACTOR_VERSION)
    suggest_bilingual.add_argument("--database", type=Path, required=True)
    suggest_bilingual.add_argument("--output", type=Path, help="also write suggestions JSON here")
    draft_bilingual = commands.add_parser(
        "draft-bilingual-static-mappings",
        help="draft non-applicable per-language mapping candidates from a bilingual pair report",
    )
    draft_bilingual.add_argument("--crosswalk", type=Path, required=True)
    draft_bilingual.add_argument("--english-edition", required=True)
    draft_bilingual.add_argument("--french-edition", required=True)
    draft_bilingual.add_argument("--identifier-kind", default="printed_identifier",
                                 help="reviewer-supplied namespace such as line or box")
    draft_bilingual.add_argument("--output", type=Path, required=True)
    suggest_bilingual_xfa = commands.add_parser(
        "suggest-bilingual-xfa-pairs",
        help="pair English/French generic XFA candidates by exact normalized template path",
    )
    suggest_bilingual_xfa.add_argument("--english-sha256", required=True)
    suggest_bilingual_xfa.add_argument("--french-sha256", required=True)
    suggest_bilingual_xfa.add_argument("--database", type=Path, required=True)
    suggest_bilingual_xfa.add_argument("--output", type=Path, help="also write crosswalk JSON here")
    suggest_bilingual_xfa_index = commands.add_parser(
        "suggest-bilingual-xfa-index-pairs",
        help="persist review-only XFA pairs for selected indexed English/French forms",
    )
    suggest_bilingual_xfa_index.add_argument("--database", type=Path, required=True)
    suggest_bilingual_xfa_index.add_argument(
        "--output", type=Path, help="also write batch result JSON here",
    )
    suggest_bilingual_xfa_index.add_argument(
        "--form-id", action="append", dest="form_ids",
        help="CRA form ID to pair; repeat to select several forms",
    )
    suggest_bilingual_xfa_index.add_argument(
        "--limit", type=int, help="pair at most this many indexed form IDs",
    )
    suggest_bilingual_pdf_rules = commands.add_parser(
        "suggest-bilingual-pdf-rule-pairs",
        help="pair extracted English/French PDF rules by unique printed-reference signatures",
    )
    suggest_bilingual_pdf_rules.add_argument("--english-sha256", required=True)
    suggest_bilingual_pdf_rules.add_argument("--french-sha256", required=True)
    suggest_bilingual_pdf_rules.add_argument("--database", type=Path, required=True)
    suggest_bilingual_pdf_rules.add_argument("--output", type=Path,
                                             help="also write review-only proposal JSON here")
    suggest_bilingual_pdf_rule_index = commands.add_parser(
        "suggest-bilingual-pdf-rule-index-pairs",
        help="batch-pair extracted PDF rules for selected CRA form IDs",
    )
    suggest_bilingual_pdf_rule_index.add_argument("--database", type=Path, required=True)
    suggest_bilingual_pdf_rule_index.add_argument("--output", type=Path,
                                                  help="also write batch result JSON here")
    suggest_bilingual_pdf_rule_index.add_argument(
        "--form-id", action="append", dest="form_ids",
        help="CRA form ID to process; repeat to select several forms",
    )
    suggest_bilingual_pdf_rule_index.add_argument(
        "--form-prefix", action="append", dest="form_prefixes", choices=("T1", "T2"),
        help="select indexed form IDs by family; repeat to include multiple families",
    )
    suggest_bilingual_pdf_rule_index.add_argument(
        "--limit", type=int, help="process at most this many selected form IDs",
    )
    review_bilingual_pdf_rules = commands.add_parser(
        "review-bilingual-pdf-rule-pairs",
        help="persist explicit review decisions for source-hash-pinned bilingual rule pairs",
    )
    review_bilingual_pdf_rules.add_argument("--database", type=Path, required=True)
    review_bilingual_pdf_rules.add_argument("--review", type=Path, required=True,
                                            help="reviewer decision JSON matching the versioned schema")
    review_bilingual_pdf_rules.add_argument("--output", type=Path,
                                            help="also write machine-readable review result JSON here")
    draft_bilingual_xfa_index = commands.add_parser(
        "draft-bilingual-xfa-index-mappings",
        help="draft and persist review-only bilingual mappings for indexed XFA forms",
    )
    draft_bilingual_xfa_index.add_argument("--database", type=Path, required=True)
    draft_bilingual_xfa_index.add_argument("--output-dir", type=Path, required=True)
    draft_bilingual_xfa_index.add_argument(
        "--form-id", action="append", dest="form_ids",
        help="CRA form ID to draft; repeat to select several forms",
    )
    draft_bilingual_xfa_index.add_argument(
        "--limit", type=int, help="draft at most this many indexed form IDs",
    )
    draft_bilingual_xfa_index.add_argument(
        "--edition-map", type=Path,
        help="optional JSON object mapping form IDs to known edition IDs",
    )
    draft_bilingual_xfa_index.add_argument(
        "--output", type=Path, help="also write batch summary JSON here",
    )
    draft_bilingual_xfa = commands.add_parser(
        "draft-bilingual-xfa-mappings",
        help="draft non-applicable localized mapping candidates from a bilingual XFA crosswalk",
    )
    draft_bilingual_xfa.add_argument("--crosswalk", type=Path, required=True)
    draft_bilingual_xfa.add_argument("--edition", required=True)
    draft_bilingual_xfa.add_argument("--identifier-kind", default="line")
    draft_bilingual_xfa.add_argument(
        "--database", type=Path,
        help="also persist the review-only proposal set into the generic intake SQLite database",
    )
    draft_bilingual_xfa.add_argument("--output", type=Path, required=True)
    review_bilingual_xfa = commands.add_parser(
        "review-bilingual-xfa-mappings",
        help="apply explicit bilingual XFA decisions and emit hash-pinned reviewed manifests",
    )
    review_bilingual_xfa.add_argument("--draft", type=Path, required=True)
    review_bilingual_xfa.add_argument("--review", type=Path, required=True,
                                      help="JSON object with reviewer and decisions")
    review_bilingual_xfa.add_argument("--database", type=Path, required=True,
                                      help="generic intake database containing the source evidence")
    review_bilingual_xfa.add_argument("--manifest-en", type=Path, required=True)
    review_bilingual_xfa.add_argument("--manifest-fr", type=Path, required=True)
    review_bilingual_xfa.add_argument("--output-dir", type=Path, required=True)
    build_bilingual_xfa_request = commands.add_parser(
        "build-bilingual-xfa-fill-request",
        help="resolve supplied proposed field IDs to hash-pinned intake candidate IDs",
    )
    build_bilingual_xfa_request.add_argument("--draft", type=Path, required=True)
    build_bilingual_xfa_request.add_argument("--language", choices=("en", "fr"), required=True)
    build_bilingual_xfa_request.add_argument(
        "--values", type=Path, required=True,
        help="JSON object mapping field_id_candidate values to strings",
    )
    build_bilingual_xfa_request.add_argument("--output", type=Path, required=True)
    draft_static = commands.add_parser(
        "draft-static-mapping",
        help="draft (but do not apply) static mappings from unique semantic crosswalk matches",
    )
    draft_static.add_argument("--crosswalk", type=Path, required=True)
    draft_static.add_argument("--reviewer", required=True)
    draft_static.add_argument("--printed-identifier", action="append", dest="printed_identifiers")
    draft_static.add_argument("--include-unknown-types", action="store_true",
                              help="include matches with no local candidate type cue")
    draft_static.add_argument("--output", type=Path, required=True)
    suggest_xfa = commands.add_parser(
        "suggest-xfa-crosswalk",
        help="suggest review-only mapping reuse between same-language artifacts with exact XFA paths",
    )
    suggest_xfa.add_argument("--source-sha256", required=True)
    suggest_xfa.add_argument("--target-sha256", required=True)
    suggest_xfa.add_argument("--database", type=Path, required=True)
    suggest_xfa.add_argument("--output", type=Path, help="also write the crosswalk JSON here")
    draft_xfa_mapping = commands.add_parser(
        "draft-xfa-mappings",
        help="draft review-required semantic and PDF-binding candidates from catalogued XFA evidence",
    )
    draft_xfa_mapping.add_argument("--sha256", required=True)
    draft_xfa_mapping.add_argument("--database", type=Path, required=True)
    draft_xfa_mapping.add_argument("--output", type=Path, help="also write proposal JSON here")
    draft_xfa_queue = commands.add_parser(
        "draft-xfa-mapping-queue",
        help="draft review-required proposals for every catalogued XFA artifact",
    )
    draft_xfa_queue.add_argument("--database", type=Path, required=True)
    draft_xfa_queue.add_argument("--output-dir", type=Path, required=True,
                                 help="directory for hash-keyed proposals and index.json")
    review_xfa_mapping = commands.add_parser(
        "review-xfa-mappings",
        help="validate explicit mapping decisions and emit a manifest-ready XFA fragment",
    )
    review_xfa_mapping.add_argument("--proposal", type=Path, required=True)
    review_xfa_mapping.add_argument("--review", type=Path, required=True,
                                    help="JSON object with reviewer and decisions")
    review_xfa_mapping.add_argument("--manifest-input", type=Path,
                                    help="merge approved mappings into this exact artifact manifest")
    review_xfa_mapping.add_argument("--output", type=Path, required=True)
    reuse_xfa_mappings = commands.add_parser(
        "suggest-bilingual-xfa-reuse",
        help="suggest reuse of reviewed semantic identities from the paired-language manifest",
    )
    reuse_xfa_mappings.add_argument("--source-manifest", type=Path, required=True)
    reuse_xfa_mappings.add_argument("--source-proposal", type=Path,
                                    help="include source artifact geometry for translated-path candidates")
    reuse_xfa_mappings.add_argument("--target-proposal", type=Path, required=True)
    reuse_xfa_mappings.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "describe-intake":
        try:
            result = describe_intake(
                args.database, sha256=args.sha256, form_id=args.form_id, language=args.language,
            )
            schema_path = Path(__file__).parent / "schemas/generic-intake-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "describe_intake")
            raise SystemExit(2)
    elif args.command == "report-intake":
        try:
            result = intake_coverage_report(args.database)
            schema_path = Path(__file__).parent / "schemas/generic-intake-coverage-report.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "report_intake")
            raise SystemExit(2)
    elif args.command == "read-intake":
        try:
            result = read_intake_document(
                args.pdf, args.database, args.template_sha256, args.candidate_ids,
                ocr=args.ocr, ocr_language=args.ocr_language,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read_intake")
            raise SystemExit(2)
    elif args.command == "read-intake-fields":
        try:
            result = read_intake_fields(
                args.pdf, args.database, args.template_sha256, args.candidate_ids,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read_intake_fields")
            raise SystemExit(2)
    elif args.command == "read-intake-cells":
        try:
            result = read_intake_cells(
                args.pdf, args.database, args.template_sha256, args.candidate_ids,
                ocr=args.ocr, ocr_language=args.ocr_language,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read_intake_cells")
            raise SystemExit(2)
    elif args.command == "read-intake-xfa":
        try:
            result = read_intake_xfa_fields(
                args.pdf, args.database, args.template_sha256, args.candidate_ids,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read_intake_xfa")
            raise SystemExit(2)
    elif args.command == "fill-intake-fields":
        try:
            request = json.loads(args.request.read_text(encoding="utf-8"))
            schema_path = Path(__file__).parent / "schemas/generic-intake-fill-request.schema.json"
            from jsonschema import Draft202012Validator
            Draft202012Validator.check_schema(json.loads(schema_path.read_text(encoding="utf-8")))
            Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8"))).validate(request)
            result = fill_intake_fields(
                args.pdf, args.database, request["template_sha256"], request["values"], args.output,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_intake_fields")
            raise SystemExit(2)
    elif args.command == "fill-intake-cells":
        try:
            request = json.loads(args.request.read_text(encoding="utf-8"))
            schema_path = Path(__file__).parent / "schemas/generic-intake-fill-request.schema.json"
            from jsonschema import Draft202012Validator
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema).validate(request)
            result = fill_intake_cells(
                args.pdf, args.database, request["template_sha256"], request["values"], args.output,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_intake_cells")
            raise SystemExit(2)
    elif args.command == "fill-intake-xfa":
        try:
            request = json.loads(args.request.read_text(encoding="utf-8"))
            schema_path = Path(__file__).parent / "schemas/generic-intake-fill-request.schema.json"
            from jsonschema import Draft202012Validator
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema).validate(request)
            result = fill_intake_xfa_fields(
                args.pdf, args.database, request["template_sha256"], request["values"], args.output,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_intake_xfa")
            raise SystemExit(2)
    elif args.command == "fill-intake":
        try:
            request = json.loads(args.request.read_text(encoding="utf-8"))
            schema_path = Path(__file__).parent / "schemas/generic-intake-fill-request.schema.json"
            from jsonschema import Draft202012Validator
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            Draft202012Validator.check_schema(schema)
            Draft202012Validator(schema).validate(request)
            result = fill_intake_document(
                args.pdf, args.database, request["template_sha256"], request["values"], args.output,
            )
            _validate_generic_runtime_result(result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_intake")
            raise SystemExit(2)
    elif args.command == "intake-pdf":
        try:
            pdf_path = args.pdf
            if args.url and args.source_url:
                raise ValueError("--source-url is only valid with --pdf")
            source_url = args.url or args.source_url
            if args.url:
                pdf_path, _ = fetch_pdf(args.url, args.artifact_dir)
            result = ingest_unclassified_pdf(
                pdf_path, args.database, source_url,
                source_form_id=args.form_id, source_title=args.title,
                source_landing_url=args.landing_url, source_language=args.language,
                source_landing_sha256=args.landing_sha256,
            )
            if args.include_static_layout:
                report = discover_static_layout(
                    pdf_path.read_bytes(),
                    additional_text_spans_by_page=load_intake_ocr_spans(
                        args.database, result["sha256"],
                    ),
                )
                result["static_layout"] = persist_static_layout_discovery(str(args.database), report)
            schema_path = Path(__file__).parent / "schemas/generic-intake-ingest-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "intake_pdf")
            raise SystemExit(2)
    elif args.command == "intake-cra-page":
        try:
            result = intake_cra_landing_page(
                args.url, args.form_id, args.language, args.database, args.artifact_dir,
                title=args.title, source_url=args.source_url,
                include_static_layout=args.include_static_layout,
                offline=args.offline,
            )
            result["contract_version"] = "1"
            result["operation"] = "intake_cra_page"
            schema_path = Path(__file__).parent / "schemas/cra-page-intake-result.schema.json"
            result_schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(result_schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "intake_cra_page")
            raise SystemExit(2)
    elif args.command == "ingest":
        try:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            pdf_path = args.pdf
            if pdf_path is None:
                pdf_path, _ = fetch_pdf(manifest["source_url"], args.artifact_dir, manifest.get("sha256"))
            static_report = None
            static_mapping = None
            if args.static_mapping:
                static_mapping = json.loads(args.static_mapping.read_text(encoding="utf-8"))
                mapping_schema = json.loads(
                    Path(__file__).parent.joinpath("schemas/static-layout-mapping-request.schema.json")
                    .read_text(encoding="utf-8")
                )
                from jsonschema import Draft202012Validator
                Draft202012Validator.check_schema(mapping_schema)
                Draft202012Validator(mapping_schema).validate(static_mapping)
                if manifest.get("resource_kind") != "standard_print_pdf_candidate":
                    raise ValueError("--static-mapping requires a standard_print_pdf_candidate manifest")
                static_report = discover_static_layout(pdf_path.read_bytes())
                if static_mapping["source_sha256"] != static_report["source_sha256"]:
                    raise ValueError("static mapping source hash does not match the selected PDF")
                candidates = {
                    item["candidate_id"]: item for page in static_report["pages"]
                    for item in page["candidates"]
                }
                candidate_ids = [item["candidate_id"] for item in static_mapping["mappings"]]
                if len(candidate_ids) != len(set(candidate_ids)):
                    raise ValueError("static mapping contains duplicate candidate IDs")
                for item in static_mapping["mappings"]:
                    candidate = candidates.get(item["candidate_id"])
                    if candidate is None:
                        raise ValueError(f"static mapping references unknown candidate {item['candidate_id']!r}")
                    identifier = item["printed_identifier"]
                    if identifier is not None and identifier not in candidate["printed_identifier_candidates"]:
                        raise ValueError(f"printed identifier for candidate {item['candidate_id']!r} is not in PDF evidence")
            mapping_overrides = (
                json.loads(args.mapping_overrides.read_text(encoding="utf-8"))
                if args.mapping_overrides else None
            )
            result = ingest_pdf(pdf_path, manifest, args.database, mapping_overrides)
            if static_report is not None:
                result["static_layout"] = persist_static_layout_discovery(str(args.database), static_report)
                result["reviewed_static_mapping"] = apply_static_layout_mappings(
                    str(args.database), static_mapping,
                )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest")
            raise SystemExit(2)
    elif args.command == "ingest-tree":
        try:
            print(json.dumps(ingest_tree(
                args.root, args.database,
                include_document_coverage=args.include_document_coverage,
            ), ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_tree")
            raise SystemExit(2)
    elif args.command == "ingest-layout-profile":
        try:
            result = ingest_layout_profile(args.profile, args.database)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_layout_profile")
            raise SystemExit(2)
    elif args.command == "describe-layout-profile":
        try:
            result = describe_layout_profile(args.database, args.profile_id)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "describe_layout_profile")
            raise SystemExit(2)
    elif args.command == "ingest-page":
        try:
            if args.url:
                if not args.form_id or not args.family or not args.language:
                    raise ValueError("--url requires --form-id, --family, and --language")
                discovery = discover_landing_page(
                    args.url, args.artifact_dir / "discovery", expected_sha256=args.page_sha256,
                    form_id=args.form_id, family=args.family, language=args.language,
                    seed_kind="form_landing_page",
                )
            else:
                discovery = json.loads(args.discovery_page.read_text(encoding="utf-8"))
                if not isinstance(discovery, dict) or discovery.get("operation") != "discover":
                    raise ValueError("--discovery-page must contain a one-page discovery result")
            result = ingest_discovered_page(
                discovery, role=args.role, edition=args.edition, database=args.database,
                artifact_dir=args.artifact_dir / "pdfs", source_url=args.source_url,
                pdf_path=args.pdf, manifest_path=args.manifest_output,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_page")
            raise SystemExit(2)
    elif args.command == "ingest-crawl":
        try:
            crawl = json.loads(args.crawl.read_text(encoding="utf-8"))
            selections = json.loads(args.selection.read_text(encoding="utf-8"))
            result = ingest_discovery_crawl(
                crawl, selections, args.source_root, args.database, args.artifact_dir,
                include_document_coverage=args.include_document_coverage,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_crawl")
            raise SystemExit(2)
    elif args.command == "ingest-package":
        try:
            crawl = json.loads(args.crawl.read_text(encoding="utf-8"))
            package_result = json.loads(args.package.read_text(encoding="utf-8"))
            edition_plan = json.loads(args.edition_plan.read_text(encoding="utf-8")) if args.edition_plan else None
            result = ingest_package_crawl(
                crawl, package_result, edition_plan,
                args.source_root, args.database, args.artifact_dir,
                include_document_coverage=args.include_document_coverage,
                manifest_root=args.manifest_root,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_package")
            raise SystemExit(2)
    elif args.command == "ingest-t2-inventory":
        try:
            inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
            if args.edition_plan:
                edition_plan = json.loads(args.edition_plan.read_text(encoding="utf-8"))
                plan_resolution = None
            elif args.manifest_root:
                edition_plan, plan_resolution = t2_inventory_plan_from_manifests(
                    inventory, args.manifest_root,
                )
            else:
                edition_plan, plan_resolution = t2_inventory_candidate_plan(
                    inventory, args.exclude_pinned_manifest_root,
                )
            result = ingest_t2_schedule_inventory(
                inventory, edition_plan,
                args.source_root, args.database, args.artifact_dir,
                include_document_coverage=args.include_document_coverage,
            )
            if plan_resolution is not None:
                result["edition_plan_resolution"] = plan_resolution
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_t2_inventory")
            raise SystemExit(2)
    elif args.command == "ingest-xfa-geometry":
        try:
            result = ingest_pdfjs_xfa_geometry(args.database, args.report)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_xfa_geometry")
            raise SystemExit(2)
    elif args.command == "ingest-xfa-geometry-batch":
        try:
            result = ingest_pdfjs_xfa_geometry_batch(args.database, args.report)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_xfa_geometry_batch")
            raise SystemExit(2)
    elif args.command == "ingest-intake-xfa-geometry-batch":
        try:
            result = ingest_pdfjs_xfa_geometry_batch_generic(args.database, args.report)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_intake_xfa_geometry_batch")
            raise SystemExit(2)
    elif args.command == "ingest-intake-xfa-geometry-discovery":
        try:
            result = ingest_pdfjs_xfa_geometry_discovery_generic(args.database, args.report)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_intake_xfa_geometry_discovery")
            raise SystemExit(2)
    elif args.command == "promote-intake-xfa-geometry":
        try:
            result = promote_intake_xfa_geometry(
                args.intake_database, args.catalog_database, args.sha256,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "promote_intake_xfa_geometry")
            raise SystemExit(2)
    elif args.command == "discover":
        try:
            context = {
                "form_id": args.form_id,
                "family": args.family,
                "language": args.language,
                "seed_kind": args.seed_kind,
                "acquired_at": args.acquired_at,
            }
            if args.html:
                html_bytes = args.html.read_bytes()
                html = html_bytes.decode("utf-8", errors="replace")
                result = extract_landing_page(
                    html, args.url, artifact_path=str(args.html), **context,
                )
                digest = hashlib.sha256(html_bytes).hexdigest()
                if args.sha256 and digest != args.sha256:
                    raise ValueError("HTML snapshot SHA-256 does not match --sha256")
                result["seed"]["sha256"] = digest
                result["seed"]["byte_size"] = len(html_bytes)
            else:
                result = discover_landing_page(
                    args.url, args.artifact_dir,
                    expected_sha256=args.sha256, **context,
                )
            schema_path = Path(__file__).parent / "schemas/discovery-page-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "discover")
            raise SystemExit(2)
    elif args.command == "harvest-cra-index":
        try:
            inventory = json.loads(args.index_inventory.read_text(encoding="utf-8"))
            pdf_selections = {}
            for selection in args.pdf_selections or []:
                try:
                    identity, url = selection.split("=", 1)
                    form_id, language = identity.rsplit(":", 1)
                except ValueError as exc:
                    raise ValueError(
                        "--select-pdf must use FORM_ID:LANGUAGE=official-PDF-URL"
                    ) from exc
                key = (form_id.strip().upper(), language.strip().lower())
                if key in pdf_selections:
                    raise ValueError(f"duplicate --select-pdf override for {key[0]}:{key[1]}")
                pdf_selections[key] = url.strip()
            purpose_sources = (
                load_purpose_source_map(args.purpose_source_map)
                if args.purpose_source_map else {}
            )

            def report_harvest_progress(event: dict) -> None:
                print(json.dumps({
                    "contract_version": "1",
                    "operation": "harvest-cra-index-progress", **event,
                }, ensure_ascii=False, sort_keys=True), file=sys.stderr, flush=True)

            result = harvest_index_pdfs(
                inventory, args.database, args.artifact_dir, limit=args.limit,
                form_ids=set(args.form_ids or []),
                pdf_selections=pdf_selections,
                purpose_sources=purpose_sources,
                workers=args.workers, include_static_layout=args.include_static_layout,
                offline=args.offline, landing_evidence_only=args.landing_evidence_only,
                progress_callback=report_harvest_progress,
            )
            schema_path = Path(__file__).parent / "schemas/harvest-cra-index-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "harvest_cra_index")
            raise SystemExit(2)
    elif args.command == "discover-cra-form-index":
        try:
            if args.offline and not args.snapshot_manifest:
                raise ValueError("--offline requires --snapshot-manifest")
            snapshots = json.loads(args.snapshot_manifest.read_text(encoding="utf-8")) if args.snapshot_manifest else None
            result = discover_cra_form_index(
                args.artifact_dir, snapshot_manifest=snapshots, offline=args.offline,
            )
            schema_path = Path(__file__).parent / "schemas/cra-form-index-discovery.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "discover_cra_form_index")
            raise SystemExit(2)
    elif args.command == "reconcile-cra-form-index":
        try:
            result = reconcile_cra_form_index(
                json.loads(args.index_inventory.read_text(encoding="utf-8")),
                {
                    "en": json.loads(args.t1_crawl_en.read_text(encoding="utf-8")),
                    "fr": json.loads(args.t1_crawl_fr.read_text(encoding="utf-8")),
                },
                json.loads(args.t2_inventory.read_text(encoding="utf-8")),
                args.database,
            )
            schema_path = Path(__file__).parent / "schemas/cra-form-index-reconciliation.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "reconcile_cra_form_index")
            raise SystemExit(2)
    elif args.command == "discover-crawl":
        try:
            if args.offline and not args.snapshot_manifest:
                raise ValueError("--offline requires --snapshot-manifest")
            snapshots = json.loads(args.snapshot_manifest.read_text(encoding="utf-8")) if args.snapshot_manifest else None
            result = crawl_landing_pages(
                args.url, args.artifact_dir, form_id=args.form_id, family=args.family,
                language=args.language, seed_kind=args.seed_kind, max_pages=args.max_pages,
                max_depth=args.max_depth, follow_package_pages=args.follow_package_pages,
                snapshot_manifest=snapshots, offline=args.offline,
            )
            schema_path = Path(__file__).parent / "schemas/discovery-crawl-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "discover_crawl")
            raise SystemExit(2)
    elif args.command == "discover-t2-schedules":
        try:
            if args.offline and not args.snapshot_manifest:
                raise ValueError("--offline requires --snapshot-manifest")
            indexes = {
                "en": json.loads(args.index_en.read_text(encoding="utf-8")),
                "fr": json.loads(args.index_fr.read_text(encoding="utf-8")),
            }
            snapshots = json.loads(args.snapshot_manifest.read_text(encoding="utf-8")) if args.snapshot_manifest else None
            publication_evidence = (
                json.loads(args.publication_evidence.read_text(encoding="utf-8"))
                if args.publication_evidence else None
            )
            result = discover_t2_schedule_inventory(
                args.database, indexes, args.artifact_dir,
                snapshot_manifest=snapshots, offline=args.offline,
                publication_evidence=publication_evidence,
                include_all_indexed_schedules=args.all_indexed_schedules,
            )
            schema_path = Path(__file__).parent / "schemas/t2-schedule-discovery.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "discover_t2_schedules")
            raise SystemExit(2)
    elif args.command == "manifest-t2-schedule":
        try:
            inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
            if not isinstance(inventory, dict):
                raise ValueError("T2 schedule inventory must be a JSON object")
            manifest = manifest_from_t2_schedule_inventory(
                inventory, args.form, args.language, args.edition, args.source_url,
            )
            serialized = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "manifest_t2_schedule")
            raise SystemExit(2)
    elif args.command == "manifest-from-discovery":
        try:
            if args.crawl:
                if not args.form:
                    raise ValueError("--form is required with --crawl")
                crawl = json.loads(args.crawl.read_text(encoding="utf-8"))
                if not isinstance(crawl, dict) or crawl.get("operation") != "discover_crawl":
                    raise ValueError("crawl must be a package discovery crawl result")
                crawl_pages = crawl.get("pages")
                if not isinstance(crawl_pages, list):
                    raise ValueError("crawl result must contain a pages array")
                pages = []
                for item in crawl_pages:
                    if not isinstance(item, dict):
                        continue
                    discovery = item.get("discovery")
                    if isinstance(discovery, dict):
                        seed = discovery.get("seed")
                        if isinstance(seed, dict) and seed.get("form_id") == args.form:
                            pages.append(discovery)
                if len(pages) != 1:
                    raise ValueError(f"crawl must contain exactly one discovered form {args.form}")
                page = pages[0]
            else:
                page = json.loads(args.discovery_page.read_text(encoding="utf-8"))
                if not isinstance(page, dict):
                    raise ValueError("discovery page must be a JSON object")
                if args.form and page.get("seed", {}).get("form_id") != args.form:
                    raise ValueError("requested form ID does not match discovery page")
            discovery_schema_path = Path(__file__).parent / "schemas/discovery-page-result.schema.json"
            discovery_schema = json.loads(discovery_schema_path.read_text(encoding="utf-8"))
            from jsonschema.exceptions import ValidationError
            try:
                validate_contract(discovery_schema, page)
            except ValidationError as exc:
                raise ValueError(f"discovery page does not match its contract: {exc.message}") from exc
            manifest = manifest_from_discovery_page(
                page, args.role, args.edition, args.source_url,
            )
            serialized = json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "manifest_from_discovery")
            raise SystemExit(2)
    elif args.command == "ingest-guide":
        try:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            candidates = [
                source for source in manifest.get("guide_sources", [])
                if source.get("language") == args.language and source.get("form_id") == args.guide_form
            ]
            if len(candidates) != 1:
                raise ValueError("manifest must identify exactly one matching guide source")
            source = candidates[0]
            section_keys = source.get("section_keys")
            if args.guide_section:
                if section_keys is not None and args.guide_section not in section_keys:
                    raise ValueError("requested guide section is not declared in the manifest")
                if source.get("section_key") not in {None, args.guide_section}:
                    raise ValueError("requested guide section does not match the manifest")
                source = {**source, "section_key": args.guide_section}
            elif section_keys is not None:
                if len(section_keys) != 1:
                    raise ValueError("--guide-section is required when the guide source has multiple sections")
                source = {**source, "section_key": section_keys[0]}
            html_path = args.html
            if html_path is None:
                # CRA's HTML embeds per-request Akamai telemetry, so a manifest
                # hash is a snapshot reference, not a stable live-response hash.
                # Keep every fetched response content-addressed and record its
                # actual digest without rewriting the manifest.
                html_path, digest = fetch_html(source["source_url"], args.artifact_dir)
                source = {**source, "sha256": digest, "artifact_path": str(html_path)}
            result = ingest_guide_html(args.database, manifest, source, html_path)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_guide")
            raise SystemExit(2)
    elif args.command == "describe":
        try:
            result = describe_form(
                args.database, args.form, args.language, args.edition,
                include_text_spans=args.include_text_spans,
                include_vector_items=args.include_vector_items,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "describe")
            raise SystemExit(2)
    elif args.command == "diff-editions":
        try:
            result = compare_editions(
                args.database, args.form, args.from_edition, args.to_edition, args.language,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "diff_editions")
            raise SystemExit(2)
    elif args.command == "draft-override-migration":
        try:
            result = draft_mapping_override_migration(
                args.database, args.form, args.from_edition, args.to_edition, args.language,
            )
            schema_path = Path(__file__).parent / "schemas/mapping-override-migration-draft.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "draft_override_migration")
            raise SystemExit(2)
    elif args.command == "package":
        try:
            context = json.loads(args.context.read_text(encoding="utf-8")) if args.context else {}
            if not isinstance(context, dict):
                raise ValueError("package context must be a JSON object")
            discovery_crawl = (
                json.loads(args.discovery_crawl.read_text(encoding="utf-8"))
                if args.discovery_crawl else None
            )
            if discovery_crawl is not None and not isinstance(discovery_crawl, dict):
                raise ValueError("package discovery crawl must be a JSON object")
            result = describe_package(
                args.database, args.form, args.edition, args.language, context, discovery_crawl,
            )
            schema_path = Path(__file__).parent / "schemas/package-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "package")
            raise SystemExit(2)
    elif args.command == "fill-package":
        try:
            request = json.loads(args.request.read_text(encoding="utf-8"))
            if not isinstance(request, dict):
                raise ValueError("package request must be a JSON object")
            result = fill_package(args.database, request)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_package")
            raise SystemExit(2)
    elif args.command == "report":
        try:
            result = catalog_report(args.database)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "report")
            raise SystemExit(2)
    elif args.command == "audit-xfa-reads":
        try:
            result = audit_xfa_reads(args.database, args.source_root)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({
                "operation": result["operation"],
                "status": result["status"],
                "summary": result["summary"],
                "output": str(args.output),
            }, ensure_ascii=False, sort_keys=True))
            if result["status"] != "complete":
                raise SystemExit(1)
        except SystemExit:
            raise
        except Exception as exc:
            _emit_error(exc, "audit_xfa_reads")
            raise SystemExit(2)
    elif args.command == "read":
        try:
            result = read_form(
                args.pdf, args.database, args.form, args.edition, args.language,
                args.field_ids, args.artifact_sha256,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read")
            raise SystemExit(2)
    elif args.command == "fill":
        try:
            values = json.loads(args.values.read_text(encoding="utf-8"))
            result = fill_form(
                args.template, values, args.output, args.database,
                args.form, args.edition, args.language, args.artifact_sha256,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill")
            raise SystemExit(2)
    elif args.command == "read-static":
        try:
            result = read_static_form(
                args.pdf, args.database, args.form, args.edition, args.language, args.field_ids,
                ocr=args.ocr, artifact_sha256=args.artifact_sha256,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "read_static")
            raise SystemExit(2)
    elif args.command == "fill-static":
        try:
            values = json.loads(args.values.read_text(encoding="utf-8"))
            if not isinstance(values, dict):
                raise ValueError("static fill values must be a JSON object")
            result = fill_static_form(
                args.template, values, args.output, args.database,
                args.form, args.edition, args.language,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "fill_static")
            raise SystemExit(2)
    elif args.command == "discover-static-layout":
        try:
            pdf_bytes = args.pdf.read_bytes()
            additional_spans = {}
            if args.database:
                additional_spans = load_intake_ocr_spans(
                    args.database, hashlib.sha256(pdf_bytes).hexdigest(),
                )
            result = discover_static_layout(
                pdf_bytes, additional_text_spans_by_page=additional_spans,
            )
            if args.database:
                result["database_load"] = persist_static_layout_discovery(str(args.database), result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "discover_static_layout")
            raise SystemExit(2)
    elif args.command == "ingest-bbox-fields":
        try:
            if args.handoff_dir:
                result = import_bbox_handoff(args.database, args.pdf, args.handoff_dir)
            else:
                result = import_bbox_field_report(args.database, args.pdf, args.report)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "ingest_bbox_fields")
            raise SystemExit(2)
    elif args.command == "reclassify-static-layout-types":
        try:
            result = reclassify_static_layout_types(
                args.database, from_version=args.from_version, limit=args.limit,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "reclassify_static_layout_types")
            raise SystemExit(2)
    elif args.command == "review-static-layout":
        try:
            document = json.loads(args.mapping.read_text(encoding="utf-8"))
            result = apply_static_layout_mappings(str(args.database), document)
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "review_static_layout")
            raise SystemExit(2)
    elif args.command == "review-static-candidates":
        try:
            result = review_static_field_candidates(
                str(args.database), args.source_sha256, args.field_id,
                args.reviewer, args.rationale,
            )
            print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "review_static_candidates")
            raise SystemExit(2)
    elif args.command == "suggest-static-crosswalk":
        try:
            result = suggest_static_semantic_crosswalk(
                args.database, args.source_sha256, args.extractor_version,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_static_semantic_crosswalk")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-static-pairs":
        try:
            result = suggest_bilingual_static_pairs(
                args.database, args.english_sha256, args.french_sha256, args.extractor_version,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_static_pairs")
            raise SystemExit(2)
    elif args.command == "draft-bilingual-static-mappings":
        try:
            crosswalk = json.loads(args.crosswalk.read_text(encoding="utf-8"))
            result = draft_bilingual_static_mappings(
                crosswalk, args.english_edition, args.french_edition, args.identifier_kind,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(json.dumps({
                "operation": "draft_bilingual_static_mappings",
                "mapping_candidate_count": result["mapping_candidate_count"],
                "unresolved_pair_count": len(result["unresolved_pairs"]),
                "applicable_to_ingest": False,
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "draft_bilingual_static_mappings")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-xfa-pairs":
        try:
            result = suggest_bilingual_xfa_pairs(
                args.database, args.english_sha256, args.french_sha256,
            )
            persist_bilingual_xfa_pair_report(args.database, result)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_xfa_pairs")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-xfa-index-pairs":
        try:
            result = suggest_bilingual_xfa_index_pairs(
                args.database, form_ids=args.form_ids, limit=args.limit,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_xfa_index_pairs")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-pdf-rule-pairs":
        try:
            result = suggest_bilingual_pdf_rule_pairs(
                args.database, args.english_sha256, args.french_sha256,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_pdf_rule_pairs")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-pdf-rule-index-pairs":
        try:
            result = suggest_bilingual_pdf_rule_index_pairs(
                args.database, form_ids=args.form_ids, limit=args.limit,
                form_prefixes=args.form_prefixes,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_pdf_rule_index_pairs")
            raise SystemExit(2)
    elif args.command == "review-bilingual-pdf-rule-pairs":
        try:
            result = review_bilingual_pdf_rule_pairs(args.database, args.review)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "review_bilingual_pdf_rule_pairs")
            raise SystemExit(2)
    elif args.command == "draft-bilingual-xfa-index-mappings":
        try:
            edition_ids = (json.loads(args.edition_map.read_text(encoding="utf-8"))
                           if args.edition_map else None)
            result = draft_bilingual_xfa_index_mappings(
                args.database, args.output_dir, form_ids=args.form_ids,
                limit=args.limit, edition_ids=edition_ids,
            )
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "draft_bilingual_xfa_index_mappings")
            raise SystemExit(2)
    elif args.command == "draft-bilingual-xfa-mappings":
        try:
            crosswalk = json.loads(args.crosswalk.read_text(encoding="utf-8"))
            result = draft_bilingual_xfa_mappings(
                crosswalk, args.edition, args.identifier_kind,
            )
            persisted = (persist_bilingual_xfa_mapping_draft(args.database, result)
                         if args.database else None)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(json.dumps({
                "operation": "draft_bilingual_xfa_mappings",
                "mapping_candidate_count": result["mapping_candidate_count"],
                "unresolved_pair_count": len(result["unresolved_pairs"]),
                "persisted_proposal_set": persisted,
                "applicable_to_ingest": False,
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "draft_bilingual_xfa_mappings")
            raise SystemExit(2)
    elif args.command == "review-bilingual-xfa-mappings":
        try:
            draft = json.loads(args.draft.read_text(encoding="utf-8"))
            review = json.loads(args.review.read_text(encoding="utf-8"))
            manifests = {
                "en": json.loads(args.manifest_en.read_text(encoding="utf-8")),
                "fr": json.loads(args.manifest_fr.read_text(encoding="utf-8")),
            }
            result = review_bilingual_xfa_mapping_draft(
                draft, review.get("reviewer"), review.get("decisions"), args.database, manifests,
            )
            schema_path = Path(__file__).parent / "schemas/bilingual-xfa-review-result.schema.json"
            schema = json.loads(schema_path.read_text(encoding="utf-8"))
            validate_contract(schema, result)
            outputs = {
                "en": args.output_dir / "en.reviewed.manifest.json",
                "fr": args.output_dir / "fr.reviewed.manifest.json",
                "result": args.output_dir / "review-result.json",
            }
            input_paths = {args.draft.resolve(), args.review.resolve(),
                           args.manifest_en.resolve(), args.manifest_fr.resolve()}
            if any(path.resolve() in input_paths for path in outputs.values()):
                raise ValueError("review outputs must not overwrite their input evidence")
            args.output_dir.mkdir(parents=True, exist_ok=True)
            outputs["en"].write_text(json.dumps(result["reviewed_manifests"]["en"],
                                                ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                                     encoding="utf-8")
            outputs["fr"].write_text(json.dumps(result["reviewed_manifests"]["fr"],
                                                ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                                     encoding="utf-8")
            outputs["result"].write_text(json.dumps(result, ensure_ascii=False,
                                                   sort_keys=True, indent=2) + "\n",
                                         encoding="utf-8")
            print(json.dumps({
                "operation": result["operation"], "status": result["status"],
                "approved_field_count": result["approved_field_count"],
                "approved_option_mapping_count": result["approved_option_mapping_count"],
                "approved_repeated_checkbox_group_count": result[
                    "approved_repeated_checkbox_group_count"
                ],
                "excluded_field_count": result["excluded_field_count"],
                "unreviewed_field_count": result["unreviewed_field_count"],
                "applied_to_catalog": False, "capability_promoted": False,
                "output_dir": str(args.output_dir),
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "review_bilingual_xfa_mapping_draft")
            raise SystemExit(2)
    elif args.command == "build-bilingual-xfa-fill-request":
        try:
            draft = json.loads(args.draft.read_text(encoding="utf-8"))
            field_values = json.loads(args.values.read_text(encoding="utf-8"))
            result = build_bilingual_xfa_fill_request(draft, args.language, field_values)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({
                "operation": "build_bilingual_xfa_fill_request",
                "template_sha256": result["template_sha256"],
                "field_count": len(result["values"]),
                "status": "review_required",
            }, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "build_bilingual_xfa_fill_request")
            raise SystemExit(2)
    elif args.command == "draft-static-mapping":
        try:
            crosswalk = json.loads(args.crosswalk.read_text(encoding="utf-8"))
            result = draft_static_mapping_request(
                crosswalk, args.reviewer, args.printed_identifiers,
                include_unknown_types=args.include_unknown_types,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(json.dumps({
                "operation": "draft_static_mapping",
                "mapping_count": len(result["mappings"]),
                "review_status": "review_required",
                "writable": False,
                "output": str(args.output),
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "draft_static_mapping")
            raise SystemExit(2)
    elif args.command == "suggest-xfa-crosswalk":
        try:
            result = suggest_xfa_crosswalk(args.database, args.source_sha256, args.target_sha256)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "suggest_xfa_crosswalk")
            raise SystemExit(2)
    elif args.command == "draft-xfa-mappings":
        try:
            result = draft_xfa_mapping_proposal(args.database, args.sha256)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            if args.output:
                args.output.parent.mkdir(parents=True, exist_ok=True)
                args.output.write_text(serialized + "\n", encoding="utf-8")
            print(serialized)
        except Exception as exc:
            _emit_error(exc, "draft_xfa_mapping_proposal")
            raise SystemExit(2)
    elif args.command == "draft-xfa-mapping-queue":
        try:
            result = draft_xfa_mapping_queue(args.database, args.output_dir)
            print(json.dumps({
                "operation": result["operation"],
                "status": result["status"],
                "counts": result["counts"],
                "output": str(args.output_dir / "index.json"),
                "semantic_mappings_created": result["semantic_mappings_created"],
                "capabilities_promoted": result["capabilities_promoted"],
            }, ensure_ascii=False, sort_keys=True))
            if result["failures"]:
                raise SystemExit(1)
        except SystemExit:
            raise
        except Exception as exc:
            _emit_error(exc, "draft_xfa_mapping_queue")
            raise SystemExit(2)
    elif args.command == "review-xfa-mappings":
        try:
            proposal = json.loads(args.proposal.read_text(encoding="utf-8"))
            review = json.loads(args.review.read_text(encoding="utf-8"))
            review_result = review_xfa_mapping_proposal(
                proposal, review.get("reviewer"), review.get("decisions"),
            )
            result = review_result
            if args.manifest_input:
                manifest = json.loads(args.manifest_input.read_text(encoding="utf-8"))
                result = merge_reviewed_xfa_fragment(manifest, review_result)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                encoding="utf-8",
            )
            print(json.dumps({
                "operation": review_result["operation"],
                "status": "manifest_written" if args.manifest_input else review_result["status"],
                "approved_mapping_count": review_result["approved_mapping_count"],
                "excluded_candidate_count": review_result["excluded_candidate_count"],
                "output": str(args.output),
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "review_xfa_mapping_proposal")
            raise SystemExit(2)
    elif args.command == "suggest-bilingual-xfa-reuse":
        try:
            source_manifest = json.loads(args.source_manifest.read_text(encoding="utf-8"))
            target_proposal = json.loads(args.target_proposal.read_text(encoding="utf-8"))
            source_proposal = (
                json.loads(args.source_proposal.read_text(encoding="utf-8"))
                if args.source_proposal else None
            )
            result = suggest_bilingual_xfa_mapping_reuse(
                source_manifest, target_proposal, source_proposal,
            )
            args.output.parent.mkdir(parents=True, exist_ok=True)
            serialized = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)
            args.output.write_text(serialized + "\n", encoding="utf-8")
            print(json.dumps({
                "operation": result["operation"], "status": result["status"],
                **result["counts"], "output": str(args.output),
            }, ensure_ascii=False, sort_keys=True))
        except Exception as exc:
            _emit_error(exc, "suggest_bilingual_xfa_mapping_reuse")
            raise SystemExit(2)


if __name__ == "__main__":
    main()
