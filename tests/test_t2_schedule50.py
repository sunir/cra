"""The bilingual T2 Schedule 50 shareholder table roundtrips all mapped cells."""

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


ROOT = Path(__file__).parents[1]
SCHEDULE_ROOT = ROOT / "data/sources/t2-indexed/T2SCH50"


def _synthetic_values(fields):
    values = {}
    for index, field in enumerate(fields):
        identifier = field["printed_identifier"]
        kind = field["identifier_kind"]
        if kind == "field_key":
            value = {
                "business_number": "123456789RC0001",
                "corporation_name": "Example Corporation",
                "tax_year_end": "2025-12-31",
            }[identifier]
        elif identifier == "100":
            value = f"Shareholder {field['occurrence'] + 1}"
        elif identifier == "200":
            value = "NR"
        elif identifier == "300":
            value = f"{field['occurrence'] + 1:09d}"
        elif identifier == "350":
            value = f"T{field['occurrence'] + 1:08d}"
        elif identifier == "400" or identifier == "500":
            value = "0.00" if field["occurrence"] == 0 else "12.50"
        else:
            raise AssertionError(f"unexpected Schedule 50 field: {field['field_id']}")
        values[field["field_id"]] = value
    return values


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2_schedule50_mapped_fields_roundtrip_through_public_cli(
    tmp_path, monkeypatch, language,
):
    """Normalize and exercise headers plus all ten shareholder rows in each language."""
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)

    directory = SCHEDULE_ROOT / language
    manifest_path = next(directory.glob("*.manifest.json"))
    pdf = Path(str(manifest_path).replace(".manifest.json", ".pdf"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
            env={k: v for k, v in os.environ.items()
                 if k not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}},
        )

    ingested = cli("ingest", "--manifest", manifest_path, "--pdf", pdf,
                   "--database", database)
    assert ingested.returncode == 0, ingested.stderr
    ingest_report = json.loads(ingested.stdout)
    assert ingest_report["read_ready"] is True
    assert ingest_report["fill_ready"] is True

    described = cli("describe", "--form", "T2SCH50", "--edition", manifest["edition"],
                    "--language", language, "--database", database)
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == "supported"
    assert artifact["fill_status"] == "supported"
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    fields = contract["semantic_fields"]
    assert len(fields) == 63
    assert {field["value_type"] for field in fields} == {
        "date", "identifier", "percentage", "text",
    }
    assert {
        value_type: sum(field["value_type"] == value_type for field in fields)
        for value_type in ("date", "identifier", "percentage", "text")
    } == {"date": 1, "identifier": 11, "percentage": 20, "text": 31}
    counts = artifact["coverage"]["counts"]
    assert artifact["coverage"]["accounting_status"] == "complete"
    assert artifact["coverage"]["semantic_coverage_status"] == "complete"
    assert counts["normalized_widgets"] == 63
    assert counts["unclassified_widgets"] == 0
    assert counts["unclassified_pdf_fields"] == 0
    assert counts["unclassified_xfa_fields"] == 0
    assert all(field["description"] and field["widgets"] for field in fields)
    assert all(field["widgets"][0]["canonical_coordinate_space"]
               == "crop_relative_top_left_display_points" for field in fields)

    field_ids = [field["field_id"] for field in fields]
    blank = cli("read", "--pdf", pdf, "--database", database)
    assert blank.returncode == 0, blank.stderr
    blank_report = json.loads(blank.stdout)
    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    Draft202012Validator(read_schema).validate(blank_report)
    assert blank_report["document"]["language"] == language
    blank_fields = {field["field_id"]: field for field in blank_report["fields"]}
    assert set(blank_fields) >= set(field_ids)
    assert all(blank_fields[field_id]["value_status"] == "blank" for field_id in field_ids)
    assert all(blank_fields[field_id]["evidence"][0]["bbox"] for field_id in field_ids)

    values = _synthetic_values(fields)
    values_path = tmp_path / f"values-{language}.json"
    values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    output_pdf = tmp_path / f"T2SCH50-{language}-filled.pdf"
    filled = cli(
        "fill", "--template", pdf, "--values", values_path, "--output", output_pdf,
        "--form", "T2SCH50", "--edition", manifest["edition"],
        "--language", language, "--database", database,
    )
    assert filled.returncode == 0, filled.stderr
    fill_report = json.loads(filled.stdout)
    assert fill_report["status"] == "written_with_readback"
    assert fill_report["readback"] == values
    assert fill_report["appearance_status"] == "unverified"

    readback = cli("read", "--pdf", output_pdf, "--database", database)
    assert readback.returncode == 0, readback.stderr
    readback_report = json.loads(readback.stdout)
    Draft202012Validator(read_schema).validate(readback_report)
    observed = {field["field_id"]: field["value"] for field in readback_report["fields"]}
    assert {field_id: observed[field_id] for field_id in values} == values
    assert all(field["value_status"] == "present" for field in readback_report["fields"]
               if field["field_id"] in values)

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
