"""Manifest-free, evidence-preserving intake for an arbitrary CRA PDF.

This stage catalogs structure only. It deliberately does not claim that a PDF
control is a taxpayer input or assign a tax meaning to printed text.
"""

from __future__ import annotations

import hashlib
from importlib.metadata import PackageNotFoundError, version as package_version
import json
import platform
import re
import shutil
import sqlite3
import subprocess
import threading
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import urlparse

import pypdf
from pypdf import PdfReader

from .ingest import _apply_exact_pdf_tooltips, _canonical_xfa_path, _extract_xfa_fields
from .db_writes import OCR_LOCK, SQLITE_WRITE_LOCK
from .geometry import pdf_rect_to_canonical_top_left
from .pdf_safety import signature_status as _pdf_signature_status
from .pdf_geometry import PageGeometry, read_pdf_geometry
from .pdf_raster import render_pdf_raster

INTAKE_EXTRACTOR_VERSION = "51"
PDF_RULE_EXTRACTOR_VERSION = "generic-pdf-directive-paragraph-v13"
OCR_POLICY = "native_text_plus_bilingual_sparse_page_ocr"
SIGNATURE_POLICY_VERSION = "pdf-signature-state-v1"
_PDFIUM_LOCK = threading.RLock()  # legacy page-object test seam only


@lru_cache(maxsize=1)
def _intake_tool_versions() -> dict[str, str]:
    tesseract_path = shutil.which("tesseract")
    tesseract_version = "not_installed"
    if tesseract_path:
        try:
            probe = subprocess.run(
                [tesseract_path, "--version"], capture_output=True, text=True,
                timeout=2, check=False,
            )
            first_line = (probe.stdout or probe.stderr).splitlines()
            if probe.returncode == 0 and first_line:
                tesseract_version = first_line[0].strip()
            else:
                tesseract_version = "version_unavailable"
        except (OSError, subprocess.TimeoutExpired):
            tesseract_version = "version_unavailable"
    return {
        "python": platform.python_version(),
        "pypdf": pypdf.__version__,
        "pdfplumber": _package_version("pdfplumber"),
        "pypdfium2": _package_version("pypdfium2"),
        "tesseract": tesseract_version,
    }


def _package_version(name: str) -> str:
    try:
        return package_version(name)
    except PackageNotFoundError:
        return "not_installed"


def current_intake_stage_hashes(db: sqlite3.Connection) -> set[str]:
    """Return artifacts whose most recent raw-intake run matches this runtime."""
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_stage_results'",
    ).fetchone():
        return set()
    # Index historical runs so a corpus replay does not rescan the entire
    # stage table for every artifact when resolving the latest run per hash.
    db.execute(
        "CREATE INDEX IF NOT EXISTS intake_stage_results_sha_run_idx "
        "ON intake_stage_results(sha256, stage_run_id DESC)"
    )
    rows = db.execute("""
        WITH latest AS (
          SELECT sha256,MAX(stage_run_id) AS stage_run_id
          FROM intake_stage_results GROUP BY sha256
        )
        SELECT r.sha256,r.stage_status,r.extractor_version,r.configuration_json
        FROM latest JOIN intake_stage_results r USING(stage_run_id)
    """).fetchall()
    current: set[str] = set()
    for digest, status, extractor_version, configuration_json in rows:
        try:
            configuration = json.loads(configuration_json)
        except (TypeError, json.JSONDecodeError):
            continue
        if (
            status == "review_required"
            and extractor_version == INTAKE_EXTRACTOR_VERSION
            and configuration.get("extractor_version") == INTAKE_EXTRACTOR_VERSION
            and configuration.get("pdf_rule_extractor_version") == PDF_RULE_EXTRACTOR_VERSION
            and configuration.get("tool_versions") == _intake_tool_versions()
            and configuration.get("ocr_policy") == OCR_POLICY
            and configuration.get("signature_policy_version") == SIGNATURE_POLICY_VERSION
        ):
            current.add(str(digest))
    return current


SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS intake_documents (
  sha256 TEXT PRIMARY KEY, source_path TEXT NOT NULL, source_url TEXT,
  source_form_id TEXT, source_title TEXT, source_landing_url TEXT, source_language TEXT,
  byte_size INTEGER NOT NULL, pdf_title TEXT, detected_form_id TEXT,
  detected_language TEXT NOT NULL, page_count INTEGER NOT NULL,
  acroform_field_count INTEGER NOT NULL, widget_count INTEGER NOT NULL,
  has_xfa INTEGER NOT NULL, intake_status TEXT NOT NULL DEFAULT 'review_required',
  xfa_template_sha256 TEXT,
  acroform_structure_sha256 TEXT,
  static_layout_structure_sha256 TEXT,
  signature_status TEXT NOT NULL DEFAULT 'not_assessed',
  signature_evidence_json TEXT NOT NULL DEFAULT '[]',
  extractor_version TEXT NOT NULL DEFAULT '1',
  extracted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS intake_stage_results (
  stage_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  sha256 TEXT NOT NULL,
  stage_name TEXT NOT NULL CHECK(stage_name='generic_pdf_intake'),
  stage_status TEXT NOT NULL,
  extractor_version TEXT NOT NULL,
  configuration_json TEXT NOT NULL,
  result_summary_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS intake_stage_results_sha_run_idx
  ON intake_stage_results(sha256, stage_run_id DESC);
CREATE TABLE IF NOT EXISTS intake_document_sources (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  source_url TEXT NOT NULL, source_form_id TEXT NOT NULL DEFAULT '', source_title TEXT,
  landing_url TEXT NOT NULL DEFAULT '', landing_sha256 TEXT NOT NULL DEFAULT '',
  language TEXT NOT NULL DEFAULT '', discovery_method TEXT NOT NULL,
  PRIMARY KEY(sha256, source_url, source_form_id, landing_url, landing_sha256, language)
);
CREATE TABLE IF NOT EXISTS intake_document_purpose_sources (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  form_id TEXT NOT NULL, language TEXT NOT NULL CHECK(language IN ('en','fr')),
  source_url TEXT NOT NULL, source_sha256 TEXT NOT NULL,
  source_title TEXT, purpose_candidate TEXT NOT NULL,
  extraction_method TEXT NOT NULL, evidence_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  PRIMARY KEY(sha256,form_id,language,source_url,source_sha256)
);
CREATE TABLE IF NOT EXISTS intake_pages (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256), page_index INTEGER NOT NULL,
  width REAL NOT NULL, height REAL NOT NULL, rotation INTEGER NOT NULL,
  media_x0 REAL, media_y0 REAL, media_x1 REAL, media_y1 REAL,
  crop_x0 REAL, crop_y0 REAL, crop_x1 REAL, crop_y1 REAL,
  text_content TEXT NOT NULL, text_status TEXT NOT NULL, text_error TEXT,
  PRIMARY KEY(sha256, page_index)
);
CREATE TABLE IF NOT EXISTS intake_controls (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256), control_index INTEGER NOT NULL,
  field_name TEXT, field_type TEXT, max_length INTEGER, page_index INTEGER, x0 REAL, y0 REAL, x1 REAL, y1 REAL,
  pdf_x0 REAL, pdf_y0 REAL, pdf_x1 REAL, pdf_y1 REAL,
  display_x0 REAL, display_y0 REAL, display_x1 REAL, display_y1 REAL,
  value TEXT, tooltip TEXT, nearby_text TEXT NOT NULL,
  candidate_status TEXT NOT NULL DEFAULT 'unmapped_candidate',
  PRIMARY KEY(sha256, control_index)
);
CREATE TABLE IF NOT EXISTS intake_xfa_fields (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256), field_index INTEGER NOT NULL,
  template_path TEXT NOT NULL, field_name TEXT NOT NULL, input_type TEXT, control_type TEXT,
  format_picture TEXT, accessible_label TEXT, label_method TEXT, printed_identifier TEXT,
  identifier_kind TEXT, fill_instruction_candidate TEXT, instruction_method TEXT,
  options_json TEXT NOT NULL, control_states_json TEXT NOT NULL,
  bind_match TEXT, bind_ref TEXT, dataset_path_candidate TEXT, dataset_match_status TEXT,
  pdf_field_candidates_json TEXT NOT NULL, widget_indices_json TEXT NOT NULL,
  access TEXT, max_length INTEGER,
  PRIMARY KEY(sha256, field_index)
);
CREATE TABLE IF NOT EXISTS intake_text_spans (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256), page_index INTEGER NOT NULL,
  span_index INTEGER NOT NULL, extraction_method TEXT NOT NULL DEFAULT 'embedded_text',
  x0 REAL NOT NULL, y0 REAL NOT NULL,
  x1 REAL NOT NULL, y1 REAL NOT NULL, text TEXT NOT NULL,
  PRIMARY KEY(sha256, page_index, span_index)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_candidates (
  sha256 TEXT NOT NULL, page_index INTEGER NOT NULL, span_index INTEGER NOT NULL,
  candidate_id TEXT NOT NULL, language TEXT NOT NULL CHECK(language IN ('en','fr','und')),
  text TEXT NOT NULL, kind_candidate TEXT NOT NULL CHECK(kind_candidate IN
    ('eligibility_condition','calculation_instruction','form_instruction')),
  extraction_method TEXT NOT NULL, review_status TEXT NOT NULL CHECK(review_status='review_required'),
  logic_status TEXT NOT NULL CHECK(logic_status='text_only'),
  PRIMARY KEY(sha256,page_index,span_index), UNIQUE(sha256,candidate_id),
  FOREIGN KEY(sha256,page_index,span_index)
    REFERENCES intake_text_spans(sha256,page_index,span_index)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_candidate_evidence (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, source_order INTEGER NOT NULL,
  page_index INTEGER NOT NULL, span_index INTEGER NOT NULL,
  PRIMARY KEY(sha256,candidate_id,source_order),
  UNIQUE(sha256,candidate_id,page_index,span_index),
  FOREIGN KEY(sha256,candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id),
  FOREIGN KEY(sha256,page_index,span_index)
    REFERENCES intake_text_spans(sha256,page_index,span_index)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_references (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, reference_index INTEGER NOT NULL,
  kind_candidate TEXT NOT NULL CHECK(kind_candidate IN ('line','box')),
  mention_text TEXT NOT NULL, identifiers_json TEXT NOT NULL,
  relation_candidate TEXT NOT NULL CHECK(relation_candidate IN ('single','list','range')),
  role_candidate TEXT NOT NULL CHECK(role_candidate IN ('source','destination','unspecified')),
  role_method TEXT NOT NULL,
  extraction_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  resolution_status TEXT NOT NULL CHECK(resolution_status='unresolved'),
  PRIMARY KEY(sha256,candidate_id,reference_index),
  FOREIGN KEY(sha256,candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_bilingual_pdf_rule_pairs (
  english_sha256 TEXT NOT NULL, french_sha256 TEXT NOT NULL,
  english_candidate_id TEXT NOT NULL, french_candidate_id TEXT NOT NULL,
  reference_signature_json TEXT NOT NULL,
  match_method TEXT NOT NULL CHECK(match_method='exact_reference_signature_v1'),
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  logic_status TEXT NOT NULL CHECK(logic_status='text_only'),
  PRIMARY KEY(english_sha256,french_sha256,english_candidate_id,french_candidate_id),
  FOREIGN KEY(english_sha256,english_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id),
  FOREIGN KEY(french_sha256,french_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_bilingual_pdf_rule_pairs_v2 (
  english_sha256 TEXT NOT NULL, french_sha256 TEXT NOT NULL,
  english_candidate_id TEXT NOT NULL, french_candidate_id TEXT NOT NULL,
  reference_signature_json TEXT NOT NULL,
  match_method TEXT NOT NULL CHECK(match_method='exact_reference_signature_v2'),
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  logic_status TEXT NOT NULL CHECK(logic_status='text_only'),
  PRIMARY KEY(english_sha256,french_sha256,english_candidate_id,french_candidate_id),
  FOREIGN KEY(english_sha256,english_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id),
  FOREIGN KEY(french_sha256,french_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_bilingual_pdf_rule_reviews (
  review_id TEXT PRIMARY KEY,
  english_sha256 TEXT NOT NULL, french_sha256 TEXT NOT NULL,
  english_candidate_id TEXT NOT NULL, french_candidate_id TEXT NOT NULL,
  decision TEXT NOT NULL CHECK(decision IN ('confirmed_equivalent','not_equivalent','defer')),
  reviewer_id TEXT NOT NULL CHECK(length(trim(reviewer_id))>0),
  rationale TEXT NOT NULL,
  decision_sha256 TEXT NOT NULL UNIQUE,
  logic_status TEXT NOT NULL CHECK(logic_status='text_only'),
  applicable_to_ingest INTEGER NOT NULL CHECK(applicable_to_ingest=0),
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(english_sha256,french_sha256,english_candidate_id,french_candidate_id)
    REFERENCES intake_bilingual_pdf_rule_pairs_v2(
      english_sha256,french_sha256,english_candidate_id,french_candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_reference_matches (
  sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL,
  reference_index INTEGER NOT NULL, identifier_index INTEGER NOT NULL,
  kind_candidate TEXT NOT NULL CHECK(kind_candidate IN ('line','box')),
  identifier TEXT NOT NULL, field_candidate_id TEXT NOT NULL,
  match_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  target_status TEXT NOT NULL CHECK(target_status='unresolved'),
  PRIMARY KEY(sha256,rule_candidate_id,reference_index,identifier_index,field_candidate_id),
  FOREIGN KEY(sha256,rule_candidate_id,reference_index)
    REFERENCES intake_pdf_rule_references(sha256,candidate_id,reference_index),
  FOREIGN KEY(sha256,field_candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_field_phrases (
  sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL, phrase_index INTEGER NOT NULL,
  phrase_text TEXT NOT NULL, normalized_phrase TEXT NOT NULL, page_index_hint INTEGER,
  role_candidate TEXT NOT NULL CHECK(role_candidate IN ('source','destination','unspecified')),
  role_method TEXT NOT NULL,
  extraction_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  PRIMARY KEY(sha256,rule_candidate_id,phrase_index),
  FOREIGN KEY(sha256,rule_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_field_phrase_matches (
  sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL, phrase_index INTEGER NOT NULL,
  field_candidate_id TEXT NOT NULL, match_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  target_status TEXT NOT NULL CHECK(target_status='unresolved'),
  PRIMARY KEY(sha256,rule_candidate_id,phrase_index,field_candidate_id),
  FOREIGN KEY(sha256,rule_candidate_id,phrase_index)
    REFERENCES intake_pdf_rule_field_phrases(sha256,rule_candidate_id,phrase_index),
  FOREIGN KEY(sha256,field_candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_source_destination_links (
  sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL, relation_index INTEGER NOT NULL,
  source_reference_index INTEGER NOT NULL, destination_phrase_index INTEGER NOT NULL,
  relation_candidate TEXT NOT NULL CHECK(relation_candidate='source_to_destination'),
  relation_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  resolution_status TEXT NOT NULL CHECK(resolution_status='unresolved'),
  PRIMARY KEY(sha256,rule_candidate_id,relation_index),
  UNIQUE(sha256,rule_candidate_id,source_reference_index,destination_phrase_index),
  FOREIGN KEY(sha256,rule_candidate_id,source_reference_index)
    REFERENCES intake_pdf_rule_references(sha256,candidate_id,reference_index),
  FOREIGN KEY(sha256,rule_candidate_id,destination_phrase_index)
    REFERENCES intake_pdf_rule_field_phrases(sha256,rule_candidate_id,phrase_index)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_reference_source_destination_links (
  sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL, relation_index INTEGER NOT NULL,
  source_reference_index INTEGER NOT NULL, destination_reference_index INTEGER NOT NULL,
  relation_candidate TEXT NOT NULL CHECK(relation_candidate='source_to_destination'),
  relation_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  resolution_status TEXT NOT NULL CHECK(resolution_status='unresolved'),
  PRIMARY KEY(sha256,rule_candidate_id,relation_index),
  UNIQUE(sha256,rule_candidate_id,source_reference_index,destination_reference_index),
  FOREIGN KEY(sha256,rule_candidate_id,source_reference_index)
    REFERENCES intake_pdf_rule_references(sha256,candidate_id,reference_index),
  FOREIGN KEY(sha256,rule_candidate_id,destination_reference_index)
    REFERENCES intake_pdf_rule_references(sha256,candidate_id,reference_index)
);
CREATE TABLE IF NOT EXISTS intake_pdf_rule_cross_document_field_matches (
  source_sha256 TEXT NOT NULL, rule_candidate_id TEXT NOT NULL, relation_index INTEGER NOT NULL,
  target_form_id_candidate TEXT NOT NULL, target_sha256 TEXT NOT NULL,
  target_field_candidate_id TEXT NOT NULL, printed_identifier TEXT NOT NULL,
  match_method TEXT NOT NULL CHECK(match_method='explicit_schedule_and_exact_line_v1'),
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  target_status TEXT NOT NULL CHECK(target_status='unresolved'),
  PRIMARY KEY(source_sha256,rule_candidate_id,relation_index,target_sha256,
              target_field_candidate_id,printed_identifier),
  FOREIGN KEY(source_sha256,rule_candidate_id)
    REFERENCES intake_pdf_rule_candidates(sha256,candidate_id),
  FOREIGN KEY(target_sha256,target_field_candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE INDEX IF NOT EXISTS intake_pdf_rule_cross_document_target_idx
  ON intake_pdf_rule_cross_document_field_matches(target_form_id_candidate,target_sha256);
CREATE TABLE IF NOT EXISTS intake_schema_migrations (
  migration_id TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS intake_field_candidates (
  sha256 TEXT NOT NULL REFERENCES intake_documents(sha256), candidate_id TEXT NOT NULL,
  source_kind TEXT NOT NULL CHECK(source_kind IN ('xfa','acroform')),
  source_index INTEGER NOT NULL, source_ref TEXT NOT NULL, semantic_key_candidate TEXT NOT NULL,
  occurrence_candidate INTEGER NOT NULL, value_type_candidate TEXT NOT NULL,
  value_type_method TEXT NOT NULL DEFAULT 'legacy_unspecified',
  access_candidate TEXT, printed_identifier TEXT, identifier_kind TEXT,
  printed_option_identifier TEXT,
  dataset_status TEXT, pdf_binding_status TEXT NOT NULL,
  review_status TEXT NOT NULL DEFAULT 'review_required',
  PRIMARY KEY(sha256,candidate_id), UNIQUE(sha256,source_kind,source_index)
);
CREATE TABLE IF NOT EXISTS intake_field_printed_references (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, reference_index INTEGER NOT NULL,
  reference_kind TEXT NOT NULL CHECK(reference_kind IN ('box','line')),
  identifier TEXT NOT NULL, mention_text TEXT NOT NULL,
  extraction_method TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  PRIMARY KEY(sha256,candidate_id,reference_index),
  FOREIGN KEY(sha256,candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_field_localizations (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, language TEXT NOT NULL,
  description_candidate TEXT, fill_instruction_candidate TEXT,
  description_method TEXT NOT NULL, instruction_method TEXT,
  localization_language_method TEXT NOT NULL DEFAULT 'legacy_unspecified',
  PRIMARY KEY(sha256,candidate_id,language),
  FOREIGN KEY(sha256,candidate_id) REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_field_widgets (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, control_index INTEGER NOT NULL,
  binding_status TEXT NOT NULL,
  PRIMARY KEY(sha256,candidate_id,control_index),
  FOREIGN KEY(sha256,candidate_id) REFERENCES intake_field_candidates(sha256,candidate_id),
  FOREIGN KEY(sha256,control_index) REFERENCES intake_controls(sha256,control_index)
);
CREATE TABLE IF NOT EXISTS intake_xfa_rendered_geometry (
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL, renderer TEXT NOT NULL,
  renderer_version TEXT NOT NULL, page_index INTEGER NOT NULL CHECK(page_index>=0),
  x0 REAL NOT NULL, y0 REAL NOT NULL, x1 REAL NOT NULL, y1 REAL NOT NULL,
  page_width_points REAL NOT NULL CHECK(page_width_points>0),
  page_height_points REAL NOT NULL CHECK(page_height_points>0),
  coordinate_space TEXT NOT NULL CHECK(coordinate_space='xfa_page_top_left_pdf_points'),
  css_pixels_per_pdf_point REAL NOT NULL CHECK(css_pixels_per_pdf_point>0),
  pdfjs_field_id TEXT, source_label TEXT NOT NULL, input_pdf_sha256 TEXT NOT NULL,
  extraction_method TEXT NOT NULL, review_status TEXT NOT NULL CHECK(review_status='review_required'),
  evidence_json TEXT NOT NULL,
  PRIMARY KEY(sha256,candidate_id,renderer,renderer_version),
  FOREIGN KEY(sha256,candidate_id) REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_semantic_proposal_sets (
  proposal_set_id TEXT PRIMARY KEY, form_id TEXT NOT NULL, edition_id TEXT NOT NULL,
  english_sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  french_sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  review_required INTEGER NOT NULL CHECK(review_required=1),
  semantic_mapping_created INTEGER NOT NULL CHECK(semantic_mapping_created=0),
  applicable_to_ingest INTEGER NOT NULL CHECK(applicable_to_ingest=0),
  proposal_json_sha256 TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS intake_semantic_proposals (
  proposal_set_id TEXT NOT NULL REFERENCES intake_semantic_proposal_sets(proposal_set_id),
  field_id_candidate TEXT NOT NULL, identifier_kind_candidate TEXT NOT NULL,
  printed_identifier TEXT, field_key_candidate TEXT,
  occurrence_candidate INTEGER NOT NULL CHECK(occurrence_candidate>=0),
  value_type_candidate TEXT NOT NULL, review_status TEXT NOT NULL CHECK(review_status='review_required'),
  PRIMARY KEY(proposal_set_id,field_id_candidate),
  CHECK((printed_identifier IS NOT NULL AND field_key_candidate IS NULL) OR
        (printed_identifier IS NULL AND field_key_candidate IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS intake_semantic_proposal_localizations (
  proposal_set_id TEXT NOT NULL, field_id_candidate TEXT NOT NULL,
  language TEXT NOT NULL CHECK(language IN ('en','fr')),
  sha256 TEXT NOT NULL, candidate_id TEXT NOT NULL,
  description_candidate TEXT NOT NULL, filling_instruction_candidate TEXT,
  control_states_json TEXT NOT NULL, source_evidence_json TEXT NOT NULL,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  PRIMARY KEY(proposal_set_id,field_id_candidate,language),
  UNIQUE(proposal_set_id,language,candidate_id),
  FOREIGN KEY(proposal_set_id,field_id_candidate)
    REFERENCES intake_semantic_proposals(proposal_set_id,field_id_candidate),
  FOREIGN KEY(sha256,candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
CREATE TABLE IF NOT EXISTS intake_bilingual_xfa_pair_runs (
  pair_run_id TEXT PRIMARY KEY, form_id TEXT NOT NULL,
  english_sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  french_sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
  pairing_method TEXT NOT NULL, pair_count INTEGER NOT NULL CHECK(pair_count>=0),
  report_json_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(english_sha256,french_sha256,pairing_method)
);
CREATE TABLE IF NOT EXISTS intake_bilingual_xfa_pairs (
  pair_run_id TEXT NOT NULL REFERENCES intake_bilingual_xfa_pair_runs(pair_run_id)
    ON DELETE CASCADE,
  pair_index INTEGER NOT NULL CHECK(pair_index>=0),
  path_match_key TEXT NOT NULL, pairing_status TEXT NOT NULL,
  pairing_basis TEXT NOT NULL,
  english_sha256 TEXT, english_candidate_id TEXT,
  french_sha256 TEXT, french_candidate_id TEXT,
  review_status TEXT NOT NULL CHECK(review_status='review_required'),
  semantic_equivalence_asserted INTEGER NOT NULL CHECK(semantic_equivalence_asserted=0),
  pair_evidence_json TEXT NOT NULL,
  PRIMARY KEY(pair_run_id,pair_index), UNIQUE(pair_run_id,path_match_key),
  CHECK((english_sha256 IS NULL)=(english_candidate_id IS NULL)),
  CHECK((french_sha256 IS NULL)=(french_candidate_id IS NULL)),
  FOREIGN KEY(english_sha256,english_candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id),
  FOREIGN KEY(french_sha256,french_candidate_id)
    REFERENCES intake_field_candidates(sha256,candidate_id)
);
"""


def _ensure_schema(db: sqlite3.Connection) -> None:
    db.executescript(SCHEMA)
    stage_table = db.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='intake_stage_results'"
    ).fetchone()
    if stage_table and (
        "check(stage_status='review_required')" in stage_table[0].replace(" ", "").casefold()
        or "referencesintake_documents" in stage_table[0].replace(" ", "").casefold()
    ):
        db.execute("ALTER TABLE intake_stage_results RENAME TO intake_stage_results_legacy")
        db.execute("""CREATE TABLE intake_stage_results (
          stage_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
          sha256 TEXT NOT NULL,
          stage_name TEXT NOT NULL CHECK(stage_name='generic_pdf_intake'),
          stage_status TEXT NOT NULL,
          extractor_version TEXT NOT NULL,
          configuration_json TEXT NOT NULL,
          result_summary_json TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        db.execute("""INSERT INTO intake_stage_results(
          stage_run_id,sha256,stage_name,stage_status,extractor_version,
          configuration_json,result_summary_json,created_at)
          SELECT stage_run_id,sha256,stage_name,stage_status,extractor_version,
          configuration_json,result_summary_json,created_at
          FROM intake_stage_results_legacy""")
        db.execute("DROP TABLE intake_stage_results_legacy")
    proposal_columns = {row[1]: row for row in db.execute(
        "PRAGMA table_info(intake_semantic_proposals)"
    )}
    if proposal_columns and proposal_columns["printed_identifier"][3]:
        # Older proposal databases required a printed box/line number. Rebuild
        # the parent table so path-key proposals can store a true SQL NULL.
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute("BEGIN")
        db.execute("""CREATE TABLE intake_semantic_proposals_v2 (
          proposal_set_id TEXT NOT NULL REFERENCES intake_semantic_proposal_sets(proposal_set_id),
          field_id_candidate TEXT NOT NULL, identifier_kind_candidate TEXT NOT NULL,
          printed_identifier TEXT, field_key_candidate TEXT,
          occurrence_candidate INTEGER NOT NULL CHECK(occurrence_candidate>=0),
          value_type_candidate TEXT NOT NULL,
          review_status TEXT NOT NULL CHECK(review_status='review_required'),
          PRIMARY KEY(proposal_set_id,field_id_candidate),
          CHECK((printed_identifier IS NOT NULL AND field_key_candidate IS NULL) OR
                (printed_identifier IS NULL AND field_key_candidate IS NOT NULL))
        )""")
        old_field_key = "field_key_candidate" in proposal_columns
        db.execute(
            "INSERT INTO intake_semantic_proposals_v2(" 
            "proposal_set_id,field_id_candidate,identifier_kind_candidate,printed_identifier,"
            "field_key_candidate,occurrence_candidate,value_type_candidate,review_status) "
            "SELECT proposal_set_id,field_id_candidate,identifier_kind_candidate,printed_identifier,"
            f"{'field_key_candidate' if old_field_key else 'NULL'},"
            "occurrence_candidate,value_type_candidate,review_status "
            "FROM intake_semantic_proposals"
        )
        db.execute("DROP TABLE intake_semantic_proposals")
        db.execute("ALTER TABLE intake_semantic_proposals_v2 RENAME TO intake_semantic_proposals")
        db.commit()
        db.execute("PRAGMA foreign_keys=ON")
    columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
    for name in ("source_form_id", "source_title", "source_landing_url", "source_language"):
        if name not in columns:
            db.execute(f"ALTER TABLE intake_documents ADD COLUMN {name} TEXT")
    if "extractor_version" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN extractor_version TEXT NOT NULL DEFAULT '1'")
    if "xfa_template_sha256" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN xfa_template_sha256 TEXT")
    if "acroform_structure_sha256" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN acroform_structure_sha256 TEXT")
    if "static_layout_structure_sha256" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN static_layout_structure_sha256 TEXT")
    if "signature_status" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN signature_status TEXT NOT NULL DEFAULT 'not_assessed'")
    if "signature_evidence_json" not in columns:
        db.execute("ALTER TABLE intake_documents ADD COLUMN signature_evidence_json TEXT NOT NULL DEFAULT '[]'")
    control_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_controls)")}
    if "max_length" not in control_columns:
        db.execute("ALTER TABLE intake_controls ADD COLUMN max_length INTEGER")
    source_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_document_sources)")}
    if "landing_sha256" not in source_columns:
        db.execute("ALTER TABLE intake_document_sources ADD COLUMN landing_sha256 TEXT")
    xfa_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_xfa_fields)")}
    for name in ("fill_instruction_candidate", "instruction_method"):
        if name not in xfa_columns:
            db.execute(f"ALTER TABLE intake_xfa_fields ADD COLUMN {name} TEXT")
    candidate_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_field_candidates)")}
    if "value_type_method" not in candidate_columns:
        db.execute("ALTER TABLE intake_field_candidates ADD COLUMN value_type_method TEXT NOT NULL DEFAULT 'legacy_unspecified'")
    if "printed_option_identifier" not in candidate_columns:
        db.execute("ALTER TABLE intake_field_candidates ADD COLUMN printed_option_identifier TEXT")
    localization_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_field_localizations)")}
    if "localization_language_method" not in localization_columns:
        db.execute("ALTER TABLE intake_field_localizations ADD COLUMN localization_language_method TEXT NOT NULL DEFAULT 'legacy_unspecified'")
    span_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_text_spans)")}
    if "extraction_method" not in span_columns:
        db.execute("ALTER TABLE intake_text_spans ADD COLUMN extraction_method TEXT NOT NULL DEFAULT 'embedded_text'")
    page_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_pages)")}
    for name in ("media_x0", "media_y0", "media_x1", "media_y1",
                 "crop_x0", "crop_y0", "crop_x1", "crop_y1"):
        if name not in page_columns:
            db.execute(f"ALTER TABLE intake_pages ADD COLUMN {name} REAL")
    if "text_error" not in page_columns:
        db.execute("ALTER TABLE intake_pages ADD COLUMN text_error TEXT")
    control_columns = {row[1] for row in db.execute("PRAGMA table_info(intake_controls)")}
    for name in ("pdf_x0", "pdf_y0", "pdf_x1", "pdf_y1",
                 "display_x0", "display_y0", "display_x1", "display_y1"):
        if name not in control_columns:
            db.execute(f"ALTER TABLE intake_controls ADD COLUMN {name} REAL")
    reference_columns = {row[1] for row in db.execute(
        "PRAGMA table_info(intake_pdf_rule_references)")}
    if "role_candidate" not in reference_columns:
        db.execute("ALTER TABLE intake_pdf_rule_references ADD COLUMN "
                   "role_candidate TEXT NOT NULL DEFAULT 'unspecified'")
    if "role_method" not in reference_columns:
        db.execute("ALTER TABLE intake_pdf_rule_references ADD COLUMN "
                   "role_method TEXT NOT NULL DEFAULT 'legacy_unspecified'")
    migration_id = "pdf_rule_printed_references_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        stored_rules = db.execute(
            "SELECT sha256,candidate_id,language,text FROM intake_pdf_rule_candidates "
            "ORDER BY sha256,candidate_id",
        ).fetchall()
        db.executemany(
            "INSERT OR IGNORE INTO intake_pdf_rule_references(" 
            "sha256,candidate_id,reference_index,kind_candidate,mention_text,identifiers_json," 
            "relation_candidate,role_candidate,role_method,extraction_method,review_status,resolution_status) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            [
                (row[0], row[1], reference["reference_index"], reference["kind_candidate"],
                 reference["mention_text"], json.dumps(reference["identifiers"], ensure_ascii=False),
                 reference["relation_candidate"], reference["role_candidate"],
                 reference["role_method"], reference["extraction_method"],
                 "review_required", "unresolved")
                for row in stored_rules
                for reference in _pdf_rule_reference_candidates(row[3])
            ],
        )
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "pdf_rule_reference_field_matches_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        _backfill_pdf_rule_reference_matches(db)
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "pdf_rule_reference_roles_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        rows = db.execute(
            "SELECT r.sha256,r.candidate_id,r.reference_index,p.text "
            "FROM intake_pdf_rule_references r JOIN intake_pdf_rule_candidates p "
            "ON p.sha256=r.sha256 AND p.candidate_id=r.candidate_id",
        ).fetchall()
        for row in rows:
            reference = next((item for item in _pdf_rule_reference_candidates(row[3])
                              if item["reference_index"] == row[2]), None)
            if reference:
                db.execute(
                    "UPDATE intake_pdf_rule_references SET role_candidate=?,role_method=? "
                    "WHERE sha256=? AND candidate_id=? AND reference_index=?",
                    (reference["role_candidate"], reference["role_method"],
                     row[0], row[1], row[2]),
                )
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    phrase_columns = {row[1] for row in db.execute(
        "PRAGMA table_info(intake_pdf_rule_field_phrases)")}
    if "role_candidate" not in phrase_columns:
        db.execute("ALTER TABLE intake_pdf_rule_field_phrases ADD COLUMN "
                   "role_candidate TEXT NOT NULL DEFAULT 'unspecified'")
    if "role_method" not in phrase_columns:
        db.execute("ALTER TABLE intake_pdf_rule_field_phrases ADD COLUMN "
                   "role_method TEXT NOT NULL DEFAULT 'legacy_unspecified'")
    migration_id = "pdf_rule_amount_letter_field_phrases_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        _backfill_pdf_rule_field_phrases(db)
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "pdf_rule_field_phrase_roles_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        rows = db.execute(
            "SELECT p.sha256,p.rule_candidate_id,p.phrase_index,r.text "
            "FROM intake_pdf_rule_field_phrases p JOIN intake_pdf_rule_candidates r "
            "ON r.sha256=p.sha256 AND r.candidate_id=p.rule_candidate_id",
        ).fetchall()
        for row in rows:
            phrase = next((item for item in _pdf_rule_field_phrase_candidates(row[3])
                           if item["phrase_index"] == row[2]), None)
            if phrase:
                db.execute(
                    "UPDATE intake_pdf_rule_field_phrases SET role_candidate=?,role_method=? "
                    "WHERE sha256=? AND rule_candidate_id=? AND phrase_index=?",
                    (phrase["role_candidate"], phrase["role_method"],
                     row[0], row[1], row[2]),
                )
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "pdf_rule_source_destination_links_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        _backfill_pdf_rule_source_destination_links(db)
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "pdf_rule_reference_source_destination_links_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        _backfill_pdf_rule_reference_source_destination_links(db)
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))
    migration_id = "intake_field_printed_references_v1"
    if not db.execute(
        "SELECT 1 FROM intake_schema_migrations WHERE migration_id=?", (migration_id,),
    ).fetchone():
        _backfill_intake_field_printed_references(db)
        db.execute("INSERT INTO intake_schema_migrations(migration_id) VALUES(?)", (migration_id,))


def _nullable_bbox(values: list[Any]) -> list[float] | None:
    return [float(value) for value in values] if all(value is not None for value in values) else None


def _pdfplumber_text_spans(page: Any, method: str) -> list[dict[str, Any]]:
    """Compatibility adapter for legacy tests that provide a PDFPlumber page."""
    spans = []
    for line in page.extract_text_lines(return_chars=True):
        chars = sorted(line.get("chars", []), key=lambda char: float(char["x0"]))
        groups: list[list[dict[str, Any]]] = []
        for char in chars:
            if not groups:
                groups.append([char])
                continue
            previous = groups[-1][-1]
            gap = float(char["x0"]) - float(previous["x1"])
            same_style = (char.get("fontname"), round(float(char.get("size", 0)), 2)) == (
                previous.get("fontname"), round(float(previous.get("size", 0)), 2),
            )
            if not same_style or gap > max(3.0, float(char.get("size", 0)) * 0.35):
                groups.append([char])
            else:
                groups[-1].append(char)
        for group in groups:
            text_parts = []
            for index, char in enumerate(group):
                if index and float(char["x0"]) - float(group[index - 1]["x1"]) > 0.5:
                    text_parts.append(" ")
                text_parts.append(str(char.get("text", "")))
            text = "".join(text_parts).rstrip()
            if text.strip():
                spans.append({
                    "bbox": [min(float(char["x0"]) for char in group),
                             min(float(char["top"]) for char in group),
                             max(float(char["x1"]) for char in group),
                             max(float(char["bottom"]) for char in group)],
                    "text": text, "extraction_method": method,
                })
    return spans


def _geometry_text_spans(page: PageGeometry, method: str) -> list[dict[str, Any]]:
    """Build styled text spans from the backend-neutral positioned glyphs."""
    spans = []
    glyphs = [item for item in page.of_kind("glyph") if not (item.text or "").isspace()]
    line_groups: dict[int, list[Any]] = {}
    for glyph in glyphs:
        line_index = glyph.values().get("line_index")
        if isinstance(line_index, int):
            line_groups.setdefault(line_index, []).append(glyph)
    if line_groups:
        # Preserve the source reader's visual line decisions as neutral model
        # metadata. This avoids rebuilding lines from glyph y-coordinates,
        # which splits T4 labels with mixed font sizes.
        rows = [line_groups[index] for index in sorted(line_groups)]
    else:
        rows: list[list[Any]] = []
        for glyph in sorted(glyphs, key=lambda item: (
            item.bbox.top, item.bbox.left, item.source_order,
        )):
            center_y = (glyph.bbox.top + glyph.bbox.bottom) / 2
            row = next((candidate for candidate in rows if abs(
                center_y - sum((item.bbox.top + item.bbox.bottom) / 2 for item in candidate)
                / len(candidate)
            ) <= 2.0), None)
            if row is None:
                rows.append([glyph])
            else:
                row.append(glyph)
    for line in rows:
        chars = sorted(line, key=lambda item: (
            item.bbox.left,
            item.values().get("line_char_index", item.source_order),
        ))
        groups: list[list[dict[str, Any]]] = []
        for glyph in chars:
            values = glyph.values()
            char = {
                "x0": glyph.bbox.left, "top": glyph.bbox.top,
                "x1": glyph.bbox.right, "bottom": glyph.bbox.bottom,
                "text": glyph.text or "", "fontname": values.get("fontname"),
                "size": values.get("size", 0),
            }
            if not groups:
                groups.append([char])
                continue
            previous = groups[-1][-1]
            gap = float(char["x0"]) - float(previous["x1"])
            same_style = (char.get("fontname"), round(float(char.get("size", 0)), 2)) == (
                previous.get("fontname"), round(float(previous.get("size", 0)), 2),
            )
            if not same_style or gap > max(3.0, float(char.get("size", 0)) * 0.35):
                groups.append([char])
            else:
                groups[-1].append(char)
        for group in groups:
            text_parts: list[str] = []
            for index, char in enumerate(group):
                if index and float(char["x0"]) - float(group[index - 1]["x1"]) > 0.5:
                    text_parts.append(" ")
                text_parts.append(str(char.get("text", "")))
            text = "".join(text_parts).rstrip()
            if not text.strip():
                continue
            spans.append({
                "bbox": [min(float(c["x0"]) for c in group), min(float(c["top"]) for c in group),
                         max(float(c["x1"]) for c in group), max(float(c["bottom"]) for c in group)],
                "text": text, "extraction_method": method,
            })
    return spans


def _tesseract_page_text(
    page: Any, *, dpi: int = 200, language: str = "eng+fra",
) -> tuple[str, list[dict[str, Any]]]:
    """Legacy page-object adapter for positioned Tesseract TSV output."""
    from io import BytesIO

    # PDFium is process-global and explicitly not thread-safe, including calls
    # on distinct documents. Keep the native render and bitmap conversion in
    # one critical section; OCR itself can proceed concurrently afterward.
    with _PDFIUM_LOCK:
        image = page.render(scale=dpi / 72).to_pil()
    encoded = BytesIO()
    image.save(encoded, format="PNG")
    return _tesseract_png_text(encoded.getvalue(), image.width, image.height,
                               width_points=image.width * 72 / dpi,
                               height_points=image.height * 72 / dpi,
                               language=language)


def _tesseract_png_text(
    png: bytes, pixel_width: int, pixel_height: int, *,
    width_points: float, height_points: float, language: str,
) -> tuple[str, list[dict[str, Any]]]:
    import csv

    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", language, "--psm", "3", "tsv"],
        input=png, capture_output=True, timeout=120, check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "Tesseract failed")
    rows = csv.DictReader(result.stdout.decode("utf-8", "replace").splitlines(), delimiter="\t")
    x_factor = width_points / pixel_width
    y_factor = height_points / pixel_height
    spans: list[dict[str, Any]] = []
    words: list[str] = []
    for row in rows:
        text = (row.get("text") or "").strip()
        if row.get("level") != "5" or not text:
            continue
        try:
            left, top = float(row["left"]) * x_factor, float(row["top"]) * y_factor
            right = left + float(row["width"]) * x_factor
            bottom = top + float(row["height"]) * y_factor
        except (KeyError, TypeError, ValueError):
            continue
        words.append(text)
        spans.append({"bbox": [left, top, right, bottom], "text": text,
                      "extraction_method": "tesseract_ocr"})
    return " ".join(words), spans


def _page_text_and_spans(
    page: Any, *, pdf_bytes: bytes | None = None,
) -> tuple[str, str, list[dict[str, Any]], str | None]:
    """Extract text and OCR sparse image pages from the intrinsic page model."""
    if isinstance(page, PageGeometry):
        text = page.text or ""
        embedded_spans = _geometry_text_spans(page, "embedded_text") if text.strip() else []
        if not page.of_kind("image"):
            return text, "extracted" if text.strip() else "no_embedded_text", embedded_spans, None
        if text.strip() and sum(char.isalnum() for char in text) >= 30:
            return text, "extracted", embedded_spans, None
        if pdf_bytes is None:
            return text, "ocr_augmentation_unavailable", embedded_spans, (
                "PDF bytes are required to render an image page for OCR"
            )
        try:
            with OCR_LOCK:
                raster = render_pdf_raster(
                    pdf_bytes, page.page_index, scale=200 / 72,
                )
                from PIL import Image
                from io import BytesIO
                image = Image.frombytes(
                    "L", (raster.pixel_width, raster.pixel_height), raster.grayscale,
                )
                encoded = BytesIO()
                image.save(encoded, format="PNG")
                ocr_text, ocr_spans = _tesseract_png_text(
                    encoded.getvalue(), raster.pixel_width, raster.pixel_height,
                    width_points=raster.width_points, height_points=raster.height_points,
                    language="eng+fra",
                )
        except Exception as exc:
            if text.strip():
                return text, "ocr_augmentation_unavailable", embedded_spans, f"{type(exc).__name__}: {exc}"
            return "", "ocr_unavailable", [], f"{type(exc).__name__}: {exc}"
        if not text.strip():
            return ocr_text, "ocr_extracted" if ocr_text.strip() else "ocr_empty", ocr_spans, None
        merged_spans = list(embedded_spans)
        for candidate in ocr_spans:
            x0, y0, x1, y1 = candidate["bbox"]
            area = max(0.0, x1 - x0) * max(0.0, y1 - y0)
            duplicate = False
            if area:
                for existing in embedded_spans:
                    a0, b0, a1, b1 = existing["bbox"]
                    overlap = max(0.0, min(x1, a1) - max(x0, a0)) * max(0.0, min(y1, b1) - max(y0, b0))
                    if overlap / area >= 0.5:
                        duplicate = True
                        break
            if not duplicate:
                merged_spans.append(candidate)
        combined_text = "\n".join(part for part in (text.strip(), ocr_text.strip()) if part)
        return combined_text, "ocr_augmented", merged_spans, None

    # Retain the small legacy-page seam for callers that provide a PyMuPDF-
    # compatible page object; production intake uses PageGeometry/PdfRasterBackend.
    if not hasattr(page, "extract_text"):
        try:
            text = page.get_text()
            embedded_spans = _layout_text_spans(
                page.get_text("dict") if text.strip() else {"blocks": []}, "embedded_text",
            )
        except Exception as exc:
            text, embedded_spans = "", []
            embedded_error = f"embedded_text_failed:{type(exc).__name__}"
        else:
            embedded_error = None
        images = page.get_images(full=True)
        if not images or (text.strip() and sum(c.isalnum() for c in text) >= 30):
            return text, "extracted" if text.strip() else "no_embedded_text", embedded_spans, embedded_error
        try:
            with OCR_LOCK:
                textpage = page.get_textpage_ocr(language="eng+fra", dpi=200, full=True)
                ocr_text = page.get_text("text", textpage=textpage)
                ocr_spans = _layout_text_spans(page.get_text("dict", textpage=textpage), "tesseract_ocr")
        except Exception as exc:
            if text.strip():
                return text, "ocr_augmentation_unavailable", embedded_spans, f"{type(exc).__name__}: {exc}"
            return "", "ocr_unavailable", [], f"{type(exc).__name__}: {exc}"
        if not text.strip():
            return ocr_text, "ocr_extracted" if ocr_text.strip() else "ocr_empty", ocr_spans, None
        merged_spans = list(embedded_spans)
        for candidate in ocr_spans:
            x0, y0, x1, y1 = candidate["bbox"]
            area = max(0.0, x1 - x0) * max(0.0, y1 - y0)
            if not area or not any(
                max(0.0, min(x1, b[2]) - max(x0, b[0]))
                * max(0.0, min(y1, b[3]) - max(y0, b[1])) / area >= 0.5
                for span in embedded_spans for b in [span["bbox"]]
            ):
                merged_spans.append(candidate)
        return "\n".join(part for part in (text.strip(), ocr_text.strip()) if part), "ocr_augmented", merged_spans, None
    try:
        text = page.extract_text() or ""
    except Exception as exc:
        text = ""
        embedded_error = f"embedded_text_failed:{type(exc).__name__}"
    else:
        embedded_error = None
    embedded_text = text
    embedded_spans = _pdfplumber_text_spans(page, "embedded_text") if text.strip() else []
    images = page.images
    if not images:
        return text, "extracted" if text.strip() else "no_embedded_text", embedded_spans, embedded_error
    sparse_embedded_text = sum(char.isalnum() for char in text) < 30
    if text.strip() and not sparse_embedded_text:
        return text, "extracted", embedded_spans, None
    try:
        with OCR_LOCK:
            render_page = getattr(page, "_cra_pdfium_page", None)
            if render_page is None:
                raise RuntimeError("PDFium page renderer is unavailable")
            ocr_text, ocr_spans = _tesseract_page_text(render_page)
    except Exception as exc:
        if embedded_text.strip():
            return embedded_text, "ocr_augmentation_unavailable", embedded_spans, f"{type(exc).__name__}: {exc}"
        return "", "ocr_unavailable", [], f"{type(exc).__name__}: {exc}"
    if not embedded_text.strip():
        return ocr_text, "ocr_extracted" if ocr_text.strip() else "ocr_empty", ocr_spans, None

    # Keep OCR geometry only where it adds evidence beyond existing digital text.
    # A substantial overlap usually means the raster and text layer repeat a label.
    merged_spans = list(embedded_spans)
    for candidate in ocr_spans:
        x0, y0, x1, y1 = candidate["bbox"]
        area = max(0.0, x1 - x0) * max(0.0, y1 - y0)
        duplicate = False
        if area:
            for existing in embedded_spans:
                a0, b0, a1, b1 = existing["bbox"]
                overlap = max(0.0, min(x1, a1) - max(x0, a0)) * max(0.0, min(y1, b1) - max(y0, b0))
                if overlap / area >= 0.5:
                    duplicate = True
                    break
        if not duplicate:
            merged_spans.append(candidate)
    combined_text = "\n".join(part for part in (embedded_text.strip(), ocr_text.strip()) if part)
    return combined_text, "ocr_augmented", merged_spans, None


def _layout_text_spans(layout: dict[str, Any], method: str) -> list[dict[str, Any]]:
    spans: list[dict[str, Any]] = []
    for block in layout.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                label = str(span.get("text", ""))
                if label.strip():
                    spans.append({"bbox": span["bbox"], "text": label, "extraction_method": method})
    return spans


def load_intake_ocr_spans(
    database: str | Path, digest: str,
) -> dict[int, list[dict[str, Any]]]:
    """Load persisted OCR spans with page-point geometry for downstream stages."""
    with sqlite3.connect(database) as db:
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='intake_text_spans'"
        )}
        if not tables:
            return {}
        rows = db.execute(
            "SELECT page_index,x0,y0,x1,y1,text,extraction_method "
            "FROM intake_text_spans WHERE sha256=? AND extraction_method='tesseract_ocr' "
            "ORDER BY page_index,span_index",
            (digest,),
        ).fetchall()
    result: dict[int, list[dict[str, Any]]] = {}
    for page_index, x0, y0, x1, y1, text, method in rows:
        result.setdefault(int(page_index), []).append({
            "bbox": [float(x0), float(y0), float(x1), float(y1)],
            "text": str(text),
            "extraction_method": str(method),
        })
    return result


def _pdf_rule_candidates(
    digest: str, span_rows: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Extract explicit directives from visually adjacent PDF text spans.

    This intentionally recognizes only a narrow set of sentence openings. It
    does not infer calculations or validate the tax meaning of any sentence.
    """
    en = re.compile(
        r"^[ \t]*(?:[•·▪◦–—-][ \t]*)*(?:column\s+[1-4]\s*:\s*(?=enter\b|provide\b)|"
        r"if\b|when\b|only if\b|you must\b|you are required to\b|"
        r"you may not\b|do not\b|"
        r"enter\b|complete\b|fill out\b|use this\b|use the\b|calculate\b|report\b|"
        r"see\b|refer\s+to\b|consult\b|"
        r"include\b|exclude\b|attach\b|keep\b|make sure\b|to claim\b)", re.I,
    )
    fr = re.compile(
        r"^[ \t]*(?:[•·▪◦–—-][ \t]*)*(?:colonne\s+[1-4]\s*:\s*(?=inscrivez\b)|"
        r"si\b|lorsque\b|seulement si\b|vous devez\b|vous êtes tenu(?:e)?s? de\b|"
        r"vous ne devez pas\b|"
        r"ne pas\b|inscrivez\b|remplissez\b|utilisez\b|calculez\b|déclarez\b|"
        r"voir\b|consultez\b|consulter\b|reportez-vous\b|"
        r"declarez\b|incluez\b|excluez\b|joignez\b|conservez\b|assurez-vous\b|pour demander\b)", re.I,
    )
    obligation = re.compile(
        r"\b(?:you are required to|vous devez|vous êtes tenu(?:e)?s? de)\b", re.I,
    )
    # Reassemble same-baseline, adjacent spans before applying the matcher.
    # Keep the source indices so the normalized candidate can cite every span.
    lines: list[dict[str, Any]] = []
    by_page: dict[int, list[dict[str, Any]]] = {}
    for span in span_rows:
        by_page.setdefault(int(span["page_index"]), []).append(span)
    for page_index, page_spans in by_page.items():
        ordered = sorted(page_spans, key=lambda item: (
            (float(item["bbox"][1]) + float(item["bbox"][3])) / 2,
            float(item["bbox"][0]),
        ))
        visual_rows: list[list[dict[str, Any]]] = []
        for span in ordered:
            center_y = (float(span["bbox"][1]) + float(span["bbox"][3])) / 2
            if visual_rows:
                row_center = sum((float(item["bbox"][1]) + float(item["bbox"][3])) / 2
                                 for item in visual_rows[-1]) / len(visual_rows[-1])
            else:
                row_center = float("inf")
            if visual_rows and abs(center_y - row_center) <= 2.0:
                visual_rows[-1].append(span)
            else:
                visual_rows.append([span])
        for row in visual_rows:
            row.sort(key=lambda item: float(item["bbox"][0]))
            runs: list[list[dict[str, Any]]] = []
            for span in row:
                if runs and float(span["bbox"][0]) - float(runs[-1][-1]["bbox"][2]) <= 8.0:
                    runs[-1].append(span)
                else:
                    runs.append([span])
            for run in runs:
                pieces = []
                previous = ""
                for run_index, part in enumerate(run):
                    value = str(part["text"])
                    gap = (float(part["bbox"][0]) - float(run[run_index - 1]["bbox"][2])
                           if run_index else 0.0)
                    if (pieces and not previous.endswith(tuple(" \t\n")) and value
                            and value[0] not in ".,;:!?)]}" and gap > 0.5):
                        pieces.append(" ")
                    pieces.append(value)
                    previous = value
                text = " ".join("".join(pieces).split()).strip()
                if text:
                    lines.append({
                        "page_index": page_index,
                        "evidence_spans": run,
                        "span_index": int(run[0]["span_index"]),
                        "text": text,
                        "bbox": [
                            min(float(item["bbox"][0]) for item in run),
                            min(float(item["bbox"][1]) for item in run),
                            max(float(item["bbox"][2]) for item in run),
                            max(float(item["bbox"][3]) for item in run),
                        ],
                    })

    # Join a wrapped continuation only when a recognized directive opened the
    # paragraph and the next visual line remains in the same text column.
    # Paragraph boundaries and bullets stop the join. A continuation can itself
    # begin with an imperative (including French "inscrivez"), so the unfinished
    # prior sentence plus line geometry determine whether it continues.
    directives = (en, fr)
    paragraphs: list[dict[str, Any]] = []
    for line in lines:
        text = line["text"]
        current = None
        next_box = line["bbox"]
        is_bullet = line["text"].lstrip().startswith(("•", "▪", "◦", "–", "—"))
        if not is_bullet:
            # Bilingual pages interleave English and French lines at each
            # baseline. Search earlier open paragraphs in the same column so
            # a neighboring language's line does not break a wrapped sentence.
            for candidate in reversed(paragraphs):
                if candidate["page_index"] != line["page_index"]:
                    continue
                if not candidate["paragraph_open"]:
                    continue
                previous_text = candidate["text"].rstrip()
                if re.search(r"[.!?;:]\s*$", previous_text):
                    continue
                previous_box = candidate["bbox"]
                previous_height = max(1.0, previous_box[3] - previous_box[1])
                vertical_gap = next_box[1] - previous_box[3]
                column_directive = bool(re.match(
                    r"^(?:column|colonne)\s+[1-4]\s*:", previous_text, re.I,
                ))
                same_column = (
                    abs(next_box[0] - previous_box[0]) <= 16.0
                    or (column_directive and 0 <= next_box[0] - previous_box[0] <= 80.0)
                )
                if (
                    vertical_gap <= max(8.0, previous_height * 1.6)
                    and vertical_gap >= -6.0
                    and same_column
                ):
                    current = candidate
                    break

        if current is not None:
            previous_text = current["text"].rstrip()
            previous_box = current["bbox"]
            current["text"] = f'{previous_text} {line["text"]}'.strip()
            current["evidence_spans"].extend(line["evidence_spans"])
            current["bbox"] = [
                min(previous_box[0], next_box[0]), min(previous_box[1], next_box[1]),
                max(previous_box[2], next_box[2]), max(previous_box[3], next_box[3]),
            ]
            current["paragraph_open"] = not bool(re.search(r"[.!?;:]\s*$", current["text"]))
        else:
            paragraphs.append({
                **line,
                "paragraph_open": (
                    any(pattern.match(line["text"]) for pattern in directives)
                    or bool(obligation.search(line["text"]))
                ),
            })

    candidates = []
    for line in paragraphs:
        text = line["text"]
        if not text:
            continue
        normalized = unicodedata.normalize("NFKC", text)
        en_match = (
            bool(en.match(normalized))
            or bool(re.search(r"\byou are required to\b", normalized, re.I))
            or bool(re.search(r"\bon\s+lines?\s+\d{1,6}\b", normalized, re.I))
            or bool(re.search(r"\bor\s+lines?\s+\d{1,6}\b", normalized, re.I))
        )
        fr_match = (
            bool(fr.match(normalized))
            or bool(re.search(r"\b(?:vous devez|vous êtes tenu(?:e)?s? de)\b", normalized, re.I))
            or bool(re.search(r"\bà\s+la\s+ligne\s+\d{1,6}\b", normalized, re.I))
        )
        if not en_match and not fr_match:
            continue
        # PyMuPDF frequently isolates a leading cue such as "If" or the
        # recurring page label "when completed" as its own span. Neither is
        # useful rule evidence without the condition/instruction that follows.
        if len(re.findall(r"\b[\w'-]+\b", normalized)) < 3:
            continue
        language = "en" if en_match and not fr_match else "fr" if fr_match and not en_match else "und"
        directive_text = normalized.casefold()
        conditional = bool(re.search(r"\b(if|when|only if|si|lorsque|seulement si)\b", directive_text))
        # Match calculation verbs only. The noun "calcul" often appears in
        # French schedule titles (for example, "Calcul supplémentaire") and
        # should not turn an instruction to enter a value into a calculation.
        calculation = bool(re.search(r"\b(?:calculate|calculates|calculer|calculez)\b", directive_text))
        kind = "eligibility_condition" if conditional else (
            "calculation_instruction" if calculation else "form_instruction"
        )
        identity = hashlib.sha256(
            f"{digest}\0{line['page_index']}\0"
            f"{','.join(str(span['span_index']) for span in line['evidence_spans'])}\0{text}".encode("utf-8")
        ).hexdigest()[:16]
        candidates.append({
            "page_index": line["page_index"], "span_index": line["span_index"],
            "evidence_spans": line["evidence_spans"],
            "candidate_id": f"pdf-rule:{line['page_index']:04d}:{line['span_index']:05d}:{identity}",
            "language": language, "text": text, "kind_candidate": kind,
            "printed_reference_candidates": _pdf_rule_reference_candidates(text),
            "extraction_method": PDF_RULE_EXTRACTOR_VERSION,
            "review_status": "review_required", "logic_status": "text_only",
        })
    return candidates


def _pdf_rule_reference_candidates(text: str) -> list[dict[str, Any]]:
    """Extract explicit printed line/box mentions without resolving targets."""
    mention_pattern = re.compile(
        r"\b(?P<kind>lines?|lignes?|box(?:es)?|cases?)\s+"
        r"(?P<identifiers>\d{1,6}(?:(?:\s*(?:,|and|or|et|ou|to|through|à|au|"
        r"jusqu['’]?à|[-–])\s*)\d{1,6})*)\b",
        re.IGNORECASE,
    )
    results: list[dict[str, Any]] = []
    for match in mention_pattern.finditer(text):
        kind_text = match.group("kind").casefold()
        kind = "box" if kind_text.startswith(("box", "case")) else "line"
        identifier_text = match.group("identifiers")
        identifiers = re.findall(r"\d{1,6}", identifier_text)
        if not identifiers:
            continue
        if re.search(r"\b(?:to|through|à|au|jusqu['’]?à)\b|[-–]", identifier_text, re.I):
            relation = "range"
        elif re.search(r",|\b(?:and|or|et|ou)\b", identifier_text, re.I):
            relation = "list"
        else:
            relation = "single"
        before = text[max(0, match.start() - 100):match.start()].casefold()
        source_cue = re.search(
            r"(?:\b(?:from|of|using|based\s+on)\s*|"
            r"\b(?:de\s+la|du|des|de|à\s+partir\s+de|provenant\s+de)\s*)$",
            before,
        )
        destination_cue = re.search(
            r"(?:\b(?:on|onto|to|at|in|into|sur|à|dans)\s*|\bà\s+la\s*)$", before,
        )
        explicit_line_destination = re.search(r"(?:\bon\s*|\bor\s*|\bà\s+la\s*)$", before)
        action_cue = re.search(
            r"\b(?:enter|report|transfer|include|calculate|write|put|inscrire|inscrivez|"
            r"reporter|transférer|transférez|calculer|entrez|ajoutez)\b", before,
        )
        if source_cue:
            role, role_method = "source", "bilingual_source_preposition_v1"
        elif explicit_line_destination or (destination_cue and action_cue):
            role, role_method = "destination", "bilingual_action_destination_v1"
        else:
            role, role_method = "unspecified", "no_direction_cue_v1"
        results.append({
            "reference_index": len(results),
            "kind_candidate": kind,
            "mention_text": match.group(0),
            "identifiers": identifiers,
            "relation_candidate": relation,
            "role_candidate": role,
            "role_method": role_method,
            "extraction_method": "generic-pdf-rule-printed-reference-v1",
            "review_status": "review_required",
            "resolution_status": "unresolved",
        })
    return results


def _field_printed_reference_candidates(text: str | None) -> list[dict[str, Any]]:
    """Extract literal box/line identifiers from a field label, preserving printed zeros."""
    if not text:
        return []
    pattern = re.compile(
        r"\b(?P<kind>box(?:es)?|cases?|lines?|lignes?)\s+(?P<identifier>\d{1,6}[A-Za-z]?)\b",
        re.IGNORECASE,
    )
    references = []
    for match in pattern.finditer(text):
        token = match.group("kind").casefold()
        references.append({
            "reference_index": len(references),
            "reference_kind": "box" if token.startswith(("box", "case")) else "line",
            "identifier": match.group("identifier"),
            "mention_text": match.group(0),
            "extraction_method": "field-accessible-label-box-line-reference-v1",
            "review_status": "review_required",
        })
    return references


def _backfill_intake_field_printed_references(db: sqlite3.Connection) -> None:
    """Populate normalized printed references from stored localized field labels."""
    rows = db.execute(
        "SELECT sha256,candidate_id,description_candidate FROM intake_field_localizations "
        "WHERE description_candidate IS NOT NULL ORDER BY sha256,candidate_id",
    ).fetchall()
    db.executemany(
        "INSERT OR IGNORE INTO intake_field_printed_references(" 
        "sha256,candidate_id,reference_index,reference_kind,identifier,mention_text,"
        "extraction_method,review_status) VALUES(?,?,?,?,?,?,?,?)",
        [
            (row[0], row[1], reference["reference_index"], reference["reference_kind"],
             reference["identifier"], reference["mention_text"],
             reference["extraction_method"], reference["review_status"])
            for row in rows for reference in _field_printed_reference_candidates(row[2])
        ],
    )


def _load_field_printed_references(
    db: sqlite3.Connection, sha256: str,
) -> dict[str, list[dict[str, Any]]]:
    """Load normalized, review-required references grouped by intake field candidate."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in db.execute(
        "SELECT candidate_id,reference_kind,identifier,mention_text,extraction_method,"
        "review_status FROM intake_field_printed_references WHERE sha256=? "
        "ORDER BY candidate_id,reference_index", (sha256,),
    ):
        grouped.setdefault(row["candidate_id"], []).append({
            "reference_kind": row["reference_kind"],
            "identifier": row["identifier"],
            "mention_text": row["mention_text"],
            "extraction_method": row["extraction_method"],
            "review_status": row["review_status"],
        })
    return grouped


def persist_document_purpose_source(
    database_path: Path | str, *, sha256: str, form_id: str, language: str,
    source_url: str, source_sha256: str, source_title: str | None,
    purpose_candidate: str, extraction_method: str, evidence_method: str,
) -> None:
    """Store purpose text from an explicitly selected, hash-pinned supporting source."""
    if not re.fullmatch(r"[a-f0-9]{64}", sha256):
        raise ValueError("sha256 must be a lowercase PDF SHA-256 digest")
    if not re.fullmatch(r"[a-f0-9]{64}", source_sha256):
        raise ValueError("source_sha256 must be a lowercase SHA-256 digest")
    if language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    parsed_source_url = urlparse(source_url)
    if (parsed_source_url.scheme != "https"
            or parsed_source_url.hostname not in {"canada.ca", "www.canada.ca"}):
        raise ValueError("purpose source must be an official CRA HTTPS URL")
    if not purpose_candidate.strip():
        raise ValueError("purpose_candidate must not be empty")
    with SQLITE_WRITE_LOCK, sqlite3.connect(database_path, timeout=90) as db:
        _ensure_schema(db)
        db.execute(
            "DELETE FROM intake_document_purpose_sources WHERE sha256=? AND form_id=? "
            "AND language=? AND (source_url<>? OR source_sha256<>?)",
            (sha256, form_id, language, source_url, source_sha256),
        )
        db.execute("""INSERT INTO intake_document_purpose_sources(
            sha256,form_id,language,source_url,source_sha256,source_title,purpose_candidate,
            extraction_method,evidence_method,review_status)
            VALUES(?,?,?,?,?,?,?,?,?,'review_required')
            ON CONFLICT(sha256,form_id,language,source_url,source_sha256) DO UPDATE SET
              source_title=excluded.source_title,purpose_candidate=excluded.purpose_candidate,
              extraction_method=excluded.extraction_method,evidence_method=excluded.evidence_method""",
            (sha256, form_id, language, source_url, source_sha256, source_title,
             purpose_candidate.strip(), extraction_method, evidence_method))


def _normalize_field_phrase(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    normalized = "".join(char for char in decomposed
                         if char.isalnum() and not unicodedata.combining(char))
    if normalized.startswith("montant"):
        normalized = "amount" + normalized[len("montant"):]
    return normalized


def _pdf_rule_field_phrase_candidates(text: str) -> list[dict[str, Any]]:
    """Find explicit amount-letter labels that may name a nearby PDF field."""
    pattern = re.compile(r"\b(?i:amount|montant)\s+[A-Z]{1,2}\d?\b")
    results = []
    page_pattern = re.compile(
        r"\b(?:on|at|sur)\s+(?:(?:the|la)\s+)?page\s+(\d+)\b|"
        r"\bà\s+(?:la\s+)?page\s+(\d+)\b|"
        r"[,;]\s*(?:la\s+)?page\s+(\d+)\b", re.IGNORECASE,
    )
    for match in pattern.finditer(text):
        page_match = page_pattern.search(text[match.end():match.end() + 60])
        page_number = next((int(value) for value in page_match.groups() if value), None) \
            if page_match else None
        before = text[max(0, match.start() - 100):match.start()].casefold()
        action_cue = re.search(
            r"\b(?:enter|report|transfer|include|calculate|write|put|inscrire|inscrivez|"
            r"reporter|transférer|transférez|calculer|entrez|ajoutez)\b", before,
        )
        destination_cue = re.search(
            r"(?:\b(?:on|onto|to|at|in|into|sur|à|au|dans)\s*|\bà\s+la\s*)$",
            before,
        )
        action_object_cue = re.search(
            r"\b(?:enter|report|transfer|include|calculate|write|put|inscrire|inscrivez|"
            r"reporter|transférer|transférez|calculer|entrez|ajoutez)\s+"
            r"(?:(?:the|le|la)\s+|l['’])?$", before,
        )
        if action_cue and (destination_cue or action_object_cue):
            role, role_method = "destination", "bilingual_action_destination_v1"
        else:
            role, role_method = "unspecified", "no_direction_cue_v1"
        results.append({
            "phrase_index": len(results),
            "phrase_text": match.group(0),
            "normalized_phrase": _normalize_field_phrase(match.group(0)),
            "page_index_hint": page_number - 1 if page_number is not None else None,
            "role_candidate": role,
            "role_method": role_method,
            "extraction_method": "generic-pdf-rule-amount-letter-phrase-v1",
            "review_status": "review_required",
        })
    return results


def _backfill_pdf_rule_reference_matches(
    db: sqlite3.Connection, sha256: str | None = None,
) -> None:
    """Persist exact same-document line and choice-option matches for review."""
    if sha256 is None:
        field_rows = db.execute(
            "SELECT sha256,candidate_id,printed_identifier,identifier_kind "
            "FROM intake_field_candidates WHERE printed_identifier IS NOT NULL "
            "AND identifier_kind IN ('line','box') ORDER BY sha256,candidate_id",
        ).fetchall()
        option_rows = db.execute(
            "SELECT c.sha256,c.candidate_id,c.printed_option_identifier,x.accessible_label "
            "FROM intake_field_candidates c JOIN intake_xfa_fields x "
            "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
            "WHERE c.source_kind='xfa' AND c.value_type_candidate='boolean' "
            "AND x.accessible_label IS NOT NULL "
            "AND c.printed_option_identifier IS NOT NULL "
            "ORDER BY c.sha256,c.candidate_id",
        ).fetchall()
        reference_rows = db.execute(
            "SELECT sha256,candidate_id,reference_index,kind_candidate,identifiers_json "
            "FROM intake_pdf_rule_references ORDER BY sha256,candidate_id,reference_index",
        ).fetchall()
    else:
        field_rows = db.execute(
            "SELECT sha256,candidate_id,printed_identifier,identifier_kind "
            "FROM intake_field_candidates WHERE sha256=? AND printed_identifier IS NOT NULL "
            "AND identifier_kind IN ('line','box') ORDER BY candidate_id", (sha256,),
        ).fetchall()
        option_rows = db.execute(
            "SELECT c.sha256,c.candidate_id,c.printed_option_identifier,x.accessible_label "
            "FROM intake_field_candidates c JOIN intake_xfa_fields x "
            "ON x.sha256=c.sha256 AND x.field_index=c.source_index "
            "WHERE c.sha256=? AND c.source_kind='xfa' AND c.value_type_candidate='boolean' "
            "AND x.accessible_label IS NOT NULL "
            "AND c.printed_option_identifier IS NOT NULL ORDER BY c.candidate_id", (sha256,),
        ).fetchall()
        reference_rows = db.execute(
            "SELECT sha256,candidate_id,reference_index,kind_candidate,identifiers_json "
            "FROM intake_pdf_rule_references WHERE sha256=? "
            "ORDER BY candidate_id,reference_index", (sha256,),
        ).fetchall()

    fields_by_identifier: dict[tuple[str, str, str], list[tuple[str, str]]] = {}
    for row in field_rows:
        fields_by_identifier.setdefault((row[0], row[3], row[2]), []).append(
            (row[1], "same_document_exact_printed_identifier_v1")
        )
    for row in option_rows:
        # Only Box/Case labels are valid targets for printed box references;
        # numbered "Option N" labels use the same field but a different key kind.
        box_label = re.search(r"\b(?:box|case)\s+(\d{1,4})\b", row[3], re.I)
        if box_label and box_label.group(1) == row[2]:
            fields_by_identifier.setdefault((row[0], "box", row[2]), []).append(
                (row[1], "same_document_exact_checkbox_option_label_v1")
            )
    matches = []
    for row in reference_rows:
        for identifier_index, identifier in enumerate(json.loads(row[4])):
            for field_candidate_id, match_method in fields_by_identifier.get(
                (row[0], row[3], identifier), [],
            ):
                matches.append((
                    row[0], row[1], row[2], identifier_index, row[3], identifier,
                    field_candidate_id, match_method,
                    "review_required", "unresolved",
                ))
    db.executemany(
        "INSERT OR IGNORE INTO intake_pdf_rule_reference_matches(" 
        "sha256,rule_candidate_id,reference_index,identifier_index,kind_candidate,identifier," 
        "field_candidate_id,match_method,review_status,target_status) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)", matches,
    )


def _backfill_pdf_rule_field_phrases(
    db: sqlite3.Connection, sha256: str | None = None,
) -> None:
    """Persist explicit amount-letter phrases and exact field-path suggestions."""
    if sha256 is None:
        rule_rows = db.execute(
            "SELECT sha256,candidate_id,text FROM intake_pdf_rule_candidates "
            "ORDER BY sha256,candidate_id",
        ).fetchall()
        field_rows = db.execute(
            "SELECT sha256,candidate_id,source_ref FROM intake_field_candidates "
            "ORDER BY sha256,candidate_id",
        ).fetchall()
        page_rows = db.execute(
            "SELECT w.sha256,w.candidate_id,c.page_index FROM intake_field_widgets w "
            "JOIN intake_controls c ON c.sha256=w.sha256 AND c.control_index=w.control_index "
            "ORDER BY w.sha256,w.candidate_id,c.page_index",
        ).fetchall()
    else:
        rule_rows = db.execute(
            "SELECT sha256,candidate_id,text FROM intake_pdf_rule_candidates WHERE sha256=? "
            "ORDER BY candidate_id", (sha256,),
        ).fetchall()
        field_rows = db.execute(
            "SELECT sha256,candidate_id,source_ref FROM intake_field_candidates WHERE sha256=? "
            "ORDER BY candidate_id", (sha256,),
        ).fetchall()
        page_rows = db.execute(
            "SELECT w.sha256,w.candidate_id,c.page_index FROM intake_field_widgets w "
            "JOIN intake_controls c ON c.sha256=w.sha256 AND c.control_index=w.control_index "
            "WHERE w.sha256=? ORDER BY w.candidate_id,c.page_index", (sha256,),
        ).fetchall()

    fields_by_phrase: dict[tuple[str, str], list[str]] = {}
    pages_by_field: dict[tuple[str, str], set[int]] = {}
    for row in page_rows:
        if row[2] is not None:
            pages_by_field.setdefault((row[0], row[1]), set()).add(int(row[2]))
    for row in field_rows:
        leaf = row[2].rsplit(".", 1)[-1]
        normalized = _normalize_field_phrase(leaf)
        fields_by_phrase.setdefault((row[0], normalized), []).append(row[1])

    phrase_rows = []
    match_rows = []
    for row in rule_rows:
        for phrase in _pdf_rule_field_phrase_candidates(row[2]):
            phrase_rows.append((
                row[0], row[1], phrase["phrase_index"], phrase["phrase_text"],
                phrase["normalized_phrase"], phrase["page_index_hint"], phrase["extraction_method"],
                phrase["role_candidate"], phrase["role_method"], phrase["review_status"],
            ))
            for field_candidate_id in fields_by_phrase.get(
                (row[0], phrase["normalized_phrase"]), [],
            ):
                field_pages = sorted(pages_by_field.get((row[0], field_candidate_id), set()))
                if phrase["page_index_hint"] is not None and phrase["page_index_hint"] not in field_pages:
                    continue
                match_method = (
                    "same_document_exact_amount_letter_path_leaf_and_page_hint_v1"
                    if phrase["page_index_hint"] is not None
                    else "same_document_exact_amount_letter_path_leaf_v1"
                )
                match_rows.append((
                    row[0], row[1], phrase["phrase_index"], field_candidate_id,
                    match_method,
                    "review_required", "unresolved",
                ))
    db.executemany(
        "INSERT OR IGNORE INTO intake_pdf_rule_field_phrases(" 
        "sha256,rule_candidate_id,phrase_index,phrase_text,normalized_phrase,page_index_hint,"
        "extraction_method,role_candidate,role_method,review_status) "
        "VALUES(?,?,?,?,?,?,?,?,?,?)", phrase_rows,
    )
    db.executemany(
        "INSERT OR IGNORE INTO intake_pdf_rule_field_phrase_matches(" 
        "sha256,rule_candidate_id,phrase_index,field_candidate_id,match_method,"
        "review_status,target_status) VALUES(?,?,?,?,?,?,?)", match_rows,
    )


def _backfill_pdf_rule_source_destination_links(
    db: sqlite3.Connection, sha256: str | None = None,
) -> None:
    """Link explicit source references to destination field phrases within a rule."""
    query = (
        "SELECT r.sha256,r.candidate_id,r.reference_index,p.phrase_index "
        "FROM intake_pdf_rule_references r JOIN intake_pdf_rule_field_phrases p "
        "ON p.sha256=r.sha256 AND p.rule_candidate_id=r.candidate_id "
        "WHERE r.role_candidate='source' AND p.role_candidate='destination'"
    )
    params: tuple[Any, ...] = ()
    if sha256 is not None:
        query += " AND r.sha256=?"
        params = (sha256,)
    query += " ORDER BY r.sha256,r.candidate_id,r.reference_index,p.phrase_index"
    rows = db.execute(query, params).fetchall()
    counts: Counter[tuple[str, str]] = Counter()
    links = []
    for row in rows:
        key = (row[0], row[1])
        relation_index = counts[key]
        counts[key] += 1
        links.append((
            row[0], row[1], relation_index, row[2], row[3],
            "source_to_destination", "same_rule_directional_mention_cues_v1",
            "review_required", "unresolved",
        ))
    db.executemany(
        "INSERT OR IGNORE INTO intake_pdf_rule_source_destination_links(" 
        "sha256,rule_candidate_id,relation_index,source_reference_index,"
        "destination_phrase_index,relation_candidate,relation_method,review_status,"
        "resolution_status) VALUES(?,?,?,?,?,?,?,?,?)", links,
    )


def _backfill_pdf_rule_reference_source_destination_links(
    db: sqlite3.Connection, sha256: str | None = None,
) -> None:
    """Link printed source and destination mentions found in the same rule."""
    query = (
        "SELECT source.sha256,source.candidate_id,source.reference_index,"
        "destination.reference_index FROM intake_pdf_rule_references source "
        "JOIN intake_pdf_rule_references destination ON destination.sha256=source.sha256 "
        "AND destination.candidate_id=source.candidate_id "
        "WHERE source.role_candidate='source' AND destination.role_candidate='destination'"
    )
    params: tuple[Any, ...] = ()
    if sha256 is not None:
        query += " AND source.sha256=?"
        params = (sha256,)
    query += " ORDER BY source.sha256,source.candidate_id,source.reference_index,destination.reference_index"
    rows = db.execute(query, params).fetchall()
    counts: Counter[tuple[str, str]] = Counter()
    links = []
    for row in rows:
        key = (row[0], row[1])
        relation_index = counts[key]
        counts[key] += 1
        links.append((
            row[0], row[1], relation_index, row[2], row[3],
            "source_to_destination", "same_rule_directional_printed_reference_cues_v1",
            "review_required", "unresolved",
        ))
    db.executemany(
        "INSERT OR IGNORE INTO intake_pdf_rule_reference_source_destination_links(" 
        "sha256,rule_candidate_id,relation_index,source_reference_index,"
        "destination_reference_index,relation_candidate,relation_method,review_status,"
        "resolution_status) VALUES(?,?,?,?,?,?,?,?,?)", links,
    )


def _detect_language(text: str) -> str:
    normalized = "".join(
        char if char.isalnum() else " "
        for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )
    normalized = " ".join(normalized.split())
    # Prefer tax-form vocabulary and instructions over generic words such as
    # "formulaire" or "declaration": English CRA PDFs often include a footer
    # saying that the form is available in French and cite a French-named form.
    english_cues = (
        "canada revenue agency", "tax year", "social insurance number", "last name",
        "enter this amount", "your return", "corporation", "business number",
        "schedule", "income", "amount", "complete and file", "tick the boxes",
    )
    french_cues = (
        "agence du revenu du canada", "annee d imposition", "numero d assurance sociale",
        "nom de famille", "utilisez", "inscrivez", "montant imposable", "societe",
        "numero d entreprise", "annexe", "revenu", "cochez", "remplissez et joignez",
    )
    english = sum(bool(re.search(rf"\b{re.escape(cue)}\b", normalized)) for cue in english_cues)
    french = sum(bool(re.search(rf"\b{re.escape(cue)}\b", normalized)) for cue in french_cues)
    if english >= 2 and french >= 2:
        return "bilingual"
    return "fr" if french > english else "en"


def _candidate_localization_language(
    description: str | None, instruction: str | None,
    source_language: str | None, document_language: str,
) -> tuple[str, str]:
    """Attribute a candidate label to its own language when source PDFs mix languages."""
    text = " ".join(part for part in (description, instruction) if part)
    normalized = "".join(
        char if char.isalnum() else " "
        for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )
    words = set(normalized.split())
    english_cues = {
        "slip", "box", "line", "employer", "employee", "employment", "name",
        "year", "amount", "address", "social", "insurance", "number", "clear",
        "data", "enter", "first", "last", "account", "exempt", "taxable",
        "income", "return", "tax", "declaration",
    }
    french_cues = {
        "feuillet", "ligne", "employeur", "employe", "nom", "annee",
        "montant", "adresse", "numero", "assurance", "sociale", "effacer",
        "donnees", "inscrivez", "prenom", "famille", "compte", "exempte",
        "imposable", "regime", "retraite", "renseignements", "revenu",
        "declaration",
    }
    english_score = len(words & english_cues)
    french_score = len(words & french_cues)
    # "Case" is also an ordinary English word. Treat it as a French printed
    # box cue only when it immediately precedes a numeric identifier.
    french_score += len(re.findall(r"\bcase\s+\d{1,4}\b", normalized))
    if english_score > french_score and english_score:
        return "en", "candidate_label_language_cues_v2"
    if french_score > english_score and french_score:
        return "fr", "candidate_label_language_cues_v2"
    if source_language in {"en", "fr"}:
        return source_language, "source_page_language_fallback"
    if document_language in {"en", "fr"}:
        return document_language, "document_language_fallback"
    return "und", "candidate_language_unresolved"


def _localize_accessible_line_prefix(
    description: str | None, localization_language: str,
) -> tuple[str | None, str | None]:
    """Correct a stale English printed-line prefix on an otherwise French label."""
    if not description:
        return description, None
    if localization_language == "fr":
        localized = re.sub(r"^(\s*)Line(?=\s+\d{1,4}\b)", r"\1Ligne", description, count=1)
        if localized != description:
            return localized, "localized_line_prefix_over_xfa_label_v1"
    return description, None


def _detect_form_id(text: str, metadata: dict[str, Any]) -> str | None:
    # Keep compound identifiers such as T3-RCA and T1-ADJ intact. Put this
    # alternative before the general T-number pattern, which would otherwise
    # stop at the hyphen and report only the parent family (for example T3).
    pattern = r"\b(T\d{1,4}-[A-Z]{1,5}|T\d{1,4}[A-Z]{0,4}|RC\d{1,4}|NR\d{1,4}|GST\d{4}|TP-\d{4}|\d{4}-[A-Z]\d{0,2})\b"
    title_match = re.search(pattern, str(metadata.get("/Title", "")), re.I)
    if title_match:
        return title_match.group(0).upper()

    # Edition-marked page footers are stronger identity evidence than guide or
    # schedule references in the body. A rental return, for example, cites
    # Guide T4036 more often than its own T776 footer appears.
    footer_pattern = rf"({pattern})\s+[EF]\s*\(\s*\d{{2}}\s*\)"
    footer_matches = [match.group(1).upper() for match in re.finditer(footer_pattern, text, re.I)]
    if footer_matches:
        footer_counts = Counter(footer_matches)
        highest_footer_count = max(footer_counts.values())
        footer_leaders = {
            form_id for form_id, count in footer_counts.items()
            if count == highest_footer_count
        }
        return next(form_id for form_id in footer_matches if form_id in footer_leaders)

    # Some official forms omit the two-digit edition marker but still repeat
    # their printed identifier directly above a localized page counter. Treat
    # that structured footer as stronger evidence than incidental references
    # in the body (for example RC592 mentions third-party form T779).
    page_footer_pattern = (
        rf"({pattern})\s+[EF](?:\s*\(\s*\d{{2}}\s*\))?\s*"
        rf"(?:\r?\n\s*)?Page\s+\d+\s+(?:of|de)\s+\d+"
    )
    page_footer_matches = [
        match.group(1).upper() for match in re.finditer(page_footer_pattern, text, re.I)
    ]
    if page_footer_matches:
        footer_counts = Counter(page_footer_matches)
        highest_footer_count = max(footer_counts.values())
        footer_leaders = {
            form_id for form_id, count in footer_counts.items()
            if count == highest_footer_count
        }
        return next(form_id for form_id in page_footer_matches if form_id in footer_leaders)

    # A PDF can mention other CRA forms in its instructions before its own
    # printed identifier appears in the repeated page footer. Use the most
    # frequent document-wide candidate; preserve first occurrence on ties.
    matches = [match.group(0).upper() for match in re.finditer(pattern, text, re.I)]
    if not matches:
        return None
    counts = Counter(matches)
    highest_count = max(counts.values())
    leaders = {form_id for form_id, count in counts.items() if count == highest_count}
    return next(form_id for form_id in matches if form_id in leaders)


def _value_type_candidate(value: str | None) -> str:
    return value if value in {
        "text", "identifier", "decimal", "integer", "percentage", "date", "boolean", "enum", "year",
    } else "unknown"


def _xfa_value_type_candidate(field: Mapping[str, Any]) -> tuple[str, str]:
    """Infer conservative candidate types from native XFA controls and labels."""
    value_type = _value_type_candidate(field.get("input_type"))
    label = re.sub(r"\s+", " ", str(field.get("accessible_label") or "")).casefold()
    position_label = re.search(
        r"\b(?:position\s+or\s+office|job\s+title|titre\s+ou\s+poste|fonction)\b",
        label,
    )
    if position_label:
        return "text", "xfa_role_label_v1"
    count_label = re.search(
        r"\b(?:total\s+)?number\s+of\b|"
        r"\b(?:nombre\s+(?:total\s+)?de|nombre\s+d['’])\b", label,
    )
    amount_label = re.search(r"\b(?:amount|montant|amounts|montants)\b", label)
    percentage_label = re.search(
        r"\bpercent(?:age)?s?\b|\b(?:taux|pourcentages?|pour\s+cent)\b|%", label,
    )
    calculated_line_amount = re.search(
        r"\b(?:line|ligne)\s+\d+\b.*\b(?:multipl(?:y|ied)|multipli[eé]e?s?)\b",
        label,
    )
    calculated_amount_line = calculated_line_amount and count_label and percentage_label
    if value_type in {"decimal", "integer"} and calculated_amount_line:
        return "decimal", "xfa_calculated_line_amount_v1"
    if (value_type in {"decimal", "integer"} and percentage_label and not amount_label
            and not calculated_line_amount):
        return "percentage", "xfa_percentage_label_v1"
    if (value_type == "decimal" and count_label and not amount_label
            and not calculated_line_amount):
        return "integer", "xfa_count_label_v1"
    code_column_label = re.search(
        r"\b(?:field\s+code|payment\s+code|code\s+(?:de\s+)?"
        r"(?:zone|champ|ligne|paiement))\b", label,
    )
    if value_type in {"decimal", "integer"} and code_column_label and not amount_label:
        return "identifier", "xfa_code_column_label_v1"
    receipt_number_label = re.search(
        r"\b(?:tax\s+credit\s+)?receipt\s+number\b|"
        r"\b(?:tax\s+credit\s+)?receipt\s+no\.?\b|"
        r"\bnum[eé]ro\s+du\s+reçu\b", label,
    )
    if value_type == "text" and receipt_number_label:
        return "identifier", "xfa_receipt_number_label_v1"
    certificate_number_label = re.search(
        r"\b(?:cert(?:ificate|ficate)\s+number|"
        r"num[eé]ro\s+(?:du|de)\s+certificat)\b", label,
    )
    if value_type == "text" and certificate_number_label:
        return "identifier", "xfa_certificate_number_label_v1"
    if value_type == "text":
        picture = re.sub(r"\s+", "", str(field.get("format_picture") or "")).casefold()
        english_date_parts = all(
            re.search(rf"\b{word}\b", label) for word in ("year", "month", "day")
        )
        english_date_context = re.search(
            r"\bdate\b|\btax(?:ation)?[\s-]+year(?:[\s-]+end)?\b", label,
        )
        french_date_parts = (
            re.search(r"\bann[eé]es?\b", label)
            and re.search(r"\bmois\b", label)
            and re.search(r"\bjours?\b", label)
        )
        french_date_context = re.search(
            r"\bdate\b|\bfin\s+(?:de\s+l|d)['’]ann[eé]e\b|"
            r"\bann[eé]es?\s+d['’]imposition\b", label,
        )
        compact_date_labels = (
            english_date_parts and english_date_context
        ) or (
            french_date_parts and french_date_context
        )
        if picture == "text{99999999}" and compact_date_labels:
            return "date", "xfa_compact_date_format_and_label_v1"
        four_digit_year = re.search(
            r"\b4\s+digits?\b|\b4\s+chiffres?\b", label,
        )
        tax_year_label = re.search(
            r"\btax(?:ation)?\s+year\b|\bann[eé]e\s+d['’]imposition\b", label,
        )
        year_only = tax_year_label and four_digit_year and not re.search(
            r"\b(?:month|day|mois|jour)\b", label,
        )
        if year_only:
            return "year", "xfa_four_digit_tax_year_label_v1"
        business_number_label = re.search(
            r"\b(?:business\s+number|num[eé]ro\s+d'entreprise)\b", label,
        )
        business_number_label_pattern = re.search(
            r"\b9\s+digits?\b.*\b2\s+letters?\b.*\b4\s+digits?\b|"
            r"\b9\s+chiffres?\b.*\b2\s+lettres?\b.*\b4\s+chiffres?\b",
            label,
        )
        business_number_picture = picture in {
            "text{999999999aa9999}",
            "text{999999999aa9999}|text{999999999aa9999}",
        }
        if business_number_label and (business_number_picture or business_number_label_pattern):
            return "identifier", "xfa_business_number_format_and_label_v1"
        if business_number_label:
            return "identifier", "xfa_business_number_label_v1"
    return value_type, "xfa_input_type"


def _printed_option_identifier(label: str | None, value_type: str) -> str | None:
    """Extract a printed box/case/option number separately from its parent line."""
    if value_type not in {"boolean", "enum"} or not label:
        return None
    match = re.search(r"\b(?:box|case|option)\s+(\d{1,4})\b", label, re.I)
    return match.group(1) if match else None


def _candidate_role(source_kind: str, control_type: str | None) -> tuple[str, str]:
    """Describe observed control structure without claiming tax-field meaning."""
    if source_kind == "xfa":
        if control_type is None:
            return "xfa_no_recognized_ui_control", "xfa_control_type_presence_v1"
        return "xfa_ui_control_candidate", "xfa_control_type_presence_v1"
    return "acroform_widget_candidate", "acroform_widget_presence_v1"


def _xfa_bbox_role_candidate(
    source_ref: str | None, control_type: str | None, accessible_label: str | None,
) -> tuple[str | None, str | None, str | None]:
    """Suggest page-counter helpers that have no answer-area geometry."""
    path = re.sub(r"\[\d+\]", "", str(source_ref or ""))
    tokens = path.split(".")
    if (
        len(tokens) >= 3
        and tokens[-2].casefold() in {"page_number", "pagenumbers"}
        and tokens[-1].casefold() in {"currentpage", "pagecount"}
        and control_type == "numericEdit"
        and not str(accessible_label or "").strip()
    ):
        return "page_counter", "xfa_page_counter_path_candidate_v1", "review_required"
    return None, None, None


def _xfa_pdf_binding_status(native_paths: list[str], widgets: list[int]) -> str:
    if len(widgets) == 1:
        return "unique_widget_path_candidate"
    if len(widgets) > 1:
        return "multiple_widgets_for_native_path"
    if len(native_paths) == 1:
        return "native_field_path_candidate_without_widget"
    if len(native_paths) > 1:
        return "ambiguous_native_field_path_candidates"
    return "no_exact_native_field_path_candidate"


def _bind_xfa_radio_option_widgets(
    xfa_rows: list[tuple[dict[str, Any], list[str], list[int]]],
    controls: list[dict[str, Any]],
    widgets_by_field: dict[str, list[int]],
    pdf_fields: Mapping[str, Any],
) -> list[tuple[dict[str, Any], list[str], list[int]]]:
    """Bind XFA radio option leaves to ordered, matching PDF radio kids."""
    for row_index, (field, native_paths, widget_indices) in enumerate(xfa_rows):
        match = re.fullmatch(
            r"(.+)\.(?:Option\d+|Yes|No|Oui|Non)",
            str(field.get("template_path") or ""),
        )
        if (native_paths or widget_indices or match is None
                or field.get("control_type") != "checkButton"
                or field.get("input_type") != "boolean"):
            continue
        parent_path = match.group(1)
        native_names = [
            str(path) for path in pdf_fields
            if _canonical_xfa_path(str(path)) == parent_path
        ]
        if len(native_names) != 1:
            continue
        native_name = native_names[0]
        native = pdf_fields[native_name]
        if str(native.get("/FT")) != "/Btn" or not int(native.get("/Ff", 0)) & (1 << 15):
            continue
        kids = native.get("/Kids") or []
        options = native.get("/Opt") or []
        control_indices = widgets_by_field.get(native_name, [])
        if (len(kids) < 2 or len(options) != len(kids)
                or len(control_indices) != len(kids)):
            continue
        kid_xrefs = [reference.idnum for reference in kids]
        control_xrefs = [controls[index].get("xref") for index in control_indices]
        if control_xrefs != kid_xrefs:
            continue
        states = field.get("control_states") or []
        if len(states) != 1:
            continue
        state_value = str(states[0].get("value"))

        # XFA OptionN suffixes can preserve the printed option number instead
        # of its ordinal position. For example, T2 Schedule 1 has Option1,
        # Option2, and Option4 backed by a three-item /Opt array [1, 2, 4].
        # Bind only when the single raw XFA state value identifies exactly one
        # native export value; never infer the missing option by proximity.
        matching_option_indices = []
        for index, raw_option in enumerate(options):
            option = raw_option.get_object() if hasattr(raw_option, "get_object") else raw_option
            if isinstance(option, (list, tuple)):
                if len(option) != 2:
                    continue
                option = option[0]
                option = option.get_object() if hasattr(option, "get_object") else option
            if str(option) == state_value:
                matching_option_indices.append(index)
        if len(matching_option_indices) != 1:
            continue
        option_index = matching_option_indices[0]
        xfa_rows[row_index] = (field, [native_name], [control_indices[option_index]])
    return xfa_rows


def _xfa_native_path_candidates(
    field: dict[str, Any], pdf_fields: Mapping[str, Any],
) -> list[str]:
    """Match exact paths, unique label evidence, or a typed unique path subsequence.

    Some CRA templates omit layout subforms from XFA SOM paths while keeping
    those groups in AcroForm names. A leaf match alone is ambiguous; the
    localized accessible label must also match the native field tooltip. If no
    accessible label exists, a complete XFA path may match as a subsequence of
    one native field path only when its PDF field type is compatible. This
    recovers controls whose native name adds a layout wrapper without guessing
    from a shared leaf name.
    """
    exact = sorted(
        str(path) for path in pdf_fields
        if _canonical_xfa_path(str(path)) == field["template_path"]
    )
    if exact:
        return exact
    label = " ".join(str(field.get("accessible_label") or "").split())
    if not label:
        xfa_path = _canonical_xfa_path(str(field.get("template_path") or ""))
        xfa_tokens = xfa_path.split(".") if xfa_path else []
        expected_pdf_type = {
            "textEdit": "/Tx", "numericEdit": "/Tx",
            "choiceList": "/Ch", "checkButton": "/Btn",
        }.get(str(field.get("control_type") or ""))
        if len(xfa_tokens) < 3 or expected_pdf_type is None:
            return []

        def is_path_subsequence(needle: list[str], haystack: list[str]) -> bool:
            position = 0
            for token in haystack:
                if position < len(needle) and needle[position] == token:
                    position += 1
            return position == len(needle)

        subsequence_matches = sorted(
            str(path) for path, pdf_field in pdf_fields.items()
            if str(pdf_field.get("/FT") or "") == expected_pdf_type
            and is_path_subsequence(xfa_tokens, _canonical_xfa_path(str(path)).split("."))
        )
        return subsequence_matches if len(subsequence_matches) == 1 else []
    leaf = str(field["template_path"]).rsplit(".", 1)[-1]
    matches = []
    for path, pdf_field in pdf_fields.items():
        if _canonical_pdf_leaf(str(path)) != leaf:
            continue
        tooltip = " ".join(str(pdf_field.get("/TU") or "").split())
        if tooltip == label:
            matches.append(str(path))
    matches = sorted(set(matches))
    if len(matches) <= 1:
        return matches

    # Some localized templates duplicate /TU text across protected copies.
    # Preserve the exact wrapper branch (for example Part1_form vs
    # Part2_form) when it exists in both SOM and native field paths.
    branches = [
        part for part in str(field["template_path"]).split(".")
        if re.fullmatch(r"Part\d+_form", part)
    ]
    if len(branches) == 1:
        branch = branches[0]
        branch_matches = [
            path for path in matches
            if branch in _canonical_xfa_path(path).split(".")
        ]
        if branch_matches:
            return branch_matches
    return matches


def _canonical_pdf_leaf(path: str) -> str:
    """Return a PDF field's final name after removing XFA instance indices."""
    return re.sub(r"\[\d+\]$", "", path.rsplit(".", 1)[-1])


def _bind_repeated_checkbox_instances(
    xfa_rows: list[tuple[dict[str, Any], list[str], list[int]]],
    widgets_by_field: dict[str, list[int]],
) -> list[tuple[dict[str, Any], list[str], list[int]]]:
    """Split repeated checkbox bindings only when indexed native names prove order."""
    groups: dict[str, list[int]] = {}
    for row_index, (field, _, _) in enumerate(xfa_rows):
        if field.get("control_type") == "checkButton" and field.get("input_type") == "boolean":
            groups.setdefault(str(field["template_path"]), []).append(row_index)

    for path, row_indices in groups.items():
        if len(row_indices) < 2:
            continue
        rows = [xfa_rows[index] for index in row_indices]
        names_by_row = [row[1] for row in rows]
        if (any(names != names_by_row[0] for names in names_by_row[1:])
                or len(names_by_row[0]) != len(row_indices)):
            continue
        indexed_names: list[tuple[int, str]] = []
        for name in names_by_row[0]:
            match = re.search(r"\[(\d+)\]$", name)
            if not match or _canonical_xfa_path(name) != path:
                indexed_names = []
                break
            indexed_names.append((int(match.group(1)), name))
        indexed_names.sort()
        if ([index for index, _ in indexed_names] != list(range(len(row_indices)))
                or len({name for _, name in indexed_names}) != len(row_indices)):
            continue
        per_name_widgets = [widgets_by_field.get(name, []) for _, name in indexed_names]
        if any(len(indices) != 1 for indices in per_name_widgets):
            continue
        for row_index, (_, name) in zip(row_indices, indexed_names, strict=True):
            field, _, _ = xfa_rows[row_index]
            xfa_rows[row_index] = (field, [name], widgets_by_field[name])
    return xfa_rows


def _row_context_for_control(control: dict[str, Any], page_spans: list[dict[str, Any]]) -> dict[str, Any]:
    """Return adjacent, same-row text cues without promoting them to verified labels."""
    x0, y0, x1, y1 = control["bbox"]
    cy = (y0 + y1) / 2
    height = y1 - y0
    aligned: list[dict[str, Any]] = []
    for span in page_spans:
        sx0, sy0, sx1, sy1 = span["bbox"]
        sy = (sy0 + sy1) / 2
        overlap = max(0.0, min(y1, sy1) - max(y0, sy0))
        span_height = max(0.1, sy1 - sy0)
        if abs(sy - cy) > max(4.0, height * 0.75) or overlap / span_height < 0.4:
            continue
        text = str(span["text"]).strip()
        if not text:
            continue
        aligned.append(span)
    labels = [span for span in page_spans
              if span["bbox"][2] <= x0 + 3.0 and any(char.isalpha() for char in span["text"])]
    labels.sort(key=lambda span: ((span["bbox"][1] + span["bbox"][3]) / 2, span["bbox"][0]))
    label_rows: list[list[dict[str, Any]]] = []
    for span in labels:
        center_y = (span["bbox"][1] + span["bbox"][3]) / 2
        if label_rows and abs(center_y - sum((item["bbox"][1] + item["bbox"][3]) / 2
                                             for item in label_rows[-1]) / len(label_rows[-1])) <= 1.5:
            label_rows[-1].append(span)
        else:
            label_rows.append([span])

    anchor_index = None
    if label_rows:
        anchor_index = min(
            range(len(label_rows)),
            key=lambda index: abs(sum((item["bbox"][1] + item["bbox"][3]) / 2
                                      for item in label_rows[index]) / len(label_rows[index]) - cy),
        )
        anchor_y = sum((item["bbox"][1] + item["bbox"][3]) / 2
                       for item in label_rows[anchor_index]) / len(label_rows[anchor_index])
        if abs(anchor_y - cy) > max(4.0, height * 0.75):
            anchor_index = None
    selected_label_rows: list[list[dict[str, Any]]] = []
    if anchor_index is not None:
        low = high = anchor_index
        while low > 0:
            gap = min(item["bbox"][1] for item in label_rows[low]) - max(
                item["bbox"][3] for item in label_rows[low - 1]
            )
            if gap > 2.5:
                break
            low -= 1
        while high + 1 < len(label_rows):
            gap = min(item["bbox"][1] for item in label_rows[high + 1]) - max(
                item["bbox"][3] for item in label_rows[high]
            )
            if gap > 2.5:
                break
            high += 1
        selected_label_rows = label_rows[low:high + 1]
    selected_labels = [span for row in selected_label_rows for span in sorted(row, key=lambda item: item["bbox"][0])]
    label_text = " ".join(str(span["text"]).strip() for span in selected_labels).strip() or None

    printed_number = None
    right_numbers = [span for span in aligned
                     if x1 - 1.0 <= span["bbox"][0] <= x1 + 24.0
                     and re.fullmatch(r"\d{1,5}[A-Za-z]?", str(span["text"]).strip())]
    if right_numbers:
        nearest = min(right_numbers, key=lambda span: span["bbox"][0] - x1)
        printed_number = str(nearest["text"]).strip()

    currency_marker = any(
        str(span["text"]).strip() in {"$", "€", "£"}
        and span["bbox"][0] >= x0 - 10.0 and span["bbox"][2] <= x0 + 10.0
        for span in aligned
    )
    percent_marker = any(
        str(span["text"]).strip() == "%"
        and (span["bbox"][0] >= x0 - 10.0 and span["bbox"][0] <= x1 + 10.0)
        for span in aligned
    )
    evidence_spans = sorted(
        {id(span): span for span in [*selected_labels, *aligned]}.values(),
        key=lambda span: (span["bbox"][1], span["bbox"][0]),
    )
    return {
        "row_label_candidate": label_text,
        "printed_identifier_candidate": printed_number,
        "currency_marker_candidate": currency_marker,
        "percentage_marker_candidate": percent_marker,
        "row_evidence": [{"text": str(span["text"]), "bbox": list(span["bbox"])}
                         for span in evidence_spans],
    }


def _xfa_table_header_candidate(
    field: dict[str, Any], widget_indices: list[int], controls: list[dict[str, Any]],
    span_rows: list[dict[str, Any]], *, language: str | None = None,
) -> str | None:
    """Use a geometrically aligned printed header for XFA's generic CellN labels."""
    label = str(field.get("accessible_label") or "").strip()
    table_cell = _xfa_table_column_identity(field)
    if not re.fullmatch(r"Cell(?:ule)?\d+", label, re.IGNORECASE) \
            or not table_cell or len(widget_indices) != 1:
        return None
    _, row_number, column_number = table_cell
    if int(re.search(r"\d+$", label).group()) != column_number:
        return None
    widget_index = widget_indices[0]
    if widget_index < 0 or widget_index >= len(controls):
        return None
    control = controls[widget_index]
    x0, y0, x1, _ = control["bbox"]
    center_x = (x0 + x1) / 2
    width = x1 - x0
    page_index = control["page_index"]
    aligned = []
    for span in span_rows:
        span_text = str(span["text"]).strip()
        if span["page_index"] != page_index or not span_text:
            continue
        # Printed row/box numbers can sit immediately under a wrapped header.
        # They are not part of its description, even when centered in a wide
        # cell. Punctuation-only spans remain eligible for joined labels.
        if any(char.isdigit() for char in span_text) and not any(
            char.isalpha() for char in span_text
        ):
            continue
        sx0, sy0, sx1, sy1 = span["bbox"]
        gap = y0 - sy1
        # The bilingual editions can place the same table's header at a
        # different vertical offset from its first writable row.
        if not 1.0 <= gap <= 130.0:
            continue
        span_center_x = (sx0 + sx1) / 2
        centered = abs(span_center_x - center_x) <= max(16.0, width * 0.4)
        punctuation_within_cell = (
            not any(ch.isalnum() for ch in str(span["text"]))
            and sx0 >= x0 - 4.0 and sx1 <= x1 + 4.0
        )
        if not centered and not punctuation_within_cell:
            continue
        aligned.append(span)
    if not aligned or not any(any(ch.isalpha() for ch in str(span["text"])) for span in aligned):
        return None

    # Header labels can wrap over adjacent baselines. Keep only the nearest
    # connected cluster so body instructions and neighboring columns cannot
    # leak into the description.
    aligned.sort(key=lambda span: (span["bbox"][1], span["bbox"][0]))
    clusters: list[list[dict[str, Any]]] = []
    for span in aligned:
        if clusters:
            previous = clusters[-1][-1]
            vertical_gap = span["bbox"][1] - previous["bbox"][3]
            if vertical_gap <= 4.5:
                clusters[-1].append(span)
                continue
        clusters.append([span])
    clusters = [group for group in clusters
                if any(any(ch.isalpha() for ch in str(span["text"])) for span in group)]
    if not clusters:
        return None
    descriptive_clusters = [
        group for group in clusters
        if not re.fullmatch(
            r"\s*(?:note|remarque)\s*\d+[a-z]?\s*[.:]?\s*",
            " ".join(str(span["text"]) for span in group), re.IGNORECASE,
        )
    ]
    if descriptive_clusters:
        clusters = descriptive_clusters
    cluster = min(
        clusters,
        key=lambda group: min(y0 - span["bbox"][3] for span in group),
    )
    lines: list[list[dict[str, Any]]] = []
    for span in cluster:
        center_y = (span["bbox"][1] + span["bbox"][3]) / 2
        if lines and abs(center_y - sum(
            (item["bbox"][1] + item["bbox"][3]) / 2 for item in lines[-1]
        ) / len(lines[-1])) <= 1.5:
            lines[-1].append(span)
        else:
            lines.append([span])
    line_texts = []
    for line in lines:
        line = sorted(line, key=lambda span: span["bbox"][0])
        text = ""
        right = None
        for span in line:
            part = str(span["text"])
            gap = None if right is None else span["bbox"][0] - right
            if text and gap is not None and gap > 1.5 and not text[-1].isspace():
                text += " "
            text += part
            right = span["bbox"][2]
        line_texts.append(text.strip())
    header = " ".join(line_texts).strip()
    if not header:
        return None
    row_label = "rangée" if language == "fr" else "row"
    return f"{header} ({row_label} {row_number})"


def _xfa_table_column_identity(field: dict[str, Any]) -> tuple[str, int, int] | None:
    """Parse generic row/cell paths under named XFA table subforms."""
    path = str(field.get("template_path") or "")
    match = re.search(
        r"(?:\.|_)(?:Row|Rangée)(\d+)(?:\[\d+\])?\.(?:Cell|Cellule)(\d+)"
        r"(?:\.(?:Cell|Cellule)\2)?$",
        path, re.IGNORECASE,
    )
    if not match:
        return None
    table_path = path[:match.start()]
    table_name = table_path.rsplit(".", 1)[-1]
    if not (
        # Some CRA XFA templates contain a literal "tablN" subform typo
        # (T776 French Area A table 2). Its row/cell structure still identifies
        # the printed column, so accept that spelling in the narrow table form.
        re.fullmatch(r".*tabl(?:e)?\d*", table_name, re.IGNORECASE)
        or re.fullmatch(r"tbl[a-z_]*\d*", table_name, re.IGNORECASE)
    ):
        return None
    return table_path, int(match.group(1)), int(match.group(2))


def _xfa_table_header_map(
    xfa_rows: list[tuple[dict[str, Any], list[str], list[int]]],
    controls: list[dict[str, Any]], span_rows: list[dict[str, Any]], *, language: str | None,
) -> dict[tuple[str, int], str]:
    """Reuse the first geometrically supported header for each table column."""
    headers: dict[tuple[str, int], str] = {}
    for field, _, widget_indices in xfa_rows:
        identity = _xfa_table_column_identity(field)
        if not identity:
            continue
        key = (identity[0], identity[2])
        if key in headers:
            continue
        header_with_row = _xfa_table_header_candidate(
            field, widget_indices, controls, span_rows, language=language,
        )
        if not header_with_row:
            continue
        row_label = "rangée" if language == "fr" else "row"
        header = header_with_row.removesuffix(f" ({row_label} {identity[1]})")
        if header:
            headers[key] = header
    return headers


def _acroform_type_candidate(
    field_type: str, label: str | None, *, currency_marker: bool, percentage_marker: bool,
) -> tuple[str, str]:
    """Use native widget kind and local printed cues for conservative review-only typing."""
    normalized_type = field_type.casefold()
    direct_types = {
        "checkbox": ("boolean", "pdf_widget_type"),
        "radiobutton": ("enum", "pdf_widget_type"),
        "combobox": ("enum", "pdf_widget_type"),
        "listbox": ("enum", "pdf_widget_type"),
    }
    if normalized_type in direct_types:
        return direct_types[normalized_type]
    if percentage_marker:
        return "percentage", "adjacent_percent_symbol"
    if currency_marker:
        return "decimal", "adjacent_currency_symbol"
    cue = "".join(
        char for char in unicodedata.normalize("NFKD", (label or "").casefold())
        if not unicodedata.combining(char)
    )
    if re.search(
        r"\b(social insurance number|social security number|business number|account number|"
        r"postal code|zip code|policy number|reference number|identification number|id number|identifier|"
        r"numero d.?assurance sociale|numero d.?entreprise|numero de compte|code postal|"
        r"numero de reference|numero d.?identification|identifiant)\b",
        cue,
    ):
        return "identifier", "row_label_identifier_keyword"
    if re.search(r"\b(percent(age)?|rate|taux|pourcentage|proportion)\b", cue):
        return "percentage", "row_label_percentage_keyword"
    if re.search(r"\b(number of|count of|quantity of|nombre de|nombre d|quantite)\b", cue):
        return "integer", "row_label_count_keyword"
    if re.search(r"\b(date|dated|year|month|day|date de|année|annee|mois|jour)\b", cue):
        return "date", "row_label_keyword"
    if re.search(r"\b(amounts?|totals?|income|tax|balance|montants?|revenus?|impôts?|impots?|soldes?)\b", cue):
        return "decimal", "row_label_keyword"
    if normalized_type == "text":
        return "text", "pdf_widget_type"
    return "unknown", "insufficient_evidence"


def _acroform_structure_sha256(pages: Sequence[Mapping[str, Any]],
                               controls: Sequence[Mapping[str, Any]]) -> str | None:
    """Fingerprint stable AcroForm layout while ignoring filled values and appearances."""
    if not controls:
        return None

    def rounded(value: Any) -> float:
        return round(float(value), 3)

    structure = {
        "pages": [
            [rounded(page["width"]), rounded(page["height"]), int(page["rotation"]) % 360]
            for page in pages
        ],
        "widgets": sorted(
            [
                str(control.get("field_name") or ""),
                str(control.get("field_type") or ""),
                int(control["page_index"]),
                int(control.get("field_flags") or 0),
                int(control["max_length"]) if control.get("max_length") is not None else -1,
                *[rounded(value) for value in control["bbox"]],
            ]
            for control in controls
        ),
    }
    payload = json.dumps(structure, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _inherited_widget_data(annotation: Any, raw_fields: Mapping[str, Any]) -> dict[str, Any]:
    chain = []
    current = annotation
    while current is not None:
        current = current.get_object() if hasattr(current, "get_object") else current
        chain.append(current)
        parent = current.get("/Parent")
        current = parent if parent is not None else None
    partial_names = [str(node.get("/T")) for node in reversed(chain) if node.get("/T")]
    name = ".".join(partial_names)
    field = raw_fields.get(name, {})
    def inherited(key: str, default: Any = None) -> Any:
        for node in chain:
            if key in node:
                return node.get(key)
        return default
    kind = str(inherited("/FT", ""))
    flags = int(inherited("/Ff", 0) or 0)
    field_type = {
        "/Tx": "Text", "/Sig": "Signature",
        "/Btn": "RadioButton" if flags & (1 << 15) else "CheckBox",
        "/Ch": "ListBox" if flags & (1 << 17) else "ComboBox",
    }.get(kind, "Unknown")
    raw_value = inherited("/V", field.get("/V"))
    if hasattr(raw_value, "get_object"):
        raw_value = raw_value.get_object()
    return {
        "field_name": name,
        "field_type": field_type,
        "field_flags": flags,
        "max_length": inherited("/MaxLen", None),
        "value": str(raw_value) if raw_value is not None else None,
        "tooltip": str(inherited("/TU", "") or "") or None,
    }


def _widget_rows(pdf_page: Any, page_index: int, raw_fields: Mapping[str, Any]) -> list[dict[str, Any]]:
    crop = pdf_page.cropbox
    crop_bbox = [float(crop.left), float(crop.bottom), float(crop.right), float(crop.top)]
    rotation = int(pdf_page.get("/Rotate", 0) or 0) % 360
    found = []
    for reference in pdf_page.get("/Annots", []) or []:
        annotation = reference.get_object()
        if annotation.get("/Subtype") != "/Widget":
            continue
        widget = _inherited_widget_data(annotation, raw_fields)
        rect = [float(value) for value in annotation.get("/Rect", [])]
        if len(rect) != 4:
            continue
        # Some CRA widgets encode the two vertical corners in reverse order.
        # MuPDF normalizes those rectangles; canonicalize them here before
        # converting their PDF user-space geometry.
        rect = [min(rect[0], rect[2]), min(rect[1], rect[3]),
                max(rect[0], rect[2]), max(rect[1], rect[3])]
        if rect[0] == rect[2] or rect[1] == rect[3]:
            continue
        display_bbox = pdf_rect_to_canonical_top_left(rect, crop_bbox, rotation)
        found.append({
            **widget,
            "xref": int(getattr(reference, "idnum", 0) or 0),
            "page_index": page_index,
            "bbox": display_bbox,
            "pdf_user_bbox": rect,
            "display_bbox": display_bbox,
        })
    return found


def acroform_structure_sha256(pdf_path: Path | str) -> str | None:
    """Compute the value-independent widget fingerprint using pypdf only."""
    pages: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    reader = PdfReader(pdf_path, strict=True)
    raw_fields = reader.get_fields() or {}
    for page_index, page in enumerate(reader.pages):
        crop = page.cropbox
        rotation = int(page.get("/Rotate", 0) or 0) % 360
        width, height = float(crop.width), float(crop.height)
        if rotation in {90, 270}:
            width, height = height, width
        pages.append({"width": width, "height": height, "rotation": rotation})
        controls.extend(_widget_rows(page, page_index, raw_fields))
    return _acroform_structure_sha256(pages, controls)


def _ingest_unclassified_pdf(
    pdf_path: Path | str, database_path: Path | str, source_url: str | None = None,
    *, source_form_id: str | None = None, source_title: str | None = None,
    source_landing_url: str | None = None, source_language: str | None = None,
    source_landing_sha256: str | None = None,
    discovery_method: str | None = None,
) -> dict[str, Any]:
    path = Path(pdf_path)
    data = path.read_bytes()
    if not data.startswith(b"%PDF-"):
        raise ValueError("input must be a valid PDF")
    if source_url:
        parsed = urlparse(source_url)
        host = (parsed.hostname or "").casefold()
        if parsed.scheme != "https" or not (
            host == "canada.ca" or host.endswith(".canada.ca")
            or host == "cra-arc.gc.ca" or host.endswith(".cra-arc.gc.ca")
        ):
            raise ValueError("source URL must use HTTPS on canada.ca")
    if source_language is not None and source_language not in {"en", "fr"}:
        raise ValueError("source language must be en or fr")
    if source_landing_sha256 is not None and not re.fullmatch(r"[a-f0-9]{64}", source_landing_sha256):
        raise ValueError("landing-page SHA-256 must be 64 lowercase hexadecimal characters")
    digest = hashlib.sha256(data).hexdigest()
    reader = PdfReader(path, strict=True)
    if reader.is_encrypted:
        if not reader.decrypt(""):
            raise ValueError("encrypted PDF cannot be opened with the empty password")
    pdf_signature_status, pdf_signature_evidence = _pdf_signature_status(reader)
    pages = list(reader.pages)
    raw_fields = reader.get_fields() or {}
    root = reader.trailer["/Root"].get_object()
    acro = root.get("/AcroForm")
    acro = acro.get_object() if hasattr(acro, "get_object") else acro
    has_xfa = bool(acro and acro.get("/XFA"))
    xfa_template_sha256 = None
    if has_xfa:
        packets = acro.get("/XFA")
        packets = packets.get_object() if hasattr(packets, "get_object") else packets
        if isinstance(packets, (list, tuple)) and len(packets) % 2 == 0:
            for packet_index in range(0, len(packets), 2):
                if str(packets[packet_index]) == "template":
                    stream = packets[packet_index + 1].get_object()
                    if hasattr(stream, "get_data"):
                        xfa_template_sha256 = hashlib.sha256(stream.get_data()).hexdigest()
                    break
    metadata = reader.metadata or {}

    page_rows: list[dict[str, Any]] = []
    span_rows: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    page_text: list[str] = []
    text_extraction_issues: list[dict[str, Any]] = []
    geometry_pages = read_pdf_geometry(data)
    for index, page in enumerate(geometry_pages):
        text, status, extracted_spans, text_error = _page_text_and_spans(
            page, pdf_bytes=data,
        )
        page_text.append(text)
        pdf_page = pages[index]
        media = pdf_page.mediabox
        crop = pdf_page.cropbox
        page_rows.append({"page_index": index, "width": float(page.width),
                          "height": float(page.height),
                          "rotation": int(page.rotation or 0),
                          "media_box": [float(media.left), float(media.bottom),
                                        float(media.right), float(media.top)],
                          "crop_box": [float(crop.left), float(crop.bottom),
                                       float(crop.right), float(crop.top)],
                          "text_content": text, "text_status": status,
                          "text_error": text_error})
        if text_error:
            text_extraction_issues.append({"page_index": index, "error": text_error})
        for span_index, span in enumerate(extracted_spans):
            span_rows.append({"page_index": index, "span_index": span_index,
                              "bbox": span["bbox"], "text": span["text"],
                              "extraction_method": span["extraction_method"]})
        controls.extend(_widget_rows(pdf_page, index, raw_fields))
    acroform_structure_sha256 = _acroform_structure_sha256(page_rows, controls)
    for page_text_item in page_rows:
        page_index = page_text_item["page_index"]
        page_spans = [item for item in span_rows if item["page_index"] == page_index]
        for control in (c for c in controls if c["page_index"] == page_index):
            x0, y0, x1, y1 = control["bbox"]
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            nearest = sorted(page_spans, key=lambda item: abs((item["bbox"][0] + item["bbox"][2]) / 2 - cx)
                             + abs((item["bbox"][1] + item["bbox"][3]) / 2 - cy))[:5]
            row_context = _row_context_for_control(control, page_spans)
            control["row_context"] = row_context
            row_evidence = row_context["row_evidence"]
            nearby = row_evidence or [{"text": item["text"], "bbox": item["bbox"]} for item in nearest]
            control["nearby_text"] = json.dumps(nearby, ensure_ascii=False)
    whole_text = "\n".join(page_text)
    detected_form_id = _detect_form_id(whole_text, metadata)
    language = _detect_language(whole_text)
    pdf_rule_candidates = _pdf_rule_candidates(digest, span_rows)
    xfa_extraction_issue = None
    try:
        xfa_fields = _extract_xfa_fields(acro, form_id=None, language=source_language or language) if has_xfa else []
    except ValueError as exc:
        xfa_fields = []
        xfa_extraction_issue = str(exc)
    if xfa_fields:
        _apply_exact_pdf_tooltips(xfa_fields, raw_fields)
    widgets_by_field: dict[str, list[int]] = {}
    for index, control in enumerate(controls):
        if control.get("field_name"):
            widgets_by_field.setdefault(str(control["field_name"]), []).append(index)
    xfa_rows = []
    for field in xfa_fields:
        native_candidates = _xfa_native_path_candidates(field, raw_fields)
        widget_indices = sorted({
            widget_index for path in native_candidates
            for widget_index in widgets_by_field.get(path, [])
        })
        xfa_rows.append((field, native_candidates, widget_indices))
    xfa_rows = _bind_xfa_radio_option_widgets(xfa_rows, controls, widgets_by_field, raw_fields)
    xfa_rows = _bind_repeated_checkbox_instances(xfa_rows, widgets_by_field)
    table_headers = _xfa_table_header_map(
        xfa_rows, controls, span_rows, language=source_language or language,
    )

    candidate_rows: list[dict[str, Any]] = []
    occurrences: Counter[str] = Counter()
    if xfa_rows:
        for index, (field, native_paths, widget_indices) in enumerate(xfa_rows):
            value_type, value_type_method = _xfa_value_type_candidate(field)
            localization_language, localization_language_method = _candidate_localization_language(
                field.get("accessible_label"), field.get("fill_instruction_candidate"),
                source_language, language,
            )
            table_header = _xfa_table_header_candidate(
                field, widget_indices, controls, span_rows, language=localization_language,
            )
            table_header_method = "xfa_table_column_header_v1" if table_header else None
            table_identity = _xfa_table_column_identity(field)
            if table_identity and (table_identity[0], table_identity[2]) in table_headers:
                row_label = "rangée" if localization_language == "fr" else "row"
                table_header = (
                    f"{table_headers[(table_identity[0], table_identity[2])]} "
                    f"({row_label} {table_identity[1]})"
                )
                table_header_method = "xfa_table_column_header_v1"
            if table_header:
                header_typed_field = {**field, "accessible_label": table_header}
                header_value_type, header_value_method = _xfa_value_type_candidate(header_typed_field)
                if (value_type in {"decimal", "integer", "text"}
                        and header_value_type in {"identifier", "percentage"}):
                    value_type, value_type_method = header_value_type, header_value_method
            if (field.get("control_type") == "checkButton"
                    and value_type == "boolean"
                    and len(field.get("control_states", [])) > 2
                    and field.get("dataset_match_status") == "unique_name_candidate"
                    and field.get("bind_match") == "global"):
                value_type = "enum"
                value_type_method = "xfa_checkbutton_state_cardinality_v1"
            printed_identifier = field.get("printed_identifier")
            identifier_kind = field.get("identifier_kind")
            if printed_identifier and identifier_kind:
                base_key = f"{identifier_kind}:{printed_identifier}:{value_type}"
            else:
                base_key = f"template:{field['template_path']}:{value_type}"
            occurrence = occurrences[base_key]
            occurrences[base_key] += 1
            description_candidate = field.get("accessible_label")
            description_method = field.get("accessible_label_method") or "none"
            localized_description, localization_method = _localize_accessible_line_prefix(
                description_candidate, localization_language,
            )
            if localization_method:
                description_candidate = localized_description
                description_method = localization_method
            if table_header:
                description_candidate = table_header
                description_method = table_header_method or "xfa_table_column_header_v1"
            candidate_rows.append({
                "candidate_id": f"xfa:{index:05d}", "source_kind": "xfa", "source_index": index,
                "source_ref": field["template_path"], "semantic_key_candidate": base_key,
                "occurrence_candidate": occurrence, "value_type_candidate": value_type,
                "value_type_method": value_type_method,
                "access_candidate": field.get("access"), "printed_identifier": printed_identifier,
                "printed_option_identifier": _printed_option_identifier(
                    field.get("accessible_label"), value_type,
                ),
                "identifier_kind": identifier_kind, "dataset_status": field.get("dataset_match_status"),
                "pdf_binding_status": _xfa_pdf_binding_status(native_paths, widget_indices),
                "description_candidate": description_candidate,
                "fill_instruction_candidate": field.get("fill_instruction_candidate"),
                "description_method": description_method,
                "instruction_method": field.get("instruction_extraction_method"),
                "localization_language": localization_language,
                "localization_language_method": localization_language_method,
                "widgets": widget_indices,
            })
    else:
        controls_by_name: dict[str, list[int]] = {}
        for index, control in enumerate(controls):
            field_name = str(control.get("field_name") or f"widget:{index}")
            controls_by_name.setdefault(field_name, []).append(index)
        for index, (field_name, widget_indices) in enumerate(sorted(controls_by_name.items())):
            first = controls[widget_indices[0]]
            native_field = raw_fields.get(field_name) or {}
            field_flags = int(native_field.get("/Ff", 0))
            row_context = first.get("row_context", {})
            label = first.get("tooltip") or row_context.get("row_label_candidate")
            value_type, value_type_method = _acroform_type_candidate(
                str(first.get("field_type") or ""), label,
                currency_marker=bool(row_context.get("currency_marker_candidate")),
                percentage_marker=bool(row_context.get("percentage_marker_candidate")),
            )
            printed_identifier = row_context.get("printed_identifier_candidate")
            identifier_kind = "printed_number_candidate" if printed_identifier else None
            base_key = f"native:{field_name}:{value_type}"
            occurrence = occurrences[base_key]
            occurrences[base_key] += 1
            localization_language, localization_language_method = _candidate_localization_language(
                label, None, source_language, language,
            )
            candidate_rows.append({
                "candidate_id": f"acroform:{index:05d}", "source_kind": "acroform",
                "source_index": index, "source_ref": field_name,
                "semantic_key_candidate": base_key, "occurrence_candidate": occurrence,
                "value_type_candidate": value_type, "value_type_method": value_type_method,
                "access_candidate": "readOnly" if field_flags & 1 else "open",
                "printed_identifier": printed_identifier,
                "printed_option_identifier": _printed_option_identifier(label, value_type),
                "identifier_kind": identifier_kind, "dataset_status": None,
                "pdf_binding_status": "widget_field_candidate",
                "description_candidate": label, "fill_instruction_candidate": None,
                "description_method": ("acroform_tooltip" if first.get("tooltip") else
                                        "adjacent_pdf_text_row" if label else "none"),
                "instruction_method": None, "widgets": widget_indices,
                "localization_language": localization_language,
                "localization_language_method": localization_language_method,
            })

    db_path = Path(database_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with SQLITE_WRITE_LOCK, sqlite3.connect(db_path, timeout=90) as db:
        _ensure_schema(db)
        db.execute("""INSERT INTO intake_documents(
            sha256,source_path,source_url,source_form_id,source_title,source_landing_url,source_language,
            byte_size,pdf_title,detected_form_id,detected_language,page_count,acroform_field_count,
            widget_count,has_xfa,signature_status,signature_evidence_json,extractor_version)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(sha256) DO UPDATE SET
              source_path=excluded.source_path,
              source_url=COALESCE(excluded.source_url,intake_documents.source_url),
              source_form_id=COALESCE(excluded.source_form_id,intake_documents.source_form_id),
              source_title=COALESCE(excluded.source_title,intake_documents.source_title),
              source_landing_url=COALESCE(excluded.source_landing_url,intake_documents.source_landing_url),
              source_language=COALESCE(excluded.source_language,intake_documents.source_language),
              byte_size=excluded.byte_size,pdf_title=excluded.pdf_title,
              detected_form_id=excluded.detected_form_id,detected_language=excluded.detected_language,
              page_count=excluded.page_count,acroform_field_count=excluded.acroform_field_count,
              widget_count=excluded.widget_count,has_xfa=excluded.has_xfa,
              signature_status=excluded.signature_status,
              signature_evidence_json=excluded.signature_evidence_json,
              extractor_version=excluded.extractor_version""",
                   (digest, str(path.resolve()), source_url, source_form_id, source_title, source_landing_url, source_language,
                    len(data), str(metadata.get("/Title", "")) or None,
                    detected_form_id, language, len(pages), len(raw_fields), len(controls), int(has_xfa),
                    pdf_signature_status, json.dumps(pdf_signature_evidence, ensure_ascii=False),
                    INTAKE_EXTRACTOR_VERSION))
        db.execute(
            "UPDATE intake_documents SET xfa_template_sha256=?,acroform_structure_sha256=? "
            "WHERE sha256=?",
            (xfa_template_sha256, acroform_structure_sha256, digest),
        )
        if source_url:
            db.execute("""INSERT OR IGNORE INTO intake_document_sources(
                sha256,source_url,source_form_id,source_title,landing_url,landing_sha256,language,discovery_method)
                VALUES(?,?,?,?,?,?,?,?)""",
                (digest, source_url, source_form_id or "", source_title, source_landing_url or "",
                 source_landing_sha256 or "",
                 source_language or "", discovery_method or
                 ("cra_index" if source_form_id else "direct_pdf_url")))
        # Rebuilding a raw snapshot invalidates bilingual and semantic
        # proposals that point at its candidates. Remove those derived rows
        # before clearing the candidate parents below; otherwise a routine
        # extractor refresh can fail its foreign-key constraints.
        db.execute(
            "DELETE FROM intake_bilingual_pdf_rule_reviews "
            "WHERE english_sha256=? OR french_sha256=?", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_bilingual_pdf_rule_pairs_v2 "
            "WHERE english_sha256=? OR french_sha256=?", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_bilingual_pdf_rule_pairs "
            "WHERE english_sha256=? OR french_sha256=?", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_semantic_proposal_localizations WHERE proposal_set_id IN "
            "(SELECT proposal_set_id FROM intake_semantic_proposal_sets "
            "WHERE english_sha256=? OR french_sha256=?)", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_semantic_proposals WHERE proposal_set_id IN "
            "(SELECT proposal_set_id FROM intake_semantic_proposal_sets "
            "WHERE english_sha256=? OR french_sha256=?)", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_semantic_proposal_sets "
            "WHERE english_sha256=? OR french_sha256=?", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_bilingual_xfa_pair_runs "
            "WHERE english_sha256=? OR french_sha256=?", (digest, digest),
        )
        db.execute(
            "DELETE FROM intake_pdf_rule_cross_document_field_matches "
            "WHERE source_sha256=? OR target_sha256=?", (digest, digest),
        )
        # Raw extraction is regenerated as a complete hash-pinned snapshot. Clear
        # dependent rows first so a newer extractor cannot leave stale spans,
        # controls, or candidate-to-widget links behind.
        for table in (
            "intake_pdf_rule_reference_source_destination_links",
            "intake_pdf_rule_source_destination_links",
            "intake_pdf_rule_field_phrase_matches", "intake_pdf_rule_field_phrases",
            "intake_pdf_rule_reference_matches", "intake_pdf_rule_references",
            "intake_pdf_rule_candidate_evidence", "intake_pdf_rule_candidates",
            "intake_xfa_rendered_geometry",
            "intake_field_printed_references", "intake_field_widgets",
            "intake_field_localizations", "intake_field_candidates",
            "intake_xfa_fields", "intake_controls", "intake_text_spans", "intake_pages",
        ):
            db.execute(f"DELETE FROM {table} WHERE sha256=?", (digest,))
        db.executemany("""INSERT INTO intake_pages(sha256,page_index,width,height,rotation,
            media_x0,media_y0,media_x1,media_y1,crop_x0,crop_y0,crop_x1,crop_y1,
            text_content,text_status,text_error)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(sha256,page_index) DO UPDATE SET
            width=excluded.width,height=excluded.height,rotation=excluded.rotation,
            media_x0=excluded.media_x0,media_y0=excluded.media_y0,
            media_x1=excluded.media_x1,media_y1=excluded.media_y1,
            crop_x0=excluded.crop_x0,crop_y0=excluded.crop_y0,
            crop_x1=excluded.crop_x1,crop_y1=excluded.crop_y1,
            text_content=excluded.text_content,text_status=excluded.text_status,text_error=excluded.text_error""",
                       [(digest, item["page_index"], item["width"], item["height"], item["rotation"],
                         *item["media_box"], *item["crop_box"],
                         item["text_content"], item["text_status"], item["text_error"]) for item in page_rows])
        db.executemany("""INSERT INTO intake_text_spans(sha256,page_index,span_index,extraction_method,x0,y0,x1,y1,text)
            VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(sha256,page_index,span_index) DO UPDATE SET
            extraction_method=excluded.extraction_method,x0=excluded.x0,y0=excluded.y0,
            x1=excluded.x1,y1=excluded.y1,text=excluded.text""",
                       [(digest, item["page_index"], item["span_index"], item["extraction_method"],
                         *item["bbox"], item["text"]) for item in span_rows])
        db.executemany("""INSERT INTO intake_pdf_rule_candidates(
            sha256,page_index,span_index,candidate_id,language,text,kind_candidate,
            extraction_method,review_status,logic_status)
            VALUES(?,?,?,?,?,?,?,?,?,?)""",
            [(digest, item["page_index"], item["span_index"], item["candidate_id"],
              item["language"], item["text"], item["kind_candidate"], item["extraction_method"],
              item["review_status"], item["logic_status"]) for item in pdf_rule_candidates])
        db.executemany("""INSERT INTO intake_pdf_rule_references(
            sha256,candidate_id,reference_index,kind_candidate,mention_text,identifiers_json,
            relation_candidate,role_candidate,role_method,extraction_method,review_status,resolution_status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(digest, item["candidate_id"], reference["reference_index"],
              reference["kind_candidate"], reference["mention_text"],
              json.dumps(reference["identifiers"], ensure_ascii=False),
              reference["relation_candidate"], reference["role_candidate"],
              reference["role_method"], reference["extraction_method"],
              reference["review_status"], reference["resolution_status"])
             for item in pdf_rule_candidates
             for reference in item["printed_reference_candidates"]])
        db.executemany("""INSERT INTO intake_pdf_rule_candidate_evidence(
            sha256,candidate_id,source_order,page_index,span_index) VALUES(?,?,?,?,?)""",
            [(digest, item["candidate_id"], order, item["page_index"], span["span_index"])
             for item in pdf_rule_candidates
             for order, span in enumerate(item["evidence_spans"])])
        db.executemany("""INSERT INTO intake_controls(sha256,control_index,field_name,field_type,max_length,page_index,
            x0,y0,x1,y1,pdf_x0,pdf_y0,pdf_x1,pdf_y1,display_x0,display_y0,display_x1,display_y1,
            value,tooltip,nearby_text) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(sha256,control_index) DO UPDATE SET field_name=excluded.field_name,
            field_type=excluded.field_type,max_length=excluded.max_length,page_index=excluded.page_index,x0=excluded.x0,y0=excluded.y0,
            pdf_x0=excluded.pdf_x0,pdf_y0=excluded.pdf_y0,pdf_x1=excluded.pdf_x1,pdf_y1=excluded.pdf_y1,
            x1=excluded.x1,y1=excluded.y1,display_x0=excluded.display_x0,display_y0=excluded.display_y0,
            display_x1=excluded.display_x1,display_y1=excluded.display_y1,
            value=excluded.value,tooltip=excluded.tooltip,
            nearby_text=excluded.nearby_text""",
                       [(digest, i, item["field_name"], item["field_type"], item["max_length"], item["page_index"],
                         *item["bbox"], *item["pdf_user_bbox"], *item["display_bbox"],
                         item["value"], item["tooltip"],
                         item["nearby_text"]) for i, item in enumerate(controls)])
        db.executemany("""INSERT OR IGNORE INTO intake_xfa_fields(
            sha256,field_index,template_path,field_name,input_type,control_type,format_picture,
            accessible_label,label_method,printed_identifier,identifier_kind,fill_instruction_candidate,
            instruction_method,options_json,
            control_states_json,bind_match,bind_ref,dataset_path_candidate,dataset_match_status,
            pdf_field_candidates_json,widget_indices_json,access,max_length)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(digest, i, field["template_path"], field["field_name"], field.get("input_type"),
              field.get("control_type"), field.get("format_picture"), field.get("accessible_label"),
              field.get("accessible_label_method"), field.get("printed_identifier"),
              field.get("identifier_kind"), field.get("fill_instruction_candidate"),
              field.get("instruction_extraction_method"),
              json.dumps(field.get("option_records", []), ensure_ascii=False),
              json.dumps(field.get("control_states", []), ensure_ascii=False), field.get("bind_match"),
              field.get("bind_ref"), field.get("dataset_path_candidate"),
              field.get("dataset_match_status"), json.dumps(native_candidates),
              json.dumps(widget_indices), field.get("access"), field.get("max_length"))
             for i, (field, native_candidates, widget_indices) in enumerate(xfa_rows)])
        db.executemany("""INSERT INTO intake_field_candidates(
            sha256,candidate_id,source_kind,source_index,source_ref,semantic_key_candidate,
            occurrence_candidate,value_type_candidate,value_type_method,access_candidate,
            printed_identifier,identifier_kind,printed_option_identifier,dataset_status,pdf_binding_status)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(sha256,candidate_id) DO UPDATE SET
              semantic_key_candidate=excluded.semantic_key_candidate,
              occurrence_candidate=excluded.occurrence_candidate,
              value_type_candidate=excluded.value_type_candidate,
              value_type_method=excluded.value_type_method,
              access_candidate=excluded.access_candidate,
              printed_identifier=excluded.printed_identifier,
              printed_option_identifier=excluded.printed_option_identifier,
              identifier_kind=excluded.identifier_kind,
              dataset_status=excluded.dataset_status,
              pdf_binding_status=excluded.pdf_binding_status""",
            [(digest, item["candidate_id"], item["source_kind"], item["source_index"],
              item["source_ref"], item["semantic_key_candidate"], item["occurrence_candidate"],
              item["value_type_candidate"], item.get("value_type_method", "xfa_input_type"),
              item["access_candidate"], item["printed_identifier"],
              item["identifier_kind"], item["printed_option_identifier"],
              item["dataset_status"], item["pdf_binding_status"])
             for item in candidate_rows])
        _backfill_pdf_rule_reference_matches(db, digest)
        db.executemany("""INSERT INTO intake_field_localizations(
            sha256,candidate_id,language,description_candidate,fill_instruction_candidate,
            description_method,instruction_method,localization_language_method) VALUES(?,?,?,?,?,?,?,?)
            ON CONFLICT(sha256,candidate_id,language) DO UPDATE SET
              description_candidate=excluded.description_candidate,
              fill_instruction_candidate=excluded.fill_instruction_candidate,
              description_method=excluded.description_method,
              instruction_method=excluded.instruction_method,
              localization_language_method=excluded.localization_language_method""",
            [(digest, item["candidate_id"], item["localization_language"],
              item["description_candidate"], item["fill_instruction_candidate"],
              item["description_method"], item["instruction_method"],
              item["localization_language_method"]) for item in candidate_rows])
        db.executemany("""INSERT OR IGNORE INTO intake_field_widgets(
            sha256,candidate_id,control_index,binding_status) VALUES(?,?,?,?)""",
            [(digest, item["candidate_id"], widget_index, item["pdf_binding_status"])
             for item in candidate_rows for widget_index in item["widgets"]])
        db.executemany("""INSERT INTO intake_field_printed_references(
            sha256,candidate_id,reference_index,reference_kind,identifier,mention_text,
            extraction_method,review_status) VALUES(?,?,?,?,?,?,?,?)""",
            [(digest, item["candidate_id"], reference["reference_index"],
              reference["reference_kind"], reference["identifier"], reference["mention_text"],
              reference["extraction_method"], reference["review_status"])
             for item in candidate_rows
             for reference in _field_printed_reference_candidates(item["description_candidate"])])
        _backfill_pdf_rule_field_phrases(db, digest)
        _backfill_pdf_rule_source_destination_links(db, digest)
        _backfill_pdf_rule_reference_source_destination_links(db, digest)
        db.execute("UPDATE intake_documents SET extractor_version=? WHERE sha256=?",
                   (INTAKE_EXTRACTOR_VERSION, digest))
        configuration = {
            "extractor_version": INTAKE_EXTRACTOR_VERSION,
            "pdf_rule_extractor_version": PDF_RULE_EXTRACTOR_VERSION,
            "signature_policy_version": SIGNATURE_POLICY_VERSION,
            "tool_versions": _intake_tool_versions(),
            "source_url": source_url,
            "source_form_id": source_form_id,
            "source_title": source_title,
            "source_landing_url": source_landing_url,
            "source_language": source_language,
            "source_landing_sha256": source_landing_sha256,
            "discovery_method": discovery_method,
            "ocr_policy": OCR_POLICY,
        }
        summary = {
            "page_count": len(pages),
            "acroform_field_count": len(raw_fields),
            "widget_count": len(controls),
            "has_xfa": has_xfa,
            "xfa_field_count": len(xfa_fields),
            "text_span_count": len(span_rows),
            "ocr_page_count": sum(p["text_status"].startswith("ocr_") for p in page_rows),
            "ocr_required_pages": sum(p["text_status"] in {
                "no_embedded_text", "ocr_unavailable", "ocr_augmentation_unavailable",
            } for p in page_rows),
        }
        stage_run_id = db.execute(
            "INSERT INTO intake_stage_results(sha256,stage_name,stage_status,extractor_version,"
            "configuration_json,result_summary_json) VALUES(?,?,?,?,?,?)",
            (digest, "generic_pdf_intake", "review_required", INTAKE_EXTRACTOR_VERSION,
             json.dumps(configuration, ensure_ascii=False, sort_keys=True),
             json.dumps(summary, ensure_ascii=False, sort_keys=True)),
        ).lastrowid
    return {"stage_run_id": stage_run_id,
            "sha256": digest, "detected_form_id": detected_form_id, "detected_language": language,
            "page_count": len(pages), "acroform_field_count": len(raw_fields), "widget_count": len(controls),
            "has_xfa": has_xfa, "xfa_field_count": len(xfa_fields),
            "signature_status": pdf_signature_status,
            "signature_evidence": pdf_signature_evidence,
            "xfa_extraction_issue": xfa_extraction_issue,
            "text_span_count": len(span_rows),
            "ocr_page_count": sum(p["text_status"].startswith("ocr_") for p in page_rows),
            "ocr_required_pages": sum(p["text_status"] in {
                "no_embedded_text", "ocr_unavailable", "ocr_augmentation_unavailable",
            } for p in page_rows),
            "text_extraction_issues": text_extraction_issues,
            "source_form_id": source_form_id, "source_language": source_language,
            "source_title": source_title, "source_landing_url": source_landing_url,
            "intake_status": "review_required", "database": str(db_path)}


def ingest_unclassified_pdf(
    pdf_path: Path | str, database_path: Path | str, source_url: str | None = None,
    *, source_form_id: str | None = None, source_title: str | None = None,
    source_landing_url: str | None = None, source_language: str | None = None,
    source_landing_sha256: str | None = None,
    discovery_method: str | None = None,
) -> dict[str, Any]:
    """Ingest a PDF and retain a failed run record when a prior snapshot exists."""
    try:
        return _ingest_unclassified_pdf(
            pdf_path, database_path, source_url,
            source_form_id=source_form_id, source_title=source_title,
            source_landing_url=source_landing_url, source_language=source_language,
            source_landing_sha256=source_landing_sha256, discovery_method=discovery_method,
        )
    except Exception as exc:
        db_path = Path(database_path)
        try:
            data = Path(pdf_path).read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            db_path.parent.mkdir(parents=True, exist_ok=True)
            with SQLITE_WRITE_LOCK, sqlite3.connect(db_path, timeout=90) as db:
                _ensure_schema(db)
                configuration = {
                    "extractor_version": INTAKE_EXTRACTOR_VERSION,
                    "pdf_rule_extractor_version": PDF_RULE_EXTRACTOR_VERSION,
                    "signature_policy_version": SIGNATURE_POLICY_VERSION,
                    "tool_versions": _intake_tool_versions(),
                    "ocr_policy": OCR_POLICY,
                    "source_url": source_url,
                    "source_form_id": source_form_id,
                    "source_title": source_title,
                    "source_landing_url": source_landing_url,
                    "source_language": source_language,
                    "source_landing_sha256": source_landing_sha256,
                    "discovery_method": discovery_method,
                }
                failure = {"error_type": type(exc).__name__, "message": str(exc)}
                db.execute(
                    "INSERT INTO intake_stage_results(sha256,stage_name,stage_status,extractor_version,"
                    "configuration_json,result_summary_json) VALUES(?,?,?,?,?,?)",
                    (digest, "generic_pdf_intake", "failed", INTAKE_EXTRACTOR_VERSION,
                     json.dumps(configuration, ensure_ascii=False, sort_keys=True),
                     json.dumps(failure, ensure_ascii=False, sort_keys=True)),
                )
        except Exception:
            # Preserve the extraction exception; failure logging must not mask it.
            pass
        raise


def _candidate_schedule_target_form_ids(source_form_id: str | None, rule_text: str) -> list[str]:
    """Extract conservative T1/T2 schedule-form candidates from written text."""
    source = (source_form_id or "").upper()
    family = (
        "T2" if source.startswith("T2")
        else "T1" if source.startswith("T1") or re.match(r"^50\d{2}-R(?:-|$)", source)
        else None
    )
    if family is None:
        return []
    numbers = re.findall(r"\b(?:schedules?|annexes?)\s+(\d{1,3})\b", rule_text, re.IGNORECASE)
    return list(dict.fromkeys(f"{family}SCH{int(number)}" for number in numbers))


def _cross_document_field_candidates(
    db: sqlite3.Connection, *, source_sha256: str, source_form_id: str | None,
    rule_text: str, language: str, destination_identifiers: list[str],
) -> tuple[list[str], str, list[dict[str, Any]]]:
    """Find same-identifier fields in explicitly mentioned schedule documents.

    Results are candidate links only. They do not resolve the written rule,
    assert semantic equivalence, or enable execution.
    """
    target_form_ids = _candidate_schedule_target_form_ids(source_form_id, rule_text)
    candidates: list[dict[str, Any]] = []
    target_document_count = 0
    for target_form_id in target_form_ids:
        target_documents = db.execute(
            "SELECT DISTINCT d.sha256,coalesce(nullif(s.source_title,''),d.source_title) AS source_title,"
            "coalesce(nullif(s.source_url,''),d.source_url) AS source_url "
            "FROM intake_documents d LEFT JOIN intake_document_sources s ON s.sha256=d.sha256 "
            "WHERE d.sha256<>? AND coalesce(nullif(s.source_form_id,''),d.source_form_id)=? "
            "AND coalesce(nullif(s.language,''),d.source_language,d.detected_language)=? "
            "ORDER BY d.sha256",
            (source_sha256, target_form_id, language),
        ).fetchall()
        target_document_count += len(target_documents)
        for target_document in target_documents:
            digest = target_document["sha256"]
            query_params = [digest, *destination_identifiers, digest,
                            *destination_identifiers, language, digest]
            rows = db.execute(
                "WITH matches AS ("
                " SELECT f.candidate_id,r.identifier AS matched_identifier "
                " FROM intake_field_candidates f JOIN intake_field_printed_references r "
                " USING(sha256,candidate_id) WHERE f.sha256=? AND r.reference_kind='line' "
                " AND r.identifier IN (" + ",".join("?" for _ in destination_identifiers) + ")"
                " UNION SELECT f.candidate_id,f.printed_identifier AS matched_identifier "
                " FROM intake_field_candidates f WHERE f.sha256=? "
                " AND f.identifier_kind='line' AND f.printed_identifier IN ("
                + ",".join("?" for _ in destination_identifiers) + ")"
                ") SELECT DISTINCT f.candidate_id,m.matched_identifier,f.source_ref,"
                "f.value_type_candidate,f.review_status,l.description_candidate "
                "FROM matches m JOIN intake_field_candidates f USING(candidate_id) "
                "JOIN intake_field_localizations l ON l.sha256=f.sha256 "
                "AND l.candidate_id=f.candidate_id AND l.language=? "
                "WHERE f.sha256=? ORDER BY f.candidate_id,m.matched_identifier",
                query_params,
            ).fetchall() if destination_identifiers else []
            for row in rows:
                candidates.append({
                    "target_form_id_candidate": target_form_id,
                    "target_sha256": digest,
                    "target_title_candidate": target_document["source_title"],
                    "target_source_url": target_document["source_url"],
                    "field_candidate_id": row["candidate_id"],
                    "printed_identifier": row["matched_identifier"],
                    "source_ref": row["source_ref"],
                    "value_type_candidate": row["value_type_candidate"],
                    "description_candidate": row["description_candidate"],
                    "review_status": "review_required",
                    "target_status": "unresolved",
                })
    if candidates:
        status = "field_candidates_found"
    elif target_document_count:
        status = "target_ingested_without_matching_field"
    elif target_form_ids:
        status = "target_not_ingested"
    else:
        status = "target_form_not_detected"
    return target_form_ids, status, candidates


def _persist_cross_document_field_matches(
    db: sqlite3.Connection, *, source_sha256: str, rule_candidate_id: str,
    relation_index: int, candidates: list[dict[str, Any]],
) -> None:
    db.execute(
        "DELETE FROM intake_pdf_rule_cross_document_field_matches "
        "WHERE source_sha256=? AND rule_candidate_id=? AND relation_index=?",
        (source_sha256, rule_candidate_id, relation_index),
    )
    db.executemany(
        "INSERT OR REPLACE INTO intake_pdf_rule_cross_document_field_matches("
        "source_sha256,rule_candidate_id,relation_index,target_form_id_candidate,"
        "target_sha256,target_field_candidate_id,printed_identifier,match_method,"
        "review_status,target_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
        [(source_sha256, rule_candidate_id, relation_index,
          item["target_form_id_candidate"], item["target_sha256"],
          item["field_candidate_id"], item["printed_identifier"],
          "explicit_schedule_and_exact_line_v1", "review_required", "unresolved")
         for item in candidates],
    )


def describe_intake(
    database_path: Path | str, *, sha256: str | None = None,
    form_id: str | None = None, language: str | None = None,
) -> dict[str, Any]:
    """Return indexed raw extraction candidates as a stable JSON-ready result."""
    if bool(sha256) == bool(form_id):
        raise ValueError("supply exactly one of sha256 or form_id")
    if language is not None and language not in {"en", "fr"}:
        raise ValueError("language must be en or fr")
    db = sqlite3.connect(database_path, timeout=90)
    db.row_factory = sqlite3.Row
    try:
        _ensure_schema(db)
        db.commit()
        if sha256:
            documents = db.execute(
                "SELECT * FROM intake_documents WHERE sha256=?", (sha256,)
            ).fetchall()
        else:
            query = ("SELECT DISTINCT d.* FROM intake_documents d LEFT JOIN intake_document_sources s "
                     "USING(sha256) WHERE coalesce(nullif(s.source_form_id,''),d.source_form_id)=?")
            params: list[Any] = [form_id]
            if language:
                query += " AND coalesce(nullif(s.language,''),d.source_language,d.detected_language)=?"
                params.append(language)
            query += " ORDER BY d.sha256"
            documents = db.execute(query, params).fetchall()
        if not documents:
            raise ValueError("no intake document matches the requested identity")
        result_documents = []
        for document in documents:
            digest = document["sha256"]
            try:
                static_layout_row = db.execute(
                    "SELECT report_json FROM static_layout_runs WHERE source_sha256=? "
                    "ORDER BY extractor_version DESC LIMIT 1", (digest,),
                ).fetchone()
            except sqlite3.OperationalError:
                static_layout_row = None
            static_layout = json.loads(static_layout_row["report_json"]) if static_layout_row else None
            sources = [dict(row) for row in db.execute(
                "SELECT source_url,source_form_id,source_title,landing_url,landing_sha256,language,discovery_method "
                "FROM intake_document_sources WHERE sha256=? ORDER BY source_form_id,language,source_url",
                (digest,),
            )]
            document_source_form_id = document["source_form_id"] or next(
                (source["source_form_id"] for source in sources if source["source_form_id"]), None,
            )
            landing_evidence: list[dict[str, Any]] = []
            discovery_table = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='intake_discoveries'"
            ).fetchone()
            if discovery_table:
                discovery_columns = {r[1] for r in db.execute("PRAGMA table_info(intake_discoveries)")}
                required_discovery_columns = {
                    "landing_page_heading_candidate", "landing_page_meta_description_candidate",
                    "landing_page_purpose_candidate", "landing_page_purpose_method",
                    "landing_page_paragraphs_json", "landing_evidence_method",
                    "landing_evidence_version", "landing_evidence_review_status",
                }
                if required_discovery_columns.issubset(discovery_columns):
                    form_id_candidate_sql = (
                        "d.page_form_id_candidate" if "page_form_id_candidate" in discovery_columns
                        else "NULL"
                    )
                    form_id_method_sql = (
                        "d.page_form_id_method" if "page_form_id_method" in discovery_columns
                        else "NULL"
                    )
                    discovery_rows = db.execute(
                        "SELECT DISTINCT d.form_id,d.language,d.title,d.landing_url,d.landing_sha256,"
                        "d.index_url,d.index_sha256,d.pdf_url,d.artifact_sha256,d.status,"
                        "d.landing_page_heading_candidate,d.landing_page_meta_description_candidate,"
                        "d.landing_page_purpose_candidate,d.landing_page_purpose_method,"
                        "d.landing_page_paragraphs_json,d.landing_evidence_method,"
                        "d.landing_evidence_version,d.landing_evidence_review_status,"
                        f"{form_id_candidate_sql},{form_id_method_sql} "
                        "FROM intake_discoveries d JOIN intake_document_sources s "
                        "ON s.source_form_id=d.form_id AND s.language=d.language "
                        "WHERE s.sha256=? ORDER BY d.form_id,d.language",
                        (digest,),
                    ).fetchall()
                    for discovered in discovery_rows:
                        paragraphs = json.loads(discovered[14] or "[]")
                        try:
                            rule_rows = db.execute(
                                "SELECT candidate_id,paragraph_index,text,kind_candidate,source_url,"
                                "source_landing_sha256,extraction_method,review_status,logic_status "
                                "FROM intake_landing_rule_candidates WHERE form_id=? AND language=? "
                                "AND source_landing_sha256=? ORDER BY paragraph_index",
                                (discovered[0], discovered[1], discovered[4]),
                            ).fetchall()
                        except sqlite3.OperationalError:
                            rule_rows = []
                        landing_evidence.append({
                            "form_id": discovered[0], "language": discovered[1],
                            "title_candidate": discovered[2], "landing_url": discovered[3],
                            "landing_sha256": discovered[4], "index_url": discovered[5],
                            "index_sha256": discovered[6], "pdf_url": discovered[7],
                            "artifact_sha256": discovered[8], "discovery_status": discovered[9],
                            "page_heading_candidate": discovered[10],
                            "meta_description_candidate": discovered[11],
                            "purpose_candidate": discovered[12],
                            "purpose_method": discovered[13], "paragraphs": paragraphs,
                            "rule_candidates": [dict(rule) for rule in rule_rows],
                            "evidence_method": discovered[15],
                            "evidence_version": discovered[16],
                            "review_status": discovered[17],
                            "page_form_id_candidate": (
                                {
                                    "value": discovered[18], "method": discovered[19],
                                    "review_status": "review_required", "source_url": discovered[3],
                                    "source_sha256": discovered[4],
                                }
                                if discovered[18] else None
                            ),
                        })
            matching_sources = [source for source in sources
                                if (not form_id or source["source_form_id"] == form_id)
                                and (not language or source["language"] == language)]
            purpose_evidence_candidates = [{
                "source_role": (
                    "form_pdf" if str(item.get("purpose_method") or "").startswith("pdf-")
                    else "form_landing_page"
                ),
                "form_id": item["form_id"], "language": item["language"],
                "source_url": (
                    item["pdf_url"] if str(item.get("purpose_method") or "").startswith("pdf-")
                    else item["landing_url"]
                ),
                "source_sha256": (
                    item["artifact_sha256"]
                    if str(item.get("purpose_method") or "").startswith("pdf-")
                    else item["landing_sha256"]
                ),
                "source_title": item["title_candidate"],
                "purpose_candidate": item["purpose_candidate"],
                "extraction_method": item["purpose_method"],
                "evidence_method": item["evidence_method"],
                "review_status": item["review_status"],
            } for item in landing_evidence if item.get("purpose_candidate")]
            purpose_evidence_candidates.extend(
                dict(row) for row in db.execute(
                    "SELECT 'supporting_cra_source' AS source_role,form_id,language,source_url,"
                    "source_sha256,source_title,purpose_candidate,extraction_method,evidence_method,"
                    "review_status FROM intake_document_purpose_sources WHERE sha256=? "
                    "AND (? IS NULL OR form_id=?) AND (? IS NULL OR language=?) "
                    "ORDER BY form_id,language,source_url",
                    (digest, form_id, form_id, language, language),
                )
            )
            primary_source = (matching_sources or sources or [{
                "source_url": document["source_url"],
                "source_form_id": document["source_form_id"],
                "source_title": document["source_title"],
                "landing_url": document["source_landing_url"],
                "landing_sha256": None,
                "language": document["source_language"],
                "discovery_method": "local_pdf" if document["source_path"] else None,
            }])[0]
            pages = [dict(row) for row in db.execute(
                "SELECT page_index,width,height,rotation,media_x0,media_y0,media_x1,media_y1,"
                "crop_x0,crop_y0,crop_x1,crop_y1,text_content,text_status,text_error FROM intake_pages "
                "WHERE sha256=? ORDER BY page_index", (digest,),
            )]
            for page in pages:
                page["media_box_pdf_user_space"] = _nullable_bbox([page.pop(key) for key in
                    ("media_x0", "media_y0", "media_x1", "media_y1")])
                page["crop_box_pdf_user_space"] = _nullable_bbox([page.pop(key) for key in
                    ("crop_x0", "crop_y0", "crop_x1", "crop_y1")])
            text_spans = [dict(row) for row in db.execute(
                "SELECT page_index,span_index,extraction_method,x0,y0,x1,y1,text "
                "FROM intake_text_spans WHERE sha256=? ORDER BY page_index,span_index", (digest,),
            )]
            pdf_rule_candidates = [dict(row) for row in db.execute(
                "SELECT candidate_id,page_index,span_index,language,text,kind_candidate,"
                "extraction_method,review_status,logic_status FROM intake_pdf_rule_candidates "
                "WHERE sha256=? ORDER BY page_index,span_index", (digest,),
            )]
            rule_by_id = {rule["candidate_id"]: rule for rule in pdf_rule_candidates}
            reference_by_id: dict[tuple[str, int], dict[str, Any]] = {}
            for rule in pdf_rule_candidates:
                rule["printed_reference_candidates"] = []
                rule["field_phrase_candidates"] = []
                rule["field_relation_candidates"] = []
            for reference in db.execute(
                "SELECT candidate_id,reference_index,kind_candidate,mention_text,identifiers_json,"
                "relation_candidate,role_candidate,role_method,extraction_method,review_status,resolution_status "
                "FROM intake_pdf_rule_references WHERE sha256=? "
                "ORDER BY candidate_id,reference_index", (digest,),
            ):
                reference_contract = {
                    "reference_index": reference["reference_index"],
                    "kind_candidate": reference["kind_candidate"],
                    "mention_text": reference["mention_text"],
                    "identifiers": json.loads(reference["identifiers_json"]),
                    "relation_candidate": reference["relation_candidate"],
                    "role_candidate": reference["role_candidate"],
                    "role_method": reference["role_method"],
                    "extraction_method": reference["extraction_method"],
                    "review_status": reference["review_status"],
                    "resolution_status": reference["resolution_status"],
                    "same_document_field_match_candidates": [],
                }
                rule_by_id[reference["candidate_id"]]["printed_reference_candidates"].append(
                    reference_contract
                )
                reference_by_id[(reference["candidate_id"], reference["reference_index"])] = (
                    reference_contract
                )
            for match in db.execute(
                "SELECT m.rule_candidate_id,m.reference_index,m.identifier,m.field_candidate_id,"
                "m.kind_candidate,m.match_method,m.review_status,m.target_status,"
                "f.source_ref,f.value_type_candidate,l.language,l.description_candidate "
                "FROM intake_pdf_rule_reference_matches m "
                "JOIN intake_field_candidates f ON f.sha256=m.sha256 "
                "AND f.candidate_id=m.field_candidate_id "
                "LEFT JOIN intake_field_localizations l ON l.sha256=m.sha256 "
                "AND l.candidate_id=m.field_candidate_id AND l.language=("
                "SELECT language FROM intake_pdf_rule_candidates r WHERE r.sha256=m.sha256 "
                "AND r.candidate_id=m.rule_candidate_id) "
                "WHERE m.sha256=? ORDER BY m.rule_candidate_id,m.reference_index,"
                "m.identifier_index,m.field_candidate_id", (digest,),
            ):
                reference_contract = reference_by_id[(
                    match["rule_candidate_id"], match["reference_index"],
                )]
                reference_contract["same_document_field_match_candidates"].append({
                    "field_candidate_id": match["field_candidate_id"],
                    "identifier": match["identifier"],
                    "kind_candidate": match["kind_candidate"],
                    "source_ref": match["source_ref"],
                    "value_type_candidate": match["value_type_candidate"],
                    "language": match["language"],
                    "description_candidate": match["description_candidate"],
                    "match_method": match["match_method"],
                    "review_status": match["review_status"],
                    "target_status": match["target_status"],
                })
            phrase_by_id: dict[tuple[str, int], dict[str, Any]] = {}
            for phrase in db.execute(
                "SELECT rule_candidate_id,phrase_index,phrase_text,normalized_phrase,"
                "page_index_hint,role_candidate,role_method,extraction_method,review_status "
                "FROM intake_pdf_rule_field_phrases "
                "WHERE sha256=? ORDER BY rule_candidate_id,phrase_index", (digest,),
            ):
                phrase_contract = {
                    "phrase_index": phrase["phrase_index"],
                    "phrase_text": phrase["phrase_text"],
                    "normalized_phrase": phrase["normalized_phrase"],
                    "page_index_hint": phrase["page_index_hint"],
                    "role_candidate": phrase["role_candidate"],
                    "role_method": phrase["role_method"],
                    "extraction_method": phrase["extraction_method"],
                    "review_status": phrase["review_status"],
                    "field_match_candidates": [],
                }
                rule_by_id[phrase["rule_candidate_id"]]["field_phrase_candidates"].append(
                    phrase_contract
                )
                phrase_by_id[(phrase["rule_candidate_id"], phrase["phrase_index"])] = (
                    phrase_contract
                )
            for match in db.execute(
                "SELECT m.rule_candidate_id,m.phrase_index,m.field_candidate_id,m.match_method,"
                "m.review_status,m.target_status,f.source_ref,f.value_type_candidate,"
                "l.language,l.description_candidate FROM intake_pdf_rule_field_phrase_matches m "
                "JOIN intake_field_candidates f ON f.sha256=m.sha256 "
                "AND f.candidate_id=m.field_candidate_id "
                "LEFT JOIN intake_field_localizations l ON l.sha256=m.sha256 "
                "AND l.candidate_id=m.field_candidate_id AND l.language=("
                "SELECT language FROM intake_pdf_rule_candidates r WHERE r.sha256=m.sha256 "
                "AND r.candidate_id=m.rule_candidate_id) WHERE m.sha256=? "
                "ORDER BY m.rule_candidate_id,m.phrase_index,m.field_candidate_id", (digest,),
            ):
                phrase_by_id[(match["rule_candidate_id"], match["phrase_index"])]\
                    ["field_match_candidates"].append({
                        "field_candidate_id": match["field_candidate_id"],
                        "source_ref": match["source_ref"],
                        "value_type_candidate": match["value_type_candidate"],
                        "language": match["language"],
                        "description_candidate": match["description_candidate"],
                        "match_method": match["match_method"],
                        "review_status": match["review_status"],
                        "target_status": match["target_status"],
                    })
            for relation in db.execute(
                "SELECT rule_candidate_id,relation_index,source_reference_index,"
                "destination_phrase_index,relation_candidate,relation_method,review_status,"
                "resolution_status FROM intake_pdf_rule_source_destination_links "
                "WHERE sha256=? ORDER BY rule_candidate_id,relation_index", (digest,),
            ):
                source = reference_by_id[(relation["rule_candidate_id"],
                                          relation["source_reference_index"])]
                destination = phrase_by_id[(relation["rule_candidate_id"],
                                            relation["destination_phrase_index"])]
                target_form_ids, target_status, cross_document_matches = _cross_document_field_candidates(
                    db, source_sha256=digest, source_form_id=document_source_form_id,
                    rule_text=rule_by_id[relation["rule_candidate_id"]]["text"],
                    language=rule_by_id[relation["rule_candidate_id"]]["language"],
                    destination_identifiers=[],
                )
                with SQLITE_WRITE_LOCK:
                    _persist_cross_document_field_matches(
                        db, source_sha256=digest,
                        rule_candidate_id=relation["rule_candidate_id"],
                        relation_index=relation["relation_index"],
                        candidates=cross_document_matches,
                    )
                    db.commit()
                rule_by_id[relation["rule_candidate_id"]]["field_relation_candidates"].append({
                    "relation_index": relation["relation_index"],
                    "source_reference_index": relation["source_reference_index"],
                    "source_mention_text": source["mention_text"],
                    "source_identifiers": source["identifiers"],
                    "source_field_candidate_ids": [
                        match["field_candidate_id"]
                        for match in source["same_document_field_match_candidates"]
                    ],
                    "destination_endpoint_kind": "field_phrase",
                    "destination_reference_index": None,
                    "destination_identifiers": [],
                    "destination_phrase_index": relation["destination_phrase_index"],
                    "destination_phrase_text": destination["phrase_text"],
                    "destination_mention_text": destination["phrase_text"],
                    "destination_field_candidate_ids": [
                        match["field_candidate_id"]
                        for match in destination["field_match_candidates"]
                    ],
                    "destination_form_id_candidates": target_form_ids,
                    "cross_document_target_status": target_status,
                    "cross_document_field_match_candidates": cross_document_matches,
                    "relation_candidate": relation["relation_candidate"],
                    "relation_method": relation["relation_method"],
                    "review_status": relation["review_status"],
                    "resolution_status": relation["resolution_status"],
                })
            for relation in db.execute(
                "SELECT reference_links.rule_candidate_id,"
                "reference_links.relation_index + (SELECT count(*) "
                "FROM intake_pdf_rule_source_destination_links phrase_links "
                "WHERE phrase_links.sha256=reference_links.sha256 "
                "AND phrase_links.rule_candidate_id=reference_links.rule_candidate_id) "
                "AS relation_index,source_reference_index,"
                "destination_reference_index,relation_candidate,relation_method,review_status,"
                "resolution_status FROM intake_pdf_rule_reference_source_destination_links "
                "AS reference_links WHERE sha256=? "
                "ORDER BY rule_candidate_id,relation_index", (digest,),
            ):
                source = reference_by_id[(relation["rule_candidate_id"],
                                          relation["source_reference_index"])]
                destination = reference_by_id[(relation["rule_candidate_id"],
                                               relation["destination_reference_index"])]
                target_form_ids, target_status, cross_document_matches = _cross_document_field_candidates(
                    db, source_sha256=digest, source_form_id=document_source_form_id,
                    rule_text=rule_by_id[relation["rule_candidate_id"]]["text"],
                    language=rule_by_id[relation["rule_candidate_id"]]["language"],
                    destination_identifiers=destination["identifiers"],
                )
                with SQLITE_WRITE_LOCK:
                    _persist_cross_document_field_matches(
                        db, source_sha256=digest,
                        rule_candidate_id=relation["rule_candidate_id"],
                        relation_index=relation["relation_index"],
                        candidates=cross_document_matches,
                    )
                    db.commit()
                rule_by_id[relation["rule_candidate_id"]]["field_relation_candidates"].append({
                    "relation_index": relation["relation_index"],
                    "source_reference_index": relation["source_reference_index"],
                    "source_mention_text": source["mention_text"],
                    "source_identifiers": source["identifiers"],
                    "source_field_candidate_ids": [
                        match["field_candidate_id"]
                        for match in source["same_document_field_match_candidates"]
                    ],
                    "destination_endpoint_kind": "printed_reference",
                    "destination_reference_index": relation["destination_reference_index"],
                    "destination_identifiers": destination["identifiers"],
                    "destination_phrase_index": None,
                    "destination_phrase_text": None,
                    "destination_mention_text": destination["mention_text"],
                    "destination_field_candidate_ids": [
                        match["field_candidate_id"]
                        for match in destination["same_document_field_match_candidates"]
                    ],
                    "destination_form_id_candidates": target_form_ids,
                    "cross_document_target_status": target_status,
                    "cross_document_field_match_candidates": cross_document_matches,
                    "relation_candidate": relation["relation_candidate"],
                    "relation_method": relation["relation_method"],
                    "review_status": relation["review_status"],
                    "resolution_status": relation["resolution_status"],
                })
            for evidence in db.execute(
                "SELECT e.candidate_id,e.source_order,s.page_index,s.span_index,s.extraction_method,"
                "s.x0,s.y0,s.x1,s.y1,s.text FROM intake_pdf_rule_candidate_evidence e "
                "JOIN intake_text_spans s USING(sha256,page_index,span_index) "
                "WHERE e.sha256=? ORDER BY e.candidate_id,e.source_order", (digest,),
            ):
                rule = rule_by_id[evidence["candidate_id"]]
                rule.setdefault("source_spans", []).append({
                    "page_index": evidence["page_index"], "span_index": evidence["span_index"],
                    "extraction_method": evidence["extraction_method"], "text": evidence["text"],
                    "bbox": [evidence[key] for key in ("x0", "y0", "x1", "y1")],
                    "bbox_coordinate_space": "crop_relative_top_left_rotated_pdf_points",
                })
            for rule in pdf_rule_candidates:
                boxes = [span["bbox"] for span in rule.get("source_spans", [])]
                rule["bbox"] = [min(box[0] for box in boxes), min(box[1] for box in boxes),
                                max(box[2] for box in boxes), max(box[3] for box in boxes)] if boxes else None
                rule["bbox_coordinate_space"] = (
                    "crop_relative_top_left_rotated_pdf_points" if boxes else None
                )
                rule["evidence_extraction_methods"] = sorted({
                    span["extraction_method"] for span in rule.get("source_spans", [])
                })
            controls = []
            for row in db.execute(
                "SELECT control_index,field_name,field_type,max_length,page_index,x0,y0,x1,y1,"
                "pdf_x0,pdf_y0,pdf_x1,pdf_y1,display_x0,display_y0,display_x1,display_y1,"
                "value,tooltip,nearby_text,candidate_status "
                "FROM intake_controls WHERE sha256=? ORDER BY control_index", (digest,),
            ):
                item = dict(row)
                item["display_bbox"] = _nullable_bbox([item.pop("display_x0"), item.pop("display_y0"),
                                                        item.pop("display_x1"), item.pop("display_y1")])
                item["display_bbox_coordinate_space"] = (
                    "crop_relative_top_left_rotated_pdf_points" if item["display_bbox"] else None
                )
                item["pdf_user_bbox"] = _nullable_bbox([item.pop("pdf_x0"), item.pop("pdf_y0"),
                                                        item.pop("pdf_x1"), item.pop("pdf_y1")])
                item["pdf_user_bbox_coordinate_space"] = (
                    "pdf_user_space_bottom_left_points" if item["pdf_user_bbox"] else None
                )
                item["nearby_text"] = json.loads(item["nearby_text"])
                controls.append(item)
            xfa_fields = []
            for row in db.execute(
                "SELECT x.field_index,c.candidate_id,x.template_path,x.field_name,x.input_type,x.control_type,x.format_picture,"
                "x.accessible_label,x.label_method,x.printed_identifier,x.identifier_kind,x.fill_instruction_candidate,"
                "x.instruction_method,x.options_json,x.control_states_json,x.bind_match,x.bind_ref,"
                "x.dataset_path_candidate,x.dataset_match_status,x.pdf_field_candidates_json,"
                "x.widget_indices_json,x.access,x.max_length "
                "FROM intake_xfa_fields x LEFT JOIN intake_field_candidates c "
                "ON c.sha256=x.sha256 AND c.source_kind='xfa' AND c.source_index=x.field_index "
                "WHERE x.sha256=? ORDER BY x.field_index", (digest,),
            ):
                item = dict(row)
                for column in ("options_json", "control_states_json", "pdf_field_candidates_json", "widget_indices_json"):
                    item[column.removesuffix("_json")] = json.loads(item.pop(column))
                xfa_fields.append(item)
            controls_by_id = {item["control_index"]: item for item in controls}
            printed_references_by_candidate = _load_field_printed_references(db, digest)
            field_candidates = []
            for row in db.execute(
                "SELECT c.candidate_id,c.source_kind,c.source_index,c.source_ref,c.semantic_key_candidate,"
                "c.occurrence_candidate,c.value_type_candidate,c.value_type_method,c.access_candidate,c.printed_identifier,"
                "c.printed_option_identifier,"
                "c.identifier_kind,c.dataset_status,c.pdf_binding_status,c.review_status,"
                "x.dataset_path_candidate,x.pdf_field_candidates_json,x.control_type,x.format_picture,"
                "x.accessible_label "
                "FROM intake_field_candidates c LEFT JOIN intake_xfa_fields x "
                "ON x.sha256=c.sha256 AND x.field_index=c.source_index AND c.source_kind='xfa' "
                "WHERE c.sha256=? ORDER BY c.source_kind,c.source_index", (digest,),
            ):
                item = dict(row)
                item["printed_option_identifier_candidate"] = item.pop("printed_option_identifier")
                control_type = item.pop("control_type", None)
                accessible_label = item.pop("accessible_label", None)
                item["candidate_role"], item["candidate_role_method"] = _candidate_role(
                    item["source_kind"], control_type,
                )
                (item["bbox_role_candidate"], item["bbox_role_method"],
                 item["bbox_role_review_status"]) = _xfa_bbox_role_candidate(
                    item["source_ref"] if item["source_kind"] == "xfa" else None,
                    control_type, accessible_label,
                )
                item["native_pdf_field_candidates"] = json.loads(item.pop("pdf_field_candidates_json") or "[]")
                item["printed_reference_candidates"] = printed_references_by_candidate.get(
                    item["candidate_id"], [],
                )
                localization = db.execute(
                    "SELECT language,description_candidate,fill_instruction_candidate,description_method,"
                    "instruction_method,localization_language_method "
                    "FROM intake_field_localizations WHERE sha256=? AND candidate_id=?",
                    (digest, item["candidate_id"]),
                ).fetchone()
                widget_rows = db.execute(
                    "SELECT control_index,binding_status FROM intake_field_widgets "
                    "WHERE sha256=? AND candidate_id=? ORDER BY control_index",
                    (digest, item["candidate_id"]),
                ).fetchall()
                item["localization"] = dict(localization) if localization else None
                item["widget_candidates"] = [
                    {**controls_by_id[widget["control_index"]],
                     "bbox_coordinate_space": "pymupdf_page_top_left_points",
                     "binding_status": widget["binding_status"]}
                    for widget in widget_rows if widget["control_index"] in controls_by_id
                ]
                item["rendered_geometry_candidates"] = [
                    {
                        "renderer": geometry["renderer"],
                        "renderer_version": geometry["renderer_version"],
                        "page_index": geometry["page_index"],
                        "bbox": [geometry["x0"], geometry["y0"], geometry["x1"], geometry["y1"]],
                        "page_size_points": [geometry["page_width_points"], geometry["page_height_points"]],
                        "coordinate_space": geometry["coordinate_space"],
                        "css_pixels_per_pdf_point": geometry["css_pixels_per_pdf_point"],
                        "pdfjs_field_id": geometry["pdfjs_field_id"],
                        "source_label": geometry["source_label"],
                        "input_pdf_sha256": geometry["input_pdf_sha256"],
                        "extraction_method": geometry["extraction_method"],
                        "review_status": geometry["review_status"],
                    }
                    for geometry in db.execute(
                        "SELECT renderer,renderer_version,page_index,x0,y0,x1,y1,page_width_points,"
                        "page_height_points,coordinate_space,css_pixels_per_pdf_point,pdfjs_field_id,"
                        "source_label,input_pdf_sha256,extraction_method,review_status "
                        "FROM intake_xfa_rendered_geometry WHERE sha256=? AND candidate_id=? "
                        "ORDER BY page_index,renderer,renderer_version",
                        (digest, item["candidate_id"]),
                    )
                ]
                field_candidates.append(item)
            result_documents.append({
                "sha256": digest,
                "identity": {"source_form_id": primary_source.get("source_form_id") or None,
                             "source_title": primary_source.get("source_title"),
                             "source_language": primary_source.get("language") or None,
                             "landing_url": primary_source.get("landing_url"),
                             "detected_form_id_candidate": document["detected_form_id"],
                             "detected_language_candidate": document["detected_language"]},
                "pdf": {"byte_size": document["byte_size"], "page_count": document["page_count"],
                        "acroform_field_count": document["acroform_field_count"],
                        "widget_count": document["widget_count"], "has_xfa": bool(document["has_xfa"]),
                        "extractor_version": document["extractor_version"],
                        "xfa_template_sha256": document["xfa_template_sha256"],
                        "acroform_structure_sha256": document["acroform_structure_sha256"],
                        "static_layout_structure_sha256": document["static_layout_structure_sha256"],
                        "signature_status": document["signature_status"],
                        "signature_evidence": json.loads(document["signature_evidence_json"] or "[]"),
                        "pdf_title": document["pdf_title"], "intake_status": document["intake_status"]},
                "sources": sources, "pages": pages, "text_spans": text_spans,
                "pdf_rule_candidates": pdf_rule_candidates, "controls": controls,
                "field_candidates": field_candidates, "xfa_fields": xfa_fields,
                "static_layout": static_layout, "landing_evidence": landing_evidence,
                "purpose_evidence_candidates": purpose_evidence_candidates,
            })
        db.commit()
        return {"contract_version": "3", "operation": "describe-intake",
                "status": "review_required", "documents": result_documents}
    except sqlite3.OperationalError as exc:
        raise ValueError("database does not contain a generic intake catalog") from exc
    finally:
        db.close()
