"""Story: T2 Schedule 100 is catalogued as a bilingual GIFI schedule."""

import json
import sqlite3
from pathlib import Path

from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"


def test_t2sch100_bilingual_schedule_ingests_and_unbound_rows_stay_unmapped(tmp_path):
    database = tmp_path / "catalog.sqlite"
    results = {}
    for suffix in ("20e", "20f"):
        manifest = json.loads((SOURCES / f"t2sch100-fill-{suffix}.manifest.json").read_text())
        result = ingest_pdf(SOURCES / f"t2sch100-fill-{suffix}.pdf", manifest, database)
        results[manifest["language"]] = result

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT family, role FROM forms WHERE form_id='T2SCH100'").fetchone() == (
            "T2", "schedule"
        )
        assert db.execute(
            "SELECT language, title FROM form_localizations WHERE form_id='T2SCH100' ORDER BY language"
        ).fetchall() == [
            ("en", "Balance Sheet Information – Schedule 100"),
            ("fr", "Renseignements du bilan – Annexe 100"),
        ]
        artifacts = db.execute(
            "SELECT language, page_count, field_count, widget_count FROM artifacts "
            "WHERE edition_id='T2SCH100-2020-fillable-1998-and-later' ORDER BY language"
        ).fetchall()
        unbound_rows = db.execute(
            "SELECT dataset_path_candidate, dataset_match_status FROM xfa_fields "
            "WHERE sha256=? AND field_name='cell1' LIMIT 1",
            (results["en"]["sha256"],),
        ).fetchone()
        page_texts = {
            language: text
            for language, text in db.execute(
                "SELECT a.language, p.text_content FROM pages p JOIN artifacts a USING(sha256) "
                "WHERE a.edition_id='T2SCH100-2020-fillable-1998-and-later' AND p.page_index=1"
            )
        }

    assert artifacts == [("en", 2, 355, 227), ("fr", 2, 355, 227)]
    assert unbound_rows == (None, "explicit_no_bind")
    assert "Cash and deposits 1000" in page_texts["en"]
    assert "Encaisse et dépôts 1000" in page_texts["fr"]
