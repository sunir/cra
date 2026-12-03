import json
import hashlib
from io import BytesIO
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from PIL import Image
import pypdfium2 as pdfium
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from jsonschema import Draft202012Validator
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError

from cra_forms import generic_intake
from cra_forms import geometry_ingest
from cra_forms.generic_intake import describe_intake, ingest_unclassified_pdf
from cra_forms.ingest import _primary_field_identifier
from cra_forms.generic_runtime import (
    fill_intake_document, fill_intake_fields, fill_intake_xfa_fields,
    read_intake_document, read_intake_xfa_fields,
)
from cra_forms.intake_coverage import intake_coverage_report
from cra_forms.harvest_index import _ensure_harvest_schema
from cra_forms.pdf_geometry import read_pdf_geometry
from cra_forms.schema_validation import validate_contract


def _reportlab_form_pdf(
    path: Path, *, label: str | None = None, field_name: str | None = None,
    tooltip: str | None = None, max_length: int | None = None, read_only: bool = False,
    title: str | None = None, text_lines: tuple[tuple[str, float, float], ...] = (),
    field_x: float = 48, field_top: float = 110,
    field_width: float = 192, field_height: float = 22,
) -> None:
    """Create a compact AcroForm fixture without a PDF-library test dependency."""
    canvas = Canvas(str(path), pagesize=(612, 792))
    if title:
        canvas.setTitle(title)
    if label:
        text_lines = (*text_lines, (label, 48, 90))
    for text, x, top in text_lines:
        canvas.drawString(x, 792 - top, text)
    if field_name:
        options = {}
        if max_length is not None:
            options["maxlen"] = max_length
        if read_only:
            options["fieldFlags"] = "readOnly"
        canvas.acroForm.textfield(
            name=field_name, tooltip=tooltip, x=field_x,
            y=792 - field_top - field_height, width=field_width, height=field_height,
            **options,
        )
    canvas.showPage()
    canvas.save()


@pytest.mark.parametrize(("label", "expected"), [
    ("Amount 2. Co-owners. Calculate your share from line 9369.", ("2", "amount")),
    ("Montant 2. Copropriétaires. Calculez votre part de la ligne 9369.", ("2", "amount")),
    ("Line 9369. Net income or loss before adjustments.", ("9369", "line")),
    ("Case 12. Revenu imposable", ("12", "box")),
])
def test_primary_xfa_identifier_prefers_leading_amount_over_referenced_line(
    label: str, expected: tuple[str, str],
) -> None:
    match, kind = _primary_field_identifier(label)
    assert match is not None
    assert (match.group(1), kind) == expected


@pytest.mark.parametrize(
    ("source_form_id", "rule_text", "expected"),
    [
        ("T2SCH572", "Enter the amount on line 474 of Schedule 5.", ["T2SCH5"]),
        ("5000-R", "Inscrivez le montant à la ligne 47900 de l'annexe 3.", ["T1SCH3"]),
        ("5010-R-N", "See Schedule 7 for the contribution amount.", ["T1SCH7"]),
        ("RC66", "See Schedule 3.", []),
    ],
)
def test_schedule_target_form_id_candidates_use_source_family(source_form_id, rule_text, expected):
    assert generic_intake._candidate_schedule_target_form_ids(source_form_id, rule_text) == expected


def test_image_page_ocr_is_serialized_across_harvest_workers():
    state_lock = threading.Lock()
    state = {"active": 0, "maximum": 0}

    class ImageOnlyPage:
        def get_text(self, *args, **kwargs):
            if kwargs.get("textpage") is not None:
                return "recognized text" if args[0] == "text" else {"blocks": []}
            return ""

        def get_images(self, full=True):
            return [(1,)]

        def get_textpage_ocr(self, **_kwargs):
            with state_lock:
                state["active"] += 1
                state["maximum"] = max(state["maximum"], state["active"])
            time.sleep(0.03)
            with state_lock:
                state["active"] -= 1
            return object()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(
            lambda _: generic_intake._page_text_and_spans(ImageOnlyPage()), range(2),
        ))

    assert [result[1] for result in results] == ["ocr_extracted", "ocr_extracted"]
    assert state["maximum"] == 1


def test_prior_generic_intake_version_is_not_reused_as_current(tmp_path):
    pdf = tmp_path / "versioned-intake.pdf"
    canvas = Canvas(str(pdf), pagesize=(612, 792))
    canvas.drawString(48, 792 - 48, "T4 Statement of Remuneration Paid")
    canvas.showPage()
    canvas.save()

    database = tmp_path / "versioned-intake.sqlite"
    result = ingest_unclassified_pdf(pdf, database)
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='index' "
            "AND name='intake_stage_results_sha_run_idx'"
        ).fetchone() == (1,)
        assert result["sha256"] in generic_intake.current_intake_stage_hashes(db)
        row = db.execute(
            "SELECT stage_run_id,configuration_json FROM intake_stage_results WHERE sha256=?",
            (result["sha256"],),
        ).fetchone()
        old_configuration = json.loads(row[1])
        old_configuration["extractor_version"] = "35"
        db.execute(
            "UPDATE intake_stage_results SET extractor_version='35',configuration_json=? "
            "WHERE stage_run_id=?",
            (json.dumps(old_configuration), row[0]),
        )
        assert result["sha256"] not in generic_intake.current_intake_stage_hashes(db)


def test_geometry_discovery_returns_inspectable_unmapped_xfa_inventory(tmp_path, monkeypatch):
    """Unmatched XFA nodes must be inspectable; a count must not imply they're fields."""
    pdf = Path(__file__).resolve().parents[1] / "data/sources/t2/t2-fill-26e.pdf"
    database = tmp_path / "generic-intake.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_form_id="T2", source_language="en")
    with sqlite3.connect(database) as db:
        label = db.execute(
            "SELECT accessible_label FROM intake_xfa_fields WHERE sha256=? "
            "AND control_type IS NOT NULL AND accessible_label IS NOT NULL "
            "GROUP BY accessible_label HAVING count(*)=1 LIMIT 1",
            (intake["sha256"],),
        ).fetchone()[0]

    def persist_one_mapped_control(_database_path, normalized_report):
        assert len(normalized_report["fields"]) == 1
        return {"status": "geometry_candidates_imported", "geometry_count": 1}

    monkeypatch.setattr(
        geometry_ingest, "ingest_pdfjs_xfa_geometry_batch_generic", persist_one_mapped_control,
    )
    report_path = tmp_path / "one-control-discovery.json"
    report_path.write_text(json.dumps({
        "geometry_discovery_status": "controls_discovered",
        "template_sha256": intake["sha256"],
        "discovered_control_count": 1,
        "fields": [{
            "field_label": label,
            "field_name": "generated.field1",
            "xfa_field_id": "field1",
            "page_index": 0,
            "bbox_page_top_left_pdf_points": [20, 20, 30, 10],
            "control_type": "text",
        }],
    }), encoding="utf-8")

    result = geometry_ingest.ingest_pdfjs_xfa_geometry_discovery_generic(database, report_path)

    assert result["geometry_count"] == 1
    assert result["unmatched_control_count"] == 0
    assert result["unmapped_xfa_candidate_count"] == len(result["unmapped_xfa_candidates"])
    assert result["unmapped_xfa_candidate_count"] > 0
    assert result["combined_geometry_candidate_count"] == (
        result["native_widget_geometry_candidate_count"]
        + result["pdfjs_geometry_candidate_count"]
        - result["native_and_pdfjs_geometry_candidate_count"]
    )
    assert any(item["native_widget_geometry_candidates"]
               for item in result["unmapped_xfa_candidates"])
    assert result["native_widget_geometry_candidate_count"] == result["raw_xfa_candidate_count"] == 368
    assert result["candidates_without_any_bbox_count"] == 0
    assert all(
        geometry["coordinate_space"] == "pymupdf_page_top_left_points"
        and len(geometry["bbox"]) == 4
        and geometry["bbox"][0] < geometry["bbox"][2]
        and geometry["bbox"][1] < geometry["bbox"][3]
        for item in result["unmapped_xfa_candidates"]
        for geometry in item["native_widget_geometry_candidates"]
    )
    assert result["candidates_without_any_bbox_count"] == len(result["candidates_without_any_bbox"])
    assert result["combined_geometry_candidate_count"] + result["candidates_without_any_bbox_count"] == (
        result["raw_xfa_candidate_count"]
    )
    assert all(item["status"] == "no_pdfjs_or_native_widget_bbox"
               for item in result["candidates_without_any_bbox"])
    boxed = next(item for item in result["unmapped_xfa_candidates"]
                 if item["native_widget_geometry_candidates"])
    description = describe_intake(database, sha256=intake["sha256"])
    public_candidate = next(
        item for item in description["documents"][0]["field_candidates"]
        if item["candidate_id"] == boxed["candidate_id"]
    )
    result_schema = json.loads((Path(__file__).resolve().parents[1]
                                / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(result_schema).validate(description)
    assert public_candidate["widget_candidates"]
    assert all(widget["bbox_coordinate_space"] == "pymupdf_page_top_left_points"
               and widget["x0"] < widget["x1"] and widget["y0"] < widget["y1"]
               and widget["display_bbox"] for widget in public_candidate["widget_candidates"])
    assert all(item["candidate_id"] and item["template_path"] and item["control_type"]
               and item["status"] == "unmapped_after_conservative_control_matching"
               for item in result["unmapped_xfa_candidates"])


def test_unlabeled_xfa_path_matches_only_unique_type_compatible_pdf_wrapper():
    field = {
        "template_path": "form1.Page1.ID_Sub.BusinessNumber_RC",
        "accessible_label": None,
        "control_type": "textEdit",
        "input_type": "text",
    }
    unique_pdf_fields = {
        "form1[0].Page1[0].ID_Sub[0].BusinessNumber_Comb[0].BusinessNumber_RC[0]": {
            "/FT": "/Tx",
        },
        "form1[0].Page1[0].ID_Sub[0].OtherBusinessNumber_RC[0]": {"/FT": "/Tx"},
    }
    assert generic_intake._xfa_native_path_candidates(field, unique_pdf_fields) == [
        "form1[0].Page1[0].ID_Sub[0].BusinessNumber_Comb[0].BusinessNumber_RC[0]",
    ]
    ambiguous = {
        **unique_pdf_fields,
        "form1[0].Page1[0].ID_Sub[0].Secondary[0].BusinessNumber_RC[0]": {"/FT": "/Tx"},
    }
    assert generic_intake._xfa_native_path_candidates(field, ambiguous) == []
    wrong_type = {
        "form1[0].Page1[0].ID_Sub[0].BusinessNumber_Comb[0].BusinessNumber_RC[0]": {
            "/FT": "/Ch",
        },
    }
    assert generic_intake._xfa_native_path_candidates(field, wrong_type) == []


def test_page_counter_bbox_role_candidate_is_bilingual_and_review_only():
    english = generic_intake._xfa_bbox_role_candidate(
        "form1.Page1.Page_number.CurrentPage", "numericEdit", None,
    )
    french = generic_intake._xfa_bbox_role_candidate(
        "form1.Page1.PageNumbers.PageCount", "numericEdit", None,
    )
    assert english == french == (
        "page_counter", "xfa_page_counter_path_candidate_v1", "review_required",
    )
    assert generic_intake._xfa_bbox_role_candidate(
        "form1.Page1.Page_number.Amount", "numericEdit", None,
    ) == (None, None, None)
    assert generic_intake._xfa_bbox_role_candidate(
        "form1.Page1.Page_number.CurrentPage", "numericEdit", "Current page",
    ) == (None, None, None)


def test_current_intake_stage_hashes_uses_indexed_latest_run_per_pdf(monkeypatch):
    with sqlite3.connect(":memory:") as db:
        db.execute("""CREATE TABLE intake_stage_results (
          stage_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
          sha256 TEXT NOT NULL, stage_status TEXT NOT NULL,
          extractor_version TEXT NOT NULL, configuration_json TEXT NOT NULL
        )""")
        tool_versions = {"python": "test"}
        monkeypatch.setattr(generic_intake, "_intake_tool_versions", lambda: tool_versions)
        current_configuration = json.dumps({
            "extractor_version": generic_intake.INTAKE_EXTRACTOR_VERSION,
            "pdf_rule_extractor_version": generic_intake.PDF_RULE_EXTRACTOR_VERSION,
            "signature_policy_version": generic_intake.SIGNATURE_POLICY_VERSION,
            "tool_versions": tool_versions,
            "ocr_policy": generic_intake.OCR_POLICY,
        })
        old_configuration = json.dumps({"extractor_version": "36"})
        expected_current = set()
        for index in range(2000):
            digest = f"{index:064x}"
            db.execute(
                "INSERT INTO intake_stage_results VALUES(NULL,?,?,?,?)",
                (digest, "review_required", "36", old_configuration),
            )
            status = "review_required" if index % 2 == 0 else "failed"
            configuration = json.loads(current_configuration)
            if index == 0:
                # A cached extraction predating signature assessment is stale
                # even when its other extractor settings still match.
                configuration.pop("signature_policy_version")
            db.execute(
                "INSERT INTO intake_stage_results VALUES(NULL,?,?,?,?)",
                (digest, status, generic_intake.INTAKE_EXTRACTOR_VERSION,
                 json.dumps(configuration)),
            )
            if status == "review_required" and index != 0:
                expected_current.add(digest)

        assert generic_intake.current_intake_stage_hashes(db) == expected_current
        assert db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='index' "
            "AND name='intake_stage_results_sha_run_idx'"
        ).fetchone() == (1,)


def test_encrypted_pdf_is_recorded_as_failed_without_promoting_document(tmp_path):
    pdf = tmp_path / "encrypted.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt("test-password")
    with pdf.open("wb") as stream:
        writer.write(stream)

    database = tmp_path / "encrypted.sqlite"
    with pytest.raises(ValueError, match="encrypted PDF cannot be opened"):
        ingest_unclassified_pdf(pdf, database)

    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone() == (0,)
        stage_status, result_summary_json = db.execute(
            "SELECT stage_status,result_summary_json FROM intake_stage_results WHERE sha256=?",
            (digest,),
        ).fetchone()
        result_summary = json.loads(result_summary_json)
        assert stage_status == "failed"
        assert result_summary["error_type"] == "ValueError"
        assert "encrypted PDF cannot be opened" in result_summary["message"]
        assert digest not in generic_intake.current_intake_stage_hashes(db)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_acroform_max_length_is_exposed_and_checked_before_writing(tmp_path):
    pdf = tmp_path / "max-length.pdf"
    _reportlab_form_pdf(
        pdf, label="Short label", field_name="short_note", tooltip="Short note", max_length=5,
    )

    database = tmp_path / "max-length.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    with sqlite3.connect(database) as db:
        db.execute("ALTER TABLE intake_controls DROP COLUMN max_length")
        generic_intake._ensure_schema(db)
        assert "max_length" in {
            row[1] for row in db.execute("PRAGMA table_info(intake_controls)")
        }
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    described = describe_intake(database, sha256=intake["sha256"])
    schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator(schema).validate(described)
    field = described["documents"][0]["field_candidates"][0]
    candidate_id = field["candidate_id"]
    assert field["access_candidate"] == "open"
    assert field["widget_candidates"][0]["max_length"] == 5
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT max_length FROM intake_controls WHERE sha256=?", (intake["sha256"],),
        ).fetchone() == (5,)

    unrestricted_pdf = tmp_path / "unrestricted-with-same-layout.pdf"
    _reportlab_form_pdf(unrestricted_pdf, field_name="short_note", tooltip="Short note")
    assert generic_intake.acroform_structure_sha256(pdf) != generic_intake.acroform_structure_sha256(
        unrestricted_pdf,
    )

    overflow_output = tmp_path / "overflow.pdf"
    with pytest.raises(ValueError, match="maximum length of 5 characters"):
        fill_intake_fields(
            pdf, database, intake["sha256"], {candidate_id: "too-long"}, overflow_output,
        )
    assert not overflow_output.exists()

    valid_output = tmp_path / "valid.pdf"
    filled = fill_intake_fields(
        pdf, database, intake["sha256"], {candidate_id: "école"}, valid_output,
    )
    assert filled["written"][0]["readback_value"] == "école"


def test_readonly_acroform_candidate_is_described_and_not_filled(tmp_path):
    pdf = tmp_path / "read-only.pdf"
    _reportlab_form_pdf(
        pdf, label="Calculated amount", field_name="calculated_amount",
        tooltip="Calculated amount", read_only=True,
    )

    database = tmp_path / "read-only.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    described = describe_intake(database, sha256=intake["sha256"])
    schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator(schema).validate(described)
    candidate = described["documents"][0]["field_candidates"][0]
    assert candidate["access_candidate"] == "readOnly"

    output = tmp_path / "read-only-filled.pdf"
    with pytest.raises(ValueError, match="PDF field is read-only"):
        fill_intake_fields(
            pdf, database, intake["sha256"], {candidate["candidate_id"]: "123.45"}, output,
        )
    assert not output.exists()

    editable_pdf = tmp_path / "editable-with-same-layout.pdf"
    _reportlab_form_pdf(
        editable_pdf, field_name="calculated_amount", tooltip="Calculated amount",
    )
    assert generic_intake.acroform_structure_sha256(pdf) != generic_intake.acroform_structure_sha256(
        editable_pdf,
    )


@pytest.mark.parametrize(("language", "suffix"), (("en", "19e"), ("fr", "19f")))
def test_generic_xfa_max_length_is_enforced_before_writing(tmp_path, language, suffix):
    pdf = Path(__file__).parents[1] / f"data/sources/t2-schedules/t2sch23-fill-{suffix}.pdf"
    database = tmp_path / f"xfa-max-length-{language}.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T2SCH23", source_language=language,
    )
    described = describe_intake(database, sha256=intake["sha256"])["documents"][0]
    max_length_paths = {
        field["dataset_path_candidate"] for field in described["xfa_fields"]
        if field["max_length"] == 15 and field["dataset_match_status"] == "unique_name_candidate"
    }
    candidate = next(field for field in described["field_candidates"]
                     if field["source_ref"] in max_length_paths
                     and field["value_type_candidate"] in {"text", "identifier"})
    xfa_field = next(
        field for field in described["xfa_fields"]
        if field["dataset_path_candidate"] == candidate["source_ref"]
    )
    assert xfa_field["max_length"] == 15
    assert candidate["value_type_candidate"] in {"text", "identifier"}

    overlong_output = tmp_path / "xfa-overlong.pdf"
    with pytest.raises(ValueError, match="maximum length of 15 characters"):
        fill_intake_document(
            pdf, database, intake["sha256"],
            {candidate["candidate_id"]: "123456789RC000123"}, overlong_output,
        )
    assert not overlong_output.exists()

    valid_output = tmp_path / "xfa-valid.pdf"
    filled = fill_intake_document(
        pdf, database, intake["sha256"],
        {candidate["candidate_id"]: "123456789RC0001"}, valid_output,
    )
    assert filled["written"][0]["readback_value"] == "123456789RC0001"


