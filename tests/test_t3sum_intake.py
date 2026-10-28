"""Bilingual real-PDF intake and integer count roundtrip for T3SUM."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/sources/t1-inputs/t3sum/source.json"


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t3sum_count_field_intake_and_roundtrip_without_llm(
    tmp_path: Path, language: str,
) -> None:
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    landing = ROOT / localized["landing_snapshot_path"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == localized["pdf_sha256"]
    assert hashlib.sha256(landing.read_bytes()).hexdigest() == localized["landing_sha256"]

    env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    def cli(*args: str) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            cwd=ROOT, capture_output=True, text=True, env=env, check=False,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    database = tmp_path / f"t3sum-{language}.sqlite"
    intake = cli(
        "intake-pdf", "--pdf", pdf, "--database", database,
        "--form-id", source["form_id"], "--title", localized["title"],
        "--landing-url", localized["landing_url"], "--landing-sha256",
        localized["landing_sha256"], "--language", language,
    )
    ingest_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(ingest_schema).validate(intake)
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] == "T3SUM"
    # The official PDF labels itself "T3 Summary", while the CRA landing page
    # and selected source identify it as T3SUM. Keep both assertions visible.
    assert intake["detected_form_id"] == "T3"
    assert intake["source_language"] == language
    assert (intake["page_count"], intake["widget_count"], intake["xfa_field_count"]) == (2, 29, 29)
    assert intake["intake_status"] == "review_required"

    described = cli(
        "describe-intake", "--database", database, "--sha256", localized["pdf_sha256"],
    )
    result_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-result.schema.json")
        .read_text(encoding="utf-8")
    )
    Draft202012Validator(result_schema).validate(described)
    document = described["documents"][0]
    assert document["identity"]["source_title"] == localized["title"]
    assert len(document["field_candidates"]) == 29
    assert len(document["pdf_rule_candidates"]) == 20
    assert all(field["review_status"] == "review_required"
               and field["localization"]["language"] == language
               for field in document["field_candidates"])

    count = next(
        field for field in document["field_candidates"]
        if field["printed_identifier"] == "10"
        and field["identifier_kind"] == "box"
    )
    assert count["value_type_candidate"] == "integer"
    assert count["localization"]["description_candidate"]
    assert count["pdf_binding_status"] == "unique_widget_path_candidate"
    assert count["native_pdf_field_candidates"]
    assert count["widget_candidates"][0]["display_bbox"]
    candidate_id = count["candidate_id"]

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    inventory = cli(
        "read-intake", "--pdf", pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    Draft202012Validator(runtime_schema).validate(inventory)
    inventory_fields = inventory["fields"]
    assert len(inventory_fields) == len(document["field_candidates"]) == 29
    assert len({field["candidate_id"] for field in inventory_fields}) == 29
    assert Counter(field["value_status"] for field in inventory_fields) == {
        "blank": 20, "unsupported": 9,
    }
    assert inventory["status"] == "partial"

    blank = cli(
        "read-intake", "--pdf", pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"], "--field", candidate_id,
    )
    Draft202012Validator(runtime_schema).validate(blank)
    assert blank["fields"][0]["value_type_candidate"] == "integer"
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"][0]["bbox"]

    request = tmp_path / f"t3sum-{language}-fill.json"
    invalid_request = tmp_path / f"t3sum-{language}-invalid-fill.json"
    invalid_request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": localized["pdf_sha256"],
        "values": {candidate_id: "3.0"},
    }), encoding="utf-8")
    invalid_output = tmp_path / f"t3sum-{language}-invalid-filled.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(invalid_request),
         "--output", str(invalid_output)],
        cwd=ROOT, capture_output=True, text=True, env=env, check=False,
    )
    assert rejected.returncode != 0
    assert "expected an integer string" in rejected.stderr
    assert not invalid_output.exists()

    request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": localized["pdf_sha256"],
        "values": {candidate_id: "3"},
    }), encoding="utf-8")
    output = tmp_path / f"t3sum-{language}-filled.pdf"
    filled = cli(
        "fill-intake", "--pdf", pdf, "--database", database,
        "--request", request, "--output", output,
    )
    Draft202012Validator(runtime_schema).validate(filled)
    assert filled["written"][0]["readback_value"] == "3"

    readback = cli(
        "read-intake", "--pdf", output, "--database", database,
        "--template-sha256", localized["pdf_sha256"], "--field", candidate_id,
    )
    Draft202012Validator(runtime_schema).validate(readback)
    assert readback["fields"][0]["value"] == "3"
    assert readback["fields"][0]["value_status"] == "present"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
