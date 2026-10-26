"""Story: specs/story-gifi-code-normalization.md — bilingual GIFI list."""

import json
import sqlite3
from pathlib import Path

import pytest
from pypdf import PdfReader
from xml.etree import ElementTree as ET

from cra_forms.catalog import describe_form
from cra_forms.ingest import ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
SOURCES = ROOT / "data/sources/t2-schedules"
EDITION = "T2SCH100-2020-fillable-1998-and-later"


def test_t2sch100_code_list_is_localized_sourced_and_marks_required_codes(tmp_path):
    database = tmp_path / "catalog.sqlite"
    hashes = {}
    for suffix in ("20e", "20f"):
        manifest = json.loads((SOURCES / f"t2sch100-fill-{suffix}.manifest.json").read_text())
        result = ingest_pdf(SOURCES / f"t2sch100-fill-{suffix}.pdf", manifest, database)
        hashes[manifest["language"]] = result["sha256"]

    with sqlite3.connect(database) as db:
        definitions = db.execute(
            "SELECT COUNT(*) FROM gifi_code_definitions WHERE edition_id=?", (EDITION,)
        ).fetchone()[0]
        required = db.execute(
            "SELECT gifi_code FROM gifi_code_definitions WHERE edition_id=? AND required_on_schedule=1 ORDER BY gifi_code",
            (EDITION,),
        ).fetchall()
        descriptions = db.execute(
            "SELECT language, description, source_page_index FROM gifi_code_localizations "
            "WHERE edition_id=? AND gifi_code='1000' ORDER BY language",
            (EDITION,),
        ).fetchall()
        wrapped = db.execute(
            "SELECT description FROM gifi_code_localizations "
            "WHERE edition_id=? AND language='fr' AND gifi_code='2240'",
            (EDITION,),
        ).fetchone()[0]
        scope = db.execute(
            "SELECT list_scope FROM gifi_code_definitions WHERE edition_id=? AND gifi_code='1000'",
            (EDITION,),
        ).fetchone()[0]

    assert definitions == 56
    assert required == [("2599",), ("3499",), ("3620",), ("3849",)]
    assert descriptions == [
        ("en", "Cash and deposits", 1),
        ("fr", "Encaisse et dépôts", 1),
    ]
    assert wrapped == "Sommes exigibles des personnes apparentées/placements dans des personnes apparentées"
    assert scope == "common_codes_only"

    contract = describe_form(database, "T2SCH100", "fr", EDITION)
    code_2240 = next(item for item in contract["gifi_codes"] if item["gifi_code"] == "2240")
    assert code_2240["description"] == wrapped
    assert code_2240["language"] == "fr"
    assert code_2240["localization_status"] == "source_text_candidate"


