"""Bilingual T2 final-page totals, refund, balance, and code controls."""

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
EXPECTED = {
    f"T2:{EDITION}:line:784:0:decimal": "12.00",
    f"T2:{EDITION}:line:890:0:decimal": "100.00",
    f"T2:{EDITION}:line:890:1:decimal": "101.00",
    f"T2:{EDITION}:field_key:federal_tax_total:0:decimal": "42.00",
    f"T2:{EDITION}:field_key:balance_result:0:decimal": "1.00",
    f"T2:{EDITION}:field_key:refund_amount:0:decimal": "2.00",
    f"T2:{EDITION}:field_key:balance_owing:0:decimal": "3.00",
    f"T2:{EDITION}:line:894:0:identifier": "0042",
}
SOURCE_PATHS = {
    f"T2:{EDITION}:line:784:0:decimal": "form1.Page9.Summary_sub.Amount_784",
    f"T2:{EDITION}:line:890:0:decimal": "form1.Page9.Summary_sub.Amount_890",
    f"T2:{EDITION}:line:890:1:decimal": "form1.Page9.Summary_sub.Amount_B",
    f"T2:{EDITION}:field_key:federal_tax_total:0:decimal": "form1.Page9.Summary_sub.Amount_Fed_tax",
    f"T2:{EDITION}:field_key:balance_result:0:decimal": "form1.Page9.Summary_sub.Amount_Balance",
    f"T2:{EDITION}:field_key:refund_amount:0:decimal": "form1.Page9.Summary_sub.Amount_Refund",
    f"T2:{EDITION}:field_key:balance_owing:0:decimal": "form1.Page9.Summary_sub.Amount_BO",
    f"T2:{EDITION}:line:894:0:identifier": "form1.Page9.Summary_sub.Field_894",
}


def test_t2_summary_output_fields_roundtrip_bilingually_without_tax_logic(tmp_path):
    database = tmp_path / "t2-summary-outputs.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    expected_fragments = {
        "en": {
            "Amount_784": "Line 784. Dividend refund",
            "Amount_890": "Line 890. Amount B. Total credits",
            "Amount_B": "Line 890. Amount B. Total credits",
            "Amount_Fed_tax": "Total federal tax. Add lines",
            "Amount_Balance": "Balance. Amount A minus amount B",
            "Amount_Refund": "Refund. Your result is negative",
            "Amount_BO": "Balance owing. Your result is positive",
            "Field_894": "Line 894. Refund code.",
        },
        "fr": {
            "Amount_784": "Ligne 784. Remboursement au titre de dividendes",
            "Amount_890": "Ligne 890. Montant B. Total des crédits",
            "Amount_B": "Ligne 890. Montant B. Total des crédits",
            "Amount_Fed_tax": "Total de l'impôt fédéral. Additionnez les lignes",
            "Amount_Balance": "Solde. Montant A moins montant B",
            "Amount_Refund": "Remboursement. Votre résultat est négatif",
            "Amount_BO": "Solde dû. Votre résultat est positif",
            "Field_894": "Ligne 894. Code de remboursement.",
        },
    }
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in EXPECTED}
        assert {field["source_template_path"] for field in selected.values()} == set(SOURCE_PATHS.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in selected.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        assert all(len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == 8
                   and field["widgets"][0]["x0"] is not None for field in selected.values())
        for leaf, fragment in expected_fragments[language].items():
            field = next(item for item in selected.values()
                         if item["source_template_path"].endswith(f".{leaf}"))
            assert fragment in field["description"]
        assert selected[f"T2:{EDITION}:line:894:0:identifier"]["value_type"] == "identifier"
        assert selected[f"T2:{EDITION}:line:890:0:decimal"]["occurrence"] == 0
        assert selected[f"T2:{EDITION}:line:890:1:decimal"]["occurrence"] == 1

        blank = read_form(pdf, database, "T2", EDITION, language, list(EXPECTED))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])

        output = tmp_path / f"t2-{language}-summary-outputs.pdf"
        filled = fill_form(pdf, EXPECTED, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == EXPECTED
        readback = read_form(output, database, "T2", EDITION, language, list(EXPECTED))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == EXPECTED
        assert all(field["value_status"] == "present" and field["evidence"]
                   for field in readback["fields"])

        rule_paths = {
            "form1.Page9.Summary_sub.Amount_890",
            "form1.Page9.Summary_sub.Amount_Fed_tax",
            "form1.Page9.Summary_sub.Amount_Balance",
            "form1.Page9.Summary_sub.Amount_Refund",
            "form1.Page9.Summary_sub.Amount_BO",
        }
        for rule_path in rule_paths:
            rule_targets = [
                rule for rule in contract["rules"]
                if rule["source_template_path"] == rule_path
                and any(target["target_template_path"] == rule_path for target in rule["field_targets"])
            ]
            assert rule_targets, rule_path
            assert all(rule["logic_status"] == "written_only" for rule in rule_targets)
        result_conditions = {
            "en": {
                "Amount_Balance": ("If the result is negative", "If the result is positive"),
                "Amount_Refund": ("Your result is negative",),
                "Amount_BO": ("Your result is positive",),
            },
            "fr": {
                "Amount_Balance": ("Si le résultat est négatif", "Si le résultat est positif"),
                "Amount_Refund": ("Votre résultat est négatif",),
                "Amount_BO": ("Votre résultat est positif",),
            },
        }[language]
        for leaf, phrases in result_conditions.items():
            source_path = f"form1.Page9.Summary_sub.{leaf}"
            conditional_rules = [
                rule for rule in contract["rules"]
                if rule["source_template_path"] == source_path
                and rule["rule_kind"] == "conditional_instruction"
            ]
            assert len(conditional_rules) == 1
            assert conditional_rules[0]["logic_status"] == "written_only"
            assert all(phrase in conditional_rules[0]["condition_text"] for phrase in phrases)
