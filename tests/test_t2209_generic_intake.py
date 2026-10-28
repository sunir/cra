"""Bilingual manifest-free intake and read/fill/readback for T2209."""

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/sources/t1-inputs/t2209/source.json"


@pytest.mark.parametrize(("language", "acroform_fields", "rule_count"), [
    ("en", 65, 31),
    ("fr", 61, 21),
])
def test_t2209_generic_intake_finds_fills_and_reads_back_fields_without_llm(
    tmp_path, language, acroform_fields, rule_count,
):
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    landing = ROOT / localized["landing_snapshot_path"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == localized["pdf_sha256"]
    assert hashlib.sha256(landing.read_bytes()).hexdigest() == localized["landing_sha256"]

    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    def cli(*args):
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, env=env, check=False,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    database = tmp_path / f"t2209-{language}.sqlite"
    intake = cli(
        "intake-pdf", "--pdf", pdf, "--database", database,
        "--form-id", source["form_id"], "--title", localized["title"],
        "--landing-url", localized["landing_url"], "--landing-sha256",
        localized["landing_sha256"], "--language", language,
    )
    ingest_schema_path = ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json"
    ingest_schema = json.loads(ingest_schema_path.read_text(encoding="utf-8"))
    assert (ROOT / "specs/schemas/generic-intake-ingest-result.schema.json").read_bytes() == (
        ingest_schema_path.read_bytes()
    )
    Draft202012Validator(ingest_schema).validate(intake)
    assert intake["source_form_id"] == intake["detected_form_id"] == "T2209"
    assert (intake["page_count"], intake["widget_count"], intake["acroform_field_count"],
            intake["xfa_field_count"]) == (5, 35, acroform_fields, 41)
    assert intake["intake_status"] == "review_required"

    described = cli(
        "describe-intake", "--database", database, "--sha256", localized["pdf_sha256"],
    )
    result_schema_path = ROOT / "cra_forms/schemas/generic-intake-result.schema.json"
    result_schema = json.loads(result_schema_path.read_text(encoding="utf-8"))
    Draft202012Validator(result_schema).validate(described)
    document = described["documents"][0]
    assert document["identity"]["source_title"] == localized["title"]
    assert len(document["field_candidates"]) == 41
    assert len(document["pdf_rule_candidates"]) == rule_count
    assert all(field["review_status"] == "review_required"
               and field["localization"]["language"] == language
               for field in document["field_candidates"])

    amount = next(
        field for field in document["field_candidates"]
        if field["value_type_candidate"] == "decimal"
        and field["native_pdf_field_candidates"]
        and field["widget_candidates"]
        and field["widget_candidates"][0]["display_bbox"]
    )
    assert amount["localization"]["description_candidate"]
    assert amount["pdf_binding_status"] == "unique_widget_path_candidate"
    candidate_id = amount["candidate_id"]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli(
        "read-intake", "--pdf", pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"], "--field", candidate_id,
    )
    Draft202012Validator(runtime_schema).validate(blank)
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"][0]["bbox"]

    request = tmp_path / f"t2209-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": localized["pdf_sha256"],
        "values": {candidate_id: "123.45"},
    }), encoding="utf-8")
    output = tmp_path / f"t2209-{language}-filled.pdf"
    filled = cli(
        "fill-intake", "--pdf", pdf, "--database", database,
        "--request", request, "--output", output,
    )
    Draft202012Validator(runtime_schema).validate(filled)
    assert filled["written"][0]["readback_value"] == "123.45"

    readback = cli(
        "read-intake", "--pdf", output, "--database", database,
        "--template-sha256", localized["pdf_sha256"], "--field", candidate_id,
    )
    Draft202012Validator(runtime_schema).validate(readback)
    assert readback["fields"][0]["value"] == "123.45"
    assert readback["fields"][0]["value_status"] == "present"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
