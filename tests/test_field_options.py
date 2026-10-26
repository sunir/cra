"""XFA choice-list values remain ordered, sourced, and language-specific."""

import json
import sqlite3
from pathlib import Path

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf


ROOT = Path(__file__).parents[1]


def _ingest_manifest(pdf: Path, database: Path):
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text())
    ingest_pdf(pdf, manifest, database)
    return manifest


def test_t1_bilingual_province_choices_preserve_values_order_and_language(tmp_path):
    database = tmp_path / "catalog.sqlite"
    manifests = {}
    for suffix in ("25e", "25f"):
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-{suffix}.pdf"
        manifest = _ingest_manifest(pdf, database)
        manifests[manifest["language"]] = manifest

    options_by_language = {}
    for language, manifest in manifests.items():
        contract = describe_form(database, "5006-R", language, manifest["edition"])
        artifact = contract["artifacts"][0]
        province_field = next(
            field for field in artifact["fields"]
            if field["template_path"].endswith("Identification.Prov_DropDown")
        )
        options = province_field["options"]
        options_by_language[language] = [
            (option["option_value"], option["option_label"]) for option in options
        ]
        assert [option["option_index"] for option in options] == list(range(14))
        assert options[0]["option_label"] == ""
        assert options[0]["is_placeholder"] == 1
        assert options[1]["option_label"] == "AB"
        assert all(option["mapping_status"] == "mapped_by_xfa_saved_item_order" for option in options)
        assert all(
            option["extraction_method"] == "xfa-saved-values-labels-paired-order-v1"
            for option in options
        )

        residence = next(
            field for field in artifact["fields"]
            if field["field_name"] in {"Prov_DropDown-Residence", "Prov_DropDown_Residence"}
        )
        ontario = next(option for option in residence["options"] if option["option_label"] == "Ontario")
        assert ontario["option_value"] == "ON"
        assert ontario["mapping_status"] == "mapped_by_xfa_saved_item_order"

    assert [label for _, label in options_by_language["en"]] == [
        label for _, label in options_by_language["fr"]
    ]
    assert options_by_language["en"] != options_by_language["fr"]
    assert options_by_language["en"][0] == ("0", "")
    assert options_by_language["fr"][0] == ("13", "")
    assert options_by_language["fr"][1] == ("0", "AB")

    with sqlite3.connect(database) as db:
        unaligned = db.execute(
            "SELECT COUNT(*) FROM field_options WHERE field_id IS NULL "
            "AND template_path LIKE '%Identification.Prov_DropDown'"
        ).fetchone()[0]
    assert unaligned == 0


def test_t2_province_state_choices_keep_the_separator_out_of_selectable_values(tmp_path):
    database = tmp_path / "catalog.sqlite"
    pdf = ROOT / "data/sources/t2/t2-fill-26e.pdf"
    manifest = _ingest_manifest(pdf, database)
    contract = describe_form(database, "T2", "en", manifest["edition"])
    fields = contract["artifacts"][0]["fields"]
    province = next(
        field for field in fields
        if (field["accessible_label"] or "").startswith("Line 016.")
    )
    options = province["options"]
    assert options[0]["is_placeholder"] == 1
    assert options[1]["option_value"] == "AB"
    assert options[1]["option_label"] == "Alberta"
    separator = next(option for option in options if option["is_separator"])
    assert separator["option_label"].startswith("---")
    assert options[separator["option_index"] + 1]["option_label"] == "Alabama"
    assert all(option["mapping_status"] == "mapped_by_xfa_saved_item_order" for option in options)


def test_reingest_refreshes_choice_values_after_extraction_mapping_changes(tmp_path):
    pdf = ROOT / "data/sources/t1-ontario/5006-r-fill-25e.pdf"
    manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    database = tmp_path / "catalog.sqlite"
    ingest_pdf(pdf, manifest, database)
    path = "form1.Page1.Residence_Info.Prov_DropDown-Residence"
    with sqlite3.connect(database) as db:
        db.execute(
            "UPDATE field_options SET option_value=option_label, mapping_status='stale_label_only' "
            "WHERE sha256=? AND template_path=? AND option_label='Ontario'",
            (manifest["sha256"], path),
        )

    ingest_pdf(pdf, manifest, database)
    with sqlite3.connect(database) as db:
        value, status = db.execute(
            "SELECT option_value, mapping_status FROM field_options "
            "WHERE sha256=? AND template_path=? AND option_label='Ontario'",
            (manifest["sha256"], path),
        ).fetchone()
    assert (value, status) == ("ON", "mapped_by_xfa_saved_item_order")
