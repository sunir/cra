"""Story: the catalog-wide report exposes bilingual coverage and review gaps."""

import json
import sqlite3
import subprocess
import sys
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.report import catalog_report


ROOT = Path(__file__).parents[1]


def test_catalog_report_summarizes_bilingual_artifacts_and_cli_output(tmp_path):
    database = tmp_path / "catalog.sqlite"
    english_manifest_path = ROOT / "data/sources/t2/t2-fill-26e.manifest.json"
    english_manifest = json.loads(english_manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(english_manifest_path.with_name("t2-fill-26e.pdf"), english_manifest, database)

    partial = catalog_report(database)
    assert partial["summary"]["missing_form_localizations"] == 1
    assert partial["summary"]["missing_edition_localizations"] == 1
    assert partial["summary"]["missing_edition_artifact_languages"] == 1
    assert partial["forms"][0]["missing_localizations"] == ["fr"]
    assert partial["forms"][0]["editions"][0]["missing_artifact_languages"] == ["fr"]
    assert partial["forms"][0]["editions"][0]["missing_localizations"] == ["fr"]

    french_manifest_path = ROOT / "data/sources/t2/t2-fill-26f.manifest.json"
    french_manifest = json.loads(french_manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(french_manifest_path.with_name("t2-fill-26f.pdf"), french_manifest, database)

    result = catalog_report(database)
    assert result["operation"] == "report"
    assert result["scope"] == {
        "denominator": "catalogued_forms_only",
        "discovery_completeness": "not_assessed",
    }
    assert result["summary"] == {
        "forms_catalogued": 1,
        "editions_catalogued": 1,
        "artifacts_catalogued": 2,
        "artifacts_by_language": {"en": 1, "fr": 1},
        "by_family": {
            "T2": {
                "forms_catalogued": 1,
                "editions_catalogued": 1,
                "artifacts_catalogued": 2,
                "artifacts_by_language": {"en": 1, "fr": 1},
                "missing_edition_localizations_by_language": {"en": 0, "fr": 0},
                "capabilities_by_language": {
                    "en": {"fill": {"supported": 1}, "read": {"supported": 1}},
                    "fr": {"fill": {"supported": 1}, "read": {"supported": 1}},
                },
            }
        },
        "missing_form_localizations": 0,
        "missing_edition_localizations": 0,
        "missing_edition_artifact_languages": 0,
        "artifacts_with_unmapped_pdf_fields": 2,
        "unresolved_xfa_fields": sum(
            artifact["coverage"]["counts"]["unresolved_xfa_fields"]
            for artifact in result["forms"][0]["editions"][0]["artifacts"]
        ),
    }
    form = result["forms"][0]
    assert form["form_id"] == "T2"
    assert set(form["localizations"]) == {"en", "fr"}
    assert form["missing_localizations"] == []
    assert form["editions"][0]["missing_localizations"] == []
    assert len(form["editions"][0]["artifacts"]) == 2
    assert all(item["capabilities"]["read"]["status"] == "supported"
               for item in form["editions"][0]["artifacts"])
    assert all(item["review_queue"]["unmapped_pdf_fields"]
               for item in form["editions"][0]["artifacts"])
    artifacts_by_language = {
        item["language"]: item for item in form["editions"][0]["artifacts"]
    }
    english = artifacts_by_language["en"]["coverage"]
    footnote_controls = [
        item for item in english["unresolved_xfa_fields"]
        if item["field_name"].startswith("Footnote")
    ]
    assert len(footnote_controls) == 9
    assert all(item["status"] == "warning_button_not_tax_data" for item in footnote_controls)
    for artifact in artifacts_by_language.values():
        coverage = artifact["coverage"]
        assert coverage["counts"]["unclassified_xfa_fields"] == 0
        assert coverage["counts"]["unclassified_widgets"] == 0
        assert not any(item["field_name"] == "BusinessNumber_RC"
                       for item in coverage["unresolved_xfa_fields"])

    output = tmp_path / "reports" / "coverage.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "report", "--database", str(database),
         "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == result
    assert json.loads(output.read_text(encoding="utf-8")) == result

    with sqlite3.connect(database) as db:
        db.execute(
            "DELETE FROM edition_localizations WHERE edition_id=? AND language='fr'",
            (form["editions"][0]["edition_id"],),
        )
    localized_gap = catalog_report(database)
    assert localized_gap["summary"]["missing_form_localizations"] == 0
    assert localized_gap["summary"]["missing_edition_localizations"] == 1
    assert localized_gap["summary"]["by_family"]["T2"]["missing_edition_localizations_by_language"] == {
        "en": 0, "fr": 1,
    }
    assert localized_gap["summary"]["missing_edition_artifact_languages"] == 0
    assert localized_gap["forms"][0]["editions"][0]["missing_localizations"] == ["fr"]

    # Family totals reconcile with the form detail after a second family is added.
    t1_manifest_path = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.manifest.json"
    t1_manifest = json.loads(t1_manifest_path.read_text(encoding="utf-8"))
    ingest_pdf(t1_manifest_path.with_name("5006-r-fill-25e.pdf"), t1_manifest, database)
    mixed = catalog_report(database)
    by_family = mixed["summary"]["by_family"]
    assert set(by_family) == {"T1", "T2"}
    assert by_family["T1"]["forms_catalogued"] == 1
    assert by_family["T1"]["editions_catalogued"] == 1
    assert by_family["T1"]["artifacts_by_language"] == {"en": 1, "fr": 0}
    assert by_family["T1"]["capabilities_by_language"]["en"]["read"] == {"supported": 1}
    assert by_family["T1"]["capabilities_by_language"]["en"]["fill"] == {"supported": 1}
    assert by_family["T2"]["artifacts_by_language"] == {"en": 1, "fr": 1}
    assert sum(item["forms_catalogued"] for item in by_family.values()) == mixed["summary"]["forms_catalogued"]
    assert sum(item["editions_catalogued"] for item in by_family.values()) == mixed["summary"]["editions_catalogued"]
    assert sum(item["artifacts_catalogued"] for item in by_family.values()) == mixed["summary"]["artifacts_catalogued"]


def test_t1_nested_enum_option_children_are_accounted_bilingually(tmp_path):
    database = tmp_path / "t1-enum-accounting.sqlite"
    fixtures = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        fixtures[language] = manifest

    semantic_keys = {
        "canadian_citizenship", "authorize_elections_canada_sharing", "organ_donor_consent",
    }
    for language, manifest in fixtures.items():
        contract = describe_form(database, "5006-R", language, manifest["edition"])
        fields = contract["semantic_fields"]
        groups = [
            field for field in fields
            if field["identifier_kind"] == "field_key"
            and field["printed_identifier"] in semantic_keys
        ]
        groups.extend(
            field for field in fields
            if field["identifier_kind"] == "line"
            and field["printed_identifier"] == "26600"
            and field["value_type"] == "enum"
        )
        assert len(groups) == 4
        assert all(field["binding_status"] == "candidate_acroform_only" for field in groups)
        assert all(
            len(field["options"]) == 2
            and all(option["mapping_status"] == "verified_repeated_checkbox_enum"
                    for option in field["options"])
            for field in groups
        )

        raw_fields = contract["artifacts"][0]["fields"]
        child_paths = {
            raw["template_path"]
            for field in groups for raw in raw_fields
            if raw["control_type"] == "checkButton"
            and raw["template_path"].startswith(field["source_template_path"] + ".")
        }
        assert len(child_paths) == 8
        coverage = contract["artifacts"][0]["coverage"]
        unresolved_paths = {row["template_path"] for row in coverage["unresolved_xfa_fields"]}
        assert child_paths.isdisjoint(unresolved_paths)
        assert coverage["counts"]["unclassified_xfa_fields"] == 0
        option_pdf_fields = [
            row for row in coverage["unmapped_pdf_fields"]
            if row["status"] == "choice_option_child_of_mapped_enum"
        ]
        assert len(option_pdf_fields) == 16
        assert all(row["field_type"] == "/Btn" for row in option_pdf_fields)
        assert coverage["counts"]["unclassified_pdf_fields"] == 0
        assert sum(
            row["status"] == "semantic_mapping_unreviewed"
            for row in coverage["unresolved_xfa_fields"]
        ) == 0


def test_schedule20_help_controls_are_accounted_as_non_tax_buttons(tmp_path):
    pdf = ROOT / "data/sources/t2-schedules/t2sch20-fill-17e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "t2sch20-help-accounting.sqlite"
    ingest_pdf(pdf, manifest, database)

    coverage = describe_form(database, "T2SCH20", "en", manifest["edition"])["artifacts"][0]["coverage"]
    help_pdf_fields = [
        field for field in coverage["unmapped_pdf_fields"]
        if "Help_EN" in field["field_name"]
    ]
    help_xfa_fields = [
        field for field in coverage["unresolved_xfa_fields"]
        if field["field_name"].startswith("Help")
    ]
    assert len(help_pdf_fields) == 4
    assert len(help_xfa_fields) == 1
    assert all(field["status"] == "help_button_not_tax_data" for field in help_pdf_fields + help_xfa_fields)
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_pdf_fields"] == 0
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