def test_xfa_table_code_columns_are_identifiers_in_both_languages():
    for label in ("Assets. Field Code. Row 1.", "Actif. Code de zone. Rangé 1."):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("identifier", "xfa_code_column_label_v1")
    assert generic_intake._xfa_value_type_candidate({
        "input_type": "decimal", "accessible_label": "Assets. Amount. Row 1.",
    }) == ("decimal", "xfa_input_type")
    assert generic_intake._xfa_value_type_candidate({
        "input_type": "text", "accessible_label": "GIFI field code description",
    }) == ("text", "xfa_input_type")
    for label in ("Payment code (see note 1)", "Code de paiement (voir la remarque 1)"):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("identifier", "xfa_code_column_label_v1")
    for label in (
        "Retained earnings. Field code 3849. Amount.",
        "Bénéfices non répartis. Code de zone 3849. Montant.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("decimal", "xfa_input_type")


def test_xfa_numeric_count_labels_are_integer_in_both_languages():
    for label in (
        "Total number of T3 slips filed.",
        "Number of beneficiaries.",
        "Nombre de feuillets T3 produits.",
        "Nombre total de bénéficiaires.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("integer", "xfa_count_label_v1")
    for label in (
        "Total amount of dividends.",
        "Montant total des dividendes.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("decimal", "xfa_input_type")
    for label in (
        "Line 125. Line 121 multiplied by the number of days in the current tax year, divided by 365. Multiplied by 10 percent.",
        "Ligne 125. Ligne 121 multiplié par le nombre de jours dans l'année d'imposition courante, divisé par 365. Multiplié par 10 pour cent.",
    ):
        for input_type in ("decimal", "integer"):
            assert generic_intake._xfa_value_type_candidate({
                "input_type": input_type, "accessible_label": label,
            }) == ("decimal", "xfa_calculated_line_amount_v1")


def test_xfa_percentage_labels_are_typed_as_percentage_bilingually():
    for label in (
        "Your percentage of the partnership.",
        "Co-owner or partner 1. Percentage of ownership.",
        "CCA rate % (row 1)",
        "Pourcentage attribué selon la convention (rangée 1).",
        "Copropriétaire ou associé 1. Quote-part. Pourcentage.",
        "Taux de DPA % (rangée 1).",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("percentage", "xfa_percentage_label_v1")
    for label in (
        "Amount. Multiply 1.5 million dollars by the percentage assigned to you.",
        "Montant. Multipliez 1,5 million de dollars par le pourcentage attribué.",
        "Line 206. Line 109 in Part 1 multiplied by 15%.",
        "Ligne 206. Ligne 109 de la section 1 multipliée par 15 %.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "decimal", "accessible_label": label,
        }) == ("decimal", "xfa_input_type")


def test_xfa_business_numbers_use_identifier_type_from_bilingual_format_labels():
    cases = (
        ("Business Number. 9 digits. 2 letters. 4 digits.",
         "xfa_business_number_format_and_label_v1"),
        ('Line 200. Business Number, if not registered, enter "NR". 9 digits. 2 letters. 4 digits.',
         "xfa_business_number_format_and_label_v1"),
        ("Numéro d'entreprise. 9 chiffres, 2 lettres et 4 chiffres.",
         "xfa_business_number_format_and_label_v1"),
        ("Ligne 200. Numéro d'entreprise, si une société n'est pas enregistrée, enter « PE ». Rangée 1.",
         "xfa_business_number_label_v1"),
    )
    for label, method in cases:
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "text", "accessible_label": label,
        }) == ("identifier", method)


def test_xfa_certificate_number_labels_are_identifiers_in_both_languages():
    for label in (
        "Certificate number (row 1)",
        "Numéro du certificat (rangée 1)",
        "Numéro de certificat (rangée 20)",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "text", "accessible_label": label,
        }) == ("identifier", "xfa_certificate_number_label_v1")


@pytest.mark.parametrize(("language", "suffix", "header_prefix"), [
    ("en", "e", "CCA rate % (row "),
    ("fr", "f", "Taux de la DPA % (rangée "),
])
def test_t2sch8_rate_column_description_skips_nearby_note_reference(
    tmp_path: Path, language: str, suffix: str, header_prefix: str,
):
    pdf = Path(__file__).parents[1] / f"data/sources/t2-schedules/t2sch8-fill-26{suffix}.pdf"
    database = tmp_path / f"t2sch8-intake-{language}.sqlite"
    intake = generic_intake.ingest_unclassified_pdf(pdf, database)
    document = describe_intake(database, sha256=intake["sha256"])["documents"][0]
    rate_fields = [
        item for item in document["field_candidates"]
        if ((item.get("localization") or {}).get("description_candidate") or "").startswith(header_prefix)
    ]
    assert len(rate_fields) == 8
    assert all(item["value_type_candidate"] == "percentage" for item in rate_fields)
    assert all(item["localization"]["description_method"] == "xfa_table_column_header_v1"
               for item in rate_fields)
    candidate_ids = [item["candidate_id"] for item in rate_fields]
    assert [item["localization"]["description_candidate"] for item in rate_fields] == [
        f"{header_prefix}{row})" for row in range(1, 9)
    ]
    runtime_schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-runtime-result.schema.json")
        .read_text(encoding="utf-8")
    )
    blank_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(pdf),
         "--database", str(database), "--template-sha256", intake["sha256"],
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
    )
    blank = json.loads(blank_process.stdout)
    validate_contract(runtime_schema, blank)
    assert all(field["value_status"] == "blank" for field in blank["fields"])
    assert all(field["description_candidate"].startswith(header_prefix) for field in blank["fields"])
    blank_by_id = {field["candidate_id"]: field for field in blank["fields"]}
    assert all(field["value_type_candidate"] == "percentage" for field in blank_by_id.values())
    bboxes = {
        candidate_id: blank_by_id[candidate_id]["evidence"][0]["bbox"]
        for candidate_id in candidate_ids
    }
    assert all(len(bbox) == 4 for bbox in bboxes.values())
    values = {candidate_id: f"{20 + row}.00" for row, candidate_id in enumerate(candidate_ids)}
    request = tmp_path / f"t2sch8-rate-{language}.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": intake["sha256"],
        "values": values,
    }), encoding="utf-8")
    output = tmp_path / f"t2sch8-rate-filled-{language}.pdf"
    fill_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(pdf),
         "--database", str(database), "--request", str(request), "--output", str(output)],
        cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
    )
    filled = json.loads(fill_process.stdout)
    validate_contract(runtime_schema, filled)
    assert {item["candidate_id"]: item["readback_value"] for item in filled["written"]} == values
    readback_process = subprocess.run(
        [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
         "--database", str(database), "--template-sha256", intake["sha256"],
         *(arg for candidate_id in candidate_ids for arg in ("--field", candidate_id))],
        cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
    )
    readback = json.loads(readback_process.stdout)
    validate_contract(runtime_schema, readback)
    assert {item["candidate_id"]: item["value"] for item in readback["fields"]} == values
    assert all(item["description_candidate"].startswith(header_prefix) for item in readback["fields"])
    assert {
        item["candidate_id"]: item["evidence"][0]["bbox"] for item in readback["fields"]
    } == bboxes


def test_xfa_compact_year_month_day_text_is_typed_as_date_bilingually():
    for label in (
        "Tax year-end. Date. Year 4 digits. Month 2 digits. Day 2 digits.",
        "Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
        "Taxation year end. Year 4 digits. Month 2 digits. Day 2 digits.",
        "Fin d'année d'imposition. Années 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "text", "accessible_label": label,
            "format_picture": "text{99999999}",
        }) == ("date", "xfa_compact_date_format_and_label_v1")
    assert generic_intake._xfa_value_type_candidate({
        "input_type": "text", "accessible_label": "Account number, year month day",
        "format_picture": "text{99999999}",
    }) == ("text", "xfa_input_type")


def test_xfa_four_digit_tax_year_text_is_typed_as_year_bilingually():
    for label in (
        "Retirement compensation arrangement trust's tax year. Date. 4 digits.",
        "Tax year 4 digits.",
        "Année d'imposition de la fiducie. Date. Année 4 chiffres.",
        "Année d'imposition. Année 4 chiffres.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "text", "accessible_label": label,
        }) == ("year", "xfa_four_digit_tax_year_label_v1")
    for label in (
        "Tax year-end. Year 4 digits. Month 2 digits. Day 2 digits.",
        "Fin de l'année d'imposition. Année 4 chiffres. Mois 2 chiffres. Jour 2 chiffres.",
    ):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "text", "accessible_label": label,
            "format_picture": "text{99999999}",
        }) == ("date", "xfa_compact_date_format_and_label_v1")


def test_xfa_signing_position_labels_override_inconsistent_date_input_type():
    for label in ("Position or office.", "Titre ou poste."):
        assert generic_intake._xfa_value_type_candidate({
            "input_type": "date", "accessible_label": label,
        }) == ("text", "xfa_role_label_v1")


def test_xfa_generic_cell_label_uses_only_aligned_table_header():
    field = {
        "accessible_label": "Cell2",
        "template_path": "form1.Page1.Table.Row1.Cell2",
    }
    controls = [{"page_index": 0, "bbox": [100.0, 100.0, 200.0, 120.0]}]
    spans = [{"page_index": 0, "bbox": [140.0, 50.0, 160.0, 60.0], "text": "Payments"}]
    assert generic_intake._xfa_table_header_candidate(field, [0], controls, spans) == (
        "Payments (row 1)"
    )
    assert generic_intake._xfa_table_header_candidate(
        {**field, "template_path": "form1.Page1.AllocationTable.Row1.Cell2"},
        [0], controls, spans,
    ) == "Payments (row 1)"
    assert generic_intake._xfa_table_header_candidate(
        {**field, "template_path": "form1.Page3.P3_table.Row1.Cell2"},
        [0], controls, spans,
    ) == "Payments (row 1)"
    assert generic_intake._xfa_table_header_candidate(
        {"accessible_label": "cell1",
         "template_path": "form1.Page3.AreaA_sf.AreaA_Frm_sf.AreaA_Frm_table1_row1.cell1"},
        [0], controls, spans,
    ) == "Payments (row 1)"
    assert generic_intake._xfa_table_header_candidate(
        {"accessible_label": "Cell2",
         "template_path": "form1.Page4.PB_Frm_table.PB_Frm_table_row1.cell2.cell2"},
        [0], controls, spans,
    ) == "Payments (row 1)"
    wrapped_header = [
        {"page_index": 0, "bbox": [50.0, 50.0, 70.0, 60.0], "text": "Numéro"},
        {"page_index": 0, "bbox": [50.0, 60.0, 70.0, 70.0], "text": "de la"},
        {"page_index": 0, "bbox": [50.0, 70.0, 70.0, 80.0], "text": "catégorie"},
    ]
    wrapped_control = [{"page_index": 0, "bbox": [20.0, 82.0, 100.0, 102.0]}]
    assert generic_intake._xfa_table_header_candidate(
        {"accessible_label": "Cell1", "template_path": "form1.Table_row1.cell1"},
        [0], wrapped_control, wrapped_header, language="fr",
    ) == "Numéro de la catégorie (rangée 1)"
    assert generic_intake._field_printed_reference_candidates(
        "Numéro de la catégorie (rangée 1)"
    ) == []
    assert generic_intake._field_printed_reference_candidates(
        "Montant déclaré à la ligne 1"
    )[0]["identifier"] == "1"
    assert generic_intake._xfa_table_header_candidate(
        {**field, "template_path": "form1.Page2.tblCalulation1.Row1.Cell2"},
        [0], controls, spans,
    ) == "Payments (row 1)"
    assert generic_intake._xfa_table_header_candidate(
        field, [], controls, spans,
    ) is None
    assert generic_intake._xfa_table_header_candidate(
        {**field, "template_path": "form1.Page1.Other.Row1.Cell2"}, [0], controls, spans,
    ) is None
    assert generic_intake._xfa_table_header_candidate(
        {**field, "accessible_label": "Cell3"}, [0], controls, spans,
    ) is None
    punctuation_header = [
        {"page_index": 0, "bbox": [105.0, 50.0, 170.0, 60.0],
         "text": "Business number (see "},
        {"page_index": 0, "bbox": [170.0, 50.0, 190.0, 60.0], "text": "note 1"},
        {"page_index": 0, "bbox": [190.0, 50.0, 192.0, 60.0], "text": ")"},
    ]
    punctuation_controls = [{"page_index": 0, "bbox": [100.0, 100.0, 210.0, 120.0]}]
    assert generic_intake._xfa_table_header_candidate(
        {**field, "accessible_label": "Cell2",
         "template_path": "form1.Page1.AllocationTable.Row1.Cell2"},
        [0], punctuation_controls, punctuation_header,
    ) == "Business number (see note 1) (row 1)"
    narrow_control = [{"page_index": 0, "bbox": [620.6, 193.6, 682.6, 214.7]}]
    payment_header = [
        {"page_index": 0, "bbox": [623.0, 152.7, 682.1, 162.3], "text": "Payment code"},
        {"page_index": 0, "bbox": [621.1, 160.7, 644.0, 170.3], "text": "(see "},
        {"page_index": 0, "bbox": [644.0, 160.7, 679.8, 170.3], "text": "note 1"},
        {"page_index": 0, "bbox": [679.8, 160.7, 682.1, 170.3], "text": ")"},
    ]
    assert generic_intake._xfa_table_header_candidate(
        {**field, "accessible_label": "Cell3",
         "template_path": "form1.Page1.Table.Row1.Cell3"},
        [0], narrow_control, payment_header,
    ) == "Payment code (see note 1) (row 1)"


def test_xfa_table_header_map_seeds_from_first_available_row():
    rows = [
        ({"accessible_label": "Cell1",
          "template_path": "form1.Page1.Table1.Row2.Cell1"}, [], [0]),
        ({"accessible_label": "Cell1",
          "template_path": "form1.Page1.Table1.Row9.Cell1"}, [], [1]),
    ]
    controls = [
        {"page_index": 0, "bbox": [100.0, 100.0, 200.0, 120.0]},
        {"page_index": 0, "bbox": [100.0, 300.0, 200.0, 320.0]},
    ]
    spans = [{"page_index": 0, "bbox": [140.0, 50.0, 160.0, 60.0],
              "text": "Certificate number"}]
    assert generic_intake._xfa_table_header_map(
        rows, controls, spans, language="en",
    ) == {("form1.Page1.Table1", 1): "Certificate number"}


def test_manifest_free_intake_persists_raw_structure(tmp_path):
    pdf = tmp_path / "t4-sample.pdf"
    _reportlab_form_pdf(
        pdf, field_name="employee.name", tooltip="Employee name", title="T4 Statement",
        text_lines=(
            ("T4 Statement of Remuneration Paid", 48, 48),
            ("Employee name", 48, 100),
        ),
    )

    database = tmp_path / "intake.sqlite"
    result = ingest_unclassified_pdf(pdf, database, "https://www.canada.ca/example/t4.pdf")

    assert result["detected_form_id"] == "T4"
    assert result["widget_count"] == 1
    assert result["intake_status"] == "review_required"
    ingest_unclassified_pdf(
        pdf, database, "https://www.canada.ca/example/t4.pdf",
        source_form_id="T4", source_title="T4 statement", source_landing_url="https://www.canada.ca/t4",
        source_language="en",
    )
    ingest_unclassified_pdf(
        pdf, database, "https://www.canada.ca/example/t4.pdf",
        source_form_id="T4", source_title="T4 statement", source_landing_url="https://www.canada.ca/t4",
        source_language="en",
    )
    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT detected_form_id, intake_status FROM intake_documents"
        ).fetchone()
        assert document == ("T4", "review_required")
        control = db.execute(
            "SELECT field_name, x0, y0, x1, y1, nearby_text, candidate_status FROM intake_controls"
        ).fetchone()
        assert control[0] == "employee.name"
        assert control[1:5] == (48.0, 110.0, 240.0, 132.0)
        assert "Employee name" in control[5]
        assert control[6] == "unmapped_candidate"
        assert db.execute("SELECT count(*) FROM intake_pages").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM intake_text_spans").fetchone()[0] >= 2
        assert db.execute("SELECT DISTINCT extraction_method FROM intake_text_spans").fetchall() == [("embedded_text",)]
        assert db.execute("SELECT count(*) FROM intake_document_sources").fetchone()[0] == 2
        runs = db.execute(
            "SELECT stage_run_id,stage_status,extractor_version FROM intake_stage_results ORDER BY stage_run_id"
        ).fetchall()
        assert len(runs) == 3 and len({row[0] for row in runs}) == 3
        assert all(row[1:] == ("review_required", generic_intake.INTAKE_EXTRACTOR_VERSION) for row in runs)
        candidate = db.execute(
            "SELECT source_kind,value_type_candidate,review_status FROM intake_field_candidates"
        ).fetchone()
        assert candidate == ("acroform", "text", "review_required")
    described = describe_intake(database, form_id="T4", language="en")
    assert described["documents"][0]["identity"]["source_title"] == "T4 statement"
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(described)


def test_form_id_detection_prefers_repeated_document_identifier_over_cross_reference():
    text = (
        "For more information, complete Form T1032.\n"
        "T2209 E (24) Page 1 of 5\n"
        "T2209 E (24) Page 2 of 5\n"
        "T2209 E (24) Page 3 of 5\n"
    )
    assert generic_intake._detect_form_id(
        text, {"/Title": "Federal Foreign Tax Credits"},
    ) == "T2209"

    # A form number explicitly included in PDF metadata remains stronger
    # evidence than unrelated references in its body.
    assert generic_intake._detect_form_id(
        text, {"/Title": "T4 Statement"},
    ) == "T4"


def test_form_id_detection_prefers_edition_footer_over_more_frequent_guide_reference():
    text = (
        "For information, see Guide T4036, Rental Income.\n"
        "T776 E (25) Page 1 of 7\n"
        "Guide T4036 describes rental expenses.\n"
        "T776 E (25) Page 2 of 7\n"
        "Guide T4036 describes capital cost allowance.\n"
        "T776 E (25) Page 3 of 7\n"
    )
    assert generic_intake._detect_form_id(text, {}) == "T776"


def test_form_id_detection_prefers_unyearmarked_bilingual_page_footer_over_body_reference():
    english = (
        "Notice of Objection\nThird-party assessment (T779 / GST259)\n"
        "RC592 E\nPage 1 of 5\nRC592 E\nPage 2 of 5\n"
    )
    french = (
        "Avis d'opposition\nCotisation de tiers (T779 / GST259)\n"
        "RC592 F\nPage 1 de 5\nRC592 F\nPage 2 de 5\n"
    )
    assert generic_intake._detect_form_id(english, {}) == "RC592"
    assert generic_intake._detect_form_id(french, {}) == "RC592"


def test_form_id_detection_recognizes_numbered_t1_edition_footer():
    text = (
        "For more information, see Guide T4040.\n"
        "5000-R E (25) Page 1 of 2\n"
        "5000-R E (25) Page 2 of 2\n"
    )
    assert generic_intake._detect_form_id(text, {}) == "5000-R"


def test_form_id_detection_preserves_compound_edition_footer_identifier():
    text = (
        "See the T3 return guide for more information.\n"
        "T3-RCA E (25) Page 1 of 5\n"
        "T3-RCA E (25) Page 2 of 5\n"
        "T3-RCA E (25) Page 3 of 5\n"
    )
    assert generic_intake._detect_form_id(text, {}) == "T3-RCA"
    assert generic_intake._detect_form_id("T1-ADJ E (25) Page 1 of 4", {}) == "T1-ADJ"


@pytest.mark.parametrize(("relative_path", "expected_form_id", "expected_language"), [
    ("data/sources/t1-inputs/t776/en/t776-fill-25e.pdf", "T776", "en"),
    ("data/sources/t1-inputs/t776/fr/t776-fill-25f.pdf", "T776", "fr"),
    ("data/sources/t1-national/5000-r-fill-25e.pdf", "5000-R", "en"),
    ("data/sources/t1-national/5000-r-fill-25f.pdf", "5000-R", "fr"),
    ("data/sources/t1-inputs/t3rca/en/t3-rca-fill-25e.pdf", "T3-RCA", "en"),
    ("data/sources/t1-inputs/t3rca/fr/t3-rca-fill-25f.pdf", "T3-RCA", "fr"),
])
def test_pdf_only_intake_identifies_real_forms_without_source_metadata(
    tmp_path, relative_path, expected_form_id, expected_language,
):
    repository = Path(__file__).resolve().parents[1]
    pdf = repository / relative_path
    result = ingest_unclassified_pdf(
        pdf, tmp_path / f"{expected_form_id}-intake.sqlite",
    )

    assert result["source_form_id"] is None
    assert result["detected_form_id"] == expected_form_id
    assert result["detected_language"] == expected_language
    assert result["intake_status"] == "review_required"


