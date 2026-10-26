"""The T2 Schedule 100 scoped CLI contract reads and fills bilingual GIFI data."""

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


ROOT = Path(__file__).parents[1]
EDITION = "T2SCH100-2020-fillable-1998-and-later"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_schedule100_complete_scoped_contract_through_cli(tmp_path, language, suffix):
    pdf = ROOT / f"data/sources/t2-schedules/t2sch100-fill-20{suffix}.pdf"
    manifest_path = pdf.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / f"t2sch100-cli-{language}.sqlite"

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
    described = cli("describe", "--form", "T2SCH100", "--edition", EDITION,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    fields = contract["semantic_fields"]
    writable = [field for field in fields if field.get("access") != "readOnly"]
    read_only = [field for field in fields if field.get("access") == "readOnly"]
    assert len(fields) == 221 and len(writable) == 220 and len(read_only) == 1
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    counts = artifact["coverage"]["counts"]
    assert counts["normalized_widgets"] == 221
    assert counts["unmapped_widgets"] == 6
    assert counts["unresolved_xfa_fields"] == 9
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)

    schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank_result = cli("read", "--pdf", pdf, "--database", database)
    assert blank_result.returncode == 0, blank_result.stderr
    blank = json.loads(blank_result.stdout)
    Draft202012Validator(schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 221 and blank["issues"] == []
    assert Counter(field["value_status"] for field in blank["fields"]) == {
        "blank": 220, "present": 1,
    }
    assert Counter(item["reason"] for item in blank["excluded_controls"]) == {
        "action_button_not_tax_data": 1,
        "warning_button_not_tax_data": 4,
        "page_metadata_not_tax_data": 4,
    }
    blank_by_id = {field["field_id"]: field for field in blank["fields"]}
    assert blank_by_id[read_only[0]["field_id"]]["value_status"] == "present"

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            value = f"{index + 1}.43"
        elif field["value_type"] == "identifier":
            value = "1234"
        elif field["value_type"] == "text":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Northwind Example Ltd.",
                "fiscal_period_end": "20251231",
            }[field["identifier_kind"]]
        else:
            raise AssertionError(f"unexpected Schedule 100 value type {field['value_type']!r}")
        values[field["field_id"]] = value
    assert len(values) == 220
    values_path = tmp_path / f"t2sch100-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t2sch100-filled-{language}.pdf"
    filled = cli("fill", "--template", pdf, "--values", values_path,
                 "--output", output, "--form", "T2SCH100", "--edition", EDITION,
                 "--language", language, "--database", database)
    assert filled.returncode == 0, filled.stderr
    report = json.loads(filled.stdout)
    assert report["status"] == "written_with_readback"
    assert report["readback"] == values

    readback_result = cli("read", "--pdf", output, "--database", database)
    assert readback_result.returncode == 0, readback_result.stderr
    readback = json.loads(readback_result.stdout)
    Draft202012Validator(schema).validate(readback)
    readback_by_id = {field["field_id"]: field for field in readback["fields"]}
    assert {field_id: readback_by_id[field_id]["value"] for field_id in values} == values
    assert readback_by_id[read_only[0]["field_id"]]["value"] == blank_by_id[read_only[0]["field_id"]]["value"]


@pytest.mark.parametrize("drift", ["field_count", "excluded_path"])
def test_t2_schedule100_capability_scope_rejects_drift(tmp_path, drift):
    pdf = ROOT / "data/sources/t2-schedules/t2sch100-fill-20e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if drift == "field_count":
        manifest["capability_scope"]["semantic_field_count"] += 1
    else:
        manifest["capability_scope"]["excluded_xfa_paths"][0] += ".changed"
    manifest_path = tmp_path / f"t2sch100-drift-{drift}.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", manifest_path,
         "--pdf", pdf, "--database", tmp_path / f"{drift}.sqlite"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode != 0
    assert "capability scope" in result.stderr.lower() or "unclassified" in result.stderr.lower()
