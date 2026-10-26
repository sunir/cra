"""Bilingual T1 Ontario schedule ingestion and selected decimal roundtrip."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def test_5006c_line_12_decimal_roundtrips_with_bilingual_provenance_and_geometry(tmp_path):
    expected_counts = {
        "en": (313, 158, 163),
        "fr": (310, 158, 163),
    }
    expected_descriptions = {
        "en": (
            "Line 12. Spouse or common-law partner amount. Your spouse's or common-law "
            "partner's net income from line 23600 of their return."
        ),
        "fr": (
            "Ligne 12. Montant pour époux ou conjoint de fait. Revenue net de votre époux "
            "ou conjoint de fait selon la ligne 23600 de sa déclaration."
        ),
    }
    expected_boxes = {
        "en": [393.001, 351.717, 462.002, 374.998],
        "fr": [393.001, 342.72, 462.002, 366.001],
    }

    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
        database = tmp_path / f"5006-c-{language}.sqlite"
        result = ingest_pdf(pdf, manifest, database)
        assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == expected_counts[language]
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "5006-C", language, manifest["edition"])
        assert contract["localization"]["title"] == manifest["title"]
        assert contract["localization"]["purpose"] == manifest["purpose"]
        assert contract["artifacts"][0]["read_status"] == "supported"
        assert contract["artifacts"][0]["fill_status"] == "supported"
        localization_sources = {
            item["metadata_key"]: item for item in contract["localization_sources"]
        }
        for source in manifest["localization_sources"]:
            stored = localization_sources[source["metadata_key"]]
            assert stored["source_url"] == source["source_url"]
            assert stored["source_sha256"] == source["source_sha256"]
            assert stored["source_text"] == source["source_text"]

        field = next(
            item for item in contract["semantic_fields"]
            if item["printed_identifier"] == "12"
        )
        assert field["value_type"] == "decimal"
        assert field["description"] == expected_descriptions[language]
        assert field["binding_status"] == "candidate_acroform_only"
        blank = read_form(pdf, database, "5006-C", manifest["edition"], language, [field["field_id"]])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"

        output = tmp_path / f"5006-c-{language}-line12.pdf"
        filled = fill_form(
            pdf, {field["field_id"]: "1234.56"}, output, database,
            "5006-C", manifest["edition"], language,
        )
        assert filled["status"] == "written_with_readback"
        assert filled["readback"][field["field_id"]] == "1234.56"
        readback = read_form(output, database, "5006-C", manifest["edition"], language, [field["field_id"]])
        assert readback["fields"][0]["value"] == "1234.56"
        assert readback["fields"][0]["value_status"] == "present"
        assert readback["fields"][0]["evidence"][0]["bbox"] == expected_boxes[language]


def test_5006c_tax_bracket_chart_roundtrips_all_bilingual_occurrences(tmp_path):
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"5006-c-chart-{language}.sqlite"
        result = ingest_pdf(pdf, manifest, database)
        assert result["read_ready"] is True and result["fill_ready"] is True

        contract = describe_form(database, "5006-C", language, manifest["edition"])
        chart = sorted(
            (field for field in contract["semantic_fields"]
             if field["identifier_kind"] == "line"
             and field["source_template_path"].startswith(
                 "form1.Page1.Chart.Column" if language == "en" else "form1.Page1.Table.Column"
             )
             and field["printed_identifier"] in {str(line) for line in range(2, 9)}),
            key=lambda field: (int(field["printed_identifier"]), field["occurrence"]),
        )
        assert len(chart) == 35
        for line in range(2, 9):
            repeated = [field for field in chart if field["printed_identifier"] == str(line)]
            assert [field["occurrence"] for field in repeated] == list(range(5))
            assert all(field["value_type"] == ("percentage" if line == 5 else "decimal")
                       for field in repeated)
            assert all(field["description"] and field["source_template_path"] for field in repeated)
            assert all(len(field["widgets"]) == 1 and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
                       for field in repeated)

        calculated = [field for field in chart if field["printed_identifier"] in {"3", "5", "7"}]
        writable = [field for field in chart if field["printed_identifier"] not in {"3", "5", "7"}]
        assert len(calculated) == 15 and len(writable) == 20
        assert all(field["access"] == "readOnly"
                   and field["binding_status"] == "candidate_read_only_calculated"
                   for field in calculated)

        blank = read_form(pdf, database, "5006-C", manifest["edition"], language,
                          [field["field_id"] for field in chart])
        assert len(blank["fields"]) == 35
        assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
        blank_by_id = {field["field_id"]: field for field in blank["fields"]}
        values = {field["field_id"]: f"{field['occurrence'] + 1}234.56" for field in writable}
        output = tmp_path / f"5006-c-chart-{language}-filled.pdf"
        filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values
        observed = read_form(output, database, "5006-C", manifest["edition"], language,
                             [field["field_id"] for field in chart])
        by_id = {field["field_id"]: field for field in observed["fields"]}
        assert {field_id: by_id[field_id]["value"] for field_id in values} == values
        assert all(by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
                   for field in calculated)
        with pytest.raises(ValueError, match="read-only"):
            fill_form(pdf, {calculated[0]["field_id"]: "1.00"}, output,
                      database, "5006-C", manifest["edition"], language)


def test_5006c_health_premium_cells_roundtrip_with_bilingual_keys_and_geometry(tmp_path):
    expected_rows = {2: 3, 4: 4, 6: 4, 8: 4, 10: 4}
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"5006-c-health-premium-{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, "5006-C", language, manifest["edition"])
        fields = sorted(
            (field for field in contract["semantic_fields"]
             if field["identifier_kind"] == "field_key"
             and field["printed_identifier"].startswith("on_health_premium_line")),
            key=lambda field: field["printed_identifier"],
        )
        assert len(fields) == 19
        for row, count in expected_rows.items():
            row_fields = [field for field in fields
                          if field["printed_identifier"].startswith(f"on_health_premium_line{row}_")]
            assert len(row_fields) == count
        assert all(field["value_type"] == "decimal"
                   and field["binding_status"] == "candidate_acroform_only"
                   and field["description"] and field["source_template_path"]
                   and len(field["widgets"]) == 1
                   and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
                   for field in fields)

        blank = read_form(pdf, database, "5006-C", manifest["edition"], language,
                          [field["field_id"] for field in fields])
        assert len(blank["fields"]) == 19
        assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
        values = {field["field_id"]: f"{index + 1}.25" for index, field in enumerate(fields)}
        output = tmp_path / f"5006-c-health-premium-{language}-filled.pdf"
        filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values
        observed = read_form(output, database, "5006-C", manifest["edition"], language,
                             [field["field_id"] for field in fields])
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values


def test_5006c_page3_repeated_lines_roundtrip_with_localized_occurrences(tmp_path):
    expected_occurrences = {"65": 3, "68": 2, "77": 2, "80": 2}
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"5006-c-page3-{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, "5006-C", language, manifest["edition"])
        fields = [
            field for field in contract["semantic_fields"]
            if field["identifier_kind"] == "line"
            and field["printed_identifier"] in expected_occurrences
            and field["source_template_path"] in {
                "form1.Page3.Line66.Amount1", "form1.Page3.Line67.Amount1",
                "form1.Page3.ON-Surtax.Line65.Amount", "form1.Page3.Line68.Amount1",
                "form1.Page3.Line68.Amount2", "form1.Page3.Line77.Amount",
                "form1.Page3.Line78.Amount1", "form1.Page3.Line80.Amount1",
                "form1.Page3.Line80.Amount2",
            }
        ]
        assert len(fields) == 9
        for identifier, count in expected_occurrences.items():
            repeated = sorted((field for field in fields
                               if field["printed_identifier"] == identifier),
                              key=lambda field: field["occurrence"])
            assert len(repeated) == count
            assert [field["occurrence"] for field in repeated] == list(range(count))
            assert all(field["value_type"] == "decimal" for field in repeated)
        assert all(field["description"] and len(field["widgets"]) == 1
                   and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
                   for field in fields)

        blank = read_form(pdf, database, "5006-C", manifest["edition"], language,
                          [field["field_id"] for field in fields])
        assert len(blank["fields"]) == 9
        assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
        values = {field["field_id"]: f"{index + 1}25.50" for index, field in enumerate(fields)}
        output = tmp_path / f"5006-c-page3-{language}-filled.pdf"
        filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values
        observed = read_form(output, database, "5006-C", manifest["edition"], language,
                             [field["field_id"] for field in fields])
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_5006_s11_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Read and roundtrip every Ontario Schedule 11 tax field via the public CLI."""
    from jsonschema import Draft202012Validator

    pdf = SOURCES / f"5006-s11-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"5006-s11-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    assert json.loads(ingested.stdout)["read_ready"]
    assert json.loads(ingested.stdout)["fill_ready"]
    described = cli("describe", "--form", "5006-S11", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 9
    assert all(field["value_type"] == "decimal" and field["description"] for field in fields)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 9 and blank["issues"] == []
    assert {item["reason"] for item in blank["excluded_controls"]} == {
        "action_button_not_tax_data",
        "page_metadata_not_tax_data",
    }
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    values = {field["field_id"]: f"{index + 101}.25" for index, field in enumerate(fields)}
    values_path = tmp_path / f"5006-s11-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"5006-s11-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5006-S11", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    populated_run = cli("read", "--pdf", output, "--database", database)
    assert populated_run.returncode == 0, populated_run.stderr
    populated = json.loads(populated_run.stdout)
    validator.validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_5006_s11_capability_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-s11-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        message = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        message = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=message):
        ingest_pdf(pdf, manifest, tmp_path / f"5006-s11-drift-{invalid_scope}.sqlite")


