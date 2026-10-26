"""Story: specs/story-t2-bilingual-edition.md — align candidate fields by evidence."""

import json
from pathlib import Path

from pypdf import PdfReader

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form
from cra_forms.xfa_runtime import fill_xfa_values

ROOT = Path(__file__).parents[1]
EDITION = "T2-2025-and-later-2026-05-04"
FIXTURES = {
    "en": ROOT / "data/sources/t2/t2-fill-26e.pdf",
    "fr": ROOT / "data/sources/t2/t2-fill-26f.pdf",
}


def test_current_t2_english_and_french_share_candidate_ids_but_keep_localized_bindings(tmp_path):
    database = tmp_path / "bilingual-t2.sqlite"
    manifests = {}
    results = {}
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        manifests[language] = manifest
        guide = manifest["guide_sources"][0]
        assert guide["form_id"] == "T4012"
        assert guide["edition"] == "2025"
        assert guide["language"] == language
        assert guide["online_url"].startswith("https://www.canada.ca/")
        results[language] = ingest_pdf(pdf, manifest, database)
        assert results[language]["status"] == "catalogued_review_required"
        assert results[language]["page_count"] == 9
        assert results[language]["field_count"] == 391

    contracts = {
        language: describe_form(database, "T2", language, EDITION)
        for language in ("en", "fr")
    }
    english_ids = {field["field_id"] for field in contracts["en"]["semantic_fields"]}
    french_ids = {field["field_id"] for field in contracts["fr"]["semantic_fields"]}
    assert english_ids == french_ids
    assert len(english_ids) == 318
    for language, contract in contracts.items():
        identity_fields = sorted(
            (field for field in contract["semantic_fields"]
             if field["identifier_kind"] == "line"
             and field["printed_identifier"] in {"001", "002"}),
            key=lambda field: (field["printed_identifier"], field["occurrence"]),
        )
        assert [(field["printed_identifier"], field["occurrence"], field["value_type"])
                for field in identity_fields] == [
            ("001", 0, "identifier"), ("001", 1, "identifier"),
            ("002", 0, "text"), ("002", 1, "text"),
        ]
        expected_fragments = (
            ("First 9 digits", "Last 4 digits", "Corporation's name line 1", "Corporation's name line 2")
            if language == "en" else
            ("9 premiers chiffres", "4 derniers chiffres", "Nom de la société. Rangée 1", "Nom de la société. Rangée 2")
        )
        assert all(fragment in field["description"]
                   for fragment, field in zip(expected_fragments, identity_fields))
        assert all(field["binding_status"] == "candidate_acroform_only"
                   and field["pdf_match_status"] == "unique_exact_path"
                   and field["widgets"] for field in identity_fields)
        rc_component = next(
            field for field in contract["semantic_fields"]
            if field["field_id"].endswith(":field_key:business_number_program_prefix:0:identifier")
        )
        assert rc_component["printed_identifier"] == "001"
        assert rc_component["value_type"] == "identifier"
        assert rc_component["binding_status"] == "candidate_read_only_static"
        assert rc_component["access"] == "readOnly"
        assert rc_component["widgets"][0]["page_index"] == 0
        language_pdf = FIXTURES[language]
        fixed_value = read_form(language_pdf, database, "T2", EDITION, language, [rc_component["field_id"]])
        assert fixed_value["fields"][0]["value"] == "RC"
        assert fixed_value["fields"][0]["value_status"] == "present"
        try:
            fill_form(language_pdf, {rc_component["field_id"]: "RC"}, tmp_path / f"fixed-rc-{language}.pdf",
                      database, "T2", EDITION, language)
        except ValueError as exc:
            assert "read-only" in str(exc)
        else:
            raise AssertionError("the fixed RC designator must not be writable")
        for printed_line, value_type in (("490", "text"), ("500", "decimal")):
            repeated = [
                field for field in contract["semantic_fields"]
                if field["printed_identifier"] == printed_line
            ]
            assert len(repeated) == 4
            assert [field["occurrence"] for field in repeated] == list(range(4))
            assert all(field["value_type"] == value_type for field in repeated)
            row_word = "Row" if language == "en" else "Rangée"
            assert all(
                f"{row_word} {index}" in field["description"]
                for index, field in enumerate(repeated, 1)
            )
            assert all(field["pdf_match_status"] == "unique_name_candidate" for field in repeated)
        line_060 = next(
            field for field in contract["semantic_fields"]
            if field["identifier_kind"] == "line" and field["printed_identifier"] == "060"
        )
        assert line_060["field_id"] == f"T2:{EDITION}:line:060:0:date"
        assert line_060["value_type"] == "date"
        assert line_060["normalization_status"] == "candidate"
        assert line_060["dataset_match_status"] == "unique_name_candidate"
        assert line_060["pdf_match_status"] == "unique_name_candidate"
        assert line_060["filling_instructions"]
    assert contracts["en"]["localization"]["title"] != contracts["fr"]["localization"]["title"]

    english_line = next(field for field in contracts["en"]["semantic_fields"] if field["printed_identifier"] == "060")
    french_line = next(field for field in contracts["fr"]["semantic_fields"] if field["printed_identifier"] == "060")
    assert english_line["description"].startswith("Line 060.")
    assert french_line["description"].startswith("Ligne 060.")
    assert english_line["source_template_path"] != french_line["source_template_path"]


