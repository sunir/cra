"""Real bilingual CRA supporting PDFs exercise the manifest-free intake path."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.schema_validation import validate_contract


ROOT = Path(__file__).parents[1]


def _llm_free_environment() -> dict[str, str]:
    """Keep the public CLI roundtrip tests independent of model credentials."""
    return {
        key: value for key, value in os.environ.items()
        if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}
    }


EXPECTED = {
    "T776": {
        "pages": 7,
        "widgets": 486,
        "acroform_fields": {"en": 827, "fr": 778},
        "fields": 497,
        "printed_references": {"en": 87, "fr": 87},
        "field_widgets": 497,
        "static_candidates": 350,
    },
    "T1032": {
        "pages": 4,
        "widgets": 65,
        "acroform_fields": {"en": 138, "fr": 127},
        "fields": 70,
        "printed_references": {"en": 114, "fr": 113},
        "field_widgets": {"en": 65, "fr": 67},
        "static_candidates": 0,
    },
}


@pytest.mark.parametrize(("language", "filename", "percentage_terms", "amount_terms"), [
    ("en", "t776-fill-25e.pdf", ("percentage of the partnership", "percentage of ownership", "cca rate %"),
     ("immediate expensing limit allocated to you",)),
    ("fr", "t776-fill-25f.pdf", ("quote-part. pourcentage", "taux de dpa %"),
     ("plafond de passation en charges immédiate",)),
])
def test_t776_percentage_fields_are_classified_from_xfa_labels(
    tmp_path: Path, language: str, filename: str,
    percentage_terms: tuple[str, ...], amount_terms: tuple[str, ...],
) -> None:
    pdf = ROOT / "data/sources/t1-inputs/t776" / language / filename
    database = tmp_path / f"t776-percentage-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
        env=_llm_free_environment(),
    )
    digest = json.loads(intake.stdout)["sha256"]
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database", str(database),
         "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
        env=_llm_free_environment(),
    )
    candidates = json.loads(described.stdout)["documents"][0]["field_candidates"]
    labels = {
        description.casefold(): item
        for item in candidates
        if (description := (item.get("localization") or {}).get("description_candidate"))
    }
    for term in percentage_terms:
        matching = [label for label in labels if term in label]
        assert matching
        assert all(labels[label]["value_type_candidate"] == "percentage" for label in matching)
        assert all(labels[label]["value_type_method"] == "xfa_percentage_label_v1" for label in matching)
    for term in amount_terms:
        matching = [label for label in labels if term in label]
        assert matching
        assert all(labels[label]["value_type_candidate"] == "decimal" for label in matching)


@pytest.mark.parametrize("form_id", ("T4SUM", "T4ASUM", "T5SUM"))
@pytest.mark.parametrize("language", ("en", "fr"))
def test_employer_summary_pdfs_enter_the_generic_intake_pipeline(
    tmp_path: Path, form_id: str, language: str,
) -> None:
    source_path = ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    localized = source["languages"][language]
    pdf_path = ROOT / localized["pdf_path"]
    landing_path = ROOT / localized["landing_snapshot_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    assert hashlib.sha256(landing_path.read_bytes()).hexdigest() == localized["landing_sha256"]

    database = tmp_path / f"{form_id.lower()}-{language}.sqlite"
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf",
            "--pdf", str(pdf_path), "--database", str(database),
            "--form-id", source["form_id"], "--title", localized["title"],
            "--landing-url", localized["landing_url"], "--landing-sha256",
            localized["landing_sha256"], "--language", language,
        ],
        check=True, capture_output=True, text=True, cwd=ROOT,
    )
    result = json.loads(completed.stdout)
    ingest_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(ingest_schema, result)

    assert result["sha256"] == localized["pdf_sha256"]
    assert result["source_form_id"] == form_id
    assert result["source_language"] == language
    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT source_language,page_count,has_xfa,intake_status "
            "FROM intake_documents WHERE sha256=?", (localized["pdf_sha256"],),
        ).fetchone()
        assert document == (language, 2, 1, "review_required")
        candidate_count = db.execute(
            "SELECT count(*) FROM intake_field_candidates WHERE sha256=?",
            (localized["pdf_sha256"],),
        ).fetchone()[0]
        assert candidate_count > 0
        assert db.execute(
            "SELECT count(*) FROM intake_field_localizations "
            "WHERE sha256=? AND language=?", (localized["pdf_sha256"], language),
        ).fetchone() == (candidate_count,)
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

@pytest.mark.parametrize("form_id", ("T4SUM", "T4ASUM", "T5SUM"))
@pytest.mark.parametrize("language", ("en", "fr"))
def test_employer_summary_amount_reads_fills_and_reads_back(
    tmp_path: Path, form_id: str, language: str,
) -> None:
    source = json.loads(
        (ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json")
        .read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf_path = ROOT / localized["pdf_path"]
    database = tmp_path / f"{form_id.lower()}-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf_path),
         "--database", str(database), "--form-id", source["form_id"], "--title",
         localized["title"], "--landing-url", localized["landing_url"],
         "--landing-sha256", localized["landing_sha256"], "--language", language],
        check=True, capture_output=True, text=True, cwd=ROOT,
    )
    assert json.loads(intake.stdout)["sha256"] == localized["pdf_sha256"]
    line_number = {"T4SUM": "14", "T4ASUM": "048", "T5SUM": "10"}[form_id]
    with sqlite3.connect(database) as db:
        line_rows = db.execute(
            "SELECT candidate_id FROM intake_field_candidates "
            "WHERE sha256=? AND identifier_kind='line' AND printed_identifier=? "
            "AND value_type_candidate='decimal'",
            (localized["pdf_sha256"], line_number),
        ).fetchall()
    assert len(line_rows) == 1
    line_candidate = line_rows[0][0]
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )

    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf_path),
         "--database", str(database), "--template-sha256", localized["pdf_sha256"],
         "--field", line_candidate],
        check=True, capture_output=True, text=True, cwd=ROOT,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    blank_field = blank_result["fields"][0]
    assert blank_field["printed_identifier_candidate"] == line_number
    assert blank_field["value_type_candidate"] == "decimal"
    assert blank_field["value_status"] == "blank"
    assert blank_field["description_candidate"]
    assert blank_field["evidence"][0]["bbox"]
    assert blank_field["language"] == language
    assert blank_field["value_source_method"] == (
        "native_pdf_value_v1" if form_id == "T4ASUM" else "xfa_dataset_value_v1"
    )

    request = tmp_path / f"{form_id.lower()}-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": localized["pdf_sha256"],
        "values": {line_candidate: "1234.56"},
    }), encoding="utf-8")
    output_pdf = tmp_path / f"{form_id.lower()}-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf_path),
         "--database", str(database), "--request", str(request), "--output", str(output_pdf)],
        check=True, capture_output=True, text=True, cwd=ROOT,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    assert fill_result["semantic_mapping_status"] == "review_required"
    assert fill_result["written"][0]["readback_value"] == "1234.56"

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output_pdf),
         "--database", str(database), "--template-sha256", localized["pdf_sha256"],
         "--field", line_candidate],
        check=True, capture_output=True, text=True, cwd=ROOT,
    )
    observed = json.loads(readback.stdout)
    validate_contract(runtime_schema, observed)
    assert observed["fields"][0]["value"] == "1234.56"
    assert observed["fields"][0]["value_status"] == "present"
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t4sum_all_supported_candidates_roundtrip_without_semantic_manifest(
    tmp_path: Path, language: str,
) -> None:
    """The employer return roundtrips every supported field and accounts for controls."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4sum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf_path = ROOT / localized["pdf_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    database = tmp_path / f"t4sum-all-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    intake = cli(
        "intake-pdf", "--pdf", pdf_path, "--database", database,
        "--form-id", "T4SUM", "--title", localized["title"],
        "--landing-url", localized["landing_url"], "--landing-sha256",
        localized["landing_sha256"], "--language", language,
    )
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] == "T4SUM"
    assert intake["source_language"] == language

    description = cli(
        "describe-intake", "--database", database,
        "--sha256", localized["pdf_sha256"],
    )["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert set(candidates) == {f"xfa:{index:05d}" for index in range(28)}
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    assert all(field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               for field in candidates.values())
    assert all(field["widget_candidates"][0]["display_bbox"] for field in candidates.values())

    values = {
        "xfa:00001": "26",
        "xfa:00002": "123456789RP0001",
        "xfa:00003": "Example Employer\n123 Main Street\nOttawa ON K1A 0B1",
        "xfa:00004": "3",
        "xfa:00005": "1234.56",
        "xfa:00006": "234.56",
        "xfa:00007": "345.67",
        "xfa:00008": "456.78",
        "xfa:00009": "567.89",
        "xfa:00010": "678.90",
        "xfa:00011": "789.01",
        "xfa:00012": "890.12",
        "xfa:00013": "901.23",
        "xfa:00014": "1012.34",
        "xfa:00015": "2024.68",
        "xfa:00016": "1111.11",
        "xfa:00017": "222.22",
        "xfa:00018": "333.33",
        "xfa:00019": "444.44",
        "xfa:00021": "012345678",
        "xfa:00022": "987654321",
        "xfa:00023": "Alex Example",
        "xfa:00024": "6135550123",
        "xfa:00025": "12345",
        "xfa:00026": "2026-04-21",
        "xfa:00027": "Treasurer",
    }
    type_by_candidate = {candidate_id: field["value_type_candidate"]
                         for candidate_id, field in candidates.items()}
    expected_types = {
        **{f"xfa:{index:05d}": "text" for index in (1, 2, 3, 23, 24, 25, 27)},
        "xfa:00004": "integer",
        **{f"xfa:{index:05d}": "decimal" for index in range(5, 20)},
        "xfa:00021": "identifier", "xfa:00022": "identifier",
        "xfa:00026": "date",
    }
    assert {candidate_id: type_by_candidate[candidate_id] for candidate_id in values} == expected_types
    assert all(candidates[candidate_id]["pdf_binding_status"] == "unique_widget_path_candidate"
               for candidate_id in values)
    assert len(values) == 26

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli(
        "read-intake", "--pdf", pdf_path, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, blank)
    assert len(blank["fields"]) == 28
    assert {field["candidate_id"] for field in blank["fields"]
            if field["value_status"] == "unsupported"} == {"xfa:00000", "xfa:00020"}
    assert all(field["value_status"] == "blank" for field in blank["fields"]
               if field["candidate_id"] in values)

    request = tmp_path / f"t4sum-all-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": localized["pdf_sha256"],
        "values": values,
    }), encoding="utf-8")
    output_pdf = tmp_path / f"t4sum-all-{language}-filled.pdf"
    filled = cli(
        "fill-intake", "--pdf", pdf_path, "--database", database,
        "--request", request, "--output", output_pdf,
    )
    validate_contract(runtime_schema, filled)
    assert filled["status"] == "complete"
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values

    readback = cli(
        "read-intake", "--pdf", output_pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, readback)
    read_fields = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: read_fields[candidate_id]["value"] for candidate_id in values} == values
    assert {candidate_id for candidate_id, field in read_fields.items()
            if field["value_status"] == "unsupported"} == {"xfa:00000", "xfa:00020"}
    assert all(read_fields[candidate_id]["evidence"][0]["bbox"] for candidate_id in values)
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        if shutil.which("node") is None or shutil.which("npm") is None:
            raise AssertionError("CRA_PDFJS_RENDER requires Node.js and npm")
        expected = [
            {
                "field_name": candidates[candidate_id]["native_pdf_field_candidates"][0],
                "page_index": candidates[candidate_id]["widget_candidates"][0]["page_index"],
                "expected_value": value,
            }
            for candidate_id, value in values.items()
        ]
        expected_path = tmp_path / f"t4sum-pdfjs-{language}.json"
        expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
        rendered = subprocess.run(
            [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf_path), "--pdf", str(output_pdf),
             "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["template_sha256"] == localized["pdf_sha256"]
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t5sum_all_supported_candidates_roundtrip_without_semantic_manifest(
    tmp_path: Path, language: str,
) -> None:
    """The dividend-summary pipeline fills all supported fields and reports its gaps."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t5sum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf_path = ROOT / localized["pdf_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    database = tmp_path / f"t5sum-all-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    intake = cli(
        "intake-pdf", "--pdf", pdf_path, "--database", database,
        "--form-id", "T5SUM", "--title", localized["title"],
        "--landing-url", localized["landing_url"], "--landing-sha256",
        localized["landing_sha256"], "--language", language,
    )
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] == "T5SUM"
    assert intake["source_language"] == language

    description = cli(
        "describe-intake", "--database", database,
        "--sha256", localized["pdf_sha256"],
    )["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert set(candidates) == {f"xfa:{index:05d}" for index in range(34)}
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    assert all(field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               for field in candidates.values())
    assert all(field["widget_candidates"][0]["display_bbox"] for field in candidates.values())

    values = {
        "xfa:00001": "2026",
        "xfa:00002": "123456789RP0001",
        "xfa:00004": "Example Corporation",
        "xfa:00005": "100 Main Street",
        "xfa:00006": "Suite 200",
        "xfa:00007": "Ottawa",
        "xfa:00008": "ON",
        "xfa:00009": "K1A0B1",
        **{f"xfa:{index:05d}": f"{1000 + index}.25" for index in range(14, 29)},
        "xfa:00029": "2",
        "xfa:00031": "6135550123",
        "xfa:00033": "2026-04-21",
    }
    type_by_candidate = {candidate_id: field["value_type_candidate"]
                         for candidate_id, field in candidates.items()}
    expected_types = {
        **{f"xfa:{index:05d}": "text" for index in (*range(1, 3), *range(4, 10), 31)},
        **{f"xfa:{index:05d}": "decimal" for index in range(14, 29)},
        "xfa:00029": "integer", "xfa:00033": "date",
    }
    assert len(values) == 26
    assert {candidate_id: type_by_candidate[candidate_id] for candidate_id in values} == expected_types
    assert all(candidates[candidate_id]["pdf_binding_status"] == "unique_widget_path_candidate"
               for candidate_id in values)
    assert candidates["xfa:00014"]["printed_identifier"] == "10"
    assert candidates["xfa:00029"]["printed_identifier"] == "31"

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli(
        "read-intake", "--pdf", pdf_path, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, blank)
    assert len(blank["fields"]) == 34
    unsupported = {"xfa:00000", "xfa:00003", "xfa:00010", "xfa:00011",
                   "xfa:00012", "xfa:00013", "xfa:00030", "xfa:00032"}
    assert {field["candidate_id"] for field in blank["fields"]
            if field["value_status"] == "unsupported"} == unsupported
    assert all(field["value_status"] == "blank" for field in blank["fields"]
               if field["candidate_id"] in values)

    request = tmp_path / f"t5sum-all-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": localized["pdf_sha256"],
        "values": values,
    }), encoding="utf-8")
    output_pdf = tmp_path / f"t5sum-all-{language}-filled.pdf"
    filled = cli(
        "fill-intake", "--pdf", pdf_path, "--database", database,
        "--request", request, "--output", output_pdf,
    )
    validate_contract(runtime_schema, filled)
    assert filled["status"] == "complete"
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values

    readback = cli(
        "read-intake", "--pdf", output_pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, readback)
    read_fields = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: read_fields[candidate_id]["value"] for candidate_id in values} == values
    assert {candidate_id for candidate_id, field in read_fields.items()
            if field["value_status"] == "unsupported"} == unsupported
    assert all(read_fields[candidate_id]["evidence"][0]["bbox"] for candidate_id in values)

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        if shutil.which("node") is None or shutil.which("npm") is None:
            raise AssertionError("CRA_PDFJS_RENDER requires Node.js and npm")
        expected = [
            {
                "field_name": candidates[candidate_id]["native_pdf_field_candidates"][0],
                "page_index": candidates[candidate_id]["widget_candidates"][0]["page_index"],
                "expected_value": value,
            }
            for candidate_id, value in values.items()
        ]
        expected_path = tmp_path / f"t5sum-pdfjs-{language}.json"
        expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
        rendered = subprocess.run(
            [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf_path), "--pdf", str(output_pdf),
             "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["template_sha256"] == localized["pdf_sha256"]
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t4asum_all_supported_candidates_roundtrip_without_semantic_manifest(
    tmp_path: Path, language: str,
) -> None:
    """Roundtrip T4A summary fields and retain unsupported/misclassified controls."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t4asum/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf_path = ROOT / localized["pdf_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    database = tmp_path / f"t4asum-all-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    intake = cli("intake-pdf", "--pdf", pdf_path, "--database", database,
                 "--form-id", "T4ASUM", "--title", localized["title"],
                 "--landing-url", localized["landing_url"], "--landing-sha256",
                 localized["landing_sha256"], "--language", language)
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] == "T4ASUM"
    assert intake["source_language"] == language
    description = cli("describe-intake", "--database", database,
                      "--sha256", localized["pdf_sha256"])["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert set(candidates) == {f"xfa:{index:05d}" for index in range(34)}
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    assert all(field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               and field["widget_candidates"][0]["display_bbox"]
               for field in candidates.values())

    # xfa:00033 has an inconsistent date XFA input type, while its localized
    # role label clearly identifies a text field.
    values = {
        "xfa:00001": "2026", "xfa:00002": "123456789RP0001",
        "xfa:00003": "Example Corporation, 100 Main Street, Ottawa ON K1A0B1",
        "xfa:00004": "2",
        **{f"xfa:{index:05d}": f"{2000 + index}.25"
           for index in (*range(5, 17), *range(17, 22))},
        "xfa:00023": "1234567", "xfa:00024": "2345678", "xfa:00025": "3456789",
        "xfa:00026": "123456789", "xfa:00027": "987654321",
        "xfa:00028": "Alex Example", "xfa:00029": "613", "xfa:00030": "5550123",
        "xfa:00031": "123456", "xfa:00032": "2026-04-21",
        "xfa:00033": "Finance Director",
    }
    assert len(values) == 32
    assert candidates["xfa:00033"]["value_type_candidate"] == "text"
    assert candidates["xfa:00033"]["value_type_method"] == "xfa_role_label_v1"
    position_label = {"en": "Position or office", "fr": "Titre ou poste"}[language]
    assert position_label in candidates["xfa:00033"]["localization"]["description_candidate"]
    assert all(candidates[cid]["pdf_binding_status"] == "unique_widget_path_candidate"
               for cid in values)

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli("read-intake", "--pdf", pdf_path, "--database", database,
                "--template-sha256", localized["pdf_sha256"])
    validate_contract(runtime_schema, blank)
    assert len(blank["fields"]) == 34
    unsupported = {"xfa:00000", "xfa:00022"}
    assert {f["candidate_id"] for f in blank["fields"]
            if f["value_status"] == "unsupported"} == unsupported
    assert all(f["value_status"] == "blank" for f in blank["fields"]
               if f["candidate_id"] in values)

    request = tmp_path / f"t4asum-all-{language}.json"
    request.write_text(json.dumps({"schema_version": "1",
        "template_sha256": localized["pdf_sha256"], "values": values}), encoding="utf-8")
    output_pdf = tmp_path / f"t4asum-all-{language}-filled.pdf"
    filled = cli("fill-intake", "--pdf", pdf_path, "--database", database,
                 "--request", request, "--output", output_pdf)
    validate_contract(runtime_schema, filled)
    assert filled["status"] == "complete"
    assert {f["candidate_id"]: f["readback_value"] for f in filled["written"]} == values
    readback = cli("read-intake", "--pdf", output_pdf, "--database", database,
                   "--template-sha256", localized["pdf_sha256"])
    validate_contract(runtime_schema, readback)
    fields = {f["candidate_id"]: f for f in readback["fields"]}
    assert {cid: fields[cid]["value"] for cid in values} == values
    assert {cid for cid, f in fields.items() if f["value_status"] == "unsupported"} == unsupported
    assert all(fields[cid]["evidence"][0]["bbox"] for cid in values)
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        if shutil.which("node") is None or shutil.which("npm") is None:
            raise AssertionError("CRA_PDFJS_RENDER requires Node.js and npm")
        expected = [
            {
                "field_name": candidates[cid]["native_pdf_field_candidates"][0],
                "page_index": candidates[cid]["widget_candidates"][0]["page_index"],
                "expected_value": value,
            }
            for cid, value in values.items()
        ]
        expected_path = tmp_path / f"t4asum-pdfjs-{language}.json"
        expected_path.write_text(json.dumps(expected, ensure_ascii=False), encoding="utf-8")
        rendered = subprocess.run(
            [shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf_path), "--pdf", str(output_pdf),
             "--fields-json", str(expected_path)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
            check=False,
        )
        assert rendered.returncode == 0, rendered.stderr
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["template_sha256"] == localized["pdf_sha256"]
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("form_id", ("T776", "T1032"))
@pytest.mark.parametrize("language", ("en", "fr"))
def test_real_cra_supporting_pdf_intakes_bilingually_without_review_promotion(
    tmp_path: Path, form_id: str, language: str,
) -> None:
    source_path = ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    localized = source["languages"][language]
    expected = EXPECTED[form_id]
    pdf_path = ROOT / localized["pdf_path"]
    landing_path = ROOT / localized["landing_snapshot_path"]
    assert hashlib.sha256(pdf_path.read_bytes()).hexdigest() == localized["pdf_sha256"]
    assert hashlib.sha256(landing_path.read_bytes()).hexdigest() == localized["landing_sha256"]

    database = tmp_path / "t776-intake.sqlite"
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf",
            "--pdf", str(pdf_path), "--database", str(database),
            "--form-id", source["form_id"], "--title", localized["title"],
            "--landing-url", localized["landing_url"], "--landing-sha256",
            localized["landing_sha256"], "--language", language,
            "--include-static-layout",
        ],
        check=True,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )
    result = json.loads(completed.stdout)
    ingest_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-ingest-result.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(ingest_schema, result)

    assert result["sha256"] == localized["pdf_sha256"]
    assert result["source_form_id"] == form_id
    assert result["static_layout"]["candidate_count"] == expected["static_candidates"]

    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT source_language,page_count,widget_count,acroform_field_count,has_xfa "
            "FROM intake_documents WHERE sha256=?", (localized["pdf_sha256"],),
        ).fetchone()
        assert document == (
            language,
            expected["pages"],
            expected["widgets"],
            expected["acroform_fields"][language],
            1,
        )
        assert db.execute(
            "SELECT count(*),sum(review_status='review_required') "
            "FROM intake_field_candidates WHERE sha256=?", (localized["pdf_sha256"],),
        ).fetchone() == (expected["fields"], expected["fields"])
        assert db.execute(
            "SELECT count(*) FROM intake_field_localizations "
            "WHERE sha256=? AND language=?", (localized["pdf_sha256"], language),
        ).fetchone() == (expected["fields"],)
        assert db.execute(
            "SELECT count(*) FROM intake_field_printed_references WHERE sha256=?",
            (localized["pdf_sha256"],),
        ).fetchone() == (expected["printed_references"][language],)
        assert db.execute(
            "SELECT count(*) FROM intake_field_widgets WHERE sha256=?",
            (localized["pdf_sha256"],),
        ).fetchone() == (
            expected["field_widgets"]
            if isinstance(expected["field_widgets"], int)
            else expected["field_widgets"][language],
        )
        assert db.execute(
            "SELECT candidate_count,mapping_status FROM static_layout_runs "
            "WHERE source_sha256=?", (localized["pdf_sha256"],),
        ).fetchone() == (expected["static_candidates"], "review_required")
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    if form_id == "T776":
        with sqlite3.connect(database) as db:
            candidate_ids = {
                row[0] for row in db.execute(
                    "SELECT candidate_id FROM intake_field_candidates WHERE sha256=?",
                    (localized["pdf_sha256"],),
                )
            }
        runtime_schema = json.loads(
            (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
            .read_text(encoding="utf-8")
        )
        read_all = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf_path),
             "--database", str(database), "--template-sha256", localized["pdf_sha256"]],
            check=True, capture_output=True, text=True, cwd=ROOT,
        )
        all_result = json.loads(read_all.stdout)
        validate_contract(runtime_schema, all_result)
        fields = all_result["fields"]
        assert all_result["status"] == "partial"
        assert all_result["semantic_mapping_status"] == "review_required"
        assert all_result["tax_validation_status"] == "not_implemented"
        assert len(fields) == len(candidate_ids) == expected["fields"] == 497
        assert {field["candidate_id"] for field in fields} == candidate_ids
        assert {field["value_status"] for field in fields} == {"blank", "unsupported"}
        assert sum(field["value_status"] == "blank" for field in fields) == (
            452 if language == "en" else 464
        )
        assert sum(field["value_status"] == "unsupported" for field in fields) == (
            45 if language == "en" else 33
        )
        assert sum(field["candidate_role"] == "xfa_no_recognized_ui_control"
                   for field in fields) == 17
        area_a_cells = {
            row: next(field for field in fields
                      if field["source_ref"].endswith(
                              f"AreaA_Frm_table1_row{row}."
                              f"{'cellule' if language == 'fr' else 'cell'}1"))
            for row in (1, 2)
        }
        for row, field in area_a_cells.items():
            description = field["description_candidate"].casefold()
            assert description != "cell1"
            assert (f"(row {row})" if language == "en" else f"(rangée {row})") in description
        assert area_a_cells[1]["description_candidate"].casefold() == (
            "class number (row 1)"
            if language == "en" else "numéro de la catégorie (rangée 1)"
        )
        equipment_cells = {
            column: next(field for field in fields
                         if field["source_ref"].endswith(
                             "PB_Frm_table_row1."
                             + (f"cell{column}.cell{column}" if language == "en"
                                else f"cellule{column}")))
            for column in (2, 3)
        }
        expected_equipment_headers = (
            {2: "property details (row 1)", 3: "total cost (row 1)"}
            if language == "en" else
            {2: "détails sur les biens (rangée 1)", 3: "coût total (rangée 1)"}
        )
        assert {column: field["description_candidate"].casefold()
                for column, field in equipment_cells.items()} == expected_equipment_headers


