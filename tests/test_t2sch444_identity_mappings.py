"""Exact bilingual XFA identity mappings for the generic T2SCH444 intake."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf

ROOT = Path(__file__).parents[1]


@pytest.mark.parametrize("language", ("en", "fr"))
def test_t2sch444_identity_mapping_is_localized_and_keeps_form_review_required(
    tmp_path, language,
):
    source_dir = ROOT / "data/sources/t2-indexed/T2SCH444" / language
    manifest_path = source_dir / "T2SCH444-CRA-t2sch444-fill-25.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pdf_path = manifest_path.with_name(
        manifest_path.name.removesuffix(".manifest.json") + ".pdf"
    )
    database = tmp_path / f"t2sch444-{language}.sqlite"

    result = ingest_pdf(pdf_path, manifest, database)
    assert result["status"] == "catalogued_review_required"
    assert result["read_ready"] is False
    assert result["fill_ready"] is False

    contract = describe_form(
        database, "T2SCH444", language, "T2SCH444-CRA-t2sch444-fill-25"
    )
    semantic_fields = {
        field["printed_identifier"]: field
        for field in contract["semantic_fields"]
        if field["printed_identifier"] in {"business_number", "corporation_name"}
    }
    assert set(semantic_fields) == {"business_number", "corporation_name"}

    expected = {
        "en": {
            "business_number": (
                "identifier", "Business number. 9 digits, 2 letters, and 4 digits.",
                "form1.Page1.BN",
            ),
            "corporation_name": (
                "text", "Corporation's name", "form1.Page1.Corp_Nm",
            ),
        },
        "fr": {
            "business_number": (
                "identifier", "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
                "form1.Page1.info_inpt-BN",
            ),
            "corporation_name": (
                "text", "Nom de la société.", "form1.Page1.info_inpt-Name",
            ),
        },
    }[language]
    for key, (value_type, label, template_path) in expected.items():
        field = semantic_fields[key]
        assert field["value_type"] == value_type
        assert field["description"] == label
        assert field["source_template_path"] == template_path
        assert field["normalization_status"] == "candidate"
        assert field["binding_status"] == "candidate"
        assert len(field["widgets"]) == 1
        widget = field["widgets"][0]
        assert widget["page_index"] == 0
        assert widget["canonical_coordinate_space"] == "crop_relative_top_left_display_points"
        assert widget["canonical_x1"] > widget["canonical_x0"]
        assert widget["canonical_y1"] > widget["canonical_y0"]

    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
