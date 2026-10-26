"""Story: T4RSP's bilingual Slip 1 inputs have a pinned scoped CLI contract."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4rsp_complete_slip1_scope_through_public_cli(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4rsp/t4rsp-fill-26{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"t4rsp-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    contract_result = cli("describe", "--form", "T4RSP", "--edition", edition,
                          "--language", language, "--database", database)
    assert contract_result.returncode == 0, contract_result.stderr
    contract = json.loads(contract_result.stdout)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    assert artifact["coverage"]["counts"]["normalized_widgets"] == 25
    assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
    assert len(artifact["coverage"]["accounted_xfa_aliases"]) == 50
    assert len(contract["semantic_fields"]) == 24
    box24 = next(field for field in contract["semantic_fields"]
                 if field["identifier_kind"] == "box" and field["printed_identifier"] == "24")
    assert [option["option_label"] for option in box24["options"]] == (
        ["Yes", "No"] if language == "en" else ["Oui", "Non"]
    )
    assert box24["binding_status"] == "candidate"
    assert box24["pdf_match_status"] == "verified_checkbox_group"
    assert len(box24["widgets"]) == 2

    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    assert blank_result["issues"] == []
    assert len(blank_result["fields"]) == 24
    assert {field["value_status"] for field in blank_result["fields"]} == {"blank"}

    values = {}
    for index, field in enumerate(contract["semantic_fields"]):
        key = field["printed_identifier"]
        if field["identifier_kind"] == "field_key":
            values[field["field_id"]] = {
                "recipient_first_name": "Ada",
                "recipient_initial": "L",
                "recipient_last_name": "Lovelace",
                "recipient_address": "12 Analytical Engine Way",
                "tax_year": "2026",
            }[key]
        elif key == "24":
            values[field["field_id"]] = "1"
        elif key == "12":
            values[field["field_id"]] = "012345678"
        elif key == "36":
            values[field["field_id"]] = "087654321"
        elif key == "61":
            values[field["field_id"]] = "123456789AB1234"
        elif key == "14":
            values[field["field_id"]] = "Contract001"
        elif key == "60":
            values[field["field_id"]] = "Example RRSP Issuer"
        else:
            values[field["field_id"]] = f"{index + 100}.50"
    values_path = tmp_path / f"t4rsp-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t4rsp-filled-{language}.pdf"
    fill = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
               "--form", "T4RSP", "--edition", edition, "--language", language,
               "--database", database)
    assert fill.returncode == 0, fill.stderr
    assert json.loads(fill.stdout)["readback"] == values

    populated = cli("read", "--pdf", output, "--database", database)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(schema).validate(populated_result)
    populated_fields = {field["field_id"]: field for field in populated_result["fields"]}
    assert set(populated_fields) == set(values)
    assert all(populated_fields[field_id]["value"] == value
               and populated_fields[field_id]["value_status"] == "present"
               for field_id, value in values.items())


@pytest.mark.parametrize(("scope_key", "replacement"), [
    ("semantic_field_count", 23),
    ("excluded_xfa_paths", ["form1.Page1.ClearData_EN"]),
])
@pytest.mark.parametrize("suffix", ["e", "f"])
def test_t4rsp_capability_scope_rejects_drift(tmp_path, scope_key, replacement, suffix):
    pdf = ROOT / f"data/sources/t4rsp/t4rsp-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"][scope_key] = replacement
    with pytest.raises(ValueError, match="capability scope|out-of-scope"):
        ingest_pdf(pdf, manifest, tmp_path / f"t4rsp-drift-{suffix}-{scope_key}.sqlite")
