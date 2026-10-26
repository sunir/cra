"""Story: specs/story-t1-main-return.md — correspondence-language enum."""

import json
from pathlib import Path

from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
FIXTURES = {"en": "e", "fr": "f"}


def test_t1_correspondence_language_radio_enum_roundtrips_bilingually(tmp_path):
    database = tmp_path / "t1-correspondence-language.sqlite"
    fixtures = {}
    for language, suffix in FIXTURES.items():
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        fixtures[language] = (pdf, manifest)

    for language, (pdf, manifest) in fixtures.items():
        field_id = f"5006-R:{manifest['edition']}:field_key:correspondence_language:0:enum"
        field = next(item for item in describe_form(
            database, "5006-R", language, manifest["edition"]
        )["semantic_fields"] if item["field_id"] == field_id)
        assert field["description"] == (
            "Your language of correspondence." if language == "en"
            else "Votre langue de correspondance."
        )
        assert field["dataset_path_candidate"] is None
        assert field["dataset_match_status"] == "acroform_only_exact_path"
        assert field["pdf_match_status"] == "verified_checkbox_group"
        assert field["binding_status"] == "candidate_acroform_only"
        assert [(item["option_value"], item["option_label"]) for item in field["options"]] == [
            ("en", "English"), ("fr", "Français"),
        ]
        assert len(field["widgets"]) == 2

        blank = read_form(pdf, database, "5006-R", manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"

        for value, selected_index in (("en", 0), ("fr", 1)):
            output = tmp_path / f"t1-{language}-correspondence-{value}.pdf"
            result = fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
            assert result["readback"] == {field_id: value}
            reader = PdfReader(output)
            annotations = [
                reference.get_object()
                for page in reader.pages
                for reference in page.get("/Annots", [])
                if str(reference.get_object().get("/Subtype")) == "/Widget"
                and reference.get_object().get("/Rect") is not None
            ]
            for index, widget in enumerate(field["widgets"]):
                on_state = next(state for state in widget["appearance_states"] if state != "/Off")
                assert str(annotations[widget["widget_index"]].get("/AS")) == (
                    on_state if index == selected_index else "/Off"
                )
            observed = read_form(output, database, "5006-R", manifest["edition"], language, [field_id])
            assert observed["fields"][0]["value"] == value
            assert observed["fields"][0]["value_status"] == "present"