def test_t2sch100_repeatable_gifi_rows_normalize_types_and_geometry_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    hashes = {}
    for suffix in ("20e", "20f"):
        manifest = json.loads((SOURCES / f"t2sch100-fill-{suffix}.manifest.json").read_text())
        hashes[manifest["language"]] = ingest_pdf(
            SOURCES / f"t2sch100-fill-{suffix}.pdf", manifest, database
        )["sha256"]

    expected_fixed_codes = {
        "assets": "2599",
        "liabilities": "3499",
        "shareholder_equity": "3620",
        "retained_earnings": "3849",
    }
    with sqlite3.connect(database) as db:
        for language, digest in hashes.items():
            rows = db.execute(
                "SELECT section_key, row_number, code_template_path, amount_template_path, "
                "fixed_gifi_code, code_value_type, amount_value_type, code_widget_index, "
                "amount_widget_index, binding_status FROM gifi_row_slots WHERE sha256=? "
                "ORDER BY section_key, row_number",
                (digest,),
            ).fetchall()
            assert len(rows) == 111
            normalized = db.execute(
                "SELECT s.identifier_kind, b.binding_status, b.pdf_match_status, count(*) "
                "FROM semantic_fields s JOIN field_bindings b USING(field_id) WHERE b.sha256=? "
                "AND s.identifier_kind IN ('gifi_code_slot', 'gifi_amount_slot', 'gifi_amount') "
                "GROUP BY s.identifier_kind, b.binding_status, b.pdf_match_status ORDER BY s.identifier_kind",
                (digest,),
            ).fetchall()
            assert normalized == [
                ("gifi_amount", "candidate_acroform_only", "unique_exact_path", 4),
                ("gifi_amount_slot", "candidate_acroform_only", "unique_exact_path", 107),
                ("gifi_code_slot", "candidate_acroform_only", "unique_exact_path", 107),
            ]
            assert all(row[6] == "decimal" and row[9] == "layout_candidate_unbound_xfa" for row in rows)
            assert all(row[8] is not None for row in rows)
            assert all((row[2] is None) == (row[4] is not None) for row in rows)
            assert all((row[7] is None) == (row[4] is not None) for row in rows)
            assert {
                section: code
                for section, _number, _code_path, _amount_path, code, *_rest in rows
                if code is not None
            } == expected_fixed_codes
            contract = describe_form(database, "T2SCH100", language, EDITION)
            artifact = next(item for item in contract["artifacts"] if item["sha256"] == digest)
            slots = artifact["gifi_row_slots"]
            coverage = artifact["coverage"]
            assert coverage["status"] == "partial_review_required"
            assert coverage["accounting_status"] == "complete"
            assert coverage["semantic_coverage_status"] == "complete"
            assert coverage["counts"]["pages"] == 2
            assert coverage["counts"]["widgets"] == 227
            assert coverage["counts"]["pdf_fields"] == 355
            assert coverage["counts"]["nonterminal_pdf_fields"] == 128
            assert coverage["counts"]["interactive_pdf_fields"] == 227
            assert coverage["counts"]["normalized_pdf_fields"] == 221
            assert coverage["counts"]["unmapped_pdf_fields"] == 6
            assert coverage["counts"]["normalized_xfa_fields"] == 221
            assert coverage["counts"]["unresolved_xfa_fields"] == 9
            assert sum(page["widget_count"] for page in coverage["pages"]) == 227
            assert sum(page["unmapped_widget_count"] for page in coverage["pages"]) == coverage["counts"]["unmapped_widgets"]
            assert coverage["counts"]["normalized_widgets"] == 221
            assert coverage["counts"]["normalized_widgets"] + coverage["counts"]["unmapped_widgets"] == 227
            assert coverage["counts"]["accounted_widgets"] == 227
            assert coverage["counts"]["unclassified_widgets"] == 0
            assert coverage["counts"]["accounted_xfa_fields"] == 230
            assert coverage["counts"]["unclassified_xfa_fields"] == 0
            assert coverage["counts"]["unclassified_pdf_fields"] == 0
            assert all("unmapped_field_names" in page for page in coverage["pages"])
            assert [page["unmapped_widget_count"] for page in coverage["pages"]] == [5, 1]
            assert sum(item["status"] == "warning_button_not_tax_data" for item in coverage["unmapped_pdf_fields"]) == 4, coverage["unmapped_pdf_fields"]
            assert sum(item["status"] == "action_button_not_tax_data" for item in coverage["unmapped_pdf_fields"]) == 2, coverage["unmapped_pdf_fields"]
            assert not any("Info_inpt1-Name" in item["field_name"] for item in coverage["unmapped_pdf_fields"])
            assert any("ClearData" in item["field_name"] for item in coverage["unmapped_pdf_fields"])
            assert len(coverage["unresolved_xfa_template_paths"]) == 9
            assert len(slots) == 111
            first = slots[0]
            assert first["code_value_type"] == "identifier"
            assert first["amount_value_type"] == "decimal"
            assert first["code_reference"] == {
                "collection": "gifi_codes",
                "key": "gifi_code",
                "edition_id": EDITION,
                "language": language,
                "list_scope": "common_codes_only",
                "unknown_code_policy": "preserve_as_unmatched",
            }
            assert first["code_widget"]["coordinate_space"] == "pdf_user_space_bottom_left_points"
            assert first["amount_widget"]["x1"] > first["amount_widget"]["x0"]
            total_assets = next(
                slot for slot in slots
                if slot["section_key"] == "assets" and slot["fixed_gifi_code"] == "2599"
            )
            assert total_assets["fixed_code_definition"]["gifi_code"] == "2599"
            assert total_assets["fixed_code_definition"]["language"] == language
            assert total_assets["fixed_code_definition"]["description"] == (
                "Total assets" if language == "en" else "Total de l'actif"
            )


