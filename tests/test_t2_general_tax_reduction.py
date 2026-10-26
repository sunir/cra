"""Bilingual T2 general-tax-reduction amount inputs roundtrip by exact PDF path."""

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
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_A:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_A",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_B:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_B",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_C:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_C",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_E:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_E",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_F:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_F",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_G:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_G1",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_G:1:decimal": "form1.Page5.Gen_tax_red_sub.Amount_G2",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_H:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_H",
    f"T2:{EDITION}:field_key:general_tax_reduction_amount_I:0:decimal": "form1.Page5.Gen_tax_red_sub.Amount_I",
}
VALUES = {field_id: f"{index + 101}.25" for index, field_id in enumerate(PATH_BY_ID)}


def test_t2_general_tax_reduction_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-general-tax-reduction.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    label_fragments = {
        "en": {
            "Amount_A": "Taxable income from line 360 on page 3.",
            "Amount_B": "Lesser of amounts 9B and 9H from Part 9 of Schedule 27.",
            "Amount_C": "Amount 13K from Part 13 of Schedule 27.",
            "Amount_E": "whichever is the least.",
            "Amount_F": "Aggregate investment income from line 440 on page 6.",
            "Amount_G1": "Subtotal. Add amounts B to F. Instance 1.",
            "Amount_G2": "Subtotal. Instance 2.",
            "Amount_H": "If negative, enter 0.",
            "Amount_I": "Amount H multiplied by 13%.",
        },
        "fr": {
            "Amount_A": "Revenu imposable. Ligne 360, page 3.",
            "Amount_B": "Montant le moins élevé : 9B ou 9H",
            "Amount_C": "Montant 13K de la section 13 de l'annexe 27.",
            "Amount_E": "Montant le moins élevé.",
            "Amount_F": "Revenu de placement total. Ligne 440, page 6.",
            "Amount_G1": "Total partiel. Additionnez les montants B à F. Cas 1.",
            "Amount_G2": "Total partiel. Cas 2.",
            "Amount_H": "Si négatif, inscrivez 0.",
            "Amount_I": "Montant H multiplié par 13 %.",
        },
    }
    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in PATH_BY_ID}
        assert {field["source_template_path"] for field in selected.values()} == set(PATH_BY_ID.values())
        assert all(field["value_type"] == "decimal" for field in selected.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in selected.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        for field in selected.values():
            leaf = field["source_template_path"].rsplit(".", 1)[-1]
            assert label_fragments[language][leaf] in field["description"]
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 4
            assert field["widgets"][0]["x0"] is not None

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-general-tax-reduction.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES

        for path, kind, condition_fragment in (
            (PATH_BY_ID[f"T2:{EDITION}:field_key:general_tax_reduction_amount_E:0:decimal"],
             "conditional_instruction",
             "whichever is the least" if language == "en" else "Montant le moins élevé"),
            (PATH_BY_ID[f"T2:{EDITION}:field_key:general_tax_reduction_amount_G:0:decimal"],
             "calculation_instruction",
             "Add amounts B to F" if language == "en" else "Additionnez les montants B à F"),
            (PATH_BY_ID[f"T2:{EDITION}:field_key:general_tax_reduction_amount_H:0:decimal"],
             "zero_floor_instruction",
             "If negative" if language == "en" else "Si négatif"),
            (PATH_BY_ID[f"T2:{EDITION}:field_key:general_tax_reduction_amount_I:0:decimal"],
             "calculation_instruction",
             "multiplied by 13%" if language == "en" else "multiplié par 13 %"),
        ):
            assert any(
                rule["source_template_path"] == path and rule["rule_kind"] == kind
                and condition_fragment.casefold() in (
                    (rule.get("condition_text") or "") + " " + rule["rule_text"]
                ).casefold()
                and any(target["field_id"] in PATH_BY_ID for target in rule["field_targets"])
                for rule in contract["rules"]
            )