def test_intake_coverage_report_distinguishes_candidates_from_reviewed_readiness(tmp_path):
    pdf = tmp_path / "coverage-input.pdf"
    _reportlab_form_pdf(
        pdf, field_name="employee.sin", tooltip="Social insurance number",
        label="Employee identity",
    )

    database = tmp_path / "intake-coverage.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    result = subprocess.run(
        [sys.executable, "-m", "cra_forms", "report-intake", "--database", str(database),
         "--output", str(tmp_path / "coverage.json")],
        cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
    )
    report = json.loads(result.stdout)
    schema_path = Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-coverage-report.schema.json"
    schema = json.loads(schema_path.read_text())
    assert (Path(__file__).parents[1] / "specs/schemas/generic-intake-coverage-report.schema.json").read_bytes() == schema_path.read_bytes()
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(report)

    assert report["documents"] == {
        "count": 1, "with_xfa": 0, "pages": 1, "native_fields": 1, "widgets": 1,
        "signature_status_counts": {"unsigned": 1},
        "by_extractor_version": {generic_intake.INTAKE_EXTRACTOR_VERSION: 1},
        "by_source_language": {"en": 1},
    }
    assert report["document_coverage"] == [{
        "sha256": intake["sha256"],
        "source_form_id": None,
        "source_title": None,
        "source_url": None,
        "source_language": "en",
        "detected_language": "en",
        "page_count": 1,
        "acroform_field_count": 1,
        "widget_count": 1,
        "has_xfa": False,
        "signature_status": "unsigned",
        "signature_evidence": [],
        "signature_assessment_current": True,
        "ocr_text_page_count": 0,
        "ocr_required_page_count": 0,
        "latest_stage_status": "review_required",
        "field_candidate_count": 1,
        "unknown_value_type_count": 0,
        "missing_description_count": 0,
        "localized_description_en_count": 1,
        "localized_description_fr_count": 0,
        "fill_instruction_en_count": 0,
        "fill_instruction_fr_count": 0,
        "missing_widget_binding_count": 0,
        "missing_widget_geometry_count": 0,
        "xfa_control_candidate_count": 0,
        "xfa_control_with_native_widget_bbox_count": 0,
        "xfa_control_with_rendered_bbox_count": 0,
        "xfa_control_with_any_bbox_count": 0,
        "xfa_control_without_bbox_count": 0,
        "review_required_candidate_count": 1,
        "pdf_rule_candidate_count": 0,
        "pdf_rule_reference_count": 0,
        "purpose_source_count": 0,
        "landing_page_purpose_candidate_count": 0,
        "whole_document_readiness": "review_required",
        "static_layout_run_count": 0,
        "latest_static_layout_version": None,
        "static_layout_page_count": 0,
        "static_layout_candidate_count": 0,
        "static_layout_pair_suggestion_count": 0,
        "static_layout_mapping_status": "not_run",
        "source_references": [],
    }]
    assert report["stage_runs"] == {
        "count": 1,
        "by_stage": {"generic_pdf_intake": 1},
        "by_status": {"review_required": 1},
        "by_extractor_version": {generic_intake.INTAKE_EXTRACTOR_VERSION: 1},
        "latest_by_document_status": {"review_required": 1},
        "recent_failures": [],
        "omitted_failure_detail_count": 0,
    }
    assert report["field_candidates"]["count"] == 1
    assert report["field_candidates"]["by_source_kind"] == {"acroform": 1}
    assert report["field_candidates"]["by_control_declaration"] == {"acroform_widget": 1}
    assert report["field_candidates"]["by_value_type"] == {"identifier": 1}
    assert report["field_candidates"]["with_localized_description"] == 1
    assert report["field_candidates"]["with_widget_geometry"] == 1
    assert report["field_candidates"]["by_review_status"] == {"review_required": 1}
    assert report["static_layout"]["candidate_count"] == 0
    assert report["pdf_rule_candidates"] == {
        "count": 0, "by_language": {}, "by_kind": {},
        "by_review_status": {}, "by_logic_status": {},
    }
    assert report["pdf_rule_references"] == {
        "count": 0, "by_kind": {}, "by_relation": {}, "by_role_candidate": {},
        "by_review_status": {}, "by_resolution_status": {},
    }
    assert report["pdf_rule_reference_matches"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_target_status": {},
    }
    assert report["pdf_rule_field_phrases"] == {
        "count": 0, "by_method": {}, "by_role_candidate": {}, "by_review_status": {},
    }
    assert report["pdf_rule_field_phrase_matches"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_target_status": {},
    }
    assert report["pdf_rule_source_destination_links"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_resolution_status": {},
    }
    assert report["pdf_rule_reference_source_destination_links"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_resolution_status": {},
    }
    assert report["bilingual_mapping_proposals"] == {
        "set_count": 0, "proposal_record_count": 0, "localized_record_count": 0,
        "by_review_status": {}, "sets_by_form": {},
        "semantic_mapping_created_set_count": 0, "applicable_set_count": 0,
    }
    assert report["bilingual_xfa_pairs"] == {
        "pair_run_count": 0, "form_count": 0, "pair_record_count": 0,
        "by_pairing_status": {}, "by_review_status": {},
        "semantic_equivalence_asserted_count": 0,
    }
    assert report["bilingual_pdf_rule_pairs"] == {
        "historical_v1_pair_record_count": 0, "v2_pair_record_count": 0,
        "v2_form_count": 0, "v2_pairs_by_form": {},
        "v2_by_review_status": {}, "v2_by_logic_status": {},
        "v2_review_event_count": 0, "v2_reviewed_form_count": 0,
        "v2_review_events_by_decision": {}, "v2_review_events_by_form": {},
        "v2_reviewed_pair_count": 0, "v2_pairs_without_review_event_count": 0,
        "v2_conflicting_review_pair_count": 0,
    }
    assert report["index_discovery"]["form_language_count"] == 0
    assert report["index_discovery"]["entries_with_purpose_candidate"] == 0
    assert report["index_discovery"]["entries_without_purpose_candidate"] == 0
    assert report["index_discovery"]["purpose_candidates_by_method"] == {}
    assert report["index_discovery"]["intake_complete_at_current_signature_policy"] == 0
    assert report["readiness"]["semantic_review"] == "required_for_all_unreviewed_candidates"
    assert json.loads((tmp_path / "coverage.json").read_text()) == report
    assert intake["intake_status"] == "review_required"


def test_intake_coverage_reports_hash_pinned_landing_page_purpose(tmp_path):
    pdf = tmp_path / "purpose-input.pdf"
    _reportlab_form_pdf(
        pdf, label="Taxpayer name", field_name="taxpayer.name", tooltip="Taxpayer name",
    )
    database = tmp_path / "landing-purpose.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    with sqlite3.connect(database) as db:
        _ensure_harvest_schema(db)
        db.execute("""INSERT INTO intake_discoveries(
            form_id,language,title,landing_url,landing_sha256,artifact_sha256,
            candidate_urls,landing_page_purpose_candidate,landing_page_purpose_method,
            status
        ) VALUES(?,?,?,?,?,?,?,?,?,?)""", (
            "TEST-FORM", "en", "Test form", "https://www.canada.ca/en/test-form.html",
            "a" * 64, intake["sha256"], "[]", "Use this form to report the test value.",
            "meta_description", "intake_complete",
        ))

    report = intake_coverage_report(database)
    assert report["contract_version"] == "3"
    assert report["index_discovery"]["entries_with_purpose_candidate"] == 1
    assert report["index_discovery"]["entries_without_purpose_candidate"] == 0
    assert report["index_discovery"]["purpose_candidates_by_method"] == {
        "meta_description": 1,
    }
    assert report["document_coverage"][0]["landing_page_purpose_candidate_count"] == 1
    schema_path = Path(__file__).parents[1] / (
        "cra_forms/schemas/generic-intake-coverage-report.schema.json"
    )
    schema = json.loads(schema_path.read_text())
    Draft202012Validator(schema).validate(report)

    for source in (
        {
            "source_url": "https://www.canada.ca/content/dam/cra-arc/forms/shared.pdf",
            "source_form_id": "TEST-A", "source_title": "Shared English form",
            "source_landing_url": "https://www.canada.ca/en/forms/test-a.html",
            "source_language": "en", "discovery_method": "test_index",
        },
        {
            "source_url": "https://www.canada.ca/content/dam/cra-arc/forms/shared-fr.pdf",
            "source_form_id": "TEST-B", "source_title": "Formulaire partagé",
            "source_landing_url": "https://www.canada.ca/fr/forms/test-b.html",
            "source_language": "fr", "discovery_method": "test_index",
        },
    ):
        ingest_unclassified_pdf(pdf, database, **source)
    source_coverage = intake_coverage_report(database)["document_coverage"][0]
    assert [source["source_form_id"] for source in source_coverage["source_references"]] == [
        "TEST-A", "TEST-B",
    ]
    assert [source["language"] for source in source_coverage["source_references"]] == ["en", "fr"]
    assert all(source["discovery_method"] == "test_index"
               for source in source_coverage["source_references"])

    # Missing layers must be visible per artifact, not hidden by portfolio
    # totals. Simulate an extraction that found a field but missed its type,
    # localization, widget binding, and geometry association.
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_field_candidates SET value_type_candidate='unknown' WHERE sha256=?",
                   (intake["sha256"],))
        db.execute("DELETE FROM intake_field_localizations WHERE sha256=?", (intake["sha256"],))
        db.execute("DELETE FROM intake_field_widgets WHERE sha256=?", (intake["sha256"],))
        db.execute("UPDATE intake_pages SET text_status='ocr_unavailable' WHERE sha256=?",
                   (intake["sha256"],))
    incomplete = intake_coverage_report(database)["document_coverage"][0]
    assert incomplete["ocr_text_page_count"] == 0
    assert incomplete["ocr_required_page_count"] == 1
    assert incomplete["unknown_value_type_count"] == 1
    assert incomplete["missing_description_count"] == 1
    assert incomplete["missing_widget_binding_count"] == 1
    assert incomplete["missing_widget_geometry_count"] == 1
    assert incomplete["review_required_candidate_count"] == 1
    assert incomplete["whole_document_readiness"] == "review_required"
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_pages SET text_status='ocr_augmented' WHERE sha256=?",
                   (intake["sha256"],))
    ocr_augmented = intake_coverage_report(database)["document_coverage"][0]
    assert ocr_augmented["ocr_text_page_count"] == 1
    assert ocr_augmented["ocr_required_page_count"] == 0


def test_pdf_directive_rules_persist_bilingual_source_geometry(tmp_path):
    pdf = tmp_path / "pdf-rules.pdf"
    _reportlab_form_pdf(
        pdf, text_lines=(
            ("Enter the amount on line 101 if you meet the conditions.", 48, 60),
            ("Use this schedule to calculate the amount to report.", 48, 100),
            ("Si vous recevez ce montant, inscrivez-le à la ligne 300.", 48, 140),
            ("This heading is descriptive and is not a directive.", 48, 180),
            ("If", 48, 220),
            ("when completed", 48, 260),
            ("Use this schedule", 300, 300),
            ("to calculate total income.", 300, 314),
            ("See the guide on page 2.", 48, 340),
            ("Refer to the worksheet for details.", 48, 380),
            ("Consult the chart before filing.", 48, 420),
            ("Voir le guide à la page 2.", 48, 460),
            ("Consultez le tableau avant de produire.", 48, 500),
            ("Reportez-vous au tableau de la page 3.", 48, 540),
        ),
    )

    database = tmp_path / "pdf-rules.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    # A same-hash replay replaces the candidate snapshot without duplication.
    ingest_unclassified_pdf(pdf, database, source_language="en")
    described = describe_intake(database, sha256=intake["sha256"])
    document = described["documents"][0]
    rules = document["pdf_rule_candidates"]
    assert [rule["text"] for rule in rules] == [
        "Enter the amount on line 101 if you meet the conditions.",
        "Use this schedule to calculate the amount to report.",
        "Si vous recevez ce montant, inscrivez-le à la ligne 300.",
        "Use this schedule to calculate total income.",
        "See the guide on page 2.",
        "Refer to the worksheet for details.",
        "Consult the chart before filing.",
        "Voir le guide à la page 2.",
        "Consultez le tableau avant de produire.",
        "Reportez-vous au tableau de la page 3.",
    ]
    assert [rule["language"] for rule in rules] == ["en", "en", "fr", "en", "en", "en", "en", "fr", "fr", "fr"]
    assert [rule["kind_candidate"] for rule in rules] == [
        "eligibility_condition", "calculation_instruction", "eligibility_condition",
        "calculation_instruction",
        "form_instruction", "form_instruction", "form_instruction",
        "form_instruction", "form_instruction", "form_instruction",
    ]
    assert all(rule["review_status"] == "review_required" and rule["logic_status"] == "text_only"
               for rule in rules)
    assert rules[0]["printed_reference_candidates"][0]["role_candidate"] == "destination"
    assert rules[2]["printed_reference_candidates"][0]["role_candidate"] == "destination"
    assert all(len(rule["bbox"]) == 4 and rule["bbox_coordinate_space"] ==
               "crop_relative_top_left_rotated_pdf_points" for rule in rules)
    merged = next(rule for rule in rules if rule["text"] == "Use this schedule to calculate total income.")
    assert len(merged["source_spans"]) == 2
    assert set(merged["evidence_extraction_methods"]) == {"embedded_text"}
    assert merged["bbox"] == [
        min(span["bbox"][0] for span in merged["source_spans"]),
        min(span["bbox"][1] for span in merged["source_spans"]),
        max(span["bbox"][2] for span in merged["source_spans"]),
        max(span["bbox"][3] for span in merged["source_spans"]),
    ]
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(described)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_pdf_rule_candidates").fetchone()[0] == 10
        assert db.execute("SELECT count(*) FROM intake_pdf_rule_candidate_evidence").fetchone()[0] == 11
        assert db.execute("SELECT count(*) FROM intake_pdf_rule_references").fetchone()[0] == 2
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_real_french_t2_privacy_reference_is_a_review_only_rule_candidate(tmp_path):
    source = Path(__file__).parents[1] / "data/sources/t2/t2-fill-26f.pdf"
    database = tmp_path / "t2-french-rules.sqlite"
    intake = ingest_unclassified_pdf(
        source, database, source_form_id="T2", source_language="fr",
    )
    described = describe_intake(database, sha256=intake["sha256"])
    document = described["documents"][0]
    candidate = next(
        rule for rule in document["pdf_rule_candidates"]
        if rule["text"].startswith("Consultez le fichier de renseignements personnels ARC PPU 047")
    )

    assert candidate["language"] == "fr"
    assert candidate["kind_candidate"] == "form_instruction"
    assert candidate["extraction_method"] == generic_intake.PDF_RULE_EXTRACTOR_VERSION
    assert candidate["review_status"] == "review_required"
    assert candidate["logic_status"] == "text_only"
    assert candidate["source_spans"]
    assert candidate["bbox"]


def test_rule_classifier_distinguishes_calculation_nouns_from_verbs(tmp_path):
    pdf = tmp_path / "bilingual-calculation-title.pdf"
    _reportlab_form_pdf(
        pdf, text_lines=(
            ("Enter the amount from line 106 on line 474 of Schedule 5, Tax Calculation Supplementary - Corporations.", 36, 100),
            ("Calculate the amount from line 106 using the rate.", 36, 140),
            ("Inscrivez le montant de la ligne 106 à la ligne 474 de l'annexe 5, Calcul supplémentaire de l'impôt - Sociétés.", 36, 180),
            ("Calculez le montant à partir de la ligne 106.", 36, 220),
        ),
    )

    database = tmp_path / "calculation-title.sqlite"
    intake = ingest_unclassified_pdf(pdf, database)
    described = describe_intake(database, sha256=intake["sha256"])
    rules = described["documents"][0]["pdf_rule_candidates"]

    english_transfer = next(rule for rule in rules if rule["text"].startswith("Enter the amount"))
    english_calculate = next(rule for rule in rules if rule["text"].startswith("Calculate the amount"))
    french_transfer = next(rule for rule in rules if rule["text"].startswith("Inscrivez le montant"))
    french_calculate = next(rule for rule in rules if rule["text"].startswith("Calculez le montant"))
    assert english_transfer["kind_candidate"] == french_transfer["kind_candidate"] == "form_instruction"
    assert english_calculate["kind_candidate"] == french_calculate["kind_candidate"] == "calculation_instruction"
    assert all(rule["review_status"] == "review_required" and rule["logic_status"] == "text_only"
               for rule in rules)