def test_t2sch100_required_code_notices_are_warning_actions_not_data_fields():
    for suffix, names, message in (
        ("20e", {"Footnote"}, "This field code must be reported."),
        ("20f", {"Note_1", "Note_2", "Note_3", "Note_4"}, "Les montants pour ces codes de zone doivent être déclarés."),
    ):
        reader = PdfReader(SOURCES / f"t2sch100-fill-{suffix}.pdf")
        widgets = []
        for page in reader.pages:
            for ref in page.get("/Annots", []):
                annotation = ref.get_object()
                if str(annotation.get("/Subtype")) != "/Widget":
                    continue
                parent_ref = annotation.get("/Parent")
                field_parent = parent_ref.get_object() if hasattr(parent_ref, "get_object") else parent_ref
                current = annotation
                parts = []
                while current is not None:
                    obj = current.get_object() if hasattr(current, "get_object") else current
                    if obj.get("/T") is not None:
                        parts.insert(0, str(obj["/T"]))
                    ancestor = obj.get("/Parent")
                    current = ancestor.get_object() if hasattr(ancestor, "get_object") else ancestor
                leaf = parts[-1].split("[", 1)[0] if parts else ""
                if leaf in names:
                    widgets.append((annotation, field_parent))
        assert len(widgets) == 4
        # PDF flags 16 identify push buttons. These have no stored value to
        # read or fill as tax data.
        assert all((obj.get("/FT") or parent.get("/FT")) == "/Btn" for obj, parent in widgets)
        assert all(int(obj.get("/Ff", parent.get("/Ff", 0))) & 65536 for obj, parent in widgets)
        assert all(obj.get("/V") is None and parent.get("/V") is None for obj, parent in widgets)

        xfa = reader.trailer["/Root"]["/AcroForm"].get_object()["/XFA"]
        template = next(
            xfa[i + 1].get_object().get_data()
            for i in range(0, len(xfa), 2)
            if str(xfa[i]) == "template"
        )
        root = ET.fromstring(template)
        nodes = [
            node for node in root.iter()
            if node.tag.endswith("field") and node.get("name") in names
        ]
        assert len(nodes) == 4
        for node in nodes:
            ui_controls = {child.tag.rsplit("}", 1)[-1] for child in node.iter()}
            assert "button" in ui_controls
            bind = next(child for child in node if child.tag.endswith("bind"))
            assert bind.get("match") == "none"
            click_scripts = [
                child for child in node.iter()
                if child.tag.endswith("script") and "xfa.host.messageBox" in "".join(child.itertext())
            ]
            assert len(click_scripts) == 1
            assert message in " ".join("".join(click_scripts[0].itertext()).split())


