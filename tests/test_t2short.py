"""Story: bilingual deterministic T2 Short return input/output slice."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
EDITION = "T2SHORT-2019"
FIXTURES = {
    "en": ROOT / "data/sources/t2short/t2short-fill-19e.pdf",
    "fr": ROOT / "data/sources/t2short/t2short-fill-19f.pdf",
}


def _ingest_bilingual(database: Path) -> dict[str, dict]:
    contracts = {}
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        assert manifest["form_id"] == "T2SHORT"
        assert manifest["edition"] == EDITION
        assert manifest["language"] == language
        result = ingest_pdf(pdf, manifest, database)
        assert result["status"] == "catalogued_review_required"
        contracts[language] = describe_form(database, "T2SHORT", language, EDITION)
        artifact = contracts[language]["artifacts"][0]
        assert artifact["read_status"] == artifact["fill_status"] == "supported"
        assert artifact["coverage"]["counts"]["normalized_widgets"] == 149
        assert artifact["coverage"]["counts"]["unmapped_widgets"] == 5
        assert artifact["coverage"]["counts"]["unresolved_xfa_fields"] == 2
    return contracts


@pytest.mark.parametrize("language", ["en", "fr"])
def test_t2short_capability_scope_rejects_manifest_drift(tmp_path, language):
    pdf = FIXTURES[language]
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    manifest["capability_scope"] = dict(manifest["capability_scope"])
    manifest["capability_scope"]["semantic_field_count"] -= 1
    with pytest.raises(ValueError, match="capability scope .* mismatch"):
        ingest_pdf(pdf, manifest, tmp_path / f"t2short-drift-{language}.sqlite")


def _synthetic_value(field: dict, ordinal: int) -> str | bool:
    value_type = field["value_type"]
    if value_type == "identifier":
        return "012345678" if field["occurrence"] == 0 else "1234"
    if value_type == "decimal":
        return "123.45"
    if value_type == "text":
        length = field.get("max_length")
        return ("X" * min(length, 8)) if length else "Test"
    if value_type == "boolean":
        return True
    if value_type == "date":
        return "2025-01-02"
    if value_type == "enum":
        selectable = [option["option_value"] for option in field["options"]
                      if option["option_value"]]
        # Select a non-default corporation type in each language. T2SHORT's
        # French PDF has a distinct native /Opt value for printed option 2.
        return "2" if field["printed_identifier"] == "040" else "4" if field["printed_identifier"] == "085" else selectable[0]
    raise AssertionError(f"unexpected T2SHORT candidate type: {value_type}")


def test_t2short_bilingual_mapped_slice_roundtrips_and_preserves_blank_zero(tmp_path):
    database = tmp_path / "t2short.sqlite"
    contracts = _ingest_bilingual(database)
    ids_by_language = {
        language: {field["field_id"] for field in contract["semantic_fields"]}
        for language, contract in contracts.items()
    }
    assert ids_by_language["en"] == ids_by_language["fr"]
    assert len(ids_by_language["en"]) == 129
    for language, contract in contracts.items():
        for line in ("296", "396", "500", "510"):
            target_fields = {
                f"T2SHORT:{EDITION}:line:{line}:0:decimal",
                f"T2SHORT:{EDITION}:line:{line}:1:decimal",
            }
            rules = [rule for rule in contract["rules"]
                     if rule["rule_kind"] == "calculation_instruction"
                     and any(target.get("printed_identifier") == line for target in rule["field_targets"])]
            matching_targets = {
                target["field_id"] for rule in rules for target in rule["field_targets"]
                if target.get("printed_identifier") == line
            }
            assert matching_targets == target_fields, (language, line, matching_targets)
            localized = next(rule for rule in rules
                             if target_fields <= {
                                 target["field_id"] for target in rule["field_targets"]
                             })
            assert localized["logic_status"] == "written_only"
            assert localized["rule_text"]

    for language, pdf in FIXTURES.items():
        fields = contracts[language]["semantic_fields"]
        assert len(fields) == 129
        assert all(field["widgets"] for field in fields)
        signature = next(field for field in fields
                         if field["field_id"].endswith("authorized_officer_signature:0:text"))
        assert signature["access"] == "protected"
        assert signature["binding_status"] == "candidate_read_only_static"
        assert "cannot write a signature" in signature["filling_instructions"] if language == "en" else \
            "ne peut pas écrire une signature" in signature["filling_instructions"]
        page2_copies = {
            field["field_id"].split(":field_key:", 1)[1].rsplit(":", 2)[0]: field
            for field in fields if any(key in field["field_id"] for key in (
                "business_number_page2_copy", "corporation_name_page2_copy", "tax_year_end_page2_copy"
            ))
        }
        assert set(page2_copies) == {
            "business_number_page2_copy", "corporation_name_page2_copy", "tax_year_end_page2_copy"
        }
        for key, source_path, value_type in (
            ("business_number_page2_copy", "form1.Page2.Ident_bar.BN", "identifier"),
            ("corporation_name_page2_copy", "form1.Page2.Ident_bar.Corp_name", "text"),
            ("tax_year_end_page2_copy", "form1.Page2.Ident_bar.DateYYYYMMDD_Comb", "date"),
        ):
            copy = page2_copies[key]
            assert copy["value_type"] == value_type
            assert copy["source_template_path"] == source_path
            assert copy["description"] and copy["filling_instructions"]
        bn_fields = [field for field in fields if field["printed_identifier"] == "001"
                     and field["identifier_kind"] == "line"]
        assert [(field["occurrence"], field["value_type"]) for field in bn_fields] == [
            (0, "identifier"), (1, "identifier")
        ]
        fixed_prefix = next(field for field in fields
                            if field["field_id"].endswith("business_number_program_prefix:0:identifier"))
        assert fixed_prefix["access"] == "readOnly"
        assert fixed_prefix["description"]
        for line in ("296", "396", "500", "510"):
            line_fields = [field for field in fields
                           if field["printed_identifier"] == line
                           and field["identifier_kind"] == "line"]
            assert [(field["occurrence"], field["value_type"]) for field in line_fields] == [
                (0, "decimal"), (1, "decimal")
            ]
            assert all(field["widgets"] and field["format_picture"] for field in line_fields)
            assert all(field["description"] and field["filling_instructions"] for field in line_fields)
        values = {field["field_id"]: _synthetic_value(field, index)
                  for index, field in enumerate(fields)
                  if field["binding_status"] != "candidate_read_only_static"}
        line001 = sorted(
            (field for field in fields if field["printed_identifier"] == "001"
             and field["identifier_kind"] == "line"),
            key=lambda field: field["occurrence"],
        )
        line002 = next(field for field in fields if field["printed_identifier"] == "002")
        line060 = next(field for field in fields if field["printed_identifier"] == "060")
        values[page2_copies["business_number_page2_copy"]["field_id"]] = (
            values[line001[0]["field_id"]] + "RC" + values[line001[1]["field_id"]]
        )
        values[page2_copies["corporation_name_page2_copy"]["field_id"]] = values[line002["field_id"]]
        values[page2_copies["tax_year_end_page2_copy"]["field_id"]] = values[line060["field_id"]]

        blank = read_form(pdf, database, "T2SHORT", EDITION, language,
                          [field["field_id"] for field in fields])
        blank_signature = next(item for item in blank["fields"] if item["field_id"] == signature["field_id"])
        assert blank_signature["value"] is None
        assert blank_signature["value_status"] == "blank"
        zero_field = next(field for field in fields
                          if field["printed_identifier"] == "295"
                          and field["value_type"] == "decimal"
                          and field["occurrence"] == 0)
        blank_zero = next(item for item in blank["fields"] if item["field_id"] == zero_field["field_id"])
        assert blank_zero["value"] is None
        assert blank_zero["value_status"] == "blank"

        # Distinguish an explicitly entered zero from an untouched amount.
        values[zero_field["field_id"]] = "0"
        output = tmp_path / f"t2short-{language}-filled.pdf"
        result = fill_form(pdf, values, output, database, "T2SHORT", EDITION, language)
        assert result["status"] == "written_with_readback"

        readback = read_form(output, database, "T2SHORT", EDITION, language,
                             [field["field_id"] for field in fields])
        observed = {item["field_id"]: item for item in readback["fields"]}
        for field_id, expected in values.items():
            item = observed[field_id]
            assert item["value_status"] == "present", (language, field_id, item)
            assert item["value"] == expected, (language, field_id, expected, item["value"])
        assert observed[fixed_prefix["field_id"]]["value"] == "RC"
        with pytest.raises(ValueError, match="read-only"):
            fill_form(pdf, {fixed_prefix["field_id"]: "XX"},
                      tmp_path / f"t2short-{language}-overwrite-rc.pdf",
                      database, "T2SHORT", EDITION, language)
        with pytest.raises(ValueError, match="read-only"):
            fill_form(pdf, {signature["field_id"]: "Authorized Officer"},
                      tmp_path / f"t2short-{language}-write-signature.pdf",
                      database, "T2SHORT", EDITION, language)

        # Verify every choice in the two groups, including the printed 4 / PDF
        # export 3 mismatch on line 085 and the French line-040 export order.
        for line in ("040", "085"):
            field = next(item for item in fields
                         if item["printed_identifier"] == line and item["value_type"] == "enum")
            for selected_index, option in enumerate(field["options"]):
                choice_output = tmp_path / f"t2short-{language}-{line}-{selected_index}.pdf"
                fill_form(pdf, {field["field_id"]: option["option_value"]}, choice_output,
                          database, "T2SHORT", EDITION, language)
                choice_read = read_form(choice_output, database, "T2SHORT", EDITION, language,
                                        [field["field_id"]])
                assert choice_read["fields"][0]["value"] == option["option_value"]
                choice_reader = PdfReader(choice_output)
                radio = choice_reader.get_fields()[field["pdf_field_name_candidate"]]
                states = [str(kid.get_object().get("/AS")) for kid in radio["/Kids"]]
                assert states == [f"/{i}" if i == selected_index else "/Off"
                                  for i in range(len(field["options"]))]
                assert str(radio["/Opt"][selected_index]) == option["pdf_export_value"]

        # The native mapping is deliberately language-specific while the
        # semantic choice remains the printed corporation type.
        type_field = next(item for item in fields
                          if item["printed_identifier"] == "040" and item["value_type"] == "enum")
        assert [option["option_value"] for option in type_field["options"]] == ["1", "2", "3", "4", "5"]
        expected_native = ["1", "2", "3", "4", "5"] if language == "en" else ["1", "3", "2", "4", "5"]
        assert [option["pdf_export_value"] for option in type_field["options"]] == expected_native

        exemption_field = next(item for item in fields
                               if item["printed_identifier"] == "085" and item["value_type"] == "enum")
        assert [option["option_value"] for option in exemption_field["options"]] == ["1", "2", "4"]
        assert [option["pdf_export_value"] for option in exemption_field["options"]] == ["1", "2", "3"]


def test_t2short_public_cli_resolves_bilingual_identity_and_fills_without_hints(tmp_path):
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        database = tmp_path / f"t2short-cli-{language}.sqlite"
        ingest_pdf(pdf, manifest, database)
        contract = describe_form(database, "T2SHORT", language, EDITION)
        selected_fields = [
            next(field for field in contract["semantic_fields"]
                 if field["printed_identifier"] == line and field["value_type"] == kind)
            for line, kind in (("040", "enum"), ("085", "enum"), ("060", "date"), ("295", "decimal"))
        ]
        values = {
            selected_fields[0]["field_id"]: "2",
            selected_fields[1]["field_id"]: "4",
            selected_fields[2]["field_id"]: "2025-01-02",
            selected_fields[3]["field_id"]: "0",
        }
        blank = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf),
             "--database", str(database), "--field", selected_fields[0]["field_id"]],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert blank.returncode == 0, blank.stderr
        blank_contract = json.loads(blank.stdout)
        assert blank_contract["document"] == {
            "family": "T2", "form_id": "T2SHORT", "edition_id": EDITION,
            "language": language, "sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        }
        assert blank_contract["fields"][0]["value_status"] == "blank"

        value_path = tmp_path / f"t2short-{language}-values.json"
        value_path.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
        output = tmp_path / f"t2short-{language}-cli-filled.pdf"
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
             "--values", str(value_path), "--output", str(output), "--form", "T2SHORT",
             "--edition", EDITION, "--language", language, "--database", str(database)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert filled.returncode == 0, filled.stderr
        fill_contract = json.loads(filled.stdout)
        assert set(fill_contract["written"]) == set(values)
        readback = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read", "--pdf", str(output),
             "--database", str(database)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert readback.returncode == 0, readback.stderr
        read_contract = json.loads(readback.stdout)
        observed = {item["field_id"]: item["value"] for item in read_contract["fields"]}
        assert all(observed[field_id] == value for field_id, value in values.items())

