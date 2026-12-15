import json
import sqlite3
from pathlib import Path

import pymupdf

from cra_forms.generic_intake import ingest_unclassified_pdf
from cra_forms.ingest import ingest_pdf
from cra_forms.progress_report import (
    OBJECTIVES, _form_metrics, _generic_intake_metrics, build_inventory,
    _generic_intake_metrics_by_form, _generic_intake_metrics_from_report,
    classify_objective,
)
from cra_forms.report import catalog_report


ROOT = Path(__file__).resolve().parents[1]


def test_progress_report_groups_registered_savings_and_tax_objectives():
    assert classify_objective("T2SCH100", "Schedule 100", "T2")[0] == "T2"
    assert classify_objective("RC725", "Notice of assessment", None)[0] == "NOAs and tax-account records"
    assert classify_objective("RC725", "Registered Education Savings Plan", None)[0] == "RESP"
    assert classify_objective("RC727", "Tax-Free Savings Account", None)[0] == "TFSA"
    assert classify_objective("RC728", "Registered Disability Savings Plan", None)[0] == "RDSP"
    assert classify_objective("RC249", "Post-Death Decline in a RRIF and RRSP", None)[0] == "RRIF"
    assert classify_objective("T4RSP", "Statement of RRSP Income", None)[0] == "RRSP"
    assert "Other common financial planning" in OBJECTIVES
    assert classify_objective("RC999", "Unrecognized CRA document", None)[0] == OBJECTIVES[-1]


