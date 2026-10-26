"""Bilingual T1 Schedule 3 ingestion and selected yes/no roundtrip."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def test_5000_s3_line_17905_yes_no_roundtrips_bilingually_with_geometry(tmp_path):
    expected_counts = {
        "en": (198, 122, 119),
        "fr": (198, 122, 119),
    }
    expected_labels = {"en": ["Yes", "No"], "fr": ["Oui", "Non"]}
    expected_prompts = {
        "en": "Did you dispose of a housing unit, or a right to acquire a housing unit, located in Canada, including a rental property, that was not considered inventory and was owned for less than 365 consecutive days before the disposition?",
        "fr": "Avez-vous disposé d'un logement, ou d'un droit d'acquérir un logement, situé au Canada, y compris un bien locatif, qui n'était pas considéré comme faisant partie de l'inventaire et que vous possédiez depuis moins de 365 jours consécutifs avant la disposition?",
    }

    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5000-s3-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
        database = tmp_path / f"5000-s3-{language}.sqlite"
        result = ingest_pdf(pdf, manifest, database)
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "5000-S3", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert len(contract["semantic_fields"]) == 107
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        coverage = contract["artifacts"][0]["coverage"]
        assert coverage["counts"]["unclassified_pdf_fields"] == 0
        assert coverage["semantic_coverage_status"] == "complete"
        assert sum(item["status"] == "choice_option_child_of_mapped_enum"
                   for item in coverage["unmapped_pdf_fields"]) == 12
        field = next(item for item in contract["semantic_fields"] if item["printed_identifier"] == "17905")
        assert field["value_type"] == "boolean"
        assert field["binding_status"] == "candidate"
        assert field["dataset_match_status"] == "unique_name_candidate"
        assert expected_prompts[language] in field["description"]

        group = next(
            item for item in contract["artifacts"][0]["fields"]
            if item["control_type"] == "exclusiveGroup" and item["printed_identifier"] == "17905"
        )
        assert [state["label"] for state in group["control_states"]] == expected_labels[language]
        assert [state["value"] for state in group["control_states"]] == ["1", "2"]

        blank = read_form(pdf, database, "5000-S3", manifest["edition"], language, [field["field_id"]])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"
        assert len(blank["fields"][0]["evidence"]) == 2
        assert all(item["page_index"] == 0 for item in blank["fields"][0]["evidence"])
        assert [item["bbox"] for item in blank["fields"][0]["evidence"]] == [
            [widget["x0"], widget["y0"], widget["x1"], widget["y1"]]
            for widget in field["widgets"]
        ]

        for value in (True, False):
            output = tmp_path / f"5000-s3-{language}-line17905-{value}.pdf"
            filled = fill_form(
                pdf, {field["field_id"]: value}, output, database,
                "5000-S3", manifest["edition"], language,
            )
            assert filled["status"] == "written_with_readback"
            assert filled["readback"][field["field_id"]] is value
            readback = read_form(
                output, database, "5000-S3", manifest["edition"], language, [field["field_id"]],
            )
            assert readback["fields"][0]["value"] is value
            assert readback["fields"][0]["value_status"] == "present"
            assert len(readback["fields"][0]["evidence"]) == 2

        # Line 17900 is a single exclusive choice represented by three repeated
        # XFA instances and three native PDF checkbox widgets.
        principal_semantic = next(
            item for item in contract["semantic_fields"] if item["printed_identifier"] == "17900"
        )
        assert principal_semantic["value_type"] == "enum"
        assert principal_semantic["binding_status"] == "candidate"
        assert principal_semantic["pdf_match_status"] == "verified_checkbox_group"
        assert [option["option_value"] for option in principal_semantic["options"]] == ["1", "2", "3"]
        assert all(option["mapping_status"] == "verified_repeated_checkbox_enum"
                   for option in principal_semantic["options"])
        assert len(principal_semantic["widgets"]) == 3
        assert all(option["option_label"] for option in principal_semantic["options"])
        if language == "en":
            assert principal_semantic["options"][0]["option_label"].startswith("I designate the property")
        else:
            assert principal_semantic["options"][0]["option_label"].startswith("Je désigne le bien")
        assert all(widget["page_index"] == 1 for widget in principal_semantic["widgets"])
        assert all(widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
                   for widget in principal_semantic["widgets"])
        principal_id = principal_semantic["field_id"]
        principal_blank = read_form(
            pdf, database, "5000-S3", manifest["edition"], language, [principal_id]
        )["fields"][0]
        assert principal_blank["value"] is None
        assert principal_blank["value_status"] == "blank"
        assert len(principal_blank["evidence"]) == 3
        assert principal_blank["pdf_field_match_status"] == "verified_checkbox_group"
        for option_value in ("1", "2", "3"):
            output = tmp_path / f"5000-s3-{language}-line17900-{option_value}.pdf"
            filled = fill_form(
                pdf, {principal_id: option_value}, output, database,
                "5000-S3", manifest["edition"], language,
            )
            assert filled["status"] == "written_with_readback"
            assert filled["readback"][principal_id] == option_value
            selected = read_form(
                output, database, "5000-S3", manifest["edition"], language, [principal_id]
            )["fields"][0]
            assert selected["value"] == option_value
            assert selected["value_status"] == "present"
            assert len(selected["evidence"]) == 3
            states = selected["raw_value"]["pdf_widgets"]
            assert [index for index, widget in enumerate(states) if widget["state"] != "/Off"] == [int(option_value) - 1]
        import pytest
        with pytest.raises(ValueError, match="verified choice values"):
            fill_form(
                pdf, {principal_id: "Option 1"}, tmp_path / f"invalid-{language}.pdf", database,
                "5000-S3", manifest["edition"], language,
            )

        # Line 1 records the first eligible-small-business-share transaction.
        # Columns 1–4 are taxpayer inputs; column 5 is formula-described output.
        transaction_fields = {
            item["printed_identifier"]: item
            for item in contract["semantic_fields"]
            if item["identifier_kind"] == "line_column" and item["printed_identifier"].startswith("1.")
        }
        assert set(transaction_fields) == {"1.1", "1.2", "1.3", "1.4", "1.5"}
        assert [transaction_fields[f"1.{column}"]["value_type"] for column in range(1, 5)] == [
            "year", "decimal", "decimal", "decimal",
        ]
        assert all(transaction_fields[f"1.{column}"]["description"] for column in range(1, 5))
        # Every property category exposes five semantically accounted columns.
        expected_columns = {f"{line}.{column}" for line in range(1, 11) for column in range(1, 6)}
        all_table_fields = {
            item["printed_identifier"]: item for item in contract["semantic_fields"]
            if item["identifier_kind"] == "line_column"
        }
        assert set(all_table_fields) == expected_columns
        assert all(all_table_fields[f"{line}.1"]["value_type"] == "year" for line in range(1, 11))
        assert all(all_table_fields[f"{line}.{column}"]["value_type"] == "decimal"
                   for line in range(1, 11) for column in range(2, 6))
        disambiguated_years = {"6.1": "2020", "7.1": "2023"}
        if language == "fr":
            disambiguated_years["5.1"] = "2021"
        row_values = {}
        for line in range(1, 11):
            row_values[f"{line}.1"] = disambiguated_years.get(f"{line}.1", str(2015 + line))
            for column in range(2, 5):
                row_values[f"{line}.{column}"] = f"{line * 100 + column}.25"
        row_ids = {row: all_table_fields[row]["field_id"] for row in row_values}
        row_output = tmp_path / f"5000-s3-{language}-all-transactions.pdf"
        row_filled = fill_form(
            pdf, {row_ids[row]: value for row, value in row_values.items()}, row_output, database,
            "5000-S3", manifest["edition"], language,
        )
        assert row_filled["status"] == "written_with_readback"
        assert row_filled["readback"] == {row_ids[row]: value for row, value in row_values.items()}
        row_readback = read_form(
            row_output, database, "5000-S3", manifest["edition"], language,
            [row_ids[row] for row in row_values],
        )
        assert {item["printed_identifier"]: item["value"] for item in row_readback["fields"]} == row_values
        assert all(item["value_status"] == "present" and item["evidence"] for item in row_readback["fields"])
        with pytest.raises(ValueError, match="four-digit year"):
            fill_form(
                pdf, {row_ids["1.1"]: "22"}, tmp_path / f"invalid-year-{language}.pdf", database,
                "5000-S3", manifest["edition"], language,
            )

        calculated = all_table_fields["1.5"]
        assert calculated["binding_status"] == "candidate_read_only_calculated"
        assert "minus" in calculated["description"].lower() or "moins" in calculated["description"].lower()
        calculated_read = read_form(
            pdf, database, "5000-S3", manifest["edition"], language, [calculated["field_id"]]
        )["fields"][0]
        assert calculated_read["value_status"] == "blank"
        with pytest.raises(ValueError, match="read-only"):
            fill_form(
                pdf, {calculated["field_id"]: "735.25"},
                tmp_path / f"calculated-column-{language}.pdf", database,
                "5000-S3", manifest["edition"], language,
            )
        with sqlite3.connect(database) as db:
            target_rules = db.execute(
                "SELECT count(*) FROM rule_field_targets WHERE field_id=? AND target_sha256=?",
                (calculated["field_id"], manifest["sha256"]),
            ).fetchone()[0]
        assert target_rules >= 1

        # The nine life-event boxes share a repeated dataset leaf path. Keep
        # option values separate from per-widget XFA appearance export values.
        life_semantic = next(
            item for item in contract["semantic_fields"] if item["printed_identifier"] == "17906"
        )
        assert life_semantic["value_type"] == "multi_enum"
        assert life_semantic["pdf_match_status"] == "verified_checkbox_group"
        assert [option["option_value"] for option in life_semantic["options"]] == [str(i) for i in range(1, 10)]
        assert all(option["mapping_status"] == "verified_repeated_checkbox_enum"
                   for option in life_semantic["options"])
        assert all(option["option_label"] for option in life_semantic["options"])
        assert len(life_semantic["widgets"]) == 9
        life_id = life_semantic["field_id"]
        life_blank = read_form(
            pdf, database, "5000-S3", manifest["edition"], language, [life_id]
        )["fields"][0]
        assert life_blank["value"] == []
        assert life_blank["value_status"] == "blank"
        life_cleared_output = tmp_path / f"5000-s3-{language}-line17906-cleared.pdf"
        cleared = fill_form(
            pdf, {life_id: []}, life_cleared_output, database,
            "5000-S3", manifest["edition"], language,
        )
        assert cleared["status"] == "written_with_readback"
        assert cleared["readback"][life_id] == []
        selected_values = ["2", "5", "9"]
        life_output = tmp_path / f"5000-s3-{language}-line17906-selected.pdf"
        life_filled = fill_form(
            pdf, {life_id: selected_values}, life_output, database,
            "5000-S3", manifest["edition"], language,
        )
        assert life_filled["status"] == "written_with_readback"
        assert life_filled["readback"][life_id] == selected_values
        life_readback = read_form(
            life_output, database, "5000-S3", manifest["edition"], language, [life_id]
        )["fields"][0]
        assert life_readback["value"] == selected_values
        assert life_readback["value_status"] == "present"
        assert [index for index, widget in enumerate(life_readback["raw_value"]["pdf_widgets"])
                if widget["pdf"] != "/Off"] == [1, 4, 8]
        with pytest.raises(ValueError, match="verified choice values"):
            fill_form(
                pdf, {life_id: ["10"]}, tmp_path / f"invalid-life-{language}.pdf", database,
                "5000-S3", manifest["edition"], language,
            )
        raw_fields = contract["artifacts"][0]["fields"]
        principal = next(item for item in raw_fields if item["field_name"] == "Line179_CheckBox")
        assert principal["dataset_match_status"] == "ambiguous_template_instances"
        assert len(principal["instances"]) == 3
        assert [item["instance_index"] for item in principal["instances"]] == [0, 1, 2]
        assert [item["control_states"][0]["value"] for item in principal["instances"]] == ["1", "2", "3"]
        assert all(
            f"Option {index}." in item["accessible_label"]
            for index, item in enumerate(principal["instances"], start=1)
        )
        principal_widgets = [
            item for item in contract["artifacts"][0]["widgets"]
            if "Line179_CheckBox" in item["field_name"]
        ]
        assert len(principal_widgets) == 3
        assert all(item["page_index"] == 1 for item in principal_widgets)

        life_event = next(item for item in raw_fields if item["printed_identifier"] == "17906")
        assert life_event["dataset_match_status"] == "ambiguous_template_instances"
        assert len(life_event["instances"]) == 9
        assert all(item["control_states"][0]["value"] != "0" for item in life_event["instances"])
        assert all(item["control_states"][1]["value"] == "0" for item in life_event["instances"])
        assert all(
            f"Option {index}." in item["accessible_label"]
            for index, item in enumerate(life_event["instances"], start=1)
        )
        life_event_widget_prefix = (
            "form1[0].Page2[0].Line17906[0].CheckBox"
            if language == "en" else "form1[0].Page2[0].Part1[0].List[0].CheckBox1"
        )
        life_event_widgets = [
            item for item in contract["artifacts"][0]["widgets"]
            if item["field_name"].startswith(life_event_widget_prefix)
        ]
        assert len(life_event_widgets) == 9
        assert all(item["page_index"] == 1 for item in life_event_widgets)

        # Replays refresh all source instances without appending duplicates.
        ingest_pdf(pdf, manifest, database)
        with sqlite3.connect(database) as db:
            instance_counts = dict(db.execute(
                "SELECT template_path, count(*) FROM xfa_field_instances "
                "WHERE sha256=? AND template_path IN (?, ?) GROUP BY template_path",
                (
                    manifest["sha256"], principal["template_path"], life_event["template_path"],
                ),
            ))
        assert instance_counts == {principal["template_path"]: 3, life_event["template_path"]: 9}


def test_5000_s3_calculated_column5_bindings_are_bilingual_in_one_catalog(tmp_path):
    database = tmp_path / "5000-s3-bilingual.sqlite"
    manifests = {}
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5000-s3-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        manifests[language] = manifest

    expected_ids = {
        f"5000-S3:{manifests['en']['edition']}:line_column:{line}.5:0:decimal"
        for line in range(1, 11)
    }
    for language in ("en", "fr"):
        contract = describe_form(database, "5000-S3", language, manifests[language]["edition"])
        calculated = {
            field["field_id"]: field for field in contract["semantic_fields"]
            if field["identifier_kind"] == "line_column"
            and field["printed_identifier"].endswith(".5")
        }
        assert set(calculated) == expected_ids
        assert all(field["binding_status"] == "candidate_read_only_calculated" for field in calculated.values())
        assert all(field["description"] and field["widgets"] for field in calculated.values())
        assert all(
            "minus" in field["description"].lower() if language == "en"
            else "moins" in field["description"].lower()
            for field in calculated.values()
        )

    with sqlite3.connect(database) as db:
        for field_id in expected_ids:
            localizations = db.execute(
                "SELECT language, sha256 FROM field_localizations WHERE field_id=? ORDER BY language",
                (field_id,),
            ).fetchall()
            assert {row[0] for row in localizations} == {"en", "fr"}
            assert all(row[1] == manifests[row[0]]["sha256"] for row in localizations)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_5000_s3_transaction_detail_inputs_roundtrip_bilingually(tmp_path):
    manifests = {}
    contracts = {}
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5000-s3-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        manifests[language] = manifest
        database = tmp_path / f"5000-s3-details-{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, "5000-S3", language, manifest["edition"])
        details = [field for field in contract["semantic_fields"]
                   if field["method_version"] == "t1-s3-transaction-detail-v1"]
        contracts[language] = (pdf, database, details)
        assert len(details) == 20
        assert all(field["printed_identifier"] is None for field in details)
        assert all(field["binding_status"] in {"candidate", "candidate_acroform_only"}
                   for field in details)
        assert all(len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == 2
                   for field in details)
        assert all(field["description"] and field["source_template_path"]
                   for field in details)

        values = {}
        for index, field in enumerate(details, start=1):
            key = field["field_id"].split(":transaction_detail:", 1)[1].rsplit(":", 1)[0]
            if key.endswith("_province"):
                value = "ON"
            elif field["value_type"] == "date":
                value = "2025-04-15"
            elif field["value_type"] == "decimal":
                value = f"{index * 10}.25"
            else:
                value = f"Detail {index}"
            values[field["field_id"]] = value

        blank = read_form(pdf, database, "5000-S3", manifest["edition"], language,
                          list(values))
        assert all(field["value"] is None and field["value_status"] == "blank"
                   for field in blank["fields"])
        assert all(len(field["evidence"]) == 1 and field["evidence"][0]["page_index"] == 2
                   for field in blank["fields"])
        output = tmp_path / f"5000-s3-details-{language}-filled.pdf"
        result = fill_form(pdf, values, output, database, "5000-S3", manifest["edition"], language)
        assert result["status"] == "written_with_readback"
        assert result["readback"] == values
        readback = read_form(output, database, "5000-S3", manifest["edition"], language,
                             list(values))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values

    assert {field["field_id"] for field in contracts["en"][2]} == {
        field["field_id"] for field in contracts["fr"][2]
    }


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_schedule3_complete_scoped_contract_through_cli(tmp_path, language):
    """Exercise catalog ingest, full read, full fill, and readback publicly."""
    from jsonschema import Draft202012Validator

    suffix = "25e" if language == "en" else "25f"
    pdf = SOURCES / f"5000-s3-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t1-s3-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]

    described = cli("describe", "--form", "5000-S3", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 107
    writable = [field for field in fields
                if field["access"] != "readOnly"
                and not field["binding_status"].startswith("candidate_read_only")]
    readonly = [field for field in fields if field not in writable]
    assert len(writable) == 96 and len(readonly) == 11
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_pdf_fields"] == 0
    assert coverage["counts"]["normalized_widgets"] == 118

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 107 and blank["issues"] == []

    values = {}
    for field in writable:
        kind = field["value_type"]
        if kind in {"decimal", "percentage"}:
            value = "12.34"
        elif kind == "year":
            value = "2025"
        elif kind == "date":
            value = "2025-01-15"
        elif kind == "text":
            value = "Test"
        elif kind == "boolean":
            value = True
        elif kind == "enum":
            value = field["options"][0]["option_value"]
        elif kind == "multi_enum":
            value = [field["options"][0]["option_value"]]
        else:
            raise AssertionError(f"unhandled writable value type {kind!r}")
        values[field["field_id"]] = value

    values_path = tmp_path / f"t1-s3-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t1-s3-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5000-S3", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read_run = cli("read", "--pdf", output, "--database", database)
    assert read_run.returncode == 0, read_run.stderr
    populated = json.loads(read_run.stdout)
    Draft202012Validator(schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    observed = {field["field_id"]: field["value"] for field in populated["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    initial = {field["field_id"]: field["value"] for field in blank["fields"]}
    assert all(observed[field["field_id"]] == initial[field["field_id"]]
               for field in readonly)

    rejected_values = {readonly[0]["field_id"]: "1"}
    rejected_path = tmp_path / f"t1-s3-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"t1-s3-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5000-S3",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1_schedule3_scope_rejects_manifest_drift(tmp_path, language):
    suffix = "25e" if language == "en" else "25f"
    pdf = SOURCES / f"5000-s3-fill-{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["semantic_field_count"] -= 1
    with pytest.raises(ValueError, match="semantic_field_count mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t1-s3-bad-scope-{language}.sqlite")
