from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.pdf_geometry import read_pdf_geometry


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("language,suffix,metadata_args", (("en", "e", ()), ("fr", "f", ("fr",))))
def test_inspect_local_pdf_helper_intakes_fills_and_reads_real_cra_pdf(tmp_path, language, suffix, metadata_args):
    source_pdf = ROOT / f"data/sources/t5007/t5007-fill-26{suffix}.pdf"
    pdf = tmp_path / "sample CRA form.pdf"
    pdf.write_bytes(source_pdf.read_bytes())
    output_root = tmp_path / "manual outputs"
    env = os.environ.copy()
    env["CRA_FORMS_MANUAL_TEST_DIR"] = str(output_root)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    helper_args = ["bash", str(ROOT / "tools/inspect-local-pdf.sh"), str(pdf)]
    helper_args.extend(metadata_args)
    result = subprocess.run(
        helper_args,
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    run_dirs = list(output_root.glob("local-pdf.*"))
    assert len(run_dirs) == 1
    run_dir = run_dirs[0]
    description = json.loads((run_dir / "description.json").read_text(encoding="utf-8"))
    document = description["documents"][0]
    assert document["identity"]["source_form_id"] is None
    assert len(document["field_candidates"]) == 41
    template_hash = document["sha256"]
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    for candidate_id, printed_id in (("xfa:00004", "10"), ("xfa:00005", "11")):
        field = candidates[candidate_id]
        assert field["printed_identifier"] == printed_id
        assert field["value_type_candidate"] == "decimal"
        assert field["localization"]["language"] == language
        assert field["localization"]["description_candidate"]
        assert field["widget_candidates"][0]["display_bbox"]
        assert field["review_status"] == "review_required"

    with sqlite3.connect(run_dir / "intake.sqlite") as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT count(*) FROM static_layout_candidates WHERE source_sha256=?",
            (template_hash,),
        ).fetchone()[0] > 0
    artifact_coverage = intake_coverage_report(run_dir / "intake.sqlite")["document_coverage"][0]
    assert artifact_coverage["sha256"] == template_hash
    assert artifact_coverage["field_candidate_count"] == 41
    assert artifact_coverage["static_layout_run_count"] == 1
    assert artifact_coverage["static_layout_candidate_count"] > 0
    assert artifact_coverage["static_layout_mapping_status"] == "review_required"

    request = run_dir / "fill-request.json"
    request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": template_hash,
        "values": {"xfa:00004": "1234.56", "xfa:00005": "0.00"},
    }), encoding="utf-8")
    filled_pdf = run_dir / "filled.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(run_dir / "intake.sqlite"), "--request", str(request),
         "--output", str(filled_pdf)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert fill.returncode == 0, fill.stderr
    fill_result = json.loads(fill.stdout)
    assert [item["readback_value"] for item in fill_result["written"]] == ["1234.56", "0.00"]

    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(filled_pdf),
         "--database", str(run_dir / "intake.sqlite"), "--template-sha256", template_hash,
         "--field", "xfa:00004", "--field", "xfa:00005"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_result = json.loads(read.stdout)
    assert [(field["candidate_id"], field["value"]) for field in read_result["fields"]] == [
        ("xfa:00004", "1234.56"), ("xfa:00005", "0.00"),
    ]
    assert all(field["evidence"][0]["bbox"] for field in read_result["fields"])


