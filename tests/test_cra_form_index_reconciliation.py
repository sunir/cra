"""Source-backed family evidence is reconciled without identifier heuristics."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest

from cra_forms import __main__ as cli

ROOT = Path(__file__).parents[1]


def _index_entry(form_id: str) -> dict:
    return {
        "form_id": form_id,
        "alignment_status": "bilingual_identifier_match",
        "languages": {
            language: {
                "title": f"{form_id} {language}",
                "landing_url": f"https://www.canada.ca/{language}/{form_id}.html",
                "last_updated": "2026-10-01",
                "listed_status": "listed_candidate",
            }
            for language in ("en", "fr")
        },
    }


def _crawl(language: str) -> dict:
    source = f"https://www.canada.ca/{language}/package.html"
    target = f"https://www.canada.ca/{language}/T1A.html"
    return {
        "operation": "discover_crawl",
        "pages": [{
            "discovery": {
                "seed": {"family": "T1", "language": language, "url": source, "sha256": "a" * 64, "form_id": "T1-PACK"},
                "resources": [{
                    "candidate_form_id": "T1A", "resource_kind": "form_landing_page_candidate",
                    "url": target, "link_text": "Schedule A", "link_context": "Use this schedule",
                    "section_heading": "Federal schedules",
                }, {
                    "candidate_form_id": "ALBERTA", "resource_kind": "package_page_candidate",
                    "url": f"https://www.canada.ca/{language}/alberta-package.html",
                }],
            },
        }],
        "edges": [{
            "candidate_form_id": "T1A", "source_url": source, "target_url": target,
            "link_text": "Schedule A", "link_context": "Use this schedule",
            "section_heading": "Federal schedules",
        }, {
            "candidate_form_id": "ALBERTA", "source_url": source,
            "target_url": f"https://www.canada.ca/{language}/alberta-package.html",
        }],
    }


def test_reconciliation_cli_preserves_package_and_unpublished_schedule_evidence(tmp_path):
    index = {
        "operation": "discover_cra_form_index",
        "sources": [],
        "entries": [_index_entry(form_id) for form_id in ("T1A", "T1INPUT", "T2", "T2SCH1")],
    }
    t1_en, t1_fr = _crawl("en"), _crawl("fr")
    t2 = {
        "operation": "discover_t2_schedule_inventory",
        "index_sources": {"en": {"url": "https://www.canada.ca/en/t2-index", "sha256": "b" * 64}},
        "schedules": [
            {
                "form_id": "T2SCH1", "discovery_basis": "t2_return_reference",
                "source_references": [{"language": "en", "evidence_text": "Attach Schedule 1"}],
                "languages": {"en": {"status": "landing_page_discovered", "landing_page": {"seed": {
                    "url": "https://www.canada.ca/en/T2SCH1.html", "sha256": "c" * 64,
                }}}},
            },
            {
                "form_id": "T2SCH92", "discovery_basis": "t2_return_reference",
                "source_references": [{"language": "fr", "evidence_text": "Annexe 92"}],
                "languages": {"en": {
                    "status": "not_published_by_cra", "fillable_pdf_available": False,
                    "publication_sources": {"availability_source": {"url": "https://www.canada.ca/en/guide", "sha256": "d" * 64}},
                }},
            },
        ],
    }
    inputs = {
        "index": index, "t1-en": t1_en, "t1-fr": t1_fr, "t2": t2,
    }
    paths = {}
    for name, value in inputs.items():
        path = tmp_path / f"{name}.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        paths[name] = path
    database = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE forms(form_id TEXT, family TEXT, role TEXT)")
        db.execute("CREATE TABLE form_localizations(form_id TEXT, language TEXT, title TEXT, landing_url TEXT)")
        db.executemany("INSERT INTO forms VALUES(?,?,?)", [
            ("T1", "T1", "return"),
            ("T1A", "T1", "schedule"),
            ("T1INPUT", "T1", "supporting_input"),
            ("T3", "T1", "supporting_input"),
            ("T2", "T2", "return"),
            ("T2SCH1", "T2", "schedule"),
        ])
        db.executemany("INSERT INTO form_localizations VALUES(?,?,?,?)", [
            ("T1INPUT", "en", "T1INPUT en", "https://www.canada.ca/en/T1INPUT.html"),
            ("T1INPUT", "fr", "Old French title", "https://www.canada.ca/fr/T1INPUT.html"),
        ])
        db.executescript("""
            CREATE TABLE editions(edition_id TEXT, form_id TEXT);
            CREATE TABLE artifacts(sha256 TEXT, edition_id TEXT);
            CREATE TABLE field_references(sha256 TEXT, source_template_path TEXT,
                source_identifier TEXT, target_form_id TEXT, target_identifier TEXT,
                target_identifier_kind TEXT, language TEXT, relationship TEXT, evidence_text TEXT);
            CREATE TABLE rules(rule_id TEXT, form_id TEXT);
            CREATE TABLE rule_targets(rule_id TEXT, target_form_id_candidate TEXT, relationship TEXT);
            CREATE TABLE rule_localizations(rule_id TEXT, language TEXT, rule_text TEXT, sha256 TEXT);
            CREATE TABLE rule_field_inputs(rule_id TEXT, source_sha256 TEXT, printed_identifier TEXT,
                identifier_kind TEXT, relationship TEXT);
            INSERT INTO editions VALUES('T1-2025', 'T1');
            INSERT INTO editions VALUES('T3-2025', 'T3');
            INSERT INTO artifacts VALUES('source-hash', 'T1-2025');
            INSERT INTO artifacts VALUES('t3-hash', 'T3-2025');
            INSERT INTO field_references VALUES('source-hash', 'box.32', '32', 'T1INPUT', '12010', 'line', 'en', 'transfers_to', 'Taxable amount');
            INSERT INTO rules VALUES('r1', 'T1');
            INSERT INTO rule_targets VALUES('r1', 'T1INPUT', 'supporting_document');
            INSERT INTO rule_localizations VALUES('r1', 'fr', 'Joindre le document', 'guide-hash');
            INSERT INTO rules VALUES('r2', 'T1');
            INSERT INTO rule_targets VALUES('r2', 'T1:line:12010', 'writes_to');
            INSERT INTO rule_localizations VALUES('r2', 'en', 'Include box 32 on line 12010.', 't3-guide-hash');
            INSERT INTO rule_field_inputs VALUES('r2', 't3-hash', '32', 'box', 'routes_to');
        """)
    output = tmp_path / "reconciled.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "reconcile-cra-form-index",
         "--index-inventory", str(paths["index"]),
         "--t1-crawl-en", str(paths["t1-en"]), "--t1-crawl-fr", str(paths["t1-fr"]),
         "--t2-inventory", str(paths["t2"]), "--database", str(database), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout)
    schema = json.loads((ROOT / "cra_forms/schemas/cra-form-index-reconciliation.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(result, schema)
    assert (ROOT / "specs/schemas/cra-form-index-reconciliation.schema.json").read_bytes() == (
        ROOT / "cra_forms/schemas/cra-form-index-reconciliation.schema.json"
    ).read_bytes()
    assert result["contract_version"] == "2"
    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["summary"]["t1_package_candidate_identifiers"] == 1
    assert result["summary"]["t1_package_candidates_not_in_index"] == []
    assert result["summary"]["t2_candidates_not_in_index"] == ["T2SCH92"]
    assert result["summary"]["catalog_t1_forms_without_package_evidence"] == ["T1", "T1INPUT", "T3"]
    assert result["summary"]["catalog_t1_forms_with_relationship_evidence"] == ["T1INPUT", "T3"]
    assert result["summary"]["catalog_t1_forms_without_package_or_relationship_evidence"] == ["T1"]
    assert result["summary"]["catalog_forms_with_index_metadata_differences"] == ["T1INPUT"]
    t1input = next(item for item in result["entries"] if item["form_id"] == "T1INPUT")
    assert {item["basis"] for item in t1input["catalog_relationship_evidence"]} == {
        "catalogued_t1_field_reference", "catalogued_t1_rule_target",
    }
    assert next(item for item in t1input["catalog_relationship_evidence"]
                if item["basis"] == "catalogued_t1_field_reference")["target_identifier"] == "12010"
    assert t1input["catalog_index_metadata_comparison"]["en"]["status"] == "exact_match"
    assert t1input["catalog_index_metadata_comparison"]["fr"]["status"] == "difference_review_required"
    t3 = next(item for item in result["entries"] if item["form_id"] == "T3")
    t3_edge = next(item for item in t3["catalog_relationship_evidence"]
                   if item["basis"] == "catalogued_t1_rule_input_source")
    assert (t3_edge["source_identifier"], t3_edge["target_form_id_candidate"], t3_edge["language"]) == (
        "32", "T1:line:12010", "en",
    )
    t2sch92 = next(item for item in result["entries"] if item["form_id"] == "T2SCH92")
    assert t2sch92["index_status"] == "not_listed_in_forms_by_number_index"
    assert t2sch92["t2_schedule_evidence"][0]["language_evidence"]["en"]["fillable_pdf_available"] is False
    assert not any(item["form_id"] == "ALBERTA" for item in result["entries"])


def test_reconciliation_cli_rejects_invalid_result_before_writing(tmp_path, monkeypatch, capsys):
    inputs = {}
    for name in ("index", "t1-en", "t1-fr", "t2"):
        path = tmp_path / f"{name}.json"
        path.write_text("{}", encoding="utf-8")
        inputs[name] = path
    output = tmp_path / "invalid.json"
    monkeypatch.setattr(cli, "reconcile_cra_form_index", lambda *args: {"invalid": True})
    monkeypatch.setattr(sys, "argv", [
        "cra-forms", "reconcile-cra-form-index",
        "--index-inventory", str(inputs["index"]),
        "--t1-crawl-en", str(inputs["t1-en"]), "--t1-crawl-fr", str(inputs["t1-fr"]),
        "--t2-inventory", str(inputs["t2"]), "--database", str(tmp_path / "unused.sqlite"),
        "--output", str(output),
    ])

    with pytest.raises(SystemExit) as error:
        cli.main()

    assert error.value.code == 2
    assert not output.exists()
    assert "required" in capsys.readouterr().err
