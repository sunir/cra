"""The newly acquired BC T1 return has a real bilingual selected-field path."""

import json
import os
import sqlite3
from pathlib import Path
import subprocess
import sys

import pymupdf
import pytest

from cra_forms.catalog import describe_form
from cra_forms.ingest import _validate_declared_capability_scope, ingest_pdf
from cra_forms.runtime import fill_form, read_form


ROOT = Path(__file__).parents[1]
EDITION = "5010-R-2025-BC"


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_bc_5010r_line_10100_reads_fills_and_renders_with_scoped_capability(
    tmp_path, language, suffix,
):
    manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    blank_pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
    database = tmp_path / "5010-r.sqlite"
    ingest = ingest_pdf(blank_pdf, manifest, database)
    assert ingest["has_xfa"] is True
    assert ingest["read_ready"] is True
    assert ingest["fill_ready"] is True

    contract = describe_form(database, "5010-R", language, EDITION)
    assert contract["artifacts"][0]["read_status"] == "supported"
    assert contract["artifacts"][0]["fill_status"] == "supported"
    field = next(
        item for item in contract["semantic_fields"]
        if item["printed_identifier"] == "10100"
    )
    assert field["value_type"] == "decimal"
    assert ("Employment income" if language == "en" else "Revenus d'emploi") in field["description"]
    assert field["binding_status"] == "candidate_acroform_only"
    assert len(field["widgets"]) == 1

    blank = read_form(blank_pdf, database, "5010-R", EDITION, language, [field["field_id"]])
    assert blank["status"] == "complete_for_selected_fields"
    assert blank["fields"][0]["value_status"] == "blank"
    assert blank["fields"][0]["evidence"][0]["widget_index"] == field["widgets"][0]["widget_index"]

    values = {field["field_id"]: "1234.56"}
    output = tmp_path / f"filled-5010-r-{language}.pdf"
    filled = fill_form(blank_pdf, values, output, database, "5010-R", EDITION, language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    assert filled["appearance_status"] == "unverified"

    populated = read_form(output, database, "5010-R", EDITION, language, [field["field_id"]])
    assert populated["fields"][0]["value"] == "1234.56"
    assert populated["fields"][0]["value_status"] == "present"

    widget = field["widgets"][0]
    scale = 2
    with pymupdf.open(blank_pdf) as source, pymupdf.open(output) as result:
        blank_page = source[widget["page_index"]].get_pixmap(
            matrix=pymupdf.Matrix(scale, scale), annots=True, alpha=False,
        )
        filled_page = result[widget["page_index"]].get_pixmap(
            matrix=pymupdf.Matrix(scale, scale), annots=True, alpha=False,
        )

    def widget_pixels(pixmap):
        x0 = max(0, round(widget["canonical_x0"] * scale) - pixmap.x)
        y0 = max(0, round(widget["canonical_y0"] * scale) - pixmap.y)
        x1 = min(pixmap.width, round(widget["canonical_x1"] * scale) - pixmap.x)
        y1 = min(pixmap.height, round(widget["canonical_y1"] * scale) - pixmap.y)
        stride = pixmap.width * pixmap.n
        return b"".join(
            pixmap.samples[y * stride + x0 * pixmap.n:y * stride + x1 * pixmap.n]
            for y in range(y0, y1)
        )

    assert widget_pixels(blank_page) != widget_pixels(filled_page)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_bc_5010r_all_mapped_writable_fields_roundtrip_and_render(tmp_path, language, suffix):
    manifest_path = ROOT / f"data/sources/t1-bc/5010-r-fill-25{suffix}.manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    blank_pdf = ROOT / "data/sources/t1-bc/artifacts/pdfs" / f"{manifest['sha256']}.pdf"
    database = tmp_path / "5010-r.sqlite"
    ingest = ingest_pdf(blank_pdf, manifest, database)
    assert ingest["read_ready"] is True and ingest["fill_ready"] is True
    drifted_manifest = {
        **manifest,
        "capability_scope": {
            **manifest["capability_scope"],
            "writable_field_count": manifest["capability_scope"]["writable_field_count"] + 1,
        },
    }
    with sqlite3.connect(database) as db, pytest.raises(
        ValueError, match="5010-R declared capability scope writable_field_count mismatch"
    ):
        _validate_declared_capability_scope(db, drifted_manifest, manifest["sha256"])

    contract = describe_form(database, "5010-R", language, EDITION)
    artifact = next(item for item in contract["artifacts"] if item["language"] == language)
    assert artifact["read_status"] == artifact["fill_status"] == "supported"
    assert artifact["coverage"]["accounting_status"] == "complete"
    assert artifact["coverage"]["semantic_coverage_status"] == "complete"
    assert artifact["coverage"]["counts"]["unclassified_pdf_fields"] == 0
    assert artifact["coverage"]["counts"]["unclassified_xfa_fields"] == 0
    assert artifact["coverage"]["counts"]["unclassified_widgets"] == 0
    fields = contract["semantic_fields"]
    crosswalk = json.loads(
        (ROOT / f"specs/evidence/xfa-crosswalk-5000-r-to-5010-r-2025-{language}.json")
        .read_text(encoding="utf-8")
    )
    crosswalk_target_ids = {
        pair["target_field"]["field_id"]
        for match in crosswalk["matches"] for pair in match["pairings"]
    }
    # The exact XFA crosswalk is one reusable source of mappings; the 5010-R
    # normalizers also recover fields whose shapes differ from 5000-R.
    assert crosswalk_target_ids <= {field["field_id"] for field in fields}
    assert len(fields) == 269
    writable = [field for field in fields if field.get("access") != "readOnly"]
    protected = [field for field in fields if field.get("access") == "readOnly"]
    assert len(writable) == 253
    assert len(protected) == 16
    assert all(field["widgets"] for field in fields)
    exempt_field = next(field for field in fields if field["field_id"].endswith(
        ":field_key:taxpayer_indian_act_exempt_income:0:boolean"
    ))
    donor_field = next(field for field in fields if field["field_id"].endswith(
        ":field_key:organ_donor_consent:0:enum"
    ))
    assert "Indian Act" in exempt_field["description"] if language == "en" else "Loi sur les Indiens" in exempt_field["description"]
    assert [option["option_label"] for option in donor_field["options"]] == (
        ["Yes", "No"] if language == "en" else ["Oui", "Non"]
    )

    values = {}
    for index, field in enumerate(writable):
        value_type = field["value_type"]
        if value_type in {"decimal", "percentage"}:
            values[field["field_id"]] = "0.00" if index % 2 == 0 else "1234.56"
        elif value_type == "text":
            picture = field.get("format_picture") or ""
            text = (
                "416-555-0100" if "999-999-9999" in picture else
                "A1A1A1" if "A9A9A9" in picture else
                "20000101" if "99999999" in picture else
                "0201" if "9999" in picture else
                "ABCDE" if field["printed_identifier"] == "48900" else
                f"Other {field['printed_identifier']}"
            )
            max_length = field.get("max_length")
            values[field["field_id"]] = text[:max_length] if max_length else text
        elif value_type == "identifier":
            values[field["field_id"]] = "012345678"
        elif value_type == "boolean":
            values[field["field_id"]] = True
        elif value_type == "date":
            values[field["field_id"]] = "2025-12-31"
        elif value_type == "month_day":
            values[field["field_id"]] = "0201"
        elif value_type == "enum":
            allowed = {
                "mapped_by_xfa_saved_item_order", "verified_pdfjs_rendered_option",
                "verified_widget_order_label", "verified_repeated_checkbox_enum",
                "verified_native_pdf_export_order",
            }
            option = next((option for option in field.get("options", [])
                           if option.get("mapping_status") in allowed
                           and not option.get("is_placeholder") and not option.get("is_separator")), None)
            assert option is not None, field["field_id"]
            values[field["field_id"]] = option["option_value"]
        else:
            pytest.fail(f"unexpected writable value type {value_type!r}")

    field_ids = [field["field_id"] for field in fields]
    before = read_form(blank_pdf, database, "5010-R", EDITION, language, field_ids)
    assert before["status"] == "complete_for_selected_fields"
    assert len(before["fields"]) == len(fields)
    assert before["coverage"]["read_capability_status"] == "supported"
    assert before["coverage"]["accounting_status"] == "complete"
    assert before["coverage"]["semantic_coverage_status"] == "complete"
    assert before["coverage"]["unclassified_xfa_fields"] == 0
    assert before["coverage"]["unclassified_widgets"] == 0
    before_by_id = {field["field_id"]: field for field in before["fields"]}
    assert all(before_by_id[field_id]["value_status"] in {"blank", "present"}
               for field_id in values)
    protected_before = {
        field["field_id"]: before_by_id[field["field_id"]]["value"] for field in protected
    }

    output = tmp_path / f"filled-5010-r-crosswalk-{language}.pdf"
    filled = fill_form(blank_pdf, values, output, database, "5010-R", EDITION, language)
    assert filled["status"] == "written_with_readback"
    assert filled["readback"] == values
    assert filled["appearance_status"] == "unverified"

    after = read_form(output, database, "5010-R", EDITION, language, field_ids)
    after_by_id = {field["field_id"]: field for field in after["fields"]}
    assert {field_id: after_by_id[field_id]["value"] for field_id in values} == values
    assert {field_id: after_by_id[field_id]["value"] for field_id in protected_before} == protected_before
    assert all(after_by_id[field_id]["evidence"] for field_id in values)

    clean_env = os.environ.copy()
    for key in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"):
        clean_env.pop(key, None)
    cli_read = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read", "--pdf", str(blank_pdf),
         "--database", str(database)],
        cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
    )
    assert cli_read.returncode == 0, cli_read.stderr
    cli_read_result = json.loads(cli_read.stdout)
    assert cli_read_result["document"]["form_id"] == "5010-R"
    assert cli_read_result["coverage"]["read_capability_status"] == "supported"
    assert cli_read_result["coverage"]["semantic_field_count"] == 269
    cli_field = next(field for field in fields if field["printed_identifier"] == "10100")
    cli_values = {cli_field["field_id"]: "54321.00"}
    cli_values_path = tmp_path / f"5010-r-cli-values-{language}.json"
    cli_values_path.write_text(json.dumps(cli_values), encoding="utf-8")
    cli_output = tmp_path / f"5010-r-cli-output-{language}.pdf"
    cli_fill = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill", "--template", str(blank_pdf),
         "--values", str(cli_values_path), "--output", str(cli_output), "--form", "5010-R",
         "--edition", EDITION, "--language", language, "--database", str(database)],
        cwd=ROOT, env=clean_env, capture_output=True, text=True, check=False,
    )
    assert cli_fill.returncode == 0, cli_fill.stderr
    assert json.loads(cli_fill.stdout)["readback"] == cli_values

    for field, alternate_value in ((exempt_field, False), (donor_field, "no")):
        alternate_output = tmp_path / f"filled-5010-r-{field['field_id'].rsplit(':', 1)[-1]}-{language}.pdf"
        alternate = fill_form(
            blank_pdf, {field["field_id"]: alternate_value}, alternate_output,
            database, "5010-R", EDITION, language,
        )
        assert alternate["readback"] == {field["field_id"]: alternate_value}
        assert read_form(
            alternate_output, database, "5010-R", EDITION, language, [field["field_id"]],
        )["fields"][0]["value"] == alternate_value

    scale = 2
    matrix = pymupdf.Matrix(scale, scale)
    with pymupdf.open(blank_pdf) as source, pymupdf.open(output) as result:
        blank_pages = [page.get_pixmap(matrix=matrix, annots=True, alpha=False) for page in source]
        filled_pages = [page.get_pixmap(matrix=matrix, annots=True, alpha=False) for page in result]

    def widget_pixels(pixmap, widget):
        x0 = max(0, round(widget["canonical_x0"] * scale) - pixmap.x)
        y0 = max(0, round(widget["canonical_y0"] * scale) - pixmap.y)
        x1 = min(pixmap.width, round(widget["canonical_x1"] * scale) - pixmap.x)
        y1 = min(pixmap.height, round(widget["canonical_y1"] * scale) - pixmap.y)
        stride = pixmap.width * pixmap.n
        return b"".join(
            pixmap.samples[y * stride + x0 * pixmap.n:y * stride + x1 * pixmap.n]
            for y in range(y0, y1)
        )

    unchanged = []
    for field in writable:
        if not any(
            widget_pixels(blank_pages[widget["page_index"]], widget)
            != widget_pixels(filled_pages[widget["page_index"]], widget)
            for widget in field["widgets"]
        ):
            unchanged.append(field["field_id"])
    assert unchanged == []
