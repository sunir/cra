"""Bilingual T2 Schedule 23 scoped read/fill contract."""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH23-2019-fillable"


def _value_for(field, index):
    kind = field["value_type"]
    if kind == "boolean":
        return True
    if kind == "percentage":
        return "12.34"
    if kind == "decimal":
        return "2" if "association code" in field["description"].lower() or "code d'association" in field["description"].lower() else "1234.56"
    if kind == "text":
        if field["printed_identifier"] == "050":
            return "2025"
        if "business number" in field["description"].lower() or "numéro d'entreprise" in field["description"].lower():
            return "123456789RC0001" if field.get("max_length", 15) >= 15 else "123456789"
        return f"Corp {index}"
    raise AssertionError(f"unhandled T2SCH23 value type {kind!r}")


@pytest.mark.parametrize(("language", "suffix"), [("en", "19e"), ("fr", "19f")])
def test_t2_schedule23_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = SOURCES / f"t2sch23-fill-{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch23-{language}.sqlite"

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

    described = cli("describe", "--form", "T2SCH23", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    coverage = artifact["coverage"]["counts"]
    assert coverage["normalized_widgets"] == 35
    assert coverage["unclassified_widgets"] == coverage["unclassified_pdf_fields"] == 0
    fields = contract["semantic_fields"]
    assert len(fields) == 34
    assert all(field["description"] and field["widgets"] for field in fields)
    readonly = [field for field in fields if field["binding_status"].startswith("candidate_read_only")]
    writable = [field for field in fields if field not in readonly]
    assert len(readonly) == 1 and readonly[0]["printed_identifier"] == "025"
    assert len(writable) == 33
    assert all(field["widgets"][0]["x0"] < field["widgets"][0]["x1"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    validator = Draft202012Validator(schema)
    blank_run = cli("read", "--pdf", pdf, "--database", database)
    assert blank_run.returncode == 0, blank_run.stderr
    blank = json.loads(blank_run.stdout)
    validator.validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 34 and blank["issues"] == []
    assert len(blank["excluded_controls"]) == 4
    assert {control["reason"] for control in blank["excluded_controls"]} == {
        "action_button_not_tax_data", "warning_button_not_tax_data", "choice_option",
    }
    assert all(field["evidence"][0]["bbox"] for field in blank["fields"])

    values = {field["field_id"]: _value_for(field, index) for index, field in enumerate(writable)}
    assert len(values) == 33
    value_path = tmp_path / f"t2sch23-values-{language}.json"
    value_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch23-filled-{language}.pdf"
    filled_run = cli("fill", "--template", pdf, "--values", value_path, "--output", output,
                     "--form", "T2SCH23", "--edition", EDITION, "--language", language,
                     "--database", database)
    assert filled_run.returncode == 0, filled_run.stderr
    filled = json.loads(filled_run.stdout)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values

    populated_run = cli("read", "--pdf", output, "--database", database)
    assert populated_run.returncode == 0, populated_run.stderr
    populated = json.loads(populated_run.stdout)
    validator.validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    observed = {field["field_id"]: field["value"] for field in populated["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert observed[readonly[0]["field_id"]] == next(
        field["value"] for field in blank["fields"] if field["field_id"] == readonly[0]["field_id"]
    )

    rejected_path = tmp_path / f"t2sch23-readonly-{language}.json"
    rejected_path.write_text(json.dumps({readonly[0]["field_id"]: "do not write"}), encoding="utf-8")
    rejected_output = tmp_path / f"t2sch23-readonly-{language}.pdf"
    rejected = cli("fill", "--template", pdf, "--values", rejected_path, "--output", rejected_output,
                   "--form", "T2SCH23", "--edition", EDITION, "--language", language,
                   "--database", database)
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.parametrize("invalid_scope", ["semantic_field_count", "excluded_xfa_paths"])
def test_t2_schedule23_scope_rejects_manifest_drift(tmp_path, invalid_scope):
    pdf = SOURCES / "t2sch23-fill-19e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    if invalid_scope == "semantic_field_count":
        manifest["capability_scope"][invalid_scope] -= 1
        message = "semantic_field_count mismatch"
    else:
        manifest["capability_scope"][invalid_scope] = manifest["capability_scope"][invalid_scope][:-1]
        message = "unclassified or out-of-scope controls"
    with pytest.raises(ValueError, match=message):
        ingest_pdf(pdf, manifest, tmp_path / f"t2sch23-drift-{invalid_scope}.sqlite")