def test_failed_same_pdf_reingest_rolls_back_previous_catalog_snapshot(tmp_path, monkeypatch):
    pdf = tmp_path / "atomic-reingest.pdf"
    _reportlab_form_pdf(
        pdf, label="T4 Statement of Remuneration Paid", field_name="employee.name",
        tooltip="Employee name",
    )

    database = tmp_path / "atomic.sqlite"
    first = ingest_unclassified_pdf(pdf, database, source_title="Original title")
    assert first["stage_run_id"] == 1

    def fail_after_raw_rows(_db, _sha256=None):
        raise RuntimeError("injected post-insert failure")

    backfill_pdf_rule_field_phrases = generic_intake._backfill_pdf_rule_field_phrases
    monkeypatch.setattr(generic_intake, "_backfill_pdf_rule_field_phrases", fail_after_raw_rows)
    with pytest.raises(RuntimeError, match="injected post-insert failure"):
        ingest_unclassified_pdf(pdf, database, source_title="Replacement title")

    with sqlite3.connect(database) as db:
        document = db.execute(
            "SELECT source_title,extractor_version FROM intake_documents WHERE sha256=?",
            (first["sha256"],),
        ).fetchone()
        assert document == ("Original title", generic_intake.INTAKE_EXTRACTOR_VERSION)
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM intake_pages WHERE sha256=?", (first["sha256"],)).fetchone() == (1,)
        assert db.execute("SELECT field_name FROM intake_controls WHERE sha256=?", (first["sha256"],)).fetchall() == [
            ("employee.name",),
        ]
        assert db.execute("SELECT count(*) FROM intake_field_candidates WHERE sha256=?", (first["sha256"],)).fetchone()[0] == 1
        run = db.execute(
            "SELECT stage_run_id,stage_name,stage_status,extractor_version,configuration_json,result_summary_json "
            "FROM intake_stage_results WHERE sha256=? ORDER BY stage_run_id LIMIT 1", (first["sha256"],),
        ).fetchone()
        assert run[:4] == (1, "generic_pdf_intake", "review_required", generic_intake.INTAKE_EXTRACTOR_VERSION)
        config, summary = json.loads(run[4]), json.loads(run[5])
        assert config["pdf_rule_extractor_version"] == generic_intake.PDF_RULE_EXTRACTOR_VERSION
        assert config["signature_policy_version"] == generic_intake.SIGNATURE_POLICY_VERSION
        assert config["ocr_policy"] == "native_text_plus_bilingual_sparse_page_ocr"
        assert config["tool_versions"] == generic_intake._intake_tool_versions()
        assert summary["page_count"] == 1 and summary["widget_count"] == 1
        runs = db.execute(
            "SELECT stage_run_id,stage_status,configuration_json,result_summary_json "
            "FROM intake_stage_results ORDER BY stage_run_id"
        ).fetchall()
        assert [(item[0], item[1]) for item in runs] == [(1, "review_required"), (2, "failed")]
        assert json.loads(runs[1][2])["tool_versions"] == generic_intake._intake_tool_versions()
        assert json.loads(runs[1][3]) == {
            "error_type": "RuntimeError", "message": "injected post-insert failure",
        }
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    report = intake_coverage_report(database)
    assert report["stage_runs"]["by_status"] == {"failed": 1, "review_required": 1}
    assert report["stage_runs"]["latest_by_document_status"] == {"failed": 1}
    failure = report["stage_runs"]["recent_failures"][0]
    assert failure["error_type"] == "RuntimeError"
    assert failure["message"] == "injected post-insert failure"
    assert report["stage_runs"]["omitted_failure_detail_count"] == 0

    monkeypatch.setattr(
        generic_intake, "_backfill_pdf_rule_field_phrases", backfill_pdf_rule_field_phrases,
    )
    recovered = ingest_unclassified_pdf(pdf, database, source_title="Recovered title")
    assert recovered["stage_run_id"] == 3
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT source_title FROM intake_documents WHERE sha256=?", (first["sha256"],),
        ).fetchone() == ("Recovered title",)
        assert db.execute(
            "SELECT stage_status FROM intake_stage_results WHERE sha256=? ORDER BY stage_run_id",
            (first["sha256"],),
        ).fetchall() == [("review_required",), ("failed",), ("review_required",)]
        assert db.execute(
            "SELECT count(*) FROM intake_pages WHERE sha256=?", (first["sha256"],),
        ).fetchone() == (1,)
        assert db.execute(
            "SELECT count(*) FROM intake_field_candidates WHERE sha256=?", (first["sha256"],),
        ).fetchone() == (1,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    recovered_report = intake_coverage_report(database)
    assert recovered_report["stage_runs"]["latest_by_document_status"] == {"review_required": 1}
    assert recovered_report["stage_runs"]["by_status"] == {"failed": 1, "review_required": 2}


def test_stage_result_schema_migrates_to_accept_failed_outcomes(tmp_path):
    pdf = tmp_path / "stage-migration.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with pdf.open("wb") as stream:
        writer.write(stream)
    database = tmp_path / "stage-migration.sqlite"
    first = ingest_unclassified_pdf(pdf, database)

    with sqlite3.connect(database) as db:
        db.executescript("""
            ALTER TABLE intake_stage_results RENAME TO intake_stage_results_old;
            CREATE TABLE intake_stage_results (
              stage_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
              sha256 TEXT NOT NULL REFERENCES intake_documents(sha256),
              stage_name TEXT NOT NULL CHECK(stage_name='generic_pdf_intake'),
              stage_status TEXT NOT NULL,
              extractor_version TEXT NOT NULL, configuration_json TEXT NOT NULL,
              result_summary_json TEXT NOT NULL,
              created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            INSERT INTO intake_stage_results SELECT * FROM intake_stage_results_old;
            DROP TABLE intake_stage_results_old;
        """)
        generic_intake._ensure_schema(db)
        db.execute(
            "INSERT INTO intake_stage_results(sha256,stage_name,stage_status,extractor_version,"
            "configuration_json,result_summary_json) VALUES(?,?,?,?,?,?)",
            (first["sha256"], "generic_pdf_intake", "failed", generic_intake.INTAKE_EXTRACTOR_VERSION,
             "{}", json.dumps({"error_type": "RuntimeError"})),
        )

    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT stage_run_id,stage_status FROM intake_stage_results ORDER BY stage_run_id"
        ).fetchall() == [(1, "review_required"), (2, "failed")]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_first_pdf_parse_failure_is_recorded_without_a_document_row(tmp_path):
    malformed = tmp_path / "malformed.pdf"
    malformed.write_bytes(b"%PDF-1.4\nnot a readable PDF")
    database = tmp_path / "first-failure.sqlite"

    with pytest.raises(PdfReadError):
        ingest_unclassified_pdf(malformed, database, source_form_id="TEST")

    with sqlite3.connect(database) as db:
        run = db.execute(
            "SELECT sha256,stage_status,configuration_json,result_summary_json FROM intake_stage_results"
        ).fetchone()
        assert run[0] == hashlib.sha256(malformed.read_bytes()).hexdigest()
        assert run[1] == "failed"
        assert json.loads(run[2])["source_form_id"] == "TEST"
        assert json.loads(run[3])["error_type"]
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone() == (0,)
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    report = intake_coverage_report(database)
    assert report["documents"]["count"] == 0
    assert report["stage_runs"]["by_status"] == {"failed": 1}
    assert report["stage_runs"]["latest_by_document_status"] == {"failed": 1}
    failure = report["stage_runs"]["recent_failures"][0]
    assert failure["input_sha256"] == hashlib.sha256(malformed.read_bytes()).hexdigest()
    assert failure["error_type"]
    assert failure["message"]
    with sqlite3.connect(database) as db:
        db.executemany(
            "INSERT INTO intake_stage_results(sha256,stage_name,stage_status,extractor_version,"
            "configuration_json,result_summary_json) VALUES(?,?,?,?,?,?)",
            [(run[0], "generic_pdf_intake", "failed", generic_intake.INTAKE_EXTRACTOR_VERSION,
              "{}", json.dumps({"error_type": "RuntimeError", "message": str(index)}))
             for index in range(52)],
        )
    bounded_report = intake_coverage_report(database)
    assert len(bounded_report["stage_runs"]["recent_failures"]) == 50
    assert bounded_report["stage_runs"]["omitted_failure_detail_count"] == 3


