import json
import sqlite3
from pathlib import Path

from cra_forms.ingest import ingest_pdf
from cra_forms.progress_report import OBJECTIVES, _form_metrics, classify_objective
from cra_forms.report import catalog_report


ROOT = Path(__file__).resolve().parents[1]


def test_progress_report_groups_registered_savings_and_tax_objectives():
    assert classify_objective("T2SCH100", "Schedule 100", "T2")[0] == "T2"
    assert classify_objective("RC725", "Notice of assessment", None)[0] == "NOAs and tax-account records"
    assert classify_objective("RC725", "Registered Education Savings Plan", None)[0] == "RESP"
    assert classify_objective("RC727", "Tax-Free Savings Account", None)[0] == "TFSA"
    assert classify_objective("RC728", "Registered Disability Savings Plan", None)[0] == "RDSP"
    assert classify_objective("RC249", "Post-Death Decline in a RRIF and RRSP", None)[0] == "RRIF"
    assert classify_objective("T4RSP", "Statement of RRSP Income", None)[0] == "RRSP"
    assert "Other common financial planning" in OBJECTIVES
    assert classify_objective("RC999", "Unrecognized CRA document", None)[0] == OBJECTIVES[-1]


def test_semantic_field_counts_are_bound_to_each_language_artifact(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for suffix in ("e", "f"):
        manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{suffix}.manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
        ingest_pdf(pdf, manifest, database)

    catalog = catalog_report(database)
    form = next(item for item in catalog["forms"] if item["form_id"] == "5010-R")
    with sqlite3.connect(database) as connection:
        metrics = _form_metrics(connection, "5010-R", form)

    assert metrics["semantic_fields_en"] == 269
    assert metrics["semantic_fields_fr"] == 269
