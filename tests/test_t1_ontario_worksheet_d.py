"""ON428 worksheet output mapping and two-digit destination transfer."""

import hashlib
import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t1-ontario"
OUTPUT_PATHS = {
    "58080": "form1.Page1.Line58080.Line7.Amount",
    "58185": "form1.Page1.Line58185.Line6.Amount",
    "58440": "form1.Page1.Line58440.Line7.Amount",
    "58729": "form1.Page2.Line58729.Line4.Amount",
    "61520": "form1.Page2.Line61520.Line3.Amount",
    "72": "form1.Page3.Line72.Line9.Amount",
}


def _ingest(database, stem):
    pdf = SOURCES / f"{stem}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    result = ingest_pdf(pdf, manifest, database)
    return pdf, manifest, result


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_outputs_and_line72_package_transfer(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-{language}.sqlite"
    return_pdf, return_manifest, _ = _ingest(database, f"5006-r-fill-25{suffix}")
    on428_pdf, on428_manifest, _ = _ingest(database, f"5006-c-fill-25{suffix}")
    worksheet_pdf, worksheet_manifest, result = _ingest(database, f"5006-d-fill-25{suffix}")

    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        3, 171, 80, 84,
    )
    assert result["read_ready"] is True and result["fill_ready"] is True
    worksheet = describe_form(database, "5006-D", language, worksheet_manifest["edition"])
    assert worksheet["localization"]["title"] == worksheet_manifest["title"]
    assert worksheet["localization"]["purpose"] == worksheet_manifest["purpose"]
    artifact = worksheet["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    output_fields = {
        field["printed_identifier"]: field for field in worksheet["semantic_fields"]
        if field["printed_identifier"] in OUTPUT_PATHS and field["value_type"] == "decimal"
    }
    assert set(output_fields) == set(OUTPUT_PATHS)
    references = {
        (reference["source_identifier"], reference["target_identifier"])
        for reference in artifact["field_references"]
        if reference["target_form_id"] == "5006-C" and reference["relationship"] == "writes_to"
    }
    assert {(line, line) for line in OUTPUT_PATHS} <= references
    for line, field in output_fields.items():
        assert field["identifier_kind"] == "line"
        assert field["source_template_path"] == OUTPUT_PATHS[line]
        assert field["binding_status"] == "candidate_acroform_only"
        assert field["widgets"] and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
    line72 = output_fields["72"]
    blank = read_form(
        worksheet_pdf, database, "5006-D", worksheet_manifest["edition"], language,
        [line72["field_id"]],
    )
    assert blank["fields"][0]["value_status"] == "blank"
    completed_worksheet = tmp_path / f"completed-worksheet-{language}.pdf"
    fill_form(
        worksheet_pdf, {line72["field_id"]: "250.00"}, completed_worksheet,
        database, "5006-D", worksheet_manifest["edition"], language,
    )

    return_contract = describe_form(database, "5006-R", language, return_manifest["edition"])
    return_line = next(
        field for field in return_contract["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "10100"
    )
    on428 = describe_form(database, "5006-C", language, on428_manifest["edition"])
    destination_line72 = next(
        field for field in on428["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "72"
    )
    on428_58080 = next(
        field for field in on428["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "58080"
    )
    return_output = tmp_path / f"return-{language}.pdf"
    on428_output = tmp_path / f"on428-{language}.pdf"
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
            "document_id": "completed-ontario-on428-worksheet",
            "form_id": "5006-D",
            "edition_id": worksheet_manifest["edition"],
            "language": language,
            "template": str(completed_worksheet),
            "field_ids": [line72["field_id"]],
        }],
        "transfers": [{
            "source_document_id": "completed-ontario-on428-worksheet",
            "source_field_id": line72["field_id"],
            "target_form_id": "5006-C",
            "target_field_id": destination_line72["field_id"],
        }],
        "schedule_outputs": [{
            "form_id": "5006-C",
            "edition_id": on428_manifest["edition"],
            "artifact_sha256": on428_manifest["sha256"],
            "language": language,
            "template": str(on428_pdf),
            "output": str(on428_output),
            "values": {on428_58080["field_id"]: "100.00"},
        }],
    })

    assert report["transfers"][0]["status"] == "copied"
    assert report["transfers"][0]["value"] == "250.00"
    assert report["source_documents"][0]["readback"] == {line72["field_id"]: "250.00"}
    assert report["generated_documents"][0]["readback"] == {return_line["field_id"]: "40000.00"}
    assert report["generated_documents"][1]["readback"] == {
        on428_58080["field_id"]: "100.00",
        destination_line72["field_id"]: "250.00",
    }


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_age_amount_cells_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-age-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58080_step")
    ]
    assert len(fields) == 6
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(readonly) == 2 and len(writable) == 4
    assert all(field["value_type"] == "decimal" for field in fields)
    assert all(field["description"] and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 6
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    before = {field["field_id"]: field["value"] for field in blank["fields"]}
    values = {field["field_id"]: f"{index + 1}50.25" for index, field in enumerate(writable)}
    output = tmp_path / f"ontario-d-age-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    observed = {field["field_id"]: field["value"] for field in after["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(observed[field["field_id"]] == before[field["field_id"]] for field in readonly)
    with pytest.raises(ValueError, match="read-only"):
        fill_form(worksheet_pdf, {readonly[0]["field_id"]: "1.00"}, output,
                  database, "5006-D", manifest["edition"], language)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_dependant_table_roundtrips_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-dependants-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58185_dependant")
    ]
    assert len(fields) == 15
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(readonly) == 3 and len(writable) == 12
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 15
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    before = {field["field_id"]: field["value"] for field in blank["fields"]}
    values = {field["field_id"]: f"{index + 1}25.75" for index, field in enumerate(writable)}
    output = tmp_path / f"ontario-d-dependants-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    observed = {field["field_id"]: field["value"] for field in after["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(observed[field["field_id"]] == before[field["field_id"]] for field in readonly)
    with pytest.raises(ValueError, match="read-only"):
        fill_form(worksheet_pdf, {readonly[0]["field_id"]: "1.00"}, output,
                  database, "5006-D", manifest["edition"], language)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_dependant_care_lines_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-dependant-care-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58480_line")
    ]
    assert len(fields) == 14
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(readonly) == 3 and len(writable) == 11
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 14
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    before = {field["field_id"]: field["value"] for field in blank["fields"]}
    values = {field["field_id"]: f"{index + 1}45.50" for index, field in enumerate(writable)}
    output = tmp_path / f"ontario-d-dependant-care-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    observed = {field["field_id"]: field["value"] for field in after["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(observed[field["field_id"]] == before[field["field_id"]] for field in readonly)
    with pytest.raises(ValueError, match="read-only"):
        fill_form(worksheet_pdf, {readonly[0]["field_id"]: "1.00"}, output,
                  database, "5006-D", manifest["edition"], language)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_childcare_expense_lines_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-childcare-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58440_line")
    ]
    assert len(fields) == 8
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(readonly) == 3 and len(writable) == 5
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 8
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    before = {field["field_id"]: field["value"] for field in blank["fields"]}
    values = {field["field_id"]: f"{index + 1}35.75" for index, field in enumerate(writable)}
    output = tmp_path / f"ontario-d-childcare-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    observed = {field["field_id"]: field["value"] for field in after["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(observed[field["field_id"]] == before[field["field_id"]] for field in readonly)
    with pytest.raises(ValueError, match="read-only"):
        fill_form(worksheet_pdf, {readonly[0]["field_id"]: "1.00"}, output,
                  database, "5006-D", manifest["edition"], language)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_medical_dependant_table_roundtrips_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-medical-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line58729_dependant")
    ]
    assert len(fields) == 9
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 9
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    values = {field["field_id"]: f"{index + 1}85.25" for index, field in enumerate(fields)}
    output = tmp_path / f"ontario-d-medical-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert {field["field_id"]: field["value"] for field in after["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_surtax_credit_fields_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-surtax-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line61520_")
    ]
    assert len(fields) == 5
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 5
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    values = {field["field_id"]: f"{index + 1}20.00" for index, field in enumerate(fields)}
    output = tmp_path / f"ontario-d-surtax-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert {field["field_id"]: field["value"] for field in after["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_additional_tax_fields_roundtrip_bilingually(tmp_path, language, suffix):
    database = tmp_path / f"ontario-d-additional-tax-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field_key"
        and field["printed_identifier"].startswith("on428_line72_")
    ]
    assert len(fields) == 13
    assert all(field["value_type"] == "decimal" and field["description"]
               and len(field["widgets"]) == 1
               and field["widgets"][0]["x0"] < field["widgets"][0]["x1"]
               for field in fields)
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 13
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    values = {field["field_id"]: f"{index + 1}10.50" for index, field in enumerate(fields)}
    output = tmp_path / f"ontario-d-additional-tax-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert {field["field_id"]: field["value"] for field in after["fields"]} == values


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_ontario_worksheet_d_all_catalogued_tax_fields_roundtrip_bilingually(
    tmp_path, language, suffix
):
    database = tmp_path / f"ontario-d-full-tax-fields-{language}.sqlite"
    worksheet_pdf, manifest, _ = _ingest(database, f"5006-d-fill-25{suffix}")
    contract = describe_form(database, "5006-D", language, manifest["edition"])
    fields = contract["semantic_fields"]
    assert len(fields) == 77
    assert len({field["field_id"] for field in fields}) == 77
    assert sum(len(field["widgets"]) for field in fields) == 77
    coverage = contract["artifacts"][0]["coverage"]["counts"]
    assert coverage["unclassified_widgets"] == 0
    assert coverage["normalized_widgets"] == 77
    readonly = [field for field in fields if field["access"] == "readOnly"]
    writable = [field for field in fields if field["access"] != "readOnly"]
    assert len(readonly) == 12 and len(writable) == 65
    blank = read_form(worksheet_pdf, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    assert len(blank["fields"]) == 77
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])
    before = {field["field_id"]: field["value"] for field in blank["fields"]}
    values = {
        field["field_id"]: (
            "12.50" if field["value_type"] == "percentage" else f"{index + 1}.25"
        )
        for index, field in enumerate(writable)
    }
    output = tmp_path / f"ontario-d-full-tax-fields-{language}-filled.pdf"
    result = fill_form(worksheet_pdf, values, output, database, "5006-D", manifest["edition"], language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values
    after = read_form(output, database, "5006-D", manifest["edition"], language,
                      [field["field_id"] for field in fields])
    observed = {field["field_id"]: field["value"] for field in after["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(observed[field["field_id"]] == before[field["field_id"]] for field in readonly)
