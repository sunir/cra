"""T3 input fields and a sourced T1 line 12010 transfer roundtrip bilingually."""

import hashlib
import json
import re
import sqlite3
from pathlib import Path

import pytest
from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import extract_t3_dividends_section, ingest_guide_html
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.package_runtime import fill_package
from cra_forms.runtime import fill_form
from cra_forms.xfa_runtime import read_xfa_values


ROOT = Path(__file__).parents[1]


def _ingest(database, relative_path):
    pdf = ROOT / relative_path
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == manifest["sha256"]
    ingest_pdf(pdf, manifest, database)
    return pdf, manifest


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t3_first_slip_roundtrips_and_box32_transfers_to_t1_line12010(tmp_path, language, suffix):
    database = tmp_path / f"t3-{language}.sqlite"
    t1, t1_manifest = _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
    t3, t3_manifest = _ingest(database, f"data/sources/t3/t3-fill-25{suffix}.pdf")
    assert t3_manifest["role"] == "supporting_input"

    contract = describe_form(database, "T3", language, t3_manifest["edition"])
    assert contract["localization"]["title"] == t3_manifest["title"]
    assert contract["localization"]["purpose"] == t3_manifest["purpose"]
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    assert len(contract["semantic_fields"]) == 33
    coverage = contract["artifacts"][0]["coverage"]
    assert coverage["accounting_status"] == "complete"
    assert coverage["counts"]["unclassified_widgets"] == 0
    assert coverage["counts"]["unclassified_pdf_fields"] == 0
    assert coverage["counts"]["unclassified_xfa_fields"] == 0
    structural_aliases = [
        alias for alias in coverage["accounted_xfa_aliases"]
        if alias["method"] == "verified_protected_t3_structural_copy_alias_v1"
    ]
    assert len(structural_aliases) == (3 if language == "en" else 2)

    boxes = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "box"
    }
    assert set(boxes) == {"12", "14", "16", "18", "21", "23", "26", "30", "32", "39", "49", "50", "51"}
    assert boxes["14"]["value_type"] == boxes["18"]["value_type"] == "identifier"
    assert boxes["14"]["filling_instructions"] in {"8 digits.", "8 chiffres."}
    assert boxes["32"]["source_template_path"].endswith("Boxes.Box22.Slip1Box22")

    dynamic = [
        field for field in contract["semantic_fields"]
        if field["identifier_kind"] == "other_information_slot"
    ]
    assert len(dynamic) == 12
    assert {field["value_type"] for field in dynamic} == {"identifier", "decimal"}
    identity = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["identifier_kind"] == "field"
    }
    assert set(identity) == {
        "box14_indicator", "footnotes", "recipient_address", "recipient_name", "tax_year",
        "trust_name_address", "trust_year_end_month", "trust_year_end_year",
    }

    values = {}
    for field in contract["semantic_fields"]:
        kind = field["identifier_kind"]
        identifier = field["printed_identifier"]
        if kind == "box" and identifier == "12":
            value = "123456789"
        elif kind == "box" and identifier == "14":
            value = "00001234"
        elif kind == "box" and identifier == "16":
            value = "A"
        elif kind == "box" and identifier == "18":
            value = "01"
        elif kind == "box":
            value = f"{int(identifier)}.25"
        elif kind == "other_information_slot" and field["value_type"] == "identifier":
            value = f"10{identifier}"
        elif kind == "other_information_slot":
            value = f"{identifier}.75"
        else:
            value = {
                "box14_indicator": "T", "footnotes": "foreign source note",
                "recipient_address": "1 Main Street", "recipient_name": "A Beneficiary",
                "tax_year": "2025", "trust_name_address": "Example Trust",
                "trust_year_end_month": "12", "trust_year_end_year": "2025",
            }[identifier]
        values[field["field_id"]] = value

    for field in contract["semantic_fields"]:
        assert field["description"]
        assert field["binding_status"] == "candidate"
        assert field["widgets"]
        assert all(widget["canonical_x1"] > widget["canonical_x0"] for widget in field["widgets"])

    t3_output = tmp_path / f"filled-t3-{language}.pdf"
    fill_result = fill_form(
        t3, values, t3_output, database, "T3", t3_manifest["edition"], language,
    )
    assert fill_result["readback"] == values
    filled_pdf_fields = PdfReader(t3_output).get_fields()
    canonical_pdf_names = {
        re.sub(r"\[\d+\]", "", name): name for name in filled_pdf_fields
    }
    with sqlite3.connect(database) as db:
        protected_copies = db.execute(
            "SELECT template_path, dataset_path_candidate FROM xfa_fields "
            "WHERE sha256=? AND access='protected' "
            "AND (template_path LIKE 'form1.Page1.Slip2.%' "
            "OR template_path LIKE 'form1.Page1.Slip3.%')",
            (t3_manifest["sha256"],),
        ).fetchall()
    assert len(protected_copies) == 64
    fields_by_dataset = {}
    for field in contract["semantic_fields"]:
        fields_by_dataset[field["dataset_path_candidate"]] = field
    expected_synchronized_copies = sum(
        dataset_path in fields_by_dataset for _, dataset_path in protected_copies
    )
    synchronized_copy_count = 0
    for template_path, dataset_path in protected_copies:
        if dataset_path not in fields_by_dataset:
            continue
        source_field = fields_by_dataset[dataset_path]
        pdf_name = canonical_pdf_names[template_path]
        assert str(filled_pdf_fields[pdf_name]["/V"]) == values[source_field["field_id"]]
        synchronized_copy_count += 1
    assert synchronized_copy_count == expected_synchronized_copies
    for alias in structural_aliases:
        pdf_name = canonical_pdf_names[re.sub(r"\[\d+\]", "", alias["pdf_field_name"])]
        assert str(filled_pdf_fields[pdf_name]["/V"]) == values[alias["field_id"]]
    alias_xfa_values = read_xfa_values(
        t3_output, [alias["dataset_path_candidate"] for alias in structural_aliases],
    )
    for alias in structural_aliases:
        assert alias_xfa_values[alias["dataset_path_candidate"]] == values[alias["field_id"]]

    with sqlite3.connect(database) as db, pytest.raises(
        ValueError, match="semantic_field_count mismatch",
    ):
        drifted = dict(t3_manifest)
        drifted["capability_scope"] = dict(t3_manifest["capability_scope"])
        drifted["capability_scope"]["semantic_field_count"] -= 1
        _validate_declared_capability_scope(db, drifted, t3_manifest["sha256"])

    box32 = boxes["32"]["field_id"]
    output_field = next(
        field for field in describe_form(database, "5006-R", language, t1_manifest["edition"])["semantic_fields"]
        if field["identifier_kind"] == "line" and field["printed_identifier"] == "12010"
    )
    refs = [
        reference for artifact in contract["artifacts"] for reference in artifact["field_references"]
        if reference["source_identifier"] == "32"
    ]
    assert any(
        reference["target_form_id"] == "T1" and reference["target_identifier"] == "12010"
        and reference["relationship"] == "writes_to"
        for reference in refs
    )

    return_output = tmp_path / f"t1-{language}-with-t3.pdf"
    crawl = json.loads(
        (ROOT / f"specs/evidence/discovery-t1-on-crawl-{language}.json").read_text(encoding="utf-8")
    )
    report = fill_package(database, {
        "form_id": "5006-R", "edition_id": t1_manifest["edition"], "language": language,
        "template": str(t1), "output": str(return_output),
        "context": {"tax_year": 2025, "province": "ON"},
        "discovery_crawl": crawl,
        "values": {"5006-R:5006-R-2025-Ontario:line:10100:0:decimal": "50000.00"},
        "supporting_documents": [{
            "document_id": "completed-t3", "form_id": "T3", "edition_id": t3_manifest["edition"],
            "language": language, "template": str(t3_output), "field_ids": list(values),
        }],
        "transfers": [{
            "source_document_id": "completed-t3", "source_field_id": box32,
            "target_field_id": output_field["field_id"],
        }],
    })
    expected = values[box32]
    assert report["source_documents"][0]["readback"] == values
    transfer = next(item for item in report["transfers"] if item["target_field_id"] == output_field["field_id"])
    assert transfer["status"] == "copied" and transfer["value"] == expected
    assert report["generated_documents"][0]["readback"] == {
        "5006-R:5006-R-2025-Ontario:line:10100:0:decimal": "50000.00",
        output_field["field_id"]: expected,
    }


