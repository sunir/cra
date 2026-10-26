"""Story: specs/story-catalog-backed-read-fill.md — PDF identity resolution."""

import json
import sqlite3
from pathlib import Path

import pytest

from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import read_form


ROOT = Path(__file__).parents[1]


def test_read_identifies_by_fingerprint_and_rejects_ambiguous_catalog_matches(tmp_path):
    database = tmp_path / "identity.sqlite"
    t2_pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    t2_manifest = json.loads(t2_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    schedule_pdf = ROOT / "data/sources/t2-schedules/t2sch100-fill-20e.pdf"
    schedule_manifest = json.loads(schedule_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t2_pdf, t2_manifest, database)
    ingest_pdf(schedule_pdf, schedule_manifest, database)

    with sqlite3.connect(database) as db:
        fingerprint = db.execute(
            "SELECT xfa_template_sha256 FROM artifacts WHERE sha256=(SELECT sha256 FROM artifacts "
            "JOIN editions USING(edition_id) WHERE form_id='T2' AND language='en')"
        ).fetchone()[0]
        db.execute(
            "UPDATE artifacts SET xfa_template_sha256=? WHERE sha256=(SELECT sha256 FROM artifacts "
            "JOIN editions USING(edition_id) WHERE form_id='T2SCH100' AND language='en')",
            (fingerprint,),
        )

    field_id = f"T2:{t2_manifest['edition']}:line:011:0:text"
    with pytest.raises(ValueError, match="PDF identity is ambiguous"):
        read_form(t2_pdf, database, field_ids=[field_id])

    identified = read_form(t2_pdf, database, form_id="T2", field_ids=[field_id])
    assert identified["document"]["form_id"] == "T2"
    assert identified["document"]["edition_id"] == t2_manifest["edition"]
    assert identified["document"]["language"] == "en"
    assert identified["fields"][0]["value_status"] == "blank"