def test_5006c_remaining_fields_roundtrip_and_protect_readonly_amount(tmp_path):
    for language, suffix in (("en", "25e"), ("fr", "25f")):
        pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"5006-c-remaining-{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, "5006-C", language, manifest["edition"])
        source_paths = {
            "form1.Page1.Line1.Amount",
            "form1.Page1.Part_B.Eligible-Dependant.Line14.Amount"
            if language == "en" else "form1.Page1.Eligible-Dependant.Line14.Amount",
            "form1.Page1.Part_B.Line24.Amount1" if language == "en" else "form1.Page1.Line24.Amount1",
            "form1.Page1.Part_B.Line24.Amount2" if language == "en" else "form1.Page1.Line24.Amount2",
            "form1.Page1.Part_B.Spouse-Amount.Line13.Amount2"
            if language == "en" else "form1.Page1.Spouse-Commun-Law.Line13.Amount2",
            "form1.Page2.Donations.Line47.Amount1" if language == "en" else "form1.Page2.Line47.Amount1",
            "form1.Page2.Donations.Line48.Amount1" if language == "en" else "form1.Page2.Line48.Amount1",
            "form1.Page4.Line89.Amount",
            "form1.Page4.ON_Health_Prenium-worksheet.ON_Health_Prenium_Sub.Line1.Amount"
            if language == "en" else "form1.Page4.ON_HealthPrenium.Line1.Amount",
        }
        fields = [field for field in contract["semantic_fields"]
                  if field["source_template_path"] in source_paths]
        assert len(fields) == 9
        readonly = next(field for field in fields if field["printed_identifier"] == "14")
        assert readonly["access"] == "readOnly"
        assert readonly["binding_status"] == "candidate_read_only_calculated"
        assert all(field["value_type"] == "decimal" and len(field["widgets"]) == 1
                   and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
                   for field in fields)
        blank = read_form(pdf, database, "5006-C", manifest["edition"], language,
                          [field["field_id"] for field in fields])
        assert len(blank["fields"]) == 9
        assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
        blank_values = {field["field_id"]: field["value"] for field in blank["fields"]}
        writable = [field for field in fields if field["field_id"] != readonly["field_id"]]
        values = {field["field_id"]: f"{index + 1}75.25" for index, field in enumerate(writable)}
        output = tmp_path / f"5006-c-remaining-{language}-filled.pdf"
        filled = fill_form(pdf, values, output, database, "5006-C", manifest["edition"], language)
        assert filled["readback"] == values
        observed = read_form(output, database, "5006-C", manifest["edition"], language,
                             [field["field_id"] for field in fields])
        observed_values = {field["field_id"]: field["value"] for field in observed["fields"]}
        assert {field_id: observed_values[field_id] for field_id in values} == values
        assert observed_values[readonly["field_id"]] == blank_values[readonly["field_id"]]
        with pytest.raises(ValueError, match="read-only"):
            fill_form(pdf, {readonly["field_id"]: "1.00"}, output, database,
                      "5006-C", manifest["edition"], language)


