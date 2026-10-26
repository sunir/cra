"""Bilingual ON479 worksheet result transfer to Ontario Credits."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"


def _ingest(database, stem):
    pdf = SOURCES / f"{stem}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d1_complete_scoped_contract_through_cli(
    tmp_path, language, suffix,
):
    pdf = SOURCES / f"5006-d1-fill-25{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"ontario-d1-scoped-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    assert json.loads(ingest.stdout)["read_ready"] is True
    described = cli("describe", "--form", "5006-D1", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    stylesheet_fields = [
        item for item in coverage["unresolved_xfa_fields"]
        if item["template_path"].startswith("form1.designer__stylesheet.")
    ]
    assert all(item["status"] == "internal_layout_metadata" for item in stylesheet_fields)
    assert len(stylesheet_fields) == (5 if language == "fr" else 0)
    fields = contract["semantic_fields"]
    assert len(fields) == 38
    writable = [field for field in fields if field["access"] != "readOnly"]
    readonly = [field for field in fields if field["access"] == "readOnly"]
    assert (len(writable), len(readonly)) == (25, 13)
    assert all(len(field["widgets"]) == 1 for field in fields)
    assert all(
        field["widgets"][0]["canonical_x1"] > field["widgets"][0]["canonical_x0"]
        and field["widgets"][0]["canonical_y1"] > field["widgets"][0]["canonical_y0"]
        for field in fields
    )
    chart = [field for field in fields if field["identifier_kind"] == "line_column"]
    assert len(chart) == 21
    assert {field["printed_identifier"] for field in chart} == {
        f"16-C{column}-L{row}" for column in range(1, 4) for row in range(1, 8)
    }
    assert {field["value_type"] for field in chart} == {"decimal", "percentage"}
    assert all(field["description"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(schema).validate(blank_result)
    blank_by_id = {field["field_id"]: field for field in blank_result["fields"]}
    values = {
        field["field_id"]: ("0.00" if index % 2 == 0 else "123.45")
        for index, field in enumerate(writable)
    }
    values_path = tmp_path / f"ontario-d1-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"ontario-d1-filled-{language}.pdf"
    fill = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
               "--form", "5006-D1", "--edition", manifest["edition"],
               "--language", language, "--database", database)
    assert fill.returncode == 0, fill.stderr
    assert json.loads(fill.stdout)["readback"] == values
    populated = cli("read", "--pdf", output, "--database", database)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(schema).validate(populated_result)
    populated_by_id = {field["field_id"]: field for field in populated_result["fields"]}
    assert {key: populated_by_id[key]["value"] for key in values} == values
    assert all(
        populated_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
        for field in readonly
    )

    readonly_values_path = tmp_path / f"ontario-d1-readonly-values-{language}.json"
    readonly_values_path.write_text(json.dumps({readonly[0]["field_id"]: "0.00"}))
    rejected = cli(
        "fill", "--template", pdf, "--values", readonly_values_path,
        "--output", tmp_path / f"ontario-d1-rejected-{language}.pdf",
        "--form", "5006-D1", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert rejected.returncode != 0
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"


@pytest.mark.parametrize("scope_key", ["semantic_field_count", "excluded_xfa_paths"])
def test_ontario_worksheet_d1_capability_scope_rejects_drift(tmp_path, scope_key):
    pdf = SOURCES / "5006-d1-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if scope_key == "excluded_xfa_paths":
        manifest["capability_scope"][scope_key] = list(
            manifest["capability_scope"][scope_key]
        ) + ["form1.Page1.UnexpectedControl"]
    else:
        manifest["capability_scope"][scope_key] += 1
    with pytest.raises(ValueError, match="5006-D1"):
        ingest_pdf(pdf, manifest, tmp_path / f"d1-scope-drift-{scope_key}.sqlite")


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d1_childcare_amount_transfers_to_on479(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d1-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    # The destination form is ingested first so the worksheet's line-20 alias
    # can be checked against ON479's localized printed-line crosswalk.
    on479_pdf, on479_manifest, _ = _ingest(database, f"5006-tc-fill-25{suffix}")
    worksheet_pdf, worksheet_manifest, result = _ingest(database, f"5006-d1-fill-25{suffix}")

    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        1, 85, 40, 42 if language == "en" else 47,
    )
    worksheet = describe_form(database, "5006-D1", language, worksheet_manifest["edition"])
    assert worksheet["localization"]["title"] == worksheet_manifest["title"]
    assert worksheet["localization"]["purpose"] == worksheet_manifest["purpose"]
    assert worksheet["artifacts"][0]["read_status"] == "supported"
    assert worksheet["artifacts"][0]["fill_status"] == "supported"
    result_field = next(
        field for field in worksheet["semantic_fields"]
        if field["printed_identifier"] == "20.13" and field["identifier_kind"] == "line"
    )
    assert result_field["value_type"] == "decimal"
    assert result_field["binding_status"] == "candidate_acroform_only"
    assert result_field["widgets"] and result_field["widgets"][0]["x0"] < result_field["widgets"][0]["x1"]
    assert "line 20" in result_field["description"].lower() or "ligne 20" in result_field["description"].lower()
    references = [
        reference for artifact in worksheet["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "20.13"
        and reference["target_form_id"] == "5006-TC"
        and reference["target_identifier"] == "63300"
        and reference["relationship"] == "writes_to"
    ]
    assert len(references) == 1
    assert "63300" in references[0]["evidence_text"]

    completed_worksheet = tmp_path / f"completed-worksheet-{language}.pdf"
    fill_form(
        worksheet_pdf, {result_field["field_id"]: "250.00"}, completed_worksheet,
        database, "5006-D1", worksheet_manifest["edition"], language,
    )
    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_line = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    destination = describe_form(database, "5006-TC", language, on479_manifest["edition"])
    on479_63300 = next(
        field for field in destination["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "63300"
    )
    on479_63110 = next(
        field for field in destination["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "63110"
    )
    return_output = tmp_path / f"return-{language}.pdf"
    on479_output = tmp_path / f"on479-{language}.pdf"
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    report = fill_package(database, {
        "form_id": "5006-R",
        "edition_id": return_manifest["edition"],
        "language": language,
        "template": str(return_pdf),
        "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {return_line["field_id"]: "40000.00"},
        "supporting_documents": [{
            "document_id": "completed-ontario-on479-worksheet",
            "form_id": "5006-D1",
            "edition_id": worksheet_manifest["edition"],
            "language": language,
            "template": str(completed_worksheet),
            "field_ids": [result_field["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-on479-worksheet",
            "source_field_id": result_field["field_id"],
            "target_form_id": "5006-TC",
            "target_field_id": on479_63300["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-TC",
            "edition_id": on479_manifest["edition"],
            "artifact_sha256": on479_manifest["sha256"],
            "language": language,
            "template": str(on479_pdf),
            "output": str(on479_output),
            "values": {on479_63110["field_id"]: "100.00"},
        }],
    })

    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == "250.00"
    assert report["source_documents"][0]["readback"] == {result_field["field_id"]: "250.00"}
    assert report["generated_documents"][0]["readback"] == {return_line["field_id"]: "40000.00"}
    assert report["generated_documents"][1]["readback"] == {
        on479_63110["field_id"]: "100.00",
        on479_63300["field_id"]: "250.00",
    }