@pytest.mark.parametrize(("language", "blank_count", "unsupported_count", "writable_count"), [
    ("en", 452, 45, 450),
    ("fr", 464, 33, 462),
])
def test_t776_all_supported_candidates_roundtrip_without_semantic_manifest(
    tmp_path: Path, language: str, blank_count: int, unsupported_count: int,
    writable_count: int,
) -> None:
    """Roundtrip all uniquely bound T776 fields without calculating tax results."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == localized["pdf_sha256"]
    database = tmp_path / f"t776-all-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    intake = cli(
        "intake-pdf", "--pdf", pdf, "--database", database,
    )
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] is None
    assert intake["detected_form_id"] == "T776"
    assert intake["detected_language"] == language
    document = cli(
        "describe-intake", "--database", database,
        "--sha256", localized["pdf_sha256"],
    )["documents"][0]
    candidates = {field["candidate_id"]: field for field in document["field_candidates"]}
    assert len(candidates) == 497
    assert all(field["review_status"] == "review_required" for field in candidates.values())
    schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli("read-intake", "--pdf", pdf, "--database", database,
                "--template-sha256", localized["pdf_sha256"])
    validate_contract(schema, blank)
    fields = {field["candidate_id"]: field for field in blank["fields"]}
    assert len(fields) == 497
    assert sum(field["value_status"] == "blank" for field in fields.values()) == blank_count
    assert sum(field["value_status"] == "unsupported" for field in fields.values()) == unsupported_count
    assert sum(field["candidate_role"] == "xfa_no_recognized_ui_control"
               for field in fields.values()) == 17

    ambiguous = {
        candidate_id for candidate_id, field in fields.items()
        if field["value_status"] == "blank"
        and candidates[candidate_id]["pdf_binding_status"] != "unique_widget_path_candidate"
    }
    assert ambiguous == {"xfa:00011", "xfa:00340"}
    writable = {
        candidate_id for candidate_id, field in fields.items()
        if field["value_status"] == "blank" and candidate_id not in ambiguous
    }
    assert len(writable) == writable_count

    values: dict[str, str] = {}
    for candidate_id in sorted(writable):
        candidate = candidates[candidate_id]
        label = ((candidate.get("localization") or {}).get("description_candidate") or "").casefold()
        picture = (candidate.get("format_picture") or "").casefold()
        kind = candidate["value_type_candidate"]
        if kind == "text":
            if "postal code" in label or "code postal" in label:
                value = "K1A0B1"
            elif "province" in label:
                value = "ON"
            elif "tax shelter identification number" in label or "abri fiscal" in label:
                value = "AB123456"
            elif "economic activity code" in label or "code d'activité économique" in label:
                value = "531111"
            elif "999999999 aa 9999" in picture or "999999999aa9999" in picture:
                value = "123456789RC0001"
            elif (("fiscal period" in label or "exercice" in label)
                  and ("month 12" in label or "mois 12" in label)):
                value = "1231"
            elif ("fiscal period" in label or "exercice" in label) and (
                "to date" in label or "exercice au" in label
            ):
                value = "2025"
            else:
                value = "Test"
        elif kind == "identifier":
            value = "123456789RC0001" if "aa9999" in picture else "123456789"
        elif kind in {"decimal", "percentage"}:
            if "business number" in label or "numéro d'entreprise" in label:
                value = "123456789"
            else:
                value = "123.45" if ".99" in picture else "123"
        elif kind == "integer":
            value = "2"
        elif kind == "boolean":
            value = "true" if label.endswith(("yes.", "oui.")) else "false"
        elif kind == "date":
            value = "2025-12-31"
        else:
            raise AssertionError(f"unsupported T776 type at {candidate_id}: {kind}")
        values[candidate_id] = value
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate.get("localization", {}).get("language") == language
        assert candidate["localization"]["description_candidate"]
        assert candidate["widget_candidates"][0]["display_bbox"]
        assert candidate["native_pdf_field_candidates"]

    request = tmp_path / f"t776-all-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": localized["pdf_sha256"],
        "values": values,
    }, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t776-all-{language}-filled.pdf"
    filled = cli("fill-intake", "--pdf", pdf, "--database", database,
                 "--request", request, "--output", output)
    validate_contract(schema, filled)
    assert filled["status"] == "complete"
    assert filled["semantic_mapping_status"] == "review_required"
    assert {item["candidate_id"]: item["readback_value"]
            for item in filled["written"]} == values

    readback = cli("read-intake", "--pdf", output, "--database", database,
                   "--template-sha256", localized["pdf_sha256"])
    validate_contract(schema, readback)
    observed = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: observed[candidate_id]["value"] for candidate_id in values} == values
    assert {candidate_id for candidate_id, field in observed.items()
            if field["value_status"] == "unsupported"} == {
                candidate_id for candidate_id, field in fields.items()
                if field["value_status"] == "unsupported"
            }
    assert all(observed[candidate_id]["evidence"][0]["bbox"] for candidate_id in values)

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        npm = shutil.which("npm")
        assert npm is not None, "CRA_PDFJS_RENDER=1 requires npm"
        native_groups: dict[str, list[str]] = {}
        for candidate_id in values:
            native_name = candidates[candidate_id]["native_pdf_field_candidates"][0]
            native_groups.setdefault(native_name, []).append(candidate_id)
        render_fields = []
        for native_name, candidate_ids in native_groups.items():
            page_indexes = {
                candidates[cid]["widget_candidates"][0]["page_index"]
                for cid in candidate_ids
            }
            assert len(page_indexes) == 1
            if len(candidate_ids) == 1:
                candidate_id = candidate_ids[0]
                expected_value = values[candidate_id]
                if candidates[candidate_id]["value_type_candidate"] == "date":
                    # PDF.js exposes the native compact XFA date storage while
                    # the CLI contract uses canonical ISO dates.
                    expected_value = expected_value.replace("-", "")
                render_fields.append({
                    "field_name": native_name,
                    "expected_value": expected_value,
                    "page_index": next(iter(page_indexes)),
                })
            else:
                assert all(candidates[cid]["value_type_candidate"] == "boolean"
                           for cid in candidate_ids)
                selected = [cid for cid in candidate_ids if values[cid] == "true"]
                assert len(selected) == 1
                # Both XFA option leaves share one native radio group. The
                # synthetic choice selects the first printed option (Yes/Oui).
                render_fields.append({
                    "field_name": native_name,
                    "expected_radio_index": 0,
                    "page_index": next(iter(page_indexes)),
                })
        render_json = tmp_path / f"t776-all-{language}-render.json"
        render_json.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            [npm, "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["template_sha256"] == localized["pdf_sha256"]
        # Yes/No XFA option leaves share one native radio widget, so the
        # renderer checks native widget groups rather than option candidates.
        assert len(render_fields) == len(values) - sum(
            len(candidate_ids) - 1 for candidate_ids in native_groups.values()
        )
        assert appearance["checked_field_count"] == len(render_fields)
        assert appearance["appearance_status"] == "all_expected_values_and_states_visible"
        assert all(field["visible"] for field in appearance["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t776_exclusive_radio_groups_roundtrip_bilingually(
    tmp_path: Path, language: str, suffix: str,
) -> None:
    """Roundtrip XFA Yes/No groups only when their PDF radio mapping is exact."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    database = tmp_path / f"t776-radio-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    cli("intake-pdf", "--pdf", pdf, "--database", database,
        "--form-id", "T776", "--title", localized["title"],
        "--landing-url", localized["landing_url"], "--landing-sha256",
        localized["landing_sha256"], "--language", language)
    digest = localized["pdf_sha256"]
    description = cli("describe-intake", "--database", database, "--sha256", digest)
    candidates = {field["candidate_id"]: field
                  for field in description["documents"][0]["field_candidates"]}
    candidate_ids = ["xfa:00011", "xfa:00340"]
    candidate_fields = [candidates[candidate_id] for candidate_id in candidate_ids]
    assert all(field["pdf_binding_status"] == "multiple_widgets_for_native_path"
               and len(field["native_pdf_field_candidates"]) == 1
               and len(field["widget_candidates"]) == 2
               and field["review_status"] == "review_required"
               for field in candidate_fields)

    blank = cli("read-intake", "--pdf", pdf, "--database", database,
                "--template-sha256", digest,
                *sum((["--field", candidate_id] for candidate_id in candidate_ids), []))
    before = {field["candidate_id"]: field for field in blank["fields"]}
    for candidate_id in candidate_ids:
        assert before[candidate_id]["value_status"] == "blank"
        assert before[candidate_id]["binding_status_candidate"] == "choice_candidate"
        assert [option["value"] for option in before[candidate_id]["state_options"]] == ["1", "2"]
        assert len(before[candidate_id]["evidence"]) == 2
        assert all(item["bbox"] for item in before[candidate_id]["evidence"])

    # Select Yes in the first group and No in the second to exercise both
    # ordered PDF appearance states in each localized edition.
    values = {candidate_ids[0]: "1", candidate_ids[1]: "2"}
    request = tmp_path / f"t776-radio-{language}.json"
    request.write_text(json.dumps({"schema_version": "1", "template_sha256": digest,
                                   "values": values}), encoding="utf-8")
    output = tmp_path / f"t776-radio-{language}-filled.pdf"
    filled = cli("fill-intake", "--pdf", pdf, "--database", database,
                 "--request", request, "--output", output)
    assert filled["status"] == "complete"
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values
    readback = cli("read-intake", "--pdf", output, "--database", database,
                   "--template-sha256", digest,
                   *sum((["--field", candidate_id] for candidate_id in candidate_ids), []))
    after = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: after[candidate_id]["value"] for candidate_id in candidate_ids} == values
    assert all(after[candidate_id]["value_status"] == "present"
               and after[candidate_id]["mapping_review_status"] == "review_required"
               for candidate_id in candidate_ids)

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        npm = shutil.which("npm")
        assert npm is not None, "CRA_PDFJS_RENDER=1 requires npm"
        render_json = tmp_path / f"t776-radio-{language}-render.json"
        render_json.write_text(json.dumps([
            {
                "field_name": candidate["native_pdf_field_candidates"][0],
                "expected_radio_index": index,
                "page_index": candidate["widget_candidates"][0]["page_index"],
            }
            for index, candidate in enumerate(candidate_fields)
        ]), encoding="utf-8")
        rendered = subprocess.run(
            [npm, "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--fields-json", str(render_json)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["template_sha256"] == digest
        assert appearance["checked_field_count"] == 2
        assert appearance["appearance_status"] == "all_expected_values_and_states_visible"
        assert all(field["visible"] for field in appearance["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix", "last_name", "first_name",
                          "blank_count", "unsupported_count"), [
    ("en", "e", "Pipeline", "Ada", 59, 11),
    ("fr", "f", "Pipeline", "Élodie", 57, 13),
])
def test_t1032_xfa_and_native_fields_fill_and_readback_end_to_end(
    tmp_path: Path, language: str, suffix: str, last_name: str, first_name: str,
    blank_count: int, unsupported_count: int,
) -> None:
    """Pinned T1032 identity and line fields round-trip without an LLM."""
    pdf = ROOT / f"data/sources/t1-inputs/t1032/{language}/t1032-fill-25{suffix}.pdf"
    database = tmp_path / f"t1032-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T1032", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    description = json.loads(described.stdout)
    document = description["documents"][0]
    fields = document["field_candidates"]
    rule_candidates = document["pdf_rule_candidates"]
    assert rule_candidates
    assert all(rule["language"] == language
               and rule["review_status"] == "review_required"
               and rule["logic_status"] == "text_only"
               for rule in rule_candidates)
    assert any(rule["kind_candidate"] == "eligibility_condition" for rule in rule_candidates)
    rule_references = [reference for rule in rule_candidates
                       for reference in rule["printed_reference_candidates"]]
    assert any(reference["identifiers"] == ["8"] for reference in rule_references)
    field_relations = [relation for rule in rule_candidates
                       for relation in rule["field_relation_candidates"]]
    assert any(relation["destination_field_candidate_ids"]
               and relation["destination_identifiers"]
               and relation["review_status"] == "review_required"
               and relation["resolution_status"] == "unresolved"
               for relation in field_relations)
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    name_fields = {
        "last_name": next(field for field in fields
                           if field["source_ref"].endswith("Step1_LastName")),
        "first_name": next(field for field in fields
                           if field["source_ref"].endswith("Step1_FirstName")),
    }
    sin_fields = [field for field in fields
                  if field["value_type_candidate"] == "identifier"
                  and field["source_ref"].endswith("SIN_Comb")]
    line_68020 = next(field for field in fields
                      if field.get("printed_identifier") == "68020"
                      and field["value_type_candidate"] == "decimal")
    line_68025 = next(field for field in fields
                      if field.get("printed_identifier") == "68025"
                      and field["value_type_candidate"] == "decimal")
    line_22 = next(field for field in fields
                   if field.get("printed_identifier") == "22"
                   and "Page2" in field["source_ref"]
                   and "Line22" in field["source_ref"])
    assert len(sin_fields) == 2
    assert all(field["localization"]["language"] == language
               and field["review_status"] == "review_required"
               and field["widget_candidates"][0]["display_bbox"]
               for field in name_fields.values())
    assert line_22["printed_identifier"] == "22"
    assert line_22["value_type_candidate"] == "decimal"
    assert line_22["dataset_path_candidate"] is None
    assert len(line_22["native_pdf_field_candidates"]) == 1
    assert line_22["review_status"] == "review_required"
    for line_field, printed_id in ((line_68020, "68020"), (line_68025, "68025")):
        assert line_field["printed_identifier"] == printed_id
        assert len(line_field["native_pdf_field_candidates"]) == 1
        assert line_field["localization"]["language"] == language
        assert line_field["widget_candidates"][0]["display_bbox"]
        assert line_field["review_status"] == "review_required"
    assert all(field["format_picture"] == "text{999999999}"
               and len(field["native_pdf_field_candidates"]) == 1
               and field["review_status"] == "review_required"
               for field in sin_fields)

    all_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    all_result = json.loads(all_read.stdout)
    validate_contract(runtime_schema, all_result)
    assert len(all_result["fields"]) == 70
    assert all_result["status"] == "partial"
    assert sum(field["value_status"] == "blank" for field in all_result["fields"]) == blank_count
    assert sum(field["value_status"] == "unsupported"
               for field in all_result["fields"]) == unsupported_count
    sin_results = [field for field in all_result["fields"]
                   if field["candidate_id"] in {item["candidate_id"] for item in sin_fields}]
    assert len(sin_results) == 2
    assert all(field["value_status"] == "blank"
               and field["value_source_method"] == "native_pdf_value_v1"
               for field in sin_results)

    selected_fields = [*name_fields.values(), *sin_fields, line_68020, line_68025, line_22]
    candidate_ids = [field["candidate_id"] for field in selected_fields]
    blank_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank_read.stdout)
    assert {field["candidate_id"]: field["value_status"]
            for field in blank_result["fields"]} == {
                candidate_id: "blank" for candidate_id in candidate_ids
            }
    assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])

    values = {
        name_fields["last_name"]["candidate_id"]: last_name,
        name_fields["first_name"]["candidate_id"]: first_name,
        sin_fields[0]["candidate_id"]: "000123456",
        sin_fields[1]["candidate_id"]: "987654321",
        line_68020["candidate_id"]: "12500",
        line_68025["candidate_id"]: "3750",
        line_22["candidate_id"]: "1250",
    }
    request = tmp_path / f"t1032-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t1032-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fill_result = json.loads(filled.stdout)
    validate_contract(runtime_schema, fill_result)
    written = {field["candidate_id"]: field for field in fill_result["written"]}
    assert {candidate_id: field["readback_value"]
            for candidate_id, field in written.items()} == values
    assert written[line_22["candidate_id"]]["dataset_path_candidate"] is None
    assert written[line_22["candidate_id"]]["native_pdf_field_readback"] == "1250"
    assert [written[field["candidate_id"]]["native_pdf_field_readback"]
            for field in sin_fields] == ["000123456", "987654321"]
    assert fill_result["semantic_mapping_status"] == "review_required"

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake-xfa", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    observed = json.loads(readback.stdout)
    validate_contract(runtime_schema, observed)
    assert {field["candidate_id"]: field["value"] for field in observed["fields"]} == {
        candidate_id: values[candidate_id] for candidate_id in candidate_ids
    }
    assert all(field["value_source_method"] == "native_pdf_value_v1"
               for field in observed["fields"]
               if field["candidate_id"] in {item["candidate_id"] for item in sin_fields})

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        npm = shutil.which("npm")
        assert npm is not None, "CRA_PDFJS_RENDER=1 requires npm"
        render_fields = []
        for candidate_id in values:
            result_field = written[candidate_id]
            assert result_field["native_pdf_field_name"]
            render_fields.append({
                "field_name": result_field["native_pdf_field_name"],
                "expected_value": values[candidate_id],
                "page_index": result_field["evidence"][0]["page_index"],
            })
        render_fields.sort(key=lambda field: field["page_index"])
        render_request = tmp_path / f"t1032-{language}-render-fields.json"
        render_request.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            [npm, "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--fields-json", str(render_request)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_result = json.loads(rendered.stdout)
        assert render_result["renderer"] == "Mozilla PDF.js"
        assert render_result["template_sha256"] == digest
        assert render_result["checked_field_count"] == len(values)
        assert render_result["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in render_result["fields"])

    oversized_request = tmp_path / f"t1032-{language}-oversized-sin.json"
    oversized_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {sin_fields[0]["candidate_id"]: "1234567890"},
    }), encoding="utf-8")
    oversized_output = tmp_path / f"t1032-{language}-oversized-sin.pdf"
    rejected = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(oversized_request),
         "--output", str(oversized_output)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert rejected.returncode != 0
    assert not oversized_output.exists()
    assert "exactly 9 digits" in rejected.stderr
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "suffix", "unsupported_ids"), [
    ("en", "e", {"xfa:00000", "xfa:00011", "xfa:00012", "xfa:00030",
                   "xfa:00036", "xfa:00037", "xfa:00050", "xfa:00053",
                   "xfa:00054", "xfa:00068", "xfa:00069"}),
    ("fr", "f", {"xfa:00000", "xfa:00011", "xfa:00012", "xfa:00030",
                   "xfa:00036", "xfa:00037", "xfa:00046", "xfa:00047",
                   "xfa:00050", "xfa:00053", "xfa:00054", "xfa:00068",
                   "xfa:00069"}),
])
def test_t1032_all_supported_candidates_roundtrip_without_semantic_manifest(
    tmp_path: Path, language: str, suffix: str, unsupported_ids: set[str],
) -> None:
    """Roundtrip every blank, uniquely-bound T1032 control in both languages."""
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t1032/source.json").read_text(encoding="utf-8")
    )
    localized = source["languages"][language]
    pdf = ROOT / localized["pdf_path"]
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == localized["pdf_sha256"]
    database = tmp_path / f"t1032-all-{language}.sqlite"

    def cli(*args: str | Path) -> dict:
        result = subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, args)],
            check=True, capture_output=True, text=True, cwd=ROOT,
            env=_llm_free_environment(),
        )
        return json.loads(result.stdout)

    intake = cli(
        "intake-pdf", "--pdf", pdf, "--database", database,
    )
    assert intake["sha256"] == localized["pdf_sha256"]
    assert intake["source_form_id"] is None
    assert intake["detected_form_id"] == "T1032"
    assert intake["detected_language"] == language
    description = cli(
        "describe-intake", "--database", database,
        "--sha256", localized["pdf_sha256"],
    )["documents"][0]
    candidates = {field["candidate_id"]: field for field in description["field_candidates"]}
    assert len(candidates) == 70
    assert all(field["review_status"] == "review_required" for field in candidates.values())

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank = cli(
        "read-intake", "--pdf", pdf, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, blank)
    assert len(blank["fields"]) == 70
    assert {field["candidate_id"] for field in blank["fields"]
            if field["value_status"] == "unsupported"} == unsupported_ids
    supported_blank = [field for field in blank["fields"] if field["value_status"] == "blank"]
    assert len(supported_blank) == (59 if language == "en" else 57)
    supported_ids = {field["candidate_id"] for field in supported_blank}
    assert supported_ids.isdisjoint(unsupported_ids)

    fixed_text_values = {
        "xfa:00001": "Example", "xfa:00002": "Ada",
        "xfa:00004": "100 Main Street", "xfa:00005": "K1A0B1",
        "xfa:00006": "Example", "xfa:00007": "Alex",
        "xfa:00009": "200 Main Street", "xfa:00010": "K1A1B1",
    }
    values: dict[str, str] = {}
    for candidate_id in sorted(supported_ids):
        candidate = candidates[candidate_id]
        value_type = candidate["value_type_candidate"]
        if value_type == "text":
            value = fixed_text_values.get(candidate_id, "Example")
        elif value_type == "identifier":
            value = "000123456"
        elif value_type == "decimal":
            value = "123.45"
        elif value_type == "integer":
            value = "12"
        elif value_type == "date":
            value = "2026-04-21"
        else:
            raise AssertionError(f"unsupported writable type for {candidate_id}: {value_type}")
        values[candidate_id] = value
        localization = candidate["localization"]
        assert localization["language"] == language
        assert localization["description_candidate"]
        assert candidate["pdf_binding_status"] == "unique_widget_path_candidate"
        assert candidate["native_pdf_field_candidates"]
        assert candidate["widget_candidates"][0]["display_bbox"]

    request = tmp_path / f"t1032-all-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": localized["pdf_sha256"],
        "values": values,
    }, ensure_ascii=False), encoding="utf-8")
    output = tmp_path / f"t1032-all-{language}-filled.pdf"
    filled = cli(
        "fill-intake", "--pdf", pdf, "--database", database,
        "--request", request, "--output", output,
    )
    validate_contract(runtime_schema, filled)
    assert filled["status"] == "complete"
    assert filled["semantic_mapping_status"] == "review_required"
    assert {field["candidate_id"]: field["readback_value"]
            for field in filled["written"]} == values

    readback = cli(
        "read-intake", "--pdf", output, "--database", database,
        "--template-sha256", localized["pdf_sha256"],
    )
    validate_contract(runtime_schema, readback)
    observed = {field["candidate_id"]: field for field in readback["fields"]}
    assert {candidate_id: observed[candidate_id]["value"]
            for candidate_id in values} == values
    assert {candidate_id for candidate_id, field in observed.items()
            if field["value_status"] == "unsupported"} == unsupported_ids
    assert all(observed[candidate_id]["evidence"][0]["bbox"] for candidate_id in values)

    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        npm = shutil.which("npm")
        assert npm is not None, "CRA_PDFJS_RENDER=1 requires npm"
        render_fields = [
            {
                "field_name": candidates[candidate_id]["native_pdf_field_candidates"][0],
                "expected_value": value,
                "page_index": candidates[candidate_id]["widget_candidates"][0]["page_index"],
            }
            for candidate_id, value in values.items()
        ]
        render_request = tmp_path / f"t1032-all-{language}-render-fields.json"
        render_request.write_text(json.dumps(render_fields), encoding="utf-8")
        rendered = subprocess.run(
            [npm, "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--fields-json", str(render_request)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        appearance = json.loads(rendered.stdout)
        assert appearance["renderer"] == "Mozilla PDF.js"
        assert appearance["template_sha256"] == localized["pdf_sha256"]
        assert appearance["checked_field_count"] == len(values)
        assert appearance["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in appearance["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t1032_bilingual_written_rules_pair_without_executable_logic(tmp_path: Path) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t1032/source.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / "t1032-bilingual-rules.sqlite"
    hashes = {}
    for language in ("en", "fr"):
        localized = source["languages"][language]
        pdf = ROOT / localized["pdf_path"]
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        assert digest == localized["pdf_sha256"]
        intake = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
             "--database", str(database), "--form-id", "T1032", "--language", language],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        result = json.loads(intake.stdout)
        hashes[language] = result["sha256"]
        assert hashes[language] == digest

    paired = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-pdf-rule-pairs",
         "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(paired.stdout)
    schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-pdf-rule-pairs.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(schema, result)
    assert result["counts"]["english_rule_candidates"] > 0
    assert result["counts"]["french_rule_candidates"] > 0
    assert result["counts"]["paired_candidates"] > 0
    assert result["counts"]["paired_rules_with_field_candidates_both_languages"] > 0
    assert all(pair["review_status"] == "review_required"
               and pair["logic_status"] == "text_only"
               and pair["semantic_equivalence"] is False
               for pair in result["pairs"])
    assert all(pair["english"]["text"] and pair["french"]["text"]
               and pair["english"]["source_spans"]
               and pair["french"]["source_spans"]
               for pair in result["pairs"])
    assert any(
        reference["field_match_candidates"]
        and all(match["target_status"] == "unresolved"
                for match in reference["field_match_candidates"])
        for pair in result["pairs"]
        for rule in (pair["english"], pair["french"])
        for reference in rule["printed_reference_candidates"]
    )
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_bilingual_pdf_rule_pairs_v2 "
            "WHERE english_sha256=? AND french_sha256=?",
            (hashes["en"], hashes["fr"]),
        ).fetchone()[0] == result["counts"]["paired_candidates"]
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "filename"), [
    ("en", "t776-fill-25e.pdf"),
    ("fr", "t776-fill-25f.pdf"),
])
def test_t776_amount_lines_roundtrip_without_a_manifest(
    tmp_path: Path, language: str, filename: str,
) -> None:
    """Rental amounts and a line-linked Chart A table cell roundtrip bilingually."""
    pdf = ROOT / "data/sources/t1-inputs/t776" / language / filename
    database = tmp_path / f"t776-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T776", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fields = json.loads(described.stdout)["documents"][0]["field_candidates"]
    amounts = {
        identifier: next(field for field in fields
                         if field.get("printed_identifier") == identifier
                         and field["value_type_candidate"] == "decimal")
        for identifier in ("8141", "8299")
    }
    # Each expense line is printed three times for total, personal, and
    # short-term-rental values. The native XFA path distinguishes controls
    # that share a printed identifier.
    expense_lines = (
        "8521", "8690", "8710", "8810", "8860", "8871", "8960",
        "9060", "9180", "9200", "9220", "9270", "9281",
    )
    expense_columns = {
        (line, column): next(field for field in fields
                             if field["source_ref"].endswith(
                                 f"P4_Frm_Ln{line}_sf.P4_Frm_Ln{line}_inpt{column}"))
        for line in expense_lines
        for column in (1, 2, 3)
    }
    coowner_amount = next(field for field in fields
                          if field["source_ref"].endswith("P4_Frm_Ln2_sf.P4_Frm_Ln2_inpt"))
    net_income = next(field for field in fields
                      if field["source_ref"].endswith(
                          "P4_Frm_Ln9369_sf.P4_Frm_Ln9369_inpt"))
    chart_a_related_amount = next(
        field for field in fields
        if field["source_ref"].endswith(
            "ChrtA_Frm_table_row1.cell3.cell3" if language == "en"
            else "ChrtA_Frm_table_row1.cellule3.cellule3")
    )
    assert coowner_amount["identifier_kind"] == "amount"
    assert coowner_amount["printed_identifier"] == "2"
    assert coowner_amount["localization"]["description_candidate"].casefold().startswith(
        ("amount 2", "montant 2"))
    assert net_income["identifier_kind"] == "line"
    assert net_income["printed_identifier"] == "9369"
    assert net_income["value_type_candidate"] == "decimal"
    assert len(net_income["native_pdf_field_candidates"]) == 1
    assert net_income["widget_candidates"][0]["display_bbox"]
    assert net_income["review_status"] == "review_required"
    assert chart_a_related_amount["value_type_candidate"] == "decimal"
    assert chart_a_related_amount["localization"]["language"] == language
    assert chart_a_related_amount["localization"]["description_candidate"].casefold() == (
        "related portion of the total from line 9365 of part 4 (row 1)"
        if language == "en" else
        "partie correspondante du total de la ligne 9365 à la partie 4 (rangée 1)"
    )
    assert [(ref["identifier"], ref["reference_kind"], ref["review_status"])
            for ref in chart_a_related_amount["printed_reference_candidates"]] == [
                ("9365", "line", "review_required")
            ]
    assert len(chart_a_related_amount["native_pdf_field_candidates"]) == 1
    assert chart_a_related_amount["widget_candidates"][0]["display_bbox"]
    assert chart_a_related_amount["review_status"] == "review_required"
    assert coowner_amount["candidate_id"] != net_income["candidate_id"]
    for amount in amounts.values():
        assert amount["localization"]["language"] == language
        assert amount["localization"]["description_candidate"]
        assert len(amount["native_pdf_field_candidates"]) == 1
        assert amount["widget_candidates"][0]["display_bbox"]
        assert amount["review_status"] == "review_required"

    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    candidate_ids = [amount["candidate_id"] for amount in amounts.values()]
    candidate_ids.extend(field["candidate_id"] for field in expense_columns.values())
    candidate_ids.extend((coowner_amount["candidate_id"], net_income["candidate_id"],
                          chart_a_related_amount["candidate_id"]))
    assert len(set(candidate_ids)) == 44
    assert all(field["identifier_kind"] == "line"
               and field["printed_identifier"] == line
               and field["value_type_candidate"] == "decimal"
               and field["localization"]["language"] == language
               and field["widget_candidates"][0]["display_bbox"]
               and field["review_status"] == "review_required"
               for (line, _), field in expense_columns.items())
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(field["value_status"] == "blank" for field in blank_result["fields"])
    assert all(field["evidence"][0]["bbox"] for field in blank_result["fields"])

    values = {
        **dict(zip(candidate_ids[:2], ("1234.56", "789.01"), strict=True)),
        **{field["candidate_id"]: f"{100 + index}.{index:02d}"
           for index, field in enumerate(expense_columns.values())},
        coowner_amount["candidate_id"]: "456.78",
        net_income["candidate_id"]: "321.09",
        chart_a_related_amount["candidate_id"]: "875.32",
    }
    request = tmp_path / f"t776-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t776-{language}-filled.pdf"
    filled = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(filled.stdout)
    validate_contract(runtime_schema, result)
    assert result["semantic_mapping_status"] == "review_required"
    written = {field["candidate_id"]: field for field in result["written"]}
    assert {candidate_id: field["readback_value"]
            for candidate_id, field in written.items()} == values
    if os.environ.get("CRA_PDFJS_RENDER") == "1":
        npm = shutil.which("npm")
        assert npm is not None, "CRA_PDFJS_RENDER=1 requires npm"
        render_request = tmp_path / f"t776-{language}-render-fields.json"
        render_request.write_text(json.dumps([
            {"field_name": written[candidate_id]["native_pdf_field_name"],
             "expected_value": values[candidate_id],
             "page_index": written[candidate_id]["evidence"][0]["page_index"]}
            for candidate_id in candidate_ids
        ]), encoding="utf-8")
        rendered = subprocess.run(
            [npm, "run", "--silent", "render-batch-check", "--",
             "--baseline-pdf", str(pdf), "--pdf", str(output),
             "--fields-json", str(render_request)],
            cwd=ROOT / "tools/pdfjs-xfa-renderer", capture_output=True, text=True,
        )
        assert rendered.returncode == 0, rendered.stderr + rendered.stdout
        render_result = json.loads(rendered.stdout)
        assert render_result["renderer"] == "Mozilla PDF.js"
        assert render_result["checked_field_count"] == len(values)
        assert render_result["appearance_status"] == "all_expected_values_visible"
        assert all(field["visible"] for field in render_result["fields"])

    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    observed = json.loads(readback.stdout)
    validate_contract(runtime_schema, observed)
    assert {field["candidate_id"]: field["value"]
            for field in observed["fields"]} == values
    assert all(field["value_status"] == "present" for field in observed["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(("language", "filename"), [
    ("en", "t776-fill-25e.pdf"),
    ("fr", "t776-fill-25f.pdf"),
])
def test_t776_mixed_value_fields_roundtrip(
    tmp_path: Path, language: str, filename: str,
) -> None:
    """Exercise distinct non-money XFA types through generic intake and I/O."""
    pdf = ROOT / "data/sources/t1-inputs/t776" / language / filename
    database = tmp_path / f"t776-mixed-{language}.sqlite"
    intake = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--form-id", "T776", "--language", language],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    digest = json.loads(intake.stdout)["sha256"]
    described = subprocess.run(
        [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
         str(database), "--sha256", digest],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    fields = json.loads(described.stdout)["documents"][0]["field_candidates"]
    selected = {
        "name": next(f for f in fields if f["value_type_candidate"] == "text"
                      and f["source_ref"].endswith("P1_Frm_Ln1_Grp1_inpt")),
        **{
            f"rental_address_{row}": next(
                f for f in fields
                if f["value_type_candidate"] == "text"
                and (f"rental properties. row {row}" if language == "en"
                     else f"immeubles de location. rangée {row}")
                in f["localization"]["description_candidate"].casefold()
            )
            for row in (1, 2, 3)
        },
        "period_start": next(f for f in fields if f["value_type_candidate"] == "date"
                             and f["source_ref"].endswith(
                                 "P1_Frm_Ln3_Grp2_inpt1" if language == "en"
                                 else "P1_Frm_Ln3_Grp1_grp_inpt")),
        "final_year_yes": next(f for f in fields if f["value_type_candidate"] == "boolean"
                                and f["source_ref"].endswith(
                                    "P1_Frm_Ln3_Grp2_op.Yes" if language == "en"
                                    else "P1_Frm_Ln3_Grp2_rdb.Oui")),
        "final_year_no": next(f for f in fields if f["value_type_candidate"] == "boolean"
                               and f["source_ref"].endswith(
                                   "P1_Frm_Ln3_Grp2_op.No" if language == "en"
                                   else "P1_Frm_Ln3_Grp2_rdb.Non")),
        "equipment_details": next(
            f for f in fields
            if f["source_ref"].endswith(
                "PB_Frm_table_row1.cell2.cell2" if language == "en"
                else "PB_Frm_table_row1.cellule2")
        ),
        "equipment_total_cost": next(
            f for f in fields
            if f["source_ref"].endswith(
                "PB_Frm_table_row1.cell3.cell3" if language == "en"
                else "PB_Frm_table_row1.cellule3")
        ),
        "chart_a_related_amount": next(
            f for f in fields
            if f["source_ref"].endswith(
                "ChrtA_Frm_table_row1.cell3.cell3" if language == "en"
                else "ChrtA_Frm_table_row1.cellule3.cellule3")
        ),
    }
    expected_types = {"name": "text", "rental_address_1": "text",
                      "rental_address_2": "text", "rental_address_3": "text",
                      "period_start": "date", "final_year_yes": "boolean",
                      "final_year_no": "boolean", "equipment_details": "text",
                      "equipment_total_cost": "decimal",
                      "chart_a_related_amount": "decimal"}
    assert {key: field["value_type_candidate"] for key, field in selected.items()} == expected_types
    assert selected["equipment_details"]["localization"]["description_candidate"].casefold() == (
        "property details (row 1)" if language == "en"
        else "détails sur les biens (rangée 1)"
    )
    assert selected["equipment_total_cost"]["localization"]["description_candidate"].casefold() == (
        "total cost (row 1)" if language == "en" else "coût total (rangée 1)"
    )
    assert selected["chart_a_related_amount"]["localization"]["description_candidate"].casefold() == (
        "related portion of the total from line 9365 of part 4 (row 1)"
        if language == "en" else
        "partie correspondante du total de la ligne 9365 à la partie 4 (rangée 1)"
    )
    assert [(ref["identifier"], ref["reference_kind"], ref["review_status"])
            for ref in selected["chart_a_related_amount"]["printed_reference_candidates"]] == [
                ("9365", "line", "review_required")
            ]
    assert all(field["localization"]["language"] == language
               and field["localization"]["description_candidate"]
               and len(field["native_pdf_field_candidates"]) == 1
               and field["widget_candidates"][0]["display_bbox"]
               and field["review_status"] == "review_required"
               for field in selected.values())
    assert {field["source_ref"].rsplit(".", 1)[-1]: field["pdf_binding_status"]
            for field in (selected["final_year_yes"], selected["final_year_no"])} == {
                ("Yes" if language == "en" else "Oui"): "unique_widget_path_candidate",
                ("No" if language == "en" else "Non"): "unique_widget_path_candidate",
            }
    assert (selected["final_year_yes"]["native_pdf_field_candidates"]
            == selected["final_year_no"]["native_pdf_field_candidates"])
    assert (selected["final_year_yes"]["widget_candidates"][0]["control_index"]
            != selected["final_year_no"]["widget_candidates"][0]["control_index"])

    candidate_ids = [field["candidate_id"] for field in selected.values()]
    blank = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    runtime_schema = json.loads(
        (ROOT / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank_result = json.loads(blank.stdout)
    validate_contract(runtime_schema, blank_result)
    assert all(item["value_status"] == "blank" for item in blank_result["fields"])
    values = {
        selected["name"]["candidate_id"]: "Taylor Example",
        selected["rental_address_1"]["candidate_id"]: "123 First Street, Ottawa ON",
        selected["rental_address_2"]["candidate_id"]: "456 Second Street, Ottawa ON",
        selected["rental_address_3"]["candidate_id"]: "789 Third Street, Ottawa ON",
        selected["period_start"]["candidate_id"]: "2025-01-01",
        selected["final_year_yes"]["candidate_id"]: "true",
        selected["final_year_no"]["candidate_id"]: "false",
        selected["equipment_details"]["candidate_id"]: "Laptop computer",
        selected["equipment_total_cost"]["candidate_id"]: "1250.50",
        selected["chart_a_related_amount"]["candidate_id"]: "875.32",
    }
    request = tmp_path / f"t776-mixed-{language}-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest, "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t776-mixed-{language}-filled.pdf"
    subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    readback = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", digest,
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(readback.stdout)
    validate_contract(runtime_schema, result)
    assert {field["candidate_id"]: field["value"] for field in result["fields"]} == values
    assert all(field["value_status"] == "present" for field in result["fields"])
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t776_bilingual_written_rules_pair_without_executable_logic(
    tmp_path: Path,
) -> None:
    source = json.loads(
        (ROOT / "data/sources/t1-inputs/t776/source.json")
        .read_text(encoding="utf-8")
    )
    database = tmp_path / "t776-bilingual-rules.sqlite"
    hashes = {}
    rule_counts = {"en": 26, "fr": 27}
    for language in ("en", "fr"):
        localized = source["languages"][language]
        pdf = ROOT / localized["pdf_path"]
        digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
        assert digest == localized["pdf_sha256"]
        intake = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
             "--database", str(database), "--form-id", "T776", "--language", language],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        hashes[language] = json.loads(intake.stdout)["sha256"]
        assert hashes[language] == digest
        described = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        document = json.loads(described.stdout)["documents"][0]
        assert len(document["pdf_rule_candidates"]) == rule_counts[language]
        assert all(rule["language"] == language
                   and rule["review_status"] == "review_required"
                   and rule["logic_status"] == "text_only"
                   and rule["source_spans"]
                   for rule in document["pdf_rule_candidates"])

    paired = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-pdf-rule-pairs",
         "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    result = json.loads(paired.stdout)
    schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-pdf-rule-pairs.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(schema, result)
    assert result["counts"] == {
        "ambiguous_signatures": 1,
        "english_field_match_candidates": 6,
        "english_rule_candidates": 26,
        "french_field_match_candidates": 6,
        "french_rule_candidates": 27,
        "paired_candidates": 4,
        "paired_rules_with_field_candidates_both_languages": 4,
        "unpaired_english_candidates": 22,
        "unpaired_french_candidates": 23,
    }
    assert all(pair["review_status"] == "review_required"
               and pair["logic_status"] == "text_only"
               and pair["semantic_equivalence"] is False
               and pair["english"]["source_spans"]
               and pair["french"]["source_spans"]
               for pair in result["pairs"])
    assert all(match["target_status"] == "unresolved"
               for pair in result["pairs"]
               for rule in (pair["english"], pair["french"])
               for reference in rule["printed_reference_candidates"]
               for match in reference["field_match_candidates"])

    xfa_paired = subprocess.run(
        [sys.executable, "-m", "cra_forms", "suggest-bilingual-xfa-pairs",
         "--english-sha256", hashes["en"], "--french-sha256", hashes["fr"],
         "--database", str(database)],
        cwd=ROOT, capture_output=True, text=True, check=True,
    )
    xfa_crosswalk = json.loads(xfa_paired.stdout)
    xfa_schema = json.loads(
        (ROOT / "cra_forms/schemas/bilingual-xfa-pairs.schema.json")
        .read_text(encoding="utf-8")
    )
    validate_contract(xfa_schema, xfa_crosswalk)
    area_a_cell = next(
        pair for pair in xfa_crosswalk["pairs"]
        if pair["english_candidate"] and pair["french_candidate"]
        and pair["english_candidate"]["template_path"].endswith(
            "AreaA_Frm_table1_row1.cell1")
        and pair["french_candidate"]["template_path"].endswith(
            "AreaA_Frm_table1_row1.cellule1")
    )
    assert area_a_cell["pairing_status"] == "unique_xfa_component_alias_match_requires_review"
    assert area_a_cell["pairing_basis"] == "localized_xfa_component_alias"
    assert area_a_cell["review_status"] == "review_required"
    assert area_a_cell["semantic_equivalence_asserted"] is False
    assert xfa_crosswalk["counts"]["unique_xfa_component_alias_match_requires_review"] == 212
    assert xfa_crosswalk["counts"]["missing_path_counterpart"] == 360

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_bilingual_pdf_rule_pairs_v2 "
            "WHERE english_sha256=? AND french_sha256=?",
            (hashes["en"], hashes["fr"]),
        ).fetchone()[0] == 4
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_t776_and_t1032_manifests_load_into_a_bilingual_review_catalog(
    tmp_path: Path,
) -> None:
    database = tmp_path / "t1-supporting-catalog.sqlite"
    for form_id in ("T776", "T1032"):
        for language in ("en", "fr"):
            source = json.loads(
                (ROOT / f"data/sources/t1-inputs/{form_id.lower()}/source.json")
                .read_text(encoding="utf-8")
            )
            localized = source["languages"][language]
            suffix = "e" if language == "en" else "f"
            base = ROOT / f"data/sources/t1-inputs/{form_id.lower()}/{language}/{form_id.lower()}-fill-25{suffix}"
            manifest_path = base.with_suffix(".manifest.json")
            completed = subprocess.run(
                [
                    sys.executable, "-m", "cra_forms", "ingest",
                    "--manifest", str(manifest_path), "--pdf", str(base.with_suffix(".pdf")),
                    "--database", str(database),
                ],
                check=True,
                capture_output=True,
                text=True,
                cwd=ROOT,
            )
            result = json.loads(completed.stdout)
            assert result["sha256"] == localized["pdf_sha256"]
            assert result["status"] == "catalogued_review_required"
            assert result["read_ready"] is True
            assert result["fill_ready"] is True

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute(
            "SELECT form_id,family,role FROM forms ORDER BY form_id"
        ).fetchall() == [
            ("T1032", "T1", "supporting_input"),
            ("T776", "T1", "supporting_input"),
        ]
        assert db.execute(
            "SELECT edition_id,language FROM edition_localizations "
            "ORDER BY edition_id,language"
        ).fetchall() == [
            ("T1032-2025", "en"),
            ("T1032-2025", "fr"),
            ("T776-2025", "en"),
            ("T776-2025", "fr"),
        ]
        assert db.execute(
            "SELECT edition_id,language,capability,status FROM edition_capabilities "
            "WHERE capability IN ('read','fill') ORDER BY edition_id,language,capability"
        ).fetchall() == [
            (edition, language, capability, "supported")
            for edition in ("T1032-2025", "T776-2025")
            for language in ("en", "fr")
            for capability in ("fill", "read")
        ]
        assert db.execute(
            "SELECT form_id,normalization_status,count(*) FROM semantic_fields "
            "GROUP BY form_id,normalization_status ORDER BY form_id,normalization_status"
        ).fetchall() == [
            ("T1032", "candidate", 59),
            ("T776", "candidate", 462),
        ]
        assert {
            row[0] for row in db.execute(
                "SELECT DISTINCT printed_identifier FROM semantic_fields "
                "WHERE form_id='T1032' AND identifier_kind='line' "
                "AND printed_identifier IN ('22','68020','68025','68026','68030','68040','68050')"
            )
        } == {"22", "68020", "68025", "68026", "68030", "68040", "68050"}
        assert db.execute(
            "SELECT s.value_type,count(DISTINCT b.sha256) "
            "FROM semantic_fields s LEFT JOIN field_bindings b USING(field_id) "
            "WHERE s.form_id='T1032' AND s.identifier_kind='line' "
            "AND s.printed_identifier='68030' AND s.occurrence=0 "
            "GROUP BY s.value_type ORDER BY s.value_type"
        ).fetchall() == [("integer", 2)]
        assert db.execute(
            "SELECT printed_identifier FROM semantic_fields "
            "WHERE form_id='T776' AND identifier_kind='amount' "
            "ORDER BY printed_identifier"
        ).fetchall() == [(str(amount),) for amount in range(1, 8)]
        assert db.execute(
            "SELECT printed_identifier FROM semantic_fields "
            "WHERE form_id='T776' AND identifier_kind='amount_code' "
            "ORDER BY printed_identifier"
        ).fetchall() == [(code,) for code in ("A", "B", "C", "I")]
        assert db.execute(
            "SELECT printed_identifier FROM semantic_fields "
            "WHERE form_id='T1032' AND identifier_kind='field_key' "
            "ORDER BY printed_identifier"
        ).fetchall() == [(key,) for key in (
            "receiving_spouse_first_name", "receiving_spouse_home_address",
            "receiving_spouse_last_name", "receiving_spouse_postal_code",
            "receiving_spouse_signature_date", "receiving_spouse_sin",
            "transferring_spouse_first_name", "transferring_spouse_home_address",
            "transferring_spouse_last_name", "transferring_spouse_postal_code",
            "transferring_spouse_signature_date", "transferring_spouse_sin",
        )]
        assert {
            row[0] for row in db.execute(
                "SELECT printed_identifier FROM semantic_fields "
                "WHERE form_id='T776' AND identifier_kind='line' "
                "AND printed_identifier IN ('9366','9367','9923','9924','9925','9926',"
                "'9927','9928','9947','9948')"
            )
        } == {"9366", "9367", "9923", "9924", "9925", "9926", "9927", "9928", "9947", "9948"}
        assert {
            row[0] for row in db.execute(
                "SELECT printed_identifier FROM semantic_fields "
                "WHERE form_id='T776' AND identifier_kind='line' "
                "AND printed_identifier IN ('9365','9936','9943','9945','9949','9974')"
            )
        } == {"9365", "9936", "9943", "9945", "9949", "9974"}
        assert db.execute(
            "SELECT printed_identifier,occurrence,value_type FROM semantic_fields "
            "WHERE form_id='T776' AND identifier_kind='line' "
            "AND printed_identifier IN ('8521','8690','8710','8810','8860','8871',"
            "'8960','9060','9180','9200','9220','9270','9281') "
            "ORDER BY printed_identifier,occurrence"
        ).fetchall() == [
            (line, occurrence, "decimal")
            for line in (
                "8521", "8690", "8710", "8810", "8860", "8871", "8960",
                "9060", "9180", "9200", "9220", "9270", "9281",
            )
            for occurrence in (0, 1, 2)
        ]
        assert db.execute(
            "SELECT s.form_id,l.language,count(*) FROM field_localizations l "
            "JOIN semantic_fields s USING(field_id) "
            "GROUP BY s.form_id,l.language ORDER BY s.form_id,l.language"
        ).fetchall() == [
            ("T1032", "en", 59),
            ("T1032", "fr", 59),
            ("T776", "en", 462),
            ("T776", "fr", 462),
        ]
        assert db.execute(
            "SELECT s.form_id,l.language,count(DISTINCT b.field_id) "
            "FROM field_bindings b JOIN field_localizations l "
            "ON l.field_id=b.field_id AND l.sha256=b.sha256 "
            "JOIN semantic_fields s USING(field_id) WHERE s.form_id='T776' "
            "GROUP BY s.form_id,l.language ORDER BY l.language"
        ).fetchall() == [("T776", "en", 462), ("T776", "fr", 462)]
        assert db.execute(
            "SELECT printed_identifier,value_type FROM semantic_fields "
            "WHERE form_id='T776' AND identifier_kind='field_key' "
            "ORDER BY printed_identifier"
        ).fetchall() == sorted([
            ("capital_cost_allowance_area_a_amount_ii", "decimal"),
            ("capital_cost_allowance_area_a_class_number_row_1", "text"),
            ("capital_cost_allowance_area_a_cost_of_additions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_dieps_cost_of_additions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_1", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_1", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_1", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_1", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_1", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_1", "decimal"),
            ("capital_cost_allowance_area_a_half_year_rule_adjustment_row_1", "decimal"),
            ("capital_cost_allowance_area_a_base_amount_for_cca_row_1", "decimal"),
            ("capital_cost_allowance_area_a_cca_rate_row_1", "percentage"),
            ("capital_cost_allowance_area_a_available_cca_for_year_row_1", "decimal"),
            ("capital_cost_allowance_area_a_non_compliant_cca_amount_row_1", "decimal"),
            ("capital_cost_allowance_area_a_cca_claim_for_year_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_end_of_year_row_1", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_2", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_2", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_2", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_2", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_2", "decimal"),
            ("capital_cost_allowance_area_a_half_year_rule_adjustment_row_2", "decimal"),
            ("capital_cost_allowance_area_a_base_amount_for_cca_row_2", "decimal"),
            ("capital_cost_allowance_area_a_cca_rate_row_2", "percentage"),
            ("capital_cost_allowance_area_a_available_cca_for_year_row_2", "decimal"),
            ("capital_cost_allowance_area_a_non_compliant_cca_amount_row_2", "decimal"),
            ("capital_cost_allowance_area_a_cca_claim_for_year_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_end_of_year_row_2", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_after_immediate_expensing_row_3", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_aiips_or_zevs_before_2025_row_3", "decimal"),
            ("capital_cost_allowance_area_a_remaining_additions_riips_or_zevs_after_2024_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_immediate_expensing_row_3", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_aiips_zevs_before_2025_row_3", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_adjustment_for_riips_zevs_after_2024_row_3", "decimal"),
            ("capital_cost_allowance_area_a_half_year_rule_adjustment_row_3", "decimal"),
            ("capital_cost_allowance_area_a_base_amount_for_cca_row_3", "decimal"),
            ("capital_cost_allowance_area_a_cca_rate_row_3", "percentage"),
            ("capital_cost_allowance_area_a_available_cca_for_year_row_3", "decimal"),
            ("capital_cost_allowance_area_a_non_compliant_cca_amount_row_3", "decimal"),
            ("capital_cost_allowance_area_a_cca_claim_for_year_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_end_of_year_row_3", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_of_dieps_row_1", "decimal"),
            ("capital_cost_allowance_area_a_ucc_start_of_year_row_1", "decimal"),
            ("capital_cost_allowance_area_a_class_number_row_2", "text"),
            ("capital_cost_allowance_area_a_cost_of_additions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_dieps_cost_of_additions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_2", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_of_dieps_row_2", "decimal"),
            ("capital_cost_allowance_area_a_ucc_start_of_year_row_2", "decimal"),
            ("capital_cost_allowance_area_a_class_number_row_3", "text"),
            ("capital_cost_allowance_area_a_cost_of_additions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_dieps_cost_of_additions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_dieps_proceeds_of_dispositions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_immediate_expensing_for_dieps_row_3", "decimal"),
            ("capital_cost_allowance_area_a_proceeds_of_dispositions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_after_additions_and_dispositions_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_of_dieps_row_3", "decimal"),
            ("capital_cost_allowance_area_a_ucc_start_of_year_row_3", "decimal"),
            *[
                (
                    f"capital_cost_allowance_area_a_{suffix}_row_{row}",
                    "text" if column == 1 else ("percentage" if column == 20 else "decimal"),
                )
                for row in (4, 5, 6)
                for column, suffix in enumerate((
                    "class_number", "ucc_start_of_year", "cost_of_additions",
                    "dieps_cost_of_additions", "proceeds_of_dispositions",
                    "dieps_proceeds_of_dispositions", "ucc_after_additions_and_dispositions",
                    "ucc_of_dieps", "immediate_expensing_for_dieps",
                    "remaining_additions_after_immediate_expensing",
                    "remaining_additions_aiips_or_zevs_before_2025",
                    "remaining_additions_riips_or_zevs_after_2024",
                    "ucc_after_immediate_expensing",
                    "proceeds_of_dispositions_to_reduce_aiip_riip_zev_additions",
                    "ucc_adjustment_for_aiips_zevs_before_2025",
                    "proceeds_of_dispositions_to_reduce_riip_zev_additions_after_2024",
                    "ucc_adjustment_for_riips_zevs_after_2024", "half_year_rule_adjustment",
                    "base_amount_for_cca", "cca_rate", "available_cca_for_year",
                    "non_compliant_cca_amount", "cca_claim_for_year", "ucc_end_of_year",
                ), start=1)
            ],
            *[
                (
                    f"capital_cost_allowance_area_{area}_{category}_additions_{suffix}_row_{row}",
                    "text" if column in {1, 2} else "decimal",
                )
                for area, category in (("b", "equipment"), ("c", "building"))
                for row in range(1, 4)
                for column, suffix in enumerate((
                    "class_number", "property_details", "total_cost",
                    "personal_portion", "rental_portion",
                ), start=1)
            ],
            *[
                (
                    f"capital_cost_allowance_area_{area}_{category}_dispositions_{suffix}_row_{row}",
                    "text" if column in {1, 2} else "decimal",
                )
                for area, category in (("d", "equipment"), ("e", "building"))
                for row in range(1, 4)
                for column, suffix in enumerate((
                    "class_number", "property_details", "proceeds_of_disposition",
                    "personal_portion", "rental_portion",
                ), start=1)
            ],
            *[
                (f"t776_short_term_rental_chart_a_{suffix}_row_{row}", value_type)
                for row in range(1, 10)
                for suffix, value_type in (
                    ("rental_property_address", "text"),
                    ("rental_property_unit_number", "text"),
                    ("related_line_9365_amount", "decimal"),
                    ("non_compliant_short_term_rental_days", "integer"),
                    ("short_term_rental_days", "integer"),
                    ("non_compliant_amount", "decimal"),
                )
            ],
            *[
                (f"t776_capital_cost_allowance_chart_b_{suffix}_row_{row}", value_type)
                for row in range(1, 10)
                for suffix, value_type in (
                    ("class_number", "text"),
                    ("rental_property_address", "text"),
                    ("rental_property_unit_number", "text"),
                    ("related_available_cca_amount", "decimal"),
                    ("non_compliant_short_term_rental_days", "integer"),
                    ("short_term_rental_days", "integer"),
                    ("non_compliant_amount", "decimal"),
                )
            ],
            ("area_g_total_percentage_assigned", "percentage"),
            ("area_g_allocated_immediate_expensing_limit_amount", "decimal"),
            ("area_g_associated_with_eligible_person_or_partnership", "boolean"),
            *[
                (f"area_g_agreement_allocation_{suffix}_row_{row}", value_type)
                for row in range(1, 9)
                for suffix, value_type in (
                    ("eligible_person_or_partnership_name", "text"),
                    ("identification_number", "text"),
                    ("allocated_percentage", "percentage"),
                )
            ],
            ("co_owner_1_name_address", "text"),
            ("co_owner_1_net_income_share", "decimal"),
            ("co_owner_1_ownership_percentage", "percentage"),
            ("co_owner_2_name_address", "text"),
            ("co_owner_2_net_income_share", "decimal"),
            ("co_owner_2_ownership_percentage", "percentage"),
            ("co_owner_3_name_address", "text"),
            ("co_owner_3_net_income_share", "decimal"),
            ("co_owner_3_ownership_percentage", "percentage"),
            ("fiscal_period_end_year", "year"),
            ("fiscal_period_end_month_day", "month_day"),
            ("industry_code", "identifier"),
            ("rental_operation_final_year", "boolean"),
            ("fiscal_period_start_date", "date"),
            ("partnership_business_number", "identifier"),
            ("partnership_percentage", "percentage"),
            ("rental_property_1_address", "text"),
            ("rental_property_1_gross_rents_all_units", "decimal"),
            ("rental_property_1_gross_rents_short_term_rentals", "decimal"),
            ("rental_property_1_unit_count", "integer"),
            ("rental_property_2_address", "text"),
            ("rental_property_2_gross_rents_all_units", "decimal"),
            ("rental_property_2_gross_rents_short_term_rentals", "decimal"),
            ("rental_property_2_unit_count", "integer"),
            ("rental_property_3_address", "text"),
            ("rental_property_3_gross_rents_all_units", "decimal"),
            ("rental_property_3_gross_rents_short_term_rentals", "decimal"),
            ("rental_property_3_unit_count", "integer"),
            ("tax_preparer_address", "text"),
            ("tax_preparer_business_number", "identifier"),
            ("tax_preparer_city", "text"),
            ("tax_preparer_name", "text"),
            ("tax_preparer_postal_code", "text"),
            ("tax_preparer_province_or_territory", "text"),
            ("tax_shelter_identification_number", "identifier"),
            ("taxpayer_address", "text"),
            ("taxpayer_city", "text"),
            ("taxpayer_name", "text"),
            ("taxpayer_postal_code", "text"),
            ("taxpayer_province_or_territory", "text"),
            ("taxpayer_sin", "identifier"),
        ])
        assert db.execute(
            "SELECT count(*) FROM field_localizations "
            "WHERE localization_status='source_label_candidate' "
            "AND trim(description)<>''"
              ).fetchone() == (1042,)
        assert db.execute(
            "SELECT count(*) FROM semantic_fields "
            "WHERE normalization_status<>'candidate'"
        ).fetchone() == (0,)
