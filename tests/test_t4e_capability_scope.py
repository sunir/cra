"""T4E's bilingual Slip 1 contract is pinned and roundtrips through the public CLI."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4e_complete_slip1_scope_through_public_cli(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t4e/t4e-fill-26{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t4e/t4e-fill-26{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t4e-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    described = cli("describe", "--form", "T4E", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    assert artifact["coverage"]["counts"]["normalized_widgets"] == 24
    assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
    assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 11
    assert len(artifact["coverage"]["accounted_xfa_aliases"]) == 24
    fields = contract["semantic_fields"]
    assert len(fields) == 24
    assert all(
        len(field["widgets"]) == 1
        and all(isinstance(field["widgets"][0][key], (int, float))
                for key in ("canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1"))
        for field in fields
    )
    options = [field["options"] for field in fields
               if field["identifier_kind"] == "other_information_slot"
               and field["field_id"].endswith(":identifier")]
    assert len(options) == 6
    expected_codes = ["18", "24", "26", "27", "30", "33", "35", "36", "37"]
    assert all([item["option_value"] for item in option_list if not item["is_placeholder"]]
               == expected_codes for option_list in options)

    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(schema).validate(blank_result)
    assert blank_result["status"] == "complete_for_selected_fields"
    assert len(blank_result["fields"]) == 24
    assert {field["value_status"] for field in blank_result["fields"]} == {"blank"}

    values = {}
    for index, field in enumerate(fields):
        if field["identifier_kind"] == "field_key":
            value = {
                "payer_name": "Example Employment Insurance Commission",
                "recipient_name_and_address": "Ada Lovelace\n12 Analytical Engine Way",
                "tax_year": "2026",
            }[field["printed_identifier"]]
        elif field["identifier_kind"] == "other_information_slot" and field["value_type"] == "identifier":
            value = "18"
        elif field["value_type"] == "identifier":
            value = "012345678"
        elif field["value_type"] == "percentage":
            value = "30"
        else:
            value = f"{index + 100}.25"
        values[field["field_id"]] = value
    values_path = tmp_path / f"t4e-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t4e-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
                 "--form", "T4E", "--edition", manifest["edition"], "--language", language,
                 "--database", database)
    assert filled.returncode == 0, filled.stderr
    assert json.loads(filled.stdout)["readback"] == values

    populated = cli("read", "--pdf", output, "--database", database)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(schema).validate(populated_result)
    readback = {field["field_id"]: field for field in populated_result["fields"]}
    assert set(readback) == set(values)
    assert all(readback[field_id]["value"] == value
               and readback[field_id]["value_status"] == "present"
               for field_id, value in values.items())


@pytest.mark.parametrize(("scope_key", "replacement"), [
    ("semantic_field_count", 23),
    ("excluded_xfa_paths", ["form1.Page1.ClearData_EN"]),
])
@pytest.mark.parametrize("suffix", ["e", "f"])
def test_t4e_capability_scope_rejects_drift(tmp_path, scope_key, replacement, suffix):
    pdf = ROOT / f"data/sources/t4e/t4e-fill-26{suffix}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"][scope_key] = replacement
    with pytest.raises(ValueError, match="capability scope|out-of-scope"):
        ingest_pdf(pdf, manifest, tmp_path / f"t4e-drift-{suffix}-{scope_key}.sqlite")