def test_t2_radio_groups_are_bilingual_enum_fields_with_native_pdf_roundtrips(tmp_path):
    database = tmp_path / "t2-radio-enums.sqlite"
    manifests = {}
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        manifests[language] = manifest
        ingest_pdf(pdf, manifest, database)

    expected = {
        "040": ["1", "2", "3", "4", "5"],
        "085": ["1", "2", "4"],
        "896": ["1", "2"],
        "957": ["1", "2"],
    }
    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        fields = {
            line: next(field for field in contract["semantic_fields"]
                       if field["printed_identifier"] == line and field["value_type"] == "enum")
            for line in expected
        }
        for line, values in expected.items():
            field = fields[line]
            assert field["field_id"] == f"T2:{EDITION}:line:{line}:0:enum"
            assert field["dataset_match_status"] == "acroform_only_exact_path"
            assert field["pdf_match_status"] == "verified_checkbox_group"
            assert field["binding_status"] == "candidate_acroform_only"
            assert [option["option_value"] for option in field["options"]] == values
            assert all(option["option_label"] for option in field["options"])
            if line in {"896", "957"}:
                assert [option["option_label"] for option in field["options"]] == (
                    ["Yes", "No"] if language == "en" else ["Oui", "Non"]
                )
        blank = read_form(pdf, database, "T2", EDITION, language, list(f["field_id"] for f in fields.values()))
        assert all(item["value"] is None and item["value_status"] == "blank" for item in blank["fields"])
        for line, field in fields.items():
            for value in expected[line]:
                output = tmp_path / f"radio-{language}-{line}-{value}.pdf"
                result = fill_form(pdf, {field["field_id"]: value}, output,
                                   database, "T2", EDITION, language)
                assert result["status"] == "written_with_readback"
                pdf_reader = PdfReader(output)
                pdf_name = field["pdf_field_name_candidate"]
                radio_parent = pdf_reader.get_fields()[pdf_name]
                radio_kids = radio_parent.indirect_reference.get_object()["/Kids"]
                selected_index = expected[line].index(value)
                assert len(radio_kids) == len(expected[line])
                for index, kid_reference in enumerate(radio_kids):
                    kid = kid_reference.get_object()
                    on_state = next(iter(kid["/AP"].get_object()["/N"].get_object().keys()))
                    assert str(kid.get("/AS")) == (str(on_state) if index == selected_index else "/Off")
                observed = read_form(output, database, "T2", EDITION, language, [field["field_id"]])
                assert observed["fields"][0]["value"] == value
                assert observed["fields"][0]["value_status"] == "present"

    french_output = tmp_path / "t2-fr-date-filled.pdf"
    field_id = f"T2:{EDITION}:line:060:0:date"
    fill_form(
        FIXTURES["fr"],
        {field_id: "2025-01-01"},
        french_output,
        database,
        "T2",
        EDITION,
        "fr",
    )
    readback = read_form(french_output, database, "T2", EDITION, "fr", [field_id])
    assert readback["fields"][0]["value"] == "2025-01-01"
    assert readback["fields"][0]["value_status"] == "present"