@pytest.mark.parametrize(("language", "suffix"), [("en", "25e"), ("fr", "25f")])
def test_5006c_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    """Run the complete 5006-C read/fill contract through the public CLI."""
    from jsonschema import Draft202012Validator

    pdf = SOURCES / f"5006-c-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"5006-c-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] and ingest_report["fill_ready"]
    described = cli("describe", "--form", "5006-C", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 154
    read_only_binding_statuses = {
        "candidate_read_only_instruction", "candidate_read_only_calculated",
        "candidate_read_only_static",
    }
    writable = [field for field in fields if field["access"] != "readOnly"
                and field["binding_status"] not in read_only_binding_statuses]
    readonly = [field for field in fields if field["access"] == "readOnly"
                or field["binding_status"] in read_only_binding_statuses]
    assert len(writable) == 134 and len(readonly) == 20
    assert all(field["value_type"] == "decimal" for field in writable)

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 154
    assert blank_report["issues"] == []

    values = {field["field_id"]: "1234.56" for field in writable}
    values_path = tmp_path / f"5006-c-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"5006-c-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "5006-C", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    observed = {field["field_id"]: field["value"] for field in read_report["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    blank_values = {field["field_id"]: field["value"] for field in blank_report["fields"]}
    assert all(observed[field["field_id"]] == blank_values[field["field_id"]]
               for field in readonly)

    calculated = next(field for field in readonly
                      if field["binding_status"] == "candidate_read_only_calculated")
    rejected_values = {calculated["field_id"]: "1.00"}
    rejected_path = tmp_path / f"5006-c-readonly-{language}.json"
    rejected_path.write_text(json.dumps(rejected_values), encoding="utf-8")
    rejected_output = tmp_path / f"5006-c-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path,
                   "--output", rejected_output, "--form", "5006-C",
                   "--edition", manifest["edition"], "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_5006c_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-c-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    scope = dict(manifest["capability_scope"])
    if invalid_scope == "field_count":
        scope["semantic_field_count"] -= 1
        error = "semantic_field_count mismatch"
    else:
        scope["excluded_xfa_paths"] = scope["excluded_xfa_paths"][:-1]
        error = "unclassified or out-of-scope controls"
    manifest["capability_scope"] = scope
    with pytest.raises(ValueError, match=error):
        ingest_pdf(pdf, manifest, tmp_path / f"5006-c-bad-scope-{invalid_scope}.sqlite")
