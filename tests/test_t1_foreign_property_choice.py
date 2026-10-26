"""Story: specs/story-t1-main-return.md — independently stored yes/no controls."""

import json
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
FIXTURES = {"en": "e", "fr": "f"}


def test_t1_line_26600_independent_buttons_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t1-foreign-property.sqlite"
    fixtures = {}
    for language, suffix in FIXTURES.items():
        pdf = ROOT / f"data/sources/t1-ontario/5006-r-fill-25{suffix}.pdf"
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)
        fixtures[language] = (pdf, manifest)

    for language, (pdf, manifest) in fixtures.items():
        contract = describe_form(database, "5006-R", language, manifest["edition"])
        field_id = f"5006-R:{manifest['edition']}:line:26600:0:enum"
        field = next(item for item in contract["semantic_fields"] if item["field_id"] == field_id)
        assert field["description"].endswith("?")
        assert field["dataset_path_candidate"] is None
        assert field["dataset_match_status"] == "acroform_only_exact_path"
        assert field["pdf_field_name_candidate"] is None
        assert field["pdf_match_status"] == "verified_checkbox_group"
        assert field["binding_status"] == "candidate_acroform_only"
        assert [option["option_value"] for option in field["options"]] == ["yes", "no"]
        assert [option["option_label"] for option in field["options"]] == (
            ["Yes", "No"] if language == "en" else ["Oui", "Non"]
        )
        assert len(field["widgets"]) == 2

        blank = read_form(pdf, database, "5006-R", manifest["edition"], language, [field_id])
        assert blank["fields"][0]["value"] is None
        assert blank["fields"][0]["value_status"] == "blank"

        conflict_pdf = tmp_path / f"t1-{language}-26600-conflict.pdf"
        writer = PdfWriter()
        writer.append(PdfReader(pdf))
        writer_annotations = [
            reference.get_object()
            for page in writer.pages
            for reference in page.get("/Annots", [])
            if str(reference.get_object().get("/Subtype")) == "/Widget"
            and reference.get_object().get("/Rect") is not None
        ]
        for widget in field["widgets"]:
            annotation = writer_annotations[widget["widget_index"]]
            on_state = next(item for item in widget["appearance_states"] if item != "/Off")
            annotation[NameObject("/AS")] = NameObject(on_state)
            annotation[NameObject("/V")] = NameObject(on_state)
        with conflict_pdf.open("wb") as output:
            writer.write(output)
        conflict = read_form(conflict_pdf, database, "5006-R", manifest["edition"], language, [field_id])
        assert conflict["fields"][0]["value"] is None
        assert conflict["fields"][0]["value_status"] == "conflicting"

        for value, selected_index in (("yes", 0), ("no", 1)):
            output = tmp_path / f"t1-{language}-26600-{value}.pdf"
            result = fill_form(pdf, {field_id: value}, output, database, "5006-R", manifest["edition"], language)
            assert result["readback"] == {field_id: value}
            filled_pdf = PdfReader(output)
            annotations = [
                reference.get_object()
                for page in filled_pdf.pages
                for reference in page.get("/Annots", [])
                if str(reference.get_object().get("/Subtype")) == "/Widget"
                and reference.get_object().get("/Rect") is not None
            ]
            for index, widget in enumerate(field["widgets"]):
                state = str(annotations[widget["widget_index"]].get("/AS"))
                on_state = next(item for item in widget["appearance_states"] if item != "/Off")
                assert state == (on_state if index == selected_index else "/Off")
            observed = read_form(output, database, "5006-R", manifest["edition"], language, [field_id])
            assert observed["fields"][0]["value"] == value
            assert observed["fields"][0]["value_status"] == "present"
