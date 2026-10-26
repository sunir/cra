"""Bilingual T1 return identity-field normalization and PDF roundtrip."""

import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
VALUES = {
    "taxpayer_email": "agent@example.ca",
    "taxpayer_city": "Ottawa",
    "taxpayer_first_name": "Avery",
    "taxpayer_last_name": "Example",
    "taxpayer_mailing_address": "123 Example Street",
    "taxpayer_po_box": "PO Box 456",
    "taxpayer_rural_route": "RR 2",
    "taxpayer_postal_code": "K1A0B1",
    "taxpayer_date_of_birth": "19900102",
    "taxpayer_date_of_death": "20251231",
    "taxpayer_tax_identifier": "012345678",
    "spouse_tax_identifier": "087654321",
    "province_of_residence_dec31": "ON",
    "mailing_address_province": "ON",
    "current_residence_province": "BC",
    "business_jurisdictions": "1",
    "marital_status": "1",
    "correspondence_language": "fr",
    "spouse_first_name": "Jordan",
    "spouse_self_employed": True,
    "taxpayer_indian_act_exempt_income": True,
    "taxpayer_certification_date": "2025-12-31",
    "taxpayer_telephone": "613-555-0199",
    "paid_preparer_name": "Preparer Example",
    "paid_preparer_telephone": "613-555-0123",
    "canadian_citizenship": "yes",
    "authorize_elections_canada_sharing": "no",
    "organ_donor_consent": "yes",
    "taxpayer_marital_status_change_date": "0615",
    "taxpayer_canada_residency_entry_date": "0102",
    "taxpayer_canada_residency_departure_date": "1201",
}


