"""Bilingual T2 Part I tax subtotal fields roundtrip with written rules."""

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
    f"T2:{EDITION}:line:632:0:decimal": "form1.Page8.Part1_tax_sub.Amount_632",
    f"T2:{EDITION}:line:636:0:decimal": "form1.Page8.Part1_tax_sub.Amount_636",
    f"T2:{EDITION}:field_key:part1_tax_amount_F:0:decimal": "form1.Page8.Part1_tax_sub.Amount_F",
    f"T2:{EDITION}:field_key:part1_tax_amount_G:0:decimal": "form1.Page8.Part1_tax_sub.Amount_G",
    f"T2:{EDITION}:field_key:part1_tax_amount_H:0:decimal": "form1.Page8.Part1_tax_sub.Amount_H",
    f"T2:{EDITION}:field_key:part1_tax_amount_I:0:decimal": "form1.Page8.Part1_tax_sub.Amount_I",
    f"T2:{EDITION}:field_key:part1_tax_amount_I:1:decimal": "form1.Page8.Part1_tax_sub.Amount_I2",
    f"T2:{EDITION}:field_key:part1_tax_amount_K:0:decimal": "form1.Page8.Part1_tax_sub.Amount_K",
    f"T2:{EDITION}:field_key:part1_tax_amount_L:0:decimal": "form1.Page8.Part1_tax_sub.Amount_L",
    f"T2:{EDITION}:field_key:part1_tax_amount_M:0:decimal": "form1.Page8.Part1_tax_sub.Amount_M1",
    f"T2:{EDITION}:field_key:part1_tax_amount_M:1:decimal": "form1.Page8.Part1_tax_sub.Amount_M2",
    f"T2:{EDITION}:field_key:part1_tax_amount_N:0:decimal": "form1.Page8.Part1_tax_sub.Amount_N",
}
VALUES = {field_id: f"{index + 1201}.75" for index, field_id in enumerate(PATH_BY_ID)}


def _localized_path(language, path):
    if language != "fr":
        return path
    return path.replace("Amount_I", "Amount_I1") if path.endswith(".Amount_I") else path


def test_t2_part1_tax_amounts_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-part1-tax.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    fragments = {
        "en": {
            "Amount_632": "Federal foreign non-business income tax credit from Schedule 21.",
            "Amount_636": "Federal foreign business income tax credit from Schedule 21.",
            "Amount_F": "Aggregate investment income from line 440 on page 6.",
            "Amount_G": "Taxable income from line 360 on page 3.",
            "Amount_H": "whichever is the least.",
            "Amount_I": "Amount G minus amount H. Instance 1.",
            "Amount_I2": "Net amount. Instance 2.",
            "Amount_K": "Subtotal. Add amounts A to E and J.",
            "Amount_L": "Small business deduction from line 430 on page 4.",
            "Amount_M1": "Subtotal. Add amount L and lines 608, 616, 620, 632, 636, 638, 639, 640, 641, 648, 652. Instance 1.",
            "Amount_M2": "Subtotal. Instance 2.",
            "Amount_N": "Enter amount N on line 700 on page 9.",
        },
        "fr": {
            "Amount_632": "Crédit fédéral pour impôt étranger sur le revenu non tiré d'une entreprise. Annexe 21.",
            "Amount_636": "Crédit fédéral pour impôt étranger sur le revenu d'entreprise. Annexe 21.",
            "Amount_F": "Revenu de placement total. Ligne 440, page 6.",
            "Amount_G": "Revenu imposable. Ligne 360, page 3.",
            "Amount_H": "Montant le moins élevé.",
            "Amount_I1": "Montant G moins montant H. Cas 1.",
            "Amount_I2": "Montant net. Cas 2.",
            "Amount_K": "Total partiel. Additionnez les montants A à E et J.",
            "Amount_L": "Déduction accordée aux petites entreprises. Ligne 430, page 4.",
            "Amount_M1": "Total partiel. Additionnez le montant L et les lignes 608, 616, 620, 632, 636, 638, 639, 640, 641, 648 et 652. Cas 1.",
            "Amount_M2": "Total partiel. Cas 2.",
            "Amount_N": "Inscrivez le montant N à la ligne 700, page 9.",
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
        for field_id, field in selected.items():
            leaf = field["source_template_path"].rsplit(".", 1)[-1]
            assert fragments[language][leaf] in field["description"]
            assert len(field["widgets"]) == 1
            assert field["widgets"][0]["page_index"] == 7
            assert field["widgets"][0]["x0"] is not None
            if ":line:" in field_id:
                assert field["identifier_kind"] == "line"
            else:
                assert field["identifier_kind"] == "part1_tax_amount_code"

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-part1-tax.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES

        for suffix, kind, fragment in (
            ("part1_tax_amount_H:0:decimal", "conditional_instruction",
             "whichever is the least" if language == "en" else "Montant le moins élevé"),
            ("part1_tax_amount_K:0:decimal", "calculation_instruction",
             "Add amounts A to E and J" if language == "en" else "Additionnez les montants A à E et J"),
            ("part1_tax_amount_N:0:decimal", "calculation_instruction",
             "Amount K minus amount M" if language == "en" else "Montant K moins montant M"),
        ):
            field_id = f"T2:{EDITION}:field_key:{suffix}"
            path = PATH_BY_ID[field_id]
            assert any(
                rule["source_template_path"] == path and rule["rule_kind"] == kind
                and fragment.casefold() in ((rule.get("condition_text") or "") + " " + rule["rule_text"]).casefold()
                and any(target["field_id"] == field_id for target in rule["field_targets"])
                for rule in contract["rules"]
            )
