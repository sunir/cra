"""Bilingual T2 page-three subtotal inputs roundtrip without tax calculations."""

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
    "T2:T2-2025-and-later-2026-05-04:amount_code:B:0:decimal": "123.45",
    "T2:T2-2025-and-later-2026-05-04:amount_code:B:1:decimal": "0.00",
    "T2:T2-2025-and-later-2026-05-04:amount_code:C:0:decimal": "87.65",
}
PATHS = {
    "T2:T2-2025-and-later-2026-05-04:amount_code:B:0:decimal": "form1.Page3.Tax_income_sub.Amount_B1",
    "T2:T2-2025-and-later-2026-05-04:amount_code:B:1:decimal": "form1.Page3.Tax_income_sub.Amount_B2",
    "T2:T2-2025-and-later-2026-05-04:amount_code:C:0:decimal": "form1.Page3.Tax_income_sub.Amount_C",
}


def test_t2_page_three_subtotals_roundtrip_bilingually_as_supplied_values(tmp_path):
    database = tmp_path / "t2-taxable-income-subtotals.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        subtotals = {field_id: fields[field_id] for field_id in EXPECTED}
        assert {field["source_template_path"] for field in subtotals.values()} == set(PATHS.values())
        assert all(field["value_type"] == "decimal" for field in subtotals.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in subtotals.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in subtotals.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in subtotals.values())
        assert all(len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == 2
                   and field["widgets"][0]["x0"] is not None for field in subtotals.values())

        if language == "en":
            fragments = {
                "T2:T2-2025-and-later-2026-05-04:amount_code:B:0:decimal":
                    ("Amount B. Subtotal", "Instance 1"),
                "T2:T2-2025-and-later-2026-05-04:amount_code:B:1:decimal":
                    ("Amount B. Subtotal", "Instance 2"),
                "T2:T2-2025-and-later-2026-05-04:amount_code:C:0:decimal":
                    ("Amount C. Subtotal",),
            }
        else:
            fragments = {
                "T2:T2-2025-and-later-2026-05-04:amount_code:B:0:decimal":
                    ("Montant B. Total partiel", "Cas 1"),
                "T2:T2-2025-and-later-2026-05-04:amount_code:B:1:decimal":
                    ("Montant B. Total partiel", "Cas 2"),
                "T2:T2-2025-and-later-2026-05-04:amount_code:C:0:decimal":
                    ("Montant C. Total partiel",),
            }
        assert all(
            all(fragment in subtotals[field_id]["description"] for fragment in expected_fragments)
            for field_id, expected_fragments in fragments.items()
        )

        blank = read_form(pdf, database, "T2", EDITION, language, list(EXPECTED))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])

        output = tmp_path / f"t2-{language}-subtotals.pdf"
        filled = fill_form(pdf, EXPECTED, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == EXPECTED
        readback = read_form(output, database, "T2", EDITION, language, list(EXPECTED))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == EXPECTED
        assert all(field["value_status"] == "present" and field["evidence"]
                   for field in readback["fields"])

        for field_id, paths in {
            "T2:T2-2025-and-later-2026-05-04:amount_code:B:0:decimal": (
                "form1.Page3.Tax_income_sub.Amount_B1",),
            "T2:T2-2025-and-later-2026-05-04:amount_code:B:1:decimal": (
                "form1.Page3.Tax_income_sub.Amount_B2",),
            "T2:T2-2025-and-later-2026-05-04:amount_code:C:0:decimal": (
                "form1.Page3.Tax_income_sub.Amount_C",),
        }.items():
            source_rules = [
                rule for rule in contract["rules"]
                if rule["source_template_path"] in paths
                and any(target["field_id"] == field_id for target in rule["field_targets"])
            ]
            if field_id.endswith(":B:0:decimal") or field_id.endswith(":C:0:decimal"):
                assert any(rule["logic_status"] == "written_only" for rule in source_rules)
            if field_id.endswith(":C:0:decimal"):
                assert any(rule["rule_kind"] == "zero_floor_instruction" for rule in source_rules)
