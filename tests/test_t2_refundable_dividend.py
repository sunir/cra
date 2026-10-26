"""Bilingual T2 refundable-dividend-tax-on-hand fields roundtrip by exact path."""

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
PATH_BY_ID = {
    f"T2:{EDITION}:field_key:refundable_dividend_line_530:0:decimal":
        "form1.Page7.RefundableDividend.Amount_530",
    f"T2:{EDITION}:field_key:refundable_dividend_line_545:0:decimal":
        "form1.Page7.RefundableDividend.Amount_545",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_H:0:decimal":
        "form1.Page7.RefundableDividend.AmountH",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_C:0:decimal":
        "form1.Page7.RefundableDividend.Amount_C",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_D:0:decimal":
        "form1.Page7.RefundableDividend.Amount_D",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_E:0:decimal":
        "form1.Page7.RefundableDividend.Amount_E1",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_E:1:decimal":
        "form1.Page7.RefundableDividend.Amount_E2",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_I:0:decimal":
        "form1.Page7.RefundableDividend.Amount_I",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_J:0:decimal":
        "form1.Page7.RefundableDividend.Amount_J",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_K:0:decimal":
        "form1.Page7.RefundableDividend.Amount_K",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_L:0:decimal":
        "form1.Page7.RefundableDividend.Amount_L1",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_L:1:decimal":
        "form1.Page7.RefundableDividend.Amount_L2",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_O:0:decimal":
        "form1.Page7.RefundableDividend.Amount_O",
    f"T2:{EDITION}:field_key:refundable_dividend_amount_P:0:decimal":
        "form1.Page7.RefundableDividend.Amount_P",
}
VALUES = {field_id: f"{index + 1001}.25" for index, field_id in enumerate(PATH_BY_ID)}


def _localized_path(language, path):
    return path.replace("AmountH", "Amount_H") if language == "fr" else path


def test_t2_refundable_dividend_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-refundable-dividend.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    fragments = {
        "en": {
            "Amount_530": "Total of amounts A, F, and Q minus amount G. If negative, enter 0.",
            "Amount_545": "Total of amounts B, H, M, and P minus amount N. If negative, enter 0.",
            "AmountH": "Refundable portion of Part 1 tax from line 450 on page 6.",
            "Amount_C": "Part 4 tax payable on taxable dividends from connected corporations.",
            "Amount_D": "Part 4 tax payable on eligible dividends from non-connected corporations.",
            "Amount_E1": "Subtotal. Amount C plus amount D. Instance 1.",
            "Amount_E2": "Subtotal. Instance 2.",
            "Amount_I": "Part 4 tax before deductions.",
            "Amount_J": "Part 4 tax allocated to eligible refundable dividend tax on hand.",
            "Amount_K": "Part 4 tax reduction due to Part 4.1 tax payable.",
            "Amount_L1": "Amount I minus total of amounts J and K. Instance 1.",
            "Amount_L2": "Subtotal. Instance 2.",
            "Amount_O": "38 and one-third % of the total losses applied against Part 4 tax.",
            "Amount_P": "If negative enter 0.",
        },
        "fr": {
            "Amount_530": "Total des montants A, F et Q moins montant G. Si négatif, inscrivez 0.",
            "Amount_545": "Total des montants B, H, M et P moins montant N. Si négatif, inscrivez 0.",
            "Amount_H": "Fraction remboursable de l'impôt de la partie 1. Ligne 450 page 6.",
            "Amount_C": "Impôt de la partie 4 à payer sur des dividendes imposables reçus de sociétés rattachées.",
            "Amount_D": "Impôt de la partie 4 à payer sur des dividendes déterminés reçus de sociétés non rattachées.",
            "Amount_E1": "Total partiel. Montant C plus montant D. Cas 1.",
            "Amount_E2": "Total partiel. Cas 2.",
            "Amount_I": "Impôt de la partie 4 avant déductions.",
            "Amount_J": "Impôt de la partie 4 attribué à l'impôt en main remboursable au titre de dividendes déterminés.",
            "Amount_K": "Réduction de l'impôt de la partie 4 en raison de l'impôt de la partie 4.1 à payer.",
            "Amount_L1": "Montant I moins total des montants J et K. Cas 1.",
            "Amount_L2": "Total partiel. Cas 2.",
            "Amount_O": "38 et un tiers % du total des pertes appliquées en réduction de l'impôt de la partie 4.",
            "Amount_P": "Si négatif, inscrivez 0.",
        },
    }
    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in PATH_BY_ID}
        assert {field["source_template_path"] for field in selected.values()} == {
            _localized_path(language, path) for path in PATH_BY_ID.values()
        }
        assert all(field["value_type"] == "decimal" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in selected.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in selected.values())
        for field in selected.values():
            leaf = field["source_template_path"].rsplit(".", 1)[-1]
            assert fragments[language][leaf] in field["description"]
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 6
            assert field["widgets"][0]["x0"] is not None

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-refundable-dividend.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES

        for key, kind, fragment in (
            ("refundable_dividend_line_530", "zero_floor_instruction",
             "If negative" if language == "en" else "Si négatif"),
            ("refundable_dividend_amount_E", "calculation_instruction", "plus"),
            ("refundable_dividend_amount_P", "zero_floor_instruction",
             "If negative" if language == "en" else "Si négatif"),
        ):
            field_id = f"T2:{EDITION}:field_key:{key}:0:decimal"
            path = _localized_path(language, PATH_BY_ID[field_id])
            assert any(
                rule["source_template_path"] == path and rule["rule_kind"] == kind
                and fragment.casefold() in ((rule.get("condition_text") or "") + " " + rule["rule_text"]).casefold()
                and any(target["field_id"] == field_id for target in rule["field_targets"])
                for rule in contract["rules"]
            )