def test_t2sch100_corporation_header_fields_roundtrip_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    values_by_kind = {
        "corporation_name": "Northwind Example Ltd.",
        "business_number": "123456789RC0001",
        "fiscal_period_end": "20251231",
    }
    expected_labels = {
        "en": {
            "corporation_name": "Corporation's name",
            "business_number": "Business number. 9 digits, 2 letters, and 4 digits.",
            "fiscal_period_end": "Tax year end date. Year 4 digits. Month 2 digits. Day 2 digits.",
        },
        "fr": {
            "corporation_name": "Nom de la société.",
            "business_number": "Numéro d'entreprise. 9 chiffres, 2 lettres, et 4 chiffres.",
            "fiscal_period_end": "Date de fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        },
    }
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        source = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest = json.loads(source.with_suffix(".manifest.json").read_text())
        ingest_pdf(source, manifest, database)
        field_ids = {
            f"T2SCH100:{EDITION}:{kind}:0:text": value
            for kind, value in values_by_kind.items()
        }
        before = read_form(source, database, "T2SCH100", EDITION, language, list(field_ids))
        assert all(field["value_status"] == "blank" for field in before["fields"])
        output = tmp_path / f"schedule-header-{language}.pdf"
        fill_form(source, field_ids, output, database, "T2SCH100", EDITION, language)
        after = read_form(output, database, "T2SCH100", EDITION, language, list(field_ids))
        assert {field["field_id"]: field["value"] for field in after["fields"]} == field_ids
        assert {field["identifier_kind"]: field["description"] for field in after["fields"]} == expected_labels[language]
        match_statuses = {field["identifier_kind"]: field["pdf_field_match_status"] for field in after["fields"]}
        assert match_statuses == {
            "corporation_name": "unique_exact_path",
            "business_number": "unique_exact_path",
            "fiscal_period_end": "unique_name_candidate",
        }


def test_t2sch100_fixed_total_assets_amount_roundtrips_bilingually(tmp_path):
    database = tmp_path / "catalog.sqlite"
    fixed_codes = ("2599", "3499", "3620", "3849")
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        source = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest = json.loads(source.with_suffix(".manifest.json").read_text())
        ingest_pdf(source, manifest, database)
        field_ids = [f"T2SCH100:{EDITION}:gifi_amount:{code}:0:decimal" for code in fixed_codes]
        values = {field_id: f"{index + 100}.43" for index, field_id in enumerate(field_ids)}
        before = read_form(source, database, "T2SCH100", EDITION, language, field_ids)
        assert all(field["value_status"] == "blank" for field in before["fields"])
        assert all(field["method"] == "acroform_only" for field in before["fields"])
        output = tmp_path / f"schedule-100-{language}.pdf"
        fill_form(source, values, output, database,
                  "T2SCH100", EDITION, language)
        after = read_form(output, database, "T2SCH100", EDITION, language, field_ids)
        assert {field["field_id"]: field["value"] for field in after["fields"]} == values
        assert all(field["value_status"] == "present" for field in after["fields"])


def test_t2sch100_dynamic_gifi_code_and_amount_roundtrip_with_string_code(tmp_path):
    database = tmp_path / "catalog.sqlite"
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        source = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest = json.loads(source.with_suffix(".manifest.json").read_text())
        ingest_pdf(source, manifest, database)
        row_key = "assets-row1"
        code_id = f"T2SCH100:{EDITION}:gifi_code_slot:{row_key}:0:identifier"
        amount_id = f"T2SCH100:{EDITION}:gifi_amount_slot:{row_key}:0:decimal"
        blank = read_form(source, database, "T2SCH100", EDITION, language, [code_id, amount_id])
        assert [field["value_status"] for field in blank["fields"]] == ["blank", "blank"]
        output = tmp_path / f"schedule-dynamic-{language}.pdf"
        values = {code_id: "1000", amount_id: "2500.75"}
        fill_form(source, values, output, database, "T2SCH100", EDITION, language)
        readback = read_form(output, database, "T2SCH100", EDITION, language, [code_id, amount_id])
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
        assert all(field["method"] == "acroform_only" for field in readback["fields"])
        code_field = next(field for field in readback["fields"] if field["field_id"] == code_id)
        lookup = code_field["gifi_code_lookup"]
        assert lookup["status"] == "matched_common_code"
        assert lookup["list_scope"] == "common_codes_only"
        assert lookup["definition"]["description"] == (
            "Cash and deposits" if language == "en" else "Encaisse et dépôts"
        )
        with pytest.raises(ValueError, match="exactly four digits"):
            fill_form(source, {code_id: "123"}, tmp_path / f"invalid-{language}.pdf",
                      database, "T2SCH100", EDITION, language)
        unknown_output = tmp_path / f"unknown-code-{language}.pdf"
        fill_form(source, {code_id: "9999"}, unknown_output, database,
                  "T2SCH100", EDITION, language)
        unknown = read_form(unknown_output, database, "T2SCH100", EDITION, language, [code_id])
        assert unknown["fields"][0]["value"] == "9999"
        assert unknown["fields"][0]["gifi_code_lookup"]["status"] == "not_found_in_common_codes_subset"
        assert unknown["fields"][0]["gifi_code_lookup"]["definition"] is None


def test_t2sch100_dynamic_rows_roundtrip_across_all_statement_sections(tmp_path):
    database = tmp_path / "catalog.sqlite"
    section_rows = {
        "assets": ((1, "1000"), (2, "1001"), (39, "1060")),
        "liabilities": ((1, "2600"), (2, "2621"), (39, "3450")),
        "shareholder_equity": ((1, "3500"), (2, "3520"), (15, "3600")),
        "retained_earnings": ((1, "3660"), (2, "3680"), (13, "3700")),
    }
    for suffix, language in (("20e", "en"), ("20f", "fr")):
        source = SOURCES / f"t2sch100-fill-{suffix}.pdf"
        manifest = json.loads(source.with_suffix(".manifest.json").read_text())
        ingest_pdf(source, manifest, database)
        values = {}
        code_ids = []
        for section_index, (section, rows) in enumerate(section_rows.items()):
            for row_number, code in rows:
                row_key = f"{section}-row{row_number}"
                code_id = f"T2SCH100:{EDITION}:gifi_code_slot:{row_key}:0:identifier"
                code_ids.append(code_id)
                values[code_id] = code
                values[f"T2SCH100:{EDITION}:gifi_amount_slot:{row_key}:0:decimal"] = (
                    f"{(section_index + 1) * 100 + row_number}.25"
                )
        output = tmp_path / f"schedule-sections-{language}.pdf"
        fill_form(source, values, output, database, "T2SCH100", EDITION, language)
        readback = read_form(output, database, "T2SCH100", EDITION, language, list(values))
        assert {field["field_id"]: field["value"] for field in readback["fields"]} == values
        assert all(field["value_status"] == "present" for field in readback["fields"])
        assert all(
            field["gifi_code_lookup"]["status"] == "matched_common_code"
            for field in readback["fields"] if field["field_id"] in code_ids
        )
        assert all(
            field["gifi_code_lookup"]["section_alignment_status"] == "candidate_section_match"
            for field in readback["fields"] if field["field_id"] in code_ids
        )
        assets_row2_code = f"T2SCH100:{EDITION}:gifi_code_slot:assets-row2:0:identifier"
        mismatch_output = tmp_path / f"section-mismatch-{language}.pdf"
        fill_form(source, {assets_row2_code: "3500"}, mismatch_output, database,
                  "T2SCH100", EDITION, language)
        mismatch = read_form(mismatch_output, database, "T2SCH100", EDITION, language, [assets_row2_code])
        assert mismatch["fields"][0]["value"] == "3500"
        assert mismatch["fields"][0]["gifi_code_lookup"]["section_alignment_status"] == "candidate_section_mismatch"
