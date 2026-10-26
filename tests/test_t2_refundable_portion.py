"""Bilingual T2 refundable-portion inputs roundtrip with source rule evidence."""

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
    f"T2:{EDITION}:field_key:refundable_portion_line_632:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_632",
    f"T2:{EDITION}:field_key:refundable_portion_line_636:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_636",
    f"T2:{EDITION}:field_key:refundable_portion_amount_A:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_A",
    f"T2:{EDITION}:field_key:refundable_portion_amount_B:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_B",
    f"T2:{EDITION}:field_key:refundable_portion_amount_C:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_C",
    f"T2:{EDITION}:field_key:refundable_portion_amount_D:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_D1",
    f"T2:{EDITION}:field_key:refundable_portion_amount_D:1:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_D2",
    f"T2:{EDITION}:field_key:refundable_portion_amount_E:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_E",
    f"T2:{EDITION}:field_key:refundable_portion_amount_F:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_F",
    f"T2:{EDITION}:field_key:refundable_portion_amount_G:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_G",
    f"T2:{EDITION}:field_key:refundable_portion_amount_H:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_H",
    f"T2:{EDITION}:field_key:refundable_portion_amount_I:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_I",
    f"T2:{EDITION}:field_key:refundable_portion_amount_J:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_J1",
    f"T2:{EDITION}:field_key:refundable_portion_amount_J:1:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_J2",
    f"T2:{EDITION}:field_key:refundable_portion_amount_K:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_K",
    f"T2:{EDITION}:field_key:refundable_portion_amount_L:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_L",
    f"T2:{EDITION}:field_key:refundable_portion_amount_M:0:decimal":
        "form1.Page6.Refundable_Portion_sub.Amount_M",
}
VALUES = {field_id: f"{index + 601}.75" for index, field_id in enumerate(PATH_BY_ID)}


def _localized_path(language, english_path):
    return english_path.replace("Refundable_Portion_sub", "RefundablePortion").replace(
        ".Amount_B", ".Text_B"
    ).replace(".Amount_F", ".Text_F") if language == "fr" else english_path


def test_t2_refundable_portion_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-refundable-portion.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    fragments = {
        "en": {
            "Amount_632": "Foreign non-business income tax credit from line 632 on page 8.",
            "Amount_636": "Foreign business income tax credit from line 636 on page 8.",
            "Amount_A": "Line 440 multiplied by 30 and two-thirds %.",
            "Amount_B": "Foreign non-business income tax credit from line 632 on page 8.",
            "Amount_C": "Line 445 multiplied by 8%.",
            "Amount_D1": "Amount B minus amount C. If negative enter 0. Instance 1.",
            "Amount_D2": "Subtotal. Instance 2.",
            "Amount_E": "Amount A minus amount D. If negative, enter 0.",
            "Amount_F": "Taxable income from line 360 on page 3.",
            "Amount_G": "whichever is the least.",
            "Amount_H": "multiplied by 75, divided by 29.",
            "Amount_I": "multiplied by 4.",
            "Amount_J1": "Subtotal. Add amounts G to I. Instance 1.",
            "Amount_J2": "Subtotal. Instance 2.",
            "Amount_K": "Amount F minus amount J.",
            "Amount_L": "Amount K multiplied by 30 and two-thirds %.",
            "Amount_M": "Line 700 minus line 780 from page 9.",
        },
        "fr": {
            "Amount_632": "Ligne 632, page 8.",
            "Amount_636": "Ligne 636, page 8.",
            "Amount_A": "Ligne 440 multipliée par 30 et deux tiers %.",
            "Text_B": "Ligne 632, page 8.",
            "Amount_C": "Ligne 445 multipliée par 8 %.",
            "Amount_D1": "Montant B moins montant C. Si négatif, inscrivez 0. Cas 1.",
            "Amount_D2": "Total partiel. Cas 2.",
            "Amount_E": "Montant A moins montant D. Si négatif, inscrivez 0.",
            "Text_F": "Ligne 360, page 3.",
            "Amount_G": "Montant le moins élevé",
            "Amount_H": "multiplié par 75, divisé par 29.",
            "Amount_I": "multiplié par 4.",
            "Amount_J1": "Total partiel. Additionnez les montants G à I. Cas 1.",
            "Amount_J2": "Total partiel. Cas 2.",
            "Amount_K": "Montant F moins montant J.",
            "Amount_L": "Montant K multiplié par 30 et deux tiers %.",
            "Amount_M": "Ligne 700 moins ligne 780, page 9.",
        },
    }
    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in PATH_BY_ID}
        expected_paths = {_localized_path(language, path) for path in PATH_BY_ID.values()}
        assert {field["source_template_path"] for field in selected.values()} == expected_paths
        assert all(field["value_type"] == "decimal" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        assert all(
            field["identifier_kind"] == (
                "line_refundable_portion" if "refundable_portion_line_" in field_id
                else "amount_code_refundable_portion"
            )
            for field_id, field in selected.items()
        )
        for field in selected.values():
            leaf = field["source_template_path"].rsplit(".", 1)[-1]
            assert fragments[language][leaf] in field["description"]
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 5
            assert field["widgets"][0]["x0"] is not None
            if leaf in {"Amount_B", "Text_B", "Amount_F", "Text_F"}:
                assert field["dataset_match_status"] == "unique_name_candidate"
                assert field["binding_status"] == "candidate"
            else:
                assert field["dataset_match_status"] == "explicit_no_bind"
                assert field["binding_status"] == "candidate_acroform_only"

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-refundable-portion.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES

        for field_suffix, kind, instruction in (
            ("refundable_portion_amount_G:0:decimal", "conditional_instruction",
             "whichever is the least" if language == "en" else "Montant le moins élevé"),
            ("refundable_portion_amount_D:0:decimal", "zero_floor_instruction",
             "If negative" if language == "en" else "Si négatif"),
            ("refundable_portion_amount_J:0:decimal", "calculation_instruction",
             "Add amounts G to I" if language == "en" else "Additionnez les montants G à I"),
        ):
            field_id = f"T2:{EDITION}:field_key:{field_suffix}"
            path = _localized_path(language, PATH_BY_ID[field_id])
            assert any(
                rule["source_template_path"] == path and rule["rule_kind"] == kind
                and instruction.casefold() in ((rule.get("condition_text") or "") + " " + rule["rule_text"]).casefold()
                and any(target["field_id"] == field_id for target in rule["field_targets"])
                for rule in contract["rules"]
            )
