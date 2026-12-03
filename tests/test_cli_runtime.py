"""Story: specs/story-catalog-backed-read-fill.md — full CLI slice."""

import hashlib
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pypdf import PdfReader

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix", "address"), [
    ("en", "e", "123 Example Street"),
    ("fr", "f", "123 Rue Exemple"),
])
def test_t2_cli_ingest_describe_fill_and_read_roundtrip(tmp_path, language, suffix, address):
    manifest_path = ROOT / f"data/sources/t2/t2-fill-26{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    field = f"T2:{edition}:line:011:0:text"
    database = tmp_path / "catalog.sqlite"
    ingest = subprocess.run(
        [sys.executable, "-m", "cra_forms", "ingest", "--manifest", str(manifest_path), "--pdf", str(pdf), "--database", str(database)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ingest.returncode == 0, ingest.stderr
    ingest_contract = json.loads(ingest.stdout)
    assert (ingest_contract["contract_version"], ingest_contract["operation"]) == ("1", "ingest")

    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe", "--form", "T2", "--edition", edition,
         "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert described.returncode == 0, described.stderr
    describe_contract = json.loads(described.stdout)
    assert describe_contract["artifacts"][0]["signature_status"] == "reader_extensions_signature"
    assert describe_contract["artifacts"][0]["signature_evidence"] == ["catalog /Perms/UR3"]
    line = next(item for item in describe_contract["semantic_fields"] if item["field_id"] == field)
    assert describe_contract["localization"]["title"] == manifest["title"]
    assert line["description"].startswith("Line 011." if language == "en" else "Ligne 011.")
    assert line["value_type"] == "text" and line["widgets"]

    blank_read = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf),
            "--database", str(database),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert blank_read.returncode == 0, blank_read.stderr
    blank_contract = json.loads(blank_read.stdout)
    assert blank_contract["contract_version"] == "2"
    assert blank_contract["document"]["form_id"] == "T2"
    assert blank_contract["document"]["edition_id"] == edition
    assert blank_contract["document"]["language"] == language
    assert next(item for item in blank_contract["fields"] if item["field_id"] == field)["value_status"] == "blank"
    wrong_hint = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf),
         "--database", str(database), "--form", "5006-R", "--field", field],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert wrong_hint.returncode == 2
    assert "no catalogued artifact matches" in wrong_hint.stderr

    values = tmp_path / "values.json"
    values.write_text(json.dumps({field: address}, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / "filled.pdf"
    filled = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
            "--values", str(values), "--output", str(output_pdf), "--form", "T2",
                "--edition", edition, "--language", language, "--database", str(database),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert (fill_report["contract_version"], fill_report["operation"]) == ("1", "fill")
    assert fill_report["written"] == [field]
    assert fill_report["appearance_status"] == "unverified"
    fill_schema = json.loads((ROOT / "specs/schemas/fill-result.schema.json").read_text())
    packaged_fill_schema = json.loads((ROOT / "cra_forms/schemas/fill-result.schema.json").read_text())
    assert packaged_fill_schema == fill_schema
    Draft202012Validator(fill_schema).validate(fill_report)
    assert fill_report["document"]["template_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert fill_report["document"]["output_sha256"] == hashlib.sha256(output_pdf.read_bytes()).hexdigest()
    assert len(fill_report["document"]["mapping_sha256"]) == 64
    assert fill_report["document"]["signature_policy"] == "reader_extensions_signature_invalidation_reported"
    assert fill_report["document"]["signature_evidence"] == ["catalog /Perms/UR3"]
    accounting = fill_report["field_accounting"]
    all_field_ids = {item["field_id"] for item in blank_contract["fields"]}
    all_excluded_ids = {item["field_id"] for item in blank_contract["excluded_controls"]}
    assert accounting["written"] == [field]
    assert set(accounting["omitted"]) == all_field_ids - {field}
    assert accounting["rejected"] == [] and accounting["unknown"] == []
    assert set(accounting["read_only"]) <= set(accounting["omitted"])
    assert set(accounting["unsupported"]) <= set(accounting["omitted"])
    assert set(accounting["excluded_controls"]) == all_excluded_ids

    unknown_values = tmp_path / "unknown-values.json"
    unknown_values.write_text(json.dumps({"unknown-field": "x"}), encoding="utf-8")
    rejected_output = tmp_path / "rejected.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
         "--values", str(unknown_values), "--output", str(rejected_output), "--form", "T2",
         "--edition", edition, "--language", language, "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2 and rejected.stdout == ""
    error_contract = json.loads(rejected.stderr)
    error_schema = json.loads((ROOT / "specs/schemas/command-error.schema.json").read_text())
    Draft202012Validator(error_schema).validate(error_contract)
    assert error_contract["error"]["field_accounting"]["unknown"] == ["unknown-field"]
    assert error_contract["error"]["field_accounting"]["rejected"] == []
    assert not rejected_output.exists()

    read = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read", "--pdf", str(output_pdf),
            "--database", str(database), "--field", field,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    packaged_read_schema = json.loads((ROOT / "cra_forms/schemas/read-result.schema.json").read_text())
    assert packaged_read_schema == read_schema
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["operation"] == "read"
    assert read_report["contract_version"] == "2"
    result_field = next(item for item in read_report["fields"] if item["field_id"] == field)
    assert result_field["value"] == address
    assert result_field["value_status"] == "present"
    assert len(result_field["evidence"]) == 1
    assert result_field["evidence"][0]["page_index"] == 0
    assert len(result_field["evidence"][0]["bbox"]) == 4


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t2_complete_writable_slice_through_cli(tmp_path, language, suffix):
    """Exercise the full mapped T2 input/output path through the public CLI."""
    manifest_path = ROOT / f"data/sources/t2/t2-fill-26{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"catalog-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    ingest_report = json.loads(ingest.stdout)
    assert ingest_report["operation"] == "ingest"
    assert ingest_report["read_ready"] is True and ingest_report["fill_ready"] is True

    described = cli("describe", "--form", "T2", "--edition", edition,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["accounting_status"] == "complete"
    assert coverage["semantic_coverage_status"] == "complete"
    assert coverage["counts"]["accounted_widgets"] == 368
    assert coverage["counts"]["accounted_xfa_fields"] == 360
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    assert coverage["counts"]["unclassified_pdf_fields"] == 0
    unresolved_xfa = coverage["unresolved_xfa_fields"]
    assert len(unresolved_xfa) == 14
    assert {item["status"] for item in unresolved_xfa} == {
        "action_button_not_tax_data",
        "warning_button_not_tax_data",
        "informational_note_button_not_tax_data",
    }
    raw_by_path = {field["template_path"]: field for field in contract["artifacts"][0]["fields"]}
    verified_boolean_paths = set()
    for raw in raw_by_path.values():
        states = raw.get("control_states") or []
        if raw["control_type"] == "exclusiveGroup" or (
            raw["control_type"] == "checkButton"
            and len(states) > 2
            and sum(state.get("is_default") is True for state in states) == 1
            and not states[0].get("is_default")
        ):
            verified_boolean_paths.add(raw["template_path"])
    writable = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
        and (field["value_type"] != "boolean"
             or field["source_template_path"] in verified_boolean_paths)
    ]
    assert len(writable) == 317
    readonly = [field for field in contract["semantic_fields"] if field.get("access") == "readOnly"]
    assert len(readonly) == 1
    assert readonly[0]["printed_identifier"] == "001"
    assert readonly[0]["binding_status"] == "candidate_read_only_static"

    values = {}
    for index, field in enumerate(writable):
        value_type = field["value_type"]
        if value_type == "boolean":
            value = index % 2 == 0
        elif value_type == "date":
            value = "2025-01-01"
        elif value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "identifier":
            value = "000123456" if field["occurrence"] == 0 else "0042"
        elif value_type == "text":
            value = f"X{index}"
        elif value_type == "enum":
            options = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum"
                } and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert options, field["field_id"]
            value = options[0]
        else:
            raise AssertionError(f"unexpected writable field type {value_type!r}")
        values[field["field_id"]] = value

    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["document"]["language"] == language
    assert blank_report["status"] == "complete_for_selected_fields"
    assert blank_report["issues"] == []
    assert len(blank_report["fields"]) == 318
    assert len(blank_report["excluded_controls"]) == 66
    assert len(blank_report["fields"]) + len(blank_report["excluded_controls"]) == len(
        contract["artifacts"][0]["fields"]
    )
    assert {item["reason"] for item in blank_report["excluded_controls"]} >= {
        "choice_option", "warning_button_not_tax_data", "informational_note_button_not_tax_data",
    }
    assert {field["field_id"] for field in blank_report["fields"]} >= set(values)
    blank_fields = {field["field_id"]: field for field in blank_report["fields"]}
    for field in blank_report["fields"]:
        assert field["evidence"], field["field_id"]
        assert all(len(item["bbox"]) == 4 and item["coordinate_space"]
                   for item in field["evidence"]), field["field_id"]
    readonly_blank = blank_fields[readonly[0]["field_id"]]
    assert readonly_blank["value"] == "RC"
    assert readonly_blank["value_status"] == "present"
    assert all(
        field["value_status"] in {"blank", "present"}
        for field in blank_report["fields"] if field["field_id"] in values
    )

    values_path = tmp_path / f"values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "T2", "--edition", edition, "--language", language, "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert fill_report["appearance_status"] == "unverified"

    read = cli("read", "--pdf", output_pdf, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    assert read_report["excluded_controls"] == blank_report["excluded_controls"]
    assert len(read_report["fields"]) + len(read_report["excluded_controls"]) == len(
        contract["artifacts"][0]["fields"]
    )
    read_fields = {field["field_id"]: field for field in read_report["fields"]}
    assert set(read_fields) >= set(values)
    assert all(
        read_fields[field_id]["value"] == value
        and read_fields[field_id]["value_status"] == "present"
        for field_id, value in values.items()
    )
    assert read_fields[readonly[0]["field_id"]]["value"] == readonly_blank["value"]
    assert read_fields[readonly[0]["field_id"]]["value_status"] == "present"

    readonly_values = tmp_path / f"readonly-value-{language}.json"
    readonly_values.write_text(json.dumps({readonly[0]["field_id"]: "ZZ"}), encoding="utf-8")
    rejected_output = tmp_path / f"t2-readonly-rejected-{language}.pdf"
    rejected = cli(
        "fill", "--template", pdf, "--values", readonly_values, "--output", rejected_output,
        "--form", "T2", "--edition", edition, "--language", language, "--database", database,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert "read-only" in rejected.stderr.casefold()
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_complete_writable_slice_through_cli(tmp_path, language, suffix):
    """Exercise the current T1 return's complete mapped writable contract via CLI."""
    manifest_path = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"t1-catalog-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    ingest_report = json.loads(ingest.stdout)
    assert ingest_report["operation"] == "ingest"
    assert ingest_report["read_ready"] is True and ingest_report["fill_ready"] is True

    described = cli("describe", "--form", "5006-R", "--edition", edition,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    candidates = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {
            "candidate", "candidate_acroform_only", "candidate_read_only_calculated",
        }
    ]
    writable = [field for field in candidates if field.get("access") != "readOnly"]
    readonly = [field for field in candidates if field.get("access") == "readOnly"]
    assert len(candidates) == 272
    assert len(writable) == 256
    assert len(readonly) == 16

    values = {}
    for index, field in enumerate(writable):
        value_type = field["value_type"]
        if value_type == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "text":
            value = "20251231" if field.get("format_picture") == "text{99999999}" else f"T{index}"
        elif value_type == "identifier":
            value = "012345678"
        elif value_type == "enum":
            options = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                } and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert options, field["field_id"]
            value = options[0]
        elif value_type == "boolean":
            value = True
        elif value_type == "date":
            value = "2025-12-31"
        elif value_type == "month_day":
            value = "1231"
        else:
            raise AssertionError(f"unexpected writable T1 field type {value_type!r}")
        values[field["field_id"]] = value

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert blank_report["issues"] == []
    assert len(blank_report["fields"]) == 272
    assert len(blank_report["excluded_controls"]) == 28
    assert len(blank_report["fields"]) + len(blank_report["excluded_controls"]) == len(
        contract["artifacts"][0]["fields"]
    )
    assert {item["reason"] for item in blank_report["excluded_controls"]} >= {
        "choice_option", "page_metadata_not_tax_data", "action_button_not_tax_data",
    }
    blank_fields = {field["field_id"]: field for field in blank_report["fields"]}
    for field in blank_report["fields"]:
        assert field["evidence"], field["field_id"]
        assert all(len(item["bbox"]) == 4 and item["coordinate_space"]
                   for item in field["evidence"]), field["field_id"]
    assert set(blank_fields) >= set(values)
    assert all(
        blank_fields[field_id]["value_status"] in {"blank", "present"}
        for field_id in values
    )
    readonly_blank = {field["field_id"]: blank_fields[field["field_id"]]
                      for field in readonly}

    values_path = tmp_path / f"t1-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"t1-filled-{language}.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5006-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert fill_report["appearance_status"] == "unverified"

    read = cli("read", "--pdf", output_pdf, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    assert read_report["excluded_controls"] == blank_report["excluded_controls"]
    assert len(read_report["fields"]) + len(read_report["excluded_controls"]) == len(
        contract["artifacts"][0]["fields"]
    )
    read_fields = {field["field_id"]: field for field in read_report["fields"]}
    assert set(read_fields) >= set(values)
    assert all(
        read_fields[field_id]["value"] == value
        and read_fields[field_id]["value_status"] == "present"
        for field_id, value in values.items()
    )
    assert all(
        read_fields[field_id]["value"] == blank_field["value"]
        and read_fields[field_id]["value_status"] == blank_field["value_status"]
        for field_id, blank_field in readonly_blank.items()
    )

    readonly_values_path = tmp_path / f"t1-readonly-values-{language}.json"
    readonly_values_path.write_text(json.dumps({readonly[0]["field_id"]: "9999.99"}), encoding="utf-8")
    rejected_output = tmp_path / f"t1-readonly-rejected-{language}.pdf"
    rejected = cli(
        "fill", "--template", pdf, "--values", readonly_values_path, "--output", rejected_output,
        "--form", "5006-R", "--edition", edition, "--language", language,
        "--database", database,
    )
    assert rejected.returncode == 2
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert "read-only" in rejected.stderr.casefold()
    assert not rejected_output.exists()


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_ontario_worksheet_d_full_tax_field_cli_roundtrip(tmp_path, language, suffix):
    """Exercise every scoped tax field on 5006-D through the public CLI."""
    manifest_path = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t1-ontario/5006-d-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"5006-d-cli-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf, "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    assert json.loads(ingest.stdout)["operation"] == "ingest"

    described = cli("describe", "--form", "5006-D", "--edition", edition,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    fields = contract["semantic_fields"]
    assert len(fields) == 77
    assert sum(len(field["widgets"]) for field in fields) == 77
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    writable = [field for field in fields if field.get("access") != "readOnly"]
    readonly = [field for field in fields if field.get("access") == "readOnly"]
    assert len(writable) == 65 and len(readonly) == 12

    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["status"] == "complete_for_selected_fields"
    assert blank_report["issues"] == []
    assert len(blank_report["fields"]) == 77
    assert len(blank_report["excluded_controls"]) == 7
    blank_by_id = {field["field_id"]: field for field in blank_report["fields"]}
    assert set(blank_by_id) == {field["field_id"] for field in fields}
    assert all(field["value_status"] in {"blank", "present"} for field in blank_report["fields"])

    values = {
        field["field_id"]: (
            "12.50" if field["value_type"] == "percentage" else f"{index + 1}.25"
        )
        for index, field in enumerate(writable)
    }
    values_path = tmp_path / f"5006-d-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"5006-d-filled-{language}.pdf"
    fill = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "5006-D", "--edition", edition, "--language", language, "--database", database,
    )
    assert fill.returncode == 0, fill.stderr
    fill_report = json.loads(fill.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values

    read = cli("read", "--pdf", output_pdf, "--database", database)
    assert read.returncode == 0, read.stderr
    read_report = json.loads(read.stdout)
    Draft202012Validator(read_schema).validate(read_report)
    assert read_report["status"] == "complete_for_selected_fields"
    assert read_report["issues"] == []
    assert read_report["excluded_controls"] == blank_report["excluded_controls"]
    populated_by_id = {field["field_id"]: field for field in read_report["fields"]}
    assert set(populated_by_id) == set(blank_by_id)
    assert all(
        populated_by_id[field_id]["value"] == value
        and populated_by_id[field_id]["value_status"] == "present"
        for field_id, value in values.items()
    )
    assert all(
        populated_by_id[field["field_id"]]["value"] == blank_by_id[field["field_id"]]["value"]
        for field in readonly
    )


@pytest.mark.parametrize(("language", "suffix", "expected_candidates"), [
    ("en", "e", 42),
    ("fr", "f", 42),
])
def test_t4_complete_mapped_input_slice_through_cli(
    tmp_path, language, suffix, expected_candidates,
):
    """Exercise every mapped T4 input field through CLI ingest/read/fill/read."""
    manifest_path = ROOT / f"data/sources/t4/t4-fill-25{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"t4-catalog-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    assert json.loads(ingest.stdout)["operation"] == "ingest"

    # The second printed T4 block is a protected duplicate copy of Slip 1,
    # not a second independently writable employee slip. Keep that distinction
    # evidence-backed so future mapping work does not turn its 42 widgets into
    # accidental input fields.
    with sqlite3.connect(database) as db:
        db.row_factory = sqlite3.Row
        sha256 = db.execute(
            "SELECT sha256 FROM artifacts WHERE edition_id=? AND language=?",
            (edition, language),
        ).fetchone()["sha256"]
        slip1 = {
            row["template_path"]: row for row in db.execute(
                "SELECT template_path, accessible_label, input_type, printed_identifier, "
                "dataset_path_candidate, dataset_match_status "
                "FROM xfa_fields WHERE sha256=? AND template_path LIKE 'form1.Page1.Slip1.%'",
                (sha256,),
            )
        }
        slip2 = list(db.execute(
            "SELECT template_path, accessible_label, input_type, printed_identifier, access, "
            "dataset_path_candidate, dataset_match_status "
            "FROM xfa_fields WHERE sha256=? AND template_path LIKE 'form1.Page1.Slip2.%'",
            (sha256,),
        ))
        assert len(slip1) == len(slip2) == 42
        pdf_fields = list(db.execute(
            "SELECT field_name, flags FROM pdf_fields WHERE sha256=?",
            (sha256,),
        ))
        printed_id_mismatches = set()
        for field in slip2:
            first_copy_path = field["template_path"].replace(
                "form1.Page1.Slip2.", "form1.Page1.Slip1.", 1
            )
            first_copy = slip1[first_copy_path]
            if field["printed_identifier"] != first_copy["printed_identifier"]:
                printed_id_mismatches.add((
                    field["template_path"], first_copy["printed_identifier"],
                    field["printed_identifier"],
                ))
            assert field["accessible_label"].startswith(("Slip 2.", "Feuillet 2."))
            assert field["input_type"] == first_copy["input_type"]
            assert field["dataset_path_candidate"] == first_copy["dataset_path_candidate"]
            assert field["dataset_match_status"] == first_copy["dataset_match_status"]
            assert field["access"] == "protected"
            canonical_path = field["template_path"]
            aliases = [
                item for item in pdf_fields
                if item["field_name"].replace("[0]", "") == canonical_path
            ]
            assert len(aliases) == 1, canonical_path
            assert aliases[0]["flags"] is not None and aliases[0]["flags"] & 1
        assert printed_id_mismatches == ({
            ("form1.Page1.Slip2.Box17A.Slip1Box17A", "17A", "22"),
            ("form1.Page1.Slip2.Box20.Slip1Box20", "20", "52"),
        } if language == "fr" else set())

    described = cli("describe", "--form", "T4", "--edition", edition,
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 42
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert len(contract["artifacts"][0]["coverage"]["accounted_xfa_aliases"]) == 42
    fields = [
        field for field in contract["semantic_fields"]
        if field["binding_status"] in {"candidate", "candidate_acroform_only"}
    ]
    assert len(fields) == expected_candidates
    assert all(field.get("access") != "readOnly" for field in fields)
    box10 = next(field for field in fields
                 if field["identifier_kind"] == "box" and field["printed_identifier"] == "10")
    box10_options = {option["option_value"]: option for option in box10["options"]}
    assert box10_options[""]["is_placeholder"] == 1
    assert box10_options[""]["option_label"] == ("Select" if language == "en" else "Choisir")
    assert box10_options["BC"]["option_label"] == (
        "British Columbia" if language == "en" else "Colombie-Britannique"
    )
    assert box10_options["PE"]["option_label"] == (
        "Prince Edward Island" if language == "en" else "Île-du-Prince-Édouard"
    )
    assert box10_options["ON"]["option_label"] == "Ontario"
    assert box10_options["US"]["option_label"] == ("United States" if language == "en" else "États-Unis")
    assert box10_options["ZZ"]["option_label"] == ("Other" if language == "en" else "Autre")
    assert all(option["mapping_status"] == "mapped_by_xfa_saved_item_order"
               for option in box10["options"])
    assert "https://www.canada.ca/" in box10_options["ON"]["extraction_method"]
    box22_52 = [field for field in fields
                if field["identifier_kind"] == "box" and field["printed_identifier"] in {"22", "52"}]
    assert {field["printed_identifier"] for field in box22_52} == {"22", "52"}
    assert all(field["value_type"] == "decimal" and field["pdf_match_status"] == "unique_exact_path"
               for field in box22_52)
    if language == "fr":
        assert "Impôt sur le revenu retenu" in next(
            field["description"] for field in box22_52 if field["printed_identifier"] == "22")
        assert "Facteur d'équivalence" in next(
            field["description"] for field in box22_52 if field["printed_identifier"] == "52")
    identity = [field for field in fields if field["identifier_kind"] == "field_key"]
    assert {field["printed_identifier"] for field in identity} == {
        "employee_first_name", "employee_initial", "employee_last_name",
        "employee_address", "employer_name", "tax_year",
    }
    assert next(field for field in identity if field["printed_identifier"] == "tax_year")["value_type"] == "year"
    assert {
        field["printed_identifier"]: field["max_length"] for field in identity
    } == {
        "employee_first_name": 12, "employee_initial": 1, "employee_last_name": 20,
        "employee_address": None, "employer_name": 336, "tax_year": None,
    }
    box28 = [field for field in fields
             if field["identifier_kind"] == "box" and field["printed_identifier"] == "28"]
    assert len(box28) == 3
    assert [field["occurrence"] for field in box28] == [0, 1, 2]
    assert all(field["value_type"] == "boolean" for field in box28)
    assert all(field["pdf_match_status"] == "unique_exact_path" for field in box28)
    assert all(field["widgets"][0]["appearance_states"] == ["/1", "/Off"]
               for field in box28)
    assert all(field["description"] and field["description"].startswith(
        "Slip 1." if language == "en" else "Feuillet 1.") for field in box28)
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_contract = json.loads(blank.stdout)
    Draft202012Validator(
        json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    ).validate(blank_contract)
    blank_fields = {field["field_id"]: field for field in blank_contract["fields"]}
    assert set(blank_fields) >= {field["field_id"] for field in fields}

    values = {}
    for index, field in enumerate(fields):
        if field["value_type"] == "decimal":
            value = "0.00" if index % 2 == 0 else "1234.56"
        elif field["value_type"] == "identifier":
            value = (
                "42" if "other_information_code_slot" in field["field_id"]
                else "012345678" if field["printed_identifier"] == "12"
                else "123456789RC0001"
            )
        elif field["value_type"] == "text":
            value = {
                "employee_first_name": "Alex",
                "employee_initial": "Q",
                "employee_last_name": "Example",
                "employee_address": "10 Main Street",
                "employer_name": "Example Company",
            }.get(field["printed_identifier"], "123456789RC0001")
        elif field["value_type"] == "year":
            value = "2025"
        elif field["value_type"] == "enum":
            options = [
                option["option_value"] for option in field["options"]
                if option["mapping_status"] in {
                    "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                } and not option["is_placeholder"] and not option["is_separator"]
            ]
            assert options, field["field_id"]
            value = options[0]
        elif field["value_type"] == "boolean":
            value = field["occurrence"] != 1
        else:
            raise AssertionError(f"unexpected T4 value type {field['value_type']!r}")
        values[field["field_id"]] = value
    invalid_values = [
        (next(field["field_id"] for field in identity
              if field["printed_identifier"] == "tax_year"), "25"),
        (next(field["field_id"] for field in identity
              if field["printed_identifier"] == "employee_first_name"), "A" * 13),
    ]
    for index, (field_id, invalid_value) in enumerate(invalid_values):
        invalid_path = tmp_path / f"t4-invalid-values-{language}-{index}.json"
        invalid_path.write_text(json.dumps({field_id: invalid_value}), encoding="utf-8")
        rejected_output = tmp_path / f"t4-invalid-filled-{language}-{index}.pdf"
        rejected = cli("fill", "--template", pdf, "--values", invalid_path,
                       "--output", rejected_output, "--form", "T4", "--edition", edition,
                       "--language", language, "--database", database)
        assert rejected.returncode != 0
        assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
        assert not rejected_output.exists()
    # These are common slip inputs whose XFA dataset nodes drive both printed
    # copies: Box 12 is the employee SIN and Box 10 is the province/territory
    # of employment. Keep the shared-node behavior explicit in this end-to-end
    # contract instead of relying only on the generic all-fields copy loop.
    shared_copy_fields = {
        field["printed_identifier"]: field for field in fields
        if field["identifier_kind"] == "box"
        and field["printed_identifier"] in {"10", "12"}
    }
    assert set(shared_copy_fields) == {"10", "12"}
    assert shared_copy_fields["10"]["value_type"] == "enum"
    assert shared_copy_fields["12"]["value_type"] == "identifier"
    assert values[shared_copy_fields["10"]["field_id"]] in {"ON", "BC", "AB", "MB", "NB", "NL", "NS", "NT", "NU", "PE", "QC", "SK", "YT", "US", "ZZ"}
    assert values[shared_copy_fields["12"]["field_id"]] == "012345678"
    values_path = tmp_path / f"t4-values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t4-filled-{language}.pdf"
    fill = cli("fill", "--template", pdf, "--values", values_path,
               "--output", output, "--form", "T4", "--edition", edition,
               "--language", language, "--database", database)
    assert fill.returncode == 0, fill.stderr
    fill_report = json.loads(fill.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert fill_report["appearance_status"] == "unverified"
    output_fields = PdfReader(output).get_fields()
    for field in fields:
        primary_name = field["pdf_field_name_candidate"]
        duplicate_name = primary_name.replace(".Slip1[0].", ".Slip2[0].", 1)
        assert duplicate_name != primary_name
        duplicate_value = output_fields[duplicate_name]["/V"]
        expected_duplicate_value = (
            "/1" if values[field["field_id"]] else "/Off"
        ) if field["value_type"] == "boolean" else values[field["field_id"]]
        assert str(duplicate_value) == str(expected_duplicate_value), duplicate_name
    for field in shared_copy_fields.values():
        duplicate_name = field["pdf_field_name_candidate"].replace(
            ".Slip1[0].", ".Slip2[0].", 1,
        )
        assert str(output_fields[duplicate_name]["/V"]) == str(values[field["field_id"]])
    populated = cli("read", "--pdf", output, "--database", database)
    assert populated.returncode == 0, populated.stderr
    populated_contract = json.loads(populated.stdout)
    Draft202012Validator(
        json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    ).validate(populated_contract)
    populated_fields = {field["field_id"]: field for field in populated_contract["fields"]}
    assert set(populated_fields) >= set(values)
    assert all(
        populated_fields[field_id]["value"] == value
        and populated_fields[field_id]["value_status"] == "present"
        for field_id, value in values.items()
    )
    # Replaying the artifact must preserve the exact semantic inventory and
    # its specialized same-box Boolean mappings.
    replay = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert replay.returncode == 0, replay.stderr
    replay_contract = cli("describe", "--form", "T4", "--edition", edition,
                          "--language", language, "--database", database)
    assert replay_contract.returncode == 0, replay_contract.stderr
    replay_fields = json.loads(replay_contract.stdout)["semantic_fields"]
    replay_writable = [field for field in replay_fields
                       if field["binding_status"] in {"candidate", "candidate_acroform_only"}]
    assert len(replay_writable) == expected_candidates
    assert {field["field_id"] for field in replay_writable} == set(values)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4a_identity_fields_through_public_cli(tmp_path, language, suffix):
    """Exercise T4A identity fields and sourced Box 015 choices through CLI."""
    manifest_path = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.manifest.json"
    pdf = ROOT / f"data/sources/t4a/t4a-fill-25{suffix}.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    database = tmp_path / f"t4a-catalog-{language}.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )

    ingest = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                 "--database", database)
    assert ingest.returncode == 0, ingest.stderr
    contract_result = cli("describe", "--form", "T4A", "--edition", edition,
                          "--language", language, "--database", database)
    assert contract_result.returncode == 0, contract_result.stderr
    contract = json.loads(contract_result.stdout)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert contract["artifacts"][0]["coverage"]["counts"]["normalized_widgets"] == 40
    assert contract["artifacts"][0]["coverage"]["counts"]["unclassified_widgets"] == 0
    assert len(contract["artifacts"][0]["coverage"]["accounted_xfa_aliases"]) == 40
    identity = [field for field in contract["semantic_fields"]
                if field["identifier_kind"] == "field_key"]
    assert {field["printed_identifier"] for field in identity} == {
        "recipient_first_name", "recipient_initial", "recipient_last_name",
        "recipient_address", "payer_name", "tax_year",
    }
    assert len(identity) == 6
    assert all(field["binding_status"] == "candidate" for field in identity)
    assert next(field for field in identity if field["printed_identifier"] == "tax_year")["value_type"] == "year"
    assert {field["printed_identifier"]: field["max_length"] for field in identity} == {
        "recipient_first_name": 12, "recipient_initial": 1, "recipient_last_name": 20,
        "recipient_address": None, "payer_name": None, "tax_year": None,
    }
    box015 = next(
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "box" and field["printed_identifier"] == "015"
    )
    assert {option["option_value"]: option["option_label"] for option in box015["options"]}[
        "3"
    ] == (
        "Payee, spouse and dependent children" if language == "en"
        else "Bénéficiaire, conjoint et enfants à charge"
    )
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(
        json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    ).validate(blank_result)
    blank_fields = {field["field_id"]: field for field in blank_result["fields"]}
    values = {
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_first_name"): "Alex",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_initial"): "Q",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_last_name"): "Example",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "recipient_address"): "10 Main Street",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "payer_name"): "Example Payer",
        next(field["field_id"] for field in identity if field["printed_identifier"] == "tax_year"): "2025",
        box015["field_id"]: "3",
    }
    assert set(blank_fields) >= set(values)
    values_path = tmp_path / f"t4a-identity-values-{language}.json"
    values_path.write_text(json.dumps(values), encoding="utf-8")
    output = tmp_path / f"t4a-identity-filled-{language}.pdf"
    fill = cli("fill", "--template", pdf, "--values", values_path, "--output", output,
               "--form", "T4A", "--edition", edition, "--language", language,
               "--database", database)
    assert fill.returncode == 0, fill.stderr
    fill_report = json.loads(fill.stdout)
    assert fill_report["readback"] == values
    output_fields = PdfReader(output).get_fields()
    for field in identity:
        primary_name = field["pdf_field_name_candidate"]
        duplicate_name = primary_name.replace(".Slip1[0].", ".Slip2[0].", 1)
        assert duplicate_name != primary_name
        assert str(output_fields[duplicate_name]["/V"]) == values[field["field_id"]]
    assert str(output_fields[box015["pdf_field_name_candidate"]]["/V"]) == "3"
    populated = cli("read", "--pdf", output, "--database", database)
    assert populated.returncode == 0, populated.stderr
    populated_result = json.loads(populated.stdout)
    Draft202012Validator(
        json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    ).validate(populated_result)
    populated_fields = {field["field_id"]: field for field in populated_result["fields"]}
    assert all(populated_fields[field_id]["value"] == value
               and populated_fields[field_id]["value_status"] == "present"
               for field_id, value in values.items())


def test_fill_rejects_unknown_field_and_wrong_template_before_creating_output(tmp_path):
    from cra_forms.ingest import ingest_pdf
    from cra_forms.runtime import FillValidationError, fill_form

    database = tmp_path / "catalog.sqlite"
    manifest_path = ROOT / "data/sources/t2/t2-fill-26e.manifest.json"
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    edition = manifest["edition"]
    field = f"T2:{edition}:line:011:0:text"
    ingest_pdf(pdf, manifest, database)
    output = tmp_path / "filled.pdf"

    try:
        fill_form(pdf, {"not-a-catalog-field": "value"}, output, database, "T2", edition, "en")
    except FillValidationError as exc:
        assert "unknown field ids" in str(exc)
        assert exc.field_accounting["unknown"] == ["not-a-catalog-field"]
        assert exc.field_accounting["rejected"] == []
    else:
        raise AssertionError("unknown field identifiers must be rejected")
    assert not output.exists()

    t1_pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    try:
        fill_form(t1_pdf, {field: "value"}, output, database, "T2", edition, "en")
    except ValueError as exc:
        assert "fingerprint" in str(exc)
    else:
        raise AssertionError("a PDF from another edition must be rejected")
    assert not output.exists()


def test_fill_rejects_invalid_decimal_before_creating_output(tmp_path):
    from cra_forms.ingest import ingest_pdf
    from cra_forms.runtime import FillValidationError, fill_form

    manifest_path = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.manifest.json"
    source = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(source, manifest, database)
    output = tmp_path / "filled-t1.pdf"
    field_id = "5006-R:5006-R-2025-Ontario:line:10130:0:decimal"

    try:
        fill_form(source, {field_id: "not-a-number"}, output, database, "5006-R", manifest["edition"], "en")
    except FillValidationError as exc:
        assert "decimal string" in str(exc)
        assert exc.field_accounting["rejected"] == [field_id]
        assert exc.field_accounting["unknown"] == []
    else:
        raise AssertionError("invalid decimal values must be rejected")
    assert not output.exists()


def test_cli_failures_emit_versioned_machine_readable_codes(tmp_path):
    database = tmp_path / "catalog.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE forms(form_id TEXT, family TEXT, role TEXT)")
    result = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "describe", "--form", "missing",
            "--language", "en", "--database", str(database),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    error = json.loads(result.stderr)
    assert error == {
        "contract_version": "1",
        "operation": "describe",
        "error": {"code": "INVALID_INPUT", "message": "unknown form_id: missing"},
    }


def test_contract_schemas_publish_result_and_error_versions():
    from cra_forms.__main__ import _error_code

    schemas = ROOT / "specs/schemas"
    result_schema = json.loads((schemas / "command-result.schema.json").read_text())
    error_schema = json.loads((schemas / "command-error.schema.json").read_text())
    from jsonschema import Draft202012Validator
    result_validator = Draft202012Validator(result_schema)
    result_validator.validate({"contract_version": "1", "operation": "fill"})
    result_validator.validate({"contract_version": "2", "operation": "read"})
    assert not result_validator.is_valid({"contract_version": "1", "operation": "read"})
    assert error_schema["properties"]["contract_version"]["const"] == "1"
    assert set(error_schema["properties"]["error"]["properties"]["code"]["enum"]) == {
        "INVALID_JSON", "DATABASE_ERROR", "FILE_IO_ERROR", "INVALID_INPUT",
        "SIGNED_PDF_UNSUPPORTED", "COMMAND_FAILED"
    }
    assert _error_code(RuntimeError("unexpected")) == "COMMAND_FAILED"