def test_t1_identity_fields_roundtrip_with_bilingual_labels_and_geometry(tmp_path):
    database = tmp_path / "t1-identity.sqlite"
    fixtures = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        fixtures[language] = (pdf, manifest)

    expected_labels = {
        "en": {
            "taxpayer_email": "Email address",
            "taxpayer_city": "City",
            "taxpayer_first_name": "First name",
            "taxpayer_last_name": "Last name",
            "taxpayer_mailing_address": "Mailing address",
            "taxpayer_po_box": "Post Office Box",
            "taxpayer_rural_route": "Rural Route",
            "taxpayer_postal_code": "Postal code",
            "taxpayer_date_of_birth": "Date of birth",
            "taxpayer_date_of_death": "date of death",
            "taxpayer_tax_identifier": "Social insurance number",
            "spouse_tax_identifier": "Their social insurance number",
            "province_of_residence_dec31": "Your province or territory of residence on December 31, 2025",
            "mailing_address_province": "Province. Territory.",
            "current_residence_province": "Your current province or territory of residence",
            "business_jurisdictions": "Provinces or territories where your businesses had permanent establishments",
            "marital_status": "Marital status on December 31, 2025",
            "correspondence_language": "Your language of correspondence",
            "spouse_first_name": "Their first name",
            "spouse_self_employed": "Tick this box if they were self-employed in 2025",
            "taxpayer_indian_act_exempt_income": "Tick this box if you have income that is exempt under the Indian Act",
            "taxpayer_certification_date": "Date. Year 4 digits. Month 2 digits. Day 2 digits.",
            "taxpayer_telephone": "Telephone number",
            "paid_preparer_name": "Name of tax professional",
            "paid_preparer_telephone": "Telephone number of tax professional",
            "canadian_citizenship": "Do you have Canadian citizenship?",
            "authorize_elections_canada_sharing": "do you authorize the Canada Revenue Agency",
            "organ_donor_consent": "Consent to share contact information",
            "taxpayer_marital_status_change_date": "marital status changed in 2025",
            "taxpayer_canada_residency_entry_date": "became a resident of Canada in 2025",
            "taxpayer_canada_residency_departure_date": "ceased to be a resident of Canada in 2025",
        },
        "fr": {
            "taxpayer_email": "Adresse courriel",
            "taxpayer_city": "Ville",
            "taxpayer_first_name": "Prénom",
            "taxpayer_last_name": "Nom de famille",
            "taxpayer_mailing_address": "Adresse postale",
            "taxpayer_po_box": "Case postale",
            "taxpayer_rural_route": "Route rurale",
            "taxpayer_postal_code": "Code postal",
            "taxpayer_date_of_birth": "Date de naissance",
            "taxpayer_date_of_death": "date du décès",
            "taxpayer_tax_identifier": "Numéro d'assurance sociale",
            "spouse_tax_identifier": "Son numéro d'assurance sociale",
            "province_of_residence_dec31": "Votre province ou territoire de résidence le 31 décembre 2025",
            "mailing_address_province": "Choisissez votre province ou votre territoire",
            "current_residence_province": "Province ou territoire où vous résidez actuellement",
            "business_jurisdictions": "Provinces ou territoires où vos entreprises possédaient des établissements stables",
            "marital_status": "État civil le 31 décembre 2025",
            "correspondence_language": "Votre langue de correspondance",
            "spouse_first_name": "Son prénom",
            "spouse_self_employed": "Cochez cette case s'il était travailleur indépendant en 2025",
            "taxpayer_indian_act_exempt_income": "Cochez cette case si vous avez un revenu exonéré selon la Loi sur les Indiens",
            "taxpayer_certification_date": "Date. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
            "taxpayer_telephone": "Numéro de téléphone",
            "paid_preparer_name": "Nom du fiscaliste",
            "paid_preparer_telephone": "Numéro de téléphone du fiscaliste",
            "canadian_citizenship": "Avez-vous la citoyenneté canadienne?",
            "authorize_elections_canada_sharing": "autorisez-vous l'Agence du revenu du Canada",
            "organ_donor_consent": "Consentement à partager des informations de contact",
            "taxpayer_marital_status_change_date": "état civil a changé en 2025",
            "taxpayer_canada_residency_entry_date": "devenu résident du Canada aux fins de l'impôt en 2025",
            "taxpayer_canada_residency_departure_date": "cessé d'être résident du Canada aux fins de l'impôt en 2025",
        },
    }
    canonical_ids = None
    for language, (pdf, manifest) in fixtures.items():
        contract = describe_form(database, "5006-R", language, manifest["edition"])
        fee_choice = next(
            field for field in contract["semantic_fields"]
            if field["printed_identifier"] == "49000" and field["value_type"] == "enum"
        )
        assert fee_choice["description"] == (
            "Des frais ont-ils été facturés?" if language == "fr" else "Was a fee charged?"
        )
        assert fee_choice["binding_status"] == "candidate_acroform_only"
        assert [option["option_value"] for option in fee_choice["options"]] == ["yes", "no"]
        assert [option["option_label"] for option in fee_choice["options"]] == (
            ["Oui", "Non"] if language == "fr" else ["Yes", "No"]
        )
        assert all(option["mapping_status"] == "verified_repeated_checkbox_enum"
                   for option in fee_choice["options"])
        for answer in ("yes", "no"):
            fee_output = tmp_path / f"t1-{language}-preparer-fee-{answer}.pdf"
            fee_fill = fill_form(
                pdf, {fee_choice["field_id"]: answer}, fee_output, database,
                "5006-R", manifest["edition"], language,
            )
            assert fee_fill["readback"] == {fee_choice["field_id"]: answer}
            fee_read = read_form(
                fee_output, database, "5006-R", manifest["edition"], language,
                [fee_choice["field_id"]],
            )["fields"][0]
            assert fee_read["value"] == answer and fee_read["value_status"] == "present"
        fields = {
            field["printed_identifier"]: field
            for field in contract["semantic_fields"]
            if field["identifier_kind"] == "field_key"
        }
        assert set(fields) == set(VALUES)
        if canonical_ids is None:
            canonical_ids = {key: fields[key]["field_id"] for key in VALUES}
        else:
            assert {key: fields[key]["field_id"] for key in VALUES} == canonical_ids

        for key, field in fields.items():
            assert expected_labels[language][key] in field["description"]
            if key in {"taxpayer_tax_identifier", "spouse_tax_identifier"}:
                assert field["value_type"] == "identifier"
                assert field["binding_status"] == "candidate"
                assert field["dataset_match_status"] == "unique_name_candidate"
            elif key in {
                "province_of_residence_dec31", "mailing_address_province",
                "current_residence_province", "business_jurisdictions", "marital_status",
                "correspondence_language", "canadian_citizenship",
                "authorize_elections_canada_sharing", "organ_donor_consent",
            }:
                assert field["value_type"] == "enum"
                if key == "business_jurisdictions":
                    ontario_value = "1"
                    ontario_label = "Plusieurs juridictions" if language == "fr" else "Multiple Jurisdictions"
                elif key == "marital_status":
                    ontario_value = "1"
                    ontario_label = "Marié" if language == "fr" else "Married"
                    assert [option["option_value"] for option in field["options"]] == [
                        str(value) for value in range(1, 7)
                    ]
                    assert [option["option_label"] for option in field["options"]] == (
                        ["Marié", "Conjoint de fait", "Veuf", "Divorcé", "Séparé", "Célibataire"]
                        if language == "fr"
                        else ["Married", "Living common-law", "Widowed", "Divorced", "Separated", "Single"]
                    )
                    assert len(field["widgets"]) == 6
                elif key == "correspondence_language":
                    assert [option["option_value"] for option in field["options"]] == ["en", "fr"]
                    assert [option["option_label"] for option in field["options"]] == ["English", "Français"]
                    assert len(field["widgets"]) == 2
                    ontario_value = "fr"
                    ontario_label = "Français"
                elif key in {"canadian_citizenship", "authorize_elections_canada_sharing"}:
                    assert [option["option_value"] for option in field["options"]] == ["yes", "no"]
                    assert [option["option_label"] for option in field["options"]] == (
                        ["Oui", "Non"] if language == "fr" else ["Yes", "No"]
                    )
                    assert len(field["widgets"]) == 2
                    ontario_value = "yes"
                    ontario_label = "Oui" if language == "fr" else "Yes"
                elif key == "organ_donor_consent":
                    assert [option["option_value"] for option in field["options"]] == ["yes", "no"]
                    assert [option["option_label"] for option in field["options"]] == (
                        ["Oui", "Non"] if language == "fr" else ["Yes", "No"]
                    )
                    assert len(field["widgets"]) == 2
                    ontario_value = "yes"
                    ontario_label = "Oui" if language == "fr" else "Yes"
                else:
                    ontario_value = (
                        "8" if key == "mailing_address_province" and language == "fr" else "ON"
                    )
                    ontario_label = "ON" if key == "mailing_address_province" else "Ontario"
                ontario = next(
                    option for option in field["options"]
                    if option["option_value"] == ontario_value
                )
                assert ontario["option_label"] == ontario_label
            elif key in {"spouse_self_employed", "taxpayer_indian_act_exempt_income"}:
                assert field["value_type"] == "boolean"
                raw_control = next(
                    raw_field for artifact in contract["artifacts"]
                    for raw_field in artifact["fields"]
                    if raw_field["template_path"] == field["source_template_path"]
                )
                assert [state["value"] for state in raw_control["control_states"]] == ["1", "0", "2"]
                assert raw_control["control_states"][1]["is_default"] is True
                assert field["widgets"][0]["appearance_states"] == ["/1", "/Off"]
            elif key == "taxpayer_certification_date":
                assert field["value_type"] == "date"
                assert field["format_picture"] == "text{9999-99-99}"
            elif key.endswith("_date"):
                assert field["value_type"] == "month_day"
                assert field["format_picture"] == "text{9999}"
            else:
                assert field["value_type"] == "text"
            assert field["binding_status"] == (
                "candidate_acroform_only" if key in {
                "correspondence_language", "canadian_citizenship",
                    "authorize_elections_canada_sharing", "organ_donor_consent",
                    "taxpayer_marital_status_change_date", "taxpayer_canada_residency_entry_date",
                    "taxpayer_canada_residency_departure_date",
                } else "candidate"
            )
            assert field["dataset_match_status"] == (
                "acroform_only_exact_path" if key in {
                "correspondence_language", "canadian_citizenship",
                    "authorize_elections_canada_sharing", "organ_donor_consent",
                    "taxpayer_marital_status_change_date", "taxpayer_canada_residency_entry_date",
                    "taxpayer_canada_residency_departure_date",
                }
                else "unique_name_candidate"
            )
            assert field["pdf_match_status"] == (
                "verified_checkbox_group" if key in {
                    "marital_status", "correspondence_language", "canadian_citizenship",
                    "authorize_elections_canada_sharing", "organ_donor_consent",
                }
                else "unique_exact_path"
            )
            assert field["widgets"]
            expected_page = (
                7 if key in {
                    "taxpayer_certification_date", "taxpayer_telephone",
                    "paid_preparer_name", "paid_preparer_telephone",
                }
                else 1 if key in {"taxpayer_indian_act_exempt_income", "canadian_citizenship",
                                  "authorize_elections_canada_sharing", "organ_donor_consent"} else 0
            )
            assert all(widget["page_index"] == expected_page for widget in field["widgets"])

        values = {
            **VALUES,
            # The French mailing-province dropdown stores positional XFA values;
            # its localized option label identifies Ontario as saved value 8.
            "mailing_address_province": "8" if language == "fr" else "ON",
            "correspondence_language": "fr" if language == "en" else "en",
        }
        requested = {key: fields[key]["field_id"] for key in values}
        blank = read_form(pdf, database, "5006-R", manifest["edition"], language, list(requested.values()))
        by_field_id = {item["field_id"]: item for item in blank["fields"]}
        assert all(
            item["value_status"] == "blank" and item["evidence"]
            for field_id, item in by_field_id.items()
            if field_id not in {
                fields["spouse_self_employed"]["field_id"],
                fields["taxpayer_indian_act_exempt_income"]["field_id"],
            }
        )
        for boolean_key in ("spouse_self_employed", "taxpayer_indian_act_exempt_income"):
            unchecked_template_value = by_field_id[fields[boolean_key]["field_id"]]
            assert unchecked_template_value["value"] is False
            assert unchecked_template_value["value_status"] == "present"
        output = tmp_path / f"t1-identity-{language}.pdf"
        filled = fill_form(
            pdf,
            {requested[key]: value for key, value in values.items()},
            output,
            database,
            "5006-R",
            manifest["edition"],
            language,
        )
        assert filled["written"] == [requested[key] for key in values]
        readback = read_form(output, database, "5006-R", manifest["edition"], language, list(requested.values()))
        assert {item["field_id"]: item["value"] for item in readback["fields"]} == {
            requested[key]: value for key, value in values.items()
        }
        for question_key in (
            "canadian_citizenship", "authorize_elections_canada_sharing", "organ_donor_consent",
        ):
            question_id = fields[question_key]["field_id"]
            for answer in ("yes", "no"):
                answer_output = tmp_path / f"t1-{language}-{question_key}-{answer}.pdf"
                answer_fill = fill_form(
                    pdf, {question_id: answer}, answer_output, database,
                    "5006-R", manifest["edition"], language,
                )
                assert answer_fill["readback"] == {question_id: answer}
                answer_read = read_form(
                    answer_output, database, "5006-R", manifest["edition"], language,
                    [question_id],
                )["fields"][0]
                assert answer_read["value"] == answer
                assert answer_read["value_status"] == "present"
        for item in readback["fields"]:
            assert item["evidence"]
            if item["field_id"] == fields["correspondence_language"]["field_id"]:
                assert all("widget_id" in evidence for evidence in item["evidence"])
                assert all(widget["x0"] is not None and widget["y0"] is not None
                           and widget["x1"] is not None and widget["y1"] is not None
                           for widget in fields["correspondence_language"]["widgets"])
            else:
                assert all("bbox" in evidence for evidence in item["evidence"])
        unchecked_output = tmp_path / f"t1-identity-{language}-checkboxes-unchecked.pdf"
        unchecked_values = {
            fields[key]["field_id"]: False
            for key in ("spouse_self_employed", "taxpayer_indian_act_exempt_income")
        }
        unchecked = fill_form(
            pdf, unchecked_values, unchecked_output, database,
            "5006-R", manifest["edition"], language,
        )
        assert unchecked["readback"] == unchecked_values
        unchecked_readback = read_form(
            unchecked_output, database, "5006-R", manifest["edition"], language,
            list(unchecked_values),
        )["fields"]
        assert all(item["value"] is False and item["value_status"] == "present"
                   and item["raw_value"] == {"xfa": "0", "pdf": "/Off"}
                   for item in unchecked_readback)
        invalid_date_output = tmp_path / f"t1-identity-{language}-invalid-certification-date.pdf"
        with pytest.raises(ValueError, match="ISO date string"):
            fill_form(
                pdf,
                {fields["taxpayer_certification_date"]["field_id"]: "2025-02-30"},
                invalid_date_output,
                database,
                "5006-R",
                manifest["edition"],
                language,
            )
        assert not invalid_date_output.exists()
        invalid_month_day_output = tmp_path / f"t1-identity-{language}-invalid-month-day.pdf"
        with pytest.raises(ValueError, match="valid MMDD month/day string"):
            fill_form(
                pdf, {fields["taxpayer_marital_status_change_date"]["field_id"]: "0230"},
                invalid_month_day_output, database, "5006-R", manifest["edition"], language,
            )
        assert not invalid_month_day_output.exists()
        if language == "en":
            tax_id = requested["taxpayer_tax_identifier"]
            for invalid in ("1234567890", "12345ABCD"):
                rejected_output = tmp_path / f"t1-tax-id-invalid-{invalid}.pdf"
                with pytest.raises(ValueError, match="digit identifier"):
                    fill_form(
                        pdf, {tax_id: invalid}, rejected_output, database,
                        "5006-R", manifest["edition"], language,
                    )
                assert not rejected_output.exists()


