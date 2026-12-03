import json
import hashlib
import os
import pathlib
import shutil
import sqlite3
import subprocess

import pytest
from reportlab.pdfgen import canvas


ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "language,suffix,metadata_args",
    [("en", "e", ("5000-R", "en")), ("fr", "f", ("fr",))],
)
def test_local_pdf_roundtrip_script_runs_t1_intake_fill_and_independent_readback(
    tmp_path, language, suffix, metadata_args,
):
    pdf = ROOT / f"data/sources/t1-national/5000-r-fill-25{suffix}.pdf"
    values_path = tmp_path / "values.json"
    province_value = "BC" if language == "en" else "1"
    values_path.write_text(json.dumps({
        "values": {
            "xfa:00001": "Codex",
            "xfa:00007": province_value,
            "xfa:00044": "1234.56",
        },
    }), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    env = {**os.environ, "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output)}
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), str(pdf),
         str(values_path), *metadata_args],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False, timeout=300,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["operation"] == "roundtrip_local_pdf"
    assert report["status"] == "complete"
    assert report["candidate_count"] == 3
    assert report["semantic_mapping_status"] == "review_required"
    artifacts = {key: pathlib.Path(value) for key, value in report["artifacts"].items()}
    assert all(path.is_file() for path in artifacts.values())
    intake = json.loads(artifacts["intake.json"].read_text(encoding="utf-8"))
    # The caller supplied a language with the optional source metadata, so keep
    # that evidence even though field descriptions are also localized.
    assert intake["source_language"] == language

    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    assert {
        field["candidate_id"]: field["value"] for field in readback["fields"]
    } == {"xfa:00001": "Codex", "xfa:00007": province_value, "xfa:00044": "1234.56"}

    with sqlite3.connect(artifacts["intake.sqlite"]) as database:
        assert database.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(
    "language,suffix,value,expected_label",
    [
        ("en", "e", "Synthetic T183 Name", "First Name"),
        ("fr", "f", "Nom T183 Synthétique", "Prénom"),
    ],
)
def test_local_pdf_roundtrip_script_runs_bilingual_manifest_free_t183(
    tmp_path, language, suffix, value, expected_label,
):
    pdf = ROOT / f"tests/fixtures/t183/t183-fill-25{suffix}.pdf"
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({"values": {"xfa:00003": value}}), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), str(pdf), str(values_path)],
        cwd=ROOT,
        env={**os.environ, "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output)},
        capture_output=True, text=True, check=False, timeout=300,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    assert report["candidate_count"] == 1
    assert report["template_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()
    assert report["semantic_mapping_status"] == "review_required"
    assert report["tax_validation_status"] == "not_implemented"
    artifacts = {key: pathlib.Path(path) for key, path in report["artifacts"].items()}
    intake = json.loads(artifacts["intake.json"].read_text(encoding="utf-8"))
    # The local-PDF route leaves source metadata unset while still detecting
    # the document language from the PDF text.
    assert intake["source_language"] is None
    assert intake["detected_language"] == language
    description = json.loads(artifacts["description.json"].read_text(encoding="utf-8"))
    candidate = next(
        item for item in description["documents"][0]["field_candidates"]
        if item["candidate_id"] == "xfa:00003"
    )
    assert expected_label in candidate["localization"]["description_candidate"]
    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    filled = next(item for item in readback["fields"] if item["candidate_id"] == "xfa:00003")
    assert filled["value"] == value
    assert filled["value_status"] == "present"
    assert filled["language"] == language
    with sqlite3.connect(artifacts["intake.sqlite"]) as database:
        assert database.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language,suffix", [("en", "e"), ("fr", "f")])
def test_local_pdf_roundtrip_runs_bilingual_t1m_with_numbered_amounts(
    tmp_path, language, suffix,
):
    fixture_dir = ROOT / "tests/fixtures/t1m"
    source = json.loads((fixture_dir / "source.json").read_text(encoding="utf-8"))
    artifact = source["languages"][language]
    pdf = fixture_dir / f"t1-m-fill-25{suffix}.pdf"
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == artifact["pdf_sha256"]
    assert hashlib.sha256(
        (fixture_dir / artifact["landing_snapshot"]).read_bytes()
    ).hexdigest() == artifact["landing_sha256"]
    values = {
        "xfa:00001": "2025",
        "xfa:00002": "Ada",
        "xfa:00005": "82.5",
        "xfa:00072": "1200.00",
    }
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({"values": values}), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    env = dict(os.environ)
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        env.pop(key, None)
    env["CRA_FORMS_MANUAL_TEST_DIR"] = str(manual_output)
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), str(pdf), str(values_path)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False, timeout=300,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    assert report["candidate_count"] == len(values)
    assert report["template_sha256"] == artifact["pdf_sha256"]
    assert report["semantic_mapping_status"] == "review_required"
    assert report["tax_validation_status"] == "not_implemented"
    artifacts = {key: pathlib.Path(path) for key, path in report["artifacts"].items()}
    intake = json.loads(artifacts["intake.json"].read_text(encoding="utf-8"))
    assert intake["detected_form_id"] == "T1-M"
    assert intake["detected_language"] == language
    description = json.loads(artifacts["description.json"].read_text(encoding="utf-8"))
    candidates = {
        field["candidate_id"]: field
        for field in description["documents"][0]["field_candidates"]
        if field["candidate_id"] in values
    }
    assert set(candidates) == set(values)
    line_1 = candidates["xfa:00005"]
    line_29 = candidates["xfa:00072"]
    assert (line_1["printed_identifier"], line_1["identifier_kind"],
            line_1["value_type_candidate"]) == ("1", "line", "decimal")
    assert (line_29["printed_identifier"], line_29["identifier_kind"],
            line_29["value_type_candidate"]) == ("29", "line", "decimal")
    assert "21900" in line_29["localization"]["description_candidate"]
    for candidate in candidates.values():
        assert candidate["localization"]["language"] == language
        assert candidate["localization"]["description_candidate"]
        assert len(candidate["widget_candidates"]) == 1
        assert candidate["widget_candidates"][0]["display_bbox"]
    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    assert {field["candidate_id"]: field["value"] for field in readback["fields"]} == values
    assert all(field["language"] == language for field in readback["fields"])
    with sqlite3.connect(artifacts["intake.sqlite"]) as database:
        assert database.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []
    if os.environ.get("CRA_PDFJS_RENDER") == "1" and shutil.which("npm"):
        expected_path = tmp_path / "t1m-appearance-fields.json"
        expected_path.write_text(json.dumps([
            {
                "field_name": candidate["widget_candidates"][0]["field_name"],
                "page_index": candidate["widget_candidates"][0]["page_index"],
                "expected_value": values[candidate_id],
            }
            for candidate_id, candidate in candidates.items()
        ]), encoding="utf-8")
        appearance = subprocess.run(
            [shutil.which("npm"), "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(artifacts["filled.pdf"]),
             "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", env=env,
            capture_output=True, text=True, check=False, timeout=300,
        )
        assert appearance.returncode == 0, appearance.stderr
        appearance_report = json.loads(appearance.stdout)
        assert appearance_report["checked_field_count"] == len(values)
        assert appearance_report["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance_report["fields"])


def test_local_pdf_roundtrip_script_handles_t2_official_pdf_url_from_cache(tmp_path):
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    source_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-26e.pdf"
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    artifact_cache = tmp_path / "artifact-cache"
    artifact_cache.mkdir()
    shutil.copyfile(pdf, artifact_cache / f"{digest}.pdf")
    url_key = hashlib.sha256(source_url.encode("utf-8")).hexdigest()
    url_cache = artifact_cache / ".url-cache"
    url_cache.mkdir()
    (url_cache / f"{url_key}.json").write_text(
        json.dumps({"source_url": source_url, "sha256": digest}), encoding="utf-8",
    )
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({"values": {"xfa:00001": "123456789"}}), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    env = {
        **os.environ,
        "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output),
        "CRA_FORMS_ARTIFACT_DIR": str(artifact_cache),
    }
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), source_url,
         str(values_path), "T2", "en"],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False, timeout=300,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    assert report["candidate_count"] == 1
    assert report["source"] == source_url
    assert report["template_sha256"] == digest
    artifacts = {key: pathlib.Path(value) for key, value in report["artifacts"].items()}
    description = json.loads(artifacts["description.json"].read_text(encoding="utf-8"))
    candidate = next(
        item for item in description["documents"][0]["field_candidates"]
        if item["candidate_id"] == "xfa:00001"
    )
    assert candidate["printed_identifier"] == "001"
    assert candidate["localization"]["description_candidate"] == (
        "Line 001. First 9 digits of the business number."
    )
    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    assert readback["fields"][0]["value"] == "123456789"


def test_local_pdf_roundtrip_script_rejects_non_cra_url_before_creating_outputs(tmp_path):
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({"values": {"xfa:00001": "123456789"}}), encoding="utf-8")
    output_root = tmp_path / "manual-test"
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"),
         "https://example.com/form.pdf", str(values_path)],
        cwd=ROOT,
        env={**os.environ, "CRA_FORMS_MANUAL_TEST_DIR": str(output_root)},
        capture_output=True, text=True, check=False, timeout=15,
    )

    assert result.returncode != 0
    assert "URL must be HTTPS on canada.ca or cra-arc.gc.ca" in result.stderr
    assert not output_root.exists()


