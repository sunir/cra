"""Bilingual T2 dividend-refund calculations roundtrip as sourced values."""

import json
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "T2-2025-and-later-2026-05-04"
FIXTURES = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}
CODES = ("AA", "BB", "CC", "DD", "EE", "FF", "GG", "HH", "II", "JJ")
PATH_BY_ID = {
    f"T2:{EDITION}:field_key:dividend_refund_amount_{code}:0:decimal":
        f"form1.Page7.DividendRefund.Amount_{code}"
    for code in CODES
}
VALUES = {field_id: f"{index + 801}.50" for index, field_id in enumerate(PATH_BY_ID)}


def test_t2_dividend_refund_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-dividend-refund.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    fragments = {
        "en": {
            "AA": "38 and one-third % of total eligible dividends paid in the tax year.",
            "BB": "Eligible refundable dividend tax on hand balance at the end of the tax year.",
            "CC": "whichever is less.",
            "DD": "38 and one-third % of total non-eligible taxable dividends paid in the tax year.",
            "EE": "Non-eligible refundable dividend tax on hand balance at the end of the tax year.",
            "FF": "whichever is less.",
            "GG": "If negative enter 0.",
            "HH": "If negative enter 0.",
            "II": "whichever is less.",
            "JJ": "Enter amount JJ on line 784 on page 9.",
        },
        "fr": {
            "AA": "38 et un tiers % du total des dividendes déterminés versés",
            "BB": "Solde de l'impôt en main remboursable au titre de dividendes déterminés",
            "CC": "Le moins élevé des montants AA ou BB.",
            "DD": "38 et un tiers % du total des dividendes non déterminés imposables versés",
            "EE": "Solde de l'impôt en main remboursable au titre de dividendes non déterminés",
            "FF": "Le moins élevé des montants DD ou EE.",
            "GG": "Si négatif, inscrivez 0.",
            "HH": "Si négatif, inscrivez 0.",
            "II": "Le moins élevé des montants GG ou HH.",
            "JJ": "Inscrivez le montant JJ à la ligne 784, page 9.",
        },
    }
    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in PATH_BY_ID}
        assert {field["source_template_path"] for field in selected.values()} == set(PATH_BY_ID.values())
        assert all(field["identifier_kind"] == "field_key" for field in selected.values())
        assert all(field["printed_identifier"] in CODES for field in selected.values())
        assert all(field["value_type"] == "decimal" for field in selected.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in selected.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        for field in selected.values():
            code = field["printed_identifier"]
            assert fragments[language][code] in field["description"]
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 6
            assert field["widgets"][0]["x0"] is not None

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-dividend-refund.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES

        for code, kind, fragment in (
            ("CC", "conditional_instruction", "whichever is less" if language == "en" else "Le moins élevé"),
            ("GG", "zero_floor_instruction", "If negative" if language == "en" else "Si négatif"),
            ("JJ", "calculation_instruction", "plus" if language == "en" else "plus"),
        ):
            field_id = f"T2:{EDITION}:field_key:dividend_refund_amount_{code}:0:decimal"
            path = PATH_BY_ID[field_id]
            assert any(
                rule["source_template_path"] == path and rule["rule_kind"] == kind
                and fragment.casefold() in ((rule.get("condition_text") or "") + " " + rule["rule_text"]).casefold()
                and any(target["field_id"] == field_id for target in rule["field_targets"])
                for rule in contract["rules"]
            )
