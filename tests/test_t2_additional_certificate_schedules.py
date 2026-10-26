"""Bilingual Schedule 348 header and certificate-table read/fill contract."""

import json
import sqlite3
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-indexed"
FORM_EDITION = {
    "T2SCH348": "T2SCH348-CRA-t2sch348-fill-20",
    "T2SCH351": "T2SCH351-CRA-t2sch351-fill-21",
    "T2SCH432": "T2SCH432-CRA-t2sch432-fill-22",
}


@pytest.mark.parametrize("form_id", sorted(FORM_EDITION))
@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2_additional_certificate_schedule_all_fields_roundtrip_bilingually(
    tmp_path, form_id, language,
):
    edition = FORM_EDITION[form_id]
    pdf = SOURCES / form_id / language / f"{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / f"{form_id}-{language}.sqlite"

    result = ingest_pdf(pdf, manifest, database)
    assert (result["page_count"], result["field_count"], result["widget_count"], result["xfa_field_count"]) == (
        1, 68 if form_id == "T2SCH348" else 70, 43, 43,
    )
    assert result["read_ready"] is result["fill_ready"] is True

    contract = describe_form(database, form_id, language, edition)
    assert contract["localization"]["title"] == manifest["title"]
    assert contract["localization"]["purpose"] == manifest["purpose"]
    assert contract["localization"]["purpose_status"] == "source_text_candidate"
    described_rules = contract["rules"]
    assert len(described_rules) == 3
    assert {rule["rule_kind"] for rule in described_rules} == {
        "eligibility_instruction", "filing_instruction", "transfer_instruction",
    }
    assert all(rule["logic_status"] == "written_only"
               and rule["localization_status"] == "source_text_candidate"
               and rule["source_page_index"] == 0
               and rule["evidence"]["source_quote_verified"] is True
               and rule["evidence"]["quote_match_method"] == "page_text_normalized_substring_v1"
               for rule in described_rules)
    described_transfer = next(rule for rule in described_rules
                              if rule["rule_kind"] == "transfer_instruction")
    expected_destination = {"T2SCH348": "569", "T2SCH351": "568", "T2SCH432": "685"}[form_id]
    assert described_transfer["targets"][0]["target_form_id_candidate"] == "T2SCH5"
    assert described_transfer["field_targets"][0]["printed_identifier"] == "300"
    assert described_transfer["evidence"]["target_reference"]["target_identifier"] == expected_destination
    fields = contract["semantic_fields"]
    assert len(fields) == 42
    assert all(field["description"] and len(field["widgets"]) == 1 for field in fields)
    assert all(field["widgets"][0]["x1"] > field["widgets"][0]["x0"]
               and field["widgets"][0]["y1"] > field["widgets"][0]["y0"] for field in fields)

    headers = {field["printed_identifier"]: field for field in fields
               if field["identifier_kind"] == "field_key"}
    assert set(headers) == {"business_number", "corporation_name", "tax_year_end"}
    assert {key: field["value_type"] for key, field in headers.items()} == {
        "business_number": "identifier", "corporation_name": "text", "tax_year_end": "date",
    }
    assert all(field["dataset_match_status"] == "unique_name_candidate" for field in headers.values())
    assert headers["tax_year_end"]["pdf_match_status"] == "unique_exact_path"

    for line, value_type in (("100", "text"), ("200", "decimal")):
        rows = sorted((field for field in fields if field["identifier_kind"] == "line"
                       and field["printed_identifier"] == line), key=lambda item: item["occurrence"])
        assert len(rows) == 19
        assert [field["occurrence"] for field in rows] == list(range(19))
        assert all(field["value_type"] == value_type for field in rows)
    total = [field for field in fields if field["identifier_kind"] == "line"
             and field["printed_identifier"] == "300"]
    assert len(total) == 1 and total[0]["value_type"] == "decimal"

    with sqlite3.connect(database) as db:
        written_rules = db.execute(
            "SELECT r.rule_kind, l.rule_text, l.source_page_index, l.source_template_path, "
            "r.logic_status, r.extraction_method FROM rules r JOIN rule_localizations l USING(rule_id) "
            "WHERE r.form_id=? AND r.edition_id=? AND l.language=? "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1' ORDER BY r.rule_kind",
            (form_id, edition, language),
        ).fetchall()
        assert len(written_rules) == 3
        assert all(row[4:] == ("written_only", "manifest-reviewed-written-rule-v1")
                   for row in written_rules)
        transfer = db.execute(
            "SELECT l.rule_text, l.source_page_index, l.source_template_path, t.field_id "
            "FROM rules r JOIN rule_localizations l USING(rule_id) "
            "JOIN rule_field_targets t USING(rule_id) WHERE r.form_id=? AND r.edition_id=? "
            "AND l.language=? AND r.rule_kind='transfer_instruction' "
            "AND t.relationship='applies_to_field'",
            (form_id, edition, language),
        ).fetchone()
        assert transfer == (
            manifest["written_rule_candidates"][2]["rule_text"], 0,
            manifest["written_rule_candidates"][2]["source_template_path"], total[0]["field_id"],
        )
        reference = db.execute(
            "SELECT target_form_id, target_identifier, target_identifier_kind, relationship, evidence_text "
            "FROM field_references WHERE sha256=? AND source_template_path=? AND language=?",
            (manifest["sha256"], transfer[2], language),
        ).fetchone()
        target = manifest["written_rule_candidates"][2]["target_reference"]
        assert reference == (
            target["target_form_id"], target["target_identifier"],
            target["target_identifier_kind"], target["relationship"], transfer[0],
        )
        assert db.execute(
            "SELECT target_form_id_candidate, relationship FROM rule_targets "
            "WHERE rule_id=(SELECT rule_id FROM rules WHERE form_id=? AND edition_id=? "
            "AND rule_kind='transfer_instruction' AND extraction_method='manifest-reviewed-written-rule-v1')",
            (form_id, edition),
        ).fetchone() == ("T2SCH5", "writes_to")

    # Replaying a source is idempotent for the localized rule and transfer rows.
    ingest_pdf(pdf, manifest, database)
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT COUNT(*) FROM rules r JOIN rule_localizations l USING(rule_id) "
            "WHERE r.form_id=? AND r.edition_id=? AND l.language=? "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1'",
            (form_id, edition, language),
        ).fetchone()[0] == 3

    counts = contract["artifacts"][0]["coverage"]["counts"]
    assert counts["normalized_widgets"] == 42
    assert counts["unmapped_widgets"] == 1
    assert counts["unclassified_widgets"] == counts["unclassified_pdf_fields"] == 0
    assert counts["unresolved_xfa_fields"] == 1

    read_schema = json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
    blank = read_form(pdf, database, form_id, edition, language)
    Draft202012Validator(read_schema).validate(blank)
    assert blank["status"] == "complete_for_selected_fields"
    assert len(blank["fields"]) == 42
    assert all(item["value_status"] == "blank" for item in blank["fields"])
    assert len(blank["excluded_controls"]) == 1

    values = {}
    for field in fields:
        if field["identifier_kind"] == "field_key":
            values[field["field_id"]] = {
                "business_number": "123456789RC0001",
                "corporation_name": "Exemple Société" if language == "fr" else "Example Corporation",
                "tax_year_end": "2025-12-31",
            }[field["printed_identifier"]]
        elif field["printed_identifier"] == "100":
            values[field["field_id"]] = f"CERT-{field['occurrence'] + 1:04d}"
        elif field["printed_identifier"] == "200":
            values[field["field_id"]] = f"{field['occurrence'] + 1}.25"
        else:
            assert field["printed_identifier"] == "300"
            values[field["field_id"]] = "237.50"

    output = tmp_path / f"{form_id}-{language}-filled.pdf"
    filled = fill_form(pdf, values, output, database, form_id, edition, language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    assert len(filled["written"]) == 42
    assert filled["tax_validation_status"] == "not_implemented"

    populated = read_form(output, database, form_id, edition, language)
    Draft202012Validator(read_schema).validate(populated)
    assert populated["status"] == "complete_for_selected_fields"
    assert populated["issues"] == []
    assert {field["field_id"]: field["value"] for field in populated["fields"]} == values
    assert all(field["evidence"] and len(field["evidence"][0]["bbox"]) == 4
               for field in populated["fields"])

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("form_id", sorted(FORM_EDITION))
def test_t2_additional_certificate_schedule_written_rules_pair_across_languages(
    tmp_path, form_id,
):
    edition = FORM_EDITION[form_id]
    database = tmp_path / f"{form_id}-bilingual-rules.sqlite"
    for language in ("en", "fr"):
        pdf = SOURCES / form_id / language / f"{edition}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT r.rule_id, r.rule_kind, l.language, l.rule_text FROM rules r "
            "JOIN rule_localizations l USING(rule_id) WHERE r.form_id=? AND r.edition_id=? "
            "AND r.extraction_method='manifest-reviewed-written-rule-v1' "
            "ORDER BY r.rule_kind, l.language",
            (form_id, edition),
        ).fetchall()
    assert len(rows) == 6
    grouped = {}
    for rule_id, rule_kind, language, rule_text in rows:
        grouped.setdefault(rule_kind, {})[language] = (rule_id, rule_text)
    assert set(grouped) == {"eligibility_instruction", "filing_instruction", "transfer_instruction"}
    assert all(set(localizations) == {"en", "fr"} for localizations in grouped.values())
    assert all(localizations["en"][0] == localizations["fr"][0]
               for localizations in grouped.values())
    assert all(localizations["en"][1] != localizations["fr"][1]
               for localizations in grouped.values())


def test_manifest_written_rule_requires_verbatim_source_page_evidence(tmp_path):
    form_id = "T2SCH348"
    language = "en"
    edition = FORM_EDITION[form_id]
    pdf = SOURCES / form_id / language / f"{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["written_rule_candidates"][0]["rule_text"] += " This invented sentence is not on the PDF."
    database = tmp_path / "unverified-written-rule.sqlite"

    with pytest.raises(ValueError, match="not present on its source PDF page"):
        ingest_pdf(pdf, manifest, database)

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM artifacts").fetchone()[0] == 0
        assert db.execute("SELECT COUNT(*) FROM rules WHERE extraction_method = ?",
                          ("manifest-reviewed-written-rule-v1",)).fetchone()[0] == 0


def test_manifest_written_rule_rejects_destination_mismatched_with_source_text(tmp_path):
    form_id = "T2SCH348"
    language = "en"
    edition = FORM_EDITION[form_id]
    pdf = SOURCES / form_id / language / f"{edition}.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["written_rule_candidates"][2]["target_reference"]["target_identifier"] = "568"

    with pytest.raises(ValueError, match="identifier is absent from localized rule_text"):
        ingest_pdf(pdf, manifest, tmp_path / "mismatched-destination.sqlite")