def test_local_pdf_roundtrip_script_handles_standard_print_static_cell(tmp_path):
    pdf = ROOT / "data/sources/t1-national/5000-r-25e.pdf"
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({
        "values": {"p7:cell:429.0:496.5:579.0:507.78": "Alex Test"},
    }), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), str(pdf),
         str(values_path), "T1-5000-R-2025-standard-print", "en"],
        cwd=ROOT,
        env={**os.environ, "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output)},
        capture_output=True, text=True, check=False, timeout=300,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    assert report["candidate_count"] == 1
    artifacts = {key: pathlib.Path(value) for key, value in report["artifacts"].items()}
    description = json.loads(artifacts["description.json"].read_text(encoding="utf-8"))
    candidates = [
        candidate
        for page in description["documents"][0]["static_layout"]["pages"]
        for candidate in page["candidates"]
    ]
    field = next(candidate for candidate in candidates
                 if candidate["candidate_id"] == "p7:cell:429.0:496.5:579.0:507.78")
    # The cell sits to the right of the name label in the right column; the
    # telephone label belongs to the left column on the same baseline.
    assert field["label_text_candidate"] == "Name of tax professional:"
    assert field["writable"] is False
    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    assert readback["fields"][0]["value"] == "Alex Test"
    with sqlite3.connect(artifacts["intake.sqlite"]) as database:
        assert database.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert database.execute("PRAGMA foreign_key_check").fetchall() == []


def test_local_pdf_roundtrip_script_handles_native_acroform_widget(tmp_path):
    pdf = tmp_path / "native-acroform.pdf"
    document = canvas.Canvas(str(pdf), pagesize=(612, 792))
    document.drawString(40, 692, "Account number")
    document.acroForm.textfield(
        name="account_number", tooltip="Account number",
        x=150, y=687, width=150, height=20, value="",
    )
    document.save()

    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({"values": {"acroform:00000": "123456789"}}), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), str(pdf), str(values_path)],
        cwd=ROOT,
        env={**os.environ, "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output)},
        capture_output=True, text=True, check=False, timeout=120,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    artifacts = {key: pathlib.Path(value) for key, value in report["artifacts"].items()}
    description = json.loads(artifacts["description.json"].read_text(encoding="utf-8"))
    field = description["documents"][0]["field_candidates"][0]
    assert field["candidate_id"] == "acroform:00000"
    assert field["candidate_role"] == "acroform_widget_candidate"
    assert field["localization"]["description_candidate"] == "Account number"
    assert field["review_status"] == "review_required"
    readback = json.loads(artifacts["readback.json"].read_text(encoding="utf-8"))
    assert readback["fields"][0]["value"] == "123456789"


def test_local_pdf_roundtrip_script_routes_cra_landing_page_to_page_intake(tmp_path):
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    selected_pdf_url = "https://www.canada.ca/content/dam/cra-arc/formspubs/pbg/t2/t2-fill-26e.pdf"
    landing_url = "https://www.canada.ca/en/revenue-agency/services/forms-publications/forms/t2.html"
    fake_bin = tmp_path / "fake-bin"
    fake_bin.mkdir()
    fake_uv = fake_bin / "uv"
    fake_uv.write_text('''#!/usr/bin/env python3
import json
import os
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
if args[:2] != ["run", "--active"] or args[2:5] != ["python", "-m", "cra_forms"]:
    raise SystemExit(f"unexpected command: {args}")
operation = args[5]
options = args[6:]
with Path(os.environ["CRA_TEST_UV_LOG"]).open("a", encoding="utf-8") as log:
    log.write(json.dumps(args) + "\\n")

def option(name):
    return options[options.index(name) + 1]

if operation == "intake-cra-page":
    artifact_dir = Path(option("--artifact-dir"))
    target = artifact_dir / "pdf" / (os.environ["CRA_TEST_PDF_SHA256"] + ".pdf")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(os.environ["CRA_TEST_PDF"], target)
    print(json.dumps({
        "operation": "intake_cra_page", "status": "intake_complete",
        "form_id": "CRA-PAGE-test", "identity_method": "url_sha256_prefix",
        "pdf_url": os.environ["CRA_TEST_SELECTED_PDF_URL"],
        "intake": {"sha256": os.environ["CRA_TEST_PDF_SHA256"]},
    }))
elif operation == "describe-intake":
    print(json.dumps({"operation": "describe_intake", "status": "review_required"}))
elif operation == "fill-intake":
    request = json.loads(Path(option("--request")).read_text(encoding="utf-8"))
    values = request["values"]
    Path(os.environ["CRA_TEST_UV_STATE"]).write_text(json.dumps(values), encoding="utf-8")
    Path(option("--output")).write_bytes(b"%PDF-fake-filled")
    print(json.dumps({"written": [
        {"candidate_id": key, "readback_value": value} for key, value in values.items()
    ]}))
elif operation == "read-intake":
    values = json.loads(Path(os.environ["CRA_TEST_UV_STATE"]).read_text(encoding="utf-8"))
    fields = [
        {"candidate_id": candidate_id, "value": values[candidate_id]}
        for candidate_id in options if candidate_id in values
    ]
    print(json.dumps({"fields": fields}))
else:
    raise SystemExit(f"unexpected CRA CLI operation: {operation}")
''', encoding="utf-8")
    fake_uv.chmod(0o755)
    values_path = tmp_path / "values.json"
    values_path.write_text(json.dumps({
        "values": {"xfa:00004": "Example Corporation"},
    }), encoding="utf-8")
    manual_output = tmp_path / "manual-test"
    env = {
        **os.environ,
        "PATH": f"{fake_bin}:{os.environ['PATH']}",
        "CRA_FORMS_MANUAL_TEST_DIR": str(manual_output),
        "CRA_TEST_PDF": str(pdf),
        "CRA_TEST_PDF_SHA256": digest,
        "CRA_TEST_SELECTED_PDF_URL": selected_pdf_url,
        "CRA_TEST_UV_LOG": str(tmp_path / "uv-call.json"),
        "CRA_TEST_UV_STATE": str(tmp_path / "uv-state.json"),
    }
    result = subprocess.run(
        ["bash", str(ROOT / "tools/roundtrip-local-pdf.sh"), landing_url, str(values_path)],
        cwd=ROOT, env=env, capture_output=True, text=True, check=False, timeout=30,
    )

    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "complete"
    assert report["source_kind"] == "cra_landing_page"
    assert report["selected_pdf_url"] == selected_pdf_url
    assert report["template_sha256"] == digest
    calls = [
        json.loads(line) for line in (tmp_path / "uv-call.json").read_text(encoding="utf-8").splitlines()
    ]
    assert calls[0][5] == "intake-cra-page"
    assert calls[0][calls[0].index("--url") + 1] == landing_url
    assert "--form-id" not in calls[0] and "--language" not in calls[0]
    assert any(call[5] == "fill-intake" for call in calls)
    read_call = next(call for call in calls if call[5] == "read-intake")
    assert "--field" in read_call
