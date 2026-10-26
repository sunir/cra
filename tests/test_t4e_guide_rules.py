"""T4E's T1 destinations remain sourced, bilingual, and written-only."""

import json
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.guide_ingest import ingest_guide_html
from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_t4e_t1_line_rules_are_catalogued_without_execution(tmp_path, language, suffix):
    database = tmp_path / f"t4e-rules-{language}.sqlite"
    t1_pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
    t4e_pdf = ROOT / f"data/sources/t4e/t4e-fill-26{suffix}.pdf"
    t1_manifest = json.loads(t1_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    t4e_manifest = json.loads(t4e_pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    ingest_pdf(t1_pdf, t1_manifest, database)
    ingest_pdf(t4e_pdf, t4e_manifest, database)

    for line in ("11900", "43700"):
        source = json.loads(
            (ROOT / f"specs/evidence/t4e-line{line}-guide-{language}.json")
            .read_text(encoding="utf-8")
        )
        result = ingest_guide_html(database, t1_manifest, source, ROOT / source["artifact_path"])
        assert result["status"] == "catalogued_review_required"
        assert result["printed_identifiers"] == (
            ["11900", "14", "18"] if line == "11900" else ["43700", "22"]
        )

    contract = describe_form(database, "5006-R", language, t1_manifest["edition"])
    rules = {rule["rule_kind"]: rule for rule in contract["rules"] if rule["rule_kind"].startswith("t4e_")}
    assert set(rules) == {"t4e_box14_to_line11900", "t4e_box22_to_line43700"}

    income = rules["t4e_box14_to_line11900"]
    assert income["logic_status"] == "written_only"
    assert income["localization_status"] == "source_text_candidate"
    assert income["guide_source"]["sha256"] == json.loads(
        (ROOT / f"specs/evidence/t4e-line11900-guide-{language}.json").read_text()
    )["sha256"]
    expected_income_text = (
        "Enter on line 11900" if language == "en" else "Inscrivez à la ligne 11900"
    )
    assert expected_income_text in income["rule_text"]
    assert ("box 14" if language == "en" else "case 14") in income["rule_text"]
    assert ("box 18" if language == "en" else "case 18") in income["rule_text"]
    assert {(item["source_form_id"], item["printed_identifier"], item["relationship"])
            for item in income["inputs"]} == {
        ("T4E", "14", "box14_amount_before_optional_box18_adjustment"),
    }
    assert any(
        item["printed_identifier"] == "11900"
        and item["relationship"] == "box14_less_box18_if_any_written_only"
        for item in income["field_targets"]
    )
    assert any(item["target_form_id_candidate"] == "T4E" for item in income["targets"])

    withheld = rules["t4e_box22_to_line43700"]
    assert withheld["logic_status"] == "written_only"
    assert ("Claim the total" if language == "en" else "Demandez le total") in withheld["rule_text"]
    assert ("T4E slip" if language == "en" else "Feuillet T4E") in withheld["rule_text"]
    assert {(item["source_form_id"], item["printed_identifier"], item["relationship"])
            for item in withheld["inputs"]} == {
        ("T4E", "22", "box22_withheld_tax_amount"),
    }
    assert any(
        item["printed_identifier"] == "43700"
        and item["relationship"] == "box22_contributes_to_all_slips_total_written_only"
        for item in withheld["field_targets"]
    )


def test_ingest_tree_persists_bilingual_t4e_rules_from_return_manifest(tmp_path):
    from shutil import copy2

    from cra_forms.batch import ingest_tree

    source_root = tmp_path / "sources"
    source_root.mkdir()
    for form_id, relative in (
        ("5006-R", "data/sources/t1-ontario/5006-r-fill-25e"),
        ("T4E", "data/sources/t4e/t4e-fill-26e"),
    ):
        source_pdf = ROOT / f"{relative}.pdf"
        copy2(source_pdf, source_root / source_pdf.name)
        source_manifest = source_pdf.with_suffix(".manifest.json")
        copy2(source_manifest, source_root / source_manifest.name)

    database = tmp_path / "batch.sqlite"
    result = ingest_tree(source_root, database)
    assert result["artifact_count"] == 2
    assert result["guide_section_count"] == 2
    assert result["integrity_check"] == "ok"

    contract = describe_form(database, "5006-R", "en", "5006-R-2025-Ontario")
    rules = {rule["rule_kind"] for rule in contract["rules"]}
    assert {"t4e_box14_to_line11900", "t4e_box22_to_line43700"} <= rules