def test_semantic_field_counts_are_bound_to_each_language_artifact(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for suffix in ("e", "f"):
        manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{suffix}.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
        ingest_pdf(pdf, manifest, database)

    catalog = catalog_report(database)
    form = next(item for item in catalog["forms"] if item["form_id"] == "5010-R")
    with sqlite3.connect(database) as connection:
        metrics = _form_metrics(connection, "5010-R", form)

    assert metrics["semantic_fields_en"] == 269
    assert metrics["semantic_fields_fr"] == 269


def test_raw_generic_intake_is_reported_separately_from_semantic_catalog(tmp_path):
    database = tmp_path / "raw-intake.sqlite"
    for language, label in (("en", "First name"), ("fr", "Prénom")):
        pdf = tmp_path / f"t183-{language}.pdf"
        document = pymupdf.open()
        page = document.new_page(width=612, height=792)
        page.insert_text((48, 48), "T183 Information Return")
        page.insert_text((48, 100), label)
        widget = pymupdf.Widget()
        widget.field_name = "taxpayer.first_name"
        widget.field_type = pymupdf.PDF_WIDGET_TYPE_TEXT
        widget.field_label = label
        widget.rect = pymupdf.Rect(48, 110, 240, 132)
        page.add_widget(widget)
        document.save(pdf)
        document.close()
        ingest_unclassified_pdf(
            pdf, database, source_form_id="T183", source_language=language,
        )

    with sqlite3.connect(database) as intake_connection, sqlite3.connect(":memory:") as catalog_connection:
        metrics = _form_metrics(catalog_connection, "T183", None, intake_connection)
        generic = _generic_intake_metrics(intake_connection, "T183")
        grouped = _generic_intake_metrics_by_form(intake_connection)
        inventory_metrics = _form_metrics(
            catalog_connection, "T183", None, intake_connection, grouped,
        )

    assert metrics["catalogued"] == "no"
    assert metrics["semantic_fields_en"] == metrics["semantic_fields_fr"] == 0
    assert metrics["raw_pdf_artifacts_en"] == metrics["raw_pdf_artifacts_fr"] == 1
    assert metrics["raw_field_candidates_en"] == metrics["raw_field_candidates_fr"] == 1
    assert metrics["raw_fields_with_geometry_en"] == metrics["raw_fields_with_geometry_fr"] == 1
    assert metrics["raw_localized_descriptions_en"] == metrics["raw_localized_descriptions_fr"] == 1
    assert metrics["generic_intake_status_en"] == "review_required"
    assert metrics["generic_intake_status_fr"] == "review_required"
    assert generic["raw_intake_status_en"] == generic["raw_intake_status_fr"] == "not_index_discovered"
    assert grouped[("T183", "en")]["raw_field_candidates_en"] == 1
    assert grouped[("T183", "en")]["raw_field_candidates_fr"] == 0
    assert grouped[("T183", "fr")]["raw_field_candidates_fr"] == 1
    assert inventory_metrics == metrics


def test_report_backed_raw_intake_metrics_remain_language_and_form_scoped():
    report = {"document_coverage": [
        {"source_form_id": "T183", "source_language": "en", "sha256": "a" * 64,
         "latest_stage_status": "review_required", "field_candidate_count": 4,
         "missing_widget_geometry_count": 1, "static_layout_candidate_count": 2,
         "localized_description_en_count": 3, "localized_description_fr_count": 0,
         "pdf_rule_candidate_count": 5},
        {"source_form_id": "T183", "source_language": "fr", "sha256": "b" * 64,
         "latest_stage_status": "review_required", "field_candidate_count": 6,
         "missing_widget_geometry_count": 2, "static_layout_candidate_count": 1,
         "localized_description_en_count": 0, "localized_description_fr_count": 6,
         "pdf_rule_candidate_count": 7},
        {"source_form_id": "T4", "source_language": "en", "sha256": "c" * 64,
         "latest_stage_status": "review_required", "field_candidate_count": 9,
         "missing_widget_geometry_count": 0, "static_layout_candidate_count": 0,
         "localized_description_en_count": 9, "localized_description_fr_count": 0,
         "pdf_rule_candidate_count": 0},
    ]}
    with sqlite3.connect(":memory:") as db:
        metrics = _generic_intake_metrics_from_report(db, report)

    assert metrics[("T183", "en")]["raw_field_candidates_en"] == 4
    assert metrics[("T183", "en")]["raw_fields_with_geometry_en"] == 3
    assert metrics[("T183", "fr")]["raw_field_candidates_fr"] == 6
    assert metrics[("T183", "fr")]["raw_fields_with_geometry_fr"] == 4
    assert metrics[("T4", "en")]["raw_pdf_artifacts_en"] == 1
    assert metrics[("T4", "en")]["raw_field_candidates_en"] == 9


def test_inventory_builder_counts_raw_bilingual_intake_without_approving_semantics(tmp_path):
    index_path = tmp_path / "index.json"
    index_path.write_text(json.dumps({
        "sources": [{"acquired_at": "2026-10-27"}],
        "summary": {"bilingual_identifier_matches": 1},
        "entries": [{"form_id": "T183", "languages": {
            lang: {"title": f"T183 title {lang}", "landing_url": f"https://example.test/{lang}",
                   "listed_status": "listed_candidate"}
            for lang in ("en", "fr")
        }}],
    }), encoding="utf-8")
    catalog_report = tmp_path / "catalog-report.json"
    catalog_report.write_text(json.dumps({"forms": []}), encoding="utf-8")
    intake_report = tmp_path / "intake-report.json"
    intake_report.write_text(json.dumps({"document_coverage": [
        {"source_form_id": "T183", "source_language": lang, "sha256": digest * 64,
         "latest_stage_status": "review_required", "field_candidate_count": 3,
         "missing_widget_geometry_count": 1, "static_layout_candidate_count": 0,
         f"localized_description_{lang}_count": 2, "pdf_rule_candidate_count": 1}
        for lang, digest in (("en", "a"), ("fr", "b"))
    ]}), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE rules(rule_id TEXT,logic_status TEXT)")

    rows, summary = build_inventory(
        index_path, catalog_report, database, database, intake_report,
    )

    row = rows[0]
    assert row["catalogued"] == "no"
    assert row["semantic_fields_en"] == row["semantic_fields_fr"] == 0
    assert row["raw_field_candidates_en"] == row["raw_field_candidates_fr"] == 3
    assert row["raw_fields_with_geometry_en"] == row["raw_fields_with_geometry_fr"] == 2
    assert summary["objectives"][row["target_objective"]]["raw_intake_both_languages"] == 1
