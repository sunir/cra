"""The generic XFA review path maps and roundtrips a bilingual CRA form slice."""

from __future__ import annotations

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
from cra_forms.xfa_mapping_draft import draft_xfa_mapping_proposal
from cra_forms.xfa_mapping_review import (
    merge_reviewed_xfa_fragment,
    review_xfa_mapping_proposal,
)
from cra_forms.xfa_mapping_reuse import suggest_bilingual_xfa_mapping_reuse


ROOT = Path(__file__).parents[1]
SOURCE = ROOT / "data/sources/t5013sch52"
EVIDENCE = ROOT / "specs/evidence"
EDITION = "T5013SCH52-2023"
REVIEWER = "codex-source-evidence-review-2026-10-20"


def _cli(*args: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cra_forms", *map(str, args)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


def _review_manifest(manifest: dict, proposal: dict, language: str) -> dict:
    evidence = json.loads(
        (EVIDENCE / f"t5013sch52-xfa-review-{language}.json").read_text(encoding="utf-8")
    )
    assert evidence["source_sha256"] == manifest["sha256"]
    assert evidence["form_id"] == manifest["form_id"]
    assert evidence["edition"] == manifest["edition"]
    assert evidence["language"] == language
    fragment = review_xfa_mapping_proposal(
        proposal, evidence["reviewer"], evidence["decisions"],
    )
    return merge_reviewed_xfa_fragment(manifest, fragment)


def _value_for(field: dict, ordinal: int) -> str:
    if field["value_type"] == "date":
        return "2023-12-31"
    if field["value_type"] == "decimal":
        return f"{100 + ordinal}.25"
    if field["printed_identifier"] == "partnership_account_number_last_four_digits":
        return "6789"
    if field["printed_identifier"] == "100":
        return "123456789"
    if field["printed_identifier"] == "200":
        return "987654321"
    if field["printed_identifier"] == "300":
        return f"12345678{field['occurrence']}"
    if field["printed_identifier"] == "400":
        return "987654321"
    if field["value_type"] == "identifier":
        return "123456789"
    return "Example Partnership"


def test_discovered_bilingual_xfa_fields_flow_from_pdf_to_review_to_fill_and_read(tmp_path):
    raw_database = tmp_path / "t5013sch52-raw.sqlite"
    source_manifests = {}
    source_pdfs = {}
    pinned_manifests = {}

    # Start only from the pinned CRA PDFs and structural manifests. This does
    # not depend on the checked-in catalog or any model-generated data.
    for language in ("en", "fr"):
        stem = f"T5013SCH52-2023-{language}"
        pinned = json.loads((SOURCE / f"{stem}.manifest.json").read_text(encoding="utf-8"))
        pinned_manifests[language] = pinned
        expected_mapping_count = 61 if language == "en" else 62
        assert len(pinned["xfa_field_mappings"]) == expected_mapping_count
        assert pinned["mapping_review_evidence"] == (
            f"specs/evidence/t5013sch52-xfa-review-{language}.json"
        )
        manifest = {
            key: value for key, value in pinned.items()
            if key not in {"xfa_field_mappings", "capability_scope", "mapping_review_evidence"}
        }
        pdf = SOURCE / f"{stem}.pdf"
        result = ingest_pdf(pdf, manifest, raw_database)
        assert result["has_xfa"] is True
        assert result["xfa_field_count"] == 124
        assert result["widget_count"] == 120
        assert result["read_ready"] is False
        assert result["fill_ready"] is False
        source_manifests[language] = manifest
        source_pdfs[language] = pdf

    proposals = {
        language: draft_xfa_mapping_proposal(raw_database, manifest["sha256"])
        for language, manifest in source_manifests.items()
    }
    reviewed_manifests = {
        "en": _review_manifest(source_manifests["en"], proposals["en"], "en"),
    }

    # French reuses only uniquely matched English field meanings. Remaining
    # approved French fields have explicit localized review evidence.
    reuse = suggest_bilingual_xfa_mapping_reuse(
        reviewed_manifests["en"], proposals["fr"], proposals["en"],
    )
    assert reuse["counts"] == {"mapping_suggestions": 43, "unresolved_candidates": 72}
    assert all(
        item["match_method"] == "unique_same_page_widget_geometry"
        and item["geometry_max_edge_delta_points"] <= 10
        for item in reuse["suggestions"]
    )
    reviewed_manifests["fr"] = _review_manifest(
        source_manifests["fr"], proposals["fr"], "fr",
    )
    french_evidence = json.loads(
        (EVIDENCE / "t5013sch52-xfa-review-fr.json").read_text(encoding="utf-8")
    )
    french_approvals = {
        item["template_path"] for item in french_evidence["decisions"]
        if item["decision"] == "approve"
    }
    assert {item["template_path"] for item in reuse["suggestions"]} <= french_approvals
    assert len(french_approvals - {item["template_path"] for item in reuse["suggestions"]}) == 19

    final_database = tmp_path / "reviewed-t5013sch52.sqlite"
    for language in ("en", "fr"):
        reviewed_by_path = {
            item["template_path"]: item
            for item in reviewed_manifests[language]["xfa_field_mappings"]
        }
        pinned_by_path = {
            item["template_path"]: item
            for item in pinned_manifests[language]["xfa_field_mappings"]
        }
        assert reviewed_by_path == pinned_by_path
        reviewed_manifest_path = tmp_path / f"{language}-reviewed.manifest.json"
        reviewed_manifest_path.write_text(
            json.dumps(reviewed_manifests[language], ensure_ascii=False), encoding="utf-8",
        )
        if language == "fr":
            # Simulate a prior review that typed a multi-format provincial ID
            # as an identifier. Re-ingestion must replace that path binding.
            stale = json.loads(reviewed_manifest_path.read_text(encoding="utf-8"))
            stale_mapping = next(
                item for item in stale["xfa_field_mappings"]
                if item.get("printed_identifier") == "300"
                and item.get("occurrence") == 0
            )
            stale_mapping["value_type"] = "identifier"
            stale_path = tmp_path / "fr-stale-reviewed.manifest.json"
            stale_path.write_text(json.dumps(stale, ensure_ascii=False), encoding="utf-8")
            stale_ingest = _cli(
                "ingest", "--manifest", stale_path,
                "--pdf", source_pdfs[language], "--database", final_database,
            )
            assert stale_ingest.returncode == 0, stale_ingest.stderr
        ingested = _cli(
            "ingest", "--manifest", reviewed_manifest_path,
            "--pdf", source_pdfs[language], "--database", final_database,
        )
        assert ingested.returncode == 0, ingested.stderr
        result = json.loads(ingested.stdout)
        # A reviewed tax-data slice is not evidence that every widget/control
        # in the PDF has been classified.
        assert result["read_ready"] is False
        assert result["fill_ready"] is False

        contract = describe_form(final_database, "T5013SCH52", language, EDITION)
        assert len(contract["semantic_fields"]) == 109
        coverage = contract["artifacts"][0]["coverage"]
        assert coverage["counts"]["unclassified_widgets"] == 0
        assert coverage["counts"]["unclassified_pdf_fields"] == 0
        assert coverage["counts"]["unclassified_xfa_fields"] == 0
        assert coverage["accounting_status"] == "complete"
        assert coverage["semantic_coverage_status"] == "complete"
        mapped_paths = {item["template_path"] for item in reviewed_manifests[language]["xfa_field_mappings"]}
        fields = [
            field for field in contract["semantic_fields"]
            if field.get("source_template_path") in mapped_paths
        ]
        expected_mapping_count = 61 if language == "en" else 62
        assert len(fields) == expected_mapping_count
        if language == "fr":
            assert not any(
                field.get("printed_identifier") == "300"
                and field.get("occurrence") == 0
                and field.get("value_type") == "identifier"
                for field in contract["semantic_fields"]
            )
        candidate_by_path = {
            item["template_path"]: item for item in proposals[language]["mappings"]
        }
        values = {}
        for index, field in enumerate(fields):
            candidate = candidate_by_path[field["source_template_path"]]
            assert field["description"] == candidate["accessible_label"]
            assert field["description"]
            assert field["binding_status"] == "candidate"
            assert len(field["widgets"]) == 1
            widget = field["widgets"][0]
            assert len((widget["x0"], widget["y0"], widget["x1"], widget["y1"])) == 4
            assert widget["coordinate_space"] == "pdf_user_space_bottom_left_points"
            values[field["field_id"]] = _value_for(field, index)

        filing_type = next(
            field for field in contract["semantic_fields"]
            if field["identifier_kind"] == "field_key"
            and field["printed_identifier"] == "filing_type"
        )
        expected_choices = {"en": {"2", "4"}, "fr": {"1", "2"}}[language]
        expected_options = {
            "en": [("2", "Original"), ("4", "Amended")],
            "fr": [("1", "Originale"), ("2", "Modifiée")],
        }[language]
        assert filing_type["value_type"] == "enum"
        assert {choice["option_value"] for choice in filing_type["options"]} == expected_choices
        assert [
            (choice["option_value"], choice["option_label"])
            for choice in filing_type["options"]
        ] == expected_options
        assert len(filing_type["widgets"]) == 2
        values[filing_type["field_id"]] = sorted(expected_choices)[0]

        if language == "fr":
            corrected_row = next(
                field for field in fields
                if field["identifier_kind"] == "line"
                and field["printed_identifier"] == "400"
                and field["occurrence"] == 2
            )
            # The localized XFA accessibility string says line 300, but the
            # rendered page visibly places this third ID cell under line 400.
            assert "Ligne 300" in corrected_row["description"]

        output = tmp_path / f"filled-{language}.pdf"
        values_path = tmp_path / f"{language}-values.json"
        values_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
        filled_result = _cli(
            "fill", "--template", source_pdfs[language], "--values", values_path,
            "--output", output, "--form", "T5013SCH52", "--edition", EDITION,
            "--language", language, "--database", final_database,
        )
        assert filled_result.returncode == 0, filled_result.stderr
        assert json.loads(filled_result.stdout)["readback"] == values
        read_result = _cli("read", "--pdf", output, "--database", final_database)
        assert read_result.returncode == 0, read_result.stderr
        observed = json.loads(read_result.stdout)
        readback = {item["field_id"]: item["value"] for item in observed["fields"]}
        assert {field_id: readback[field_id] for field_id in values} == values


@pytest.mark.skipif(
    os.environ.get("CRA_PDFJS_RENDER") != "1"
    or shutil.which("node") is None
    or shutil.which("npm") is None,
    reason="set CRA_PDFJS_RENDER=1 and install tools/pdfjs-xfa-renderer dependencies/browser",
)
@pytest.mark.parametrize("language", ["en", "fr"])
def test_reviewed_t5013sch52_slice_renders_all_mapped_values_in_pdfjs(tmp_path, language):
    manifest_path = SOURCE / f"T5013SCH52-2023-{language}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = SOURCE / f"T5013SCH52-2023-{language}.pdf"
    database = tmp_path / f"{language}-catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    contract = describe_form(database, "T5013SCH52", language, EDITION)
    mapped_paths = {item["template_path"] for item in manifest["xfa_field_mappings"]}
    fields = [
        item for item in contract["semantic_fields"]
        if item.get("source_template_path") in mapped_paths
        or item.get("printed_identifier") == "filing_type"
    ]
    assert len(fields) == (62 if language == "en" else 63)

    values = {
        field["field_id"]: (
            field["options"][0]["option_value"]
            if field["printed_identifier"] == "filing_type"
            else _value_for(field, index)
        )
        for index, field in enumerate(fields)
    }
    output = tmp_path / f"filled-{language}.pdf"
    filled = fill_form(pdf, values, output, database, "T5013SCH52", EDITION, language)
    assert filled["readback"] == values

    expected = []
    for field in fields:
        widget = min(field["widgets"], key=lambda item: item["widget_index"])
        item = {
            "field_name": field["pdf_field_name_candidate"] or widget["field_name"],
            "page_index": widget["page_index"],
            "widget_index": widget["widget_index"],
        }
        value = values[field["field_id"]]
        if field["value_type"] == "enum":
            item["expected_radio_index"] = next(
                index for index, option in enumerate(field["options"])
                if option["option_value"] == value
            )
        else:
            item["expected_value"] = value
        expected.append(item)
    expected.sort(key=lambda item: (item["page_index"], item["widget_index"]))
    expected_path = tmp_path / f"{language}-expected-render.json"
    expected_path.write_text(json.dumps(expected), encoding="utf-8")
    result = subprocess.run(
        [
            shutil.which("npm") or "npm", "run", "--silent", "render-batch-check", "--",
            "--baseline-pdf", str(pdf), "--pdf", str(output),
            "--fields-json", str(expected_path),
        ],
        cwd=ROOT / "tools/pdfjs-xfa-renderer",
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["renderer"] == "Mozilla PDF.js"
    assert report["template_sha256"] == manifest["sha256"]
    assert report["checked_field_count"] == len(expected)
    assert report["appearance_status"] == "all_expected_values_and_states_visible"
    assert all(item["visible"] for item in report["fields"])