def test_t3_dividend_guide_routes_bilingual_boxes_to_distinct_t1_lines(tmp_path):
    database = tmp_path / "t3-guide.sqlite"
    for language, suffix in (("en", "e"), ("fr", "f")):
        _ingest(database, f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf")
        _, manifest = _ingest(database, f"data/sources/t3/t3-fill-25{suffix}.pdf")
        source = {**manifest["guide_sources"][0], "section_key": "t3_dividends_to_t1"}
        html = Path(source["artifact_path"])
        parsed = extract_t3_dividends_section(html.read_text(encoding="utf-8"), language)
        assert parsed["printed_identifiers"] == ["23", "49", "32", "50", "39", "51"]
        text = parsed["section_text"].casefold()
        for destination in (("line 12000", "line 12010", "line 40425") if language == "en"
                            else ("ligne 12000", "ligne 12010", "ligne 40425")):
            assert destination in text
        ingest_guide_html(database, manifest, source, html)

    for language in ("en", "fr"):
        contract = describe_form(database, "T3", language, "T3-2025")
        rules = [rule for rule in contract["rules"]
                 if rule["rule_kind"] == "t3_dividend_boxes_to_t1_lines"]
        assert len(rules) == 1
        rule = rules[0]
        assert rule["logic_status"] == "written_only"
        assert rule["localization_status"] == "source_text_candidate"
        assert rule["guide_source"]["sha256"] == next(
            source["sha256"] for source in _manifest_for_language(language)["guide_sources"]
        )
        assert {target["target_form_id_candidate"] for target in rule["targets"]} == {
            "T1:line:12000", "T1:line:40425",
        }
        assert all(target["resolution_status"] == "candidate_by_guide_line"
                   for target in rule["targets"])
        assert {(target["printed_identifier"], target["relationship"])
                for target in rule["inputs"]} == {
            ("32", "routes_boxes_32_and_50_to_line_12000"),
            ("50", "routes_boxes_32_and_50_to_line_12000"),
            ("39", "routes_boxes_39_and_51_to_line_40425"),
            ("51", "routes_boxes_39_and_51_to_line_40425"),
        }
        assert {(target["printed_identifier"], target["relationship"])
                for target in rule["field_targets"]} == {
            ("12000", "routes_boxes_32_and_50_to_line_12000"),
            ("40425", "routes_boxes_39_and_51_to_line_40425"),
        }
        assert all(target["field_id"].startswith("5006-R:") for target in rule["field_targets"])


def _manifest_for_language(language):
    suffix = "e" if language == "en" else "f"
    path = ROOT / f"data/sources/t3/t3-fill-25{suffix}.manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))
