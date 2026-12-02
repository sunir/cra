"""End-to-end automatic field extraction for T1 return variants."""

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator

from cra_forms.catalog import describe_form
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.pdf_raster import RasterPage, render_pdf_raster
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).resolve().parents[1]


def _widget_pixels(raster: RasterPage, widget: dict, scale: float) -> bytes:
    x0 = max(0, round(widget["canonical_x0"] * scale))
    y0 = max(0, round(widget["canonical_y0"] * scale))
    x1 = min(raster.pixel_width, round(widget["canonical_x1"] * scale))
    y1 = min(raster.pixel_height, round(widget["canonical_y1"] * scale))
    stride = raster.pixel_width
    return b"".join(
        raster.grayscale[y * stride + x0:y * stride + x1]
        for y in range(y0, y1)
    )


T1_RETURNS = [
    ("5011-R", "t1-yukon", 274, 258, 274, 258),
    ("5012-R", "t1-northwest-territories", 271, 255, 271, 255),
    ("5013-R", "t1-nonresident", 280, 263, 280, 263),
]


@pytest.mark.parametrize(
    "form_id,source_dir,en_field_count,en_writable_count,fr_field_count,fr_writable_count",
    T1_RETURNS,
)
@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t1_variant_auto_maps_reads_fills_and_renders_all_mapped_fields(
    tmp_path, form_id, source_dir, en_field_count, en_writable_count,
    fr_field_count, fr_writable_count, language, suffix,
):
    """Run reusable T1 extraction and runtime adapters on return variants."""
    manifest_path = ROOT / f"data/sources/{source_dir}/{form_id.lower()}-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf = ROOT / f"data/sources/{source_dir}/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
    database = tmp_path / f"{form_id.lower()}-{language}.sqlite"

    ingested = ingest_pdf(pdf, manifest, database)
    assert ingested["status"] == "catalogued_review_required"
    assert ingested["read_ready"] is True and ingested["fill_ready"] is True
    assert ingested["has_xfa"] is True

    assert manifest["form_id"] == form_id
    edition = manifest["edition"]
    contract = describe_form(database, form_id, language, edition)
    fields = contract["semantic_fields"]
    if form_id in {"5011-R", "5012-R", "5013-R"}:
        artifact = contract["artifacts"][0]
        assert artifact["read_status"] == artifact["fill_status"] == "supported"
        assert artifact["coverage"]["accounting_status"] == "complete"
        assert artifact["coverage"]["semantic_coverage_status"] == "complete"
        assert artifact["coverage"]["counts"]["unclassified_pdf_fields"] == 0
        assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
        assert artifact["coverage"]["counts"]["unmapped_widgets"] == 8
        drifted_manifest = {
            **manifest,
            "capability_scope": {
                **manifest["capability_scope"],
                "writable_field_count": manifest["capability_scope"]["writable_field_count"] + 1,
            },
        }
        expected_prefix = f"{form_id} declared capability scope writable_field_count mismatch"
        with sqlite3.connect(database) as db, pytest.raises(ValueError, match=expected_prefix):
            _validate_declared_capability_scope(db, drifted_manifest, manifest["sha256"])
    field_count, writable_count = (
        (en_field_count, en_writable_count) if language == "en"
        else (fr_field_count, fr_writable_count)
    )
    assert len(fields) == field_count
    assert all(field.get("description") for field in fields)
    assert all(field["widgets"] for field in fields)
    if form_id in {"5011-R", "5012-R"}:
        identity_keys = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]
            for field in fields if ":field_key:" in field["field_id"]
        }
        assert {
            "taxpayer_email", "taxpayer_city", "taxpayer_first_name",
            "taxpayer_last_name", "taxpayer_mailing_address", "taxpayer_po_box",
            "taxpayer_rural_route", "taxpayer_postal_code", "taxpayer_date_of_birth",
            "taxpayer_date_of_death", "taxpayer_tax_identifier", "taxpayer_telephone",
            "taxpayer_certification_date", "spouse_first_name", "spouse_tax_identifier",
            "spouse_self_employed", "paid_preparer_name", "paid_preparer_telephone",
            "taxpayer_indian_act_exempt_income",
            "mailing_address_province", "current_residence_province",
            "province_of_residence_dec31", "business_jurisdictions",
        } <= identity_keys
        if form_id == "5011-R":
            assert {"yukon_first_nation_name", "yukon_first_nation_identifier"} <= identity_keys
            identity_fields = {
                field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
                for field in fields if ":field_key:" in field["field_id"]
            }
            assert identity_fields["yukon_first_nation_name"]["value_type"] == "text"
            assert identity_fields["yukon_first_nation_identifier"]["value_type"] == "identifier"
            assert "5 digits" in identity_fields["yukon_first_nation_identifier"]["description"] if language == "en" else "5 chiffres" in identity_fields["yukon_first_nation_identifier"]["description"]
        regional_enums = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
            for field in fields
            if ":field_key:" in field["field_id"] and field["value_type"] == "enum"
        }
        assert {
            "authorize_elections_canada_sharing", "canadian_citizenship",
            "correspondence_language", "marital_status",
        } <= regional_enums.keys()
        assert [(option["option_value"], option["option_label"])
                for option in regional_enums["correspondence_language"]["options"]] == [
            ("en", "English"), ("fr", "Français"),
        ]
        preparer_fee = next(
            field for field in fields
            if field["field_id"] == f"{form_id}:{edition}:line:49000:0:enum"
        )
        assert [option["option_value"] for option in preparer_fee["options"]] == ["yes", "no"]
        spouse_return_amounts = {
            (field["printed_identifier"], field["occurrence"]): field
            for field in fields
            if field["printed_identifier"] in {"11700", "21300", "23600"}
        }
        assert set(spouse_return_amounts) == {
            (line, occurrence)
            for line, occurrences in (("11700", 2), ("21300", 2), ("23600", 3))
            for occurrence in range(occurrences)
        }
        assert all(
            field["value_type"] == "decimal"
            and field["binding_status"] == "candidate_acroform_only"
            and len(field["widgets"]) == 1
            for field in spouse_return_amounts.values()
        )
        regional_month_days = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
            for field in fields
            if ":field_key:" in field["field_id"] and field["value_type"] == "month_day"
        }
        assert {
            "taxpayer_marital_status_change_date",
            "taxpayer_canada_residency_entry_date",
            "taxpayer_canada_residency_departure_date",
        } <= regional_month_days.keys()
        assert all(field["binding_status"] == "candidate_acroform_only"
                   and len(field["widgets"]) == 1
                   for field in regional_month_days.values())
        expected_residency_keys = (
            {"resided_on_yukon_first_nation_settlement_land", "yukon_first_nation_citizen"}
            if form_id == "5011-R" else
            {"resided_on_tlicho_land", "resided_in_deline_community", "deline_first_nation_citizen"}
        )
        regional_residency = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
            for field in fields
            if ":field_key:" in field["field_id"] and field["value_type"] == "enum"
        }
        assert expected_residency_keys <= regional_residency.keys()
        expected_answers = ["Yes", "No"] if language == "en" else ["Oui", "Non"]
        for key in expected_residency_keys:
            field = regional_residency[key]
            assert field["binding_status"] == "candidate_acroform_only"
            assert [option["option_label"] for option in field["options"]] == expected_answers
            assert sorted(
                next(state for state in widget["appearance_states"] if state != "/Off")
                for widget in field["widgets"]
            ) == ["/1", "/2"]
        regional_tax_table = {
            (field["printed_identifier"], field["occurrence"]): field
            for field in fields
            if field["printed_identifier"] in {"70", "71", "72", "73", "74", "75", "76"}
        }
        assert set(regional_tax_table) == {
            (line, occurrence)
            for line in ("70", "71", "72", "73", "74", "75", "76")
            for occurrence in range(5)
        }
        assert all(
            regional_tax_table[(line, occurrence)]["value_type"] == (
                "percentage" if line == "73" else "decimal"
            )
            for line in ("70", "71", "72", "73", "74", "75", "76")
            for occurrence in range(5)
        )
        assert all(
            (regional_tax_table[(line, occurrence)].get("access") == "readOnly")
            == (line in {"71", "73", "75"})
            for line in ("70", "71", "72", "73", "74", "75", "76")
            for occurrence in range(5)
        )
        repeated_regional_amounts = {
            (field["printed_identifier"], field["occurrence"]): field
            for field in fields if field["printed_identifier"] in {"27", "96", "125"}
        }
        assert set(repeated_regional_amounts) == {
            (line, occurrence) for line in ("27", "96", "125") for occurrence in (0, 1)
        }
        assert all(
            field["value_type"] == "decimal"
            and field["binding_status"] == "candidate_acroform_only"
            and len(field["widgets"]) == 1
            for field in repeated_regional_amounts.values()
        )
    if form_id == "5013-R":
        identity_keys = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]
            for field in fields if ":field_key:" in field["field_id"]
        }
        assert {
            "marital_status_change_date", "spouse_first_name", "spouse_self_employed",
            "spouse_tax_identifier",
            "taxpayer_city", "taxpayer_date_of_birth", "taxpayer_date_of_death",
            "taxpayer_country", "taxpayer_business_jurisdictions",
            "taxpayer_email", "taxpayer_first_name", "taxpayer_last_name",
            "taxpayer_mailing_address", "taxpayer_po_box", "taxpayer_postal_code",
            "taxpayer_rural_route", "taxpayer_tax_identifier",
            "taxpayer_province_or_state", "taxpayer_country_of_residence",
            "marital_status", "spouse_net_world_income", "spouse_uccb_income",
            "spouse_uccb_repayment", "correspondence_language",
            "residency_status",
            "province_territory_residence_category",
            "foreign_property_over_threshold", "canadian_citizenship",
            "authorize_elections_canada_sharing",
            "taxpayer_certification_date", "taxpayer_telephone",
            "paid_preparer_name", "paid_preparer_telephone",
            "taxpayer_indian_act_exempt_income",
        } <= identity_keys
        identity_fields = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
            for field in fields if ":field_key:" in field["field_id"]
        }
        for key, value_type, expected_text in (
            ("taxpayer_certification_date", "date", "Date" if language == "en" else "Date"),
            ("taxpayer_telephone", "text", "Telephone" if language == "en" else "téléphone"),
            ("paid_preparer_name", "text", "tax professional" if language == "en" else "fiscaliste"),
            ("paid_preparer_telephone", "text", "tax professional" if language == "en" else "fiscaliste"),
        ):
            field = identity_fields[key]
            assert field["value_type"] == value_type
            assert expected_text.casefold() in field["description"].casefold()
            assert len(field["widgets"]) == 1
        exempt_income = identity_fields["taxpayer_indian_act_exempt_income"]
        expected_exempt_label = (
            "Tick this box if you have any income that is exempt under the Indian Act."
            if language == "en" else
            "Cochez cette case si vous avez un revenu exonéré selon la Loi sur les Indiens."
        )
        assert exempt_income["value_type"] == "boolean"
        assert expected_exempt_label in exempt_income["description"]
        preparer_fee = next(
            field for field in fields
            if field["field_id"] == f"{form_id}:{edition}:line:49000:0:enum"
        )
        assert preparer_fee["value_type"] == "enum"
        assert preparer_fee["binding_status"] == "candidate_acroform_only"
        assert preparer_fee["dataset_path_candidate"] is None
        assert [option["option_value"] for option in preparer_fee["options"]] == ["yes", "no"]
        assert [option["option_label"] for option in preparer_fee["options"]] == (
            ["Yes", "No"] if language == "en" else ["Oui", "Non"]
        )
        spouse_amounts = {
            field["field_id"].split(":field_key:", 1)[1].split(":0:", 1)[0]: field
            for field in fields if ":field_key:" in field["field_id"]
        }
        assert spouse_amounts["spouse_net_world_income"]["value_type"] == "decimal"
        assert spouse_amounts["spouse_uccb_income"]["value_type"] == "decimal"
        assert spouse_amounts["spouse_uccb_repayment"]["value_type"] == "decimal"
        assert spouse_amounts["taxpayer_country"]["value_type"] == "text"
        business_jurisdictions = spouse_amounts["taxpayer_business_jurisdictions"]
        assert business_jurisdictions["value_type"] == "enum"
        assert [(option["option_value"], option["option_label"])
                for option in business_jurisdictions["options"]
                if not option["is_placeholder"] and not option["is_separator"]][0] == (
                    "AB", "Alberta" if language == "en" else "Alberta",
                )
        spouse_identifier = spouse_amounts["spouse_tax_identifier"]
        assert spouse_identifier["value_type"] == "identifier"
        assert spouse_identifier["binding_status"] == "candidate_acroform_only"
        assert spouse_identifier["dataset_path_candidate"] is None
        correspondence = next(
            field for field in fields
            if field["field_id"].endswith(":field_key:correspondence_language:0:enum")
        )
        assert [(option["option_value"], option["option_label"])
                for option in correspondence["options"]] == [
            ("en", "English"), ("fr", "Français"),
        ]
        residency = next(
            field for field in fields
            if field["field_id"].endswith(":field_key:residency_status:0:enum")
        )
        expected_residency_options = (
            [
                ("1", "I was a non-resident of Canada."),
                ("2", "I was a deemed non-resident of Canada."),
                ("3", "I was a deemed resident of Canada because I stayed in Canada for 183 days or more in 2025."),
                ("4", "I was a deemed resident of Canada for other reasons."),
            ] if language == "en" else [
                ("1", "Vous étiez un non-résident du Canada."),
                ("2", "Vous étiez un non-résident réputé du Canada."),
                ("3", "Vous étiez un résident réputé du Canada parce que vous avez séjourné au Canada 183 jours ou plus en 2025."),
                ("4", "Vous étiez un résident réputé du Canada pour d'autres raisons."),
            ]
        )
        assert [(option["option_value"], option["option_label"])
                for option in residency["options"]] == expected_residency_options
        repeated_amounts = {
            (field["printed_identifier"], field["occurrence"])
            for field in fields if field["printed_identifier"] in {"27", "101", "130"}
        }
        assert repeated_amounts == {
            (line, occurrence) for line in ("27", "101", "130")
            for occurrence in (0, 1)
        }
        repeated_net_income = {
            field["occurrence"] for field in fields if field["printed_identifier"] == "23600"
        }
        assert repeated_net_income == {0, 1}
        copied_net_income = next(field for field in fields
                                 if field["printed_identifier"] == "23600" and field["occurrence"] == 1)
        assert copied_net_income["value_type"] == "decimal"
        assert copied_net_income["binding_status"] == "candidate_acroform_only"
        assert ("Amount from line 23600" if language == "en" else "Montant de la ligne 23600") in (
            copied_net_income["description"]
        )
        tax_table = {
            (field["printed_identifier"], field["occurrence"]): field
            for field in fields if field["printed_identifier"] in {"72", "73", "74", "75", "76", "77", "78"}
        }
        assert set(tax_table) == {
            (line, occurrence) for line in ("72", "73", "74", "75", "76", "77", "78")
            for occurrence in range(5)
        }
        assert all(
            tax_table[(line, occurrence)]["value_type"] == (
                "percentage" if line == "75" else "decimal"
            )
            for line in ("72", "73", "74", "75", "76", "77", "78")
            for occurrence in range(5)
        )
        assert all(
            (tax_table[(line, occurrence)].get("access") == "readOnly") == (line in {"73", "75", "77"})
            for line in ("72", "73", "74", "75", "76", "77", "78")
            for occurrence in range(5)
        )
        line71 = next(field for field in fields if field["printed_identifier"] == "71")
        assert line71["field_id"] == f"{form_id}:{edition}:line:71:0:decimal"
        assert line71["value_type"] == "decimal"
        assert line71["binding_status"] == "candidate_acroform_only"
        assert line71["widgets"][0]["page_index"] == 4
        assert (
            "Use the amount from line 26000" if language == "en"
            else "Utilisez le montant de la ligne 26000"
        ) in line71["description"]
        residence_category = identity_fields["province_territory_residence_category"]
        assert residence_category["value_type"] == "text"
        assert residence_category["access"] == "readOnly"
        assert residence_category["binding_status"] == "candidate_read_only_static"
        assert residence_category["widgets"][0]["page_index"] == 0
        assert residence_category["description"] == (
            "Residence information. Your province or territory of residence on December 31, 2025. Other."
            if language == "en" else
            "Renseignements sur votre lieu de résidence. Votre province ou territoire de résidence le 31 décembre 2025. Autre."
        )
        assert all(
            tax_table[(line, occurrence)]["binding_status"] == "candidate_acroform_only"
            and len(tax_table[(line, occurrence)]["widgets"]) == 1
            for line in ("72", "73", "74", "75", "76", "77", "78")
            for occurrence in range(5)
        )
    assert all(
        all(all(widget.get(key) is not None for key in (
            "canonical_x0", "canonical_y0", "canonical_x1", "canonical_y1",
        )) for widget in field["widgets"])
        for field in fields
    )
    employment = next(field for field in fields if field["printed_identifier"] == "10100")
    assert employment["value_type"] == "decimal"
    assert ("Employment income" if language == "en" else "Revenus d'emploi") in employment["description"]
    assert employment["binding_status"] == "candidate_acroform_only"
    if form_id == "5013-R":
        for line in ("11700", "21300", "23600", "14700", "32"):
            amount = next(field for field in fields if field["printed_identifier"] == line)
            assert amount["value_type"] == "decimal"
            assert amount["binding_status"] == "candidate_acroform_only"

    writable = [field for field in fields if field.get("access") != "readOnly"]
    readonly = [field for field in fields if field.get("access") == "readOnly"]
    assert len(writable) == writable_count
    assert len(readonly) == (17 if form_id == "5013-R" else 16 if form_id in {"5011-R", "5012-R"} else 1)

    values = {}
    for index, field in enumerate(writable):
        if field["value_type"] == "decimal":
            # This count input is encoded as a decimal semantic type but the
            # PDF picture is integer-only.
            value = "1" if field.get("format_picture") == "num{s z9}" else (
                "0.00" if index % 2 == 0 else "1234.56"
            )
            values[field["field_id"]] = value
        elif field["value_type"] == "text":
            picture = field.get("format_picture") or ""
            if "99999999" in picture:
                value = "20000102"
            elif "9999" in picture:
                value = "0102"
            elif "999-999-9999" in picture:
                value = "416-555-0101"
            elif field["printed_identifier"] == "48900":
                value = "ABCDE"
            elif field["printed_identifier"] == "taxpayer_postal_code":
                value = "A1A 1A1"
            else:
                value = "Test"
            values[field["field_id"]] = value
        elif field["value_type"] == "date":
            values[field["field_id"]] = "2000-01-02"
        elif field["value_type"] == "month_day":
            values[field["field_id"]] = "0102"
        elif field["value_type"] == "boolean":
            values[field["field_id"]] = True
        elif field["value_type"] == "identifier":
            values[field["field_id"]] = (
                "01234" if ":field_key:yukon_first_nation_identifier:" in field["field_id"]
                else "001234567"
            )
        elif field["value_type"] == "enum":
            selectable = [option["option_value"] for option in field["options"]
                          if not option["is_placeholder"] and not option["is_separator"]]
            assert selectable
            values[field["field_id"]] = selectable[0]
        else:
            pytest.fail(f"unexpected writable value type: {field['value_type']!r}")

    selected_ids = [field["field_id"] for field in fields]
    before = read_form(pdf, database, form_id, edition, language, selected_ids)
    Draft202012Validator(json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())).validate(before)
    assert before["status"] == "complete_for_selected_fields"
    assert len(before["fields"]) == len(fields)
    coverage = before["coverage"]
    assert coverage["semantic_field_count"] == len(fields)
    assert coverage["returned_field_count"] == len(fields)
    if form_id in {"5011-R", "5012-R", "5013-R"}:
        assert coverage["read_capability_status"] == "supported"
        assert coverage["accounting_status"] == "complete"
        assert coverage["semantic_coverage_status"] == "complete"
        assert coverage["unclassified_xfa_fields"] == 0
        assert coverage["unclassified_widgets"] == 0
    if form_id in {"5011-R", "5012-R"}:
        # Exercise the unfiltered public CLI path: identity comes from the
        # catalogued XFA fingerprint without requiring LLM credentials.
        clean_env = os.environ.copy()
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
            clean_env.pop(key, None)
        cli_read = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf),
             "--database", str(database)],
            cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
        )
        assert cli_read.returncode == 0, cli_read.stderr
        cli_result = json.loads(cli_read.stdout)
        Draft202012Validator(
            json.loads((ROOT / "specs/schemas/read-result.schema.json").read_text())
        ).validate(cli_result)
        assert cli_result["document"]["form_id"] == form_id
        assert cli_result["document"]["language"] == language
        assert cli_result["status"] == "complete_for_selected_fields"
        assert cli_result["coverage"]["read_capability_status"] == "supported"
        assert cli_result["coverage"]["semantic_coverage_status"] == "complete"
        assert cli_result["coverage"]["unclassified_xfa_fields"] == coverage["unclassified_xfa_fields"]
        assert cli_result["coverage"]["semantic_field_count"] == len(fields)
        assert cli_result["coverage"]["returned_field_count"] == len(cli_result["fields"])
        assert len(cli_result["fields"]) == len(fields)
        assert set(selected_ids) <= {field["field_id"] for field in cli_result["fields"]}
    before_by_id = {field["field_id"]: field for field in before["fields"]}
    assert all(
        before_by_id[field_id]["value_status"] in {"blank", "present"}
        for field_id in values
    )
    readonly_before = {field["field_id"]: before_by_id[field["field_id"]]["value"]
                       for field in readonly}
    if form_id == "5013-R":
        residence_category_id = f"{form_id}:{edition}:field_key:province_territory_residence_category:0:text"
        assert readonly_before[residence_category_id] == ("Other" if language == "en" else "Autre")

    output = tmp_path / f"{form_id.lower()}-filled-{language}.pdf"
    result = fill_form(pdf, values, output, database, form_id, edition, language)
    assert result["status"] == "written_with_readback"
    assert result["readback"] == values

    after = read_form(output, database, form_id, edition, language, selected_ids)
    after_by_id = {field["field_id"]: field for field in after["fields"]}
    assert {field_id: after_by_id[field_id]["value"] for field_id in values} == values
    assert {field["field_id"]: after_by_id[field["field_id"]]["value"]
            for field in readonly} == readonly_before
    assert all(after_by_id[field_id]["evidence"] for field_id in values)

    if form_id in {"5011-R", "5012-R"}:
        for key in expected_residency_keys:
            choice_id = f"{form_id}:{edition}:field_key:{key}:0:enum"
            for option_value in ("yes", "no"):
                choice_output = tmp_path / f"{form_id.lower()}-{key}-{language}-{option_value}.pdf"
                choice_result = fill_form(
                    pdf, {choice_id: option_value}, choice_output,
                    database, form_id, edition, language,
                )
                assert choice_result["readback"] == {choice_id: option_value}
                choice_read = read_form(
                    choice_output, database, form_id, edition, language, [choice_id],
                )
                assert choice_read["fields"][0]["value"] == option_value
        exempt_income_id = (
            f"{form_id}:{edition}:field_key:taxpayer_indian_act_exempt_income:0:boolean"
        )
        exempt_income_field = next(field for field in fields if field["field_id"] == exempt_income_id)
        assert exempt_income_field["value_type"] == "boolean"
        for checkbox_value in (True, False):
            checkbox_output = tmp_path / f"{form_id.lower()}-indian-act-{language}-{checkbox_value}.pdf"
            checkbox_result = fill_form(
                pdf, {exempt_income_id: checkbox_value}, checkbox_output,
                database, form_id, edition, language,
            )
            assert checkbox_result["readback"] == {exempt_income_id: checkbox_value}
            checkbox_read = read_form(
                checkbox_output, database, form_id, edition, language, [exempt_income_id],
            )
            assert checkbox_read["fields"][0]["value"] is checkbox_value

    if form_id == "5013-R":
        residency_id = f"{form_id}:{edition}:field_key:residency_status:0:enum"
        for option_value in ("1", "2", "3", "4"):
            choice_output = tmp_path / f"5013-r-residency-{language}-{option_value}.pdf"
            choice_result = fill_form(
                pdf, {residency_id: option_value}, choice_output,
                database, form_id, edition, language,
            )
            assert choice_result["readback"] == {residency_id: option_value}
            choice_read = read_form(
                choice_output, database, form_id, edition, language, [residency_id],
            )
            assert choice_read["fields"][0]["value"] == option_value
        for key in (
            "foreign_property_over_threshold", "canadian_citizenship",
            "authorize_elections_canada_sharing",
        ):
            choice_id = f"{form_id}:{edition}:field_key:{key}:0:enum"
            field = next(item for item in fields if item["field_id"] == choice_id)
            expected_labels = ["Yes", "No"] if language == "en" else ["Oui", "Non"]
            assert field["binding_status"] == "candidate_acroform_only"
            assert field["dataset_path_candidate"] is None
            assert [option["option_label"] for option in field["options"]] == expected_labels
            for option_value in ("yes", "no"):
                choice_output = tmp_path / f"5013-r-{key}-{language}-{option_value}.pdf"
                choice_result = fill_form(
                    pdf, {choice_id: option_value}, choice_output,
                    database, form_id, edition, language,
                )
                assert choice_result["readback"] == {choice_id: option_value}
                choice_read = read_form(
                    choice_output, database, form_id, edition, language, [choice_id],
                )
                assert choice_read["fields"][0]["value"] == option_value

        preparer_fee_id = f"{form_id}:{edition}:line:49000:0:enum"
        for option_value in ("yes", "no"):
            choice_output = tmp_path / f"5013-r-preparer-fee-{language}-{option_value}.pdf"
            choice_result = fill_form(
                pdf, {preparer_fee_id: option_value}, choice_output,
                database, form_id, edition, language,
            )
            assert choice_result["readback"] == {preparer_fee_id: option_value}
            choice_read = read_form(
                choice_output, database, form_id, edition, language, [preparer_fee_id],
            )
            assert choice_read["fields"][0]["value"] == option_value

        exempt_income_id = exempt_income["field_id"]
        unchecked_output = tmp_path / f"5013-r-exempt-income-unchecked-{language}.pdf"
        unchecked_result = fill_form(
            pdf, {exempt_income_id: False}, unchecked_output,
            database, form_id, edition, language,
        )
        assert unchecked_result["readback"] == {exempt_income_id: False}
        unchecked_read = read_form(
            unchecked_output, database, form_id, edition, language, [exempt_income_id],
        )
        assert unchecked_read["fields"][0]["value"] is False

        # Exercise the supported no-LLM public command path as well as the
        # direct runtime API used by the full mapped-field roundtrip above.
        clean_env = os.environ.copy()
        for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
            clean_env.pop(key, None)
        cli_read = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read", "--pdf", str(pdf),
             "--database", str(database)],
            cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
        )
        assert cli_read.returncode == 0, cli_read.stderr
        cli_blank = json.loads(cli_read.stdout)
        assert cli_blank["status"] == "complete_for_selected_fields"
        assert len(cli_blank["fields"]) == 280
        cli_values = {
            f"{form_id}:{edition}:line:71:0:decimal": "54321.00",
            f"{form_id}:{edition}:line:49000:0:enum": "no",
        }
        cli_values_path = tmp_path / f"5013-r-cli-values-{language}.json"
        cli_values_path.write_text(json.dumps(cli_values), encoding="utf-8")
        cli_output_pdf = tmp_path / f"5013-r-cli-output-{language}.pdf"
        cli_fill = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill", "--template", str(pdf),
             "--values", str(cli_values_path), "--output", str(cli_output_pdf),
             "--form", form_id, "--edition", edition, "--language", language,
             "--database", str(database)],
            cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
        )
        assert cli_fill.returncode == 0, cli_fill.stderr
        assert json.loads(cli_fill.stdout)["readback"] == cli_values
        cli_read_filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read", "--pdf", str(cli_output_pdf),
             "--database", str(database)],
            cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
        )
        assert cli_read_filled.returncode == 0, cli_read_filled.stderr
        cli_values_by_id = {
            field["field_id"]: field["value"]
            for field in json.loads(cli_read_filled.stdout)["fields"]
        }
        assert {field_id: cli_values_by_id[field_id] for field_id in cli_values} == cli_values
        residence_category_id = (
            f"{form_id}:{edition}:field_key:province_territory_residence_category:0:text"
        )
        assert cli_values_by_id[residence_category_id] == ("Other" if language == "en" else "Autre")

    scale = 2.0
    page_indices = sorted({
        widget["page_index"] for field in writable for widget in field["widgets"]
    })
    blank_bytes = pdf.read_bytes()
    populated_bytes = output.read_bytes()
    source_pages = {
        page_index: render_pdf_raster(
            blank_bytes, page_index, scale=scale, include_annotations=True,
        )
        for page_index in page_indices
    }
    populated_pages = {
        page_index: render_pdf_raster(
            populated_bytes, page_index, scale=scale, include_annotations=True,
        )
        for page_index in page_indices
    }

    unchanged = [
        field["field_id"] for field in writable
        if not any(
            _widget_pixels(source_pages[widget["page_index"]], widget, scale)
            != _widget_pixels(populated_pages[widget["page_index"]], widget, scale)
            for widget in field["widgets"]
        )
    ]
    assert unchanged == []
