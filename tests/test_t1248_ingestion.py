"""T1248's complete bilingual residency-status PDF path."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form

ROOT = Path(__file__).parents[1]
FIXTURES = {"en": "e", "fr": "f"}
OPTION_VALUES = ["1", "2", "5"]
OPTION_LABELS = {
    "en": ["Non-resident of Canada", "Deemed non-resident of Canada", "Factual resident of Canada"],
    "fr": ["Non-résident du Canada", "Résident réputé du Canada", "Résident de fait du Canada"],
}
INSTRUCTIONS = {
    "en": "Tick the box below that applies to you.",
    "fr": "Cochez la case ci-dessous qui s'applique à votre situation.",
}


def _cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *map(str, args)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t1248_bilingual_public_cli_read_fill_and_geometry(tmp_path, language):
    suffix = FIXTURES[language]
    manifest_path = ROOT / f"data/sources/t1248/t1248-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"t1248-{language}.sqlite"

    ingested = _cli(
        "ingest", "--manifest", manifest_path, "--pdf", pdf_path, "--database", database,
    )
    assert ingested.returncode == 0, ingested.stderr
    ingest_result = json.loads(ingested.stdout)
    assert ingest_result["read_ready"] is True
    assert ingest_result["fill_ready"] is True

    described = _cli(
        "describe", "--form", "T1248", "--edition", "T1248-2025",
        "--language", language, "--database", database,
    )
    assert described.returncode == 0, described.stderr
    contract = json.loads(described.stdout)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    artifact = contract["artifacts"][0]
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    field, = [
        item for item in contract["semantic_fields"]
        if item["identifier_kind"] == "line" and item["printed_identifier"] == "17700"
    ]
    assert field["field_id"] == "T1248:T1248-2025:line:17700:0:enum"
    assert field["description"] == (
        "Your residency status" if language == "en" else "Votre statut de résidence"
    )
    assert field["filling_instructions"] == INSTRUCTIONS[language]
    assert [item["option_value"] for item in field["options"]] == OPTION_VALUES
    assert [item["option_label"] for item in field["options"]] == OPTION_LABELS[language]
    assert all(item["mapping_status"] == "verified_repeated_checkbox_enum" for item in field["options"])
    assert len(field["widgets"]) == 3
    assert [item["appearance_states"] for item in field["widgets"]] == [
        ["/1", "/Off"], ["/2", "/Off"], ["/5", "/Off"],
    ]
    expected_x = 534.002 if language == "en" else 533.999
    assert [[item[key] for key in ("x0", "y0", "x1", "y1")] for item in field["widgets"]] == [
        [expected_x, 619.501, expected_x + 9, 628.501],
        [expected_x, 598.502, expected_x + 9, 607.502],
        [expected_x, 577.503, expected_x + 9, 586.503],
    ]
    assert all(
        item["page_index"] == 0
        and item["coordinate_space"] == "pdf_user_space_bottom_left_points"
        and item["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        for item in field["widgets"]
    )
    assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
    assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0

    blank = _cli(
        "read", "--pdf", pdf_path, "--database", database,
        "--form", "T1248", "--edition", "T1248-2025", "--language", language,
        "--field", field["field_id"],
    )
    assert blank.returncode == 0, blank.stderr
    blank_result = json.loads(blank.stdout)
    assert blank_result["fields"][0]["value_status"] == "blank"
    assert len(blank_result["fields"][0]["evidence"]) == 3

    for option_index, value in enumerate(OPTION_VALUES):
        values_path = tmp_path / f"values-{language}-{value}.json"
        values_path.write_text(json.dumps({field["field_id"]: value}), encoding="utf-8")
        output_pdf = tmp_path / f"filled-{language}-{value}.pdf"
        filled = _cli(
            "fill", "--template", pdf_path, "--values", values_path,
            "--output", output_pdf, "--database", database,
            "--form", "T1248", "--edition", "T1248-2025", "--language", language,
        )
        assert filled.returncode == 0, filled.stderr
        fill_result = json.loads(filled.stdout)
        assert fill_result["readback"] == {field["field_id"]: value}
        readback = _cli(
            "read", "--pdf", output_pdf, "--database", database,
            "--form", "T1248", "--edition", "T1248-2025", "--language", language,
            "--field", field["field_id"],
        )
        assert readback.returncode == 0, readback.stderr
        observed = json.loads(readback.stdout)["fields"][0]
        assert observed["value"] == value
        assert observed["value_status"] == "present"
        states = [item["state"] for item in observed["raw_value"]["pdf_widgets"]]
        assert states == [f"/{value}" if index == option_index else "/Off"
                          for index, value in enumerate(OPTION_VALUES)]

    invalid_values = tmp_path / f"invalid-{language}.json"
    invalid_values.write_text(json.dumps({field["field_id"]: "resident"}), encoding="utf-8")
    rejected_output = tmp_path / f"rejected-{language}.pdf"
    rejected = _cli(
        "fill", "--template", pdf_path, "--values", invalid_values,
        "--output", rejected_output, "--database", database,
        "--form", "T1248", "--edition", "T1248-2025", "--language", language,
    )
    assert rejected.returncode != 0
    assert json.loads(rejected.stderr)["error"]["code"] == "INVALID_INPUT"
    assert not rejected_output.exists()


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
@pytest.mark.parametrize(("option_index", "value"), list(enumerate(OPTION_VALUES)))
def test_t1248_residency_status_selection_renders_in_pdfjs(
    tmp_path, language, suffix, option_index, value,
):
    manifest_path = ROOT / f"data/sources/t1248/t1248-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")
    database = tmp_path / f"t1248-render-{language}.sqlite"
    ingest_pdf(pdf_path, manifest, database)
    contract = describe_form(database, "T1248", language, manifest["edition"])
    field, = [item for item in contract["semantic_fields"] if item["printed_identifier"] == "17700"]
    output_pdf = tmp_path / f"t1248-{language}-{value}.pdf"
    fill_form(
        pdf_path, {field["field_id"]: value}, output_pdf, database,
        "T1248", manifest["edition"], language,
    )
    fields_json = tmp_path / f"expected-{language}-{value}.json"
    fields_json.write_text(json.dumps([{
        "field_names": [widget["field_name"] for widget in field["widgets"]],
        "expected_selected_index": option_index,
        "page_index": 0,
    }]), encoding="utf-8")
    rendered = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf_path), "--pdf", str(output_pdf),
            "--fields-json", str(fields_json),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert rendered.returncode == 0, rendered.stderr
    report = json.loads(rendered.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["fields"][0]["visible"] is True
    assert report["fields"][0]["checked_indices"] == [option_index]
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