def test_pdf_rule_printed_references_are_persisted_and_backfilled(tmp_path):
    pdf = tmp_path / "rule-references.pdf"
    _reportlab_form_pdf(
        pdf, text_lines=(
            ("Enter amounts from lines 011 to 018 and put the total in box 02.", 48, 60),
            ("Si vous produisez ces montants des lignes 011 à 018, inscrivez le total à la case 02.", 48, 100),
        ),
    )

    database = tmp_path / "rule-references.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    described = describe_intake(database, sha256=intake["sha256"])
    rules = described["documents"][0]["pdf_rule_candidates"]
    assert len(rules) == 2
    by_language = {rule["language"]: rule for rule in rules}
    assert [
        (reference["kind_candidate"], reference["identifiers"], reference["relation_candidate"],
         reference["role_candidate"])
        for reference in by_language["en"]["printed_reference_candidates"]
    ] == [("line", ["011", "018"], "range", "source"),
          ("box", ["02"], "single", "destination")]
    assert [
        (reference["kind_candidate"], reference["identifiers"], reference["relation_candidate"],
         reference["role_candidate"])
        for reference in by_language["fr"]["printed_reference_candidates"]
    ] == [("line", ["011", "018"], "range", "source"),
          ("box", ["02"], "single", "destination")]
    assert all(
        reference["resolution_status"] == "unresolved"
        and reference["review_status"] == "review_required"
        for rule in rules for reference in rule["printed_reference_candidates"]
    )
    schema = json.loads((Path(__file__).parents[1] /
                         "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(described)

    # Simulate an existing catalog before the additive child-table migration.
    with sqlite3.connect(database) as db:
        db.execute("DROP TABLE intake_pdf_rule_references")
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_printed_references_v1",))
    migrated = describe_intake(database, sha256=intake["sha256"])
    assert migrated["documents"][0]["pdf_rule_candidates"] == rules
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_pdf_rule_references").fetchone()[0] == 4
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        db.execute("ALTER TABLE intake_pdf_rule_references DROP COLUMN role_method")
        db.execute("ALTER TABLE intake_pdf_rule_references DROP COLUMN role_candidate")
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_reference_roles_v1",))
    role_migrated = describe_intake(database, sha256=intake["sha256"])
    assert [
        reference["role_candidate"]
        for rule in role_migrated["documents"][0]["pdf_rule_candidates"]
        for reference in rule["printed_reference_candidates"]
    ] == ["source", "destination", "source", "destination"]

    from cra_forms.intake_coverage import intake_coverage_report
    coverage = intake_coverage_report(database)
    assert coverage["pdf_rule_references"] == {
        "count": 4, "by_kind": {"box": 2, "line": 2},
        "by_relation": {"range": 2, "single": 2},
        "by_role_candidate": {"destination": 2, "source": 2},
        "by_review_status": {"review_required": 4},
        "by_resolution_status": {"unresolved": 4},
    }
    assert coverage["pdf_rule_reference_matches"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_target_status": {},
    }
    assert coverage["pdf_rule_field_phrases"] == {
        "count": 0, "by_method": {}, "by_role_candidate": {}, "by_review_status": {},
    }
    assert coverage["pdf_rule_field_phrase_matches"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_target_status": {},
    }
    assert coverage["pdf_rule_source_destination_links"] == {
        "count": 0, "by_method": {}, "by_review_status": {}, "by_resolution_status": {},
    }
    coverage_schema = json.loads((Path(__file__).parents[1] /
        "cra_forms/schemas/generic-intake-coverage-report.schema.json").read_text())
    Draft202012Validator(coverage_schema).validate(coverage)


def test_pdf_directive_rule_joins_wrapped_bilingual_paragraphs(tmp_path):
    pdf = tmp_path / "wrapped-pdf-rules.pdf"
    # A nearby bullet starts a separate instruction and must not be absorbed.
    _reportlab_form_pdf(
        pdf, text_lines=(
            ("Enter the amount from your T4 slip", 48, 60),
            ("on line 10100 of your return.", 48, 74),
            ("Si vous produisez un revenu", 48, 112),
            ("inscrivez le montant à la ligne 15000.", 48, 126),
            ("Use this guide for more information.", 48, 180),
            ("- Keep your receipts.", 48, 194),
        ),
    )

    database = tmp_path / "wrapped-pdf-rules.sqlite"
    intake = ingest_unclassified_pdf(pdf, database)
    described = describe_intake(database, sha256=intake["sha256"])
    rules = described["documents"][0]["pdf_rule_candidates"]
    wrapped_en = next(rule for rule in rules if rule["language"] == "en")
    wrapped_fr = next(rule for rule in rules if rule["language"] == "fr")
    assert wrapped_en["text"] == (
        "Enter the amount from your T4 slip on line 10100 of your return."
    )
    assert wrapped_fr["text"] == (
        "Si vous produisez un revenu inscrivez le montant à la ligne 15000."
    )
    assert len(wrapped_en["source_spans"]) == 2
    assert len(wrapped_fr["source_spans"]) == 2
    keep_rule = next(rule for rule in rules if "Keep your receipts" in rule["text"])
    assert keep_rule["text"].lstrip("•·▪◦–—- ") == "Keep your receipts."
    assert keep_rule["kind_candidate"] == "form_instruction"
    assert len(keep_rule["source_spans"]) == 1
    for rule in (wrapped_en, wrapped_fr):
        spans = rule["source_spans"]
        assert rule["bbox"] == [
            min(span["bbox"][0] for span in spans),
            min(span["bbox"][1] for span in spans),
            max(span["bbox"][2] for span in spans),
            max(span["bbox"][3] for span in spans),
        ]
        assert rule["review_status"] == "review_required"
        assert rule["logic_status"] == "text_only"
    assert all("Keep your receipts" not in rule["text"] for rule in (wrapped_en, wrapped_fr))
    schema = json.loads((Path(__file__).parents[1] /
                         "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(described)


@pytest.mark.parametrize(
    ("form_id", "language", "edition", "expected_when", "expected_package", "target_line"),
    [
        ("T2SCH348", "en", "T2SCH348-CRA-t2sch348-fill-20",
         "Use this schedule", "To claim the Nova Scotia Digital Animation Tax Credit", "569"),
        ("T2SCH348", "fr", "T2SCH348-CRA-t2sch348-fill-20",
         "Utilisez cette annexe", "Pour demander le crédit d'impôt", "569"),
        ("T2SCH351", "en", "T2SCH351-CRA-t2sch351-fill-21",
         "Use this schedule", "To claim the Nova Scotia capital investment tax credit", "568"),
        ("T2SCH351", "fr", "T2SCH351-CRA-t2sch351-fill-21",
         "Utilisez cette annexe", "Pour demander le crédit d'impôt", "568"),
    ],
)
def test_generic_intake_extracts_bulleted_schedule_directions_bilingually(
    tmp_path, form_id, language, edition, expected_when, expected_package, target_line,
):
    root = Path(__file__).parents[1]
    pdf = root / "data/sources/t2-indexed" / form_id / language / f"{edition}.pdf"
    database = tmp_path / f"{form_id}-{language}-generic.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_form_id=form_id,
                                     source_language=language)
    described = describe_intake(database, sha256=intake["sha256"])
    schema = json.loads((root / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(described)
    rules = described["documents"][0]["pdf_rule_candidates"]
    cleaned_texts = [rule["text"].lstrip("•·▪◦–—- ") for rule in rules]
    assert len(rules) == 3
    when_rule = next(rule for rule in rules if rule["text"].lstrip("•·▪◦–—- ").startswith(expected_when))
    package_rule = next(rule for rule in rules if rule["text"].lstrip("•·▪◦–—- ").startswith(expected_package))
    transfer_rule = next(rule for rule in rules if f"line {target_line}" in rule["text"].casefold()
                         or f"ligne {target_line}" in rule["text"].casefold())
    assert expected_when in " ".join(cleaned_texts)
    assert expected_package in " ".join(cleaned_texts)
    assert when_rule["kind_candidate"] == "eligibility_condition"
    assert when_rule["language"] == package_rule["language"] == transfer_rule["language"] == language
    assert len(package_rule["source_spans"]) >= 2
    assert package_rule["bbox"] and len(package_rule["bbox"]) == 4
    destination_refs = [reference for reference in transfer_rule["printed_reference_candidates"]
                        if target_line in reference["identifiers"]]
    assert len(destination_refs) == 1
    assert destination_refs[0]["role_candidate"] == "destination"
    assert destination_refs[0]["resolution_status"] == "unresolved"


def test_pinned_bilingual_t2_directive_candidates_run_without_llm(tmp_path):
    source_root = Path(__file__).parents[1] / "data/sources/t2"
    database = tmp_path / "t2-written-rules.sqlite"
    result_schema = json.loads((Path(__file__).parents[1] /
                                "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    expected_phrases = {
        "en": "Enter amount from line 430",
        "fr": "Inscrivez le montant de la ligne 430",
    }
    english_sha256 = None
    english_amount_rule_id = None
    for language, filename in (("en", "t2-fill-26e.pdf"), ("fr", "t2-fill-26f.pdf")):
        pdf = source_root / filename
        intake = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
             "--database", str(database), "--form-id", "T2", "--language", language],
            cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
            env={key: value for key, value in os.environ.items()
                 if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}},
        )
        first = json.loads(intake.stdout)
        described_cli = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", first["sha256"]],
            cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
        )
        described = json.loads(described_cli.stdout)
        Draft202012Validator(result_schema).validate(described)
        rules = described["documents"][0]["pdf_rule_candidates"]
        assert len(rules) >= 30
        assert {item["language"] for item in rules} == {language}
        assert any(expected_phrases[language] in item["text"] for item in rules)
        assert all(len(item["text"].split()) >= 3 for item in rules)
        assert all(item["evidence_extraction_methods"] == ["embedded_text"] for item in rules)
        merged_prefix = "If yes, complete lines 011 to 018." if language == "en" else (
            "Si oui, remplissez les lignes 011 à 018."
        )
        merged_rule = next(item for item in rules if item["text"] == merged_prefix)
        assert len(merged_rule["source_spans"]) == 3
        assert all(reference["role_candidate"] == "unspecified"
                   for reference in merged_rule["printed_reference_candidates"])
        line_reference = next(
            reference for rule in rules for reference in rule["printed_reference_candidates"]
            if "430" in reference["identifiers"]
        )
        assert line_reference["kind_candidate"] == "line"
        assert line_reference["role_candidate"] == "source"
        assert line_reference["resolution_status"] == "unresolved"
        assert {
            (match["field_candidate_id"], match["source_ref"], match["target_status"])
            for match in line_reference["same_document_field_match_candidates"]
        } == {
            ("xfa:00213", "form1.Page4.Small_bus_deduct_sub.Amount_430", "unresolved"),
            ("xfa:00316", "form1.Page8.Part1_tax_sub.Amount_L", "unresolved"),
        }
        amount_rule = next(
            rule for rule in rules
            if any(phrase["normalized_phrase"] == "amountl"
                   for phrase in rule["field_phrase_candidates"])
        )
        amount_phrase = next(
            phrase for phrase in amount_rule["field_phrase_candidates"]
            if phrase["normalized_phrase"] == "amountl"
        )
        assert amount_phrase["phrase_text"].casefold() == (
            "amount l" if language == "en" else "montant l"
        )
        assert amount_phrase["page_index_hint"] == 7
        assert amount_phrase["role_candidate"] == "destination"
        assert [
            (match["field_candidate_id"], match["source_ref"], match["target_status"])
            for match in amount_phrase["field_match_candidates"]
        ] == [("xfa:00316", "form1.Page8.Part1_tax_sub.Amount_L", "unresolved")]
        assert amount_phrase["review_status"] == "review_required"
        assert all(match["review_status"] == "review_required"
                   for match in amount_phrase["field_match_candidates"])
        if language == "en":
            english_sha256 = first["sha256"]
            english_amount_rule_id = amount_rule["candidate_id"]
        assert len(amount_rule["field_relation_candidates"]) == 1
        relation = amount_rule["field_relation_candidates"][0]
        assert relation["source_mention_text"] == (
            "line 430" if language == "en" else "ligne 430"
        )
        assert relation["source_field_candidate_ids"] == ["xfa:00213", "xfa:00316"]
        assert relation["destination_phrase_text"].casefold() == (
            "amount l" if language == "en" else "montant l"
        )
        assert relation["destination_field_candidate_ids"] == ["xfa:00316"]
        assert relation["relation_candidate"] == "source_to_destination"
        assert relation["review_status"] == "review_required"
        assert relation["resolution_status"] == "unresolved"
    from cra_forms.intake_coverage import intake_coverage_report
    coverage = intake_coverage_report(database)
    assert coverage["pdf_rule_candidates"]["count"] >= 60
    assert coverage["pdf_rule_candidates"]["by_language"]["en"] >= 30
    assert coverage["pdf_rule_candidates"]["by_language"]["fr"] >= 30
    assert sum(coverage["pdf_rule_candidates"]["by_language"].values()) == coverage["pdf_rule_candidates"]["count"]
    assert coverage["pdf_rule_candidates"]["by_review_status"] == {"review_required": coverage["pdf_rule_candidates"]["count"]}
    assert coverage["pdf_rule_candidates"]["by_logic_status"] == {"text_only": coverage["pdf_rule_candidates"]["count"]}
    french_line_430 = next(
        reference for rule in rules for reference in rule["printed_reference_candidates"]
        if "430" in reference["identifiers"]
    )
    expected_matches = {
        (match["field_candidate_id"], match["source_ref"])
        for match in french_line_430["same_document_field_match_candidates"]
    }
    assert len(expected_matches) == 2
    phrase_coverage = intake_coverage_report(database)
    assert phrase_coverage["pdf_rule_field_phrases"] == {
        "count": 10,
        "by_method": {"generic-pdf-rule-amount-letter-phrase-v1": 10},
        "by_role_candidate": {"destination": 10},
        "by_review_status": {"review_required": 10},
    }
    assert phrase_coverage["pdf_rule_field_phrase_matches"] == {
        "count": 3,
        "by_method": {"same_document_exact_amount_letter_path_leaf_and_page_hint_v1": 3},
        "by_review_status": {"review_required": 3},
        "by_target_status": {"unresolved": 3},
    }
    assert phrase_coverage["pdf_rule_source_destination_links"] == {
        "count": 2,
        "by_method": {"same_rule_directional_mention_cues_v1": 2},
        "by_review_status": {"review_required": 2},
        "by_resolution_status": {"unresolved": 2},
    }
    # Without a printed page hint, retain every exact Amount_L path match.
    assert english_sha256 and english_amount_rule_id
    with sqlite3.connect(database) as db:
        db.execute("DELETE FROM intake_pdf_rule_source_destination_links "
                   "WHERE sha256=? AND rule_candidate_id=?",
                   (english_sha256, english_amount_rule_id))
        db.execute("DELETE FROM intake_pdf_rule_field_phrase_matches "
                   "WHERE sha256=? AND rule_candidate_id=?",
                   (english_sha256, english_amount_rule_id))
        db.execute("DELETE FROM intake_pdf_rule_field_phrases "
                   "WHERE sha256=? AND rule_candidate_id=?",
                   (english_sha256, english_amount_rule_id))
        db.execute("UPDATE intake_pdf_rule_candidates SET text='Enter amount L.' "
                   "WHERE sha256=? AND candidate_id=?",
                   (english_sha256, english_amount_rule_id))
        generic_intake._backfill_pdf_rule_field_phrases(db, english_sha256)
    no_page_description = describe_intake(database, sha256=english_sha256)
    no_page_rule = next(
        rule for rule in no_page_description["documents"][0]["pdf_rule_candidates"]
        if rule["candidate_id"] == english_amount_rule_id
    )
    no_page_phrase = no_page_rule["field_phrase_candidates"][0]
    assert no_page_phrase["page_index_hint"] is None
    assert [match["field_candidate_id"] for match in no_page_phrase["field_match_candidates"]] == [
        "xfa:00244", "xfa:00268", "xfa:00316",
    ]
    assert all(match["target_status"] == "unresolved"
               for match in no_page_phrase["field_match_candidates"])
    with sqlite3.connect(database) as db:
        db.execute("DROP TABLE intake_pdf_rule_reference_matches")
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_reference_field_matches_v1",))
        db.execute("DROP TABLE intake_pdf_rule_field_phrase_matches")
        db.execute("DROP TABLE intake_pdf_rule_source_destination_links")
        db.execute("DROP TABLE intake_pdf_rule_field_phrases")
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_amount_letter_field_phrases_v1",))
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_field_phrase_roles_v1",))
        db.execute("DELETE FROM intake_schema_migrations WHERE migration_id=?",
                   ("pdf_rule_source_destination_links_v1",))
    migrated = describe_intake(database, sha256=first["sha256"])
    migrated_line_430 = next(
        reference
        for rule in migrated["documents"][0]["pdf_rule_candidates"]
        for reference in rule["printed_reference_candidates"]
        if "430" in reference["identifiers"]
    )
    assert {
        (match["field_candidate_id"], match["source_ref"])
        for match in migrated_line_430["same_document_field_match_candidates"]
    } == expected_matches
    migrated_phrase = next(
        phrase for rule in migrated["documents"][0]["pdf_rule_candidates"]
        for phrase in rule["field_phrase_candidates"]
        if phrase["normalized_phrase"] == "amountl"
    )
    assert [match["source_ref"] for match in migrated_phrase["field_match_candidates"]] == [
        "form1.Page8.Part1_tax_sub.Amount_L",
    ]
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_generic_intake_migrates_proposal_table_for_unprinted_field_keys(tmp_path):
    database = tmp_path / "old-proposal-schema.sqlite"
    with sqlite3.connect(database) as db:
        db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE intake_semantic_proposal_sets (
              proposal_set_id TEXT PRIMARY KEY
            );
            CREATE TABLE intake_semantic_proposals (
              proposal_set_id TEXT NOT NULL REFERENCES intake_semantic_proposal_sets(proposal_set_id),
              field_id_candidate TEXT NOT NULL,
              identifier_kind_candidate TEXT NOT NULL,
              printed_identifier TEXT NOT NULL,
              occurrence_candidate INTEGER NOT NULL,
              value_type_candidate TEXT NOT NULL,
              review_status TEXT NOT NULL,
              PRIMARY KEY(proposal_set_id,field_id_candidate)
            );
            INSERT INTO intake_semantic_proposal_sets VALUES ('old-set');
            INSERT INTO intake_semantic_proposals VALUES
              ('old-set','T2:line:101:0:decimal','line','101',0,'decimal','review_required');
        """)
        generic_intake._ensure_schema(db)
        columns = {row[1]: row for row in db.execute(
            "PRAGMA table_info(intake_semantic_proposals)"
        )}
        assert columns["printed_identifier"][3] == 0
        assert "field_key_candidate" in columns
        assert db.execute(
            "SELECT printed_identifier,field_key_candidate FROM intake_semantic_proposals"
        ).fetchone() == ("101", None)
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_reingest_invalidates_rows_that_reference_raw_candidates(tmp_path):
    pdf = tmp_path / "derived-intake.pdf"
    _reportlab_form_pdf(
        pdf, text_lines=(
            ("Enter the amount on line 101 of your return.", 48, 60),
            ("Inscrivez le montant à la ligne 15000 de votre déclaration.", 48, 100),
        ),
    )

    database = tmp_path / "derived-intake.sqlite"
    intake = ingest_unclassified_pdf(pdf, database, source_language="en")
    digest = intake["sha256"]
    with sqlite3.connect(database) as db:
        rule_ids = {
            language: db.execute(
                "SELECT candidate_id FROM intake_pdf_rule_candidates "
                "WHERE sha256=? AND language=? LIMIT 1", (digest, language),
            ).fetchone()[0]
            for language in ("en", "fr")
        }
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_pairs_v2 VALUES(?,?,?,?,?,?,?,?)",
            (digest, digest, rule_ids["en"], rule_ids["fr"], "[]",
             "exact_reference_signature_v2", "review_required", "text_only"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_pairs VALUES(?,?,?,?,?,?,?,?)",
            (digest, digest, rule_ids["en"], rule_ids["fr"], "[]",
             "exact_reference_signature_v1", "review_required", "text_only"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_pdf_rule_reviews("
            "review_id,english_sha256,french_sha256,english_candidate_id,french_candidate_id,"
            "decision,reviewer_id,rationale,decision_sha256,logic_status,applicable_to_ingest) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            ("review-1", digest, digest, rule_ids["en"], rule_ids["fr"],
             "confirmed_equivalent", "tester", "synthetic regression", "a" * 64,
             "text_only", 0),
        )

        db.execute(
            "INSERT INTO intake_field_candidates(sha256,candidate_id,source_kind,source_index,"
            "source_ref,semantic_key_candidate,occurrence_candidate,value_type_candidate,"
            "value_type_method,pdf_binding_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (digest, "xfa:test", "xfa", 0, "form1.Page1.Name", "name", 0,
             "text", "test_fixture", "xfa_template_path"),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposal_sets(proposal_set_id,form_id,edition_id,"
            "english_sha256,french_sha256,review_required,semantic_mapping_created,"
            "applicable_to_ingest,proposal_json_sha256) VALUES(?,?,?,?,?,?,?,?,?)",
            ("proposal-1", "TEST", "TEST-1", digest, digest, 1, 0, 0, "b" * 64),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposals VALUES(?,?,?,?,?,?,?,?)",
            ("proposal-1", "TEST:field:name:0:text", "field_key", None,
             "name", 0, "text", "review_required"),
        )
        db.execute(
            "INSERT INTO intake_semantic_proposal_localizations VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("proposal-1", "TEST:field:name:0:text", "en", digest, "xfa:test",
             "Name", "Enter a name", "[]", "{}", "review_required"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_xfa_pair_runs VALUES(?,?,?,?,?,?,?,?)",
            ("pair-run-1", "TEST", digest, digest, "test_pairing_v1", 1, "c" * 64,
             "2026-01-01T00:00:00Z"),
        )
        db.execute(
            "INSERT INTO intake_bilingual_xfa_pairs VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            ("pair-run-1", 0, "name", "unique_xfa_path_match_requires_review",
             "same_path", digest, "xfa:test", digest, "xfa:test",
             "review_required", 0, "{}"),
        )
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []

    repeated = ingest_unclassified_pdf(pdf, database, source_language="en")
    assert repeated["sha256"] == digest
    with sqlite3.connect(database) as db:
        for table in (
            "intake_bilingual_pdf_rule_reviews",
            "intake_bilingual_pdf_rule_pairs_v2",
            "intake_bilingual_pdf_rule_pairs",
            "intake_semantic_proposal_localizations",
            "intake_semantic_proposals",
            "intake_semantic_proposal_sets",
            "intake_bilingual_xfa_pair_runs",
            "intake_bilingual_xfa_pairs",
        ):
            assert db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_generic_intake_migrates_signature_metadata_columns(tmp_path):
    database = tmp_path / "old-intake-schema.sqlite"
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE intake_documents(sha256 TEXT PRIMARY KEY)")
        generic_intake._ensure_schema(db)
        columns = {row[1] for row in db.execute("PRAGMA table_info(intake_documents)")}
        assert {"signature_status", "signature_evidence_json"} <= columns
        db.execute("INSERT INTO intake_documents(sha256) VALUES('legacy')")
        assert db.execute(
            "SELECT signature_status,signature_evidence_json FROM intake_documents WHERE sha256='legacy'"
        ).fetchone() == ("not_assessed", "[]")


def test_generic_intake_persists_reader_extensions_signature_state(tmp_path):
    pdf = Path(__file__).parents[1] / "data/sources/t2/t2-fill-26e.pdf"
    database = tmp_path / "t2-intake.sqlite"
    result = ingest_unclassified_pdf(pdf, database, source_form_id="T2", source_language="en")
    ingest_schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    )
    Draft202012Validator(ingest_schema).validate(result)
    assert result["signature_status"] == "reader_extensions_signature"
    assert result["signature_evidence"] == ["catalog /Perms/UR3"]
    description = describe_intake(database, sha256=result["sha256"])
    describe_schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator(describe_schema).validate(description)
    document = description["documents"][0]
    assert document["pdf"]["signature_status"] == "reader_extensions_signature"
    assert document["pdf"]["signature_evidence"] == ["catalog /Perms/UR3"]
    coverage = intake_coverage_report(database)
    assert coverage["documents"]["signature_status_counts"] == {
        "reader_extensions_signature": 1,
    }
    assert coverage["document_coverage"][0]["signature_status"] == "reader_extensions_signature"
    assert coverage["document_coverage"][0]["signature_evidence"] == ["catalog /Perms/UR3"]
    assert coverage["document_coverage"][0]["signature_assessment_current"] is True


@pytest.mark.parametrize(
    ("language", "suffix", "description_fragment"),
    [
        ("en", "e", "First 9 digits of the business number"),
        ("fr", "f", "9 premiers chiffres du numéro d'entreprise"),
    ],
)
def test_real_bilingual_t2_manifest_free_cli_intake_exposes_review_candidates(
    tmp_path, language, suffix, description_fragment,
):
    repo = Path(__file__).parents[1]
    pdf = repo / f"data/sources/t2/t2-fill-26{suffix}.pdf"
    database = tmp_path / f"t2-{language}-intake.sqlite"
    environment = {
        key: value for key, value in os.environ.items()
        if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}
    }
    completed = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf",
            "--pdf", str(pdf), "--database", str(database),
            "--form-id", "T2", "--language", language,
            "--include-static-layout",
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    intake = json.loads(completed.stdout)
    ingest_schema = json.loads(
        (repo / "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text()
    )
    Draft202012Validator(ingest_schema).validate(intake)

    described = describe_intake(database, sha256=intake["sha256"])
    describe_schema = json.loads(
        (repo / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator(describe_schema).validate(described)
    document = described["documents"][0]
    line_001 = next(
        candidate for candidate in document["field_candidates"]
        if candidate["printed_identifier"] == "001"
    )
    rule_fragment = "complete lines 011 to 018" if language == "en" else "remplissez les lignes 011 à 018"
    line_range_rule = next(
        rule for rule in document["pdf_rule_candidates"]
        if rule_fragment in rule["text"]
    )
    static = document["static_layout"]
    static_candidates = [
        candidate
        for page in static["pages"]
        for candidate in page["candidates"]
    ]

    assert intake["detected_form_id"] == "T2"
    assert intake["detected_language"] == language
    assert intake["intake_status"] == "review_required"
    assert intake["static_layout"]["candidate_count"] > 0
    assert line_001["localization"]["language"] == language
    assert description_fragment in line_001["localization"]["description_candidate"]
    assert line_range_rule["language"] == language
    assert line_range_rule["kind_candidate"] == "eligibility_condition"
    assert line_range_rule["review_status"] == "review_required"
    assert line_range_rule["logic_status"] == "text_only"
    assert len(line_range_rule["bbox"]) == 4
    assert line_range_rule["source_spans"]
    reference = line_range_rule["printed_reference_candidates"][0]
    assert reference["identifiers"] == ["011", "018"]
    assert reference["relation_candidate"] == "range"
    assert reference["resolution_status"] == "unresolved"
    assert reference["review_status"] == "review_required"
    assert [match["description_candidate"] for match in reference[
        "same_document_field_match_candidates"
    ]] == (
        ["Line 011. Address of head office.",
         "Line 018. Postal code, 6 characters or ZIP code, 5 digits."]
        if language == "en" else
        ["Ligne 011. Adresse du siège social.",
         "Ligne 018. Code postal, 6 caractères ou code ZIP, 5 chiffres."]
    )
    assert all(match["target_status"] == "unresolved"
               and match["review_status"] == "review_required"
               for match in reference["same_document_field_match_candidates"])
    widget = line_001["widget_candidates"][0]
    assert len(widget["display_bbox"]) == 4
    assert widget["display_bbox_coordinate_space"] == "crop_relative_top_left_rotated_pdf_points"
    assert static_candidates
    assert all(candidate["review_status"] == "review_required" for candidate in static_candidates)
    assert all(candidate["writable"] is False for candidate in static_candidates)

    runtime_schema = json.loads(
        (repo / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
    )
    candidate_id = line_001["candidate_id"]
    blank = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read-intake",
            "--pdf", str(pdf), "--database", str(database),
            "--template-sha256", intake["sha256"], "--field", candidate_id,
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    blank_result = json.loads(blank.stdout)
    Draft202012Validator(runtime_schema).validate(blank_result)
    assert blank_result["fields"][0]["value_status"] == "blank"

    value = "012345678"
    request = tmp_path / f"t2-{language}-business-number.json"
    request.write_text(json.dumps({
        "schema_version": "1",
        "template_sha256": intake["sha256"],
        "values": {candidate_id: value},
    }), encoding="utf-8")
    output = tmp_path / f"t2-{language}-filled.pdf"
    filled = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "fill-intake",
            "--pdf", str(pdf), "--database", str(database),
            "--request", str(request), "--output", str(output),
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    fill_result = json.loads(filled.stdout)
    Draft202012Validator(runtime_schema).validate(fill_result)
    assert fill_result["written"][0]["printed_identifier_candidate"] == "001"
    assert fill_result["written"][0]["native_pdf_field_readback"] == value

    readback = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read-intake",
            "--pdf", str(output), "--database", str(database),
            "--template-sha256", intake["sha256"], "--field", candidate_id,
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    readback_result = json.loads(readback.stdout)
    Draft202012Validator(runtime_schema).validate(readback_result)
    assert readback_result["fields"][0]["value"] == value

    # Treat the populated PDF as a new input, independent of the blank
    # template's catalog, then extract the same printed line from its new hash.
    filled_database = tmp_path / f"t2-{language}-filled-intake.sqlite"
    filled_intake = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "intake-pdf",
            "--pdf", str(output), "--database", str(filled_database),
            "--form-id", "T2", "--language", language,
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    filled_intake_result = json.loads(filled_intake.stdout)
    Draft202012Validator(ingest_schema).validate(filled_intake_result)
    filled_description = describe_intake(
        filled_database, sha256=filled_intake_result["sha256"],
    )
    Draft202012Validator(describe_schema).validate(filled_description)
    extracted_line_001 = next(
        candidate
        for candidate in filled_description["documents"][0]["field_candidates"]
        if candidate["printed_identifier"] == "001"
    )
    extracted = subprocess.run(
        [
            sys.executable, "-m", "cra_forms", "read-intake",
            "--pdf", str(output), "--database", str(filled_database),
            "--template-sha256", filled_intake_result["sha256"],
            "--field", extracted_line_001["candidate_id"],
        ],
        cwd=repo, env=environment, check=True, capture_output=True, text=True,
    )
    extracted_result = json.loads(extracted.stdout)
    Draft202012Validator(runtime_schema).validate(extracted_result)
    assert extracted_result["fields"][0]["printed_identifier_candidate"] == "001"
    assert extracted_result["fields"][0]["value"] == value


def test_local_pdf_can_be_queried_by_supplied_identity_without_source_url(tmp_path):
    pdf = tmp_path / "local-t4.pdf"
    _reportlab_form_pdf(
        pdf, title="T4 Statement of Remuneration Paid", label="Employee name",
        field_name="employee.name", tooltip="Employee name",
    )

    database = tmp_path / "local-intake.sqlite"
    result = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title="T4 Statement",
        source_language="en",
    )
    described = describe_intake(database, form_id="T4", language="en")

    assert len(described["documents"]) == 1
    document = described["documents"][0]
    assert document["sha256"] == result["sha256"]
    assert document["identity"]["source_form_id"] == "T4"
    assert document["identity"]["source_title"] == "T4 Statement"
    assert document["identity"]["source_language"] == "en"
    assert document["sources"] == []
    assert len(document["field_candidates"]) == 1
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(described)


def test_language_guess_preserves_bilingual_t4_and_replay_updates_metadata(tmp_path):
    pdf = Path(__file__).parents[1] / "data/sources/t4/t4-fill-25e.pdf"
    text = "\n".join(page.text for page in read_pdf_geometry(pdf.read_bytes()))
    assert generic_intake._detect_language("Canada Revenue Agency. Social Insurance Number.") == "en"
    assert generic_intake._detect_language(
        "Agence du revenu du Canada. Numéro d’assurance sociale. Nom de famille."
    ) == "fr"
    assert generic_intake._detect_language(text) == "bilingual"
    sources = Path(__file__).parents[1] / "data/sources"
    for suffix, expected in (("e", "en"), ("f", "fr")):
        schedule = sources / "t2-schedules" / f"t2sch97-fill-21{suffix}.pdf"
        schedule_text = "\n".join(page.text for page in read_pdf_geometry(schedule.read_bytes()))
        assert generic_intake._detect_language(schedule_text) == expected
    # Availability notices and citations of foreign-language titles are not
    # reliable evidence that the PDF itself is in that language.
    assert generic_intake._detect_language(
        "Corporation income tax schedule. Ce formulaire est disponible en français. "
        "Attach Form NR303, Declaration of eligibility for benefits."
    ) == "en"

    database = tmp_path / "bilingual-t4.sqlite"
    first = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title="T4 Statement",
        source_language="en",
    )
    with sqlite3.connect(database) as db:
        db.execute("UPDATE intake_documents SET detected_language='fr' WHERE sha256=?", (first["sha256"],))
    replay = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title="T4 Statement",
        source_language="en",
    )

    assert first["detected_language"] == replay["detected_language"] == "bilingual"
    assert generic_intake.INTAKE_EXTRACTOR_VERSION == "51"
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT detected_language,source_language,extractor_version FROM intake_documents WHERE sha256=?",
            (first["sha256"],),
        ).fetchone() == ("bilingual", "en", generic_intake.INTAKE_EXTRACTOR_VERSION)
        assert db.execute(
            "SELECT DISTINCT language FROM intake_field_localizations WHERE sha256=?",
            (first["sha256"],),
        ).fetchall() == [("en",)]


def test_wrong_source_language_does_not_override_clear_french_field_evidence(tmp_path):
    pdf = tmp_path / "french-form-mistagged-english.pdf"
    _reportlab_form_pdf(
        pdf,
        text_lines=((
            "Agence du revenu du Canada. Numéro d’assurance sociale. Nom de famille.", 48, 48,
        ),),
        field_name="social_insurance_number", tooltip="Numéro d’assurance sociale",
    )

    database = tmp_path / "mistagged-language.sqlite"
    result = ingest_unclassified_pdf(pdf, database, source_language="en")
    described = describe_intake(database, sha256=result["sha256"])
    document = described["documents"][0]
    candidate = document["field_candidates"][0]

    assert result["source_language"] == "en"
    assert result["detected_language"] == "fr"
    assert document["identity"]["source_language"] == "en"
    assert document["identity"]["detected_language_candidate"] == "fr"
    assert candidate["localization"]["language"] == "fr"
    assert candidate["localization"]["localization_language_method"] == "candidate_label_language_cues_v2"


def test_real_t2_schedule97_rule_paragraph_keeps_wrapped_continuation(tmp_path):
    source = Path(__file__).parents[1] / "data/sources/t2-schedules/t2sch97-fill-21e.pdf"
    database = tmp_path / "t2sch97-rules.sqlite"
    intake = ingest_unclassified_pdf(source, database, source_form_id="T2SCH97", source_language="en")
    described = describe_intake(database, sha256=intake["sha256"])
    rules = described["documents"][0]["pdf_rule_candidates"]
    rule = next(candidate for candidate in rules if candidate["text"].startswith("If both rental income"))

    assert rule["text"] == (
        "If both rental income and disposition of a taxable Canadian property have to be reported "
        "during the tax year, file a separate tax return under section 116 for capital gains. "
        "Tick box 02 for the separate return."
    )
    assert rule["language"] == "en"
    assert rule["extraction_method"] == generic_intake.PDF_RULE_EXTRACTOR_VERSION
    assert [span["text"] for span in rule["source_spans"]] == [
        "If both rental income and disposition of a taxable Canadian property have to be reported during the tax year, file a",
        "separate", "tax",
        "return under section 116 for capital gains. Tick box 02 for the separate return.",
    ]
    assert max(abs(actual - expected) for actual, expected in zip(
        rule["bbox"], [78.0009994506836, 621.2200317382812,
                       529.3529052734375, 641.2120361328125],
    )) < 3.0
    assert rule["review_status"] == "review_required"
    assert rule["logic_status"] == "text_only"


def test_real_t2_schedule97_bilingual_box_selection_rules_are_retained(tmp_path):
    source = Path(__file__).parents[1] / "data/sources/t2-schedules"
    database = tmp_path / "t2sch97-bilingual-rules.sqlite"
    fixtures = {
        "en": ("e", "treaty-protected property", "rather than box 02", "box", [["01"], ["02"]]),
        "fr": ("f", "bien protégé par traité", "au lieu de la case 02", "case",
               [["01"], ["02"], ["07"], ["02"]]),
    }
    for language, (suffix, source_phrase, destination_phrase, box_word, identifiers) in fixtures.items():
        pdf = source / f"t2sch97-fill-21{suffix}.pdf"
        intake = ingest_unclassified_pdf(
            pdf, database, source_form_id="T2SCH97", source_language=language,
        )
        document = describe_intake(database, sha256=intake["sha256"])["documents"][0]
        option_candidates = [candidate for candidate in document["field_candidates"]
                             if candidate["localization"]
                             and candidate["localization"]["description_candidate"]
                             and candidate["localization"]["description_candidate"].startswith(
                                 ("Line 300. Box " if language == "en" else "Ligne 300. Case ")
                             )]
        expected_options = ["01", "02", "03", "04", "06", "07", "08", "09", "10", "11", "12"]
        assert len(option_candidates) == len(expected_options)
        assert [candidate["printed_option_identifier_candidate"] for candidate in
                sorted(option_candidates, key=lambda candidate:
                       candidate["printed_option_identifier_candidate"])] == expected_options
        assert all(candidate["printed_identifier"] == "300"
                   and candidate["identifier_kind"] == "line"
                   for candidate in option_candidates)
        runtime_read = read_intake_xfa_fields(
            pdf, database, intake["sha256"],
            [candidate["candidate_id"] for candidate in option_candidates],
        )
        runtime_schema = json.loads(
            (Path(__file__).parents[1] /
             "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
        )
        Draft202012Validator(runtime_schema).validate(runtime_read)
        runtime_options = {field["printed_option_identifier_candidate"]
                           for field in runtime_read["fields"]}
        assert runtime_options == set(expected_options)
        assert all(field["printed_identifier_candidate"] == "300"
                   and field["identifier_kind_candidate"] == "line"
                   for field in runtime_read["fields"])
        candidates = [rule for rule in document["pdf_rule_candidates"]
                      if source_phrase in rule["text"] and destination_phrase in rule["text"]]
        assert len(candidates) == 1
        rule = candidates[0]
        assert rule["language"] == language
        assert [reference["identifiers"] for reference in
                rule["printed_reference_candidates"]] == identifiers
        assert [reference["kind_candidate"] for reference in
                rule["printed_reference_candidates"]] == ["box"] * len(identifiers)
        assert [reference["mention_text"].split()[0].casefold() for reference in
                rule["printed_reference_candidates"]] == [box_word] * len(identifiers)
        for reference, (identifier,) in zip(
            rule["printed_reference_candidates"], identifiers, strict=True,
        ):
            matching_options = reference["same_document_field_match_candidates"]
            assert len(matching_options) == 1
            assert all(item["match_method"] == "same_document_exact_checkbox_option_label_v1"
                       for item in matching_options)
            assert all(item["target_status"] == "unresolved"
                       and item["review_status"] == "review_required"
                       for item in matching_options)
            assert matching_options[0]["identifier"] == identifier
            assert matching_options[0]["value_type_candidate"] == "boolean"
            assert f"{box_word.title()} {identifier}" in matching_options[0]["description_candidate"]
        assert rule["review_status"] == "review_required"
        assert rule["logic_status"] == "text_only"
        assert rule["source_spans"]
        assert rule["bbox"] == [
            min(span["bbox"][0] for span in rule["source_spans"]),
            min(span["bbox"][1] for span in rule["source_spans"]),
            max(span["bbox"][2] for span in rule["source_spans"]),
            max(span["bbox"][3] for span in rule["source_spans"]),
        ]


def test_real_t1_schedule3_option_numbers_are_separate_from_line_identifiers(tmp_path):
    source_dir = Path(__file__).parents[1] / "data/sources/t1-ontario"
    for language, suffix in (("en", "e"), ("fr", "f")):
        source = source_dir / f"5000-s3-fill-25{suffix}.pdf"
        database = tmp_path / f"t1-s3-options-{language}.sqlite"
        intake = ingest_unclassified_pdf(
            source, database, source_form_id="5000-S3", source_language=language,
        )
        document = describe_intake(database, sha256=intake["sha256"])["documents"][0]
        # This XFA group uses the same field-index range in both PDFs. Its
        # first control carries the question text; the rest say Option 2–9.
        options = [candidate for candidate in document["field_candidates"]
                   if candidate["candidate_id"] in {
                       f"xfa:{field_index:05d}" for field_index in range(4, 13)
                   }]

        assert len(options) == 9
        assert {candidate["printed_option_identifier_candidate"] for candidate in options} == {
            str(number) for number in range(1, 10)
        }
        assert all(candidate["printed_identifier"] == candidate["printed_option_identifier_candidate"]
                   and candidate["identifier_kind"] == "option"
                   and candidate["value_type_candidate"] == "boolean"
                   and candidate["localization"]["language"] == language
                   for candidate in options)

        # Line 17905 is represented in XFA as Option1/Option2 while the PDF
        # exposes one radio parent with two widget kids. Intake may attach each
        # option to its precise widget geometry only when the native /Opt and
        # widget order prove the correspondence. The dataset remains unmapped;
        # the runtime uses the independently verified native radio group.
        line_17905 = [candidate for candidate in document["field_candidates"]
                      if candidate["source_ref"].endswith(
                          "Line17905.RadioButtonGroup.Option1"
                      ) or candidate["source_ref"].endswith(
                          "Line17905.RadioButtonGroup.Option2"
                      )]
        assert len(line_17905) == 2
        assert {candidate["source_ref"].rsplit(".", 1)[-1] for candidate in line_17905} == {
            "Option1", "Option2",
        }
        assert all(candidate["dataset_status"] == "unmapped"
                   and candidate["pdf_binding_status"] == "unique_widget_path_candidate"
                   and len(candidate["widget_candidates"]) == 1
                   and candidate["widget_candidates"][0]["display_bbox"]
                   for candidate in line_17905)
        assert len({candidate["widget_candidates"][0]["control_index"]
                    for candidate in line_17905}) == 2
        assert len({candidate["widget_candidates"][0]["display_bbox"][0]
                    for candidate in line_17905}) == 2

        radio_read = read_intake_xfa_fields(
            source, database, intake["sha256"],
            [candidate["candidate_id"] for candidate in line_17905],
        )
        runtime_schema = json.loads(
            (Path(__file__).parents[1]
             / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
        )
        validate_contract(runtime_schema, radio_read)
        assert radio_read["status"] == "complete"
        assert {field["source_ref"].rsplit(".", 1)[-1]:
                (field["value"], field["value_status"], field["binding_status_candidate"])
                for field in radio_read["fields"]} == {
                    "Option1": (None, "blank", "native_radio_option_candidate"),
                    "Option2": (None, "blank", "native_radio_option_candidate"),
                }
        radio_by_option = {
            candidate["source_ref"].rsplit(".", 1)[-1]: candidate for candidate in line_17905
        }
        radio_native_name = line_17905[0]["native_pdf_field_candidates"][0]
        for option_name, option_index in (("Option1", 0), ("Option2", 1)):
            for selected, value in ((True, "true"), (False, "false")):
                output = tmp_path / f"line17905-{language}-{option_name}-{value}.pdf"
                filled = fill_intake_xfa_fields(
                    source, database, intake["sha256"],
                    {radio_by_option[option_name]["candidate_id"]: value}, output,
                )
                assert filled["status"] == "complete"
                assert filled["written"][0]["readback_value"] == value
                expected_selected = option_index if selected else 1 - option_index
                pdf_fields = PdfReader(output, strict=True).get_fields()
                native = pdf_fields[radio_native_name]
                kids = native.indirect_reference.get_object()["/Kids"]
                on_states = [next(str(state) for state in
                                  kid.get_object()["/AP"].get_object()["/N"].get_object().keys()
                                  if str(state) != "/Off") for kid in kids]
                assert str(native["/V"]) == on_states[expected_selected]
                assert [str(kid.get_object().get("/AS")) for kid in kids] == [
                    on_states[index] if index == expected_selected else "/Off" for index in range(2)
                ]
                observed = read_intake_xfa_fields(
                    output, database, intake["sha256"],
                    [candidate["candidate_id"] for candidate in line_17905],
                )
                values_by_option = {
                    field["source_ref"].rsplit(".", 1)[-1]: field["value"]
                    for field in observed["fields"]
                }
                assert values_by_option == {
                    "Option1": "true" if expected_selected == 0 else "false",
                    "Option2": "true" if expected_selected == 1 else "false",
                }
        for conflicting_values in (("true", "true"), ("false", "false")):
            conflict_output = tmp_path / f"line17905-conflict-{language}.pdf"
            with pytest.raises(ValueError, match="conflicting Boolean values"):
                fill_intake_xfa_fields(
                    source, database, intake["sha256"],
                    {radio_by_option[name]["candidate_id"]: value
                     for name, value in zip(("Option1", "Option2"), conflicting_values, strict=True)},
                    conflict_output,
                )
            assert not conflict_output.exists()

        runtime = read_intake_xfa_fields(
            source, database, intake["sha256"],
            [candidate["candidate_id"] for candidate in options],
        )
        validate_contract(runtime_schema, runtime)
        assert {field["printed_option_identifier_candidate"] for field in runtime["fields"]} == {
            str(number) for number in range(1, 10)
        }
        assert all(field["printed_identifier_candidate"] == field["printed_option_identifier_candidate"]
                   and field["identifier_kind_candidate"] == "option"
                   for field in runtime["fields"])
        assert runtime["status"] == "complete"
        runtime_by_option = {
            field["printed_option_identifier_candidate"]: field for field in runtime["fields"]
        }
        assert runtime_by_option["1"]["value_status"] == "present"
        assert runtime_by_option["1"]["value"] == "0"
        assert any(state["mapping_status"] == "xfa_state_not_represented_by_native_widget"
                   and state["pdf_option_export"] is None
                   for state in runtime_by_option["1"]["state_options"])

        selected_options = ("2", "9")
        values = {}
        selected_raw_values = {}
        for option in selected_options:
            field = runtime_by_option[option]
            on_states = [state for state in field["state_options"]
                         if state.get("pdf_option_export") not in {None, "/Off"}]
            assert len(on_states) == 1
            values[field["candidate_id"]] = on_states[0]["value"]
            selected_raw_values[option] = on_states[0]["value"]
        output = tmp_path / f"t1-s3-options-filled-{language}.pdf"
        request = tmp_path / f"t1-s3-options-fill-{language}.json"
        request.write_text(json.dumps({
            "schema_version": "1", "template_sha256": intake["sha256"], "values": values,
        }), encoding="utf-8")
        filled = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(source),
             "--database", str(database), "--request", str(request), "--output", str(output)],
            cwd=Path(__file__).parents[1], capture_output=True, text=True, check=True,
        )
        fill_result = json.loads(filled.stdout)
        validate_contract(json.loads(
            (Path(__file__).parents[1]
             / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
        ), fill_result)
        assert {field["candidate_id"]: field["readback_value"]
                for field in fill_result["written"]} == values
        readback = read_intake_xfa_fields(
            output, database, intake["sha256"], [candidate["candidate_id"] for candidate in options],
        )
        validate_contract(runtime_schema, readback)
        readback_by_option = {
            field["printed_option_identifier_candidate"]: field for field in readback["fields"]
        }
        assert readback["status"] == "complete"
        for option, field in readback_by_option.items():
            expected = (selected_raw_values[option] if option in selected_options else "0")
            assert field["value"] == expected
            assert field["value_source_method"] == "native_xfa_checkbox_appearance_v1"
        native = PdfReader(output, strict=True).get_fields() or {}
        for option, field in runtime_by_option.items():
            native_name = field["native_pdf_field_candidates"][0]
            on_state = next(state["pdf_option_export"] for state in field["state_options"]
                            if state.get("pdf_option_export") not in {None, "/Off"})
            expected_export = on_state if option in selected_options else "/Off"
            observed_export = native[native_name].get("/V")
            assert (str(observed_export) if observed_export is not None else "/Off") == expected_export
            observed_appearance = native[native_name].indirect_reference.get_object().get("/AS")
            assert (str(observed_appearance) if observed_appearance is not None else "/Off") == expected_export
        invalid_extra_state = tmp_path / f"t1-s3-options-invalid-state-{language}.pdf"
        with pytest.raises(ValueError, match="value must match a native checkbox state"):
            fill_intake_document(
                source, database, intake["sha256"],
                {runtime_by_option["1"]["candidate_id"]: "2"}, invalid_extra_state,
            )
        assert not invalid_extra_state.exists()
        with sqlite3.connect(database) as db:
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert db.execute("PRAGMA foreign_key_check").fetchall() == []

        # Line 17900 is a scalar XFA selection mirrored to three native
        # checkboxes. Its first option declares an extra raw value that
        # collides with option 2, so the group writer must reject that state.
        designation_ids = [f"xfa:{index:05d}" for index in range(13, 16)]
        designation_read = read_intake_xfa_fields(source, database, intake["sha256"], designation_ids)
        validate_contract(runtime_schema, designation_read)
        designation_by_option = {
            field["printed_option_identifier_candidate"]: field
            for field in designation_read["fields"]
        }
        assert set(designation_by_option) == {"1", "2", "3"}
        assert designation_by_option["1"]["value_type_candidate"] == "enum"
        assert designation_by_option["3"]["value_type_candidate"] == "boolean"
        selected_id = designation_by_option["3"]["candidate_id"]
        selected_output = tmp_path / f"t1-s3-line17900-option3-{language}.pdf"
        selection_fill = fill_intake_document(
            source, database, intake["sha256"], {selected_id: "3"}, selected_output,
        )
        assert selection_fill["written"][0]["readback_value"] == "3"
        selection_read = read_intake_xfa_fields(
            selected_output, database, intake["sha256"], designation_ids,
        )
        validate_contract(runtime_schema, selection_read)
        selection_by_option = {
            field["printed_option_identifier_candidate"]: field
            for field in selection_read["fields"]
        }
        assert {option: field["value"] for option, field in selection_by_option.items()} == {
            "1": None, "2": "0", "3": "3",
        }
        assert selection_by_option["1"]["value_status"] == "unsupported"
        selection_native = PdfReader(selected_output, strict=True).get_fields() or {}
        for option, field in designation_by_option.items():
            native_name = field["native_pdf_field_candidates"][0]
            on_exports = [state["pdf_option_export"] for state in field["state_options"]
                          if state.get("pdf_option_export") not in {None, "/Off"}]
            on_export = on_exports[0] if on_exports else None
            expected_export = on_export if option == "3" else "/Off"
            observed_export = selection_native[native_name].get("/V")
            assert (str(observed_export) if observed_export is not None else "/Off") == expected_export
            observed_appearance = selection_native[native_name].indirect_reference.get_object().get("/AS")
            assert (str(observed_appearance) if observed_appearance is not None else "/Off") == expected_export

        collision_output = tmp_path / f"t1-s3-line17900-option2-collision-{language}.pdf"
        with pytest.raises(ValueError, match="ambiguous"):
            fill_intake_document(
                source, database, intake["sha256"],
                {designation_by_option["2"]["candidate_id"]: "2"}, collision_output,
            )
        assert not collision_output.exists()


def test_real_bilingual_t2_section149_option4_binds_by_export_value(tmp_path):
    """Printed option 4 binds to the third native radio kid via /Opt value 4."""
    root = Path(__file__).parents[1]
    source_dir = Path(__file__).parents[1] / "data/sources/t2"
    for language, suffix in (("en", "e"), ("fr", "f")):
        source = source_dir / f"t2-fill-26{suffix}.pdf"
        database = tmp_path / f"t2-section149-{language}.sqlite"
        intake_run = subprocess.run(
            [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(source),
             "--database", str(database), "--form-id", "T2", "--language", language],
            cwd=root, capture_output=True, text=True, check=True,
        )
        intake = json.loads(intake_run.stdout)
        digest = intake["sha256"]
        describe_run = subprocess.run(
            [sys.executable, "-m", "cra_forms", "describe-intake", "--database",
             str(database), "--sha256", digest],
            cwd=root, capture_output=True, text=True, check=True,
        )
        document = json.loads(describe_run.stdout)["documents"][0]
        radio_candidates = {
            candidate["source_ref"].rsplit(".", 1)[-1]: candidate
            for candidate in document["field_candidates"]
            if ".RadioButtonGroup_085.Option" in candidate["source_ref"]
        }
        assert set(radio_candidates) == {"Option1", "Option2", "Option4"}
        option4 = radio_candidates["Option4"]
        assert option4["candidate_id"] == "xfa:00078"
        assert option4["source_ref"].endswith("Option4")
        assert option4["localization"]["language"] == language
        assert option4["pdf_binding_status"] == "unique_widget_path_candidate"
        assert len(option4["widget_candidates"]) == 1
        assert option4["widget_candidates"][0]["control_index"] == 65
        assert option4["widget_candidates"][0]["display_bbox"][1] > 690
        assert all(candidate["pdf_binding_status"] == "unique_widget_path_candidate"
                   and len(candidate["widget_candidates"]) == 1
                   for candidate in radio_candidates.values())
        assert {candidate["widget_candidates"][0]["control_index"]
                for candidate in radio_candidates.values()} == {63, 64, 65}

        candidate_ids = [radio_candidates[name]["candidate_id"]
                         for name in ("Option1", "Option2", "Option4")]
        field_args = [arg for candidate_id in candidate_ids for arg in ("--field", candidate_id)]
        runtime_schema = json.loads(
            (root / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text()
        )
        blank_run = subprocess.run(
            [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(source),
             "--database", str(database), "--template-sha256", digest, *field_args],
            cwd=root, capture_output=True, text=True, check=True,
        )
        blank = json.loads(blank_run.stdout)
        validate_contract(runtime_schema, blank)
        assert all(field["value"] is None for field in blank["fields"])
        native_name = option4["native_pdf_field_candidates"][0]
        kids = PdfReader(source, strict=True).get_fields()[native_name].indirect_reference.get_object()["/Kids"]
        on_states = [next(str(state) for state in
                          kid.get_object()["/AP"].get_object()["/N"].get_object().keys()
                          if str(state) != "/Off") for kid in kids]
        for selected_index, selected_name in enumerate(("Option1", "Option2", "Option4")):
            values = {
                radio_candidates[name]["candidate_id"]:
                    ("true" if name == selected_name else "false")
                for name in ("Option1", "Option2", "Option4")
            }
            output = tmp_path / f"t2-section149-{language}-{selected_name}.pdf"
            request = tmp_path / f"t2-section149-{language}-{selected_name}.json"
            request.write_text(json.dumps({
                "schema_version": "1", "template_sha256": digest, "values": values,
            }), encoding="utf-8")
            fill_run = subprocess.run(
                [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(source),
                 "--database", str(database), "--request", str(request), "--output", str(output)],
                cwd=root, capture_output=True, text=True, check=True,
            )
            filled = json.loads(fill_run.stdout)
            validate_contract(runtime_schema, filled)
            assert filled["status"] == "complete"
            assert {field["candidate_id"]: field["readback_value"]
                    for field in filled["written"]} == values
            readback_run = subprocess.run(
                [sys.executable, "-m", "cra_forms", "read-intake", "--pdf", str(output),
                 "--database", str(database), "--template-sha256", digest, *field_args],
                cwd=root, capture_output=True, text=True, check=True,
            )
            readback = json.loads(readback_run.stdout)
            validate_contract(runtime_schema, readback)
            assert {field["candidate_id"]: field["value"]
                    for field in readback["fields"]} == values
            parent = PdfReader(output, strict=True).get_fields()[native_name]
            output_kids = parent.indirect_reference.get_object()["/Kids"]
            assert str(parent["/V"]) == on_states[selected_index]
            assert [str(kid.get_object()["/AS"]) for kid in output_kids] == [
                on_states[index] if index == selected_index else "/Off"
                for index in range(3)
            ]

        ambiguous_false = tmp_path / f"t2-section149-{language}-ambiguous-false.pdf"
        request = tmp_path / f"t2-section149-{language}-ambiguous-false.json"
        request.write_text(json.dumps({
            "schema_version": "1", "template_sha256": digest,
            "values": {"xfa:00078": "false"},
        }), encoding="utf-8")
        rejected = subprocess.run(
            [sys.executable, "-m", "cra_forms", "fill-intake", "--pdf", str(source),
             "--database", str(database), "--request", str(request), "--output",
             str(ambiguous_false)],
            cwd=root, capture_output=True, text=True,
        )
        assert rejected.returncode == 2
        assert "do not identify exactly one selected option" in rejected.stderr
        assert not ambiguous_false.exists()


@pytest.mark.parametrize(
    ("filename", "expected_counts", "expected_box14_language"),
    [
        ("t4-fill-25e.pdf", {"en": 85}, "en"),
        ("t4-fill-25f.pdf", {"en": 4, "fr": 81}, "fr"),
    ],
)
def test_bilingual_pdf_fields_are_localized_from_field_text_without_language_hint(
    tmp_path, filename, expected_counts, expected_box14_language,
):
    assert generic_intake._candidate_localization_language(
        "Is this the case all or substantially all of the time? See page 3. Yes.",
        None, "en", "bilingual",
    ) == ("en", "source_page_language_fallback")
    assert generic_intake._candidate_localization_language(
        "Feuillet 1. Case 002. Code de l'associé.", None, "en", "bilingual",
    ) == ("fr", "candidate_label_language_cues_v2")
    assert generic_intake._candidate_localization_language(
        "Ligne 12799. Pension alimentaire reçue. Allez à canada.ca. Total.",
        None, "fr", "bilingual",
    ) == ("fr", "candidate_label_language_cues_v2")
    assert generic_intake._localize_accessible_line_prefix(
        "Line 105. Crédit disponible au début de l'année.", "fr",
    ) == (
        "Ligne 105. Crédit disponible au début de l'année.",
        "localized_line_prefix_over_xfa_label_v1",
    )
    assert generic_intake._localize_accessible_line_prefix(
        "Line 105. Credit at the beginning of the tax year.", "en",
    ) == ("Line 105. Credit at the beginning of the tax year.", None)

    pdf = Path(__file__).parents[1] / "data/sources/t4" / filename
    database = tmp_path / f"{filename}.sqlite"
    result = ingest_unclassified_pdf(pdf, database)

    with sqlite3.connect(database) as db:
        counts = dict(db.execute(
            "SELECT language,count(*) FROM intake_field_localizations "
            "WHERE sha256=? GROUP BY language", (result["sha256"],),
        ))
        box14 = db.execute(
            "SELECT l.language,l.localization_language_method FROM intake_field_candidates c "
            "JOIN intake_field_localizations l USING(sha256,candidate_id) "
            "WHERE c.sha256=? AND c.printed_identifier='14' ORDER BY c.occurrence_candidate LIMIT 1",
            (result["sha256"],),
        ).fetchone()

    assert result["detected_language"] == "bilingual"
    assert counts == expected_counts
    assert box14 == (expected_box14_language, "candidate_label_language_cues_v2")
    assert generic_intake.INTAKE_EXTRACTOR_VERSION == "51"
    described = describe_intake(database, sha256=result["sha256"])
    contract_schema = json.loads(
        (Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text()
    )
    Draft202012Validator(contract_schema).validate(described)
    described_box14 = next(
        candidate for candidate in described["documents"][0]["field_candidates"]
        if candidate["printed_identifier"] == "14"
    )
    assert described_box14["localization"]["language"] == expected_box14_language
    assert described_box14["localization"]["localization_language_method"] == "candidate_label_language_cues_v2"


def test_acroform_candidates_use_aligned_row_evidence_and_refresh_on_replay(tmp_path):
    pdf = tmp_path / "row-labelled-form.pdf"
    _reportlab_form_pdf(
        pdf,
        text_lines=(
            ("Capital gains pool opening balance (line 5)", 30, 110),
            ("$", 290, 110),
            ("1", 396, 110),
        ),
        field_name="amount_1", field_x=300, field_top=100,
        field_width=90, field_height=14,
    )

    database = tmp_path / "row-labelled.sqlite"
    result = ingest_unclassified_pdf(pdf, database, source_language="en")
    with sqlite3.connect(database) as db:
        candidate = db.execute(
            "SELECT value_type_candidate,value_type_method,printed_identifier,identifier_kind "
            "FROM intake_field_candidates WHERE sha256=?", (result["sha256"],),
        ).fetchone()
        localization = db.execute(
            "SELECT description_candidate,description_method FROM intake_field_localizations "
            "WHERE sha256=?", (result["sha256"],),
        ).fetchone()
        assert candidate == ("decimal", "adjacent_currency_symbol", "1", "printed_number_candidate")
        assert localization == ("Capital gains pool opening balance (line 5)", "adjacent_pdf_text_row")
        assert generic_intake._acroform_type_candidate(
            "Text", "Inscrire les montants admissibles", currency_marker=False, percentage_marker=False,
        ) == ("decimal", "row_label_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Date de réception", currency_marker=False, percentage_marker=False,
        ) == ("date", "row_label_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Social insurance number", currency_marker=False, percentage_marker=False,
        ) == ("identifier", "row_label_identifier_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Numéro d’assurance sociale", currency_marker=False, percentage_marker=False,
        ) == ("identifier", "row_label_identifier_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Number of employees", currency_marker=False, percentage_marker=False,
        ) == ("integer", "row_label_count_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Nombre d’employés", currency_marker=False, percentage_marker=False,
        ) == ("integer", "row_label_count_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Tax rate", currency_marker=False, percentage_marker=False,
        ) == ("percentage", "row_label_percentage_keyword")
        assert generic_intake._acroform_type_candidate(
            "Text", "Taux d’imposition", currency_marker=False, percentage_marker=False,
        ) == ("percentage", "row_label_percentage_keyword")
        db.execute(
            "UPDATE intake_field_localizations SET description_candidate=NULL,description_method='none' "
            "WHERE sha256=?", (result["sha256"],),
        )
        db.execute(
            "UPDATE intake_field_candidates SET value_type_method='legacy_unspecified' WHERE sha256=?",
            (result["sha256"],),
        )
        db.execute(
            "UPDATE intake_documents SET extractor_version='3' WHERE sha256=?", (result["sha256"],),
        )

    replay = ingest_unclassified_pdf(pdf, database, source_language="en")
    assert replay["sha256"] == result["sha256"]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT value_type_candidate,value_type_method,printed_identifier "
            "FROM intake_field_candidates WHERE sha256=?", (result["sha256"],),
        ).fetchone() == ("decimal", "adjacent_currency_symbol", "1")
        assert db.execute(
            "SELECT description_candidate,description_method FROM intake_field_localizations "
            "WHERE sha256=?", (result["sha256"],),
        ).fetchone() == ("Capital gains pool opening balance (line 5)", "adjacent_pdf_text_row")

    described = describe_intake(database, sha256=result["sha256"])
    candidate = described["documents"][0]["field_candidates"][0]
    assert candidate["value_type_method"] == "adjacent_currency_symbol"
    assert candidate["localization"]["description_candidate"] == "Capital gains pool opening balance (line 5)"
    assert any(item["text"] == "1" for item in candidate["widget_candidates"][0]["nearby_text"])
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(described)


def test_manifest_free_intake_types_bilingual_identifiers_and_counts(tmp_path):
    pdf = tmp_path / "bilingual-identifiers.pdf"
    labels = (
        "Social insurance number", "Numéro d’assurance sociale",
        "Number of employees", "Nombre d’employés",
        "Tax rate", "Taux d’imposition",
    )
    canvas = Canvas(str(pdf), pagesize=(612, 792))
    for page_index, label in enumerate(labels):
        canvas.drawString(30, 792 - 110, label)
        canvas.acroForm.textfield(
            name=f"identifier_{page_index}", tooltip=label,
            x=300, y=792 - 114, width=90, height=14,
        )
        canvas.showPage()
    canvas.save()

    database = tmp_path / "bilingual-identifiers.sqlite"
    result = ingest_unclassified_pdf(pdf, database)
    with sqlite3.connect(database) as db:
        rows = db.execute(
            "SELECT c.value_type_candidate,c.value_type_method,l.description_candidate "
            "FROM intake_field_candidates c JOIN intake_field_localizations l "
            "USING (sha256,candidate_id) WHERE c.sha256=? ORDER BY c.source_index",
            (result["sha256"],),
        ).fetchall()
    assert rows[0] == ("identifier", "row_label_identifier_keyword", "Social insurance number")
    assert rows[1][:2] == ("identifier", "row_label_identifier_keyword")
    assert rows[1][2].startswith("Numéro d") and "assurance sociale" in rows[1][2]
    assert rows[2] == ("integer", "row_label_count_keyword", "Number of employees")
    assert rows[3][:2] == ("integer", "row_label_count_keyword")
    assert rows[3][2].startswith("Nombre d") and "employ" in rows[3][2]
    assert rows[4] == ("percentage", "row_label_percentage_keyword", "Tax rate")
    assert rows[5][:2] == ("percentage", "row_label_percentage_keyword")
    assert rows[5][2].startswith("Taux d")


def test_manifest_free_intake_preserves_real_xfa_bindings_and_geometry(tmp_path):
    source_pdf = (Path(__file__).parents[1] / "data/sources/t2-indexed/T2SCH301/en/"
                  "T2SCH301-CRA-t2sch301-fill-10.pdf")
    database = tmp_path / "schedule301-intake.sqlite"

    result = ingest_unclassified_pdf(source_pdf, database)

    assert result["has_xfa"] is True
    assert result["xfa_field_count"] == 12
    assert result["widget_count"] == 12
    # Replaying identical content must not duplicate the evidence records.
    ingest_unclassified_pdf(source_pdf, database)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT count(*) FROM intake_documents").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM intake_xfa_fields").fetchone()[0] == 12
        business_number = db.execute(
            "SELECT template_path,input_type,accessible_label,dataset_path_candidate,"
            "pdf_field_candidates_json,widget_indices_json FROM intake_xfa_fields "
            "WHERE template_path LIKE '%BusinessNumber%'").fetchone()
        assert business_number[0].endswith("BusinessNumber")
        assert business_number[1] == "text"
        assert business_number[2].startswith("Business Number")
        assert business_number[3].endswith("BusinessNumber")
        assert len(json.loads(business_number[4])) == 1
        widget_indices = json.loads(business_number[5])
        assert len(widget_indices) == 1
        widget = db.execute(
            "SELECT page_index,x0,y0,x1,y1 FROM intake_controls WHERE control_index=?",
            (widget_indices[0],)).fetchone()
        assert widget[0] == 0
        assert widget[1] < widget[3] and widget[2] < widget[4]
    contract = describe_intake(database, sha256=result["sha256"])
    assert contract["contract_version"] == "3"
    assert contract["status"] == "review_required"
    assert len(contract["documents"][0]["xfa_fields"]) == 12
    assert contract["documents"][0]["xfa_fields"][3]["input_type"] == "text"
    candidate = next(item for item in contract["documents"][0]["field_candidates"]
                     if item["source_ref"].endswith("BusinessNumber"))
    assert candidate["value_type_candidate"] == "identifier"
    assert candidate["candidate_role"] == "xfa_ui_control_candidate"
    assert candidate["candidate_role_method"] == "xfa_control_type_presence_v1"
    assert candidate["printed_identifier"] is None
    assert candidate["review_status"] == "review_required"
    assert candidate["localization"]["description_candidate"].startswith("Business Number")
    assert len(candidate["widget_candidates"]) == 1
    assert candidate["widget_candidates"][0]["bbox_coordinate_space"] == "pymupdf_page_top_left_points"
    coverage = intake_coverage_report(database)
    assert coverage["field_candidates"]["by_control_declaration"] == {
        "xfa_control_declared": 10, "xfa_without_recognized_ui_control": 2,
    }
    roles = [item["candidate_role"] for item in contract["documents"][0]["field_candidates"]]
    assert roles.count("xfa_ui_control_candidate") == 10
    assert roles.count("xfa_no_recognized_ui_control") == 2
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(contract)


def test_real_t1_schedule3_repeated_checkbox_instances_keep_distinct_widgets(tmp_path):
    root = Path(__file__).parents[1]
    english_pdf = root / "data/sources/t1-ontario/5000-s3-fill-25e.pdf"
    french_pdf = root / "data/sources/t1-ontario/5000-s3-fill-25f.pdf"
    database = tmp_path / "schedule3-checkboxes.sqlite"
    english = ingest_unclassified_pdf(english_pdf, database, source_language="en")
    french = ingest_unclassified_pdf(french_pdf, database, source_language="fr")

    with sqlite3.connect(database) as db:
        def rows(digest, path_pattern):
            return db.execute(
                "SELECT x.field_index,x.pdf_field_candidates_json,x.widget_indices_json,c.field_name "
                "FROM intake_xfa_fields x LEFT JOIN intake_controls c "
                "ON c.sha256=x.sha256 AND c.control_index=json_extract(x.widget_indices_json,'$[0]') "
                "WHERE x.sha256=? AND x.template_path LIKE ? ORDER BY x.field_index",
                (digest, path_pattern),
            ).fetchall()

        en_rows = rows(english["sha256"], "%Line17906.CheckBox")
        fr_rows = rows(french["sha256"], "%List.CheckBox1")

    for language_rows in (en_rows, fr_rows):
        assert len(language_rows) == 9
        assert [len(json.loads(row[1])) for row in language_rows] == [1] * 9
        assert [len(json.loads(row[2])) for row in language_rows] == [1] * 9
        assert [row[3].rsplit("[", 1)[-1] for row in language_rows] == [
            f"{index}]" for index in range(9)
        ]
        assert len({row[3] for row in language_rows}) == 9

    # English XFA repeats one template path and originally fanned each row out
    # to every widget. The suffix-verified association now retains one widget
    # per instance; the French source already exposes that one-to-one shape.
    assert [json.loads(row[2]) for row in en_rows] == [[index] for index in range(4, 13)]
    assert [json.loads(row[2]) for row in fr_rows] == [[index] for index in range(4, 13)]


def test_ocr_extracts_text_and_bounding_boxes_from_image_only_pages():
    sentinel = object()

    class ImageOnlyPage:
        def __init__(self):
            self.ocr_options = None

        def get_text(self, kind=None, *, textpage=None):
            if textpage is None:
                return ""
            if kind == "text":
                return "Canada Revenue Agency\nT2202 Tuition and Enrolment Certificate"
            return {"blocks": [{"lines": [{"spans": [
                {"text": "T2202 Tuition and Enrolment Certificate", "bbox": (42, 51, 287, 67)}
            ]}]}]}

        def get_images(self, *, full):
            assert full is True
            return [(1,)]

        def get_textpage_ocr(self, *, language, dpi, full):
            self.ocr_options = (language, dpi, full)
            return sentinel

    page = ImageOnlyPage()
    text, status, spans, error = generic_intake._page_text_and_spans(page)

    assert text.startswith("Canada Revenue Agency")
    assert status == "ocr_extracted"
    assert page.ocr_options == ("eng+fra", 200, True)
    assert error is None
    assert spans == [{"bbox": (42, 51, 287, 67),
                      "text": "T2202 Tuition and Enrolment Certificate",
                      "extraction_method": "tesseract_ocr"}]


def test_pdfium_tesseract_tsv_words_use_pdf_point_coordinates(monkeypatch):
    from types import SimpleNamespace
    from PIL import Image

    class RenderedPage:
        def render(self, *, scale):
            assert scale == pytest.approx(200 / 72)
            return SimpleNamespace(to_pil=lambda: Image.new("RGB", (200, 100), "white"))

    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t20\t10\t40\t12\t96\tCanada\n"
        "5\t1\t1\t1\t1\t2\t65\t10\t30\t12\t95\tRevenue\n"
    )
    calls = []

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(returncode=0, stdout=tsv.encode(), stderr=b"")

    monkeypatch.setattr(generic_intake.subprocess, "run", run)
    text, spans = generic_intake._tesseract_page_text(RenderedPage())

    assert text == "Canada Revenue"
    assert calls[0][0] == ["tesseract", "stdin", "stdout", "-l", "eng+fra", "--psm", "3", "tsv"]
    assert [span["text"] for span in spans] == ["Canada", "Revenue"]
    assert [span["extraction_method"] for span in spans] == ["tesseract_ocr", "tesseract_ocr"]
    assert spans[0]["bbox"] == pytest.approx([7.2, 3.6, 21.6, 7.92])
    assert spans[1]["bbox"] == pytest.approx([23.4, 3.6, 34.2, 7.92])


@pytest.mark.skipif(
    os.environ.get("CRA_REAL_PDF_OCR") != "1",
    reason="set CRA_REAL_PDF_OCR=1 to run real Tesseract integration tests",
)
@pytest.mark.parametrize(
    ("language", "edition", "expected_title"),
    [
        ("en", "5006-r-fill-25e.pdf", "income tax and benefit return"),
        ("fr", "5006-r-fill-25f.pdf", "déclaration de revenus et de prestations"),
    ],
)
def test_real_cra_t1_raster_page_ocr_persists_text_and_geometry(
    tmp_path, language, edition, expected_title,
):
    """Exercise actual OCR and SQLite persistence on rasterized CRA form content."""
    tesseract = shutil.which("tesseract")
    assert tesseract, "CRA_REAL_PDF_OCR=1 requires the Tesseract executable on PATH"
    language_result = subprocess.run(
        [tesseract, "--list-langs"], capture_output=True, text=True, check=True,
    )
    available_languages = set(language_result.stdout.splitlines()[1:])
    assert {"eng", "fra"} <= available_languages, (
        "CRA_REAL_PDF_OCR=1 requires Tesseract eng and fra trained data; "
        f"available: {sorted(available_languages)}"
    )
    source = Path(__file__).parents[1] / f"data/sources/t1-ontario/{edition}"
    source_document = pdfium.PdfDocument(source)
    source_page = source_document[0]
    width, height = source_page.get_size()
    bitmap = source_page.render(scale=200 / 72)
    image = bitmap.to_pil()
    raster_path = tmp_path / "cra-t1-page-as-image.pdf"
    raster_canvas = Canvas(str(raster_path), pagesize=(width, height))
    raster_canvas.drawImage(ImageReader(image), 0, 0, width=width, height=height)
    raster_canvas.showPage()
    raster_canvas.save()
    image.close()
    bitmap.close()
    source_page.close()
    source_document.close()

    database = tmp_path / "cra-t1-ocr.sqlite"
    result = ingest_unclassified_pdf(
        raster_path, database, source_form_id="5000-R", source_language=language,
        source_title=f"OCR test raster derived from pinned CRA 5006-R ({language}) page 1",
    )
    assert result["intake_status"] == "review_required"
    assert result["page_count"] == 1
    assert result["ocr_page_count"] == 1
    assert result["ocr_required_pages"] == 0

    contract = describe_intake(database, sha256=result["sha256"])
    document = contract["documents"][0]
    page = document["pages"][0]
    assert page["text_status"] == "ocr_extracted"
    assert expected_title in page["text_content"].casefold()
    ocr_spans = [span for span in document["text_spans"]
                 if span["extraction_method"] == "tesseract_ocr"]
    assert ocr_spans
    ocr_text = " ".join(" ".join(span["text"] for span in ocr_spans).casefold().split())
    assert expected_title in ocr_text
    assert all(0 <= span["x0"] < span["x1"] <= page["width"]
               and 0 <= span["y0"] < span["y1"] <= page["height"]
               for span in ocr_spans)
    schema = json.loads((Path(__file__).parents[1]
                         / "cra_forms/schemas/generic-intake-result.schema.json")
                        .read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(contract)
    with sqlite3.connect(database) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_sparse_embedded_page_is_ocr_augmented_without_losing_native_evidence():
    sentinel = object()

    class MixedPage:
        def get_text(self, kind=None, *, textpage=None):
            if textpage is None:
                if kind == "dict":
                    return {"blocks": [{"lines": [{"spans": [
                        {"text": "1", "bbox": (40, 20, 45, 30)},
                    ]}]}]}
                return "1"
            if kind == "text":
                return "1\nRecipient name\nSocial insurance number"
            return {"blocks": [{"lines": [{"spans": [
                {"text": "1", "bbox": (40, 20, 45, 30)},
                {"text": "Recipient name", "bbox": (80, 100, 180, 115)},
                {"text": "Social insurance number", "bbox": (80, 130, 220, 145)},
            ]}]}]}

        def get_images(self, *, full):
            assert full is True
            return [(1,)]

        def get_textpage_ocr(self, *, language, dpi, full):
            assert (language, dpi, full) == ("eng+fra", 200, True)
            return sentinel

    text, status, spans, error = generic_intake._page_text_and_spans(MixedPage())

    assert status == "ocr_augmented"
    assert text == "1\n1\nRecipient name\nSocial insurance number"
    assert error is None
    assert [(span["text"], span["extraction_method"]) for span in spans] == [
        ("1", "embedded_text"),
        ("Recipient name", "tesseract_ocr"),
        ("Social insurance number", "tesseract_ocr"),
    ]


def test_sparse_embedded_page_keeps_native_text_when_ocr_is_unavailable():
    class MixedPage:
        def get_text(self, kind=None, *, textpage=None):
            if kind == "dict":
                return {"blocks": [{"lines": [{"spans": [
                    {"text": "Page 1", "bbox": (40, 20, 75, 30)},
                ]}]}]}
            return "Page 1"

        def get_images(self, *, full):
            return [(1,)]

        def get_textpage_ocr(self, **_kwargs):
            raise RuntimeError("Tesseract is not installed")

    text, status, spans, error = generic_intake._page_text_and_spans(MixedPage())

    assert text == "Page 1"
    assert status == "ocr_augmentation_unavailable"
    assert spans[0]["extraction_method"] == "embedded_text"
    assert error == "RuntimeError: Tesseract is not installed"


def test_ocr_unavailable_is_reported_for_image_only_pages():
    class ImageOnlyPage:
        def get_text(self, *args, **kwargs):
            return ""

        def get_images(self, *, full):
            return [(1,)]

        def get_textpage_ocr(self, **kwargs):
            raise RuntimeError("Tesseract is not installed")

    text, status, spans, error = generic_intake._page_text_and_spans(ImageOnlyPage())

    assert text == ""
    assert status == "ocr_unavailable"
    assert spans == []
    assert error == "RuntimeError: Tesseract is not installed"


def test_ocr_text_and_geometry_are_persisted_and_described(tmp_path, monkeypatch):
    pdf = tmp_path / "scanned-form.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with pdf.open("wb") as stream:
        writer.write(stream)
    monkeypatch.setattr(
        generic_intake, "_page_text_and_spans",
        lambda page, **_kwargs: ("1\nForm T2202\nRecipient name", "ocr_augmented", [
            {"bbox": (40, 20, 45, 30), "text": "1", "extraction_method": "embedded_text"},
            {"bbox": (40, 55, 160, 71), "text": "Recipient name", "extraction_method": "tesseract_ocr"},
        ], None),
    )

    result = ingest_unclassified_pdf(pdf, tmp_path / "ocr.sqlite")
    contract = describe_intake(tmp_path / "ocr.sqlite", sha256=result["sha256"])
    document = contract["documents"][0]

    assert document["pages"][0]["text_content"] == "1\nForm T2202\nRecipient name"
    assert document["pages"][0]["text_status"] == "ocr_augmented"
    assert document["pages"][0]["text_error"] is None
    assert document["text_spans"] == [{
        "page_index": 0, "span_index": 0, "extraction_method": "embedded_text",
        "x0": 40.0, "y0": 20.0, "x1": 45.0, "y1": 30.0, "text": "1",
    }, {
        "page_index": 0, "span_index": 1, "extraction_method": "tesseract_ocr",
        "x0": 40.0, "y0": 55.0, "x1": 160.0, "y1": 71.0, "text": "Recipient name",
    }]
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(contract)


def test_ocr_failure_diagnostic_is_persisted(tmp_path, monkeypatch):
    pdf = tmp_path / "ocr-unavailable.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    with pdf.open("wb") as stream:
        writer.write(stream)
    monkeypatch.setattr(
        generic_intake, "_page_text_and_spans",
        lambda page, **_kwargs: ("", "ocr_unavailable", [], "RuntimeError: Tesseract is not installed"),
    )

    result = ingest_unclassified_pdf(pdf, tmp_path / "ocr-unavailable.sqlite")
    contract = describe_intake(tmp_path / "ocr-unavailable.sqlite", sha256=result["sha256"])
    page = contract["documents"][0]["pages"][0]

    assert page["text_status"] == "ocr_unavailable"
    assert page["text_error"] == "RuntimeError: Tesseract is not installed"


def test_same_hash_reingestion_upgrades_unavailable_ocr_page(tmp_path, monkeypatch):
    pdf = tmp_path / "replayable-scan.pdf"
    image_stream = BytesIO()
    Image.new("RGB", (40, 40), "white").save(image_stream, format="PNG")
    image_stream.seek(0)
    canvas = Canvas(str(pdf), pagesize=(612, 792))
    canvas.drawImage(ImageReader(image_stream), 0, 0, width=612, height=792)
    canvas.showPage()
    canvas.save()
    database = tmp_path / "replay.sqlite"
    monkeypatch.setattr(
        generic_intake, "_page_text_and_spans",
        lambda page, **_kwargs: ("", "ocr_unavailable", [], "RuntimeError: Tesseract is not installed"),
    )

    first = ingest_unclassified_pdf(pdf, database)
    assert first["ocr_required_pages"] == 1
    first_page = describe_intake(database, sha256=first["sha256"])["documents"][0]["pages"][0]
    assert first_page["text_status"] == "ocr_unavailable"
    assert first_page["text_error"] == "RuntimeError: Tesseract is not installed"

    monkeypatch.setattr(
        generic_intake, "_page_text_and_spans",
        lambda page, **_kwargs: ("T2203 scanned page", "ocr_extracted", [
            {"bbox": (42, 51, 287, 67), "text": "T2203 scanned page",
             "extraction_method": "tesseract_ocr"},
        ], None),
    )
    second = ingest_unclassified_pdf(pdf, database)
    assert second["sha256"] == first["sha256"]
    assert second["ocr_page_count"] == 1
    assert second["ocr_required_pages"] == 0
    second_document = describe_intake(database, sha256=second["sha256"])["documents"][0]
    assert second_document["pages"][0]["text_content"] == "T2203 scanned page"
    assert second_document["pages"][0]["text_status"] == "ocr_extracted"
    assert second_document["pages"][0]["text_error"] is None
    assert second_document["text_spans"] == [{
        "page_index": 0, "span_index": 0, "extraction_method": "tesseract_ocr",
        "x0": 42.0, "y0": 51.0, "x1": 287.0, "y1": 67.0,
        "text": "T2203 scanned page",
    }]
    with sqlite3.connect(database) as db:
        assert db.execute(
            "SELECT count(*) FROM intake_text_spans WHERE sha256=?", (first["sha256"],),
        ).fetchone()[0] == 1


def test_intake_cli_can_include_review_only_static_layout_candidates(tmp_path):
    pdf = tmp_path / "static-cra-form.pdf"
    canvas = Canvas(str(pdf), pagesize=(612, 792))
    canvas.drawString(30, 792 - 98, "Net income on line 23600")
    canvas.setLineWidth(.5)
    canvas.rect(200, 792 - 107, 80, 24, stroke=1, fill=0)
    canvas.showPage()
    canvas.save()
    database = tmp_path / "unified-intake.sqlite"

    completed = subprocess.run(
        [sys.executable, "-m", "cra_forms", "intake-pdf", "--pdf", str(pdf),
         "--database", str(database), "--include-static-layout"],
        check=True, capture_output=True, text=True,
    )
    intake_result = json.loads(completed.stdout)
    ingest_schema = json.loads((Path(__file__).parents[1] /
                                "cra_forms/schemas/generic-intake-ingest-result.schema.json").read_text())
    Draft202012Validator.check_schema(ingest_schema)
    validate_contract(ingest_schema, intake_result)
    contract = describe_intake(database, sha256=intake_result["sha256"])
    static_layout = contract["documents"][0]["static_layout"]
    candidate = static_layout["pages"][0]["candidates"][0]

    assert intake_result["static_layout"]["candidate_count"] == 1
    assert candidate["bbox"] == [200.0, 83.0, 280.0, 107.0]
    assert candidate["printed_identifier_candidates"] == ["23600"]
    assert candidate["review_status"] == "review_required"
    assert candidate["writable"] is False
    schema = json.loads((Path(__file__).parents[1] / "cra_forms/schemas/generic-intake-result.schema.json").read_text())
    Draft202012Validator(schema).validate(contract)


@pytest.mark.parametrize(("language", "suffix"), [("en", "e"), ("fr", "f")])
def test_repeated_t4_xfa_dataset_path_roundtrips_editable_alias_to_protected_mirror(
    tmp_path, language, suffix,
):
    pdf = Path(__file__).parents[1] / f"data/sources/t4/t4-fill-25{suffix}.pdf"
    database = tmp_path / "t4-generic.sqlite"
    intake = ingest_unclassified_pdf(
        pdf, database, source_form_id="T4", source_title="T4 Statement of Remuneration Paid",
        source_language=language,
    )
    candidate_id = "xfa:00001"

    blank = read_intake_document(pdf, database, intake["sha256"], [candidate_id])
    field = blank["fields"][0]
    assert field["dataset_path_candidate"] == "form1.Slip1EmployersName"
    assert field["binding_status_candidate"] == "shared_candidate"
    assert field["value_status"] == "blank"
    assert blank["issues"] == []
    schema = json.loads((Path(__file__).parents[1] /
                         "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text())
    Draft202012Validator(schema).validate(blank)

    if language == "en":
        all_fields = read_intake_document(pdf, database, intake["sha256"])
        by_id = {item["candidate_id"]: item for item in all_fields["fields"]}
        assert len(by_id) == 85
    else:
        all_fields = read_intake_document(pdf, database, intake["sha256"], ["xfa:00001", "xfa:00043"])
        by_id = {item["candidate_id"]: item for item in all_fields["fields"]}
    assert by_id["xfa:00001"]["value"] == by_id["xfa:00043"]["value"] is None
    assert by_id["xfa:00043"]["binding_status_candidate"] == "shared_protected_mirror"

    repeated_ids = ["xfa:00004", "xfa:00046", "xfa:00009", "xfa:00055"]
    repeated = read_intake_document(pdf, database, intake["sha256"], repeated_ids)
    repeated_by_id = {item["candidate_id"]: item for item in repeated["fields"]}
    assert [repeated_by_id[candidate]["dataset_path_candidate"] for candidate in repeated_ids] == [
        "form1.Slip1Box12", "form1.Slip1Box12", "form1.Slip1Box10", "form1.Slip1Box10",
    ]
    assert [repeated_by_id[candidate]["binding_status_candidate"] for candidate in repeated_ids] == [
        "shared_candidate", "shared_protected_mirror",
        "shared_candidate", "shared_protected_mirror",
    ]
    assert [repeated_by_id[candidate]["value"] for candidate in repeated_ids] == [None] * 4

    value = "Agent Test Employer"
    output = tmp_path / "t4-filled.pdf"
    sin, province = "123456789", "ON"
    filled = fill_intake_document(
        pdf, database, intake["sha256"],
        {candidate_id: value, "xfa:00004": sin, "xfa:00009": province}, output,
    )
    Draft202012Validator(schema).validate(filled)
    assert filled["written"][0]["readback_value"] == value
    editable_names = filled["written"][0]["native_pdf_field_mirror_names"]
    shared_names = filled["written"][0]["shared_dataset_pdf_field_names"]
    assert len(editable_names) == 1
    assert len(shared_names) == 2
    native_fields = PdfReader(output, strict=True).get_fields()
    assert str(native_fields[editable_names[0]]["/V"]) == value
    protected_names = set(shared_names) - set(editable_names)
    assert len(protected_names) == 1
    assert next(iter(protected_names)) in native_fields
    readback = read_intake_document(
        output, database, intake["sha256"], ["xfa:00001", "xfa:00043", *repeated_ids],
    )
    readback_by_id = {item["candidate_id"]: item["value"] for item in readback["fields"]}
    assert readback_by_id == {
        "xfa:00001": value, "xfa:00043": value,
        "xfa:00004": sin, "xfa:00046": sin,
        "xfa:00009": province, "xfa:00055": province,
    }

    invalid_sin_output = tmp_path / "t4-invalid-sin.pdf"
    with pytest.raises(ValueError, match="value must contain exactly 9 digits"):
        fill_intake_document(
            pdf, database, intake["sha256"], {"xfa:00004": "12345678"},
            invalid_sin_output,
        )
    assert not invalid_sin_output.exists()

    with pytest.raises(ValueError, match="this control is a protected mirror"):
        fill_intake_document(
            pdf, database, intake["sha256"], {"xfa:00043": value},
            tmp_path / "t4-protected-mirror.pdf",
        )
    assert not (tmp_path / "t4-protected-mirror.pdf").exists()


def test_t4_shared_xfa_roundtrip_through_public_cli_without_llm(tmp_path):
    root = Path(__file__).parents[1]
    pdf = root / "data/sources/t4/t4-fill-25e.pdf"
    database = tmp_path / "t4-cli.sqlite"
    candidate_ids = [
        "xfa:00001", "xfa:00043", "xfa:00011", "xfa:00057",
        # The two printed slips are separate UI controls, but their SIN and
        # province values bind to one shared XFA dataset node each.
        "xfa:00004", "xfa:00046", "xfa:00009", "xfa:00055",
    ]
    environment = {
        key: value for key, value in os.environ.items()
        if key not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY"}
    }

    def cli(*arguments):
        return subprocess.run(
            [sys.executable, "-m", "cra_forms", *map(str, arguments)],
            cwd=root, env=environment, capture_output=True, text=True, check=True,
        )

    intake = json.loads(cli(
        "intake-pdf", "--pdf", pdf, "--database", database,
        "--form-id", "T4", "--title", "T4 Statement of Remuneration Paid", "--language", "en",
    ).stdout)
    intake_schema_path = root / "cra_forms/schemas/generic-intake-ingest-result.schema.json"
    intake_schema = json.loads(intake_schema_path.read_text())
    Draft202012Validator(intake_schema).validate(intake)
    assert (root / "specs/schemas/generic-intake-ingest-result.schema.json").read_bytes() == intake_schema_path.read_bytes()
    assert intake["stage_run_id"] == 1
    digest = intake["sha256"]
    runtime_schema = json.loads((root / "cra_forms/schemas/generic-intake-runtime-result.schema.json").read_text())
    blank = json.loads(cli(
        "read-intake", "--pdf", pdf, "--database", database, "--template-sha256", digest,
        *sum((["--field", candidate_id] for candidate_id in candidate_ids), []),
    ).stdout)
    Draft202012Validator(runtime_schema).validate(blank)
    assert [field["value"] for field in blank["fields"]] == [None] * len(candidate_ids)
    assert blank["fields"][2]["language"] == "en"
    assert blank["fields"][2]["localization_language_method"] == "candidate_label_language_cues_v2"
    assert blank["fields"][2]["candidate_role"] == "xfa_ui_control_candidate"
    assert blank["fields"][2]["candidate_role_method"] == "xfa_control_type_presence_v1"
    assert blank["fields"][1]["binding_status_candidate"] == "shared_protected_mirror"
    box14, box14_copy = blank["fields"][2:4]
    assert (box14["printed_identifier_candidate"], box14["identifier_kind_candidate"],
            box14["occurrence_candidate"]) == ("14", "box", 0)
    assert (box14_copy["printed_identifier_candidate"], box14_copy["identifier_kind_candidate"],
            box14_copy["occurrence_candidate"]) == ("14", "box", 1)
    assert "Employment income" in box14["description_candidate"]
    assert box14["fill_instruction_candidate"] is None

    sin_slip1, sin_slip2, province_slip1, province_slip2 = blank["fields"][4:]
    assert sin_slip1["dataset_path_candidate"] == sin_slip2["dataset_path_candidate"] == "form1.Slip1Box12"
    assert province_slip1["dataset_path_candidate"] == province_slip2["dataset_path_candidate"] == "form1.Slip1Box10"
    assert sin_slip1["value_type_candidate"] == sin_slip2["value_type_candidate"] == "identifier"
    assert province_slip1["value_type_candidate"] == province_slip2["value_type_candidate"] == "enum"
    assert [field["binding_status_candidate"] for field in
            (sin_slip1, sin_slip2, province_slip1, province_slip2)] == [
                "shared_candidate", "shared_protected_mirror",
                "shared_candidate", "shared_protected_mirror",
            ]

    value = "Public CLI Generic XFA Test Ltd."
    request = tmp_path / "t4-fill.json"
    request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {
            candidate_ids[0]: value, candidate_ids[2]: "1234.50",
            candidate_ids[4]: "123456789", candidate_ids[6]: "ON",
        },
    }))
    filled = json.loads(cli(
        "fill-intake", "--pdf", pdf, "--database", database,
        "--request", request, "--output", tmp_path / "t4-cli-filled.pdf",
    ).stdout)
    Draft202012Validator(runtime_schema).validate(filled)
    assert len(filled["written"]) == 4
    assert all(item["localization_language_method"] == "candidate_label_language_cues_v2"
               for item in filled["written"])
    assert filled["written"][0]["native_pdf_field_mirror_names"]
    assert len(filled["written"][0]["shared_dataset_pdf_field_names"]) == 2
    assert filled["written"][1]["printed_identifier_candidate"] == "14"
    assert filled["written"][1]["identifier_kind_candidate"] == "box"
    assert filled["written"][2]["dataset_path_candidate"] == "form1.Slip1Box12"
    assert len(filled["written"][2]["shared_dataset_pdf_field_names"]) == 2
    assert filled["written"][3]["dataset_path_candidate"] == "form1.Slip1Box10"
    assert len(filled["written"][3]["shared_dataset_pdf_field_names"]) == 2

    readback = json.loads(cli(
        "read-intake", "--pdf", filled["document"]["output_path"],
        "--database", database, "--template-sha256", digest,
        *sum((["--field", candidate_id] for candidate_id in candidate_ids), []),
    ).stdout)
    Draft202012Validator(runtime_schema).validate(readback)
    assert [field["value"] for field in readback["fields"]] == [
        value, value, "1234.50", "1234.50",
        "123456789", "123456789", "ON", "ON",
    ]
    assert all(field["localization_language_method"] == "candidate_label_language_cues_v2"
               for field in readback["fields"])

    # A second visible slip is a protected mirror of the same dataset value,
    # not a separate writable input. Exercise the public CLI failure path and
    # ensure it does not leave a partially written PDF behind.
    protected_request = tmp_path / "t4-protected-mirror-request.json"
    protected_request.write_text(json.dumps({
        "schema_version": "1", "template_sha256": digest,
        "values": {"xfa:00046": "987654321"},
    }))
    protected_output = tmp_path / "t4-protected-mirror-cli.pdf"
    with pytest.raises(subprocess.CalledProcessError, match="returned non-zero exit status") as error:
        cli(
            "fill-intake", "--pdf", pdf, "--database", database,
            "--request", protected_request, "--output", protected_output,
        )
    assert "protected mirror" in error.value.stderr
    assert not protected_output.exists()
