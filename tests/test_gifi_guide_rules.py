"""Story: bilingual RC4088 balance-sheet rules are ingested as written evidence."""

import json
import sqlite3
from pathlib import Path
import subprocess
import sys

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import ingest_guide_html
from cra_forms.ingest import _initialize, ingest_pdf


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH100-2020-fillable-1998-and-later"
RULE_ID = f"rule:T2SCH100:{EDITION}:gifi_validity_check_items"
WHOLE_DOLLARS_RULE_ID = f"rule:T2SCH100:{EDITION}:gifi_reporting_in_dollars"


def test_rc4088_validity_rules_are_linked_to_bilingual_schedule_100_totals(tmp_path):
    database = tmp_path / "catalog.sqlite"
    expected_sections = {
        "en": {
            "heading": "Validity check items",
            "equation": "total assets = total liabilities + total equity (partners' capital for partnerships)",
            "zero": 'The amount of a required item may be nil. If so, enter "0."',
        },
        "fr": {
            "heading": "Contrôle de validité des postes",
            "equation": "total de l'actif = total du passif + total des capitaux propres (capitaux des associés pour une société de personnes)",
            "zero": 'Le montant à déclarer à un poste obligatoire peut être nul. Si c\'est le cas, inscrivez « 0 ».',
        },
    }
    expected_codes = ["2599", "3499", "3620", "3849"]

    for suffix, language in (("20e", "en"), ("20f", "fr")):
        form_path = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest = json.loads(form_path.with_suffix(".manifest.json").read_text())
        digest = ingest_pdf(form_path, manifest, database)["sha256"]
        source = manifest["guide_sources"][0]
        validity_source = {**source, "section_key": "gifi_validity_check"}
        guide_path = ROOT / source["artifact_path"]
        command_result = subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "ingest-guide",
                "--manifest", str(form_path.with_suffix(".manifest.json")),
                "--language", language, "--guide-form", "RC4088",
                "--guide-section", "gifi_validity_check",
                "--html", str(guide_path), "--database", str(database),
            ],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        result = json.loads(command_result.stdout)
        assert result["language"] == language
        assert result["section_heading"] == expected_sections[language]["heading"]

        contract = describe_form(database, "T2SCH100", language, EDITION)
        rule = next(item for item in contract["rules"] if item["rule_id"] == RULE_ID)
        assert rule["logic_status"] == "written_only"
        assert rule["localization_status"] == "source_text_candidate"
        assert expected_sections[language]["equation"] in rule["rule_text"]
        assert expected_sections[language]["zero"] in rule["rule_text"]
        assert rule["guide_source"]["guide_form_id"] == "RC4088"
        assert rule["guide_source"]["source_url"] == source["source_url"]
        assert {item["printed_identifier"] for item in rule["field_targets"]} == set(expected_codes)
        relationships = {item["printed_identifier"]: item["relationship"] for item in rule["field_targets"]}
        assert relationships == {
            "2599": "required_total_amount",
            "3499": "required_total_amount",
            "3620": "required_corporation_total_amount",
            "3849": "required_when_retained_earnings_reported",
        }

        dollars_result = subprocess.run(
            [
                sys.executable, "-m", "cra_forms", "ingest-guide",
                "--manifest", str(form_path.with_suffix(".manifest.json")),
                "--language", language, "--guide-form", "RC4088",
                "--guide-section", "gifi_reporting_in_dollars",
                "--html", str(guide_path), "--database", str(database),
            ],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        assert json.loads(dollars_result.stdout)["section_heading"] == (
            "Reporting in dollars" if language == "en" else "Inscription en dollars"
        )
        dollars_rule = next(
            item for item in describe_form(database, "T2SCH100", language, EDITION)["rules"]
            if item["rule_id"] == WHOLE_DOLLARS_RULE_ID
        )
        assert dollars_rule["logic_status"] == "written_only"
        assert ("do not report cents" if language == "en" else "sans les cents") in dollars_rule["rule_text"]
        assert len(dollars_rule["field_targets"]) == 111
        assert {item["relationship"] for item in dollars_rule["field_targets"]} == {
            "report_actual_dollars_no_cents"
        }

        # Replaying the same hash-addressed guide snapshot is idempotent.
        ingest_guide_html(database, manifest, validity_source, guide_path)
        with sqlite3.connect(database) as db:
            assert db.execute(
                "SELECT count(*) FROM rule_localizations WHERE rule_id=? AND sha256=?",
                (RULE_ID, digest),
            ).fetchone()[0] == 1
            assert db.execute(
                "SELECT count(*) FROM rule_field_targets WHERE rule_id=? AND target_sha256=?",
                (RULE_ID, digest),
            ).fetchone()[0] == 4
            guide_source_id = f"RC4088:{source['edition']}:{language}:{source['sha256']}"
            assert db.execute(
                "SELECT count(*) FROM guide_sections WHERE guide_source_id=?", (guide_source_id,),
            ).fetchone()[0] == 2

    with sqlite3.connect(database) as db:
        localizations = db.execute(
            "SELECT language, guide_source_id, rule_text FROM rule_localizations "
            "WHERE rule_id=? ORDER BY language", (RULE_ID,),
        ).fetchall()
    assert [row[0] for row in localizations] == ["en", "fr"]
    assert all(row[1] for row in localizations)


def test_rule_localization_schema_migrates_existing_catalogs(tmp_path):
    database = tmp_path / "older-catalog.sqlite"
    with sqlite3.connect(database) as db:
        db.execute(
            "CREATE TABLE rule_localizations (rule_id TEXT, language TEXT, sha256 TEXT, "
            "source_page_index INTEGER, rule_text TEXT, condition_text TEXT, "
            "localization_status TEXT, PRIMARY KEY(rule_id, language, sha256))"
        )
        db.execute(
            "CREATE TABLE gifi_code_definitions (edition_id TEXT, gifi_code TEXT, section_key TEXT, "
            "required_on_schedule INTEGER, list_scope TEXT, review_status TEXT, extraction_method TEXT, "
            "PRIMARY KEY(edition_id, gifi_code))"
        )
        _initialize(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(rule_localizations)")}
        gifi_columns = {row[1] for row in db.execute("PRAGMA table_info(gifi_code_definitions)")}
    assert "source_template_path" in columns
    assert "guide_source_id" in columns
    assert "required_by_guide" in gifi_columns