def test_t2_page_nine_radio_enum_ingestion_is_idempotent_bilingually(tmp_path):
    """Replaying the source tree must not recreate enum parents as Booleans."""
    database = tmp_path / "t2-radio-enum-replay.sqlite"
    contracts = {}
    for _ in range(2):
        for language, pdf in FIXTURES.items():
            manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
            ingest_pdf(pdf, manifest, database)
            contracts[language] = describe_form(database, "T2", language, EDITION)

    for language, contract in contracts.items():
        fields = [
            field for field in contract["semantic_fields"]
            if field["printed_identifier"] in {"896", "957"}
        ]
        assert len(fields) == 2
        assert all(field["value_type"] == "enum" for field in fields)
        assert all(field["source_template_path"].endswith(
            ("RadioButtonGroup_896", "RadioButtonGroup_957")
        ) for field in fields)


def test_current_t2_yes_no_radio_groups_roundtrip_bilingually(tmp_path):
    database = tmp_path / "t2-radio-groups.sqlite"
    manifests = {}
    for language, pdf in FIXTURES.items():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        manifests[language] = manifest
        ingest_pdf(pdf, manifest, database)

    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        groups = [
            raw for raw in contract["artifacts"][0]["fields"]
            if raw["control_type"] == "exclusiveGroup"
            and not raw["template_path"].endswith((
                "RadioButtonGroup_040", "RadioButtonGroup_085",
                "RadioButtonGroup_896", "RadioButtonGroup_957",
            ))
        ]
        assert len(groups) == 20
        fields_by_path = {
            field["source_template_path"]: field
            for field in contract["semantic_fields"]
            if field["value_type"] == "boolean"
        }
        group_fields = [fields_by_path[group["template_path"]] for group in groups]
        assert len(group_fields) == 20
        assert all(field["binding_status"] == "candidate" for field in group_fields)
        field_ids = [field["field_id"] for field in group_fields]

        blank = read_form(pdf, database, "T2", EDITION, language, field_ids)
        assert all(field["value"] is None and field["value_status"] == "blank" for field in blank["fields"])

        for value in (True, False):
            output = tmp_path / f"t2-{language}-all-radio-{value}.pdf"
            request = {field_id: value for field_id in field_ids}
            filled = fill_form(pdf, request, output, database, "T2", EDITION, language)
            assert filled["status"] == "written_with_readback"
            readback = read_form(output, database, "T2", EDITION, language, field_ids)
            assert all(field["value"] is value for field in readback["fields"])
            assert all(field["value_status"] == "present" for field in readback["fields"])


