"""Bilingual T2 small-business deduction helper inputs roundtrip without calculations."""

import hashlib
import json
import sqlite3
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
    f"T2:{EDITION}:field_key:small_business_deduction_limit:0:decimal":
        "form1.Page4.Small_bus_deduct_sub.Amount_ABCK",
    f"T2:{EDITION}:line:410:1:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_C2",
    f"T2:{EDITION}:line:410:2:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_C3",
    f"T2:{EDITION}:amount_code:E:0:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_E",
    f"T2:{EDITION}:amount_code:F:0:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_F1",
    f"T2:{EDITION}:amount_code:F:1:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_F2",
    f"T2:{EDITION}:amount_code:G:0:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_G",
    f"T2:{EDITION}:amount_code:J:0:decimal": "form1.Page4.Small_bus_deduct_sub.Amount_J",
}
VALUES = {
    field_id: ("0.00" if field_id.endswith(":F:1:decimal") else f"{index + 1}.25")
    for index, field_id in enumerate(PATH_BY_ID)
}


def test_t2_small_business_deduction_helpers_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-small-business-deduction.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    # Simulate an earlier replay that extracted this path before semantic
    # normalization existed, leaving path-keyed French rules behind.
    french_pdf = FIXTURES["fr"]
    french_manifest = json.loads(french_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    source_hash = hashlib.sha256(french_pdf.read_bytes()).hexdigest()
    source_path = PATH_BY_ID[
        f"T2:{EDITION}:field_key:small_business_deduction_limit:0:decimal"
    ]
    legacy_identity = f"{source_hash}:{source_path}"
    with sqlite3.connect(database) as db:
        for kind, condition in (
            ("calculation_instruction", None), ("conditional_instruction", "Le moins élevé"),
        ):
            rule_id = (
                f"rule:field:{hashlib.sha256(legacy_identity.encode('utf-8')).hexdigest()}:{kind}"
            )
            db.execute(
                "INSERT INTO rules(rule_id,form_id,edition_id,rule_kind,logic_status,extraction_method) "
                "VALUES (?, 'T2', ?, ?, 'written_only', 'accessible-label-written-rule-v1')",
                (rule_id, EDITION, kind),
            )
            db.execute(
                "INSERT INTO rule_localizations(rule_id,language,sha256,source_page_index,"
                "source_template_path,rule_text,condition_text,localization_status) "
                "VALUES (?, 'fr', ?, 3, ?, 'Le moins élevé des montants A, B, C ou K.', ?, "
                "'source_text_candidate')",
                (rule_id, source_hash, source_path, condition),
            )
            db.execute(
                "INSERT INTO rule_field_targets(rule_id,field_id,target_sha256,target_template_path,"
                "identifier_kind,printed_identifier,relationship) "
                "VALUES (?, NULL, ?, ?, 'field_key', 'small_business_deduction_limit', 'applies_to_field')",
                (rule_id, source_hash, source_path),
            )
    ingest_pdf(french_pdf, french_manifest, database)

    fragments = {
        "en": {
            "Amount_ABCK": "whichever is the least",
            "Amount_C2": "Amount from line 410. Instance 2.",
            "Amount_C3": "Amount from line 410. Instance 3.",
            "Amount_E": "Amount C multiplied by the result of amount D divided by 90,000.",
            "Amount_F1": "Line 417 minus 50,000. Instance 1.",
            "Amount_F2": "Amount F. Instance 2.",
            "Amount_G": "Amount C divided by 100,000. The result is multiplied by amount F.",
            "Amount_J": "Business limit the CCPC assigns under subsection 125(3.2).",
        },
        "fr": {
            "Amount_ABCK": "Le moins élevé des montants A, B, C ou K.",
            "Amount_C2": "Montant de la ligne 410. Cas 2.",
            "Amount_C3": "Montant de la ligne 410. Cas 3.",
            "Amount_E": "Montant C multiplié par le résultat du montant D divisé par 90 000.",
            "Amount_F1": "Ligne 417 moins 50 000. Cas 1.",
            "Amount_F2": "Montant F. Cas 2.",
            "Amount_G": "Montant C divisé par 100 000. Le résultat est multiplié par le montant F.",
            "Amount_J": "Plafond des affaires que la société privée sous contrôle canadien attribue",
        },
    }
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        contract = describe_form(database, "T2", language, EDITION)
        fields = {field["field_id"]: field for field in contract["semantic_fields"]}
        selected = {field_id: fields[field_id] for field_id in PATH_BY_ID}
        assert {field["source_template_path"] for field in selected.values()} == set(PATH_BY_ID.values())
        assert all(field["value_type"] == "decimal" for field in selected.values())
        assert all(field["binding_status"] == "candidate_acroform_only" for field in selected.values())
        assert all(field["dataset_match_status"] == "explicit_no_bind" for field in selected.values())
        assert all(field["pdf_match_status"] == "unique_exact_path" for field in selected.values())
        assert all(len(field["widgets"]) == 1 and field["widgets"][0]["page_index"] == 3
                   and field["widgets"][0]["x0"] is not None for field in selected.values())
        for field in selected.values():
            leaf = field["source_template_path"].rsplit(".", 1)[-1]
            assert fragments[language][leaf] in field["description"]

        blank = read_form(pdf, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])
        output = tmp_path / f"t2-{language}-small-business.pdf"
        filled = fill_form(pdf, VALUES, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == VALUES
        readback = read_form(output, database, "T2", EDITION, language, list(PATH_BY_ID))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == VALUES
        assert all(field["value_status"] == "present" and field["evidence"]
                   for field in readback["fields"])

        limit_id = f"T2:{EDITION}:field_key:small_business_deduction_limit:0:decimal"
        limit_rules = [
            rule for rule in contract["rules"]
            if rule["source_template_path"] == PATH_BY_ID[limit_id]
            and rule["rule_kind"] == "conditional_instruction"
            and any(target["field_id"] == limit_id for target in rule["field_targets"])
        ]
        assert len(limit_rules) == 1
        assert limit_rules[0]["logic_status"] == "written_only"
        assert ("whichever is the least" if language == "en" else "Le moins élevé") in limit_rules[0]["condition_text"]
        for leaf in ("Amount_E", "Amount_F1", "Amount_G"):
            path = f"form1.Page4.Small_bus_deduct_sub.{leaf}"
            field_id = next(fid for fid, src in PATH_BY_ID.items() if src == path)
            assert any(
                rule["source_template_path"] == path
                and rule["rule_kind"] == "calculation_instruction"
                and rule["logic_status"] == "written_only"
                and any(target["field_id"] == field_id for target in rule["field_targets"])
                for rule in contract["rules"]
            )
