"""T4RSP supporting-input readback in a bilingual T1 package."""

import hashlib
import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import ingest_guide_html
from cra_forms.ingest import ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    return pdf, manifest, ingest_pdf(pdf, manifest, database)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4rsp_selected_boxes_are_read_into_t1_package_without_implicit_aggregation(tmp_path, language, suffix):
    database = tmp_path / f"t4rsp-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
    slip, slip_manifest, result = _ingest(database, f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf")
    assert slip_manifest["role"] == "supporting_input"
    assert hashlib.sha256(slip.read_bytes()).hexdigest() == slip_manifest["sha256"]
    assert (result["field_count"], result["widget_count"], result["xfa_field_count"]) == (161, 81, 81)
    assert result["read_ready"] is True and result["fill_ready"] is True

    slip_contract = describe_form(database, "T4RSP", language, slip_manifest["edition"])
    assert slip_contract["localization"]["title"] == slip_manifest["title"]
    assert slip_contract["localization"]["purpose"] == slip_manifest["purpose"]
    assert slip_contract["artifacts"][0]["read_status"] == "supported"
    assert slip_contract["artifacts"][0]["fill_status"] == "supported"
    assert len(slip_contract["semantic_fields"]) == 24

    source_fields = {
        field["printed_identifier"]: field
        for field in slip_contract["semantic_fields"]
        if field["identifier_kind"] == "box"
    }
    assert set(source_fields) == {
        "12", "14", "16", "18", "20", "22", "25", "26", "27", "28",
        "24", "30", "34", "35", "36", "37", "40", "60", "61",
    }
    expected_types = {box: "decimal" for box in source_fields}
    expected_types.update({"12": "identifier", "36": "identifier", "61": "identifier"})
    expected_types.update({"14": "text", "60": "text"})
    expected_types["24"] = "enum"
    source_values = {}
    for index, (printed, field) in enumerate(source_fields.items()):
        field_id = field["field_id"]
        assert field["value_type"] == expected_types[printed]
        assert field["binding_status"] == "candidate"
        assert field["description"]
        assert field["widgets"]
        assert all(
            widget["x1"] > widget["x0"] and widget["y1"] > widget["y0"]
            for widget in field["widgets"]
        )
        blank = read_form(slip, database, "T4RSP", slip_manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value_status"] == "blank"
        if expected_types[printed] == "enum":
            assert [option["option_label"] for option in field["options"]] == (
                ["Yes", "No"] if language == "en" else ["Oui", "Non"]
            )
            assert [option["option_value"] for option in field["options"]] == ["1", "2"]
            value = "1"
        elif expected_types[printed] == "decimal":
            value = f"{index + 100}.50"
        elif printed == "12":
            value = "012345678"
        elif printed == "36":
            value = "087654321"
        elif printed == "61":
            value = "123456789AB1234"
        elif printed == "14":
            value = "Contract001"
        elif printed == "60":
            value = "Example RRSP Issuer"
        source_values[field_id] = value

    identity_values = {
        "recipient_first_name": "Ada",
        "recipient_initial": "L",
        "recipient_last_name": "Lovelace",
        "recipient_address": "12 Analytical Engine Way",
        "tax_year": "2026",
    }
    identity_fields = {
        field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
        for field in slip_contract["semantic_fields"]
        if ":field_key:" in field["field_id"]
    }
    assert set(identity_fields) == set(identity_values)
    for key, value in identity_values.items():
        field = identity_fields[key]
        assert field["value_type"] == "text"
        assert field["description"] and field["widgets"]
        assert field["binding_status"] == "candidate"
        assert read_form(
            slip, database, "T4RSP", slip_manifest["edition"], language, [field["field_id"]]
        )["fields"][0]["value_status"] == "blank"
        source_values[field["field_id"]] = value

    source_output = tmp_path / f"t4rsp-{language}-filled.pdf"
    source_fill = fill_form(
        slip, source_values, source_output, database,
        "T4RSP", slip_manifest["edition"], language,
    )
    assert source_fill["readback"] == source_values

    box24_id = source_fields["24"]["field_id"]
    no_output = tmp_path / f"t4rsp-{language}-box24-no.pdf"
    no_fill = fill_form(
        slip, {box24_id: "2"}, no_output, database,
        "T4RSP", slip_manifest["edition"], language,
    )
    assert no_fill["readback"] == {box24_id: "2"}

    for printed, invalid in (("12", "1234X6789"), ("36", "12345678"), ("61", "123456789A11234")):
        with pytest.raises(ValueError, match="identifier string"):
            fill_form(
                slip, {source_fields[printed]["field_id"]: invalid},
                tmp_path / f"t4rsp-{language}-invalid-{printed}.pdf", database,
                "T4RSP", slip_manifest["edition"], language,
            )

    return_field_id = f"5006-R:{t1_manifest['edition']}:line:12900:0:decimal"
    t1_output = tmp_path / f"t1-{language}-with-t4rsp.pdf"
    return_value = "1250.00"  # Caller-provided return total; this runner does not sum slip boxes.
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(t1_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "values": {return_field_id: return_value},
        "supporting_documents": [{
            "document_id": "rrsp-slip",
            "form_id": "T4RSP", "edition_id": slip_manifest["edition"],
            "language": language, "template": str(source_output),
            "field_ids": list(source_values),
            "artifact_sha256": slip_manifest["sha256"],
        }],
    })
    assert t1_output.is_file()
    assert report["source_documents"][0]["readback"] == source_values
    assert report["transfers"] == []
    assert report["generated_documents"][0]["readback"] == {return_field_id: return_value}
    assert read_form(
        t1_output, database, "5006-R", t1_manifest["edition"], language, [return_field_id]
    )["fields"][0]["value"] == return_value


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_line_12900_guide_rule_is_pinned_and_linked_without_executing_it(tmp_path, language, suffix):
    database = tmp_path / f"line12900-{language}.sqlite"
    t1, t1_manifest, _ = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
    _, rsp_manifest, _ = _ingest(database, f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf")
    source = json.loads((ROOT / f"specs/evidence/t4rsp-line12900-guide-{language}.json").read_text())
    result = ingest_guide_html(database, t1_manifest, source, ROOT / source["artifact_path"])
    assert result["status"] == "catalogued_review_required"
    assert result["section_key"] == "t4rsp_boxes_to_line"

    contract = describe_form(database, "5006-R", language, t1_manifest["edition"])
    rule = next(item for item in contract["rules"] if item["rule_id"].endswith(":t4rsp_boxes_to_line_12900"))
    assert rule["logic_status"] == "written_only"
    assert rule["localization_status"] == "source_text_candidate"
    assert rule["guide_source"]["source_url"] == source["source_url"]
    if language == "en":
        assert "boxes 16, 18, 28, and 34" in rule["rule_text"]
        assert "Also include the amounts from boxes 20, 22, and 26, unless" in rule["rule_text"]
    else:
        assert "case 16, 18, 28 et 34" in rule["rule_text"]
        assert "Incluez aussi les montants indiqués aux cases 20, 22 et 26, sauf si" in rule["rule_text"]
    assert any(
        target["field_id"] == f"5006-R:{t1_manifest['edition']}:line:12900:0:decimal"
        and target["relationship"] == "receives_T4RSP_box_amounts_with_conditional_20_22_26"
        for target in rule["field_targets"]
    )
    assert any(target["target_form_id_candidate"] == "T4RSP" for target in rule["targets"])
    assert rsp_manifest["role"] == "supporting_input"
