import csv
import json
import sqlite3
from pathlib import Path

from jsonschema import Draft202012Validator
from reportlab.pdfgen import canvas

import cra_forms.progress_report as progress_report
from cra_forms.generic_intake import ingest_unclassified_pdf
from cra_forms.ingest import ingest_pdf
from cra_forms.progress_report import (
    OBJECTIVES, _form_metrics, _generic_intake_metrics, build_inventory,
    _generic_intake_metrics_by_form, _generic_intake_metrics_from_report, _gifi_metrics,
    _semantic_fields_with_bbox,
    write_inventory,
    classify_objective,
)
from cra_forms.report import catalog_report


ROOT = Path(__file__).resolve().parents[1]


def test_semantic_bbox_count_requires_geometry_bound_to_the_semantic_field():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE semantic_fields(field_id TEXT, edition_id TEXT);
        CREATE TABLE field_bindings(field_id TEXT, sha256 TEXT, template_path TEXT);
        CREATE TABLE editions(edition_id TEXT);
        CREATE TABLE field_binding_widgets(field_id TEXT, sha256 TEXT, widget_index INTEGER);
        CREATE TABLE widgets(sha256 TEXT, widget_index INTEGER);
        CREATE TABLE xfa_rendered_geometry(sha256 TEXT, template_path TEXT);
        CREATE TABLE static_field_candidates(field_id TEXT, sha256 TEXT);
        INSERT INTO editions VALUES ('ed');
        INSERT INTO semantic_fields VALUES ('widget-field', 'ed');
        INSERT INTO semantic_fields VALUES ('rendered-field', 'ed');
        INSERT INTO semantic_fields VALUES ('static-field', 'ed');
        INSERT INTO semantic_fields VALUES ('no-box-field', 'ed');
        INSERT INTO field_bindings VALUES ('widget-field', 'pdf', 'xfa/widget-field');
        INSERT INTO field_bindings VALUES ('rendered-field', 'pdf', 'xfa/rendered-field');
        INSERT INTO field_bindings VALUES ('static-field', 'pdf', 'xfa/static-field');
        INSERT INTO field_bindings VALUES ('no-box-field', 'pdf', 'xfa/no-box-field');
        INSERT INTO field_bindings VALUES ('unrelated-rendered-field', 'pdf', 'xfa/unrelated');
        INSERT INTO xfa_rendered_geometry VALUES ('pdf', 'xfa/rendered-field');
        INSERT INTO xfa_rendered_geometry VALUES ('pdf', 'xfa/unrelated');
        INSERT INTO field_binding_widgets VALUES ('widget-field', 'pdf', 1);
        INSERT INTO widgets VALUES ('pdf', 1);
        INSERT INTO widgets VALUES ('pdf', 2);
        INSERT INTO field_binding_widgets VALUES ('unrelated-field', 'pdf', 2);
        INSERT INTO static_field_candidates VALUES ('static-field', 'pdf');
        INSERT INTO static_field_candidates VALUES ('unrelated-static-field', 'pdf');
    """)

    assert _semantic_fields_with_bbox(db, ['ed'], ['pdf']) == 3
    assert _semantic_fields_with_bbox(db, ['ed'], []) == 0
    assert _semantic_fields_with_bbox(db, [], ['pdf']) == 0
    db.close()


def test_bbox_layout_inventory_merges_catalogs_without_double_counting_hashes():
    catalogs = [sqlite3.connect(":memory:") for _ in range(2)]
    for db in catalogs:
        db.executescript("""
            CREATE TABLE editions(edition_id TEXT, form_id TEXT);
            CREATE TABLE artifacts(sha256 TEXT, edition_id TEXT, language TEXT);
            CREATE TABLE static_layout_runs(source_sha256 TEXT, extractor_version TEXT, candidate_count INTEGER);
            CREATE TABLE bbox_page_layouts(source_sha256 TEXT, extractor_version TEXT);
        """)
    catalogs[0].executescript("""
        INSERT INTO editions VALUES ('main-ed','T2');
        INSERT INTO artifacts VALUES ('sha-main','main-ed','en');
        INSERT INTO static_layout_runs VALUES ('sha-main','bbox-render-fields-v1',5);
        INSERT INTO bbox_page_layouts VALUES ('sha-main','bbox-render-fields-v1');
        INSERT INTO bbox_page_layouts VALUES ('sha-main','bbox-render-fields-v1');
    """)
    catalogs[1].executescript("""
        INSERT INTO editions VALUES ('same-ed','T2'),('fr-ed','T2');
        INSERT INTO artifacts VALUES ('sha-main','same-ed','en'),('sha-fr','fr-ed','fr');
        INSERT INTO static_layout_runs VALUES
            ('sha-main','bbox-render-fields-v1',5),('sha-fr','bbox-render-fields-v1',7);
        INSERT INTO bbox_page_layouts VALUES ('sha-main','bbox-render-fields-v1');
        INSERT INTO bbox_page_layouts VALUES ('sha-fr','bbox-render-fields-v1');
        INSERT INTO bbox_page_layouts VALUES ('sha-fr','bbox-render-fields-v1');
        INSERT INTO bbox_page_layouts VALUES ('sha-fr','bbox-render-fields-v1');
    """)

    metrics = progress_report._bbox_layout_metrics_by_form(tuple(catalogs))

    assert metrics[('T2','en')] == {"candidates": 5, "page_trees": 2}
    assert metrics[('T2','fr')] == {"candidates": 7, "page_trees": 3}
    for db in catalogs:
        db.close()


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
    for language in ("en", "fr"):
        expected_urls = sorted({
            artifact["source_url"]
            for edition in form["editions"]
            for artifact in edition["artifacts"]
            if artifact["language"] == language and artifact.get("source_url")
        })
        assert metrics[f"pdf_source_urls_{language}"] == expected_urls


def test_raw_generic_intake_is_reported_separately_from_semantic_catalog(tmp_path):
    database = tmp_path / "raw-intake.sqlite"
    for language, label in (("en", "First name"), ("fr", "Prénom")):
        pdf = tmp_path / f"t183-{language}.pdf"
        document = canvas.Canvas(str(pdf), pagesize=(612, 792))
        document.drawString(48, 744, "T183 Information Return")
        document.drawString(48, 692, label)
        document.acroForm.textfield(
            name="taxpayer.first_name", tooltip=label,
            x=48, y=660, width=192, height=22, value="",
        )
        document.save()
        ingest_unclassified_pdf(
            pdf, database, source_url=f"https://www.canada.ca/content/dam/cra-arc/t183-{language}.pdf",
            source_form_id="T183", source_language=language,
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
    assert grouped[("T183", "en")]["pdf_source_urls_en"] == [
        "https://www.canada.ca/content/dam/cra-arc/t183-en.pdf",
    ]
    assert grouped[("T183", "fr")]["pdf_source_urls_fr"] == [
        "https://www.canada.ca/content/dam/cra-arc/t183-fr.pdf",
    ]
    assert inventory_metrics == metrics


def test_report_backed_raw_intake_metrics_remain_language_and_form_scoped():
    report = {"document_coverage": [
        {"source_form_id": "T183", "source_language": "en", "sha256": "a" * 64,
         "source_url": "https://www.canada.ca/content/dam/cra-arc/t183-en.pdf",
         "source_references": [{
             "language": "fr",
             "source_url": "https://www.canada.ca/content/dam/cra-arc/t183-fr-shared.pdf",
         }],
         "latest_stage_status": "review_required", "field_candidate_count": 4,
         "missing_widget_geometry_count": 1, "static_layout_candidate_count": 2,
         "localized_description_en_count": 3, "localized_description_fr_count": 0,
         "pdf_rule_candidate_count": 5},
        {"source_form_id": "T183", "source_language": "fr", "sha256": "b" * 64,
         "source_url": "https://www.canada.ca/content/dam/cra-arc/t183-fr.pdf",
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
    assert metrics[("T183", "en")]["pdf_source_urls_en"] == [
        "https://www.canada.ca/content/dam/cra-arc/t183-en.pdf",
    ]
    assert metrics[("T183", "fr")]["pdf_source_urls_fr"] == [
        "https://www.canada.ca/content/dam/cra-arc/t183-fr-shared.pdf",
        "https://www.canada.ca/content/dam/cra-arc/t183-fr.pdf",
    ]
    assert metrics[("T4", "en")]["raw_pdf_artifacts_en"] == 1
    assert metrics[("T4", "en")]["raw_field_candidates_en"] == 9


def test_gifi_coverage_is_reported_as_codes_and_bilingual_guide_text():
    with sqlite3.connect(":memory:") as db:
        db.executescript("""
            CREATE TABLE gifi_code_definitions(edition_id TEXT, gifi_code TEXT);
            CREATE TABLE gifi_code_localizations(
                edition_id TEXT, gifi_code TEXT, language TEXT, description TEXT
            );
            CREATE TABLE gifi_code_guide_localizations(
                edition_id TEXT, gifi_code TEXT, language TEXT, description TEXT
            );
            INSERT INTO gifi_code_definitions VALUES ('ed', '1000'), ('ed', '1001');
            INSERT INTO gifi_code_localizations VALUES
                ('ed', '1000', 'en', 'Cash'), ('ed', '1000', 'fr', 'Encaisse');
            INSERT INTO gifi_code_guide_localizations VALUES
                ('ed', '1000', 'en', 'Cash and deposits'),
                ('ed', '1000', 'fr', 'Encaisse et dépôts'),
                ('ed', '1001', 'en', 'Short term investments'),
                ('ed', '1001', 'fr', 'Placements à court terme');
        """)
        metrics = _gifi_metrics(db, ["ed"])

    assert metrics == {
        "gifi_code_count": 2,
        "gifi_schedule_labels_en": 1, "gifi_schedule_labels_fr": 1,
        "gifi_guide_descriptions_en": 2, "gifi_guide_descriptions_fr": 2,
    }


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
         "source_url": f"https://www.canada.ca/content/dam/cra-arc/t183-{lang}.pdf",
         "latest_stage_status": "review_required", "field_candidate_count": 3,
         "missing_widget_geometry_count": 1, "static_layout_candidate_count": 0,
         f"localized_description_{lang}_count": 2, "pdf_rule_candidate_count": 1}
        for lang, digest in (("en", "a"), ("fr", "b"))
    ]}), encoding="utf-8")
    generic_e2e = tmp_path / "generic-e2e.json"
    generic_e2e.write_text(json.dumps({
        "schema_version": "1",
        "entries": [{
            "form_id": "T183",
            "test_file": "tests/test_local_pdf_roundtrip_script.py",
            "test_name": "test_local_pdf_roundtrip_script_runs_bilingual_manifest_free_t183",
            "languages": {
                "en": {"candidate_ids": ["xfa:00003"], "appearance_candidate_ids": []},
                "fr": {"candidate_ids": ["xfa:00003"], "appearance_candidate_ids": []},
            },
        }],
    }), encoding="utf-8")
    database = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE rules(rule_id TEXT,logic_status TEXT)")

    rows, summary = build_inventory(
        index_path, catalog_report, database, database, intake_report,
        generic_e2e_coverage_path=generic_e2e,
    )

    row = rows[0]
    assert row["catalogued"] == "no"
    assert row["generic_roundtrip_status_en"] == row["generic_roundtrip_status_fr"] == "test_defined"
    assert row["generic_roundtrip_candidate_count_en"] == row["generic_roundtrip_candidate_count_fr"] == 1
    assert row["generic_appearance_status_en"] == row["generic_appearance_status_fr"] == "not_tested"
    assert row["semantic_fields_en"] == row["semantic_fields_fr"] == 0
    assert row["raw_field_candidates_en"] == row["raw_field_candidates_fr"] == 3
    assert row["pdf_source_urls_en"] == ["https://www.canada.ca/content/dam/cra-arc/t183-en.pdf"]
    assert row["pdf_source_urls_fr"] == ["https://www.canada.ca/content/dam/cra-arc/t183-fr.pdf"]
    assert row["raw_fields_with_geometry_en"] == row["raw_fields_with_geometry_fr"] == 2
    assert summary["objectives"][row["target_objective"]]["raw_intake_both_languages"] == 1
    stages = {item["stage"]: item for item in summary["stage_coverage"]}
    assert stages["CRA index entry"] == {
        "stage": "CRA index entry", "en": 1, "fr": 1, "both_languages": 1,
    }
    assert stages["Raw PDF field candidates extracted"]["both_languages"] == 1
    assert stages["Raw field candidates with bbox"]["both_languages"] == 1
    assert stages["bbox field regions imported"]["both_languages"] == 0
    assert stages["bbox page trees persisted"]["both_languages"] == 0
    assert stages["Normalized semantic fields persisted"]["both_languages"] == 0
    assert stages["Read-supported mapped scope"]["both_languages"] == 0
    assert stages["Fill-supported mapped scope"]["both_languages"] == 0
    assert stages["Generic candidate-roundtrip E2E defined"]["both_languages"] == 1
    assert stages["Independent PDF.js appearance gate defined"]["both_languages"] == 0
    assert stages["Form-specific OCR adapter status recorded"]["both_languages"] == 0
    ocr_case = dict(row)
    for language in ("en", "fr"):
        ocr_case[f"ocr_status_{language}"] = (
            "optional field-bounded OCR is implemented; tested coverage not established; no whole-form OCR"
        )
    ocr_stage = {
        item["stage"]: item for item in progress_report._stage_coverage([ocr_case])
    }["Form-specific OCR adapter status recorded"]
    assert ocr_stage == {
        "stage": "Form-specific OCR adapter status recorded",
        "en": 1, "fr": 1, "both_languages": 1,
    }
    csv_path = tmp_path / "coverage.csv"
    markdown_path = tmp_path / "coverage.md"
    write_inventory(rows, summary, csv_path, markdown_path)
    with csv_path.open(newline="", encoding="utf-8-sig") as stream:
        ledger = list(csv.DictReader(stream))
        columns = set(ledger[0])
    assert len(ledger) == 1
    assert json.loads(ledger[0]["pdf_source_urls_en"]) == row["pdf_source_urls_en"]
    assert json.loads(ledger[0]["pdf_source_urls_fr"]) == row["pdf_source_urls_fr"]
    assert {
        "read_status_en", "read_status_fr", "write_status_en", "write_status_fr",
        "ocr_status_en", "ocr_status_fr", "gifi_code_count", "executable_rules",
        "generic_roundtrip_status_en", "generic_roundtrip_status_fr",
        "generic_appearance_status_en", "generic_appearance_status_fr",
        "generic_e2e_test_file", "generic_e2e_test_name",
        "bbox_layout_candidates_en", "bbox_layout_candidates_fr",
        "bbox_page_trees_en", "bbox_page_trees_fr",
    } <= columns
    markdown = markdown_path.with_name("coverage-forms.md").read_text()
    assert "| Form ID |" in markdown and "| GIFI codes |" in markdown
    assert "PDF downloads EN" in markdown
    assert "bbox proposals EN/FR" in markdown
    assert "https://www.canada.ca/content/dam/cra-arc/t183-en.pdf" in markdown
    summary_markdown = markdown_path.read_text()
    assert "## Forms reaching each pipeline stage" in summary_markdown
    assert "| Normalized semantic fields persisted | 0 | 0 | 0 |" in summary_markdown
    assert "| Generic candidate-roundtrip E2E defined | 1 | 1 | 1 |" in summary_markdown
    assert "test_local_pdf_roundtrip_script_runs_bilingual_manifest_free_t183" in markdown


def test_generic_intake_e2e_coverage_declarations_match_schema_and_source_tests():
    manifest = json.loads(
        (ROOT / "specs/evidence/generic-intake-e2e-coverage.json").read_text(encoding="utf-8")
    )
    schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-e2e-coverage.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(manifest)
    assert {entry["form_id"] for entry in manifest["entries"]} == {"T183", "T1-M"}
    for entry in manifest["entries"]:
        source = (ROOT / entry["test_file"]).read_text(encoding="utf-8")
        assert entry["test_name"] in source
        for language in ("en", "fr"):
            scope = entry["languages"][language]
            assert scope["candidate_ids"]
            assert set(scope["appearance_candidate_ids"]) <= set(scope["candidate_ids"])


def test_inventory_keeps_every_indexed_form_and_emits_capability_columns(tmp_path):
    # Index membership defines the ledger rows; catalog presence only affects
    # capability values. This guards against silently dropping uncatalogued IDs.
    form_specs = (
        ("T1", "Personal income tax and benefit return"),
        ("T2SCH100", "Corporation income tax GIFI schedule"),
        ("T2SHORT", "Short corporation income tax return"),
        ("RC999", "Uncatalogued CRA document"),
    )
    entries = []
    for form_id, title in form_specs:
        entries.append({"form_id": form_id, "languages": {
            language: {
                "title": f"{title} ({language})",
                "landing_url": f"https://example.test/{language}/{form_id}",
                "listed_status": "listed_candidate",
            }
            for language in ("en", "fr")
        }})
    index_path = tmp_path / "index.json"
    index_path.write_text(json.dumps({
        "sources": [{"acquired_at": "2026-10-31"}],
        "summary": {"bilingual_identifier_matches": len(form_specs)},
        "entries": entries,
    }), encoding="utf-8")
    report_path = tmp_path / "catalog-report.json"
    report_path.write_text(json.dumps({"forms": []}), encoding="utf-8")
    database_path = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database_path) as db:
        db.execute("CREATE TABLE rules(rule_id TEXT,logic_status TEXT)")

    rows, summary = build_inventory(index_path, report_path, database_path)
    assert len(rows) == len(form_specs)
    assert {row["form_id"] for row in rows} == {form_id for form_id, _ in form_specs}
    assert len({row["form_id"] for row in rows}) == len(rows)
    assert summary["index_form_count"] == len(form_specs)
    assert {row["form_id"]: row["target_objective"] for row in rows} == {
        "T1": "T1", "T2SCH100": "T2", "T2SHORT": "T2", "RC999": OBJECTIVES[-1],
    }
    assert all(row["catalogued"] == "no" for row in rows)

    csv_path = tmp_path / "coverage.csv"
    markdown_path = tmp_path / "coverage.md"
    write_inventory(rows, summary, csv_path, markdown_path)
    with csv_path.open(newline="", encoding="utf-8-sig") as stream:
        ledger = list(csv.DictReader(stream))
    assert {row["form_id"] for row in ledger} == {form_id for form_id, _ in form_specs}
    assert {
        "read_status_en", "read_status_fr", "write_status_en", "write_status_fr",
        "ocr_status_en", "ocr_status_fr", "semantic_fields_en", "semantic_fields_fr",
        "bbox_fields_en", "bbox_fields_fr", "gifi_code_count", "executable_rules",
        "written_rules_en", "written_rules_fr",
    } <= set(ledger[0])
    table = markdown_path.with_name("coverage-forms.md").read_text(encoding="utf-8")
    for form_id, _ in form_specs:
        assert f"{form_id} · EN" in table


def test_inventory_summary_ignores_catalog_forms_outside_index(tmp_path, monkeypatch):
    index_path = tmp_path / "index.json"
    index_path.write_text(json.dumps({
        "sources": [{"acquired_at": "2026-10-31"}],
        "summary": {"bilingual_identifier_matches": 1},
        "entries": [{"form_id": "RC999", "languages": {
            language: {"title": "Uncatalogued form", "landing_url": "",
                       "listed_status": "listed_candidate"}
            for language in ("en", "fr")
        }}],
    }), encoding="utf-8")
    report_path = tmp_path / "catalog-report.json"
    report_path.write_text(json.dumps({"forms": []}), encoding="utf-8")
    database_path = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database_path) as db:
        db.execute("CREATE TABLE rules(rule_id TEXT,logic_status TEXT)")

    supplemental_path = tmp_path / "supplemental.sqlite"
    with sqlite3.connect(supplemental_path) as db:
        db.executescript("""
            CREATE TABLE rules(rule_id TEXT, edition_id TEXT, logic_status TEXT);
            CREATE TABLE editions(edition_id TEXT, form_id TEXT);
            INSERT INTO editions VALUES ('off-index-edition', 'OFF-INDEX');
            INSERT INTO rules VALUES ('off-index-rule', 'off-index-edition', 'executable');
        """)

    monkeypatch.setattr(progress_report, "catalog_report", lambda _path: {
        "forms": [{"form_id": "OFF-INDEX", "family": "T2", "editions": [
            {"edition_id": "off-index-edition"},
        ]}],
    })
    rows, summary = build_inventory(
        index_path, report_path, database_path,
        supplemental_database_paths=(supplemental_path,),
    )

    assert [row["form_id"] for row in rows] == ["RC999"]
    assert summary["index_form_count"] == 1
    assert summary["catalogued_form_count"] == 0
    assert summary["executable_tax_rule_count"] == 0


def test_inventory_merges_current_supplemental_catalog_per_form(tmp_path):
    index_path = tmp_path / "index.json"
    entries = []
    for form_id in ("5010-R", "5000-R"):
        entries.append({"form_id": form_id, "languages": {
            lang: {"title": f"{form_id} title {lang}", "landing_url": "",
                   "listed_status": "listed_candidate"}
            for lang in ("en", "fr")
        }})
    index_path.write_text(json.dumps({
        "sources": [{"acquired_at": "2026-10-31"}],
        "summary": {"bilingual_identifier_matches": 2},
        "entries": entries,
    }), encoding="utf-8")

    broad_db = tmp_path / "broad.sqlite"
    supplemental_db = tmp_path / "supplemental.sqlite"
    for form_id, database in (("5010-R", broad_db), ("5000-R", supplemental_db)):
        base = ROOT / "data/sources"
        paths = {
            "5010-R": (base / "t1-bc/5010-r-fill-25e.manifest.json",
                       base / "t1-bc/5010-r-fill-25f.manifest.json"),
            "5000-R": (base / "t1-national/5000-r-fill-25e.manifest.json",
                       base / "t1-national/5000-r-fill-25f.manifest.json"),
        }[form_id]
        for manifest_path in paths:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            pdf = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
            if not pdf.exists():
                pdf = manifest_path.parent / "artifacts/pdfs" / f"{manifest['sha256']}.pdf"
            ingest_pdf(pdf, manifest, database)

    empty_report = tmp_path / "catalog-report.json"
    empty_report.write_text(json.dumps(catalog_report(broad_db)), encoding="utf-8")
    rows, summary = build_inventory(
        index_path, empty_report, broad_db,
        supplemental_database_paths=(supplemental_db,),
    )

    by_id = {row["form_id"]: row for row in rows}
    assert by_id["5010-R"]["semantic_fields_en"] == 269
    assert by_id["5000-R"]["semantic_fields_en"] == 268
    assert by_id["5010-R"]["write_status_en"] == "supported"
    assert by_id["5000-R"]["write_status_fr"] == "supported"
    assert summary["catalogued_form_count"] == 2
    assert summary["supported_write_both_languages"] == 2
    assert summary["partial_static_both_languages"] == 0
