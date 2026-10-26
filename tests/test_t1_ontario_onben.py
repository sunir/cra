"""ON-BEN repeated payment rows retain bilingual semantics and roundtrip."""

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


def _ingest(database, language, suffix):
    pdf = SOURCES / f"5006-tg-fill-25{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_onben_metadata_repeated_rows_and_standalone_roundtrip(tmp_path, language, suffix):
    database = tmp_path / f"onben-{language}.sqlite"
    pdf, manifest, result = _ingest(database, language, suffix)
    assert manifest["edition"] == "5006-TG-2025-Ontario-2026-application"
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        2, 68, 37, 40,
    )
    contract = describe_form(database, "5006-TG", language, manifest["edition"])
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 35

    cells = {
        field["printed_identifier"]: field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "table_cell"
    }
    assert len(cells) == 24
    expected_types = {1: "text", 2: "text", 3: "integer", 4: "decimal", 5: "boolean", 6: "text"}
    for row in range(1, 5):
        for column, value_type in expected_types.items():
            field = cells[f"{row}.{column}"]
            assert field["value_type"] == value_type
            assert field["binding_status"] in {"candidate", "candidate_acroform_only"}
            assert field["widgets"] and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
    months = cells["1.3"]
    assert months["value_type"] == "integer"
    assert months["binding_status"] == "candidate_acroform_only"
    spouse_address = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field" and field["printed_identifier"] == "spouse_address"
    )
    assert spouse_address["value_type"] == "text" and spouse_address["widgets"]

    row_one = {f"1.{column}": cells[f"1.{column}"] for column in range(1, 7)}
    values = {
        row_one["1.1"]["field_id"]: "14 Main Street",
        row_one["1.2"]["field_id"]: "K1A 0B1",
        row_one["1.3"]["field_id"]: "12",
        row_one["1.4"]["field_id"]: "3600.00",
        row_one["1.5"]["field_id"]: True,
        row_one["1.6"]["field_id"]: "Example Landlord",
        spouse_address["field_id"]: "20 Second Street",
    }
    failed_output = tmp_path / f"invalid-onben-{language}.pdf"
    with pytest.raises(ValueError, match="requires a non-negative integer string"):
        fill_form(
            pdf, {**values, row_one["1.3"]["field_id"]: "1."}, failed_output,
            database, "5006-TG", manifest["edition"], language,
        )
    assert not failed_output.exists()

    output = tmp_path / f"filled-onben-{language}.pdf"
    fill_form(pdf, values, output, database, "5006-TG", manifest["edition"], language)
    readback = read_form(
        output, database, "5006-TG", manifest["edition"], language,
        [*values.keys()],
    )
    actual = {field["field_id"]: field["value"] for field in readback["fields"]}
    assert actual == values
    assert all(field["value_status"] == "present" for field in readback["fields"])


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_onben_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    from jsonschema import Draft202012Validator

    pdf = SOURCES / f"5006-tg-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"onben-cli-{language}.sqlite"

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

    described = cli("describe", "--form", "5006-TG", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    assert len(fields) == 35
    assert all(field["access"] != "readOnly" for field in fields)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 35
    assert coverage["unmapped_widgets"] == 2
    assert coverage["unclassified_widgets"] == 0
    assert coverage["unresolved_xfa_fields"] == 5

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert len(blank_report["fields"]) == 35
    assert len(blank_report["excluded_controls"]) == 5
    assert all(field["evidence"] for field in blank_report["fields"])

    values = {}
    for field in fields:
        key = field["field_id"]
        identifier = field["printed_identifier"]
        kind = field["value_type"]
        if kind == "boolean":
            value = True
        elif kind == "integer":
            value = "12"
        elif kind == "decimal":
            value = "1234.56"
        elif identifier.endswith(".2"):
            value = "K1A 0B1"
        else:
            value = "Example value"
        values[key] = value

    values_path = tmp_path / f"onben-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"onben-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "5006-TG", "--edition", manifest["edition"],
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output, "--database", database)
    assert read.returncode == 0, read.stderr
    report = json.loads(read.stdout)
    Draft202012Validator(schema).validate(report)
    assert report["issues"] == []
    assert {field["field_id"]: field["value"] for field in report["fields"]} == values


@pytest.mark.parametrize("invalid_scope", ["field_count", "excluded_path"])
def test_onben_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "5006-tg-fill-25e.pdf"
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
        ingest_pdf(pdf, manifest, tmp_path / f"bad-onben-{invalid_scope}.sqlite")