def test_all_typed_t1_return_candidates_roundtrip_bilingually(tmp_path):
    """Fill the complete current writable semantic slice in both languages."""
    database = tmp_path / "t1-all-candidates.sqlite"
    fixtures = {}
    for language, suffix in (("en", "e"), ("fr", "f")):
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        fixtures[language] = (pdf, manifest)

    for language, (pdf, manifest) in fixtures.items():
        contract = describe_form(database, "5006-R", language, manifest["edition"])
        candidates = [
            field for field in contract["semantic_fields"]
            if field["binding_status"] in {
                "candidate", "candidate_acroform_only", "candidate_read_only_calculated",
            }
        ]
        assert len(candidates) == 272
        coverage = contract["artifacts"][0]["coverage"]["counts"]
        assert coverage["unclassified_widgets"] == 0
        assert coverage["unclassified_xfa_fields"] == 0
        line108 = sorted(
            (field for field in candidates
             if field["identifier_kind"] == "line" and field["printed_identifier"] == "108"),
            key=lambda field: field["occurrence"],
        )
        assert len(line108) == 2 and [field["occurrence"] for field in line108] == [0, 1]
        assert [field["source_template_path"].rsplit(".", 1)[-1] for field in line108] == [
            "Amount1", "Amount2",
        ]
        assert all(field["binding_status"] == "candidate_acroform_only" for field in line108)
        assert line108[0]["description"] == (
            "Montant de la ligne 23600." if language == "fr" else "Amount from line 23600."
        )
        assert ("multiplied by 3%" in line108[1]["description"] if language == "en" else
                "multipliée par 3 %" in line108[1]["description"])
        assert any(
            rule["rule_kind"] == "calculation_instruction"
            and any(target["field_id"] == line108[1]["field_id"] for target in rule["field_targets"])
            for rule in contract["rules"]
        )
        basic_personal_amount = next(
            field for field in candidates if field["printed_identifier"] == "30000"
        )
        assert (
            "calculate the amount" in basic_personal_amount["description"]
            if language == "en"
            else "calculer le montant" in basic_personal_amount["description"]
        )
        assert any(
            rule["rule_kind"] == "calculation_instruction"
            and rule["logic_status"] == "written_only"
            and ("Federal Worksheet" in rule["rule_text"]
                 if language == "en" else "feuille de travail fédérale" in rule["rule_text"])
            and any(target["field_id"] == basic_personal_amount["field_id"]
                    for target in rule["field_targets"])
            for rule in contract["rules"]
        ), f"missing localized written-only calculation rule for line 30000 ({language})"
        for printed_line in ("27", "96", "125"):
            repeated = sorted(
                (field for field in candidates
                 if field["identifier_kind"] == "line"
                 and field["printed_identifier"] == printed_line),
                key=lambda field: field["occurrence"],
            )
            assert len(repeated) == 2
            assert [field["occurrence"] for field in repeated] == [0, 1]
            assert all(field["value_type"] == "decimal"
                       and field["binding_status"] == "candidate_acroform_only"
                       for field in repeated)
        federal_tax_rows = {
            line: sorted(
                (field for field in candidates if field["printed_identifier"] == line),
                key=lambda field: field["occurrence"],
            )
            for line in ("70", "71", "72", "73", "74", "75", "76")
        }
        assert all(
            len(fields) == 5 and [field["occurrence"] for field in fields] == list(range(5))
            for fields in federal_tax_rows.values()
        )
        assert all(field["value_type"] == "percentage" for field in federal_tax_rows["73"])
        assert all(
            field["value_type"] == "decimal"
            for line, fields in federal_tax_rows.items() if line != "73"
            for field in fields
        )
        assert all(
            field["access"] == "readOnly"
            and field["binding_status"] == "candidate_read_only_calculated"
            for line in ("71", "73", "75") for field in federal_tax_rows[line]
        )
        for line_fields in federal_tax_rows.values():
            for field in line_fields:
                bracket_rules = [
                    rule for rule in contract["rules"]
                    if rule["rule_kind"] == "conditional_instruction"
                    and rule["logic_status"] == "written_only"
                    and any(target["field_id"] == field["field_id"] for target in rule["field_targets"])
                ]
                assert len(bracket_rules) == 1, field["field_id"]
                assert bracket_rules[0]["condition_text"].startswith(
                    "Line 26000 is" if language == "en" else "La ligne 26000 est"
                )
        repeated_amounts = {
            line: sorted(
                (field for field in candidates if field["printed_identifier"] == line),
                key=lambda field: field["occurrence"],
            )
            for line in ("11700", "21300", "23600")
        }
        assert all(len(fields) == 2 for fields in repeated_amounts.values())
        assert all(
            [field["occurrence"] for field in fields] == [0, 1]
            and all(field["value_type"] == "decimal" for field in fields)
            and all(field["binding_status"] == "candidate_acroform_only" for field in fields)
            for fields in repeated_amounts.values()
        )
        assert all(
            "Info_Spouse_CLP" in fields[0]["source_template_path"]
            for fields in repeated_amounts.values()
        )
        read_only_rate = next(
            field for field in candidates
            if field["printed_identifier"] == "114"
        )
        assert read_only_rate["value_type"] == "percentage"
        assert read_only_rate["format_picture"].startswith("num{zzzz9.9")
        assert read_only_rate["format_picture"].endswith("%}")
        assert read_only_rate["access"] == "readOnly"
        fields = [field for field in candidates if field.get("access") != "readOnly"]
        assert len(fields) == 256
        assert {field["value_type"] for field in fields} == {
            "decimal", "text", "enum", "identifier", "boolean", "date", "month_day",
        }

        values = {}
        for index, field in enumerate(fields):
            value_type = field["value_type"]
            if value_type == "decimal":
                value = "0.00" if index % 2 == 0 else "1234.56"
            elif value_type == "text":
                value = "20251231" if field.get("format_picture") == "text{99999999}" else f"T{index}"
            elif value_type == "identifier":
                value = "012345678"
            elif value_type == "enum":
                selectable = [
                    option["option_value"] for option in field["options"]
                    if option["mapping_status"] in {
                        "mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum",
                    }
                    and not option["is_placeholder"] and not option["is_separator"]
                ]
                assert selectable, field["field_id"]
                value = selectable[0]
            elif value_type == "boolean":
                value = True
            elif value_type == "date":
                value = "2025-12-31"
            elif value_type == "month_day":
                value = "1231"
            else:
                raise AssertionError(f"unexpected writable T1 field type {value_type!r}")
            values[field["field_id"]] = value

        output = tmp_path / f"t1-{language}-all-candidates.pdf"
        filled = fill_form(pdf, values, output, database, "5006-R", manifest["edition"], language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values

        readback = read_form(
            output, database, "5006-R", manifest["edition"], language,
            [field["field_id"] for field in candidates],
        )
        assert len(readback["fields"]) == len(candidates)
        observed = {field["field_id"]: field for field in readback["fields"]}
        assert {field_id: observed[field_id]["value"] for field_id in values} == values
        assert all(field["value_status"] == "present" for field in readback["fields"])
        for line in ("71", "73", "75"):
            for field in federal_tax_rows[line]:
                with pytest.raises(ValueError, match="read-only"):
                    fill_form(
                        pdf, {field["field_id"]: "1"}, output, database,
                        "5006-R", manifest["edition"], language,
                    )
        rate_read = read_form(
            pdf, database, "5006-R", manifest["edition"], language,
            [read_only_rate["field_id"]],
        )["fields"][0]
        assert rate_read["value_type"] == "percentage"
        assert rate_read["value"] == "14.5"
        assert rate_read["raw_value"] == ("14.5%" if language == "en" else "14,5 %")
        assert rate_read["value_status"] == "present"
        rejected_output = tmp_path / f"t1-{language}-rate-overwrite.pdf"
        with pytest.raises(ValueError, match="read-only"):
            fill_form(
                pdf, {read_only_rate["field_id"]: "15"}, rejected_output,
                database, "5006-R", manifest["edition"], language,
            )
        assert not rejected_output.exists()
