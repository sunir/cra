"""Bilingual static cells can be aligned for review without semantic guessing."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from reportlab.pdfgen import canvas

ROOT = Path(__file__).parents[1]


def _pdf(path: Path, label: str, box_x: float) -> None:
    page = canvas.Canvas(str(path), pagesize=(612, 792))
    page.setFont("Helvetica", 11)
    page.drawString(30, 792 - 100, label)
    page.setStrokeColorRGB(0, 0, 0)
    page.setLineWidth(.7)
    page.rect(box_x, 792 - 108, 90, 24, stroke=1, fill=0)
    page.save()


def test_bilingual_static_pair_suggestions_keep_semantics_unasserted(tmp_path):
    en_pdf, fr_pdf = tmp_path / "form-en.pdf", tmp_path / "form-fr.pdf"
    _pdf(en_pdf, "Line 10100 Net income", 175)
    _pdf(fr_pdf, "Ligne 10100 Revenu net", 181)
    database = tmp_path / "intake.sqlite"
    intake_hashes = {}
    for language, pdf, title in (
        ("en", en_pdf, "T1 test return"), ("fr", fr_pdf, "Déclaration T1 test"),
    ):
        completed = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
             "--database", str(database), "--form-id", "T1-TEST", "--title", title,
             "--language", language, "--landing-url",
             f"https://www.canada.ca/{language}/cra/t1-test", "--include-static-layout"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        intake_hashes[language] = json.loads(completed.stdout)["sha256"]

    output = tmp_path / "pairs.json"
    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-static-pairs",
         "--database", str(database), "--english-sha256", intake_hashes["en"],
         "--french-sha256", intake_hashes["fr"], "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(completed.stdout)
    assert json.loads(output.read_text(encoding="utf-8")) == result
    assert result["form_id"] == "T1-TEST"
    assert result["semantic_mapping_created"] is False
    assert result["pair_count"] == len(result["pairs"])
    pair = next(item for item in result["pairs"] if item["printed_identifier"] == "10100")
    assert pair["pairing_status"] == "unique_identifier_pair_requires_review"
    assert pair["value_type_status"] == "compatible_or_unknown"
    assert pair["normalized_center_distance"] < .02
    assert pair["english_candidate"]["language"] == "en"
    assert pair["french_candidate"]["language"] == "fr"
    assert "Net income" in pair["english_candidate"]["label_text_candidate"]
    assert "Revenu net" in pair["french_candidate"]["label_text_candidate"]
    assert pair["review_status"] == "review_required"
    assert pair["semantic_equivalence_asserted"] is False

    draft_path = tmp_path / "mapping-draft.json"
    drafted = subprocess.run(
        [sys.executable, "-m", "cra_forms", "draft-bilingual-static-mappings",
         "--crosswalk", str(output), "--english-edition", "T1-TEST-2025-en",
         "--french-edition", "T1-TEST-2025-fr", "--identifier-kind", "line",
         "--output", str(draft_path)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    draft_summary = json.loads(drafted.stdout)
    draft = json.loads(draft_path.read_text(encoding="utf-8"))
    assert draft_summary["mapping_candidate_count"] == 2
    assert draft["applicable_to_ingest"] is False
    assert draft["semantic_mapping_created"] is False
    assert all(item["review_status"] == "review_required" for item in draft["mapping_candidates"])
    assert {item["language"] for item in draft["mapping_candidates"]} == {"en", "fr"}
    assert draft["mapping_candidates"][0]["field_id_candidate"] != \
        draft["mapping_candidates"][1]["field_id_candidate"]
    assert "Confirm" in draft["mapping_candidates"][0]["rationale_candidate"]
    assert draft["mapping_candidates"][0]["identifier_kind_candidate"] == "line"


def test_bilingual_static_pair_rejects_wrong_language_hash(tmp_path):
    pdf = tmp_path / "form.pdf"
    _pdf(pdf, "Line 10100 Income", 175)
    database = tmp_path / "intake.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T1-TEST", "--language", "en",
         "--include-static-layout"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-static-pairs",
         "--database", str(database), "--english-sha256", digest,
         "--french-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 2
    assert "not source-labeled fr" in json.loads(rejected.stderr)["error"]["message"]
