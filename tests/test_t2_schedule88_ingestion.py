"""Bilingual deterministic intake and read/fill contract for T2 Schedule 88."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form

ROOT = Path(__file__).parents[1]
FORM_ID = "T2SCH88"
EDITION = "T2SCH88-CRA-t2sch88-fill-20"


def test_schedule88_bilingual_all_fields_read_fill_readback(tmp_path):
    database = tmp_path / "schedule88.sqlite"
    expected_types = {
        "business_number": "identifier",
        "corporation_name": "text",
        "tax_year_end": "date",
        "internet_revenue_percentage": "percentage",
        "income_earning_website_count": "integer",
        **{f"website_address_{index}": "text" for index in range(1, 6)},
    }
    for language in ("en", "fr"):
        source = ROOT / "data/sources/t2-indexed" / FORM_ID / language
        manifest_path = next(source.glob("*.manifest.json"))
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")

        ingested = ingest_pdf(pdf_path, manifest, database)
        assert ingested["read_ready"] is True
        assert ingested["fill_ready"] is True

        contract = describe_form(database, FORM_ID, language, EDITION)
        fields = contract["semantic_fields"]
        assert len(fields) == 10
        assert {field["printed_identifier"]: field["value_type"] for field in fields} == expected_types
        expected_labels = (
            {
                "business_number": "Business number. 9 digits, 2 letters, and 4 digits.",
                "corporation_name": "Corporation's name",
                "tax_year_end": "Tax year-end. Date. Year 4 digits. Month 2 digits. Day 2 digits.",
                "internet_revenue_percentage": "What percentage of the corporation’s total gross revenue is generated from the Internet?",
                "income_earning_website_count": "How many Internet web pages or websites does your corporation earn income from?",
                **{f"website_address_{index}": f"Internet web page or website address {index}." for index in range(1, 6)},
            } if language == "en" else {
                "business_number": "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
                "corporation_name": "Nom de la société",
                "tax_year_end": "Fin de l'année d'imposition. Date. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
                "internet_revenue_percentage": "Quel pourcentage du total du revenu brut de la société est généré par Internet?",
                "income_earning_website_count": "Combien de pages ou sites Web sur Internet permettent à votre société de gagner des revenus?",
                **{f"website_address_{index}": f"Adresse de page ou de site Web sur Internet {index}." for index in range(1, 6)},
            }
        )
        for field in fields:
            assert field["description"] == expected_labels[field["printed_identifier"]]
            assert len(field["widgets"]) == 1
            widget = field["widgets"][0]
            rectangle = [widget[f"canonical_{edge}"] for edge in ("x0", "y0", "x1", "y1")]
            assert all(isinstance(coordinate, (int, float)) for coordinate in rectangle)

        artifact = contract["artifacts"][0]
        assert artifact["read_status"] == artifact["fill_status"] == "supported"
        assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
        assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
        blank = read_form(pdf_path, database, FORM_ID, EDITION, language)
        assert len(blank["fields"]) == 10
        assert blank["coverage"]["read_capability_status"] == "supported"

        values = {
            field["field_id"]: {
                "business_number": "123456789RC0001",
                "corporation_name": "Example Corporation",
                "tax_year_end": "2025-12-31",
                "internet_revenue_percentage": "12.34",
                "income_earning_website_count": "7",
                **{f"website_address_{index}": f"https://example{index}.test" for index in range(1, 6)},
            }[field["printed_identifier"]]
            for field in fields
        }
        output = tmp_path / f"{language}-schedule88-filled.pdf"
        filled = fill_form(pdf_path, values, output, database, FORM_ID, EDITION, language)
        assert filled["readback"] == values
        observed = read_form(output, database, FORM_ID, EDITION, language)
        assert {field["field_id"]: field["value"] for field in observed["fields"]} == values
        assert observed["coverage"]["fill_capability_status"] == "supported"
        assert {control["reason"] for control in observed["excluded_controls"]} == {
            "action_button_not_tax_data", "warning_button_not_tax_data",
        }


def test_schedule88_mapping_label_drift_cannot_promote_capability(tmp_path):
    source = ROOT / "data/sources/t2-indexed" / FORM_ID / "en"
    manifest_path = next(source.glob("*.manifest.json"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["xfa_field_mappings"][0]["accessible_label"] = "unverified label"
    pdf_path = manifest_path.with_name(manifest_path.name.removesuffix(".manifest.json") + ".pdf")

    with pytest.raises(ValueError, match="out-of-scope unresolved XFA fields"):
        ingest_pdf(pdf_path, manifest, tmp_path / "drifted-schedule88.sqlite")