def test_all_typed_candidate_fields_roundtrip_bilingually_on_current_t2_return(tmp_path):
    """Exercise the complete currently writable semantic slice, not samples."""
    database = tmp_path / "t2-all-candidates.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        verified_boolean_paths = set()
        for raw in contract["artifacts"][0]["fields"]:
            states = raw.get("control_states") or []
            if raw["control_type"] == "exclusiveGroup" or (
                raw["control_type"] == "checkButton"
                and len(states) > 2
                and sum(state.get("is_default") is True for state in states) == 1
                and not states[0].get("is_default")
            ):
                verified_boolean_paths.add(raw["template_path"])
        fields = [
            field for field in contract["semantic_fields"]
            if field["binding_status"] in {"candidate", "candidate_acroform_only"}
            and (
                field["value_type"] != "boolean"
                or field["source_template_path"] in verified_boolean_paths
            )
        ]
        assert len(fields) == 317
        values = {}
        for index, field in enumerate(fields):
            value_type = field["value_type"]
            if value_type == "boolean":
                value = index % 2 == 0
            elif value_type == "date":
                value = "2025-01-01"
            elif value_type == "decimal":
                value = "0.00" if index % 2 == 0 else "1234.56"
            elif value_type == "identifier":
                value = "000123456" if field["occurrence"] == 0 else "0042"
            elif value_type == "text":
                value = f"X{index}"
            elif value_type == "enum":
                selectable = [
                    option["option_value"] for option in field["options"]
                    if option["mapping_status"] in {"mapped_by_xfa_saved_item_order", "verified_repeated_checkbox_enum"}
                    and not option["is_placeholder"] and not option["is_separator"]
                ]
                assert selectable, field["field_id"]
                value = selectable[0]
            else:
                raise AssertionError(f"unexpected writable T2 field type {value_type!r}")
            values[field["field_id"]] = value

        output = tmp_path / f"t2-{language}-all-candidates.pdf"
        blank = read_form(pdf, database, "T2", EDITION, language, list(values))
        assert len(blank["fields"]) == len(values)
        blank_fields = {field["field_id"]: field for field in blank["fields"]}
        raw_by_path = {
            field["template_path"]: field for field in contract["artifacts"][0]["fields"]
        }
        for field in fields:
            result = blank_fields[field["field_id"]]
            raw_states = raw_by_path[field["source_template_path"]].get("control_states") or []
            has_declared_false_default = any(
                state.get("value") == "0" and state.get("is_default") is True
                for state in raw_states
            )
            if field["value_type"] == "boolean" and has_declared_false_default:
                assert result["value"] is False and result["value_status"] == "present"
            else:
                assert result["value"] is None and result["value_status"] == "blank"

        filled = fill_form(pdf, values, output, database, "T2", EDITION, language)
        assert filled["status"] == "written_with_readback"
        assert filled["readback"] == values

        readback = read_form(output, database, "T2", EDITION, language, list(values))
        assert len(readback["fields"]) == len(values)
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
        assert all(field["value_status"] == "present" for field in readback["fields"])



def test_t2_three_item_checkbuttons_use_declared_default_and_keep_extra_state_unmapped(tmp_path):
    database = tmp_path / "t2-checkbutton-states.sqlite"
    for pdf in FIXTURES.values():
        manifest = json.loads(pdf.with_suffix(".manifest.json").read_text(encoding="utf-8"))
        ingest_pdf(pdf, manifest, database)

    for language, pdf in FIXTURES.items():
        contract = describe_form(database, "T2", language, EDITION)
        semantic_by_path = {
            field["source_template_path"]: field
            for field in contract["semantic_fields"]
        }
        checkboxes = []
        for raw in contract["artifacts"][0]["fields"]:
            states = raw.get("control_states") or []
            if raw["control_type"] == "checkButton" and len(states) == 3:
                assert [state["value"] for state in states] == ["1", "0", "2"]
                assert [state["is_default"] for state in states] == [False, True, False]
                semantic = semantic_by_path[raw["template_path"]]
                checkboxes.append(semantic)
        assert len(checkboxes) == 63

        for value in (True, False):
            output = tmp_path / f"t2-{language}-all-three-item-checkboxes-{value}.pdf"
            values = {field["field_id"]: value for field in checkboxes}
            filled = fill_form(pdf, values, output, database, "T2", EDITION, language)
            assert filled["readback"] == values
            observed = read_form(output, database, "T2", EDITION, language, list(values))
            assert all(item["value"] is value and item["value_status"] == "present"
                       for item in observed["fields"])

        sample = checkboxes[0]
        altered = tmp_path / f"t2-{language}-unmapped-extra-state.pdf"
        fill_xfa_values(
            pdf, altered, {sample["dataset_path_candidate"]: "2"}
        )
        unknown_state = read_form(
            altered, database, "T2", EDITION, language, [sample["field_id"]]
        )["fields"][0]
        assert unknown_state["value"] is None
        assert unknown_state["value_status"] == "unmapped_control_state"