@pytest.mark.parametrize("language,suffix", (("en", "e"), ("fr", "f")))
def test_inspect_local_pdf_helper_fills_static_cell_on_standard_print_t1(tmp_path, language, suffix):
    source_pdf = ROOT / f"data/sources/t1-national/5000-r-25{suffix}.pdf"
    pdf = tmp_path / "standard print T1.pdf"
    pdf.write_bytes(source_pdf.read_bytes())
    output_root = tmp_path / "manual outputs"
    env = os.environ.copy()
    env["CRA_FORMS_MANUAL_TEST_DIR"] = str(output_root)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    result = subprocess.run(
        ["bash", str(ROOT / "tools/inspect-local-pdf.sh"), str(pdf), "5000-R", language],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    run_dir = next(output_root.glob("local-pdf.*"))
    document = json.loads((run_dir / "description.json").read_text(encoding="utf-8"))["documents"][0]
    assert document["identity"]["source_language"] == language
    assert document["field_candidates"] == []
    assert document["static_layout"]["candidate_count"] > 0
    artifact_coverage = intake_coverage_report(run_dir / "intake.sqlite")["document_coverage"][0]
    assert artifact_coverage["sha256"] == document["sha256"]
    assert artifact_coverage["field_candidate_count"] == 0
    assert artifact_coverage["static_layout_candidate_count"] == document["static_layout"]["candidate_count"]
    assert artifact_coverage["static_layout_mapping_status"] == "review_required"
    candidate = next(
        item for page in document["static_layout"]["pages"] for item in page["candidates"]
        if "10100" in item["printed_identifier_candidates"]
    )
    assert candidate["value_type_guess"] == "decimal"
    assert candidate["review_status"] == "review_required"

    template_hash = document["sha256"]
    database = str(run_dir / "intake.sqlite")
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", database, "--template-sha256", template_hash,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert blank.returncode == 0, blank.stderr
    assert json.loads(blank.stdout)["fields"][0]["value_status"] == "blank"

    request = run_dir / "static-fill-request.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": template_hash,
        "values": {candidate["candidate_id"]: "1234.56"},
    }), encoding="utf-8")
    output = run_dir / "static-filled.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", database, "--request", str(request), "--output", str(output)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert fill.returncode == 0, fill.stderr
    assert json.loads(fill.stdout)["written"][0]["readback_value"] == "1234.56"
    page = read_pdf_geometry(output.read_bytes(), page_indices=(2,))[0]
    left, top, right, bottom = candidate["bbox"]
    assert any(
        match.left < right and match.right > left
        and match.top < bottom and match.bottom > top
        for match in page.find_word_pattern(r"1234\.56")
    )

    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", database, "--template-sha256", template_hash,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_field = json.loads(read.stdout)["fields"][0]
    assert read_field["value"] == "1234.56"
    assert read_field["evidence"][0]["bbox"] == candidate["bbox"]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_inspect_local_pdf_helper_fills_and_reads_t2_business_number(tmp_path):
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    output_root = tmp_path / "manual outputs"
    env = os.environ.copy()
    env["CRA_FORMS_MANUAL_TEST_DIR"] = str(output_root)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)

    intake = subprocess.run(
        ["bash", str(ROOT / "tools/inspect-local-pdf.sh"), str(pdf), "T2", "en"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert intake.returncode == 0, intake.stderr
    run_dir = next(output_root.glob("local-pdf.*"))
    document = json.loads((run_dir / "description.json").read_text(encoding="utf-8"))["documents"][0]
    template_hash = document["sha256"]
    candidate = next(
        field for field in document["field_candidates"]
        if field["candidate_id"] == "xfa:00001"
    )
    assert candidate["localization"]["description_candidate"].startswith(
        "Line 001. First 9 digits of the business number."
    )
    assert candidate["value_type_candidate"] == "identifier"
    assert candidate["review_status"] == "review_required"
    assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
    assert candidate["widget_candidates"][0]["display_bbox"]

    with sqlite3.connect(run_dir / "intake.sqlite") as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    request = run_dir / "fill-request.json"
    request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": template_hash,
        "values": {candidate["candidate_id"]: "123456789"},
    }), encoding="utf-8")
    filled_pdf = run_dir / "filled.pdf"
    fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(run_dir / "intake.sqlite"), "--request", str(request),
         "--output", str(filled_pdf)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert fill.returncode == 0, fill.stderr
    fill_result = json.loads(fill.stdout)
    assert fill_result["status"] == "complete"
    assert fill_result["written"][0]["candidate_id"] == candidate["candidate_id"]
    assert fill_result["written"][0]["readback_value"] == "123456789"

    read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(filled_pdf),
         "--database", str(run_dir / "intake.sqlite"), "--template-sha256", template_hash,
         "--field", candidate["candidate_id"]],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False,
    )
    assert read.returncode == 0, read.stderr
    read_field = json.loads(read.stdout)["fields"][0]
    assert read_field["value"] == "123456789"
    assert read_field["evidence"][0]["display_bbox"] == candidate["widget_candidates"][0]["display_bbox"]
